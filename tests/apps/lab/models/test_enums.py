from apps.lab.models.enums import FileVerdict, Freshness, LabEventType


def test_new_event_types_present() -> None:
    assert LabEventType.ANALYSIS_SLOTTED.value == "analysis_slotted"
    assert LabEventType.ANALYSIS_REJECTED.value == "analysis_rejected"
    assert LabEventType.FILE_QUEUED.value == "file_queued"
    assert LabEventType.COLLECTED.value == "collected"


def test_verdict_values_stable() -> None:
    assert FileVerdict.ACCEPTED_STALE.value == "accepted_stale"
    assert Freshness.TOO_OLD.value == "too_old"


def test_not_an_ultrasound_verdict_present_and_stable() -> None:
    assert FileVerdict.NOT_AN_ULTRASOUND.value == "not_an_ultrasound"


def test_wrong_dob_verdict_present_and_stable() -> None:
    """lab-dob-cross-check: a PERSISTED analytics value — it is written into
    `lab_events.payload` and can never be renamed afterwards."""
    assert FileVerdict.REJECTED_WRONG_DOB.value == "rejected_wrong_dob"
