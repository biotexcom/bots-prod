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


class SpeakerRole(StrEnum):
    """Who wrote a line in a doctor group, as the BRAIN reads it in the
    `[HH:MM #id] Name (role)` prefix (ф5а, owner 2026-07-15: English enum values,
    never string literals). Rights are a separate question (`verdict_rights`) —
    a manager or the owner is a legal speaker and still cannot decide."""

    DOCTOR = "doctor"
    CHIEF_DOCTOR = "chief_doctor"
    NURSE = "nurse"
    MANAGER = "manager"
    OWNER = "owner"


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
    KIND_CHOSEN = "kind_chosen"  # written until f7; kept for persisted rows
    VERDICT_COMMITTED = "verdict_committed"


# Written until f7 (the §4.7 buttons died); kept for persisted snapshots —
# read-both, database.md §19.
class ChosenKind(StrEnum):
    """The 4 topic-card buttons; the event merges the first two into approved."""

    APPROVED = "approved"
    APPROVED_WITH_PLAN = "approved_with_plan"
    CURE_FIRST = "cure_first"
    REJECTED = "rejected"


# The 25 named harvest themes (others/harvest/data/analysis/reason_themes.json)
# + the honest "other" — a real reason outside the 25 must not block a verdict.
VERDICT_REASON_CODES: frozenset[str] = frozenset(
    {
        "infection",
        "thyroid",
        "hemoglobin",
        "uterus_scar",
        "uterus_pathology",
        "age",
        "cesarean_recent",
        "gallstones",
        "non_compliance",
        "postpartum_too_recent",
        "benign_breast_tumor",
        "liver_pancreas_disorder",
        "hepatomegaly",
        "organ_pathology",
        "miscarriage_recovery_period",
        "hypertension",
        "pregnancy",
        "tubal_ligation",
        "incomplete_tests",
        "internal_organs",
        "kidney_stone",
        "last_pregnancy_complication",
        "multiple_pathologies",
        "diabetes",
        "pregnancy_complication_risk",
        "other",
    }
)
