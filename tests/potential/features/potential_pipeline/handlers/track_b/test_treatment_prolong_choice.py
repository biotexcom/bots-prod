"""Phase S13 sub-scope C — TreatmentProlongChoice router structure.

Smoke tests for the 2-button choice screen + date-only / clarify / back
paths. Full E2E scenarios live in tests/potential/scenarios/.
"""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.treatment_prolong_choice import (  # noqa: E501
    TreatmentProlongChoice,
    TreatmentProlongChoiceSG,
    create_treatment_prolong_choice_router,
)


def test_callback_prefix_is_tpc() -> None:
    """PM-S5c-6 callback-prefix uniqueness: `tpc` is the new S13 prefix."""
    assert TreatmentProlongChoice.__prefix__ == "tpc"


def test_choice_callback_pack_unpack_roundtrip() -> None:
    cb = TreatmentProlongChoice(choice="date_only", contact_id=42)
    packed = cb.pack()
    unpacked = TreatmentProlongChoice.unpack(packed)
    assert unpacked.choice == "date_only"
    assert unpacked.contact_id == 42


def test_states_group_two_states() -> None:
    """`waiting_choice` (intermediate screen) + `waiting_end_date` (calendar)."""
    names = {s.split(":")[-1] for s in TreatmentProlongChoiceSG.__state_names__}
    assert names == {"waiting_choice", "waiting_end_date"}


def test_router_has_handlers() -> None:
    """Entry + 3 choice handlers + calendar SAVE + calendar CANCEL = 6 callbacks."""
    router = create_treatment_prolong_choice_router()
    # Entry on TrackBSub.TREATMENT_PROLONG + 3 choice buttons (back/clarify/date_only)
    # + calendar SAVE + calendar CANCEL = 6.
    assert len(router.callback_query.handlers) == 6


def test_choice_literal_values_match_inventory() -> None:
    """Sanity: all three TreatmentProlongChoice values pack/unpack."""
    for choice in ("date_only", "clarify", "back"):
        cb = TreatmentProlongChoice(choice=choice, contact_id=1)  # type: ignore[arg-type]
        TreatmentProlongChoice.unpack(cb.pack())
