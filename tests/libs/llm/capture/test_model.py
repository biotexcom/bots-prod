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


def test_registry_key_is_operator_scoped_triple() -> None:
    # ф3 carry-in 1 (Variant A): two operators in ONE topic (same dialog_key)
    # get DISTINCT keys — the operator id is the 3rd tuple element, so operator
    # A's ✅ can only ever close A's own dialog.
    a = DialogMeta(
        surface=Surface.LAB_OPERATOR,
        party="lab",
        flow_run_id="f-a",
        initiator_id=11,
        dialog_key=42,
    )
    b = DialogMeta(
        surface=Surface.LAB_OPERATOR,
        party="lab",
        flow_run_id="f-b",
        initiator_id=22,
        dialog_key=42,
    )
    assert a.registry_key == (Surface.LAB_OPERATOR.value, 42, 11)
    assert b.registry_key == (Surface.LAB_OPERATOR.value, 42, 22)
    assert a.registry_key != b.registry_key


def test_registry_key_defaults_key_to_initiator() -> None:
    meta = DialogMeta(
        surface=Surface.QA, party="manager", flow_run_id="f", initiator_id=9
    )
    assert meta.registry_key == (Surface.QA.value, 9, 9)
