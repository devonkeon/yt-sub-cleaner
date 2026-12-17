"""Command-line interface for yt-sub-cleaner."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .classify import classify_subscriptions
from .demo import run_demo
from .fetch import run_fetch
from .review import build_review_html
from .rss import run_rss_check
from .schedule import render_cron_line, render_launchd_plist
from .stats import analyze_decisions
from .unsubscribe import run_unsubscribe


def build_parser() -> argparse.ArgumentParser:
    """Construct top-level CLI parser."""
    parser = argparse.ArgumentParser(
        prog="yt-sub-cleaner",
        description="Audit YouTube subscriptions via zero-quota RSS, review offline, and unsubscribe within daily API limits.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="Snapshot subscriptions and channel metadata via YouTube API.")
    p_fetch.add_argument("--data-dir", help="Data directory (default: ./data or YT_SUB_CLEANER_DATA_DIR).")
    p_fetch.add_argument("--config-dir", help="OAuth config directory (default: ~/.config/yt-sub-cleaner).")

    p_rss = sub.add_parser("check-rss", help="Fetch public Atom RSS feeds concurrently (0 API quota).")
    p_rss.add_argument("--data-dir", help="Data directory.")
    p_rss.add_argument("--concurrency", type=int, default=25, help="Concurrent RSS requests (default: 25).")

    p_cls = sub.add_parser("classify", help="Bucket channels and optionally merge Takeout watch-history.json.")
    p_cls.add_argument("--data-dir", help="Data directory.")

    p_rev = sub.add_parser("review", help="Build self-contained offline review.html dashboard.")
    p_rev.add_argument("--data-dir", help="Data directory.")
    p_rev.add_argument("--out", help="Output HTML path (default: <data-dir>/../review.html).")
    p_rev.add_argument("--lang", choices=["en", "zh"], default="en", help="Initial dashboard language (default: en).")

    p_unsub = sub.add_parser("unsubscribe", help="Dry-run or apply daily quota-limited unsubscribes.")
    p_unsub.add_argument("--data-dir", help="Data directory.")
    p_unsub.add_argument("--config-dir", help="OAuth config directory.")
    p_unsub.add_argument("--input", help="Path to to_unsubscribe.json.")
    p_unsub.add_argument("--apply", action="store_true", help="Actually call subscriptions.delete().")
    p_unsub.add_argument("--limit", type=int, default=190, help="Max deletes per run (50 units each, default: 190).")

    p_stats = sub.add_parser("stats", help="Print quantitative summary of keep vs drop decisions.")
    p_stats.add_argument("--data-dir", help="Data directory.")
    p_stats.add_argument("--input", help="Path to to_unsubscribe.json.")

    p_demo = sub.add_parser("demo", help="Generate fictional data and offline review.html (no API key required).")
    p_demo.add_argument("--out", help="Output folder for demo data and review.html (default: ./demo_out).")
    p_demo.add_argument("--lang", choices=["en", "zh"], default="en", help="Initial dashboard language (default: en).")
    p_demo.add_argument("--open", action="store_true", help="Open generated review.html in default browser.")
    p_demo.add_argument("--force", action="store_true", help="Overwrite if target already contains fetched subscription data.")

    p_sched = sub.add_parser("schedule", help="Print a launchd plist or cron line for daily quota-safe runs.")
    p_sched.add_argument("--format", choices=["launchd", "cron"], default="launchd", help="Schedule template format.")
    p_sched.add_argument("--data-dir", help="Data directory.")
    p_sched.add_argument("--config-dir", help="OAuth config directory.")
    p_sched.add_argument("--limit", type=int, default=190, help="Daily delete limit (default: 190).")
    p_sched.add_argument("--hour", type=int, default=16, help="Local hour 0-23 (default: 16).")
    p_sched.add_argument("--minute", type=int, default=30, help="Local minute 0-59 (default: 30).")

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "fetch":
        run_fetch(data_dir=args.data_dir, config_dir=args.config_dir)
    elif args.command == "check-rss":
        run_rss_check(data_dir=args.data_dir, concurrency=args.concurrency)
    elif args.command == "classify":
        classify_subscriptions(data_dir=args.data_dir)
    elif args.command == "review":
        build_review_html(data_dir=args.data_dir, output_path=args.out, default_lang=args.lang)
    elif args.command == "unsubscribe":
        run_unsubscribe(
            data_dir=args.data_dir,
            config_dir=args.config_dir,
            apply=args.apply,
            limit=args.limit,
            input_path=args.input,
        )
    elif args.command == "stats":
        analyze_decisions(data_dir=args.data_dir, input_path=args.input)
    elif args.command == "demo":
        run_demo(out_dir=args.out, open_browser=args.open, default_lang=args.lang, force=args.force)
    elif args.command == "schedule":
        if args.format == "cron":
            print(render_cron_line(
                data_dir=args.data_dir, config_dir=args.config_dir,
                limit=args.limit, hour=args.hour, minute=args.minute,
            ))
        else:
            print(render_launchd_plist(
                data_dir=args.data_dir, config_dir=args.config_dir,
                limit=args.limit, hour=args.hour, minute=args.minute,
            ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
