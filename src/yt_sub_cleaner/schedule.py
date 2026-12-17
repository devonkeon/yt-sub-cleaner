"""Generate ready-to-use launchd (macOS) or cron (Linux) daily batch templates."""

from __future__ import annotations

import shlex
import shutil
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from .config import resolve_config_dir, resolve_data_dir


def _validate_schedule_params(limit: int, hour: int, minute: int) -> None:
    if limit < 1:
        raise ValueError(f"limit must be >= 1, got {limit}")
    if not (0 <= hour <= 23):
        raise ValueError(f"hour must be 0..23, got {hour}")
    if not (0 <= minute <= 59):
        raise ValueError(f"minute must be 0..59, got {minute}")


def _build_command_argv(
    cli_bin: str | None,
    data_dir: str | Path | None,
    config_dir: str | Path | None,
    limit: int,
) -> tuple[list[str], Path]:
    if cli_bin:
        exe_argv = [cli_bin]
    else:
        which_bin = shutil.which("yt-sub-cleaner")
        exe_argv = [which_bin] if which_bin else [sys.executable, "-m", "yt_sub_cleaner.cli"]

    d_dir = resolve_data_dir(data_dir)
    c_dir = resolve_config_dir(config_dir)
    target_input = d_dir / "to_unsubscribe.json"
    argv = exe_argv + [
        "unsubscribe",
        "--apply",
        "--limit",
        str(limit),
        "--data-dir",
        str(d_dir),
        "--config-dir",
        str(c_dir),
        "--input",
        str(target_input),
    ]
    for item in argv:
        if "\n" in item or "\r" in item:
            raise ValueError("Schedule paths must not contain newline characters.")
    return argv, d_dir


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
    _validate_schedule_params(limit, hour, minute)
    args, d_dir = _build_command_argv(cli_bin, data_dir, config_dir, limit)
    log_out = str(d_dir / "launchd_stdout.log")
    log_err = str(d_dir / "launchd_stderr.log")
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
    _validate_schedule_params(limit, hour, minute)
    args, d_dir = _build_command_argv(cli_bin, data_dir, config_dir, limit)
    log_file = str(d_dir / "cron.log")
    cmd = " ".join(shlex.quote(a) for a in args)
    line = f"{minute} {hour} * * * {cmd} >> {shlex.quote(log_file)} 2>&1"
    return line.replace("%", "\\%")
