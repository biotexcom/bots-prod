"""Tests for disposition enums and frozensets."""

from call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    HOT_DISPOSITIONS,
    NOT_REACHED_DISPOSITIONS,
    STREAK_DISPOSITIONS,
    TRASH_DISPOSITIONS,
    WARM_DISPOSITIONS,
    ContactStatus,
    Disposition,
    TrashReason,
)


class TestContactStatus:
    def test_has_8_values(self) -> None:
        assert len(ContactStatus) == 8

    def test_values(self) -> None:
        expected = {"new", "assigned", "called", "warm", "hot", "archived", "blocked", "in_program"}
        assert {s.value for s in ContactStatus} == expected


class TestDisposition:
    def test_has_13_values(self) -> None:
        assert len(Disposition) == 13

    def test_answer_dispositions_are_subset(self) -> None:
        assert ANSWER_DISPOSITIONS <= set(Disposition)

    def test_not_reached_dispositions_are_subset(self) -> None:
        assert NOT_REACHED_DISPOSITIONS <= set(Disposition)

    def test_answer_and_not_reached_are_disjoint(self) -> None:
        assert ANSWER_DISPOSITIONS & NOT_REACHED_DISPOSITIONS == frozenset()

    def test_answer_plus_not_reached_covers_all(self) -> None:
        assert ANSWER_DISPOSITIONS | NOT_REACHED_DISPOSITIONS == set(Disposition)

    def test_trash_dispositions_count(self) -> None:
        assert len(TRASH_DISPOSITIONS) == 4

    def test_streak_dispositions_count(self) -> None:
        assert len(STREAK_DISPOSITIONS) == 4

    def test_hot_dispositions(self) -> None:
        assert HOT_DISPOSITIONS == frozenset({Disposition.WANTS_PROGRAM})

    def test_warm_dispositions(self) -> None:
        assert WARM_DISPOSITIONS == frozenset({Disposition.THINKING})

    def test_streak_and_trash_are_disjoint(self) -> None:
        assert STREAK_DISPOSITIONS & TRASH_DISPOSITIONS == frozenset()


class TestTrashReason:
    def test_has_5_values(self) -> None:
        assert len(TrashReason) == 5

    def test_all_trash_dispositions_map_to_trash_reason(self) -> None:
        trash_values = {d.value for d in TRASH_DISPOSITIONS}
        reason_values = {r.value for r in TrashReason}
        assert trash_values <= reason_values
