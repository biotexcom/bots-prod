"""Run the trigger bank: does a session open the skill the question needs?

The selfheal probe runner executes `cmd:`/`text:` strings per repair row, and
skill-creator's `run_eval.py` asks "did MY description trigger" about one
description in isolation. Neither answers "which skill does a session open
among eighty", which is the only question a restructure can be judged by — so
this is built rather than bent.

Run:
    uv run python -m tooling.skills.trigger_bank.runner \
        --skills-dir ~/.claude/skills --model haiku --out baseline/haiku.jsonl

Output is APPEND-ONLY JSONL, one object per question, so a stalled run
resumes instead of restarting — 80 questions x 3 models is the phase's only
paid work and it draws on the shared Max 20x rate limit
(`.claude/rules/claude-budget.md`).
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

import structlog

logger = structlog.get_logger(__name__)

#: One question may legitimately take several turns (the session may read a
#: file before opening a skill), but a bank question is never real work.
DEFAULT_MAX_TURNS = 4
DEFAULT_TIMEOUT_S = 300
#: Concurrency, deliberately small: the draw is on the SHARED rate limit that
#: the bot's own Claude surfaces use, not on a private pool.
DEFAULT_WORKERS = 4


class AnswerRow(TypedDict):
    """One JSONL line — the CROSS-PHASE contract, not a private detail.

    f7b re-runs this bank on the same three models and compares against the
    baseline these rows make up, so the key set is part of the deliverable.
    """

    query: str
    target: str
    should_trigger: bool
    opened: list[str]
    model: str
    correct: bool
    error: str | None


@dataclass(frozen=True, slots=True)
class BankQuestion:
    """One written probe: a question, and whether its skill should open."""

    query: str
    should_trigger: bool
    #: The skill this bank belongs to — the answer we are scoring against.
    target: str


@dataclass(frozen=True, slots=True)
class Answer:
    """What one session actually did with one question."""

    question: BankQuestion
    #: Every skill the session opened, in order. Empty = it opened none.
    opened: tuple[str, ...]
    model: str
    #: Set when the session never produced a usable answer. Such a row is
    #: still WRITTEN and still scores wrong: dropping it would inflate the
    #: accuracy of whatever survived.
    error: str | None = None

    def __post_init__(self) -> None:
        # The scoring rule reads "errored ⇒ opened nothing"; enforced here so
        # no future call site can record a half-answer that scores by accident.
        if self.error is not None and self.opened:
            raise ValueError("an errored answer cannot carry opened skills")

    @property
    def correct(self) -> bool:
        if self.error is not None:
            return False
        hit = self.question.target in self.opened
        return hit is self.question.should_trigger

    def as_row(self) -> AnswerRow:
        return {
            "query": self.question.query,
            "target": self.question.target,
            "should_trigger": self.question.should_trigger,
            "opened": list(self.opened),
            "model": self.model,
            "correct": self.correct,
            "error": self.error,
        }


def skills_opened(stream: Iterable[str]) -> tuple[str, ...]:
    """Which skills a `claude -p --output-format stream-json` run opened.

    Read from the COMPLETE `assistant` events: `content_block_start` carries
    the tool name but an EMPTY input (the arguments stream in as
    `input_json_delta`), so the skill's own name is only there at the end.

    Probed live 2026-08-18 — the call is `name="Skill"` with
    `input={"skill": "<name>"}`. A malformed line is skipped rather than
    fatal: a truncated JSONL tail must not lose the answers before it.
    """
    opened: list[str] = []
    for line in stream:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            # json.loads IS the validator; TypeError is NOT caught, because
            # `stream` is typed Iterable[str] and a non-string reaching here
            # is a bug that should surface, not a line to skip.
            continue
        if not isinstance(event, dict) or event.get("type") != "assistant":
            continue
        for block in event.get("message", {}).get("content", []) or []:
            if block.get("type") != "tool_use" or block.get("name") != "Skill":
                continue
            name = (block.get("input") or {}).get("skill")
            if isinstance(name, str) and name not in opened:
                opened.append(name)
    return tuple(opened)


def load_bank(path: Path) -> tuple[BankQuestion, ...]:
    """Read one bank; its FILENAME names the skill the rows are scored against."""
    rows = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        BankQuestion(
            query=row["query"],
            should_trigger=bool(row["should_trigger"]),
            target=path.stem,
        )
        for row in rows
    )


def build_harness(skills_dir: Path, workdir: Path) -> Path:
    """A throwaway project whose ONLY customization is the skills directory.

    Measured 2026-08-18: asked a bank-shaped question inside this repo, the
    session ran `ls docs/development/handoff/` and followed the dev-cycle
    spine instead of answering — `CLAUDE.md` and the SessionStart hooks win
    the first turn, so a bank run in the repo measures the process spine, not
    skill routing. The harness therefore has no CLAUDE.md, no hooks, no
    commands and no rules, and the SAME harness produces this baseline and
    f7b's re-run, so the two numbers are comparable by construction.
    """
    claude_dir = workdir / ".claude"
    claude_dir.mkdir(parents=True, exist_ok=True)
    link = claude_dir / "skills"
    if not link.exists():
        link.symlink_to(skills_dir.resolve(), target_is_directory=True)
    return workdir


def _argv(query: str, *, model: str, max_turns: int) -> tuple[str, ...]:
    return (
        "claude",
        "-p",
        query,
        "--output-format",
        "stream-json",
        "--verbose",
        "--model",
        model,
        "--max-turns",
        str(max_turns),
    )


async def ask(
    question: BankQuestion,
    *,
    project: Path,
    model: str,
    claude_bin: str = "claude",
    max_turns: int = DEFAULT_MAX_TURNS,
    timeout_s: int = DEFAULT_TIMEOUT_S,
) -> Answer:
    """Put ONE question to a session in the harness and read what it opened."""
    argv = _argv(question.query, model=model, max_turns=max_turns)
    # Two blocks, not one nested pair: an OSError out of `communicate()` is a
    # broken pipe, not a failed LAUNCH, and a single wide try would label it
    # "launch:" and hide which half actually failed.
    try:
        proc = await asyncio.create_subprocess_exec(
            claude_bin,
            *argv[1:],
            cwd=project,
            env=os.environ.copy(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            # Own process group, so a timeout kills the tool subprocesses the
            # session forked — the engine's own contract (claude_proc.py).
            start_new_session=True,
        )
    except OSError as exc:
        # The binary is missing or unexecutable — every later question will
        # fail the same way, so it is logged where it happens and recorded.
        logger.exception("trigger_bank_launch_failed", query=question.query)
        return Answer(question, (), model, error=f"launch: {exc}")

    try:
        async with asyncio.timeout(timeout_s):
            stdout, stderr = await proc.communicate()
    except TimeoutError:
        # The GROUP, not the parent: a session's forked tool subprocesses hold
        # the inherited pipes, so `proc.kill()` + `wait()` blocks until THEY
        # die (measured here: ~30 s in a 1 s-timeout path) and the orphans
        # keep drawing on the shared rate limit meanwhile. Second copy of
        # `claude_proc.py::_kill_process_group` — extract at the third.
        # suppress: exited between the timeout firing and the kill.
        with contextlib.suppress(ProcessLookupError):
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        await proc.wait()
        logger.warning(
            "trigger_bank_timeout", query=question.query, timeout_s=timeout_s
        )
        return Answer(question, (), model, error="timeout")

    if proc.returncode != 0:
        # The cause rides ON the error field, not only in a log: a bare
        # "exit 1" cannot tell a rate limit from a dead auth, which is what
        # made the first 16 haiku failures undiagnosable. stdout is read too —
        # the CLI lands API errors there with an EMPTY stderr
        # (claude_proc.py's run-10 lesson).
        err = stderr.decode("utf-8", "replace")[:300]
        out = stdout.decode("utf-8", "replace")[:300]
        logger.warning(
            "trigger_bank_nonzero_exit",
            query=question.query,
            returncode=proc.returncode,
            stderr=err,
            stdout=out,
        )
        return Answer(
            question, (), model, error=f"exit {proc.returncode}: {err} {out}".strip()
        )
    return Answer(
        question, skills_opened(stdout.decode("utf-8", "replace").splitlines()), model
    )


def _already_asked(out: Path) -> set[str]:
    """Queries this JSONL already ANSWERED — the resume half of append-only.

    A row carrying an `error` does NOT count as asked. The failures are
    transient (16 of 80 haiku questions exited 1 under concurrency, and every
    one of them succeeded on a standalone retry), so counting them as done
    would freeze a transient hole into the baseline permanently — re-running
    the script is exactly how those holes are meant to be filled.
    """
    if not out.is_file():
        return set()
    done: set[str] = set()
    for line in out.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            # A half-written last line after a kill — the rows before it are
            # still good, which is the whole point of append-only output.
            continue
        # A membership check, not `except KeyError`: that would also swallow a
        # KeyError raised anywhere else and read as "line not done yet".
        if not isinstance(row, dict) or row.get("error") is not None:
            continue
        query = row.get("query")
        if isinstance(query, str):
            done.add(query)
    return done


async def run_bank(
    questions: Sequence[BankQuestion],
    *,
    project: Path,
    model: str,
    out: Path,
    workers: int = DEFAULT_WORKERS,
) -> tuple[Answer, ...]:
    """Ask every not-yet-asked question, appending each answer as it lands."""
    pending = [q for q in questions if q.query not in _already_asked(out)]
    logger.info(
        "trigger_bank_started",
        model=model,
        total=len(questions),
        pending=len(pending),
        workers=workers,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    gate = asyncio.Semaphore(workers)
    answers: list[Answer] = []

    async def one(question: BankQuestion) -> None:
        async with gate:
            answer = await ask(question, project=project, model=model)
        answers.append(answer)
        with out.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(answer.as_row(), ensure_ascii=False) + "\n")

    async with asyncio.TaskGroup() as group:
        for question in pending:
            group.create_task(one(question))

    hits = sum(1 for a in answers if a.correct)
    logger.info("trigger_bank_scored", model=model, hits=hits, total=len(answers))
    return tuple(answers)


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--banks", type=Path, default=Path(__file__).parent / "banks")
    parser.add_argument("--workdir", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    return parser.parse_args(argv)


async def _main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    questions: list[BankQuestion] = []
    for bank in sorted(args.banks.glob("*.json")):
        questions.extend(load_bank(bank))
    if args.limit is not None:
        questions = questions[: args.limit]
    if not questions:
        logger.error("trigger_bank_empty", banks=str(args.banks))
        return 1

    # OUTSIDE the repo by default. It used to default to `out.parent/.harness`,
    # which put a machine-specific absolute symlink into the committed baseline
    # directory (caught by `git show --stat`; fixed in 451ad267e). The harness is
    # throwaway by definition, so it belongs in the system temp dir.
    workdir = args.workdir or Path(tempfile.gettempdir()) / "trigger-bank-harness"
    project = build_harness(args.skills_dir, workdir)
    answers = await run_bank(
        questions,
        project=project,
        model=args.model,
        out=args.out,
        workers=args.workers,
    )
    failed = [a for a in answers if a.error is not None]
    if failed:
        logger.error("trigger_bank_incomplete", failed=len(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
