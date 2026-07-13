from libs.llm.capture.model import (
    DialogMeta,
    DialogOutcome,
    TurnKind,
    party_for_surface,
)
from libs.models.enums import Surface


def test_turn_kind_v1_values() -> None:
    assert {k.value for k in TurnKind} == {
        "message",
        "brain_reply",
        "tool_call",
        "tool_result",
        "error",
    }


def test_outcome_v1_values() -> None:
    assert {o.value for o in DialogOutcome} == {
        "confirmed",
        "cancelled",
        "error",
        "answered",
    }


def test_party_for_surface_covers_every_surface() -> None:
    expected = {
        Surface.MANAGER_ANALYSES: "manager",
        Surface.TREATMENT: "manager",
        Surface.QA: "manager",
        Surface.LAB_OPERATOR: "lab",
        Surface.DOCTOR_OPERATOR: "doctor",
        Surface.DOCUMENT_READER: "code",
    }
    for surface in Surface:  # a NEW enum member must fail loudly here
        assert party_for_surface(surface) == expected[surface]


def test_meta_defaults() -> None:
    meta = DialogMeta(
        surface=Surface.QA,
        party="manager",
        flow_run_id="f-1",
        initiator_id=7,
    )
    assert meta.dialog_key is None and meta.contact_id is None
    assert dict(meta.context) == {}
