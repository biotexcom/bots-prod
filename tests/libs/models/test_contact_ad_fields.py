"""Contact gains AD3 ad-origin + first-call marker fields."""

from datetime import UTC, datetime

from libs.models.contact import Contact


def _base() -> dict[str, object]:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return {"id": 1, "created_at": now, "updated_at": now}


def test_ad_fields_default_none() -> None:
    contact = Contact.model_validate(_base())
    assert contact.source is None
    assert contact.ad_first_called_at is None


def test_ad_fields_populate_from_row() -> None:
    called = datetime(2026, 5, 30, 12, 0, tzinfo=UTC)
    contact = Contact.model_validate(
        {**_base(), "source": "telegram_ad", "ad_first_called_at": called}
    )
    assert contact.source == "telegram_ad"
    assert contact.ad_first_called_at == called
