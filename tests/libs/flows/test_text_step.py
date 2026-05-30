"""Dataclass validation + handler tests for libs.flows.text_step."""

from __future__ import annotations

import pytest
from aiogram.fsm.state import State, StatesGroup

from libs.flows.text_step import StepValue, TextStep


class _Steps(StatesGroup):
    name = State()
    age = State()
    confirm = State()


def _ok(_raw: str) -> StepValue:
    return StepValue(ok=True, value="X")


def _screen(_data: dict) -> tuple[str, None]:
    return ("next?", None)


def test_step_value_is_frozen_slots() -> None:
    assert StepValue.__dataclass_params__.frozen is True
    assert "__slots__" in StepValue.__dict__


def test_text_step_is_frozen_slots() -> None:
    assert TextStep.__dataclass_params__.frozen is True
    assert "__slots__" in TextStep.__dict__


def test_text_step_allowed_defaults_to_text() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_ok,
        store_key="name",
        next_state=None,
    )
    assert step.allowed == frozenset({"text"})


def test_text_step_requires_next_screen_when_next_state_set() -> None:
    with pytest.raises(ValueError, match="next_screen"):
        TextStep(
            state=_Steps.name,
            validate=_ok,
            store_key="name",
            next_state=_Steps.age,  # set but no next_screen
        )


def test_text_step_accepts_next_state_with_next_screen() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_ok,
        store_key="name",
        next_state=_Steps.age,
        next_screen=_screen,
    )
    assert step.next_state is _Steps.age
