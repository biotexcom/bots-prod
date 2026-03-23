"""Tests for webhook Pydantic models."""

import pytest
from pydantic import ValidationError

from call_bot.models.unitalk import CallEndPayload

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

    def test_accepts_null_state(self) -> None:
        data = {**VALID_PAYLOAD, "call": {**VALID_PAYLOAD["call"], "state": None}}
        payload = CallEndPayload.model_validate(data)
        assert payload.call.state is None

    def test_accepts_null_meta(self) -> None:
        data = {**VALID_PAYLOAD, "call": {**VALID_PAYLOAD["call"], "meta": None}}
        payload = CallEndPayload.model_validate(data)
        assert payload.call.meta is None

    def test_accepts_null_source(self) -> None:
        data = {**VALID_PAYLOAD, "call": {**VALID_PAYLOAD["call"], "source": None}}
        payload = CallEndPayload.model_validate(data)
        assert payload.call.source is None

    def test_accepts_missing_optional_fields(self) -> None:
        """Fields state, meta, source default to None when absent."""
        call = {
            "id": 1,
            "from": "380000000000",
            "to": ["10000"],
            "secondsFullTime": 0,
            "secondsTalk": 0,
            "direction": "OUT",
        }
        payload = CallEndPayload.model_validate({"event": "CALL_END", "call": call})
        assert payload.call.state is None
        assert payload.call.meta is None
        assert payload.call.source is None
