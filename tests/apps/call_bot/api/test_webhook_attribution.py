"""Unitalk webhook handlers bind manager_id + contact_id from meta into contextvars,
so downstream webhook events (store/render) are attributable. No DB needed."""

from unittest.mock import AsyncMock

import pytest
import structlog
from structlog.contextvars import merge_contextvars
from structlog.testing import capture_logs

from apps.call_bot.api.routes.call_answer import handle_call_answer
from apps.call_bot.api.routes.call_end import handle_call_end
from apps.call_bot.models.unitalk import CallEndPayload
from apps.call_bot.repositories.protocols import ContactCallMarker
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.webhook_card_renderer import WebhookCardRenderer

_CONTACT_ID = 123
_MANAGER_TG_ID = 456


@pytest.fixture(autouse=True)
def _clean_ctx() -> None:
    structlog.contextvars.clear_contextvars()


def _end_payload() -> CallEndPayload:
    return CallEndPayload.model_validate(
        {
            "event": "CALL_END",
            "call": {
                "id": 1,
                "state": "ANSWER",
                "meta": f"{_CONTACT_ID}:{_MANAGER_TG_ID}",
                "from": "380505557182",
                "to": ["10000"],
                "secondsFullTime": 5,
                "secondsTalk": 5,
                "cause": 16,
                "direction": "OUT",
            },
        }
    )


async def test_call_end_binds_attribution() -> None:
    with capture_logs(processors=[merge_contextvars]) as logs:
        await handle_call_end(
            _end_payload(),
            call_state=AsyncMock(spec=RedisCallState),
            call_marker=AsyncMock(spec=ContactCallMarker),
            renderer=AsyncMock(spec=WebhookCardRenderer),
        )

    stored = next(e for e in logs if e["event"] == "webhook_result_stored")
    assert stored["manager_id"] == _MANAGER_TG_ID
    assert stored["contact_id"] == _CONTACT_ID


async def test_call_answer_binds_attribution() -> None:
    payload = _end_payload()
    payload = payload.model_copy(update={"event": "CALL_ANSWER"})

    with capture_logs(processors=[merge_contextvars]) as logs:
        await handle_call_answer(
            payload,
            call_state=AsyncMock(spec=RedisCallState),
            renderer=AsyncMock(spec=WebhookCardRenderer),
        )

    answered = next(e for e in logs if e["event"] == "webhook_call_answer")
    assert answered["manager_id"] == _MANAGER_TG_ID
