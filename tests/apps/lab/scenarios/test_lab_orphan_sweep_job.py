"""Lab orphan-sweep scheduled job — the base_url gate (no local server → no sweep)
and the configurable work-dir root are honored. No DB / Bot needed (Settings only)."""

import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from dishka import Provider, Scope, make_async_container, provide

import apps.lab.services.lab_orphan_sweep as sweep_mod
from libs.core.config import LabBindingConfig, Settings
from scheduled_jobs import _run_lab_orphan_sweep_once

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


class _SettingsOnly(Provider):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings


def _app_with(settings: Settings) -> MagicMock:
    app = MagicMock()
    app.state.dishka_container = make_async_container(_SettingsOnly(settings))
    return app


async def test_orphan_sweep_job_skipped_without_local_server(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No local server (empty bot_api_base_url) → the sweep must not run at all
    # (cloud mode keeps no on-disk work dir to prune).
    called = False

    async def _spy(*, root: Path) -> None:
        nonlocal called
        called = True

    monkeypatch.setattr(sweep_mod, "run_orphan_sweep_once", _spy)
    bound = settings.model_copy(
        update={"lab": LabBindingConfig(bot_api_base_url="", bot_api_work_dir=tmp_path)}
    )
    app = _app_with(bound)
    try:
        await _run_lab_orphan_sweep_once(app)
    finally:
        await app.state.dishka_container.close()
    assert called is False


async def test_orphan_sweep_job_honors_configured_root(
    settings: Settings, tmp_path: Path
) -> None:
    # Local server configured → the sweep prunes the CONFIGURED work dir (proving
    # bot_api_work_dir is honored, not the hard-coded prod path).
    stale = tmp_path / "orphan.mp4"
    stale.write_bytes(b"x")
    os.utime(stale, (0, 0))  # epoch mtime → far older than max_age
    bound = settings.model_copy(
        update={
            "lab": LabBindingConfig(
                bot_api_base_url="http://localhost:8081", bot_api_work_dir=tmp_path
            )
        }
    )
    app = _app_with(bound)
    try:
        await _run_lab_orphan_sweep_once(app)
    finally:
        await app.state.dishka_container.close()
    assert not stale.exists()
