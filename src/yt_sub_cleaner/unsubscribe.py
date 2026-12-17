"""Safely unsubscribe in daily API quota batches with persistent progress."""

from __future__ import annotations

import json
import time
from pathlib import Path

from googleapiclient.errors import HttpError

from .config import get_youtube_client, resolve_data_dir


def load_targets(data_dir: Path, input_path: str | Path | None = None) -> list[dict]:
    """Load to_unsubscribe.json from --input, data_dir, or ~/Downloads."""
    if input_path is not None:
        p = Path(input_path).expanduser().resolve()
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        raise FileNotFoundError(f"Target file not found: {p}")
    for candidate in (data_dir / "to_unsubscribe.json", Path.home() / "Downloads" / "to_unsubscribe.json"):
        if candidate.exists():
            return json.loads(candidate.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        f"Could not find to_unsubscribe.json in {data_dir} or ~/Downloads. "
        "Export it from review.html or pass --input."
    )


def load_progress(progress_file: Path) -> dict:
    """Load completed/failed subscription IDs."""
    if progress_file.exists():
        return json.loads(progress_file.read_text(encoding="utf-8"))
    return {"done": [], "already_gone": [], "failed": {}}


def save_progress(progress_file: Path, prog: dict) -> None:
    """Persist progress atomically after every single API call."""
    tmp = progress_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(prog, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(progress_file)


_QUOTA_REASONS = ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded")


def run_unsubscribe(
    data_dir: str | Path | None = None,
    config_dir: str | Path | None = None,
    apply: bool = False,
    limit: int = 190,
    input_path: str | Path | None = None,
    delay_s: float = 0.25,
    youtube_client=None,
) -> dict:
    """Run dry-run or daily quota-limited unsubscribe batch."""
    if limit < 1:
        raise ValueError(f"limit must be >= 1, got {limit}")
    d_dir = resolve_data_dir(data_dir)
    d_dir.mkdir(parents=True, exist_ok=True)
    progress_file = d_dir / "unsubscribe_progress.json"

    targets = load_targets(d_dir, input_path=input_path)
    prog = load_progress(progress_file)
    finished = set(prog.get("done", [])) | set(prog.get("already_gone", []))
    pending = [t for t in targets if t["subscription_id"] not in finished]
    print(f"Total selected={len(targets)}, finished={len(finished)}, pending={len(pending)}")

    if not apply:
        batch_n = min(limit, len(pending))
        print(f"Dry-run: next batch would process up to {batch_n} channels ({batch_n * 50} quota units).")
        for t in pending[:15]:
            print(f"  - {t.get('title', '')} ({t.get('channel_id', '')})")
        return {"processed": 0, "pending": len(pending), "finished": len(finished), "quota_hit": False}

    youtube = youtube_client or get_youtube_client(config_dir)
    processed = 0
    quota_hit = False
    for item in pending[:limit]:
        sid = item["subscription_id"]
        title = item.get("title", sid)
        try:
            youtube.subscriptions().delete(id=sid).execute()
            prog["done"].append(sid)
            processed += 1
            print(f"[{processed}] Unsubscribed: {title}")
        except HttpError as err:
            reason = str(err)
            status = getattr(err.resp, "status", None)
            if status == 404:
                prog["already_gone"].append(sid)
                print(f"[skip 404] Already gone: {title}")
            elif any(tok in reason for tok in _QUOTA_REASONS):
                print(f"Quota reached after {processed} unsubscribes. Re-run tomorrow.")
                save_progress(progress_file, prog)
                quota_hit = True
                break
            else:
                prog["failed"][sid] = reason[:200]
                print(f"[error {status}] {title}")
        save_progress(progress_file, prog)
        if delay_s > 0:
            time.sleep(delay_s)

    finished_after = set(prog.get("done", [])) | set(prog.get("already_gone", []))
    remaining = sum(1 for t in targets if t["subscription_id"] not in finished_after)
    return {
        "processed": processed,
        "pending": remaining,
        "finished": len(finished_after),
        "quota_hit": quota_hit,
    }
