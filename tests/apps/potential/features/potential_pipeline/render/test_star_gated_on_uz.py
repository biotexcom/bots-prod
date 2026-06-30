"""Phase B: ⭐ on the potential card is shown only when the contact is dialable."""

from __future__ import annotations

from datetime import datetime

from apps.potential.features.potential_pipeline.render.formatting import (
    format_card_header,
)
from libs.models.contact import Contact
from libs.models.contact_phone import ContactPhone


def _contact(*, has_uz_phone: bool) -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": "T",
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "has_uz_phone": has_uz_phone,
        }
    )


def _phone() -> ContactPhone:
    return ContactPhone(
        id=1,
        contact_id=1,
        phone="+79161234567",
        is_primary=True,
        created_at=datetime.now(),
    )


def test_star_hidden_without_uz() -> None:
    header = format_card_header(_contact(has_uz_phone=False), [_phone()])
    assert "⭐" not in header


def test_star_shown_with_uz() -> None:
    header = format_card_header(_contact(has_uz_phone=True), [_phone()])
    assert "⭐" in header
