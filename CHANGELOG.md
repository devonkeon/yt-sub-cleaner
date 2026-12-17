# Changelog

## 0.1.0 - 2026-12-17

Initial public release.

- Fetch all YouTube subscriptions and channel metadata with JSON and CSV backup (`yt-sub-cleaner fetch`), including spreadsheet formula neutralization in exported CSV cells.
- Check channel activity and Shorts heuristic ratio via zero-quota concurrent Atom RSS requests (`yt-sub-cleaner check-rss`), with feed size caps and DTD/entity rejection.
- Bucket channels into review categories with optional Google Takeout `watch-history.json` integration (`yt-sub-cleaner classify`).
- Generate local bilingual `review.html` dashboard with keyboard triage (`J`/`K`/`D`/`S`), single-pass XSS-safe JSON embedding, and YouTube CDN avatar allowlisting (`yt-sub-cleaner review`).
- Execute daily quota-limited unsubscribe batches (`yt-sub-cleaner unsubscribe`) with dry-run default, account snapshot verification, file locking, and progress saved after every delete so interrupted runs resume cleanly.
- Add offline `demo` mode with 120 fictional channels (`yt-sub-cleaner demo`) and `launchd`/`cron` template helper (`yt-sub-cleaner schedule`).
