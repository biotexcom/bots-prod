"""ProducerMsg — model-facing result/refusal strings for the producer MCP tools.

These are returned to the BRAIN (the Claude producer), NOT shown to the manager:
the brain reads them and composes the manager-facing bilingual reply itself. So
they are plain ENGLISH (internal model signals), never `_t(ru, uz)`. Centralized
here so they are not scattered inline and so a later conveyor tool surface
(doctor / treatment) can lift the shared subset into `libs/` when it actually
needs them (rule of three — no speculative shared module yet).

Convention: `error:` = malformed tool call (fix the args); `refused:` = a valid
call blocked by a business gate; everything else = a success result line.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apps.potential.services.track_state.pending_verdict import PendingDoctor


@dataclass(frozen=True, slots=True)
class ProducerMsg:
    # -- generic gate ---------------------------------------------------------
    NOT_CONFIRMED = "error: not confirmed — present a confirm screen and wait for ✅"
    NO_CONTACT_IN_CONTEXT = (
        "error: no girl in the dialog context — this tool works only inside "
        "a girl's 🧪 dialog (developers notified)"
    )

    @staticmethod
    def staged(tool: str) -> str:
        """fix-3 §4.6: the action passed every check and is parked for the ✅ —
        the press commits it in code, so the confirm text must describe exactly
        what was staged."""
        return f"staged: {tool} — will commit on ✅"

    # -- send_to_lab ----------------------------------------------------------
    SEND_BAD_ARGS = (
        "error: bad arguments — lab_id must be an integer, "
        "program one of the enum values"
    )
    APPOINTMENT_DATE_ISO = "error: appointment_date must be ISO YYYY-MM-DD"
    STAGE_ALREADY_ACTIVE = "analyses stage already active"
    # primary-and-transition §4.3: closes the Review-[10] auto-persist backdoor —
    # a send may not carry the program past the wall the switch tool refuses.
    SEND_PROGRAM_LOCKED = (
        "refused: the program is locked for this cycle — her first analysis is "
        "already accepted, so a send must use her CURRENT program. Changing it "
        "is the doctor's decision: he switches the program himself, and only "
        "then does the top-up send go out."
    )
    SEND_NO_PASSPORT = (
        "no passport on file — ask for a passport photo (or, if you have just "
        "read one, stage link_by_passport first on this compose turn)"
    )
    # fix-4 §4.9: the reader could not see the DOB zone — the passport was NOT
    # saved (a dob-less row would diverge the age gate from the card).
    PASSPORT_DOB_UNREADABLE = (
        "refused: the date of birth was not readable — the passport was NOT "
        "saved; ask the manager for a clearer photo showing the DOB"
    )

    @staticmethod
    def passport_stale_note(read_date: object) -> str:
        """vision-speed §4.5: a NOTE the brain relays as its one extra caveat
        sentence — never a refusal. It names only what the manager can see (a
        read date and an offer), never a record, a table or a session
        (case-bank C37)."""
        return (
            f"; note: the passport was read on {read_date}, more than 2 months "
            "ago — you may offer a fresh photo; the send proceeds"
        )

    @staticmethod
    def unknown_program(program: object, programs: object) -> str:
        return f"error: unknown program {program!r} — one of {programs}"

    @staticmethod
    def lab_unknown(lab_id: object) -> str:
        return f"lab {lab_id} unknown or inactive"

    @staticmethod
    def lab_not_loaded(lab_id: object) -> str:
        return (
            f"refused: lab {lab_id} is not loaded in the running bot "
            "(added after start?) — a bot restart is required"
        )

    @staticmethod
    def sent(send_id: object) -> str:
        return f"sent: send_id={send_id}"

    @staticmethod
    def sent_event_write_failed(send_id: object) -> str:
        return f"sent: send_id={send_id} (event write failed — developers notified)"

    # -- link_by_passport -----------------------------------------------------
    NO_PASSPORT_FILE = (
        "no passport file on this turn — ask the manager to resend the photo"
    )
    LINK_BAD_ARGS = (
        "error: bad arguments — surname/given_name/passport_no/doc_type are required"
    )
    LINKED_CONTACT_ID_INT = "error: linked_contact_id must be an integer"
    DOB_ISO = "error: dob must be ISO YYYY-MM-DD"

    @staticmethod
    def unknown_doc_type(doc_type: object) -> str:
        return f"error: unknown doc_type {doc_type!r}"

    # -- set_switch_program ---------------------------------------------------
    SWITCH_BAD_ARGS = "error: bad arguments — program required"
    SWITCH_REASON_REQUIRED = (
        "error: a program CHANGE needs the reason in both languages (full_ru + full_uz)"
    )
    DECIDED_BY_INVALID = 'error: decided_by must be "manager" or "doctor"'
    # primary-and-transition §4.3: REPLACES the fix-3 §4.14 after-came refusal —
    # the boundary is her first ACCEPTED analysis, not her arrival.
    SWITCH_AFTER_PRIMARIES = (
        "refused: her first analysis of this cycle is already accepted — the "
        "program decision now belongs to her doctor. Relay her wish to him "
        "(ask_doctor where the program is still askable, otherwise "
        "deliver_to_doctor) and tell the manager whose decision it is now."
    )

    @staticmethod
    def program_set(program: object) -> str:
        return f"program set: {program}"

    # -- reschedule_send ------------------------------------------------------
    NEW_DATE_ISO = "error: new_date must be ISO YYYY-MM-DD"
    RESCHEDULE_STAGE_NOT_ACTIVE = (
        "refused: no active analyses stage — nothing to reschedule"
    )
    RESCHEDULE_NO_SEND = "refused: active stage without a lab dispatch"
    PREV_PAYLOAD_INCOMPLETE = "error: the previous dispatch payload is incomplete"

    @staticmethod
    def sent_event_not_found(send_id: object) -> str:
        return f"refused: SENT_TO_LAB event for send {send_id} not found"

    @staticmethod
    def passport_unavailable(passport_id: object) -> str:
        return f"refused: passport {passport_id} unavailable"

    @staticmethod
    def rescheduled(new_send_id: object) -> str:
        return f"rescheduled: send_id={new_send_id}"

    @staticmethod
    def rescheduled_event_write_failed(new_send_id: object) -> str:
        return (
            f"rescheduled: send_id={new_send_id} "
            "(event write failed — developers notified)"
        )

    # -- close_send -----------------------------------------------------------
    CLOSE_BAD_ARGS = "error: bad arguments — full_ru + full_uz required"
    CLOSE_FULL_NON_EMPTY = "error: full_ru and full_uz must be non-empty — the reason"
    CLOSE_DATE_ISO = "error: close_date must be ISO YYYY-MM-DD"
    NOTHING_TO_CLOSE = (
        "refused: no active analyses stage and no 🔴 no-show — nothing to close"
    )
    CLOSED_NO_SHOW = "closed: reasoned no-show recorded"

    @staticmethod
    def close_pending_verdict(which: PendingDoctor) -> str:
        """The bilingual close-refusal shown while a doctor verdict is pending."""
        # ф4 close seatbelt — a manager-facing bilingual `reply=` (RU/UZ), not an
        # English brain signal: the girl cannot be closed until her doctor rules.
        doc_ru = "1-го врача" if which == "doctor_1st" else "2-го врача"
        doc_uz = "1-shifokor" if which == "doctor_1st" else "2-shifokor"
        return (
            f"⛔ Ждём заключение {doc_ru} — закрыть можно после его вердикта. / "
            f"{doc_uz} xulosasini kutyapmiz — yopish undan keyin mumkin."
        )

    # -- deliver_to_topic -----------------------------------------------------
    TEXT_UZ_REQUIRED = "error: text_uz is required — the message in Uzbek"
    DELIVER_IDS_INT = "error: lab_id must be an integer"
    NOT_DISPATCHED_YET = (
        "refused: she has not been dispatched yet — her lab topic is born with "
        "the dispatch, so send her to the lab first"
    )
    # lab-one §4.8: past the first accepted analysis the round completes
    # normally — the manager can no longer pull it back.
    RESCHEDULE_AFTER_PRIMARIES = (
        "refused: her first analysis of this cycle is already accepted — the "
        "round completes normally; a reschedule is not available now. Tell the "
        "manager in her words."
    )
    CLOSE_AFTER_PRIMARIES = (
        "refused: her first analysis of this cycle is already accepted — the "
        "round completes normally; closing it is not available now. Tell the "
        "manager in her words."
    )
    # lab-one §4.4. MACHINE-facing English carrying a Russian SENSE hint — the
    # brain composes the manager-facing wording; never turn it into a template.
    LAB_CHANNEL_CLOSED = (
        "refused: her lab round is closed and its channel is gone — a new "
        "dispatch opens a fresh one; tell the manager in her words (sense: "
        "оформите направление снова)"
    )

    @staticmethod
    def delivered(message_id: object) -> str:
        return f"delivered: message_id={message_id}"

    # -- deliver_to_doctor (f7 §4.11) ------------------------------------------
    TEXT_RU_REQUIRED = "error: text_ru is required — the message in Russian"
    DOCTOR_BAD_ARG = "error: doctor must be 1 (treatment/surrogacy) or 2 (donor)"
    DOCTOR_NOT_REACHED = (
        "refused: she has not reached that doctor yet — there is no case to "
        "post into; tell the manager the question can be asked once the girl "
        "is dispatched to the doctor"
    )

    # -- ask_doctor (f9 §4.1) --------------------------------------------------
    LAB_QUESTION_ALREADY_OPEN = (
        "refused: a lab question is already open for this girl — wait for the "
        "answer before asking the next one"
    )
    REPEAT_FACTS_REQUIRED = (
        "error: kind=repeat_entry needs repeat_source, repeat_birth (YYYY-MM) "
        "and repeat_cesarean"
    )
    SURROGATE_DENIED_PRE_ENTRY = (
        "the doctor closed the surrogate program pre-entry (before analyses)"
    )
    DONOR_DENIED_PRE_ENTRY = "the doctor denied her as a donor pre-entry"

    @staticmethod
    def question_sent(message_id: object) -> str:
        """The ask_doctor success line — the posted question's message id."""
        return f"question sent: message_id={message_id}"

    @staticmethod
    def ask_kind_unknown(kind: str, allowed: list[str]) -> str:
        """The ask_doctor `kind` is outside the closed set — name the options."""
        return f"error: unknown kind «{kind}» — use one of {', '.join(allowed)}"

    # -- search_identity ------------------------------------------------------
    SEARCH_BAD_ARGS = "error: bad arguments — passport_no required"
    NO_MATCHES = "no matches"
    # queue №3: the CODE posted the confrontation; the brain says nothing
    # this turn and waits for her button.
    CONFRONTATION_POSTED = (
        "confrontation posted with the buttons — say nothing this turn, "
        "she answers by pressing"
    )

    # -- record_identity_answer ----------------------------------------------
    IDENTITY_IDS_INT = "error: other_contact_id must be an integer"
    IDENTITY_ANSWER_INVALID = 'error: answer must be "refuted" or "pending"'
    IDENTITY_RECORDED = "identity check recorded — the card shows the waiting line"
    IDENTITY_REFUTED_RECORDED = "identity answer recorded — not the same person"

    # -- gate reasons (fed into `refused: {reason}`) --------------------------
    DONOR_REJECTED_FINAL = "the 2nd doctor rejected her as a donor (medically final)"
    # primary-and-transition §4.5: the surrogate twin — a standing block the
    # doctor lifts from his OWN surface with a newer verdict (latest-wins).
    SURROGATE_REJECTED_FINAL = (
        "the 1st doctor rejected her for the surrogate program (medically "
        "final) — a new ruling from him is the only way back"
    )
    DONOR_AGE_UNVERIFIABLE = "donor age unverifiable — need passport DOB or anketa age"

    @staticmethod
    def surrogate_age_blocked(age: object) -> str:
        return f"programs unavailable — she is {age}"

    @staticmethod
    def donor_age_exceeds(age: object, limit: object) -> str:
        return f"donor age {age} exceeds the {limit} limit"
