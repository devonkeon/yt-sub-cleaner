"""Offline fictional demo dataset generator for trying yt-sub-cleaner without API keys."""

from __future__ import annotations

import json
import random
import urllib.parse
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from .classify import classify_subscriptions
from .review import build_review_html
from .unsubscribe import run_unsubscribe

_PREFIXES = [
    "Northline", "Pixel Drift", "Quiet Synth", "Copper & Pine", "Lowkey",
    "Analog Bench", "Paperback", "Midwest", "Harbor", "Clockwork",
    "Small Batch", "Field Notes", "Mono", "Evening", "Backyard",
    "Silver Halide", "Slow Kitchen", "Trailhead", "Deep Focus", "Rainy Day",
]

_NOUNS = [
    "Woodworking", "Labs", "Archive", "Workshop", "Gardening",
    "Cycling", "Film Roll", "Cooking", "Electronics", "Book Club",
    "Sketchbook", "Repair", "Coffee", "Hiking", "Astronomy",
    "Audio", "Typecraft", "Pottery", "Bike Tours", "Code Notes",
]

_TOPICS = [
    "Technology", "Lifestyle (sociology)", "Hobby", "Food",
    "Music", "Film", "Video game culture", "Knowledge",
]

_VIDEO_PATTERNS = [
    "Restoring a 1978 bench grinder from scratch",
    "Why my Saturday morning espresso tasted sour",
    "Three months riding steel frames in winter rain",
    "Comparing two budget field recorders on a windy ridge",
    "Fixing a sticky shutter on an old rangefinder",
    "Small apartment workbench layout after one year",
    "Testing cheap hand planes vs vintage cast iron",
    "Weekend sourdough notes at 72% hydration",
]

_SHORT_PATTERNS = [
    "Quick 30s chisel edge check #shorts",
    "Wait for the solder joint #shorts",
    "One-minute garlic oil trick #shorts",
    "Did this vintage lens survive? #shorts",
    "Tiny shop jig you can build today #shorts",
]

_PALETTE = [
    ("#1b4d7e", "#eef4fb"), ("#067647", "#ecfdf3"), ("#b54708", "#fffaeb"),
    ("#5925dc", "#f4f3ff"), ("#9e165f", "#fdf2f8"), ("#344054", "#f2f4f7"),
]


def _svg_avatar(title: str, idx: int) -> str:
    """Create a deterministic offline inline SVG monogram avatar."""
    fg, bg = _PALETTE[idx % len(_PALETTE)]
    words = ["".join(ch for ch in w if ch.isalnum()) for w in title.split()]
    initials = "".join(w[0].upper() for w in words if w)[:2] or "YT"
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="88" height="88" viewBox="0 0 88 88">'
        f'<rect width="88" height="88" rx="44" fill="{bg}"/>'
        f'<text x="44" y="54" text-anchor="middle" font-family="system-ui,sans-serif" '
        f'font-size="30" font-weight="700" fill="{fg}">{xml_escape(initials)}</text></svg>'
    )
    return "data:image/svg+xml;utf8," + urllib.parse.quote(svg)


def generate_demo_dataset(seed: int = 42, count: int = 120, now: datetime | None = None) -> tuple[list[dict], list[dict]]:
    """Generate fictional enriched channels and fictional Takeout watch-history entries."""
    rng = random.Random(seed)
    ref_now = now or datetime.now(timezone.utc)
    channels: list[dict] = []
    watch_history: list[dict] = []

    used_names: set[str] = set()
    for i in range(1, count + 1):
        while True:
            name = f"{rng.choice(_PREFIXES)} {rng.choice(_NOUNS)}"
            if i > 20 and name in used_names:
                name = f"{name} #{i}"
            if name not in used_names:
                used_names.add(name)
                break

        cid = f"UC_DEMO_{i:04d}"
        sid = f"SUB_DEMO_{i:04d}"
        mod = i % 12
        if mod == 0:
            # Dead / 404 channels
            rss_status = "dead_404"
            days_ago = None
            channel_exists = False
            shorts_ratio = 0.0
            recent = []
        elif mod in {1, 2}:
            # Stale >= 1 year
            rss_status = "ok"
            days_ago = rng.randint(390, 1400)
            channel_exists = True
            shorts_ratio = 0.0
            recent = [
                {
                    "title": rng.choice(_VIDEO_PATTERNS),
                    "published": (ref_now - timedelta(days=days_ago + k * 45)).strftime("%Y-%m-%d"),
                    "is_short": False,
                }
                for k in range(4)
            ]
        elif mod in {3, 4}:
            # Shorts-heavy recent uploads (1-2 accidental views so bucket stays shorts_heavy)
            rss_status = "ok"
            days_ago = rng.randint(1, 25)
            channel_exists = True
            shorts_ratio = 0.88
            recent = [
                {
                    "title": rng.choice(_SHORT_PATTERNS if k < 7 else _VIDEO_PATTERNS),
                    "published": (ref_now - timedelta(days=days_ago + k * 3)).strftime("%Y-%m-%d"),
                    "is_short": k < 7,
                }
                for k in range(8)
            ]
            watch_history.append({
                "title": f"Watched {recent[0]['title']}",
                "subtitles": [{"name": name, "url": f"https://www.youtube.com/channel/{cid}"}],
                "time": (ref_now - timedelta(days=rng.randint(5, 90))).strftime("%Y-%m-%dT%H:%M:%SZ"),
            })
        elif mod == 5:
            # Low frequency (180-350d, 1 view in last year)
            rss_status = "ok"
            days_ago = rng.randint(190, 340)
            channel_exists = True
            shorts_ratio = 0.0
            recent = [
                {
                    "title": rng.choice(_VIDEO_PATTERNS),
                    "published": (ref_now - timedelta(days=days_ago + k * 90)).strftime("%Y-%m-%d"),
                    "is_short": False,
                }
                for k in range(3)
            ]
            watch_history.append({
                "title": f"Watched {recent[0]['title']}",
                "subtitles": [{"name": name, "url": f"https://www.youtube.com/channel/{cid}"}],
                "time": (ref_now - timedelta(days=rng.randint(5, 180))).strftime("%Y-%m-%dT%H:%M:%SZ"),
            })
        else:
            # Active channels (some watched often, some 1-2x, some never watched)
            rss_status = "ok"
            days_ago = rng.randint(1, 30)
            channel_exists = True
            shorts_ratio = round(rng.choice([0.0, 0.12, 0.25]), 2)
            recent = [
                {
                    "title": rng.choice(_VIDEO_PATTERNS),
                    "published": (ref_now - timedelta(days=days_ago + k * 10)).strftime("%Y-%m-%d"),
                    "is_short": False,
                }
                for k in range(5)
            ]
            if mod in {6, 7}:
                for w in range(rng.randint(4, 12)):
                    wt = ref_now - timedelta(days=rng.randint(1, 180))
                    watch_history.append({
                        "title": f"Watched {recent[0]['title']}",
                        "subtitles": [{"name": name, "url": f"https://www.youtube.com/channel/{cid}"}],
                        "time": wt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    })
            elif mod == 8:
                for w in range(rng.randint(1, 2)):
                    wt = ref_now - timedelta(days=rng.randint(1, 180))
                    watch_history.append({
                        "title": f"Watched {recent[0]['title']}",
                        "subtitles": [{"name": name, "url": f"https://www.youtube.com/channel/{cid}"}],
                        "time": wt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    })

        sub_date = (ref_now - timedelta(days=rng.randint(180, 2400))).strftime("%Y-%m-%dT12:00:00Z")
        row = {
            "subscription_id": sid,
            "channel_id": cid,
            "title": name,
            "description": f"Fictional demo channel covering {name.lower()} projects, builds, and notes.",
            "subscribed_at": sub_date,
            "thumb": _svg_avatar(name, i),
            "total_item_count": rng.randint(25, 420),
            "custom_url": f"@{name.lower().replace(' ', '').replace('#', '')}",
            "country": rng.choice(["US", "GB", "CA", "DE", "JP"]),
            "subscriber_count": rng.randint(3_200, 950_000),
            "video_count": 0 if rss_status == "dead_404" else rng.randint(18, 520),
            "topics": rng.sample(_TOPICS, k=2),
            "channel_exists": channel_exists,
            "rss_status": rss_status,
            "shorts_ratio": shorts_ratio,
            "recent_videos": recent,
        }
        if days_ago is not None:
            row["last_upload_at"] = (ref_now - timedelta(days=days_ago)).strftime("%Y-%m-%d")
            row["days_since_last"] = days_ago
            row["uploads_365d"] = 0 if days_ago >= 365 else rng.randint(2, 48)
        else:
            row["uploads_365d"] = 0
        channels.append(row)

    return channels, watch_history


def run_demo(
    out_dir: str | Path | None = None,
    open_browser: bool = False,
    default_lang: str = "en",
    force: bool = False,
) -> Path:
    """Generate fictional demo data, build review.html, and preview dry-run unsubscribe."""
    root = Path(out_dir).expanduser().resolve() if out_dir else (Path.cwd() / "demo_out").resolve()
    d_dir = root / "data"
    if not force and ((d_dir / "subs_raw.json").exists() or (d_dir / "auth_channel.json").exists()):
        raise FileExistsError(
            f"Refusing to overwrite existing subscription data in {d_dir}. "
            "Choose a separate --out directory or pass --force."
        )
    d_dir.mkdir(parents=True, exist_ok=True)

    channels, history = generate_demo_dataset()
    (d_dir / "subs_enriched.json").write_text(json.dumps(channels, ensure_ascii=False, indent=2), encoding="utf-8")
    (d_dir / "watch-history.json").write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")

    classify_subscriptions(d_dir)
    classified = json.loads((d_dir / "subs_classified.json").read_text(encoding="utf-8"))
    sample_drops = [
        {
            "subscription_id": row["subscription_id"],
            "channel_id": row["channel_id"],
            "title": row["title"],
            "bucket": row["bucket"],
        }
        for row in classified
        if row["bucket"] in {"dead", "stale_1y", "shorts_heavy"}
    ]
    (d_dir / "to_unsubscribe.json").write_text(json.dumps(sample_drops, ensure_ascii=False, indent=2), encoding="utf-8")

    html_path = build_review_html(d_dir, output_path=root / "review.html", default_lang=default_lang)
    run_unsubscribe(data_dir=d_dir, apply=False)

    if open_browser:
        webbrowser.open(html_path.as_uri())
    return html_path
