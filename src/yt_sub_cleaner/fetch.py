"""Fetch all YouTube subscriptions and channel metadata via YouTube Data API v3."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from .config import get_youtube_client, resolve_data_dir


def fetch_all_subscriptions(youtube) -> list[dict]:
    """Paginate through all subscriptions for the authorized channel."""
    subs: list[dict] = []
    seen_sids: set[str] = set()
    seen_tokens: set[str] = set()
    page_token = None
    while True:
        resp = (
            youtube.subscriptions()
            .list(
                mine=True,
                part="snippet,contentDetails",
                maxResults=50,
                pageToken=page_token,
            )
            .execute()
        )
        for item in resp.get("items", []):
            snip = item.get("snippet", {})
            cid = snip.get("resourceId", {}).get("channelId")
            sid = item.get("id")
            if not cid or not sid or sid in seen_sids:
                continue
            seen_sids.add(sid)
            subs.append(
                {
                    "subscription_id": sid,
                    "channel_id": cid,
                    "title": snip.get("title", ""),
                    "description": snip.get("description", ""),
                    "subscribed_at": snip.get("publishedAt", ""),
                    "thumb": snip.get("thumbnails", {}).get("default", {}).get("url", ""),
                    "total_item_count": item.get("contentDetails", {}).get("totalItemCount", 0),
                }
            )
        next_token = resp.get("nextPageToken")
        if not next_token or next_token in seen_tokens:
            break
        seen_tokens.add(next_token)
        page_token = next_token
    return subs


def enrich_channel_stats(youtube, subs: list[dict]) -> None:
    """Batch-fetch channel statistics and topic categories (50 per request)."""
    by_id = {s["channel_id"]: s for s in subs}
    cids = list(by_id.keys())
    for i in range(0, len(cids), 50):
        chunk = cids[i : i + 50]
        resp = (
            youtube.channels()
            .list(part="snippet,statistics,topicDetails", id=",".join(chunk))
            .execute()
        )
        for ch in resp.get("items", []):
            row = by_id.get(ch["id"])
            if not row:
                continue
            snip = ch.get("snippet", {})
            stats = ch.get("statistics", {})
            topics = ch.get("topicDetails", {}).get("topicCategories", [])
            row["custom_url"] = snip.get("customUrl", "")
            row["country"] = snip.get("country", "")
            row["subscriber_count"] = int(stats.get("subscriberCount", 0) or 0)
            row["video_count"] = int(stats.get("videoCount", 0) or 0)
            row["topics"] = [t.rsplit("/", 1)[-1].replace("_", " ") for t in topics]
            row["channel_exists"] = True


def _csv_safe(value: object) -> str:
    """Neutralize spreadsheet formula prefixes (=, +, -, @, tab, CR, LF)."""
    s = str(value if value is not None else "")
    if not s:
        return s
    stripped = s.lstrip(" \t\r\n\x0b\x0c")
    if s[0] in ("\t", "\r", "\n") or (stripped and stripped[0] in ("=", "+", "-", "@")):
        return "'" + s
    return s


def run_fetch(
    data_dir: str | Path | None = None,
    config_dir: str | Path | None = None,
    youtube_client=None,
) -> tuple[Path, Path]:
    """Authenticate, snapshot subscriptions to JSON and CSV backup."""
    d_dir = resolve_data_dir(data_dir)
    d_dir.mkdir(parents=True, exist_ok=True)
    youtube = youtube_client or get_youtube_client(config_dir)

    me = youtube.channels().list(mine=True, part="snippet,statistics").execute()
    my_items = me.get("items", [])
    if my_items:
        mine = my_items[0]
        print(f"Authorized channel: {mine['snippet']['title']} ({mine['id']})")
        (d_dir / "auth_channel.json").write_text(
            json.dumps(mine, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    subs = fetch_all_subscriptions(youtube)
    for s in subs:
        s.setdefault("channel_exists", False)
        s.setdefault("topics", [])
    enrich_channel_stats(youtube, subs)

    raw_path = d_dir / "subs_raw.json"
    raw_path.write_text(json.dumps(subs, ensure_ascii=False, indent=2), encoding="utf-8")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    csv_path = d_dir / f"subs_backup_{stamp}.csv"
    fields = [
        "channel_id",
        "subscription_id",
        "title",
        "custom_url",
        "subscribed_at",
        "subscriber_count",
        "video_count",
        "topics",
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for s in subs:
            row_out = {k: _csv_safe(s.get(k, "")) for k in fields if k != "topics"}
            row_out["topics"] = _csv_safe("|".join(s.get("topics", [])))
            writer.writerow(row_out)
    print(f"Saved {len(subs)} subscriptions -> {raw_path} & {csv_path}")
    return raw_path, csv_path
