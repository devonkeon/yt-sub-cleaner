"""Tests for subscription bucketing and optional Takeout watch-history merge."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from yt_sub_cleaner.classify import assign_bucket, classify_subscriptions, load_watch_stats


def test_assign_bucket_all_categories() -> None:
    assert assign_bucket({"rss_status": "dead_404", "channel_exists": True}, False) == "dead"
    assert assign_bucket({"rss_status": "ok", "channel_exists": False}, False) == "dead"
    assert assign_bucket({"rss_status": "empty", "video_count": 0, "channel_exists": True}, False) == "dead"
    assert assign_bucket({"rss_status": "ok", "days_since_last": 400, "channel_exists": True}, False) == "stale_1y"
    assert assign_bucket({"rss_status": "empty", "video_count": 5, "channel_exists": True}, False) == "stale_1y"
    assert assign_bucket({"rss_status": "ok", "days_since_last": 10, "watched_365d": 4, "channel_exists": True}, True) == "keep_likely"
    assert assign_bucket({"rss_status": "ok", "days_since_last": 10, "watched_365d": 0, "channel_exists": True}, True) == "unwatched_active"
    assert assign_bucket({
        "rss_status": "ok",
        "days_since_last": 5,
        "shorts_ratio": 0.85,
        "recent_videos": [{}] * 6,
        "channel_exists": True,
    }, False) == "shorts_heavy"
    assert assign_bucket({"rss_status": "ok", "days_since_last": 200, "channel_exists": True}, False) == "low_freq"
    assert assign_bucket({"rss_status": "ok", "days_since_last": 5, "channel_exists": True}, False) == "active_other"


def test_load_watch_stats_ignores_malformed_entries(tmp_path) -> None:
    now = datetime(2026, 12, 17, 0, 0, tzinfo=timezone.utc)
    hist = [
        {"subtitles": [{"url": "https://www.youtube.com/channel/UC_A"}], "time": "2026-12-01T10:00:00Z"},
        {"subtitles": [{"url": "https://www.youtube.com/channel/UC_A"}], "time": "2026-11-01T10:00:00Z"},
        {"subtitles": [{"url": "https://www.youtube.com/channel/UC_A"}], "time": "2020-01-01T10:00:00Z"},
        {"subtitles": [{"url": "https://www.youtube.com/channel/UC_BAD"}], "time": "not-a-timestamp"},
        {"subtitles": [None], "time": "2026-12-01T10:00:00Z"},
        "not-a-dict",
        {"subtitles": []},
    ]
    (tmp_path / "watch-history.json").write_text(json.dumps(hist), encoding="utf-8")
    has_hist, stats = load_watch_stats(tmp_path, now=now)
    assert has_hist is True
    assert stats["UC_A"]["watched_365d"] == 2
    assert stats["UC_A"]["last_watched_at"] == "2026-12-01"
    assert "UC_BAD" not in stats

    # Empty watch-history.json should not turn on has_history
    (tmp_path / "watch-history.json").write_text("[]", encoding="utf-8")
    has_hist_empty, stats_empty = load_watch_stats(tmp_path, now=now)
    assert has_hist_empty is False
    assert stats_empty == {}


def test_classify_subscriptions_end_to_end(tmp_path) -> None:
    enriched = [
        {"subscription_id": "S1", "channel_id": "UC_1", "rss_status": "dead_404", "channel_exists": False},
        {"subscription_id": "S2", "channel_id": "UC_2", "rss_status": "ok", "days_since_last": 12, "channel_exists": True},
    ]
    (tmp_path / "subs_enriched.json").write_text(json.dumps(enriched), encoding="utf-8")
    out = classify_subscriptions(tmp_path)
    classified = json.loads(out.read_text(encoding="utf-8"))
    assert classified[0]["bucket"] == "dead"
    assert classified[1]["bucket"] == "active_other"
