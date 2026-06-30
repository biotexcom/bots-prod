from datetime import date

from apps.potential.features.potential_pipeline.render.track_line import active_circle


def test_active_circle_upcoming_is_yellow() -> None:
    today = date(2026, 6, 2)
    assert active_circle(date(2026, 6, 5), today) == "🟡"


def test_active_circle_today_is_yellow() -> None:
    today = date(2026, 6, 2)
    assert active_circle(today, today) == "🟡"


def test_active_circle_overdue_is_orange() -> None:
    today = date(2026, 6, 2)
    assert active_circle(date(2026, 5, 30), today) == "🟠"
