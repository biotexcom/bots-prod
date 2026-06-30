"""Tests for disposition enums and frozensets."""

from apps.call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    HOT_DISPOSITIONS,
    NON_CALL_DISPOSITIONS,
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
        expected = {
            "new",
            "assigned",
            "called",
            "warm",
            "hot",
            "archived",
            "blocked",
            "in_program",
        }
        assert {s.value for s in ContactStatus} == expected


class TestDisposition:
    def test_has_14_values(self) -> None:
        assert len(Disposition) == 14

    def test_answer_dispositions_are_subset(self) -> None:
        assert set(Disposition) >= ANSWER_DISPOSITIONS

    def test_not_reached_dispositions_are_subset(self) -> None:
        assert set(Disposition) >= NOT_REACHED_DISPOSITIONS

    def test_answer_and_not_reached_are_disjoint(self) -> None:
        assert frozenset() == ANSWER_DISPOSITIONS & NOT_REACHED_DISPOSITIONS

    def test_answer_plus_not_reached_plus_non_call_covers_all(self) -> None:
        assert set(Disposition) == (
            ANSWER_DISPOSITIONS | NOT_REACHED_DISPOSITIONS | NON_CALL_DISPOSITIONS
        )

    def test_trash_dispositions_count(self) -> None:
        assert len(TRASH_DISPOSITIONS) == 4

    def test_streak_dispositions_count(self) -> None:
        assert len(STREAK_DISPOSITIONS) == 4

    def test_hot_dispositions(self) -> None:
        assert frozenset({Disposition.WANTS_PROGRAM}) == HOT_DISPOSITIONS

    def test_warm_dispositions(self) -> None:
        assert frozenset({Disposition.THINKING}) == WARM_DISPOSITIONS

    def test_streak_and_trash_are_disjoint(self) -> None:
        assert frozenset() == STREAK_DISPOSITIONS & TRASH_DISPOSITIONS


class TestTrashReason:
    def test_has_5_values(self) -> None:
        assert len(TrashReason) == 5

    def test_all_trash_dispositions_map_to_trash_reason(self) -> None:
        trash_values = {d.value for d in TRASH_DISPOSITIONS}
        reason_values = {r.value for r in TrashReason}
        assert trash_values <= reason_values
