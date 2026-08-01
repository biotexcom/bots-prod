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
    # Conduit-1c producer (foundation §9 names): the brain dispatched the girl
    # to a lab (fold parity with ACTION_SCHEDULED(kind=analysis)), and the
    # append-only "possible same person" identity link.
    SENT_TO_LAB = "sent_to_lab"
    CONTACT_LINK_SUSPECTED = "contact_link_suspected"
    # Conduit-1d receive (foundation §9 names): lab milestones flowing back
    # through CandidateLabSink, the topic Q&A ledger + its read marker, and
    # the identity "waiting for the manager's same-girl answer" flag.
    LAB_CAME = "lab_came"
    LAB_NO_SHOW = "lab_no_show"
    ANALYSES_COLLECTED = "analyses_collected"
    # primary-and-transition §4.1: the round's FIRST accepted analysis — the ONE
    # boundary fact both this phase's gates and lab-topic-dialog block E read
    # (through compute_primaries; never a live lab read).
    ANALYSIS_ACCEPTED = "analysis_accepted"
    # ф4 §4.5: the conveyor dispatch commit mark — the girl reached her doctor.
    SENT_TO_DOCTOR = "sent_to_doctor"
    # ф5 §4.1: the doctor's pronounced verdict (kind + motivation + evidence) —
    # written by the CandidateDoctorSink adapter, closes the blue 🥼 wait.
    DOCTOR_VERDICT = "doctor_verdict"
    LAB_MESSAGE = "lab_message"
    # ф3 §4.5: the lab-verified «группа крови + резус» — audit trail behind the
    # contacts.blood_type overwrite (read by nobody in the fold today; a future
    # AI-verdict corpus consumes it).
    BLOOD_TYPE_VERIFIED = "blood_type_verified"
    PARTNER_MESSAGES_SEEN = "partner_messages_seen"
    # fix-2 §4.6: [Прочитано] closes ONE performer's conversation.
    # Payload {performer, up_to_event_id}. Replaces PARTNER_MESSAGES_SEEN
    # for new writes; the old event stays readable (database.md §20).
    CONVERSATION_READ = "conversation_read"
    IDENTITY_CHECK_PENDING = "identity_check_pending"
    # fix-3 §4.3: the manager's «нет, другая» answer — suppression key for
    # identity_search.
    IDENTITY_REFUTED = "identity_refuted"
    # Administrative: ReassignService hands a contact to another manager. Written
    # by reassign_service; carried so the event reader can coerce it (a roster
    # fold that includes a reassigned contact must not crash). Not a track action.
    CONTACT_REASSIGNED = "contact_reassigned"
    # fix-3 §4.5F (5a): who switched the program and why — history, not fold
    # input; the program COLUMN stays authoritative.
    PROGRAM_SWITCHED = "program_switched"
    REPEAT_ENTRY_DECISION = "repeat_entry_decision"  # f7 §4.6 (card render: f9)
    DOCTOR_MESSAGE = "doctor_message"  # f7 §4.10/§4.11 (relays + inbox)
    # f9 §4.6: the pre-entry ruling
    PRE_ENTRY_DECISION = "pre_entry_decision"
    # f9 §4.9: manager withdrew the question
    DOCTOR_QUESTION_CANCELLED = "doctor_question_cancelled"


class TrackKind(StrEnum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class TrackStateKind(StrEnum):
    EMPTY = "empty"
    WAITING_PERIOD = "waiting_period"
    COKE_ACTIVE = "coke_active"
    WAITING_COKE = "waiting_coke"
    # COKE_CLOSED dropped (S4): finished -> CLOSED_SUCCESS, stopped -> CLOSED_NEGATIVE.
    ANALYSIS_ACTIVE = "analysis_active"
    TREATMENT_ACTIVE = "treatment_active"  # S5: doctor verdict -> active treatment
    WAITING_DONOR_VERDICT = "waiting_donor_verdict"
    OTHER_ACTIVE = "other_active"
    CLOSED_SUCCESS = "closed_success"
    CLOSED_NEGATIVE = "closed_negative"


class TrackBStageKind(StrEnum):
    """S32: per-stage state for independent Track B stages."""

    EMPTY = "empty"
    ACTIVE = "active"
    CLOSED_SUCCESS = "closed_success"
    CLOSED_NEGATIVE = "closed_negative"


class ProgramType(StrEnum):
    SURROGATE = "surrogate"
    SURROGATE_DONOR = "surrogate_donor"
    DONOR = "donor"


@unique
class FilterCategory(StrEnum):
    """Values persisted in Redis pot:session:{tid}.filter.

    Phase S18b: 6 track-based icon filters per design §4.6.
    Migration of old persisted values handled by
    `apps.potential.services.track_state.filter_migration.parse_filter_or_default`.
    """

    NEW = "new"
    TRACK_A = "track_a"
    TRACK_B = "track_b"
    TRACK_C = "track_c"
    TRACK_D = "track_d"
    IDLE = "idle"


class PotFilterAction(StrEnum):
    """Filter-menu meta actions (Phase S7).

    Values persisted only in callback_data — safe to rename. Worst-case
    packed length: `flm:back_to_list` = 16 bytes; well under 64-byte cap.
    """

    OPEN = "open"  # [🎯 Фильтр] on list footer — opens the menu
    RESET = "reset"  # [🗑 Сбросить] inside menu — clears active filter
    BACK_TO_LIST = "back_to_list"  # [◀ Назад] level 1 — back to list
    BACK_FROM_SUB = "back_sub"  # [◀ Назад] level 2 — back to level 1 categories


class PotSearchAction(StrEnum):
    OPEN = "open"
    RESET = "reset"
    BACK = "back"


class FinalStatus(StrEnum):
    JOINED = "joined"
    ARCHIVED = "archived"
    RETURNED_TO_QUEUE = "returned_to_queue"
    REJECTED = "rejected"


class CardMode(StrEnum):
    NORMAL = "normal"
    OTHER_ACTIVE = "other_active"
    REJECTED = "rejected"
    IN_PROGRAM = "in_program"
    # 1d §D-4.13: display-age > 40 — dispatch actions blocked, ONLY Архив
    # alive; render/derive-level (fixing the DOB lifts it instantly).
    AGE_STOP = "age_stop"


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
    # 1d: the LAB reported she never came (auto-close, bare fact — the
    # manager's reasoned close later supersedes it to the standard NO_SHOW).
    LAB_NO_SHOW = "lab_no_show"
    NOT_TREATED = "not_treated"
    TREATMENT_COMPLETED = "treatment_completed"
    DOCTOR_REJECT = "doctor_reject"
    # S6 -- Track C (other):
    DONE = "done"
    OTHER_CANCELLED = "other_cancelled"


class SubFilterKind(StrEnum):
    """Sub-filter within a multi-icon FilterCategory (S22d §14).

    Values persisted in Redis pot:session:{tid}.sub_filter.
    """

    COKE = "coke"
    PERIOD = "period"
    DOCTOR = "doctor"
    TREATMENT = "treatment"
    ANALYSES = "analyses"
    FLIGHT = "flight"
    DIF = "dif"
    DONOR = "donor"


@unique
class PriorityGroup(IntEnum):
    """List grouping order (NEW first, IDLE last).

    IntEnum ordering = position in the rendered list.
    Stored on `CandidateRow.priority_group`. Compute logic lives in
    `apps.potential.services.track_state.priority::compute_priority_group`.
    """

    NEW = 0
    FINAL = 1
    DIF = 2
    DOCTOR_2ND = 3
    DOCTOR_1ST = 4
    TREATMENT = 5
    ANALYSES = 6
    COKE = 7
    WAITING_PERIOD = 8
    OTHER = 9
    IDLE = 10
