"""Drift-lock: the обзвон-lock sweep is scheduled at 00:01 Asia/Tashkent."""

from __future__ import annotations

from scheduled_jobs import all_jobs


def test_obzvon_lock_sweep_runs_at_0001_tashkent() -> None:
    jobs = all_jobs(app=object())  # all_jobs must not touch app at build time
    sweep = next(j for j in jobs if j.id == "obzvon-lock-sweep")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["hour"] == "0"
    assert fields["minute"] == "1"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"
