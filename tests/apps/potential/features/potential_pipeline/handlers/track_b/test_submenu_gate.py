"""fix-3 §4.3: the 🥼🥼 «2-й врач» button is GATED for a donor-blocked girl.

Live 2026-07-30: the button is painted danger for her (`_doctor_2nd_btn_style`
reads the same `donor_blocked` flag) but pressing it still opened the doctor
dialog — so the manager could start a conversation about a programme that is
already closed. The gate answers with a self-dismissing toast instead.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import structlog.testing

from apps.potential.features.potential_pipeline.handlers.track_b.submenu_handler import (  # noqa: E501
    create_analyses_menu_router,
)
from apps.potential.features.potential_pipeline.templates.track_b_menu import (
    TrackBMenuTemplates,
)
from apps.potential.services.program_age_block import ProgramAgeBlock
from libs.core.i18n import _lang_var

_DIALOG_MODULE = (
    "apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog"
)


def _handler(router: Any, name: str) -> Any:
    """The handler BEHIND dishka's @inject wrapper — the gate is code, not
    wiring, so the test hands it mocks directly instead of a container."""
    for h in router.callback_query.handlers:
        orig = getattr(h.callback, "__dishka_orig_func__", None)
        if (orig or h.callback).__name__ == name:
            return orig or h.callback
    raise AssertionError(f"handler {name} not found")


def _block(by: str | None) -> ProgramAgeBlock:
    return ProgramAgeBlock(
        age=33 if by == "age" else 24,
        source=None,
        full_stop=False,
        soft_age_warning=False,
        donor_blocked_by=by,  # type: ignore[arg-type]  # the Literal's two arms
        dif_blocked_by_program=False,
    )


def _card(block: ProgramAgeBlock | None) -> MagicMock:
    card = MagicMock()
    card.age_block = block
    return card


async def _press(block: ProgramAgeBlock | None) -> tuple[AsyncMock, Any, list[Any]]:
    cb = MagicMock()
    cb.from_user.id = 77
    cb.bot = AsyncMock()
    cb.message.message_id = 500
    callback_answer = MagicMock()
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 101}
    handler = _handler(create_analyses_menu_router(), "on_doctor_2nd_stage")
    with (
        patch(
            "apps.potential.services.safe_fetch.safe_fetch_card",
            new_callable=AsyncMock,
            return_value=_card(block),
        ),
        patch(
            f"{_DIALOG_MODULE}.enter_producer_dialog", new_callable=AsyncMock
        ) as entered,
        structlog.testing.capture_logs() as logs,
    ):
        await handler(
            cb=cb,
            state=AsyncMock(),
            callback_answer=callback_answer,
            card_fetcher=AsyncMock(),
            session=session,
            process_manager=AsyncMock(),
        )
    return entered, callback_answer, logs


async def test_an_age_blocked_girl_gets_a_toast_and_no_dialog() -> None:
    entered, callback_answer, logs = await _press(_block("age"))

    assert callback_answer.text == TrackBMenuTemplates.popup_donor_blocked_age()
    entered.assert_not_awaited()  # the doctor is never bothered
    assert any(
        e["event"] == "submenu_doctor_2nd_blocked" and e["blocked_by"] == "age"
        for e in logs
    )


async def test_a_doctor_rejected_girl_gets_the_doctor_wording() -> None:
    entered, callback_answer, logs = await _press(_block("doctor"))

    assert callback_answer.text == TrackBMenuTemplates.popup_donor_blocked_doctor()
    entered.assert_not_awaited()
    assert any(
        e["event"] == "submenu_doctor_2nd_blocked" and e["blocked_by"] == "doctor"
        for e in logs
    )


async def test_an_unblocked_girl_still_enters_the_dialog() -> None:
    # The regression pin: the gate must not close the door on everyone.
    entered, callback_answer, _logs = await _press(_block(None))

    entered.assert_awaited_once()
    assert not isinstance(callback_answer.text, str)  # the popup arm never ran


async def test_a_card_without_an_age_block_still_enters_the_dialog() -> None:
    entered, _answer, _logs = await _press(None)

    entered.assert_awaited_once()


def test_both_popups_have_an_uzbek_branch() -> None:
    _lang_var.set("uz")
    try:
        assert "donorlik" in TrackBMenuTemplates.popup_donor_blocked_age()
        assert "shifokor" in TrackBMenuTemplates.popup_donor_blocked_doctor()
    finally:
        _lang_var.set("ru")
