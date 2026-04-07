"""Hypothesis property-based tests for Manager model."""

from datetime import datetime

from hypothesis import given, settings

from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from tests import strategies as st_mod


@settings(max_examples=50)
@given(
    manager_id=st_mod.contact_ids,
    telegram_id=st_mod.telegram_ids,
    pseudonym=st_mod.manager_names,
    role=st_mod.manager_roles,
    created_at=st_mod.aware_datetimes,
)
def test_manager_roundtrip(
    manager_id: int,
    telegram_id: int,
    pseudonym: str,
    role: ManagerRole,
    created_at: datetime,
) -> None:
    """Manager survives model_dump -> model_validate roundtrip."""
    manager = Manager(
        id=manager_id,
        telegram_id=telegram_id,
        pseudonym=pseudonym,
        role=role,
        is_active=True,
        created_at=created_at,
    )
    restored = Manager.model_validate(manager.model_dump())
    assert restored == manager


@settings(max_examples=50)
@given(
    telegram_id=st_mod.telegram_ids,
    pseudonym=st_mod.manager_names,
    role=st_mod.manager_roles,
    created_at=st_mod.aware_datetimes,
)
def test_manager_role_preserved(
    telegram_id: int,
    pseudonym: str,
    role: ManagerRole,
    created_at: datetime,
) -> None:
    """Role enum is preserved through serialization."""
    manager = Manager(
        id=1,
        telegram_id=telegram_id,
        pseudonym=pseudonym,
        role=role,
        is_active=True,
        created_at=created_at,
    )
    data = manager.model_dump()
    assert data["role"] == role.value
    restored = Manager.model_validate(data)
    assert restored.role is role
