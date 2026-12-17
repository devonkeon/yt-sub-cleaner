"""Runtime configuration, proxy detection, and YouTube OAuth client setup."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/youtube"]
DEFAULT_CONFIG_DIR = Path.home() / ".config" / "yt-sub-cleaner"


def resolve_data_dir(data_dir: str | Path | None = None) -> Path:
    """Resolve the working data directory from CLI arg, env var, or ./data."""
    if data_dir is not None:
        return Path(data_dir).expanduser().resolve()
    env_dir = os.environ.get("YT_SUB_CLEANER_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.cwd() / "data").resolve()


def resolve_config_dir(config_dir: str | Path | None = None) -> Path:
    """Resolve the OAuth credential directory from CLI arg, env var, or ~/.config/yt-sub-cleaner."""
    if config_dir is not None:
        return Path(config_dir).expanduser().resolve()
    env_dir = os.environ.get("YT_SUB_CLEANER_CONFIG_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return DEFAULT_CONFIG_DIR.resolve()


def ensure_proxy() -> str | None:
    """Read proxy from environment or macOS system network settings if unset."""
    existing = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if existing:
        return existing
    if sys.platform != "darwin":
        return None
    try:
        out = subprocess.check_output(["scutil", "--proxy"], text=True, timeout=3)
    except Exception:
        return None
    enabled = re.search(r"HTTPEnable\s*:\s*1", out)
    host = re.search(r"HTTPProxy\s*:\s*(\S+)", out)
    port = re.search(r"HTTPPort\s*:\s*(\d+)", out)
    if enabled and host and port:
        proxy_url = f"http://{host.group(1)}:{port.group(1)}"
        os.environ.setdefault("HTTP_PROXY", proxy_url)
        os.environ.setdefault("HTTPS_PROXY", proxy_url)
        return proxy_url
    return None


def _write_private_file(path: Path, content: str) -> None:
    """Write sensitive token JSON with 0o600 permissions where supported."""
    if os.name == "posix":
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
    else:
        path.write_text(content, encoding="utf-8")


def get_youtube_client(config_dir: str | Path | None = None):
    """Return an authenticated YouTube Data API v3 client."""
    ensure_proxy()
    cfg_dir = resolve_config_dir(config_dir)
    cfg_dir.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        try:
            os.chmod(cfg_dir, 0o700)
        except OSError:
            pass

    client_secret = cfg_dir / "client_secret.json"
    token_file = cfg_dir / "token.json"
    if not client_secret.exists():
        raise FileNotFoundError(
            f"Missing OAuth client credentials at {client_secret}. "
            "Create a Desktop App OAuth client in Google Cloud Console (YouTube Data API v3) "
            "and save the downloaded JSON there."
        )

    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
            creds = flow.run_local_server(port=0, prompt="select_account")
        _write_private_file(token_file, creds.to_json())
    return build("youtube", "v3", credentials=creds)
