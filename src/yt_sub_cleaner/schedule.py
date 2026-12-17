"""Generate ready-to-use launchd (macOS) or cron (Linux) daily batch templates."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from .config import resolve_config_dir, resolve_data_dir


def render_launchd_plist(
    cli_bin: str | None = None,
    data_dir: str | Path | None = None,
    config_dir: str | Path | None = None,
    limit: int = 190,
    hour: int = 16,
    minute: int = 30,
    label: str = "com.yt-sub-cleaner.daily",
) -> str:
    """Render a macOS launchd plist for daily quota-safe unsubscribe runs."""
    exe = cli_bin or shutil.which("yt-sub-cleaner") or f"{sys.executable} -m yt_sub_cleaner.cli"
    d_dir = str(resolve_data_dir(data_dir))
    c_dir = str(resolve_config_dir(config_dir))
    log_out = str(Path(d_dir) / "launchd_stdout.log")
    log_err = str(Path(d_dir) / "launchd_stderr.log")

    args = exe.split() + [
        "unsubscribe",
        "--apply",
        "--limit",
        str(limit),
        "--data-dir",
        d_dir,
        "--config-dir",
        c_dir,
    ]
    args_xml = "\n".join(f"        <string>{escape(a)}</string>" for a in args)

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{escape(label)}</string>
    <key>ProgramArguments</key>
    <array>
{args_xml}
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>{hour}</integer>
        <key>Minute</key>
        <integer>{minute}</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>{escape(log_out)}</string>
    <key>StandardErrorPath</key>
    <string>{escape(log_err)}</string>
</dict>
</plist>
"""


def render_cron_line(
    cli_bin: str | None = None,
    data_dir: str | Path | None = None,
    config_dir: str | Path | None = None,
    limit: int = 190,
    hour: int = 16,
    minute: int = 30,
) -> str:
    """Render a crontab line for daily quota-safe unsubscribe runs."""
    exe = cli_bin or shutil.which("yt-sub-cleaner") or f"{sys.executable} -m yt_sub_cleaner.cli"
    d_dir = resolve_data_dir(data_dir)
    c_dir = resolve_config_dir(config_dir)
    log_file = d_dir / "cron.log"
    return (
        f'{minute} {hour} * * * "{exe}" unsubscribe --apply --limit {limit} '
        f'--data-dir "{d_dir}" --config-dir "{c_dir}" >> "{log_file}" 2>&1'
    )
