"""Tests for webhook Pydantic models."""

import pytest
from pydantic import ValidationError

from call_bot.webhook.models import CallEndPayload


VALID_PAYLOAD = {
    "event": "CALL_END",
    "call": {
        "id": 1091944,
        "state": "ANSWER",
        "meta": "123:456789",
        "from": "380505557182",
        "to": ["10000"],
        "secondsFullTime": 19,
        "secondsTalk": 9,
        "source": "API_CALL",
        "direction": "OUT",
    },
}


class TestCallEndPayload:
    def test_parses_valid_payload(self) -> None:
        payload = CallEndPayload.model_validate(VALID_PAYLOAD)
        assert payload.event == "CALL_END"
        assert payload.call.state == "ANSWER"
        assert payload.call.meta == "123:456789"
        assert payload.call.seconds_talk == 9
        assert payload.call.seconds_full_time == 19
        assert payload.call.call_from == "380505557182"
        assert payload.call.to == ["10000"]

    def test_rejects_missing_event(self) -> None:
        data = {**VALID_PAYLOAD}
        del data["event"]
        with pytest.raises(ValidationError):
            CallEndPayload.model_validate(data)

    def test_rejects_missing_call(self) -> None:
        data = {**VALID_PAYLOAD}
        del data["call"]
        with pytest.raises(ValidationError):
            CallEndPayload.model_validate(data)

    def test_rejects_missing_meta(self) -> None:
        data = {**VALID_PAYLOAD, "call": {**VALID_PAYLOAD["call"]}}
        del data["call"]["meta"]
        with pytest.raises(ValidationError):
            CallEndPayload.model_validate(data)
