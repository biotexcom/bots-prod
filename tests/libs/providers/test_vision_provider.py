"""VisionProvider add_dirs (fix-4 §4.5а) — settings-derived, never hardcoded
(grill §5.3a: a missed dir re-creates the disease with green tests)."""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock

from libs.providers.vision import vision_add_dirs


def _settings(base_url: str) -> MagicMock:
    s = MagicMock()
    s.lab.bot_api_base_url = base_url
    s.lab.bot_api_work_dir = Path("/var/lib/telegram-bot-api")
    return s


def test_add_dirs_cloud_mode_tempdir_only() -> None:
    assert vision_add_dirs(_settings("")) == (tempfile.gettempdir(),)


def test_add_dirs_local_bot_api_adds_work_dir() -> None:
    assert vision_add_dirs(_settings("http://localhost:8081")) == (
        tempfile.gettempdir(),
        "/var/lib/telegram-bot-api",
    )
