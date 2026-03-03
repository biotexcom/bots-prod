"""Tests for Manager model."""

from datetime import UTC, datetime

import pytest

from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager


def _now() -> datetime:
    return datetime.now(UTC)


class TestManagerModel:
    def test_create_with_all_fields(self) -> None:
        now = _now()
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            real_name="Anna Ivanova",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=now,
        )
        assert m.id == 1
        assert m.telegram_id == 123456789
        assert m.name == "Anna"
        assert m.real_name == "Anna Ivanova"
        assert m.role is ManagerRole.MANAGER
        assert m.is_active is True
        assert m.created_at == now

    def test_real_name_defaults_to_none(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=_now(),
        )
        assert m.real_name is None

    def test_role_coerced_from_string(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            role="owner",  # type: ignore[arg-type]
            is_active=True,
            created_at=_now(),
        )
        assert m.role is ManagerRole.OWNER

    def test_missing_required_field_raises(self) -> None:
        with pytest.raises(Exception):  # noqa: B017
            Manager(  # type: ignore[call-arg]
                id=1,
                telegram_id=123456789,
                # name is missing
                role=ManagerRole.MANAGER,
                is_active=True,
                created_at=_now(),
            )

    def test_model_dump_roundtrip(self) -> None:
        now = _now()
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            real_name="Anna Ivanova",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=now,
        )
        data = m.model_dump()
        m2 = Manager.model_validate(data)
        assert m == m2

    def test_sip_line_defaults_to_none(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123,
            name="Test",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=_now(),
        )
        assert m.sip_line is None

    def test_sip_line_set(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123,
            name="Test",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=_now(),
            sip_line="10001",
        )
        assert m.sip_line == "10001"

    def test_frozen(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=_now(),
        )
        with pytest.raises(Exception):  # noqa: B017
            m.name = "Changed"
