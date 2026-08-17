"""T42 (queue §13, step C): the lab is UNWIRED from the relay. Nothing deleted.

The relay existed because the manager could not be in the lab's room. He is in
it now — the Russian half of the pair — so the correspondence copy on his card,
its unread badge and the duty belt that policed «did the answer leave the room»
are all describing a problem that no longer exists.

Step C is an UNWIRING on purpose (queue §13's fix shape): every arm below still
exists, still works, and is still driven by the DOCTOR. T44's sweep is what
decides whether anything is dead enough to delete.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.fold import fold_card_states

_LAB_SINK = Path("apps/potential/adapters/lab_sink.py")
_DOCTOR_SINK = Path("apps/potential/adapters/doctor_sink.py")
_LAB_DIALOG_PROVIDER = Path("apps/lab/providers/dialog.py")
_DOCTOR_OPERATOR_PROVIDER = Path("apps/doctor/providers/operator.py")


def _lab_message(event_id: int) -> CandidateEvent:
    return CandidateEvent(
        id=event_id,
        contact_id=101,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "direction": "lab",
            "section": "analyses",
            "performer": "lab",
            "text_uz": "Probirka tayyor",
            "text_ru": "Пробирка готова",
        },
        created_at=datetime(2026, 8, 7, tzinfo=UTC),
        created_by=1,
    )


def test_the_lab_no_longer_writes_a_thread_message() -> None:
    """The words are in her room. A second copy on the card would be the same
    sentence twice, in two places, one of them unreplyable."""
    assert "fire_thread_notify(" not in _LAB_SINK.read_text(encoding="utf-8")


def test_the_doctor_thread_arm_is_untouched() -> None:
    """Step C unwires the LAB. The doctor still relays, so it still draws."""
    assert "fire_thread_notify" in _DOCTOR_SINK.read_text(encoding="utf-8")


def test_the_lab_unread_badge_stops_counting() -> None:
    folded = fold_card_states([_lab_message(1), _lab_message(2)], now=date(2026, 8, 7))
    assert folded.unseen_lab_msgs == 0


def test_the_doctor_badge_still_counts() -> None:
    """The two lanes were always separate — a lab read never closed a doctor
    message — and unwiring one must not touch the other."""
    source = Path("apps/potential/services/track_state/fold.py").read_text(
        encoding="utf-8"
    )
    assert "unseen_doctor_msgs=(" in source
    assert "ConversationPerformer.DOCTOR_1ST" in source


def test_the_lab_event_itself_still_lands() -> None:
    """UNWIRE, not delete: history, the advisor and the reports all read
    `LAB_MESSAGE`, and none of them is part of the relay."""
    body = _LAB_SINK.read_text(encoding="utf-8")
    assert "event_type=EventType.LAB_MESSAGE" in body


def test_the_relay_duty_belt_is_unwired_from_the_lab() -> None:
    """Its premise was «the answer never leaves this room». It leaves by being
    said now. The CHECK stays in libs — T44's sweep owns its fate."""
    lab = _LAB_DIALOG_PROVIDER.read_text(encoding="utf-8")
    assert "relay_duty=RelayDutyCheck(" not in lab
    # ...and the surviving seatbelt discharges by REPLY, not by a dead button.
    assert "relay_by_reply=True" in lab
    assert "relay_by_confirm" not in lab


def test_the_doctors_own_belts_are_untouched() -> None:
    doctor = _DOCTOR_OPERATOR_PROVIDER.read_text(encoding="utf-8")
    assert "SelfReportCheck(" in doctor
    # The no-button rework deleted the doctor's relay hand too — both group
    # surfaces now discharge by REPLY (nothing travels through the bot).
    assert "relay_by_reply=True" in doctor


def test_the_manager_card_keeps_send_reschedule_close_and_program() -> None:
    """C16: only the lab CORRESPONDENCE arms die. Everything the manager DOES
    about her analyses is untouched."""
    tools = Path("apps/potential/mcp_producer_tools.py").read_text(encoding="utf-8")
    for surviving in (
        "send_to_lab",
        "reschedule_send",
        "close_send",
        "set_switch_program",
    ):
        assert surviving in tools, surviving
