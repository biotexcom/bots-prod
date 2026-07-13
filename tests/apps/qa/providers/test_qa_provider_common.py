from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from apps.qa.providers.qa_provider import QAProvider
from libs.core.config import get_settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo


def test_qa_provider_attaches_uzbek_latin_common() -> None:
    # §4.23-H item 2: the QA assistant answers managers in Uzbek (its
    # CLAUDE.md §Language — «Uzbek → Uzbek, non-negotiable») and must carry
    # the Latin-script rule like every other Uzbek-writing surface. Pinned
    # by EQUALITY (ф1 lesson: an `any(...)` pin only guards the fragments
    # somebody remembered to name).
    get_settings.cache_clear()
    mgr = QAProvider().process_manager(
        get_settings(), MagicMock(), DialogRecorder(BrainDialogsRepo(MagicMock()))
    )
    assert [Path(c).name for c in mgr._common] == ["uzbek-latin.md"]
    # The rule's CONTENT reached the prompt, not merely its path.
    assert mgr._system_prompt is not None
    assert "Uzbek is written in Latin script" in mgr._system_prompt
