"""LAB1 enums — program / send status / event type. Values are persisted text
(analytics keys); never rename in place once shipped."""

from enum import StrEnum


class LabProgram(StrEnum):
    """The girl's program — selects which required-analyses panel the board
    renders (item counts live in lab/features/board/panels.py)."""

    SURROGATE = "surrogate"
    SURROGATE_DONOR = "surrogate_donor"
    DONOR = "donor"


class LabSendStatus(StrEnum):
    """Lifecycle of one send (one row in lab_sends)."""

    ANNOUNCED = "announced"
    ARRIVED = "arrived"
    NO_SHOW = "no_show"
    # 1d №6: cancelled by the manager side (reschedule re-dispatch or a
    # reasoned close) — terminal like NO_SHOW. Plain-text column, no DDL (C2).
    CANCELLED = "cancelled"


class LabEventType(StrEnum):
    """Append-only event types in lab_events (snake_case analytics keys)."""

    ANNOUNCED = "announced"
    CAME = "came"
    NO_SHOW = "no_show"
    TOPIC_CREATED = "topic_created"
    TOPIC_DELETED = "topic_deleted"
    TOPIC_RESTORED = "topic_restored"
    # LAB2 intake
    ANALYSIS_SLOTTED = "analysis_slotted"
    ANALYSIS_REJECTED = "analysis_rejected"
    FILE_QUEUED = "file_queued"
    COLLECTED = "collected"
    # 1d №6: the audit row behind LabSendStatus.CANCELLED (payload: reason).
    CANCELLED = "cancelled"


class Freshness(StrEnum):
    """How old the analysis form is vs today (design §3, slotting authority)."""

    FRESH = "fresh"  # ≤ 7 days
    STALE = "stale"  # ≤ 60 days (accepted, flagged "old")
    TOO_OLD = "too_old"  # > 60 days (rejected)


class FileVerdict(StrEnum):
    """The per-file outcome the code authority assigns (drives the reply line +
    the FileTrail entry). Values = the names lower-cased (persisted analytics)."""

    ACCEPTED = "accepted"
    ACCEPTED_STALE = "accepted_stale"
    REJECTED_FOREIGN = "rejected_foreign"  # name does not match the passport
    REJECTED_OLD = "rejected_old"  # > 60 days
    NOT_IN_PANEL = "not_in_panel"  # a real form, but no slot for it
    DUPLICATE = "duplicate"  # same-or-older than the slot's current fill
    NOT_A_FORM = "not_a_form"  # not a recognized analysis result
    UNREADABLE = "unreadable"  # vision could not parse it
    QUEUED = "queued"  # Claude down — accepted by file_id, awaiting retry
    NOT_AN_ULTRASOUND = "not_an_ultrasound"  # a video that is not a УЗИ (LAB2b)
