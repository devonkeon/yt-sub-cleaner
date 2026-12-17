# yt-sub-cleaner

Audit your YouTube subscriptions with zero-quota Atom RSS checks, triage them in an offline local HTML page, and unsubscribe in quota-safe daily batches.

[English](README.md) | [简体中文](README.zh-CN.md)

![yt-sub-cleaner demo](docs/demo.gif)

## Why I built this

My YouTube account had accumulated over 800 subscriptions over the years. Dozens of channels were dead or inactive for years, and others had pivoted entirely to Shorts. YouTube's web interface has no bulk cleanup view, and clicking through hundreds of channels manually is tedious.

Going straight to the YouTube Data API hits a second wall: the free tier gives you 10,000 quota units per day, and `subscriptions.delete` costs 50 units per channel. That caps you at 200 unsubscribes per day.

This tool splits the work so API quota is only spent where strictly necessary:

1. Fetch your subscription list once via the YouTube API (cheap list calls).
2. Check every channel's public Atom RSS feed (`https://www.youtube.com/feeds/videos.xml?channel_id=...`) concurrently at zero API quota cost.
3. Optionally merge your Google Takeout `watch-history.json` to see which active channels you have not watched in a year.
4. Review everything in a self-contained offline `review.html` file with keyboard shortcuts (`J`/`K`/`D`/`S`), then export `to_unsubscribe.json`.
5. Run `yt-sub-cleaner unsubscribe` in dry-run mode first, then `--apply` up to 190 channels per day with progress saved after every single call.

## Try it in 5 seconds (no API key needed)

You can inspect the dashboard and CLI workflow using a generated fictional dataset of 120 channels:

```bash
pip install git+https://github.com/devonkeon/yt-sub-cleaner.git
yt-sub-cleaner demo --open
```

This creates `./demo_out/review.html` (completely offline, using generated SVG avatars and synthetic `UC_DEMO_*` IDs) and runs a dry-run unsubscribe preview in your terminal.

## Installation

Requires Python 3.10 or newer.

```bash
git clone https://github.com/devonkeon/yt-sub-cleaner.git
cd yt-sub-cleaner
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Google Cloud OAuth setup (free tier, no billing required)

You only need your own OAuth desktop client file so the script talks directly to YouTube under your own quota. No billing account or credit card is needed.

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a free project.
2. Go to **APIs & Services -> Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Go to **Google Auth Platform -> Branding / Audience**, keep User Type as **External** and Publishing status as **Testing**, then add your Google account email under **Test users**.
4. Go to **Clients -> Create Client**, choose **Desktop app**, and download the JSON file.
5. Save it as `~/.config/yt-sub-cleaner/client_secret.json` (on macOS/Linux, run `chmod 600 ~/.config/yt-sub-cleaner/client_secret.json`).

## Full workflow

Run these steps from any working directory (artifacts are written to `./data` by default, or pass `--data-dir`):

```bash
# 1. Snapshot your subscriptions + JSON/CSV backup (opens browser for OAuth on first run)
yt-sub-cleaner fetch

# 2. Check recent uploads and Shorts ratio via public Atom feeds (0 API quota)
yt-sub-cleaner check-rss

# 3. Optional: place Google Takeout's watch-history.json into ./data/ before classifying
yt-sub-cleaner classify

# 4. Generate the offline review dashboard
yt-sub-cleaner review
```

Open `review.html` in any browser:

- Filter by bucket (`Dead / 404`, `Inactive >=1y`, `0 views (1y)`, `Shorts-heavy`, `6-12m idle`, `Watched often`), topic, or search text.
- Use `J` / `K` to move between channels, `D` to toggle unsubscribe, and `S` to mark keep. Progress stays in your browser's `localStorage`.
- Click **Export to_unsubscribe.json** when finished, and save or move it to `./data/to_unsubscribe.json` (or leave it in `~/Downloads/to_unsubscribe.json`).

Run the cleanup:

```bash
# Preview the first batch without modifying anything
yt-sub-cleaner unsubscribe

# Execute up to 190 deletes (9,500 / 10,000 daily units)
yt-sub-cleaner unsubscribe --apply --limit 190

# Optional: inspect keep vs drop breakdown across buckets, languages, and subscriber tiers
yt-sub-cleaner stats
```

If you have more than 190 channels queued, re-run `yt-sub-cleaner unsubscribe --apply` the next day after YouTube's quota resets at midnight Pacific Time. Completed and 404 channels are tracked atomically in `data/unsubscribe_progress.json`, so already-processed channels are skipped automatically.

To generate a daily macOS `launchd` plist or Linux `cron` entry using your local paths:

```bash
yt-sub-cleaner schedule --format launchd
yt-sub-cleaner schedule --format cron
```

## Limitations

- **Daily delete cap**: YouTube Data API v3's free quota is 10,000 units/day and each delete costs 50 units, which caps cleanup at ~190-200 channels per day unless you request a quota increase from Google.
- **RSS window & Shorts heuristic**: Public YouTube Atom feeds only return a channel's 15 most recent uploads. `shorts_ratio` is a best-effort heuristic checking `/shorts/` URLs and `#short` title tags across those 15 entries, so channels that hide Shorts from feeds or omit tags may be miscounted.
- **Avatar image requests in real data**: `review.html` keeps all logic and channel JSON local, though for real fetched subscriptions the browser still loads channel avatar `<img>` thumbnails over HTTPS from YouTube's CDN (`yt3.ggpht.com`). The `demo` dashboard uses inline SVG avatars and makes zero network requests.
- **Watch history requires Takeout**: The YouTube API does not expose personal watch history. To separate "active channels I actually watch" from "active channels I ignore", export `watch-history.json` from [Google Takeout](https://takeout.google.com/) and place it in `./data/`.
- **Manual OAuth setup**: Because Google restricts unverified third-party apps with write access to YouTube subscriptions, each user needs their own free Desktop OAuth JSON in Testing mode.
- **No silent deletions**: Nothing is unsubscribed unless you explicitly export `to_unsubscribe.json` and pass `--apply`.

## Development

```bash
pip install -e ".[dev]"
pytest -v
```

## License

MIT. See [LICENSE](LICENSE).
