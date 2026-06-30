"""LAB1 models — enums + LabSend round-trip."""

from datetime import UTC, datetime

from apps.lab.models.enums import LabEventType, LabProgram, LabSendStatus
from apps.lab.models.send import LabSend


def test_enums_values() -> None:
    assert LabProgram.SURROGATE_DONOR.value == "surrogate_donor"
    assert LabSendStatus.NO_SHOW.value == "no_show"
    assert set(LabEventType) >= {LabEventType.CAME, LabEventType.TOPIC_RESTORED}


def test_lab_send_round_trips_record_like_dict() -> None:
    row = {
        "id": 1,
        "lab_id": 99,
        "program": "donor",
        "passport_file_id": "f1",
        "status": "announced",
        "board_message_id": None,
        "topic_thread_id": None,
        "snapshot": {},
        "created_at": datetime.now(UTC),
        "last_activity_at": datetime.now(UTC),
    }
    send = LabSend.model_validate(row)
    assert send.program is LabProgram.DONOR
    assert send.status is LabSendStatus.ANNOUNCED
