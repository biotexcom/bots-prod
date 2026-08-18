"""The trigger runner's pure half — parsing and harness construction.

Nothing here spawns `claude`: the parser is tested against stream lines
CAPTURED from a live run (selfheal-f7a T12 step 1, 2026-08-18), so the tests
stay fast and honest at the same time.
"""

from __future__ import annotations

import json
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tooling.skills.trigger_bank.runner import (
    Answer,
    BankQuestion,
    _already_asked,
    build_harness,
    load_bank,
    skills_opened,
)


def test_skills_opened_reads_the_completed_assistant_event() -> None:
    """`content_block_start` names the tool but carries an EMPTY input — the
    arguments arrive as `input_json_delta` — so the skill's own name is only
    readable from the completed `assistant` event. Probed live 2026-08-18."""
    stream = [
        json.dumps({"type": "system", "subtype": "init", "skills": ["a", "b"]}),
        json.dumps(
            {
                "type": "stream_event",
                "event": {
                    "type": "content_block_start",
                    "content_block": {
                        "type": "tool_use",
                        "name": "Skill",
                        "input": {},
                    },
                },
            }
        ),
        json.dumps(
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Skill",
                            "input": {"skill": "docker-patterns"},
                        }
                    ]
                },
            }
        ),
    ]

    assert skills_opened(stream) == ("docker-patterns",)


def test_other_tools_are_not_skills() -> None:
    """A session reads files and runs commands constantly; only `Skill` counts."""
    stream = [
        json.dumps(
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {"type": "tool_use", "name": "Read", "input": {"x": "y"}},
                        {"type": "text", "text": "thinking"},
                    ]
                },
            }
        )
    ]

    assert skills_opened(stream) == ()


def test_skills_opened_keeps_order_and_drops_repeats() -> None:
    def opened(name: str) -> str:
        return json.dumps(
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Skill",
                            "input": {"skill": name},
                        }
                    ]
                },
            }
        )

    assert skills_opened([opened("b"), opened("a"), opened("b")]) == ("b", "a")


def test_a_malformed_line_is_skipped_not_fatal() -> None:
    """A truncated JSONL tail must not lose the answers before it."""
    assert skills_opened(["not json", "", "{}"]) == ()


def test_a_run_that_opened_nothing_scores_a_negative_correctly() -> None:
    answer = Answer(
        question=BankQuestion("what time is it", should_trigger=False, target="dry"),
        opened=(),
        model="haiku",
    )

    assert answer.correct is True


def test_opening_the_target_scores_a_positive() -> None:
    question = BankQuestion("write a Dockerfile", should_trigger=True, target="docker")

    assert Answer(question, ("docker",), "haiku").correct is True
    assert Answer(question, ("redis",), "haiku").correct is False


def test_a_failed_session_is_recorded_wrong_never_dropped() -> None:
    """A crashed question that silently vanished would inflate the accuracy of
    whatever survived — the baseline has to count it."""
    question = BankQuestion("q", should_trigger=True, target="dry")

    answer = Answer(question, (), "haiku", error="timeout")

    assert answer.correct is False
    assert answer.error == "timeout"


def test_an_errored_negative_question_still_scores_wrong() -> None:
    """Mutation killer: without the `error` guard in `correct`, a crashed
    NEGATIVE question (nothing opened, should_trigger=False) reads as a true
    negative and scores correct — the one shape the test above cannot see."""
    question = BankQuestion("q", should_trigger=False, target="dry")

    assert Answer(question, (), "haiku", error="exit 1").correct is False


@given(lines=st.lists(st.text(max_size=200), max_size=30))
def test_skills_opened_never_raises_and_never_repeats(lines: list[str]) -> None:
    """The parser reads a subprocess stream it does not control — arbitrary
    garbage must be skipped, never fatal, and the result stays repeat-free."""
    opened = skills_opened(lines)

    assert len(set(opened)) == len(opened)


@settings(suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(
    rows=st.lists(
        st.tuples(st.text(max_size=40), st.none() | st.sampled_from(["exit 1"])),
        max_size=20,
    )
)
def test_resume_set_is_exactly_the_error_free_queries(
    tmp_path: Path, rows: list[tuple[str, str | None]]
) -> None:
    """The resume invariant behind the whole top-up workflow: whatever mix of
    answered and errored rows the file holds, the asked-set is exactly the
    queries with at least one error-free row."""
    out = tmp_path / "baseline.jsonl"
    out.write_text(
        "".join(json.dumps({"query": q, "error": e}) + "\n" for q, e in rows),
        encoding="utf-8",
    )

    assert _already_asked(out) == {q for q, e in rows if e is None}


def test_load_bank_names_its_target_from_the_filename(tmp_path: Path) -> None:
    bank = tmp_path / "docker-patterns.json"
    bank.write_text(
        json.dumps([{"query": "q1", "should_trigger": True}]), encoding="utf-8"
    )

    questions = load_bank(bank)

    assert questions == (BankQuestion("q1", True, "docker-patterns"),)


def test_the_harness_exposes_only_the_skills_directory(tmp_path: Path) -> None:
    """Measured 2026-08-18: asked a bank-shaped question INSIDE this repo, the
    session read `docs/development/handoff/` and followed the dev-cycle spine
    instead of answering — CLAUDE.md and the SessionStart hooks win the first
    turn. A bank run in the repo measures the process spine, not skill routing.
    """
    skills = tmp_path / "skills"
    (skills / "x").mkdir(parents=True)
    (skills / "x" / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")

    project = build_harness(skills, tmp_path / "harness")

    assert (project / ".claude" / "skills" / "x" / "SKILL.md").is_file()
    assert not (project / "CLAUDE.md").exists()
    assert not (project / ".claude" / "hooks").exists()
    assert not (project / ".claude" / "settings.json").exists()
    assert not (project / ".claude" / "commands").exists()
    assert not (project / ".claude" / "rules").exists()


def test_building_the_harness_twice_is_idempotent(tmp_path: Path) -> None:
    """T13 runs three models back to back; a second build must not explode on
    the symlink the first one left."""
    skills = tmp_path / "skills"
    (skills / "x").mkdir(parents=True)

    first = build_harness(skills, tmp_path / "harness")
    second = build_harness(skills, tmp_path / "harness")

    assert first == second
    assert (second / ".claude" / "skills" / "x").is_dir()


def test_a_failed_question_is_retried_on_resume(tmp_path: Path) -> None:
    """An `error` row is NOT an answer, so resume must ask it again.

    Measured 2026-08-18: 16 of 80 haiku questions exited 1 under concurrency
    and every one succeeded on a standalone retry. Counting them as done would
    freeze a transient hole into the baseline for good.
    """
    out = tmp_path / "baseline.jsonl"
    out.write_text(
        json.dumps({"query": "answered", "error": None})
        + "\n"
        + json.dumps({"query": "crashed", "error": "exit 1"})
        + "\n",
        encoding="utf-8",
    )

    assert _already_asked(out) == {"answered"}


def test_resume_ignores_a_half_written_last_line(tmp_path: Path) -> None:
    out = tmp_path / "baseline.jsonl"
    out.write_text(
        json.dumps({"query": "good", "error": None}) + '\n{"query": "tru',
        encoding="utf-8",
    )

    assert _already_asked(out) == {"good"}
