# Changelog

## 0.1.0 - 2026-12-17

Initial public release.

- Fetch all YouTube subscriptions and channel metadata with JSON and CSV backup (`yt-sub-cleaner fetch`).
- Check channel activity and Shorts ratio via zero-quota concurrent Atom RSS requests (`yt-sub-cleaner check-rss`).
- Bucket channels into review categories with optional Google Takeout `watch-history.json` integration (`yt-sub-cleaner classify`).
- Generate self-contained offline `review.html` dashboard with EN/ZH toggle and keyboard triage (`yt-sub-cleaner review`).
- Execute quota-safe daily unsubscribe batches with dry-run default and atomic per-call progress persistence (`yt-sub-cleaner unsubscribe`).
- Add offline `--demo` mode with 120 fictional channels (`yt-sub-cleaner demo`) and `launchd`/`cron` template helper (`yt-sub-cleaner schedule`).
