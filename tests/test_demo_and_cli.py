"""Tests for offline demo generation, stats summary, schedule templates, and CLI."""

from __future__ import annotations

import json

from yt_sub_cleaner.cli import main
from yt_sub_cleaner.demo import run_demo
from yt_sub_cleaner.schedule import render_cron_line, render_launchd_plist
from yt_sub_cleaner.stats import analyze_decisions


def test_demo_and_stats_are_self_contained_and_fictional(tmp_path) -> None:
    out_dir = tmp_path / "demo"
    html_path = run_demo(out_dir=out_dir, open_browser=False)
    assert html_path.exists()

    classified = json.loads((out_dir / "data" / "subs_classified.json").read_text(encoding="utf-8"))
    assert len(classified) == 120
    assert all(row["channel_id"].startswith("UC_DEMO_") for row in classified)
    assert all(row["thumb"].startswith("data:image/svg+xml") for row in classified)
    buckets = {row["bucket"] for row in classified}
    assert {"dead", "stale_1y", "shorts_heavy", "low_freq", "keep_likely", "unwatched_active"} <= buckets

    snap = analyze_decisions(data_dir=out_dir / "data")
    assert snap.exists()


def test_schedule_renderers(tmp_path) -> None:
    plist = render_launchd_plist(cli_bin="/usr/local/bin/yt-sub-cleaner", data_dir=tmp_path, config_dir=tmp_path)
    assert "<string>unsubscribe</string>" in plist
    assert "<string>--apply</string>" in plist

    cron = render_cron_line(cli_bin="/usr/local/bin/yt-sub-cleaner", data_dir=tmp_path, config_dir=tmp_path)
    assert "unsubscribe --apply --limit 190" in cron


def test_cli_demo_command(tmp_path) -> None:
    out_dir = tmp_path / "cli_demo"
    rc = main(["demo", "--out", str(out_dir)])
    assert rc == 0
    assert (out_dir / "review.html").exists()
