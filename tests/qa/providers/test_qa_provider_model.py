from __future__ import annotations

from unittest.mock import MagicMock

from libs.llm.engine.claude_process_manager import MODEL_OPUS
from qa.providers.qa_provider import QAProvider


def test_qa_process_manager_runs_on_opus() -> None:
    pm = QAProvider().process_manager(MagicMock(), MagicMock())
    assert pm._model == MODEL_OPUS  # budget-accepted owner decision 2026-06-16
