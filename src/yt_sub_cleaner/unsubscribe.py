"""Safely unsubscribe in daily API quota batches with persistent progress."""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
import time
from pathlib import Path

from googleapiclient.errors import HttpError

from .config import get_youtube_client, resolve_data_dir

_QUOTA_REASONS = ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded")


def load_targets(
    data_dir: Path,
    input_path: str | Path | None = None,
    allow_downloads_fallback: bool = True,
) -> list[dict]:
    """Load to_unsubscribe.json from --input, data_dir, or optionally ~/Downloads."""
    if input_path is not None:
        p = Path(input_path).expanduser().resolve()
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
        raise FileNotFoundError(f"Target file not found: {p}")
    candidates = [data_dir / "to_unsubscribe.json"]
    if allow_downloads_fallback:
        candidates.append(Path.home() / "Downloads" / "to_unsubscribe.json")
    for candidate in candidates:
        if candidate.exists():
            return json.loads(candidate.read_text(encoding="utf-8"))
    searched = " or ".join(str(c) for c in candidates)
    raise FileNotFoundError(
        f"Could not find to_unsubscribe.json ({searched}). "
        "Move the exported file into your data directory or pass --input."
    )


def _dedupe_targets(targets: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for item in targets:
        if not isinstance(item, dict) or not item.get("subscription_id"):
            continue
        sid = str(item["subscription_id"])
        if sid in seen:
            continue
        seen.add(sid)
        out.append(item)
    return out


def _verify_against_snapshot(data_dir: Path, targets: list[dict]) -> None:
    """If subs_raw.json exists, ensure target list belongs to the fetched account."""
    raw_path = data_dir / "subs_raw.json"
    if not raw_path.exists() or not targets:
        return
    raw_subs = json.loads(raw_path.read_text(encoding="utf-8"))
    known_sids = {s.get("subscription_id") for s in raw_subs if isinstance(s, dict)}
    if known_sids and not any(t["subscription_id"] in known_sids for t in targets):
        raise ValueError(
            f"None of the {len(targets)} target subscription IDs match {raw_path}. "
            "Check that you exported to_unsubscribe.json from the matching data directory."
        )


def load_progress(progress_file: Path) -> dict:
    """Load completed/failed subscription IDs."""
    if progress_file.exists():
        return json.loads(progress_file.read_text(encoding="utf-8"))
    return {"done": [], "already_gone": [], "failed": {}}


def save_progress(progress_file: Path, prog: dict) -> None:
    """Persist progress atomically via unique temp file after every API call."""
    if progress_file.is_symlink():
        raise PermissionError(f"Refusing to write progress to symlink: {progress_file}")
    fd, tmp_name = tempfile.mkstemp(dir=progress_file.parent, prefix=".progress_", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(prog, ensure_ascii=False, indent=2))
        os.replace(tmp_path, progress_file)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


@contextlib.contextmanager
def _batch_lock(data_dir: Path):
    """Prevent two concurrent --apply processes from racing on progress."""
    lock_path = data_dir / ".unsubscribe.lock"
    if os.name == "posix":
        import fcntl

        with lock_path.open("a+", encoding="utf-8") as fh:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError(f"Another unsubscribe batch is already running in {data_dir}.") from exc
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    else:
        yield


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

    raw_targets = load_targets(d_dir, input_path=input_path, allow_downloads_fallback=not apply)
    targets = _dedupe_targets(raw_targets)
    _verify_against_snapshot(d_dir, targets)

    if not apply:
        prog = load_progress(progress_file)
        finished = set(prog.get("done", [])) | set(prog.get("already_gone", []))
        pending = [t for t in targets if t["subscription_id"] not in finished]
        print(f"Total selected={len(targets)}, finished={len(finished)}, pending={len(pending)}")
        batch_n = min(limit, len(pending))
        print(f"Dry-run: next batch would process up to {batch_n} channels ({batch_n * 50} quota units).")
        for t in pending[:15]:
            print(f"  - {t.get('title', '')} ({t.get('channel_id', '')})")
        return {"processed": 0, "pending": len(pending), "finished": len(finished), "quota_hit": False}

    with _batch_lock(d_dir):
        prog = load_progress(progress_file)
        finished = set(prog.get("done", [])) | set(prog.get("already_gone", []))
        pending = [t for t in targets if t["subscription_id"] not in finished]
        print(f"Total selected={len(targets)}, finished={len(finished)}, pending={len(pending)}")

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
