"""Dataclass validation + handler tests for libs.flows.text_step."""

from __future__ import annotations

from typing import Any

import pytest
from aiogram import Dispatcher, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram.types import Message
from structlog.testing import capture_logs

from libs.flows.text_step import StepValue, TextStep, register_text_step
from tests.mock_server import MockTelegramBot


class _Steps(StatesGroup):
    name = State()
    age = State()
    confirm = State()


def _ok(_raw: str) -> StepValue:
    return StepValue(ok=True, value="X")


def _screen(_data: dict[str, Any]) -> tuple[str, None]:
    return ("next?", None)


def test_step_value_is_frozen_slots() -> None:
    assert StepValue.__dataclass_params__.frozen is True  # type: ignore[attr-defined]
    assert "__slots__" in StepValue.__dict__


def test_text_step_is_frozen_slots() -> None:
    assert TextStep.__dataclass_params__.frozen is True  # type: ignore[attr-defined]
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


@pytest.fixture(autouse=True)
def _no_background_delete(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub schedule_delete so handler tests leave no dangling 3s delete task
    that would fire against a closed FakeServer session after teardown
    (testing.md §21). The real scheduling is covered by test_autodelete.py.
    """
    monkeypatch.setattr(
        "libs.telegram.autodelete.schedule_delete", lambda *a, **k: None
    )


def _name_validator(raw: str) -> StepValue:
    if len(raw) < 2:
        return StepValue(ok=False, value="too short")
    return StepValue(ok=True, value=raw.title())


def _build_dp(
    *,
    step: TextStep,
    anchor_returns_none: bool = False,
    with_anchor_lost: bool = True,
) -> tuple[Dispatcher, dict[str, Any]]:
    """Wire a dispatcher with a /enter entry handler + one text step.

    The shared `holder` dict records anchor id and callback side effects.
    """
    holder: dict[str, Any] = {"anchor_id": None, "done": None, "lost": None}
    dp = Dispatcher(storage=MemoryStorage(), fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    router = Router()

    @router.message(Command("enter"))
    async def _enter(message: Message, state: FSMContext) -> None:
        sent = await message.answer("Q1: name?")
        holder["anchor_id"] = sent.message_id
        await state.set_state(step.state)

    async def anchor(_tid: int) -> int | None:
        return None if anchor_returns_none else holder["anchor_id"]

    async def on_done(tid: int, data: dict[str, Any]) -> None:
        holder["done"] = (tid, data)

    async def on_anchor_lost(tid: int) -> None:
        holder["lost"] = tid

    register_text_step(
        router,
        step,
        anchor=anchor,
        on_done=on_done,
        on_anchor_lost=on_anchor_lost if with_anchor_lost else None,
    )
    dp.include_router(router)
    return dp, holder


async def test_valid_input_advances_and_edits_anchor() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: (f"Q2: age? (name={data['name']})", None),
    )
    dp, holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        anchor_id = holder["anchor_id"]
        await bot.send_message("гулнора")

        anchor_msg = bot.get_message(anchor_id)
        assert anchor_msg is not None
        assert "Q2: age?" in (anchor_msg.text or "")
        assert "name=Гулнора" in (anchor_msg.text or "")  # .title() stored


async def test_valid_input_deletes_user_message() -> None:
    """Valid input removes the user's typed message (clean-screen UX).

    Closes a mutation gap: without asserting deletion, dropping the
    ``message.bot.delete_message`` call would survive the suite.
    """
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: ("Q2: age?", None),
    )
    dp, _holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        await bot.send_message("гулнора")

        # user message deleted — it must be absent from the live user messages
        live_user_texts = [m.text for m in bot.get_user_messages()]
        assert "гулнора" not in live_user_texts


async def test_terminal_step_calls_on_done() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=None,
    )
    dp, holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        await bot.send_message("гулнора")

    assert holder["done"] is not None
    _tid, data = holder["done"]
    assert data["name"] == "Гулнора"


async def test_invalid_input_replies_and_leaves_anchor_unchanged() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: ("Q2: age?", None),
    )
    dp, holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        anchor_id = holder["anchor_id"]
        await bot.send_message("я")  # 1 char → invalid

        anchor_msg = bot.get_message(anchor_id)
        assert anchor_msg is not None
        assert anchor_msg.text == "Q1: name?"  # unchanged
        assert any(
            m.text == "too short" for m in bot.get_bot_messages()
        )  # error reply sent


async def test_anchor_lost_calls_recovery_callback() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: ("Q2: age?", None),
    )
    dp, holder = _build_dp(step=step, anchor_returns_none=True)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        await bot.send_message("гулнора")

    assert holder["lost"] is not None  # on_anchor_lost fired — no silent exit


async def test_anchor_lost_without_callback_logs_error() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: ("Q2: age?", None),
    )
    dp, _holder = _build_dp(step=step, anchor_returns_none=True, with_anchor_lost=False)

    with capture_logs() as logs:
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/enter")
            await bot.send_message("гулнора")

    assert any(e["event"] == "flow_anchor_lost" for e in logs)


async def test_edit_field_returns_to_summary() -> None:
    """next_state=confirm renders a dynamic summary — same engine."""
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.confirm,
        next_screen=lambda data: (f"Итог: {data['name']}", None),
    )
    dp, holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        anchor_id = holder["anchor_id"]
        await bot.send_message("гулнора")

        anchor_msg = bot.get_message(anchor_id)
        assert anchor_msg is not None
        assert anchor_msg.text == "Итог: Гулнора"


async def test_flow_step_input_logged_for_valid_and_invalid() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=None,
    )
    dp, _holder = _build_dp(step=step)

    with capture_logs() as logs:
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/enter")
            await bot.send_message("я")  # invalid
            await bot.send_message("гулнора")  # valid

    events = [e for e in logs if e["event"] == "flow_step_input"]
    assert {e["ok"] for e in events} == {True, False}
    assert all(e["content_type"] == "text" for e in events)


def test_text_step_symbols_exported_from_libs_flows() -> None:
    import libs.flows as flows

    assert flows.TextStep is TextStep
    assert flows.StepValue is StepValue
    assert flows.register_text_step is register_text_step
