"""Runtime configuration, proxy detection, and YouTube OAuth client setup."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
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


def _parse_scutil_proxy(out: str, prefix: str) -> str | None:
    enabled = re.search(rf"{prefix}Enable\s*:\s*1", out)
    host = re.search(rf"{prefix}Proxy\s*:\s*(\S+)", out)
    port = re.search(rf"{prefix}Port\s*:\s*(\d+)", out)
    if enabled and host and port:
        return f"http://{host.group(1)}:{port.group(1)}"
    return None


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
    https_url = _parse_scutil_proxy(out, "HTTPS")
    http_url = _parse_scutil_proxy(out, "HTTP")
    if http_url and not (os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")):
        os.environ["HTTP_PROXY"] = http_url
    chosen = https_url or http_url
    if chosen:
        os.environ.setdefault("HTTPS_PROXY", chosen)
    return chosen


def _write_private_file(path: Path, content: str) -> None:
    """Atomically write sensitive token JSON with 0o600 permissions on POSIX."""
    if path.is_symlink():
        raise PermissionError(f"Refusing to write credentials to symlink: {path}")
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def get_youtube_client(config_dir: str | Path | None = None):
    """Return an authenticated YouTube Data API v3 client."""
    ensure_proxy()
    cfg_dir = resolve_config_dir(config_dir)
    if cfg_dir.is_symlink():
        raise PermissionError(f"Refusing symlink config directory: {cfg_dir}")
    existed = cfg_dir.exists()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    if not existed and os.name == "posix":
        os.chmod(cfg_dir, 0o700)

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
        if token_file.is_symlink():
            raise PermissionError(f"Refusing symlink token file: {token_file}")
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
            creds = flow.run_local_server(port=0, prompt="select_account")
        _write_private_file(token_file, creds.to_json())
    return build("youtube", "v3", credentials=creds)
