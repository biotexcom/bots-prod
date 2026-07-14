"""Doctor conduit enums (ф4). StrEnum members = the persisted string values."""

from __future__ import annotations

from enum import StrEnum


class DoctorGroupLabel(StrEnum):
    """Which doctor group a Telegram chat is (doctor 1 vs doctor 2)."""

    DOCTOR_1 = "doctor_1"
    DOCTOR_2 = "doctor_2"


class DoctorDutyKind(StrEnum):
    """The verdict duty a doctor holds — routes a girl to the right group."""

    SURROGATE_VERDICT = "surrogate_verdict"
    DONOR_VERDICT = "donor_verdict"
    VERDICT_OVERRIDE = "verdict_override"


class RoundKind(StrEnum):
    """A delivery round is the first (primary) or a later (secondary) pass."""

    PRIMARY = "primary"
    SECONDARY = "secondary"


class DoctorCaseEventType(StrEnum):
    """Append-only event kinds written to `doctor_case_events`."""

    TOPIC_CREATED = "topic_created"
    CARD_POSTED = "card_posted"
    DELIVERY_POSTED = "delivery_posted"
    TOPIC_SWEPT = "topic_swept"
