"""T44 (queue §13, step B): what the consumer sweep proved dead is deleted.

Step C unwired (T42); this deletes, and only what a fresh grep showed had ZERO
consumers outside its own definition. The permanent lock below is the point: a
future session reaching for `RelayDutyCheck` would be rebuilding a belt whose
premise — «the answer never leaves this room» — stopped being true the day the
manager got a room to read.
"""

from __future__ import annotations

from tests.boundary_helpers import iter_repo_files

_DELETED = (
    "RelayDutyCheck",
    "_relay_duty_violation",
    "relay_duty=",
    "LAB_OPEN_QUESTION",
    "OpenQuestion",
    "cancelled_by_manager",
)


def _hits(name: str) -> list[str]:
    return [
        str(path)
        for path in (
            *iter_repo_files(suffix=".py", under="apps"),
            *iter_repo_files(suffix=".py", under="libs"),
        )
        if name in path.read_text(encoding="utf-8")
    ]


def test_no_module_constructs_a_relay_duty_check() -> None:
    for name in _DELETED:
        assert _hits(name) == [], f"{name} is back: {_hits(name)}"


def test_the_claim_guards_sibling_arms_all_survive() -> None:
    """Step B deletes what is DEAD, never a neighbour. `SelfReportCheck` is the
    lab's one remaining seatbelt, and the other three arms belong to surfaces
    this phase never touched."""
    from libs.llm.hooks import claim_guard

    for surviving in (
        "SelfReportCheck",
        "ClaimGuard",
        "ToolClaim",
        "ExcuseClaim",
        "CandidateCoverageCheck",
    ):
        assert hasattr(claim_guard, surviving), surviving


def test_the_doctors_own_templates_are_untouched() -> None:
    """`list_show` / `list_hide` read as lab symbols in the plan's B list, but
    the sweep found the only live ones are the DOCTOR's own — a different class
    in a different app. The lab's went with the [📋] toggle at T13."""
    from apps.doctor.features.board.templates import DoctorBoardTemplates

    assert hasattr(DoctorBoardTemplates, "list_show")
    assert hasattr(DoctorBoardTemplates, "list_hide")

    from apps.lab.features.board.templates import BoardTemplates

    assert not hasattr(BoardTemplates, "list_show")
    assert not hasattr(BoardTemplates, "cancelled_by_manager")


def test_the_shared_topic_group_templates_still_serve_the_doctor() -> None:
    """`no_writing_here` / `flood_wait` were on the B list too. T27 deleted the
    LAB's reach to them, not the templates — the doctor renders both."""
    from libs.templates.topic_group import TopicGroupTemplates

    assert hasattr(TopicGroupTemplates, "no_writing_here")
    assert hasattr(TopicGroupTemplates, "flood_wait")
