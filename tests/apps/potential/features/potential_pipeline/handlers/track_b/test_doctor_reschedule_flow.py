"""doctor_reschedule compound flow — ONE factory, two configs."""

from __future__ import annotations

import pytest

from apps.potential.features.potential_pipeline.handlers.track_b.doctor_reschedule_flow import (  # noqa: E501
    DOCTOR_1ST_RESCHEDULE_CONFIG,
    DOCTOR_2ND_RESCHEDULE_CONFIG,
    Doctor1stRescheduleSG,
    Doctor2ndRescheduleSG,
    DoctorRescheduleConfig,
    create_doctor_reschedule_router,
)


@pytest.mark.parametrize(
    "config", [DOCTOR_1ST_RESCHEDULE_CONFIG, DOCTOR_2ND_RESCHEDULE_CONFIG]
)
def test_router_registers_handlers(config: DoctorRescheduleConfig) -> None:
    """Parent: stage1_input + stage1_confirm + stage1_cancel + stage2_calendar
    + stage2_cancel — the compound 2-stage shape (handlers-potential.md §37)."""
    router = create_doctor_reschedule_router(config)
    assert router.name == config.router_name
    assert len(router.message.handlers) == 1
    assert len(router.callback_query.handlers) == 4
    assert len(router.sub_routers) == 1


def test_sgs_are_distinct_and_complete() -> None:
    # Widen to object — guards against accidental class aliasing at runtime,
    # which mypy would otherwise reject as a non-overlapping identity check.
    first: object = Doctor1stRescheduleSG
    second: object = Doctor2ndRescheduleSG
    assert first is not second
    for sg in (Doctor1stRescheduleSG, Doctor2ndRescheduleSG):
        for name in (
            "waiting_input",
            "waiting_normalizing",
            "waiting_llm_review",
            "waiting_new_date",
        ):
            assert hasattr(sg, name)


def test_configs_target_their_stage() -> None:
    assert DOCTOR_1ST_RESCHEDULE_CONFIG.stage == "doctor_1st"
    assert DOCTOR_2ND_RESCHEDULE_CONFIG.stage == "doctor_2nd"
