from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.track_d.dif_skip_flow import (
    create_dif_skip_router,
)


def test_dif_skip_router_created() -> None:
    router = create_dif_skip_router()
    assert router.name == "dif_skip_flow"
