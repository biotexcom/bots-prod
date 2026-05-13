"""S25 Bug 7: joined_handler converted to date picker (JoinedPickerSG)."""

from __future__ import annotations

from potential.features.potential_pipeline.handlers.finale.joined_handler import (
    JoinedPickerSG,
    create_finale_joined_router,
)


def test_router_has_name() -> None:
    router = create_finale_joined_router()
    assert router.name == "potential_pipeline_finale_joined"


def test_router_has_three_handlers() -> None:
    """S25 Bug 7: entry + calendar + cancel = 3 handlers."""
    router = create_finale_joined_router()
    assert len(router.callback_query.handlers) == 3


def test_sg_defines_waiting_date() -> None:
    assert hasattr(JoinedPickerSG, "waiting_date")
