"""fix-6 T5c (owner 2026-07-28): «может добавить менеджеру в потенциальных,
чтобы с базы имена врачей подставлялись?»

The names stay DATA — nothing is hardcoded in a brain file (clarify 3 stands).
The code injects them into the producer's STATE through the ONE legal
potential→doctor crossing, `libs/doctor_link`.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

from apps.potential.features.potential_pipeline.handlers.track_b import (
    producer_dialog,
)
from apps.potential.services.producer_state import compose_doctors_line

_first_turn_prompt = producer_dialog._first_turn_prompt


def test_the_line_names_each_program_s_doctor() -> None:
    line = compose_doctors_line(
        {"surrogate_verdict": "Беletskaya Natalya", "donor_verdict": "Ivanov Ivan"}
    )
    assert line == "doctors: surrogate — Беletskaya Natalya · donor — Ivanov Ivan"


def test_a_half_seeded_registry_names_only_what_it_holds() -> None:
    assert (
        compose_doctors_line({"donor_verdict": "Ivanov Ivan"})
        == "doctors: donor — Ivanov Ivan"
    )


def test_an_unseeded_registry_yields_no_line() -> None:
    assert compose_doctors_line({}) == ""


def test_the_prompt_carries_the_line_when_there_is_one() -> None:
    prompt = _first_turn_prompt(
        history="HISTORY:\n—",
        labs_lines="1 · Optimal · Toshkent",
        input_text="отправь её в пятницу",
        doctors_line="doctors: surrogate — Ivanov Ivan",
    )
    assert "doctors: surrogate — Ivanov Ivan" in prompt


def test_the_prompt_omits_the_line_entirely_when_empty() -> None:
    # An unseeded dev stand must not ship a dangling «doctors:» header.
    prompt = _first_turn_prompt(
        history="HISTORY:\n—",
        labs_lines="1 · Optimal · Toshkent",
        input_text="отправь её в пятницу",
    )
    assert "doctors:" not in prompt


async def test_the_adapter_reads_the_names_off_the_registry() -> None:
    from apps.doctor.adapters.doctor_link import BoardDoctorDispatcher
    from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
    from apps.doctor.models.enums import DoctorGroupLabel
    from apps.doctor.models.enums import DoctorDutyKind

    registry = DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=1, tg_group_id=-100500, label=DoctorGroupLabel.DOCTOR_1
            ),
        ),
        duties=(
            DutyRow(
                duty_id=1,
                doctor_id=10,
                doctor_telegram_id=1010,
                doctor_full_name="Ivanov Ivan",
                duty=DoctorDutyKind.SURROGATE_VERDICT,
                group_db_id=1,
                tg_group_id=-100500,
                is_primary=True,
            ),
        ),
    )
    dispatcher = BoardDoctorDispatcher(
        registry=registry,
        reader=AsyncMock(),
        case_repo=AsyncMock(),
        board=AsyncMock(),
        delivery=AsyncMock(),
        sender=AsyncMock(),
        delivered=AsyncMock(),
    )
    names = await dispatcher.doctor_names()
    # Only the seeded duty appears — a missing one is simply omitted.
    assert names == {"surrogate_verdict": "Ivanov Ivan"}
