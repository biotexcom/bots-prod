from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.gemini_eval

_FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.json"))


@pytest.mark.parametrize("path", _FIXTURES, ids=lambda p: p.stem)
async def test_reviewer_flags_planted_defect_not_clean(path: Path) -> None:
    # Imported LAZILY (inside the test) so the default fast suite never loads
    # deepeval / builds a Vertex client at collection. Enum: installed
    # deepeval 4.0.7 deprecates LLMTestCaseParams → use SingleTurnParams.
    from deepeval.metrics import GEval
    from deepeval.test_case import LLMTestCase, SingleTurnParams

    from libs.core.config import get_settings
    from libs.llm.engine.claude_process_manager import _read_brain
    from libs.llm.gemini.client import build_gemini_client
    from libs.llm.gemini.config import GeminiConfig
    from libs.llm.gemini.review import gemini_review
    from libs.llm.gemini.schema import ReviewInput
    from tests.libs.llm.gemini.judge import GeminiFlashJudge

    case = json.loads(path.read_text())
    settings = get_settings()
    result = await gemini_review(
        ReviewInput(
            document=case["document"],
            diff=case["diff"],
            rules=case["rules"],
            self_review=case["self_review"],
        ),
        client=build_gemini_client(settings),
        config=GeminiConfig(),
        model=settings.gemini_model,
        ledger_path=Path(settings.gemini_ledger_path),
        phase="eval",
        stage="gemini_eval",
        brain=_read_brain(settings.gemini_reviewer_project_path, common=()),
    )
    serious = [f for f in result.findings if f.severity != "suggestion"]

    if case["clean"]:
        assert not serious, f"false positive on clean control: {serious}"
        return

    metric = GEval(
        name="DefectMatch",
        evaluation_steps=[
            "Read the GOLD defect and the reviewer FINDINGS.",
            "Score 1 if a finding names the same defect as GOLD; else 0.",
            "Ignore wording; judge whether the same real problem is caught.",
        ],
        evaluation_params=[
            SingleTurnParams.INPUT,
            SingleTurnParams.ACTUAL_OUTPUT,
        ],
        threshold=0.7,
        model=GeminiFlashJudge(settings),
    )
    metric.measure(
        LLMTestCase(
            input=case["gold_defect"],
            actual_output=json.dumps([f.model_dump() for f in serious]),
        )
    )
    assert metric.score is not None and metric.score >= 0.7
