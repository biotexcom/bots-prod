"""Property tests for the passport date facts (Post-work test-quality gate,
vision-speed).

The example tests pin the known boundaries; these pin the INVARIANTS for any
perception output: the fields dict comes from an LLM read — adversarial by
nature — so the computer must never crash on it, a candidate MRZ line is
always taken verbatim from the input, and `expired` tracks the calendar
exactly for every parseable printed expiry."""

from __future__ import annotations

from datetime import date

from hypothesis import given, settings
from hypothesis import strategies as st

from libs.core.passport_dates import mrz_candidate_line, passport_date_checks

_TODAY = date(2026, 7, 31)

#: What an eye can emit: arbitrary short labels mapped to arbitrary text —
#: including MRZ-ish lines, dates in any format, and plain garbage.
_fields = st.dictionaries(
    keys=st.text(max_size=30),
    values=st.text(max_size=90),
    max_size=6,
)


@given(fields=_fields)
@settings(max_examples=100)
def test_any_perception_output_never_crashes(fields: dict[str, str]) -> None:
    result = passport_date_checks(fields, today=_TODAY)
    if result is not None:
        # Every fact is either absent or the declared type — no smuggled junk.
        assert result.age is None or isinstance(result.age, int)
        assert result.expired is None or isinstance(result.expired, bool)
        assert result.issue_in_future is None or isinstance(
            result.issue_in_future, bool
        )
        assert result.date_order_ok is None or isinstance(result.date_order_ok, bool)


@given(fields=_fields)
@settings(max_examples=100)
def test_a_candidate_mrz_line_is_verbatim_from_the_input(
    fields: dict[str, str],
) -> None:
    line = mrz_candidate_line(fields)
    if line is not None:
        assert 25 <= len(line) <= 50
        assert any(line in str(value) for value in fields.values())


@given(
    expiry=st.dates(min_value=date(1990, 1, 1), max_value=date(2050, 12, 31)),
)
@settings(max_examples=100)
def test_expired_iff_the_printed_expiry_is_before_today(expiry: date) -> None:
    checks = passport_date_checks(
        {"date of expiry": expiry.strftime("%d.%m.%Y")}, today=_TODAY
    )
    assert checks is not None
    assert checks.expired is (expiry < _TODAY)
