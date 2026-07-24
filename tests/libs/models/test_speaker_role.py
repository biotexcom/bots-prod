"""F2-45: SpeakerRole lives in libs (the speech composer is libs-side and libs
must not import apps.*); the doctor package re-exports it unchanged."""

from apps.doctor.models import enums as doctor_enums
from libs.models.enums import SpeakerRole


def test_lab_operator_member_exists() -> None:
    assert SpeakerRole.LAB_OPERATOR.value == "lab_operator"


def test_doctor_reexport_is_the_same_object() -> None:
    assert doctor_enums.SpeakerRole is SpeakerRole


def test_legacy_values_unchanged() -> None:
    # The [HH:MM #id] Name (role) prefix vocabulary is brain-pinned — moving the
    # enum must not change a single persisted/prompted value.
    assert {m.value for m in SpeakerRole} == {
        "doctor",
        "chief_doctor",
        "nurse",
        "manager",
        "owner",
        "lab_operator",
    }
