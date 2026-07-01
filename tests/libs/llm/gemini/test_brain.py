from __future__ import annotations

from libs.core.config import Settings
from libs.llm.engine.claude_process_manager import _read_brain


def _brain() -> str:
    s = Settings(
        bot_token="x",
        database_url="postgresql://localhost/test",
        debug=True,
        _env_file=None,
    )
    return _read_brain(s.gemini_reviewer_project_path, common=())


def test_brain_loads_nonempty() -> None:
    assert _brain().strip()


def test_brain_carries_review_discipline_anchors() -> None:
    brain = _brain()
    # Anchors from design §4.2 — the discipline that makes findings verifiable.
    assert "Independent Cross-Vendor Reviewer" in brain
    assert "Quote verbatim for every finding" in brain
    assert 'confidence="high"' in brain
    assert "Challenge SELF_REVIEW" in brain
    assert "Fill the response schema exactly" in brain
