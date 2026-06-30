from __future__ import annotations

from unittest.mock import MagicMock

from apps.qa.providers.qa_provider import QAProvider
from libs.core.config import get_settings
from libs.llm.engine.claude_process_manager import MODEL_OPUS


def test_qa_process_manager_runs_on_opus() -> None:
    # Real settings: the provider now reads the in-repo ai/ brain at construction.
    get_settings.cache_clear()
    pm = QAProvider().process_manager(get_settings(), MagicMock())
    assert pm._model == MODEL_OPUS  # budget-accepted owner decision 2026-06-16
