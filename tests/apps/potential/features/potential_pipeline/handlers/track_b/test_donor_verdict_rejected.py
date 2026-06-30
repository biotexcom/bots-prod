"""donor_verdict_rejected_flow — compound 2-stage (LLM → calendar)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_b.donor_verdict_rejected_flow import (  # noqa: E501
    DonorVerdictRejectedSG,
    create_donor_verdict_rejected_flow_router,
)


def test_states_group_two_stages() -> None:
    names = {s.split(":")[-1] for s in DonorVerdictRejectedSG.__state_names__}
    assert names == {
        "waiting_input",
        "waiting_normalizing",
        "waiting_llm_review",
        "waiting_date",
    }


def test_router_has_stage1_and_stage2_handlers() -> None:
    parent = create_donor_verdict_rejected_flow_router()
    cb_count = len(parent.callback_query.handlers)
    msg_count = len(parent.message.handlers)
    assert msg_count >= 1, "stage1 on_input message handler"
    assert cb_count >= 3, "stage1_cancel + stage2_calendar + stage2_cancel"
