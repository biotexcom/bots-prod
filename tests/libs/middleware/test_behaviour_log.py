"""Tests for BehaviourLogMiddleware — the single source of raw behavioural capture."""

from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram.types import CallbackQuery, Message, Update
from aiogram.utils.callback_answer import CallbackAnswer
from redis.exceptions import RedisError
from structlog.contextvars import merge_contextvars
from structlog.testing import capture_logs

from libs.middleware.dispatcher.behaviour_log import BehaviourLogMiddleware


@pytest.fixture(autouse=True)
def _clean_ctx() -> None:
    structlog.contextvars.clear_contextvars()


def _callback(data: str = "trainee:call:1") -> MagicMock:
    cb = MagicMock(spec=CallbackQuery)
    cb.data = data
    return cb


def _message(text: str | None = "hello") -> MagicMock:
    msg = MagicMock(spec=Message)
    msg.text = text
    msg.caption = None
    msg.content_type = "text"
    return msg


def _update(inner: MagicMock) -> MagicMock:
    """Wrap an inner event in an Update, as aiogram does on dp.update."""
    upd = MagicMock(spec=Update)
    upd.event = inner
    return upd


def _data(user_id: int = 7, **extra: object) -> dict[str, object]:
    user = MagicMock()
    user.id = user_id
    return {"event_from_user": user, **extra}


class TestBehaviourLogMiddleware:
    async def test_button_pressed_emitted_in_post(self) -> None:
        mw = BehaviourLogMiddleware()
        handler = AsyncMock(return_value="ok")

        with capture_logs() as logs:
            result = await mw(handler, _callback("trainee:call:1"), _data())

        assert result == "ok"
        events = [e for e in logs if e["event"] == "button_pressed"]
        assert len(events) == 1
        assert events[0]["callback_data"] == "trainee:call:1"
        assert isinstance(events[0]["seq"], int)

    async def test_message_received_emitted(self) -> None:
        mw = BehaviourLogMiddleware()

        with capture_logs() as logs:
            await mw(AsyncMock(), _message("hi there"), _data())

        events = [e for e in logs if e["event"] == "message_received"]
        assert len(events) == 1
        assert events[0]["text"] == "hi there"
        assert events[0]["content_type"] == "text"

    async def test_popup_shown_when_callback_answer_has_text(self) -> None:
        mw = BehaviourLogMiddleware()
        answer = MagicMock(spec=CallbackAnswer)
        answer.text = "Звонок инициирован"

        with capture_logs() as logs:
            await mw(AsyncMock(), _callback(), _data(callback_answer=answer))

        events = [e for e in logs if e["event"] == "popup_shown"]
        assert len(events) == 1
        assert events[0]["text"] == "Звонок инициирован"

    async def test_no_popup_when_text_empty(self) -> None:
        mw = BehaviourLogMiddleware()
        answer = MagicMock(spec=CallbackAnswer)
        answer.text = None

        with capture_logs() as logs:
            await mw(AsyncMock(), _callback(), _data(callback_answer=answer))

        assert not [e for e in logs if e["event"] == "popup_shown"]

    async def test_contact_id_bound_from_resolver_for_downstream(self) -> None:
        """Resolver runs on ENTRY so business events emitted during the handler
        also carry contact_id."""
        resolver = AsyncMock(return_value=42)
        mw = BehaviourLogMiddleware(resolver)
        seen: dict[str, object] = {}

        async def handler(event: object, data: dict[str, object]) -> None:
            seen.update(structlog.contextvars.get_contextvars())

        await mw(handler, _callback(), _data(user_id=7))

        resolver.assert_awaited_once_with(7)
        assert seen["contact_id"] == 42

    async def test_contact_id_on_button_pressed(self) -> None:
        resolver = AsyncMock(return_value=42)
        mw = BehaviourLogMiddleware(resolver)

        with capture_logs(processors=[merge_contextvars]) as logs:
            await mw(AsyncMock(), _callback(), _data())

        event = next(e for e in logs if e["event"] == "button_pressed")
        assert event["contact_id"] == 42

    async def test_manager_id_lands_on_button_pressed(self) -> None:
        """POST-phase emit picks up manager_id bound DURING the handler."""
        resolver = AsyncMock(return_value=42)
        mw = BehaviourLogMiddleware(resolver)

        async def handler(event: object, data: dict[str, object]) -> None:
            structlog.contextvars.bind_contextvars(manager_id=99, manager="alpha")

        with capture_logs(processors=[merge_contextvars]) as logs:
            await mw(handler, _callback(), _data())

        event = next(e for e in logs if e["event"] == "button_pressed")
        assert event["manager_id"] == 99
        assert event["manager"] == "alpha"
        assert event["contact_id"] == 42

    async def test_no_resolver_binds_no_contact(self) -> None:
        mw = BehaviourLogMiddleware(None)
        seen: dict[str, object] = {}

        async def handler(event: object, data: dict[str, object]) -> None:
            seen.update(structlog.contextvars.get_contextvars())

        await mw(handler, _callback(), _data())

        assert "contact_id" not in seen

    async def test_resolver_error_is_swallowed(self) -> None:
        """A capture-side Redis failure must NOT break the user's flow."""
        resolver = AsyncMock(side_effect=RedisError("down"))
        mw = BehaviourLogMiddleware(resolver)
        handler = AsyncMock(return_value="ok")

        with capture_logs() as logs:
            result = await mw(handler, _callback(), _data())

        assert result == "ok"
        handler.assert_awaited_once()
        assert any(e["event"] == "contact_id_resolve_failed" for e in logs)

    async def test_resolver_value_error_is_swallowed(self) -> None:
        """A corrupt session value (non-numeric id → ValueError) must NOT break
        the flow — capture is a side-channel."""
        resolver = AsyncMock(side_effect=ValueError("not an int"))
        mw = BehaviourLogMiddleware(resolver)
        handler = AsyncMock(return_value="ok")

        with capture_logs() as logs:
            result = await mw(handler, _callback(), _data())

        assert result == "ok"
        assert any(e["event"] == "contact_id_resolve_failed" for e in logs)

    async def test_button_captured_even_when_handler_raises(self) -> None:
        """100% capture holds on crash paths: the triggering button is emitted
        in the POST `finally` before the exception propagates."""
        mw = BehaviourLogMiddleware()

        async def boom(event: object, data: dict[str, object]) -> None:
            raise RuntimeError("handler bug")

        with capture_logs() as logs, pytest.raises(RuntimeError, match="handler bug"):
            await mw(boom, _callback("trainee:call:7"), _data())

        events = [e for e in logs if e["event"] == "button_pressed"]
        assert len(events) == 1
        assert events[0]["callback_data"] == "trainee:call:7"

    async def test_unwraps_callback_from_update_envelope(self) -> None:
        """Production path: aiogram delivers an Update on dp.update.outer_middleware,
        so _emit must unwrap event.event to find the CallbackQuery."""
        mw = BehaviourLogMiddleware()

        with capture_logs() as logs:
            await mw(AsyncMock(), _update(_callback("trainee:call:9")), _data())

        events = [e for e in logs if e["event"] == "button_pressed"]
        assert len(events) == 1
        assert events[0]["callback_data"] == "trainee:call:9"

    async def test_unwraps_message_from_update_envelope(self) -> None:
        mw = BehaviourLogMiddleware()

        with capture_logs() as logs:
            await mw(AsyncMock(), _update(_message("wrapped")), _data())

        events = [e for e in logs if e["event"] == "message_received"]
        assert len(events) == 1
        assert events[0]["text"] == "wrapped"

    async def test_resolver_none_leaves_contact_id_unbound(self) -> None:
        """No card open → resolver returns None → contact_id must stay unbound."""
        resolver = AsyncMock(return_value=None)
        mw = BehaviourLogMiddleware(resolver)
        seen: dict[str, object] = {}

        async def handler(event: object, data: dict[str, object]) -> None:
            seen.update(structlog.contextvars.get_contextvars())

        await mw(handler, _callback(), _data())

        resolver.assert_awaited_once()
        assert "contact_id" not in seen

    async def test_message_received_falls_back_to_caption(self) -> None:
        """A caption-only message (photo/video) logs its caption as text."""
        mw = BehaviourLogMiddleware()
        msg = MagicMock(spec=Message)
        msg.text = None
        msg.caption = "look at this"
        msg.content_type = "photo"

        with capture_logs() as logs:
            await mw(AsyncMock(), msg, _data())

        event = next(e for e in logs if e["event"] == "message_received")
        assert event["text"] == "look at this"
        assert event["content_type"] == "photo"
