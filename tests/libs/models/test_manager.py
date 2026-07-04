"""Tests for Manager model."""

from datetime import UTC, datetime

import pytest

from libs.models.enums import ManagerRole
from libs.models.manager import Manager


def _now() -> datetime:
    return datetime.now(UTC)


class TestManagerModel:
    def test_create_with_all_fields(self) -> None:
        now = _now()
        m = Manager(
            id=1,
            telegram_id=123456789,
            pseudonym="Anna",
            real_name="Anna Ivanova",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=now,
        )
        assert m.id == 1
        assert m.telegram_id == 123456789
        assert m.pseudonym == "Anna"
        assert m.real_name == "Anna Ivanova"
        assert m.role is ManagerRole.MANAGER
        assert m.is_active is True
        assert m.created_at == now

    def test_optional_fields_default_to_none(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            pseudonym="Anna",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=_now(),
        )
        assert m.real_name is None
        assert m.email is None
        assert m.email_password is None
        assert m.unitalk_login is None
        assert m.unitalk_password is None
        assert m.sip_line is None

    def test_role_coerced_from_string(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            pseudonym="Anna",
            role="owner",
            is_active=True,
            created_at=_now(),
        )
        assert m.role is ManagerRole.OWNER

    def test_missing_required_field_raises(self) -> None:
        with pytest.raises(Exception):  # noqa: B017
            Manager(  # type: ignore[call-arg]
                id=1,
                telegram_id=123456789,
                # pseudonym is missing
                role=ManagerRole.MANAGER,
                is_active=True,
                created_at=_now(),
            )

    def test_model_dump_roundtrip(self) -> None:
        now = _now()
        m = Manager(
            id=1,
            telegram_id=123456789,
            pseudonym="Anna",
            real_name="Anna Ivanova",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=now,
        )
        data = m.model_dump()
        m2 = Manager.model_validate(data)
        assert m == m2

    def test_frozen(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            pseudonym="Anna",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=_now(),
        )
        with pytest.raises(Exception):  # noqa: B017
            m.pseudonym = "Changed"  # type: ignore[misc]


# ---- 1c §4.9: the LABORATORY role + Manager.lab_id are retired (operators
# live in call_bot.lab_partner_operators, not managers). No lab fields remain.
