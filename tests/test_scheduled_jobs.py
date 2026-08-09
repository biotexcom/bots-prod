"""Drift-lock: the обзвон-lock sweep is scheduled at 00:01 Asia/Tashkent."""

from __future__ import annotations

from datetime import datetime
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from structlog.testing import capture_logs

from libs.core.timezone import TASHKENT
from libs.flows.topic_turns import TopicKey, TopicTurnConductor, TopicTurnQueue
from scheduled_jobs import (
    _run_observer_retry_once,
    _run_observer_watchman_once,
    all_jobs,
)

_KEY = TopicKey(chat_id=-100500, thread_id=7)


class _FakeContainer:
    """A stub of the APP container: callable → an async-CM request that resolves
    the observer deps from a type→mock map."""

    def __init__(self, mapping: dict[type, Any]) -> None:
        self._m = mapping

    def __call__(self) -> _FakeContainer:
        return self

    async def __aenter__(self) -> _FakeContainer:
        return self

    async def __aexit__(self, *_a: object) -> bool:
        return False

    async def get(self, t: type) -> Any:
        return self._m[t]


def _app(mapping: dict[type, Any]) -> FastAPI:
    app = MagicMock()
    app.state.dishka_container = _FakeContainer(mapping)
    return cast(FastAPI, app)


def test_obzvon_lock_sweep_runs_at_0001_tashkent() -> None:
    # all_jobs must not touch app at build time
    jobs = all_jobs(app=cast(FastAPI, object()))
    sweep = next(j for j in jobs if j.id == "obzvon-lock-sweep")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["hour"] == "0"
    assert fields["minute"] == "1"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"


def test_owner_chat_sweep_runs_every_15min_tashkent() -> None:
    jobs = all_jobs(app=cast(FastAPI, object()))
    sweep = next(j for j in jobs if j.id == "owner-chat-sweep")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["minute"] == "*/15"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"


def test_doctor_dispatch_sweep_runs_every_5min_tashkent() -> None:
    jobs = all_jobs(app=cast(FastAPI, object()))
    sweep = next(j for j in jobs if j.id == "doctor-dispatch-sweep")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["minute"] == "*/5"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"


def test_doctor_topic_sweep_runs_every_15min_tashkent() -> None:
    jobs = all_jobs(app=cast(FastAPI, object()))
    sweep = next(j for j in jobs if j.id == "doctor-topic-sweep")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["minute"] == "*/15"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"


def test_lab_orphan_sweep_runs_every_30min_tashkent() -> None:
    jobs = all_jobs(app=cast(FastAPI, object()))
    sweep = next(j for j in jobs if j.id == "lab-orphan-sweep")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["minute"] == "*/30"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"


def test_lab_send_watchman_runs_every_2min_tashkent() -> None:
    jobs = all_jobs(app=cast(FastAPI, object()))
    sweep = next(j for j in jobs if j.id == "lab-send-watchman")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["minute"] == "*/2"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"


# -- f8a §4.5: observer retry alarm + quiet-death watchman ---------------------


def test_observer_jobs_registered_with_their_cadence() -> None:
    jobs = {j.id: j for j in all_jobs(app=cast(FastAPI, object()))}
    assert {"observer-retry-alarm", "observer-watchman"} <= set(jobs)
    retry = {f.name: str(f) for f in jobs["observer-retry-alarm"].trigger.fields}
    assert retry["minute"] == "*"
    assert str(jobs["observer-retry-alarm"].trigger.timezone) == "Asia/Tashkent"
    watch = {f.name: str(f) for f in jobs["observer-watchman"].trigger.fields}
    assert watch["minute"] == "*/30"
    assert str(jobs["observer-watchman"].trigger.timezone) == "Asia/Tashkent"


async def test_retry_job_drives_conductor() -> None:
    conductor = AsyncMock()
    await _run_observer_retry_once(_app({TopicTurnConductor: conductor}))
    conductor.retry_pending.assert_awaited_once()


async def test_watchman_quiet_when_no_queues() -> None:
    queue = AsyncMock()
    queue.scan_pending.return_value = []
    with capture_logs() as logs:
        await _run_observer_watchman_once(_app({TopicTurnQueue: queue}))
    queue.heartbeat_at.assert_not_awaited()
    assert not any(e["event"] == "observer_watchman_stalled" for e in logs)


async def test_watchman_quiet_outside_working_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    queue = AsyncMock()
    queue.scan_pending.return_value = [_KEY]
    monkeypatch.setattr(
        "scheduled_jobs.now_tashkent",
        lambda: datetime(2026, 7, 17, 3, 0, tzinfo=TASHKENT),  # 03:00 — night
    )
    with capture_logs() as logs:
        await _run_observer_watchman_once(_app({TopicTurnQueue: queue}))
    queue.heartbeat_at.assert_not_awaited()  # returned before reading the heartbeat
    assert not any(e["event"] == "observer_watchman_stalled" for e in logs)


async def test_watchman_pages_on_stale_heartbeat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    queue = AsyncMock()
    queue.scan_pending.return_value = [_KEY]
    queue.heartbeat_at.return_value = datetime(2026, 7, 17, 10, 0, tzinfo=TASHKENT)
    monkeypatch.setattr(
        "scheduled_jobs.now_tashkent",
        lambda: datetime(2026, 7, 17, 15, 0, tzinfo=TASHKENT),  # 5 working hrs later
    )
    with capture_logs() as logs:
        await _run_observer_watchman_once(_app({TopicTurnQueue: queue}))
    assert any(e["event"] == "observer_watchman_stalled" for e in logs)


async def test_watchman_pages_when_heartbeat_never_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    queue = AsyncMock()
    queue.scan_pending.return_value = [_KEY]
    queue.heartbeat_at.return_value = None
    monkeypatch.setattr(
        "scheduled_jobs.now_tashkent",
        lambda: datetime(2026, 7, 17, 15, 0, tzinfo=TASHKENT),
    )
    with capture_logs() as logs:
        await _run_observer_watchman_once(_app({TopicTurnQueue: queue}))
    assert any(e["event"] == "observer_watchman_stalled" for e in logs)


# ---- fix 3 (owner 2026-08-09): the webhook watchdog ------------------------


def test_webhook_watchdog_runs_every_minute() -> None:
    job = next(j for j in all_jobs(cast(FastAPI, MagicMock())) if j.id == "webhook-watchdog")
    trig = job.trigger
    base = datetime(2026, 8, 9, 12, 0, 30, tzinfo=TASHKENT)
    nxt = trig.get_next_fire_time(None, base)
    assert nxt is not None and (nxt - base).total_seconds() <= 60


async def test_webhook_watchdog_reasserts_a_cleared_url() -> None:
    from aiogram import Bot

    from scheduled_jobs import _run_webhook_watchdog_once

    bot = AsyncMock(spec=Bot)
    bot.get_webhook_info.return_value = MagicMock(url="", pending_update_count=21)
    app = _app({Bot: bot})
    app.state.expected_webhook = ("https://x/webhook/telegram", "s", None, ["message"])
    with capture_logs() as logs:
        await _run_webhook_watchdog_once(app)
    bot.set_webhook.assert_awaited_once_with(
        "https://x/webhook/telegram",
        secret_token="s",
        ip_address=None,
        allowed_updates=["message"],
    )
    assert any(e["event"] == "webhook_lost_reasserted" for e in logs)


async def test_webhook_watchdog_is_quiet_when_url_matches() -> None:
    from aiogram import Bot

    from scheduled_jobs import _run_webhook_watchdog_once

    bot = AsyncMock(spec=Bot)
    bot.get_webhook_info.return_value = MagicMock(url="https://x/webhook/telegram")
    app = _app({Bot: bot})
    app.state.expected_webhook = ("https://x/webhook/telegram", "s", None, ["message"])
    await _run_webhook_watchdog_once(app)
    bot.set_webhook.assert_not_awaited()
