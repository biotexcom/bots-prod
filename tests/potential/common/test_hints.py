"""compute_hint -- picks the first matching predicate; returns formatted template."""

from hypothesis import given
from hypothesis import strategies as st

from potential.common.hints import HintRule, compute_hint

TABLE = (
    HintRule(lambda d: d >= 3, "far:{n}"),
    HintRule(lambda d: d in (1, 2), "near:{n}"),
    HintRule(lambda d: d == 0, "today"),
    HintRule(lambda d: -3 <= d <= -1, "overdue:{n}"),
    HintRule(lambda d: d <= -4, "critical:{n}"),
)


def test_today_branch() -> None:
    assert compute_hint(0, TABLE) == "today"


def test_near_branch_uses_abs() -> None:
    assert compute_hint(2, TABLE) == "near:2"


def test_overdue_branch_uses_abs() -> None:
    assert compute_hint(-2, TABLE) == "overdue:2"


def test_empty_table_returns_empty_string() -> None:
    assert compute_hint(0, ()) == ""


def test_first_matching_rule_wins() -> None:
    ambiguous = (
        HintRule(lambda d: d >= 0, "A"),
        HintRule(lambda d: d == 0, "B"),
    )
    assert compute_hint(0, ambiguous) == "A"


def test_far_branch_uses_abs() -> None:
    assert compute_hint(5, TABLE) == "far:5"


def test_critical_branch_uses_abs() -> None:
    assert compute_hint(-10, TABLE) == "critical:10"


@given(st.integers(min_value=-100, max_value=100))
def test_hint_is_deterministic(days_diff: int) -> None:
    a = compute_hint(days_diff, TABLE)
    b = compute_hint(days_diff, TABLE)
    assert a == b
