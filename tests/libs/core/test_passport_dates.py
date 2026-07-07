"""#2: RELATIVE-date reasoning moves to CODE — models are unreliable at
temporal arithmetic (live: called a past issue date «in the future»)."""

from datetime import date

import pytest

from libs.core.passport_dates import PassportDateChecks, passport_date_checks

TODAY = date(2026, 7, 6)


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (  # printed RU labels, dd.mm.yyyy — the live-acceptance shape
            {
                "Дата рождения": "12.03.1991",
                "Дата выдачи": "06.10.2025",
                "Действителен до": "06.10.2035",
            },
            PassportDateChecks(
                age=35, expired=False, issue_in_future=False, date_order_ok=True
            ),
        ),
        (  # expired document
            {"Дата рождения": "01.01.1990", "Действителен до": "01.01.2020"},
            PassportDateChecks(
                age=36, expired=True, issue_in_future=None, date_order_ok=None
            ),
        ),
        (  # issue in the future (forgery signal)
            {"Дата выдачи": "01.01.2027"},
            PassportDateChecks(
                age=None, expired=None, issue_in_future=True, date_order_ok=None
            ),
        ),
        (  # MRZ TD3 line 2 wins over printed junk (dob 910312, expiry 351006)
            {
                "MRZ": "AB12345671UZB9103122F3510061<<<<<<<<<<<<<<06",
                "Дата рождения": "not-a-date",
            },
            PassportDateChecks(
                age=35, expired=False, issue_in_future=None, date_order_ok=None
            ),
        ),
        (  # UZ labels + ISO format
            {"Tug'ilgan sanasi": "1991-03-12"},
            PassportDateChecks(
                age=35, expired=None, issue_in_future=None, date_order_ok=None
            ),
        ),
    ],
)
def test_passport_date_checks(
    fields: dict[str, str], expected: PassportDateChecks
) -> None:
    assert passport_date_checks(fields, today=TODAY) == expected


def test_nothing_parseable_returns_none() -> None:
    assert passport_date_checks({"garbage": "zzz"}, today=TODAY) is None


def test_age_boundary_day_before_birthday() -> None:
    checks = passport_date_checks({"date of birth": "07.07.1991"}, today=TODAY)
    assert checks is not None and checks.age == 34  # birthday tomorrow
