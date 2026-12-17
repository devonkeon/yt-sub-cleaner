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

_NICHES = [
    {
        "topics": ["Hobby", "Craft"],
        "names": [
            "Northline Woodworking", "Sawdust & Chisels", "Maple Bench Studio",
            "Handplane Journal", "Copper & Pine Joinery", "Timber Frame Notes",
            "Dovetail Shed", "Oak & Brass Workshop", "Cedar Lathe Works",
            "Shop Apron Chronicles", "Bentwood Bench", "Plane Iron Guild",
            "Weekend Millwork", "Quarter-Sawn Garage",
        ],
        "videos": [
            "Restoring a 1978 bench plane from a flea market",
            "Fixing tear-out on curly maple drawer fronts",
            "Small apartment workbench layout after one year",
            "Hand-cut mortise and tenon joinery without a router",
            "Sharpening bevel-edge chisels on oilstones",
        ],
        "shorts": [
            "Quick 30s chisel edge check #shorts",
            "Tiny shop shooting board jig #shorts",
            "Why this hide glue joint failed #shorts",
            "One-minute card scraper burr trick #shorts",
        ],
    },
    {
        "topics": ["Food", "Lifestyle (sociology)"],
        "names": [
            "Slow Kitchen", "Cast Iron Notes", "Seventy-Two Hydration",
            "Harbor Pantry", "Sunday Broth", "Roast & Grind",
            "Simmer Club", "Neighborhood Bakery", "Copper Skillet",
            "Pantry Almanac", "Ferment Shelf", "Morning Pour-Over",
            "Corner Noodle Shop", "Seasoned Wok",
        ],
        "videos": [
            "Why my Saturday morning espresso tasted sour",
            "Weekend sourdough loaves at 72% hydration",
            "Three stocks you can freeze in ice cube trays",
            "Testing carbon steel pans vs seasoned cast iron",
            "Cold brew concentrate ratios for summer mornings",
        ],
        "shorts": [
            "One-minute garlic oil trick #shorts",
            "Why your omelet sticks to steel #shorts",
            "30-second knife honing check #shorts",
            "Quick scallion pancake fold #shorts",
        ],
    },
    {
        "topics": ["Technology", "Electronics"],
        "names": [
            "Analog Bench", "Soldering Iron Club", "Oscilloscope Diary",
            "Circuit Attic", "Quiet Synth Archive", "Field Recorder Notes",
            "Tape Loop Lab", "Breadboard Bench", "Retro Chip Repair",
            "Low-Noise Preamp", "Mono Audio Lab", "Serial Port Chronicles",
            "Clockwork Firmware", "Relay & Logic",
        ],
        "videos": [
            "Comparing two budget field recorders on a windy ridge",
            "Recapping a noisy 1984 cassette deck power supply",
            "Debugging I2C clock stretching with a logic analyzer",
            "Building a passive studio monitor controller",
            "Replacing corroded battery traces on an old synth",
        ],
        "shorts": [
            "Wait for the solder joint #shorts",
            "Measuring ripple with a 1x probe #shorts",
            "Tiny bench power supply mod #shorts",
            "Why this capacitor bulged #shorts",
        ],
    },
    {
        "topics": ["Film", "Photography"],
        "names": [
            "Silver Halide Roll", "Darkroom Timer", "Rangefinder Walks",
            "Medium Format Notes", "Rainy Street 35mm", "Bellows & Shutter",
            "Expired Film Archive", "Brass Lens Repair", "Contact Sheet Club",
            "Evening Tripod", "Foggy Pier Photo", "Manual Focus Daily",
            "Grain & Contrast", "Pinhole Journal",
        ],
        "videos": [
            "Fixing a sticky leaf shutter on an old rangefinder",
            "One year shooting black-and-white bulk film",
            "Scanning 120 negatives with a macro copy stand",
            "Why cheap light seals ruin vintage SLRs",
            "Testing two 50mm f/1.8 lenses at dusk",
        ],
        "shorts": [
            "Did this vintage lens survive? #shorts",
            "30-second light leak check #shorts",
            "Loading 35mm film in the dark #shorts",
            "Shutter speed tester in action #shorts",
        ],
    },
    {
        "topics": ["Cycling", "Outdoor recreation"],
        "names": [
            "Steel Frame Tours", "Gravel Milepost", "Trailhead Coffee",
            "Winter Commuter", "Rim Brake Club", "Ridge & Switchback",
            "Pannier Notes", "Fender & Dynamo", "Backroad Cadence",
            "Camp Stove Miles", "Harbor Bike Path", "Rain Jacket Review",
            "Alpine Pass Log", "Spoke & Hub",
        ],
        "videos": [
            "Three months riding steel frames in winter rain",
            "Rebuilding a hub dynamo wheel before a tour",
            "Packing two panniers for a four-day coastal ride",
            "Why wide slick tires rolled faster on chipseal",
            "Cleaning drivetrain wax after 600 wet miles",
        ],
        "shorts": [
            "Quick derailleur hanger check #shorts",
            "Tubeless plug fix in 20 seconds #shorts",
            "Dynamo headlight beam test #shorts",
            "Why your disc rotor squeaks #shorts",
        ],
    },
    {
        "topics": ["Hobby", "Gardening"],
        "names": [
            "Backyard Greenhouse", "Compost Turn", "Terracotta Shelf",
            "Heirloom Tomato Log", "Balcony Herbs", "Rain Barrel Notes",
            "Seed Tray Weekly", "Pruner & Twine", "Winter Cold Frame",
            "Fig Tree Patio", "Loam & Mulch", "Potting Shed",
            "Citrus Indoors", "Perennial Border",
        ],
        "videos": [
            "Starting tomato seedlings under cheap shop lights",
            "Fixing compacted clay soil with leaf mold",
            "Overwintering potted figs in an unheated garage",
            "Drip irrigation layout for raised cedar beds",
            "Pruning overgrown rosemary back to healthy wood",
        ],
        "shorts": [
            "Bottom-watering seedling trays #shorts",
            "30-second aphid soap spray #shorts",
            "When to pinch basil tops #shorts",
            "Checking compost pile temperature #shorts",
        ],
    },
    {
        "topics": ["Knowledge", "Literature"],
        "names": [
            "Paperback Margin", "Secondhand Spine", "Reading Desk",
            "Footnote Archive", "Index Card Notes", "Old Atlas Club",
            "Quiet Library", "Fountain Pen Ink", "Pocket Notebook",
            "Typecraft Press", "Letterpress Notes", "Bookbinding Bench",
            "Dictionary Shelf", "Used Bookstore",
        ],
        "videos": [
            "Rebinding a split paperback spine with linen tape",
            "How I organize reading notes on 4x6 index cards",
            "Comparing three waterproof black fountain pen inks",
            "Sorting through a box of 1960s pocket field guides",
            "Setting up a quiet reading lamp without glare",
        ],
        "shorts": [
            "Folding a pocket zine in 30s #shorts",
            "Why paper grain direction matters #shorts",
            "Quick nib alignment check #shorts",
            "Cleaning dried ink from a feed #shorts",
        ],
    },
    {
        "topics": ["Knowledge", "Astronomy"],
        "names": [
            "Dobsonian Nights", "Star Chart Log", "Backyard Eyepiece",
            "Lunar Sketchbook", "Clear Horizon", "Mount & Tripod",
            "Dark Sky Drive", "Solar Filter Notes", "Binocular Sky",
            "Dew Heater Bench", "Comet Watch", "Planetarium Desk",
            "Equatorial Club", "Zenith Logbook",
        ],
        "videos": [
            "Collimating an 8-inch Dobsonian in five minutes",
            "Why binoculars beat a cheap tripod telescope",
            "Sketching lunar craters at the eyepiece",
            "Building a 12V dew heater strap for winter nights",
            "Tracking Jupiter moons over four evenings",
        ],
        "shorts": [
            "Red flashlight night vision trick #shorts",
            "Quick finder scope alignment #shorts",
            "Moonrise through a 25mm Plossl #shorts",
            "Checking mirror dust safely #shorts",
        ],
    },
    {
        "topics": ["Video game culture", "Music"],
        "names": [
            "Pixel Drift Arcade", "Chiptune Cart", "CRT Scanline",
            "FM Synth Notes", "Gameboy Tracker", "Save Battery Club",
            "Midi Cable Box", "Soundfont Archive", "Joystick Microswitch",
            "Eight-Bit Sequencer", "Handheld Shell Mod", "Console Capacitor",
            "Drum Machine Log", "Tracker Module",
        ],
        "videos": [
            "Replacing a dead save battery on a 1995 cartridge",
            "Writing a four-channel chiptune track in one evening",
            "Adjusting CRT yoke convergence without guesswork",
            "Cleaning sticky arcade microswitches properly",
            "Sampling a toy keyboard into a hardware tracker",
        ],
        "shorts": [
            "30s FM bass patch from scratch #shorts",
            "Testing new arcade buttons #shorts",
            "Before and after CRT recapping #shorts",
            "Tiny handheld speaker upgrade #shorts",
        ],
    },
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

    pool: list[tuple[str, dict]] = []
    for niche in _NICHES:
        for name in niche["names"]:
            pool.append((name, niche))
    rng.shuffle(pool)

    for i in range(1, min(count, len(pool)) + 1):
        name, niche = pool[i - 1]
        cid = f"UC_DEMO_{i:04d}"
        sid = f"SUB_DEMO_{i:04d}"
        mod = i % 12
        if mod == 0:
            rss_status = "dead_404"
            days_ago = None
            channel_exists = False
            shorts_ratio = 0.0
            recent = []
        elif mod in {1, 2}:
            rss_status = "ok"
            days_ago = rng.randint(390, 1400)
            channel_exists = True
            shorts_ratio = 0.0
            titles = rng.sample(niche["videos"], k=4)
            recent = [
                {
                    "title": titles[k],
                    "published": (ref_now - timedelta(days=days_ago + k * 45)).strftime("%Y-%m-%d"),
                    "is_short": False,
                }
                for k in range(4)
            ]
        elif mod in {3, 4}:
            rss_status = "ok"
            days_ago = rng.randint(1, 25)
            channel_exists = True
            shorts_ratio = 0.88
            recent = [
                {
                    "title": rng.choice(niche["shorts"] if k < 7 else niche["videos"]),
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
            rss_status = "ok"
            days_ago = rng.randint(190, 340)
            channel_exists = True
            shorts_ratio = 0.0
            titles = rng.sample(niche["videos"], k=3)
            recent = [
                {
                    "title": titles[k],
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
            rss_status = "ok"
            days_ago = rng.randint(1, 30)
            channel_exists = True
            shorts_ratio = round(rng.choice([0.0, 0.12, 0.25]), 2)
            titles = rng.sample(niche["videos"], k=5)
            recent = [
                {
                    "title": titles[k],
                    "published": (ref_now - timedelta(days=days_ago + k * 10)).strftime("%Y-%m-%d"),
                    "is_short": False,
                }
                for k in range(5)
            ]
            if mod in {6, 7}:
                for _ in range(rng.randint(4, 12)):
                    wt = ref_now - timedelta(days=rng.randint(1, 180))
                    watch_history.append({
                        "title": f"Watched {recent[0]['title']}",
                        "subtitles": [{"name": name, "url": f"https://www.youtube.com/channel/{cid}"}],
                        "time": wt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    })
            elif mod == 8:
                for _ in range(rng.randint(1, 2)):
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
            "description": f"Fictional demo channel ({niche['topics'][0].lower()}).",
            "subscribed_at": sub_date,
            "thumb": _svg_avatar(name, i),
            "total_item_count": rng.randint(25, 420),
            "custom_url": f"@{name.lower().replace(' ', '').replace('&', '')}",
            "country": rng.choice(["US", "GB", "CA", "DE", "JP"]),
            "subscriber_count": rng.randint(3_200, 950_000),
            "video_count": 0 if rss_status == "dead_404" else rng.randint(18, 520),
            "topics": list(niche["topics"]),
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
    raw_root = Path(out_dir).expanduser() if out_dir else (Path.cwd() / "demo_out")
    if raw_root.is_symlink():
        raise PermissionError(f"Refusing symlink demo output directory: {raw_root}")
    root = raw_root.resolve()
    d_dir = root / "data"
    if d_dir.is_symlink():
        raise PermissionError(f"Refusing symlink data directory: {d_dir}")

    protected_targets = [
        d_dir / "subs_raw.json",
        d_dir / "auth_channel.json",
        d_dir / "watch-history.json",
        d_dir / "subs_enriched.json",
        d_dir / "subs_classified.json",
        d_dir / "to_unsubscribe.json",
        root / "review.html",
    ]
    for target in protected_targets:
        if target.is_symlink():
            raise PermissionError(f"Refusing symlink target: {target}")
        if not force and target.exists():
            raise FileExistsError(
                f"Refusing to overwrite existing file {target}. "
                "Choose an empty --out directory or pass --force."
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
