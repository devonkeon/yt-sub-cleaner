"""Tests for RSS Atom parsing and concurrent feed fetching."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

import httpx

from yt_sub_cleaner.rss import parse_feed, run_rss_check_async

SAMPLE_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Quick Lathe Tip #shorts</title>
    <link rel="alternate" href="https://www.youtube.com/shorts/abc123"/>
    <published>2026-12-10T10:00:00+00:00</published>
  </entry>
  <entry>
    <title>Full Workbench Build</title>
    <link rel="alternate" href="https://www.youtube.com/watch?v=xyz789"/>
    <published>2026-06-01T10:00:00+00:00</published>
  </entry>
</feed>
"""


def test_parse_feed_shorts_and_dates() -> None:
    now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
    parsed = parse_feed(SAMPLE_ATOM, now)
    assert parsed["rss_status"] == "ok"
    assert parsed["last_upload_at"] == "2026-12-10"
    assert parsed["days_since_last"] == 7
    assert parsed["uploads_365d"] == 2
    assert parsed["shorts_ratio"] == 0.5
    assert len(parsed["recent_videos"]) == 2
    assert parsed["recent_videos"][0]["is_short"] is True
    assert parsed["recent_videos"][1]["is_short"] is False


def test_parse_feed_empty_and_invalid_xml() -> None:
    now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
    empty = parse_feed('<feed xmlns="http://www.w3.org/2005/Atom"></feed>', now)
    assert empty["rss_status"] == "empty"
    assert empty["recent_videos"] == []

    bad = parse_feed("<not-valid-xml", now)
    assert bad["rss_status"] == "invalid_xml"
    assert bad["recent_videos"] == []

    dtd = parse_feed('<!DOCTYPE foo [<!ENTITY xxe "test">]><feed/>', now)
    assert dtd["rss_status"] == "invalid_xml"


def test_run_rss_check_handles_404_and_200(tmp_path) -> None:
    raw = [
        {"subscription_id": "S1", "channel_id": "UC_OK", "title": "Active"},
        {"subscription_id": "S2", "channel_id": "UC_404", "title": "Gone"},
    ]
    (tmp_path / "subs_raw.json").write_text(json.dumps(raw), encoding="utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        if "UC_404" in str(request.url):
            return httpx.Response(404)
        return httpx.Response(200, text=SAMPLE_ATOM)

    async def _run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await run_rss_check_async(data_dir=tmp_path, concurrency=2, client=client)

    out_path = asyncio.run(_run())
    enriched = json.loads(out_path.read_text(encoding="utf-8"))
    by_id = {x["channel_id"]: x for x in enriched}
    assert by_id["UC_OK"]["rss_status"] == "ok"
    assert by_id["UC_404"]["rss_status"] == "dead_404"
