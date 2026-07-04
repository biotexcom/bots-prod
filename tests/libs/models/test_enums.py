"""Tests for libs shared models."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from libs.models.contact import Contact
from libs.models.contact_phone import ContactPhone, primary_phone
from libs.models.enums import (
    BloodType,
    City,
    ContactStatus,
    Disposition,
    ManagerRole,
)


class TestManagerRole:
    def test_values(self) -> None:
        assert ManagerRole.OWNER.value == "owner"
        assert ManagerRole.MANAGER.value == "manager"
        assert ManagerRole.TRAINEE.value == "trainee"
        assert ManagerRole.ACCOUNTANT.value == "accountant"

    def test_is_str(self) -> None:
        assert isinstance(ManagerRole.OWNER, str)

    def test_from_string(self) -> None:
        assert ManagerRole("manager") is ManagerRole.MANAGER

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            ManagerRole("invalid")

    def test_has_exactly_four_members(self) -> None:
        # OWNER / MANAGER / TRAINEE / ACCOUNTANT (LABORATORY retired 1c §4.9 —
        # lab operators are whitelist rows, not managers).
        assert len(ManagerRole) == 4


class TestBloodType:
    def test_values_include_unknown(self) -> None:
        assert BloodType.UNKNOWN.value == "Не знаю"

    def test_is_str(self) -> None:
        assert isinstance(BloodType.I_POS, str)

    def test_has_nine_members(self) -> None:
        assert len(BloodType) == 9


class TestCity:
    def test_tashkent_value(self) -> None:
        assert City.TASHKENT.value == "Ташкент"

    def test_has_fourteen_members(self) -> None:
        assert len(City) == 14


class TestContactStatus:
    def test_new_value(self) -> None:
        assert ContactStatus.NEW.value == "new"

    def test_has_eight_members(self) -> None:
        assert len(ContactStatus) == 8


class TestDisposition:
    def test_wants_program_value(self) -> None:
        assert Disposition.WANTS_PROGRAM.value == "wants_program"

    def test_has_fourteen_members(self) -> None:
        assert len(Disposition) == 14


class TestContactInLibs:
    def test_basic_construction(self) -> None:
        now = datetime.now(tz=UTC)
        c = Contact(
            id=1, name="Test", status=ContactStatus.NEW, created_at=now, updated_at=now
        )
        assert c.id == 1
        assert c.name == "Test"

    def test_is_frozen(self) -> None:
        now = datetime.now(tz=UTC)
        c = Contact(id=1, status=ContactStatus.NEW, created_at=now, updated_at=now)
        with pytest.raises(ValidationError):
            c.name = "changed"  # type: ignore[misc]


class TestContactPhoneInLibs:
    def test_basic_construction(self) -> None:
        now = datetime.now(tz=UTC)
        p = ContactPhone(id=1, contact_id=1, phone="+998901234567", created_at=now)
        assert p.phone == "+998901234567"
        assert p.country_code == "UZ"


class TestPrimaryPhoneInLibs:
    def test_returns_primary(self) -> None:
        now = datetime.now(tz=UTC)
        phones = [
            ContactPhone(
                id=1, contact_id=1, phone="+111", is_primary=False, created_at=now
            ),
            ContactPhone(
                id=2, contact_id=1, phone="+222", is_primary=True, created_at=now
            ),
        ]
        assert primary_phone(phones) == "+222"

    def test_fallback_to_first(self) -> None:
        now = datetime.now(tz=UTC)
        phones = [
            ContactPhone(id=1, contact_id=1, phone="+111", created_at=now),
        ]
        assert primary_phone(phones) == "+111"

    def test_empty_returns_empty_string(self) -> None:
        assert primary_phone([]) == ""


# ---- MED0 D7/D2: Surface enum + retired LABORATORY role --------------------------------


def test_laboratory_role_retired() -> None:
    # 1c §4.9: the role is GONE — a stale 'laboratory' string must fail loud.
    from libs.models.enums import ManagerRole

    assert "laboratory" not in {r.value for r in ManagerRole}


def test_surface_members() -> None:
    from libs.models.enums import Surface

    assert Surface.DOCUMENT_READER.value == "document_reader"
    assert {s.value for s in Surface} == {
        "manager_analyses",
        "treatment",
        "lab_operator",
        "doctor_operator",
        "document_reader",
        "qa",
    }


def test_llm_provider_values() -> None:
    from libs.models.enums import LlmProvider

    assert LlmProvider.GEMINI.value == "gemini"
    assert LlmProvider.CLAUDE.value == "claude"


def test_file_source_values() -> None:
    from libs.models.enums import FileSource

    assert {s.value for s in FileSource} == {"lab", "manager", "doctor", "harvest"}


def test_file_category_default_and_members() -> None:
    from libs.models.enums import FileCategory

    assert FileCategory.UNCLASSIFIED.value == "unclassified"
    assert "ultrasound_video" in {c.value for c in FileCategory}
