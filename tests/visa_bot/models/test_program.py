"""Tests for Program model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.enums import ProgramStatus
from visa_bot.models.program import Program

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_program(**overrides) -> Program:
    defaults = {
        "id": UUID("dddddddd-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Program.model_validate(defaults)


class TestProgramCreation:
    def test_minimal_fields(self) -> None:
        prog = _make_program()
        assert prog.girl_id == UUID("12345678-1234-1234-1234-123456789abc")

    def test_defaults(self) -> None:
        prog = _make_program()
        assert prog.program_number == 1
        assert prog.pregnancy_days is None
        assert prog.pregnancy_input_date is None
        assert prog.birth_date is None
        assert prog.status == ProgramStatus.ACTIVE
        assert prog.finished_at is None

    def test_with_pregnancy(self) -> None:
        prog = _make_program(
            pregnancy_days=120,
            pregnancy_input_date=date(2026, 2, 1),
        )
        assert prog.pregnancy_days == 120
        assert prog.pregnancy_input_date == date(2026, 2, 1)

    def test_born_status(self) -> None:
        prog = _make_program(
            status=ProgramStatus.BORN,
            birth_date=date(2026, 3, 20),
            finished_at=date(2026, 3, 20),
        )
        assert prog.status == ProgramStatus.BORN
        assert prog.birth_date == date(2026, 3, 20)

    def test_second_program(self) -> None:
        prog = _make_program(program_number=2)
        assert prog.program_number == 2

    def test_enum_coercion(self) -> None:
        prog = _make_program(status="miscarriage")
        assert prog.status == ProgramStatus.MISCARRIAGE


class TestProgramFrozen:
    def test_immutable(self) -> None:
        prog = _make_program()
        with pytest.raises(ValidationError):
            prog.status = ProgramStatus.BORN
