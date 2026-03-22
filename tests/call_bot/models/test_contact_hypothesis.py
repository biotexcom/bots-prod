"""Hypothesis property-based tests for Contact model."""

from datetime import datetime

from hypothesis import given, settings

from call_bot.models.contact import Contact
from tests import strategies as st_mod


@settings(max_examples=50)
@given(
    contact_id=st_mod.contact_ids,
    phone=st_mod.phones,
    name=st_mod.names,
    city=st_mod.cities,
    age=st_mod.ages,
    height=st_mod.heights,
    weight=st_mod.weights,
    children_count=st_mod.children_counts,
    cesarean_count=st_mod.cesarean_counts,
    blood_type=st_mod.blood_types,
    source=st_mod.sources,
    created_at=st_mod.aware_datetimes,
    updated_at=st_mod.aware_datetimes,
)
def test_contact_roundtrip(
    contact_id: int,
    phone: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: str | None,
    blood_type: str | None,
    source: str | None,
    created_at: datetime,
    updated_at: datetime,
) -> None:
    """Contact survives model_dump -> model_validate roundtrip for any valid input."""
    contact = Contact(
        id=contact_id,
        phone=phone,
        name=name,
        city=city,
        age=age,
        height=height,
        weight=weight,
        children_count=children_count,
        cesarean_count=cesarean_count,
        blood_type=blood_type,
        source=source,
        created_at=created_at,
        updated_at=updated_at,
    )
    restored = Contact.model_validate(contact.model_dump())
    assert restored == contact


@settings(max_examples=50)
@given(phone=st_mod.phones, created_at=st_mod.aware_datetimes)
def test_contact_minimal_always_valid(phone: str, created_at: datetime) -> None:
    """Contact with only required fields is always valid."""
    contact = Contact(
        id=1,
        phone=phone,
        created_at=created_at,
        updated_at=created_at,
    )
    assert contact.phone == phone
    assert contact.name is None
