"""Drift-lock: the обзвон-lock sweep is scheduled at 00:01 Asia/Tashkent."""

from __future__ import annotations

from typing import cast

from fastapi import FastAPI

from scheduled_jobs import all_jobs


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
