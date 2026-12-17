"""Tests for quota-limited unsubscribe execution and progress persistence."""

from __future__ import annotations

import json
from types import SimpleNamespace

from googleapiclient.errors import HttpError

from yt_sub_cleaner.unsubscribe import run_unsubscribe


class _FakeDeleteCall:
    def __init__(self, handler, sid: str) -> None:
        self._handler = handler
        self._sid = sid

    def execute(self):
        return self._handler(self._sid)


class _FakeSubscriptionsResource:
    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[str] = []

    def delete(self, id: str):
        self.calls.append(id)
        return _FakeDeleteCall(self._handler, id)


class _FakeYouTube:
    def __init__(self, handler) -> None:
        self.resource = _FakeSubscriptionsResource(handler)

    def subscriptions(self):
        return self.resource


def _http_error(status: int, reason: str) -> HttpError:
    resp = SimpleNamespace(status=status, reason=reason)
    return HttpError(resp, reason.encode("utf-8"))


def test_unsubscribe_dry_run_makes_zero_api_calls(tmp_path) -> None:
    targets = [
        {"subscription_id": "S1", "channel_id": "UC1", "title": "Chan 1"},
        {"subscription_id": "S2", "channel_id": "UC2", "title": "Chan 2"},
    ]
    (tmp_path / "to_unsubscribe.json").write_text(json.dumps(targets), encoding="utf-8")
    fake = _FakeYouTube(lambda sid: None)
    res = run_unsubscribe(data_dir=tmp_path, apply=False, youtube_client=fake)
    assert res["processed"] == 0
    assert res["pending"] == 2
    assert fake.resource.calls == []


def test_unsubscribe_limit_404_and_quota_resume(tmp_path) -> None:
    targets = [
        {"subscription_id": "S1", "channel_id": "UC1", "title": "Chan 1"},
        {"subscription_id": "S2", "channel_id": "UC2", "title": "Chan 2"},
        {"subscription_id": "S3", "channel_id": "UC3", "title": "Chan 3"},
        {"subscription_id": "S4", "channel_id": "UC4", "title": "Chan 4"},
    ]
    (tmp_path / "to_unsubscribe.json").write_text(json.dumps(targets), encoding="utf-8")

    def handler_first(sid: str):
        if sid == "S2":
            raise _http_error(404, "Not Found")
        if sid == "S3":
            raise _http_error(403, "quotaExceeded")
        return {}

    fake1 = _FakeYouTube(handler_first)
    res1 = run_unsubscribe(data_dir=tmp_path, apply=True, limit=10, delay_s=0, youtube_client=fake1)
    assert res1["processed"] == 1
    assert res1["quota_hit"] is True
    assert res1["pending"] == 2  # S3 and S4 still pending

    # Second run resumes only S3 and S4, respecting --limit 1
    fake2 = _FakeYouTube(lambda sid: {})
    res2 = run_unsubscribe(data_dir=tmp_path, apply=True, limit=1, delay_s=0, youtube_client=fake2)
    assert fake2.resource.calls == ["S3"]
    assert res2["processed"] == 1
    assert res2["pending"] == 1


def test_unsubscribe_rejects_non_positive_limit_and_non_quota_403(tmp_path) -> None:
    import pytest

    targets = [{"subscription_id": "S1", "channel_id": "UC1", "title": "Chan 1"}]
    (tmp_path / "to_unsubscribe.json").write_text(json.dumps(targets), encoding="utf-8")

    with pytest.raises(ValueError):
        run_unsubscribe(data_dir=tmp_path, apply=True, limit=-1, youtube_client=_FakeYouTube(lambda sid: {}))

    fake = _FakeYouTube(lambda sid: (_ for _ in ()).throw(_http_error(403, "subscriptionForbidden")))
    res = run_unsubscribe(data_dir=tmp_path, apply=True, limit=10, delay_s=0, youtube_client=fake)
    assert res["quota_hit"] is False
    prog = json.loads((tmp_path / "unsubscribe_progress.json").read_text(encoding="utf-8"))
    assert "S1" in prog["failed"]


def test_unsubscribe_apply_refuses_mismatched_snapshot_and_downloads_fallback(tmp_path, monkeypatch) -> None:
    import pytest

    # Snapshot belongs to SUB_REAL, target belongs to SUB_OTHER
    (tmp_path / "subs_raw.json").write_text(json.dumps([{"subscription_id": "SUB_REAL"}]), encoding="utf-8")
    (tmp_path / "to_unsubscribe.json").write_text(json.dumps([{"subscription_id": "SUB_OTHER", "title": "Other"}]), encoding="utf-8")
    with pytest.raises(ValueError):
        run_unsubscribe(data_dir=tmp_path, apply=True, youtube_client=_FakeYouTube(lambda sid: {}))

    # --apply must not fall back to ~/Downloads
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    fake_home = tmp_path / "fake_home"
    (fake_home / "Downloads").mkdir(parents=True)
    (fake_home / "Downloads" / "to_unsubscribe.json").write_text(json.dumps([{"subscription_id": "S1"}]), encoding="utf-8")
    monkeypatch.setenv("HOME", str(fake_home))
    with pytest.raises(FileNotFoundError):
        run_unsubscribe(data_dir=empty_dir, apply=True, youtube_client=_FakeYouTube(lambda sid: {}))
