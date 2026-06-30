from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_d.not_flown_flow import (
    create_not_flown_router,
)


def test_not_flown_router_created() -> None:
    router = create_not_flown_router()
    assert router.name == "not_flown_flow"
