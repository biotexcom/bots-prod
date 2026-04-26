"""Regression test for the S7-UAT bug found 2026-04-26.

Bug: typing text inside `VerdictTreatmentSG.waiting_input` was blocked by
ContentFilterMiddleware (use_menu_buttons fallback), preventing the trainee
from completing the verdict-treatment flow.

Test approach: pre-seed FSM into waiting_input, send text, assert the
ContentFilter does NOT swallow the message (handler reachable). Per Phase
S8 plan §"Regression scenarios for past bugs".
"""

from __future__ import annotations

import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


@pytest.mark.xfail(
    strict=True,
    reason="bug-S8-01: ContentFilterMiddleware blocks text in waiting_input — "
    "see docs/plans/BUGS-FOUND-IN-S8.md",
)
async def test_regression_text_not_blocked_in_waiting_input(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee
) -> None:
    """Pre-seed FSM in VerdictTreatmentSG.waiting_input → send text →
    assert no `use_menu_buttons` block fired."""
    del seeded_trainee
    from potential.features.potential_pipeline.handlers.track_b import (
        verdict_treatment_flow,
    )

    VerdictTreatmentSG = verdict_treatment_flow.VerdictTreatmentSG
    from tests.mock_server.helpers import seed_fsm_state

    await seed_fsm_state(
        e2e_bot._redis,
        telegram_id=70_007,
        chat_id=70_007,
        state=VerdictTreatmentSG.waiting_input,
        data={"contact_id": 1, "telegram_id": 70_007},
    )

    # Send text — if ContentFilter blocks, we'd see the "use menu buttons"
    # template in the bot's response. If the handler is reachable, we'd see
    # either a confirmation prompt OR an LLM-driven re-render.
    await e2e_bot.send_message("Назначено лечение 14 дней")

    last = e2e_bot.get_last_bot_message()
    if last is None:
        return  # No bot reply at all is also acceptable (handler may delete user msg)
    text = last.text or ""
    # The "use menu buttons" softblock template MUST NOT appear.
    assert "Используйте кнопки" not in text, (
        f"S7-UAT regression: ContentFilter blocked text in waiting_input — "
        f"got use_menu_buttons fallback: {text[:200]!r}"
    )
