# yt-sub-cleaner

Find dead, stale, and Shorts-only channels in your YouTube subscriptions without spending API quota on feed checks, review them in a local HTML page, then unsubscribe in daily batches that fit the free quota.

[English](README.md) | [简体中文](README.zh-CN.md)

![yt-sub-cleaner demo](docs/demo.gif)

## Why I built this

My YouTube account had accumulated over 800 subscriptions over the years. Hundreds of those channels were closed, hadn't uploaded in years, or had switched entirely to Shorts. YouTube's web interface has no bulk cleanup view, so it was one click per channel.

Going straight to the YouTube Data API hits a second wall: the free tier gives you 10,000 quota units per day, and `subscriptions.delete` costs 50 units per call. That caps you at 200 deletes a day. The tool stops at 190 by default to leave room for the list calls.

So the tool only spends API quota on the two steps that need it:

1. Fetch your subscription list once via the YouTube API and save a JSON/CSV backup.
2. Check every channel's public Atom RSS feed (`https://www.youtube.com/feeds/videos.xml?channel_id=...`) concurrently (zero API quota).
3. Optionally merge your Google Takeout `watch-history.json` to flag active channels you have not watched in a year.
4. Triage everything in a local `review.html` file with keyboard shortcuts (`J`/`K`/`D`/`S`), then export `to_unsubscribe.json`.
5. Run `yt-sub-cleaner unsubscribe` (dry-run by default), then `--apply` up to 190 channels per day with progress written after every delete to `data/unsubscribe_progress.json`.

## Try it without an API key

You can inspect the dashboard and CLI output using a generated fictional dataset of 120 channels:

```bash
pip install git+https://github.com/devonkeon/yt-sub-cleaner.git
yt-sub-cleaner demo --open
```

This creates `./demo_out/review.html` (zero network requests, inline SVG avatars, synthetic `UC_DEMO_*` IDs) and runs a dry-run unsubscribe preview in your terminal.

## Installation

Requires Python 3.10 or newer.

```bash
git clone https://github.com/devonkeon/yt-sub-cleaner.git
cd yt-sub-cleaner
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

## Google Cloud OAuth setup (free tier, no billing required)

Your OAuth credentials stay on your own machine and run under your own Google Cloud project. No billing account or credit card is required.

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a free project.
2. Go to **APIs & Services -> Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Go to **Google Auth Platform -> Audience**, keep User Type as **External** and Publishing status as **Testing**, then add your Google account email under **Test users**.
4. Go to **Clients -> Create Client**, choose **Desktop app**, and download the JSON file.
5. Save it as `~/.config/yt-sub-cleaner/client_secret.json` (`chmod 600` on macOS/Linux). On first run, your browser opens to authorize and saves `token.json` (`0600`) in the same folder.

Note: In Google's **Testing** mode, OAuth refresh tokens expire after about 7 days. If a multi-day cleanup pauses with an auth error after a week, delete `~/.config/yt-sub-cleaner/token.json` and re-authorize once.

## Full workflow

Run these steps from a dedicated working directory (artifacts go into `./data` by default, or pass `--data-dir`):

```bash
# 1. Snapshot your subscriptions + JSON/CSV backup (opens browser for OAuth on first run)
yt-sub-cleaner fetch

# 2. Check recent uploads and Shorts ratio via public Atom feeds (0 API quota)
yt-sub-cleaner check-rss

# 3. Optional: place Google Takeout's watch-history.json into ./data/ before classifying
yt-sub-cleaner classify

# 4. Generate the local review dashboard
yt-sub-cleaner review
```

Open `review.html` in any browser:

- Filter by bucket (`Dead / 404`, `Inactive >=1y`, `0 views (1y)`, `Shorts-heavy`, `6-12m idle`, `Active / Other`, `Watched often`), topic, or search text.
- Use `J` / `K` to move between channels, `D` to toggle unsubscribe, and `S` to mark keep. Progress stays in your browser's `localStorage`.
- Click **Export to_unsubscribe.json** when finished and move it into `./data/to_unsubscribe.json`.

Run the cleanup:

```bash
# Preview the next batch without modifying anything
yt-sub-cleaner unsubscribe

# Execute up to 190 deletes (9,500 / 10,000 daily units)
yt-sub-cleaner unsubscribe --apply --limit 190

# Optional: inspect keep vs drop breakdown across buckets, languages, and subscriber tiers
yt-sub-cleaner stats
```

If you have more than 190 channels queued, re-run `yt-sub-cleaner unsubscribe --apply` the next day after YouTube's quota resets at midnight Pacific Time. Note that if you ran `fetch` on the same day, set `--limit` slightly lower (e.g. `180`) to stay inside the 10,000-unit daily ceiling.

To print a macOS `launchd` plist or Linux `cron` line with explicit `--data-dir`, `--config-dir`, and `--input` paths:

```bash
yt-sub-cleaner schedule --format launchd
yt-sub-cleaner schedule --format cron
```

## Safety

- **No silent deletions**: Nothing is unsubscribed unless you explicitly export `to_unsubscribe.json` and pass `--apply`. `--apply` refuses to fall back to `~/Downloads` or run against a mismatched `subs_raw.json`.
- **Keep `./data/` private**: `data/` holds your full subscription list, optional `watch-history.json`, and progress files. Never commit `./data/` or share it publicly.

## Limitations

- **190/day default cap**: YouTube Data API v3's free quota is 10,000 units/day and each delete costs 50 units (200/day theoretical max; `190` default).
- **RSS window and Shorts heuristic**: Public YouTube Atom feeds only return a channel's 15 most recent uploads. `shorts_ratio` is a heuristic checking `/shorts/` URLs and `#short` title tags across those 15 entries, so channels that hide Shorts from feeds or omit tags may be miscounted.
- **Avatar image requests in real data**: `review.html` keeps all logic and channel JSON local, though for real fetched subscriptions the browser loads channel avatar `<img>` thumbnails over HTTPS from YouTube's CDN (`yt3.ggpht.com` / `yt3.googleusercontent.com`). The `demo` dashboard uses inline SVG avatars and makes zero network requests.
- **Watch history requires Takeout**: The YouTube API does not expose personal watch history. To separate active channels you watch from active ones you ignore, export `watch-history.json` from [Google Takeout](https://takeout.google.com/) into `./data/`.
- **Manual OAuth setup**: Because Google restricts unverified third-party apps with write access to YouTube subscriptions, each user runs their own free Desktop OAuth client in Testing mode.

## Development

```bash
pip install -e ".[dev]"
pytest -v
```

## License

MIT. See [LICENSE](LICENSE).
