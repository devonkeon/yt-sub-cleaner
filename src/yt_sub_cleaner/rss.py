"""Concurrently fetch YouTube channel Atom RSS feeds to inspect upload activity."""

from __future__ import annotations

import asyncio
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .config import ensure_proxy, resolve_data_dir

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}
MAX_FEED_BYTES = 2 * 1024 * 1024


def _parse_iso(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def parse_feed(xml_text: str, now: datetime) -> dict:
    """Extract recent upload dates, titles, and Shorts counts from Atom XML."""
    if len(xml_text.encode("utf-8", errors="ignore")) > MAX_FEED_BYTES or "<!DOCTYPE" in xml_text or "<!ENTITY" in xml_text:
        return {"rss_status": "invalid_xml", "recent_videos": [], "uploads_365d": 0, "shorts_ratio": 0.0}
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return {"rss_status": "invalid_xml", "recent_videos": [], "uploads_365d": 0, "shorts_ratio": 0.0}

    entries = root.findall("atom:entry", ATOM_NS)
    videos = []
    uploads_365d = 0
    shorts_count = 0
    latest_dt: datetime | None = None
    latest_raw = ""

    for entry in entries[:15]:
        title = (entry.findtext("atom:title", "", ATOM_NS) or "").strip()
        pub_raw = (entry.findtext("atom:published", "", ATOM_NS) or "").strip()
        link_el = entry.find("atom:link[@rel='alternate']", ATOM_NS)
        href = link_el.attrib.get("href", "") if link_el is not None else ""
        is_short = "/shorts/" in href or "#short" in title.lower()
        if is_short:
            shorts_count += 1
        pub_dt = _parse_iso(pub_raw)
        if pub_dt is not None:
            if (now - pub_dt).days <= 365:
                uploads_365d += 1
            if latest_dt is None or pub_dt > latest_dt:
                latest_dt = pub_dt
                latest_raw = pub_raw
        videos.append({"title": title, "published": pub_raw[:10], "is_short": is_short})

    if not videos:
        return {"rss_status": "empty", "recent_videos": [], "uploads_365d": 0, "shorts_ratio": 0.0}

    result = {
        "rss_status": "ok",
        "uploads_365d": uploads_365d,
        "shorts_ratio": round(shorts_count / len(videos), 2),
        "recent_videos": videos[:8],
    }
    if latest_dt is not None:
        result["last_upload_at"] = latest_raw[:10]
        result["days_since_last"] = max(0, (now - latest_dt).days)
    return result


async def fetch_one(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    sub: dict,
    now: datetime,
) -> dict:
    """Fetch and parse one channel's Atom RSS feed with retry."""
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={sub['channel_id']}"
    async with sem:
        for attempt in range(2):
            try:
                async with client.stream("GET", url) as resp:
                    if resp.status_code == 404:
                        return {**sub, "rss_status": "dead_404", "recent_videos": []}
                    if resp.status_code == 200:
                        chunks = bytearray()
                        async for chunk in resp.aiter_bytes():
                            chunks.extend(chunk)
                            if len(chunks) > MAX_FEED_BYTES:
                                return {**sub, "rss_status": "invalid_xml", "recent_videos": []}
                        return {**sub, **parse_feed(chunks.decode("utf-8", errors="replace"), now)}
            except Exception:
                if attempt == 0:
                    await asyncio.sleep(0.5)
        return {**sub, "rss_status": "error", "recent_videos": []}


async def run_rss_check_async(
    data_dir: str | Path | None = None,
    concurrency: int = 25,
    client: httpx.AsyncClient | None = None,
) -> Path:
    """Check all channels in subs_raw.json and write subs_enriched.json."""
    ensure_proxy()
    d_dir = resolve_data_dir(data_dir)
    raw_path = d_dir / "subs_raw.json"
    if not raw_path.exists():
        raise FileNotFoundError(f"Missing {raw_path}. Run 'yt-sub-cleaner fetch' first.")
    subs = json.loads(raw_path.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    sem = asyncio.Semaphore(max(1, concurrency))

    if client is not None:
        tasks = [fetch_one(client, sem, sub, now) for sub in subs]
        enriched = await asyncio.gather(*tasks)
    else:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as owned_client:
            tasks = [fetch_one(owned_client, sem, sub, now) for sub in subs]
            enriched = await asyncio.gather(*tasks)

    out_path = d_dir / "subs_enriched.json"
    out_path.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
    dead = sum(1 for x in enriched if x.get("rss_status") == "dead_404")
    stale = sum(1 for x in enriched if (x.get("days_since_last") or 0) >= 365)
    errors = sum(1 for x in enriched if x.get("rss_status") in {"error", "invalid_xml"})
    print(f"RSS check complete ({len(enriched)} total): dead_404={dead}, >=365d_stale={stale}, errors={errors}")
    return out_path


def run_rss_check(data_dir: str | Path | None = None, concurrency: int = 25) -> Path:
    """Synchronous entry point for checking channel RSS feeds."""
    return asyncio.run(run_rss_check_async(data_dir=data_dir, concurrency=concurrency))
