"""Potential domain enums — StrEnum members, Russian-only labels live in templates."""

from enum import IntEnum, StrEnum, unique


class EventType(StrEnum):
    """All event_type values that may appear in candidate_events.

    Values are persistent — renaming requires a data migration (PM-1).
    S1b only writes ADDED_TO_PIPELINE. S2-S6 add the rest.
    """

    ADDED_TO_PIPELINE = "added_to_pipeline"
    ACTION_SCHEDULED = "action_scheduled"
    ACTION_EXTENDED = "action_extended"
    ACTION_CANCELLED = "action_cancelled"
    ACTION_COMPLETED = "action_completed"
    ANALYSIS_SUBMITTED = "analysis_submitted"
    ANALYSIS_RESULT = "analysis_result"
    CONTACT_REJECTED = "contact_rejected"
    CONTACT_ARCHIVED = "contact_archived"
    CONTACT_RETURNED_TO_QUEUE = "contact_returned_to_queue"
    CONTACT_JOINED_PROGRAM = "contact_joined_program"
    CONTACT_NOT_JOINED_PROGRAM = "contact_not_joined_program"
    COKE_EXTENDED = "coke_extended"
    ANALYSIS_DONOR_RESULT = "analysis_donor_result"
    DIF_INJECTED = "dif_injected"
    DIF_SKIPPED = "dif_skipped"
    DIF_RESCHEDULED = "dif_rescheduled"
    FLOWN = "flown"
    NOT_FLOWN = "not_flown"
    FLIGHT_RESCHEDULED = "flight_rescheduled"


class TrackKind(StrEnum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class TrackStateKind(StrEnum):
    EMPTY = "empty"
    WAITING_PERIOD = "waiting_period"
    COKE_ACTIVE = "coke_active"
    # COKE_CLOSED dropped (S4): finished -> CLOSED_SUCCESS, stopped -> CLOSED_NEGATIVE.
    ANALYSIS_ACTIVE = "analysis_active"
    TREATMENT_ACTIVE = "treatment_active"  # S5: doctor verdict -> active treatment
    WAITING_DONOR_VERDICT = "waiting_donor_verdict"
    OTHER_ACTIVE = "other_active"
    CLOSED_SUCCESS = "closed_success"
    CLOSED_NEGATIVE = "closed_negative"


class ProgramType(StrEnum):
    SURROGATE = "surrogate"
    SURROGATE_DONOR = "surrogate_donor"


@unique
class FilterCategory(StrEnum):
    """Values persisted in Redis pot:session:{tid}.filter.

    Phase S11: reduced 10 → 5 per `docs/potential/potential-list-ui.md` §3.1.
    Migration of old persisted values handled by
    `potential.services.track_state.filter_migration.parse_filter_or_default`
    (PM-S11-9). Renaming requires a data migration (PM-1).
    """

    TODAY_INBOX = "today_inbox"
    PERIOD = "period"
    ANALYSES = "analyses"
    IDLE = "idle"
    FINALS = "finals"


class PotFilterAction(StrEnum):
    """Filter-menu meta actions (Phase S7).

    Values persisted only in callback_data — safe to rename. Worst-case
    packed length: `flm:back_to_list` = 16 bytes; well under 64-byte cap.
    """

    OPEN = "open"  # [🎯 Фильтр] on list footer — opens the menu
    RESET = "reset"  # [🗑 Сбросить] inside menu — clears active filter
    BACK_TO_LIST = "back_to_list"  # [◀ Назад] inside menu — re-renders list


class FinalStatus(StrEnum):
    JOINED = "joined"
    ARCHIVED = "archived"
    RETURNED_TO_QUEUE = "returned_to_queue"
    # Interim-final states: contact stays in the list with limited buttons,
    # but compute_finality surfaces them so renderers see the bilingual
    # reason + date in the same FinalState shape.
    REJECTED = "rejected"
    NOT_JOINED = "not_joined"


class CardMode(StrEnum):
    NORMAL = "normal"
    OTHER_ACTIVE = "other_active"
    REJECTED = "rejected"
    IN_PROGRAM = "in_program"
    NOT_JOINED = "not_joined"


class ReasonCode(StrEnum):
    """Persisted reason codes -- renaming requires data migration (PM-1).

    S4 added the 4 Track A codes. S5 adds the 3 Track B codes.
    """

    PERIOD_STARTED = "period_started"
    COKE_COURSE_FINISHED = "coke_course_finished"
    PERIOD_CANCELLED = "period_cancelled"
    STOPPED_COKE = "stopped_coke"
    # S5 -- Track B (analyses + treatment + doctor verdict):
    NO_SHOW = "no_show"
    NOT_TREATED = "not_treated"
    DOCTOR_REJECT = "doctor_reject"
    # S6 -- Track C (other):
    DONE = "done"
    OTHER_CANCELLED = "other_cancelled"


@unique
class PriorityGroup(IntEnum):
    """Phase S11 — list grouping order (spec §1.6).

    IntEnum ordering = position in the rendered list (NEW first, NOT_JOINED last).
    Stored on `CandidateRow.priority_group`. Compute logic lives in
    `potential.services.track_state.priority::compute_priority_group`.
    """

    NEW = 0
    WAITING_PERIOD = 1
    ANALYSES = 2
    TREATMENT = 3
    COKE = 4
    OTHER = 5
    IDLE = 6
    REJECTED = 7
    NOT_JOINED = 8
