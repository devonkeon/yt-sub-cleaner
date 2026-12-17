"""Quantitatively summarize keep vs unsubscribe decisions across classified channels."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from .config import resolve_data_dir
from .unsubscribe import load_targets


def detect_lang(text: str) -> str:
    """Roughly classify primary script of channel title and video titles."""
    if re.search(r"[\u3040-\u30ff]", text):
        return "Japanese"
    if re.search(r"[\uac00-\ud7af]", text):
        return "Korean"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "Chinese"
    return "English/Other"


def bucket_stat(rows: list[dict], key_fn) -> list[tuple]:
    """Group rows by key_fn and compute total, keep, drop, and keep_rate."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[key_fn(r)].append(r)
    out = []
    for k, items in groups.items():
        drops = sum(1 for x in items if x["decision"] == "drop")
        keeps = len(items) - drops
        out.append((k, len(items), keeps, drops, round(keeps / len(items) * 100, 1)))
    return sorted(out, key=lambda x: (-x[4], -x[1]))


def print_table(title: str, stats: list[tuple]) -> None:
    """Print a compact summary table."""
    print(f"\n=== {title} ===")
    for k, n, keep, drop, rate in stats:
        print(f"  {str(k):24s} total={n:3d}  keep={keep:3d}  drop={drop:3d}  keep_rate={rate:5.1f}%")


def analyze_decisions(
    data_dir: str | Path | None = None,
    input_path: str | Path | None = None,
) -> Path:
    """Merge labels, save snapshot, and print quantitative decision patterns."""
    d_dir = resolve_data_dir(data_dir)
    classified_path = d_dir / "subs_classified.json"
    if not classified_path.exists():
        raise FileNotFoundError(f"Missing {classified_path}. Run 'yt-sub-cleaner classify' first.")

    subs = json.loads(classified_path.read_text(encoding="utf-8"))
    drops = load_targets(d_dir, input_path=input_path)
    drop_ids = {d["subscription_id"] for d in drops}
    for s in subs:
        s["decision"] = "drop" if s["subscription_id"] in drop_ids else "keep"
        sample_txt = s.get("title", "") + " " + " ".join(v.get("title", "") for v in s.get("recent_videos", [])[:3])
        s["lang"] = detect_lang(sample_txt)

    snap_path = d_dir / "subs_labeled_snapshot.json"
    snap_path.write_text(json.dumps(subs, ensure_ascii=False, indent=2), encoding="utf-8")
    total_keep = sum(1 for s in subs if s["decision"] == "keep")
    print(f"Saved labeled snapshot ({len(subs)} total: keep={total_keep}, drop={len(subs) - total_keep}) -> {snap_path}")

    print_table("By Bucket", bucket_stat(subs, lambda r: r["bucket"]))
    print_table("By Days Since Last Upload", bucket_stat(subs, lambda r: (
        "404/empty" if r.get("days_since_last") is None else
        "0-7d" if r["days_since_last"] <= 7 else
        "8-30d" if r["days_since_last"] <= 30 else
        "31-180d" if r["days_since_last"] <= 180 else
        "181-364d" if r["days_since_last"] < 365 else "365d+"
    )))
    print_table("By Shorts Ratio", bucket_stat(subs, lambda r: (
        "no_videos" if not r.get("recent_videos") else
        "0% shorts" if (r.get("shorts_ratio") or 0) == 0 else
        "1-49% shorts" if r["shorts_ratio"] < 0.5 else
        "50-69% shorts" if r["shorts_ratio"] < 0.7 else "70%+ shorts"
    )))
    print_table("By Subscribed Year", bucket_stat(subs, lambda r: (r.get("subscribed_at") or "unknown")[:4]))
    print_table("By Subscriber Tier", bucket_stat(subs, lambda r: (
        "<10k" if r.get("subscriber_count", 0) < 10_000 else
        "10k-100k" if r["subscriber_count"] < 100_000 else
        "100k-1M" if r["subscriber_count"] < 1_000_000 else "1M+"
    )))
    print_table("By Language", bucket_stat(subs, lambda r: r["lang"]))

    topic_rows = []
    for s in subs:
        for t in (s.get("topics") or ["(No Topic)"]):
            topic_rows.append({**s, "_topic": t})
    t_stats = [x for x in bucket_stat(topic_rows, lambda r: r["_topic"]) if x[1] >= 5]
    if t_stats:
        print_table("By Topic (n>=5)", t_stats)
    return snap_path
