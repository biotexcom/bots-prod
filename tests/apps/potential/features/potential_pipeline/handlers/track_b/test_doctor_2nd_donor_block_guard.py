"""on_doctor_2nd_stage donor-block guard (fix-3 §4.5E).

The button colour and both popup strings are unit-tested elsewhere; this locks
the HANDLER DECISION: a donor-blocked girl must get the right popup and must NOT
enter the 2nd-doctor scheduling picker.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.potential.features.potential_pipeline.handlers.track_b.submenu_handler import (  # noqa: E501
    create_analyses_menu_router,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ProgramChoiceTemplates,
)
from apps.potential.models.enums import TrackBStageKind
from apps.potential.services.program_age_block import compute_program_age_block

_PICKER = "apps.potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker"


def _doctor_2nd_handler() -> Any:
    router = create_analyses_menu_router()
    for h in router.callback_query.handlers:
        if getattr(h.callback, "__name__", "") == "on_doctor_2nd_stage":
            return h.callback.__dishka_orig_func__
    raise AssertionError("on_doctor_2nd_stage handler not found")


@pytest.mark.parametrize(
    ("block_kwargs", "expected_popup"),
    [
        (
            {"anketa_age": 32, "donor_rejected": False},
            ProgramChoiceTemplates.popup_donor_age_limit(),
        ),
        (
            {"anketa_age": 24, "donor_rejected": True},
            ProgramChoiceTemplates.popup_donor_rejected_2nd(),
        ),
    ],
    ids=["age_over_31", "doctor_rejected"],
)
@patch(f"{_PICKER}.enter_doctor_2nd_picker", new_callable=AsyncMock)
async def test_doctor_2nd_donor_block_pops_and_aborts(
    mock_enter: AsyncMock,
    block_kwargs: dict[str, Any],
    expected_popup: str,
) -> None:
    handler = _doctor_2nd_handler()

    card = MagicMock()
    card.contact.id = 42
    # EMPTY is an entry kind → the picker WOULD open if the guard did not abort.
    card.doctor_2nd.kind = TrackBStageKind.EMPTY
    card.age_block = compute_program_age_block(
        dob=None,
        effective_program=None,
        today=date(2026, 7, 8),
        **block_kwargs,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = card
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}

    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.message.message_id = 555
    answer = MagicMock()

    await handler(
        cb=cb,
        callback_answer=answer,
        state=AsyncMock(),
        card_fetcher=card_fetcher,
        session=session,
    )

    assert answer.text == expected_popup
    mock_enter.assert_not_called()  # scheduling never entered
