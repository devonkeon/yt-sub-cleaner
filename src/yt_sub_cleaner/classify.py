"""Merge optional Google Takeout watch-history.json and assign cleanup buckets."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import resolve_data_dir


def load_watch_stats(
    data_dir: str | Path | None = None,
    now: datetime | None = None,
) -> tuple[bool, dict[str, dict]]:
    """Parse Google Takeout watch-history.json if placed in data_dir."""
    d_dir = resolve_data_dir(data_dir)
    hist_path = d_dir / "watch-history.json"
    if not hist_path.exists():
        return False, {}
    ref_now = now or datetime.now(timezone.utc)
    cutoff = ref_now - timedelta(days=365)
    raw = json.loads(hist_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return False, {}
    stats: dict[str, dict] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        subs = item.get("subtitles") or []
        if not isinstance(subs, list) or not subs or not isinstance(subs[0], dict):
            continue
        url = subs[0].get("url", "")
        if not isinstance(url, str) or "/channel/" not in url:
            continue
        cid = url.rstrip("/").rsplit("/channel/", 1)[-1].split("?")[0].split("#")[0].split("/")[0]
        if not cid:
            continue
        t_raw = item.get("time", "")
        if not isinstance(t_raw, str):
            continue
        try:
            dt = datetime.fromisoformat(t_raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        entry = stats.setdefault(cid, {"watched_365d": 0, "last_watched_at": ""})
        if t_raw[:10] > entry["last_watched_at"]:
            entry["last_watched_at"] = t_raw[:10]
        if dt >= cutoff:
            entry["watched_365d"] += 1
    return bool(stats), stats


def assign_bucket(row: dict, has_history: bool) -> str:
    """Categorize a channel into a review bucket."""
    status = row.get("rss_status")
    days = row.get("days_since_last")
    if status == "dead_404" or not row.get("channel_exists", True):
        return "dead"
    if status == "empty" and row.get("video_count", 0) == 0:
        return "dead"
    if (days is not None and days >= 365) or status == "empty":
        return "stale_1y"
    if has_history and (row.get("watched_365d") or 0) >= 3:
        return "keep_likely"
    if has_history and (row.get("watched_365d") or 0) == 0:
        return "unwatched_active"
    if (row.get("shorts_ratio") or 0) >= 0.7 and len(row.get("recent_videos", [])) >= 5:
        return "shorts_heavy"
    if days is not None and days >= 180:
        return "low_freq"
    return "active_other"


def classify_subscriptions(
    data_dir: str | Path | None = None,
    now: datetime | None = None,
) -> Path:
    """Classify subscriptions from subs_enriched.json and write subs_classified.json."""
    d_dir = resolve_data_dir(data_dir)
    enriched_path = d_dir / "subs_enriched.json"
    if not enriched_path.exists():
        raise FileNotFoundError(f"Missing {enriched_path}. Run 'yt-sub-cleaner check-rss' first.")
    subs = json.loads(enriched_path.read_text(encoding="utf-8"))
    has_history, watch_stats = load_watch_stats(d_dir, now=now)
    counts: Counter[str] = Counter()
    for row in subs:
        w = watch_stats.get(row["channel_id"], {})
        row["watched_365d"] = w.get("watched_365d", None if not has_history else 0)
        row["last_watched_at"] = w.get("last_watched_at", "")
        row["bucket"] = assign_bucket(row, has_history)
        counts[row["bucket"]] += 1

    out_path = d_dir / "subs_classified.json"
    out_path.write_text(json.dumps(subs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Classified {len(subs)} channels (watch_history={has_history}):")
    for k, v in counts.most_common():
        print(f"  {k}: {v}")
    return out_path
