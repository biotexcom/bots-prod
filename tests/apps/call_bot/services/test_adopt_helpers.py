"""The adopt merge rules (LOCKED §6/§20) — pure, exhaustive."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from apps.call_bot.services.adopt import merge_phones, merged_fields
from apps.call_bot.services.contact_form_service import PhoneUpdate
from libs.models.contact import Contact
from libs.models.contact_phone import ContactPhone

NOW = datetime(2026, 7, 1, tzinfo=UTC)


def _existing(phone: str, *, primary: bool = False, telegram: bool = False) -> ContactPhone:
    return ContactPhone(
        id=len(phone),
        contact_id=1,
        phone=phone,
        country_code="UZ",
        is_primary=primary,
        has_telegram=telegram,
        telegram_username="zaynab" if telegram else None,
        created_at=NOW,
    )


def _entered(phone: str, *, primary: bool = False, iso: str = "UZ") -> PhoneUpdate:
    return PhoneUpdate(
        phone=phone,
        country_code=iso,
        is_primary=primary,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


def _contact(**kw: object) -> Contact:
    return Contact(id=1, created_at=NOW, updated_at=NOW, **kw)  # type: ignore[arg-type]


class TestMergedFields:
    def test_a_missing_form_field_keeps_the_existing_value(self) -> None:
        existing = _contact(name="Зайнаб", age=27)

        fields = merged_fields({"name": None, "age": None}, existing)

        assert fields["name"] == "Зайнаб"
        assert fields["age"] == 27

    def test_a_present_form_field_overwrites(self) -> None:
        existing = _contact(name="Зайнаб", age=27)

        fields = merged_fields({"name": "Зайнаб Каримова", "age": 28}, existing)

        assert fields["name"] == "Зайнаб Каримова"
        assert fields["age"] == 28

    def test_both_missing_stays_none(self) -> None:
        fields = merged_fields({"age": None}, _contact())

        assert fields["age"] is None


class TestMergePhones:
    def test_existing_numbers_are_never_lost(self) -> None:
        # «должны все сохраниться» — owner.
        merged = merge_phones(
            [_existing("+998901111111", primary=True), _existing("998902222222")],
            [_entered("998903333333", primary=True)],
            cap=10,
        )

        assert [r["phone"] for r in merged.rows] == [
            "+998901111111",
            "998902222222",
            "998903333333",
        ]

    def test_existing_flags_survive_the_merge(self) -> None:
        merged = merge_phones(
            [_existing("+998901111111", primary=True, telegram=True)],
            [],
            cap=10,
        )

        assert merged.rows[0]["has_telegram"] is True
        assert merged.rows[0]["telegram_username"] == "zaynab"

    def test_the_same_number_in_another_spelling_is_not_added_twice(self) -> None:
        merged = merge_phones(
            [_existing("+998901111111", primary=True)],
            [_entered("998901111111", primary=True)],
            cap=10,
        )

        assert len(merged.rows) == 1

    def test_the_managers_star_wins_when_it_survives(self) -> None:
        merged = merge_phones(
            [_existing("+998901111111", primary=True)],
            [_entered("998903333333", primary=True)],
            cap=10,
        )

        starred = [r["phone"] for r in merged.rows if r["is_primary"]]
        assert starred == ["998903333333"]

    def test_the_first_uzbek_number_wins_when_the_star_was_trimmed(self) -> None:
        existing = [_existing(f"+99890111{i:04d}") for i in range(10)]
        merged = merge_phones(existing, [_entered("998903333333", primary=True)], cap=10)

        starred = [r["phone"] for r in merged.rows if r["is_primary"]]
        assert starred == ["+998901110000"]

    def test_an_existing_primary_wins_when_no_uzbek_number_is_left(self) -> None:
        merged = merge_phones(
            [_existing("+995571078522", primary=True)],
            [_entered("995571078533", iso="GE")],
            cap=10,
        )

        starred = [r["phone"] for r in merged.rows if r["is_primary"]]
        assert starred == ["+995571078522"]

    @pytest.mark.parametrize(
        ("existing_count", "entered_count"),
        [(0, 1), (1, 1), (3, 2), (8, 5), (10, 3)],
    )
    def test_exactly_one_star_in_every_case(
        self, existing_count: int, entered_count: int
    ) -> None:
        existing = [
            _existing(f"+99890111{i:04d}", primary=(i == 0))
            for i in range(existing_count)
        ]
        entered = [
            _entered(f"99890222{i:04d}", primary=(i == 0)) for i in range(entered_count)
        ]

        merged = merge_phones(existing, entered, cap=10)

        assert sum(1 for r in merged.rows if r["is_primary"]) == 1

    def test_the_surplus_over_the_cap_is_dropped_silently(self) -> None:
        existing = [
            _existing(f"+99890111{i:04d}", primary=(i == 0)) for i in range(8)
        ]
        entered = [_entered(f"99890222{i:04d}") for i in range(5)]

        merged = merge_phones(existing, entered, cap=10)

        assert len(merged.rows) == 10
        assert merged.dropped == 3
        # Every EXISTING number survived — only entered surplus is discarded.
        for e in existing:
            assert any(r["phone"] == e.phone for r in merged.rows)

    def test_has_uz_phone_comes_from_the_kept_set(self) -> None:
        # A girl who keeps an Uzbek number and is adopted with a Georgian one
        # must NOT drop out of обзвон eligibility.
        merged = merge_phones(
            [_existing("+998901111111", primary=True)],
            [_entered("995571078522", iso="GE")],
            cap=10,
        )

        assert merged.has_uz_phone is True

    def test_has_uz_phone_is_false_without_an_uzbek_number(self) -> None:
        merged = merge_phones(
            [_existing("+995571078522", primary=True)],
            [_entered("995571078533", iso="GE")],
            cap=10,
        )

        assert merged.has_uz_phone is False
