"""Pydantic models for Unitalk webhook payloads."""

from pydantic import BaseModel, ConfigDict, Field


class CallData(BaseModel):
    """Call data from Unitalk webhook — all events."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="allow")

    id: int
    state: str | None = None
    meta: str | None = None
    call_from: str = Field(alias="from")
    to: list[str]
    seconds_full_time: int = Field(alias="secondsFullTime")
    seconds_talk: int = Field(alias="secondsTalk")
    source: str | None = None
    direction: str
    cause: int | None = None


class CallEndPayload(BaseModel):
    """Top-level Unitalk webhook payload."""

    model_config = ConfigDict(frozen=True)

    event: str
    call: CallData


class HistoryCallEntry(BaseModel):
    """Single call record from Unitalk api/history/get response."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: int
    state: str | None = None
    meta: str | None = None
    to: list[str]
    seconds_full_time: int = Field(alias="secondsFullTime")
    seconds_talk: int = Field(alias="secondsTalk")
    date: str
    cause: int | None = None
