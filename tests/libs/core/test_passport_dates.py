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


def test_expiry_exactly_today_is_not_expired() -> None:
    # boundary: valid THROUGH the expiry date — expired only STRICTLY after it.
    checks = passport_date_checks({"Действителен до": "06.07.2026"}, today=TODAY)
    assert checks is not None and checks.expired is False


def test_issue_exactly_today_is_not_in_future() -> None:
    # boundary: issued today is valid — «in the future» only STRICTLY after today.
    checks = passport_date_checks({"Дата выдачи": "06.07.2026"}, today=TODAY)
    assert checks is not None and checks.issue_in_future is False


def test_perception_contract_keys_produce_full_date_facts() -> None:
    # vision-speed: the eye now returns FIXED keys — age must not silently
    # vanish because the key list only knew human labels.
    checks = passport_date_checks(
        {
            "surname": "KARIMOVA",
            "given_name": "AZIZA",
            "dob": "1998-04-12",
            "passport_no": "AB1234567",
            "expiry_date": "2029-01-15",
        },
        today=date(2026, 7, 31),
    )
    assert checks is not None
    assert checks.age == 28
    assert checks.expired is False


def test_out_of_order_dates_flag_false() -> None:
    # the field's whole purpose: dob < issue < expiry must hold. Here the issue
    # date precedes the birth date — a forgery signal → date_order_ok is False.
    checks = passport_date_checks(
        {
            "Дата рождения": "01.01.2000",
            "Дата выдачи": "01.01.1999",  # issued BEFORE birth → impossible
            "Действителен до": "01.01.2030",
        },
        today=TODAY,
    )
    assert checks is not None and checks.date_order_ok is False
