"""Tests for offline review.html generation and XSS safety."""

from __future__ import annotations

import json

from yt_sub_cleaner.review import build_review_html


def test_build_review_html_escapes_script_closing_and_avoids_inline_onclick(tmp_path) -> None:
    payload = [
        {
            "subscription_id": "SUB_'\"<script>alert(1)</script>",
            "channel_id": "UC_'\"<img onerror=alert(1)>",
            "title": "Evil </script><script>alert(2)</script>",
            "description": "Line1\u2028Line2",
            "thumb": "javascript:alert(1)",
            "subscriber_count": 100,
            "days_since_last": 400,
            "bucket": "stale_1y",
            "topics": ["Tech"],
            "recent_videos": [{"title": "Vid </script>", "published": "2025-01-01"}],
        }
    ]
    (tmp_path / "subs_classified.json").write_text(json.dumps(payload), encoding="utf-8")
    out_html = build_review_html(tmp_path, output_path=tmp_path / "review.html")
    html = out_html.read_text(encoding="utf-8")

    # </script> from user data must be escaped in embedded JSON
    assert "</script><script>alert(2)" not in html
    assert "<\\/script>" in html
    # No inline onclick interpolation anywhere in template or JS
    assert "onclick=" not in html
    assert "DEFAULT_LANG = \"en\"" in html
