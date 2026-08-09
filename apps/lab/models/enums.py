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
    COLLECTED_REPORTED = "collected_reported"  # H2: the sink milestone landed
    # 1d №6: the audit row behind LabSendStatus.CANCELLED (payload: reason).
    CANCELLED = "cancelled"
    # The manager said «uploaded by accident» — the brain's discard hand
    # removed the file's messages from both rooms; the archive copy stays.
    FILE_DISCARDED = "file_discarded"


class Freshness(StrEnum):
    """Form age vs today (fix-1 D4): single 14-day threshold."""

    FRESH = "fresh"  # ≤ 14 days (or undated)
    TOO_OLD = "too_old"  # > 14 days (rejected)


class FileVerdict(StrEnum):
    """The per-file outcome the code authority assigns (drives the reply line +
    the FileTrail entry). Values = the names lower-cased (persisted analytics)."""

    ACCEPTED = "accepted"
    ACCEPTED_STALE = "accepted_stale"  # legacy-read, NO writer (fix-1 D4) —
    # LAB dev snapshots/trails contain it; prod has no lab rows
    REJECTED_FOREIGN = "rejected_foreign"  # name does not match the passport
    REJECTED_OLD = "rejected_old"  # > 14 days (fix-1 D4)
    NOT_IN_PANEL = "not_in_panel"  # a real form, but no slot for it
    DUPLICATE = "duplicate"  # same-or-older than the slot's current fill
    NOT_A_FORM = "not_a_form"  # not a recognized analysis result
    UNREADABLE = "unreadable"  # vision could not parse it
    QUEUED = "queued"  # Claude down — accepted by file_id, awaiting retry
    NOT_AN_ULTRASOUND = "not_an_ultrasound"  # a video that is not a УЗИ (LAB2b)
    # fix-2b §4.3 anti-fraud: byte-identical file already SLOTTED for another
    # girl (authority = lab_events(analysis_slotted), never files.contact_id).
    REJECTED_DUPLICATE_FOREIGN = "rejected_duplicate_foreign"
    # ф3 §4.2 donor AFC seatbelt: an otherwise-valid donor pelvic УЗИ бланк with
    # no antral-follicle count — the slot is NOT closed; the reply asks the lab to
    # have the sonographer add the count.
    MISSING_FOLLICLE_COUNT = "missing_follicle_count"
    # lab-dob-cross-check: the printed name MATCHED her but the birthdate printed
    # on the form is not hers. Its OWN value on purpose — never folded into
    # REJECTED_FOREIGN, which means «another girl's NAME» (owner via queue §8).
    REJECTED_WRONG_DOB = "rejected_wrong_dob"
