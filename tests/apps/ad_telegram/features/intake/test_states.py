"""AdIntakeSG shape."""

from __future__ import annotations

from aiogram.fsm.state import State

from apps.ad_telegram.features.intake.states import AdIntakeSG


def test_all_states_present() -> None:
    names = {
        "waiting_name",
        "waiting_age",
        "waiting_phone",
        "editing_name",
        "editing_age",
        "editing_phone",
        "waiting_confirm",
        "done",
    }
    for n in names:
        assert isinstance(getattr(AdIntakeSG, n), State)
