"""analyses_submit router structure (Phase S14 Rule 8 — DatePicker flow)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.track_b.analyses_submit import (
    AnalysesSubmittedDateSG,
    create_analyses_submit_router,
)


def test_router_has_name() -> None:
    router = create_analyses_submit_router()
    assert router.name == "analyses_submit"


def test_sg_defines_waiting_date() -> None:
    assert hasattr(AnalysesSubmittedDateSG, "waiting_date")


def test_router_registers_entry_and_calendar_and_cancel() -> None:
    """Parent router owns entry + date-select + CANCEL."""
    router = create_analyses_submit_router()
    # Inner date_picker router has 1 handler (entry_filter match).
    # Parent has 2 handlers: on_calendar_step + on_cancel.
    # Total callback handlers on parent: 2.
    # The entry handler lives in the included date_picker sub-router.
    inner_routers = router.sub_routers
    assert len(inner_routers) == 1
    # Parent has calendar + cancel = 2 handlers.
    assert len(router.callback_query.handlers) == 2
