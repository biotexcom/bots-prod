"""analyses_reschedule compound flow structure (Phase S14 Rule 11)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.analyses_reschedule_flow import (  # noqa: E501
    AnalysesRescheduleSG,
    create_analyses_reschedule_router,
)


def test_router_has_name() -> None:
    router = create_analyses_reschedule_router()
    assert router.name == "analyses_reschedule_flow"


def test_sg_defines_required_states() -> None:
    assert hasattr(AnalysesRescheduleSG, "waiting_input")
    assert hasattr(AnalysesRescheduleSG, "waiting_new_date")


def test_router_registers_handlers() -> None:
    """Parent owns: stage1_input (message) + stage1_cancel + stage2_calendar + stage2_cancel."""
    router = create_analyses_reschedule_router()
    assert len(router.message.handlers) == 1
    assert len(router.callback_query.handlers) == 3


def test_includes_text_input_llm_sub_router() -> None:
    router = create_analyses_reschedule_router()
    assert len(router.sub_routers) == 1
