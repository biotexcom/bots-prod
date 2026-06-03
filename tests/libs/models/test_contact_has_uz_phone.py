from datetime import datetime

from libs.models.contact import Contact


def _row(**extra: object) -> dict[str, object]:
    base = {"id": 1, "created_at": datetime.now(), "updated_at": datetime.now()}
    return base | extra


def test_has_uz_phone_defaults_false() -> None:
    assert Contact.model_validate(_row()).has_uz_phone is False


def test_has_uz_phone_reads_from_row() -> None:
    assert Contact.model_validate(_row(has_uz_phone=True)).has_uz_phone is True
