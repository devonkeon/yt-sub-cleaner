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
    assert all("#" not in row["title"] for row in classified)
    buckets = {row["bucket"] for row in classified}
    assert {"dead", "stale_1y", "shorts_heavy", "low_freq", "keep_likely", "unwatched_active"} <= buckets

    snap = analyze_decisions(data_dir=out_dir / "data")
    assert snap.exists()


def test_schedule_renderers(tmp_path) -> None:
    import pytest

    spaced_bin = "/tmp/My Tools/bin/yt-sub-cleaner"
    plist = render_launchd_plist(cli_bin=spaced_bin, data_dir=tmp_path, config_dir=tmp_path)
    assert f"<string>{spaced_bin}</string>" in plist
    assert "<string>unsubscribe</string>" in plist
    assert "<string>--apply</string>" in plist

    unsafe_dir = tmp_path / "$(touch pwned)" / "100%safe"
    cron = render_cron_line(cli_bin=spaced_bin, data_dir=unsafe_dir, config_dir=tmp_path)
    assert "unsubscribe --apply --limit 190" in cron
    assert "'/tmp/My Tools/bin/yt-sub-cleaner'" in cron
    assert "100\\%safe" in cron

    with pytest.raises(ValueError):
        render_launchd_plist(limit=0, data_dir=tmp_path, config_dir=tmp_path)
    with pytest.raises(ValueError):
        render_cron_line(hour=25, data_dir=tmp_path, config_dir=tmp_path)
    with pytest.raises(ValueError):
        render_cron_line(data_dir="/tmp/bad\npath", config_dir=tmp_path)


def test_csv_formula_neutralization(tmp_path) -> None:
    from yt_sub_cleaner.fetch import _csv_safe

    assert _csv_safe("=CMD()") == "'=CMD()"
    assert _csv_safe("  +1+1") == "'  +1+1"
    assert _csv_safe("\n=CMD()") == "'\n=CMD()"
    assert _csv_safe("Normal Title") == "Normal Title"


def test_demo_refuses_to_overwrite_real_fetched_data(tmp_path) -> None:
    import pytest

    (tmp_path / "data").mkdir(parents=True)
    (tmp_path / "data" / "watch-history.json").write_text("[]", encoding="utf-8")
    with pytest.raises(FileExistsError):
        run_demo(out_dir=tmp_path, force=False)
    html_path = run_demo(out_dir=tmp_path, force=True)
    assert html_path.exists()


def test_cli_demo_command(tmp_path) -> None:
    out_dir = tmp_path / "cli_demo"
    rc = main(["demo", "--out", str(out_dir)])
    assert rc == 0
    assert (out_dir / "review.html").exists()
