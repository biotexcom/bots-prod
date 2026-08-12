"""Run one Claude Code CLI subprocess and parse its headless JSON.

FAIL-CLOSED everywhere (plan §Norms): a timeout, a nonzero exit, unparseable
JSON or an `is_error` payload all produce `ok=False`. The conductor never
"assumes green". Accounting is REAL (D20-13) — tokens come from `modelUsage`
and cost from `total_cost_usd`, never from an estimate.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import signal
from dataclasses import dataclass, replace
from pathlib import Path
from uuid import uuid4

import structlog

from tooling.selfheal.engine.launchers import Launch

logger = structlog.get_logger(__name__)

#: Linux caps ONE execve argument at MAX_ARG_STRLEN (~128 KiB); run 73's home
#: lane died at spawn ("Argument list too long") when a work order outgrew it
#: (repair 764). Spill above a safe margin, in BYTES as the kernel counts them.
_ARGV_SPILL_LIMIT = 100_000
SPILL_DIR = Path("/tmp/selfheal-work-orders")
#: The docs' prescribed pattern for long prompts: a FILE the session reads
#: itself (code.claude.com/docs/en/headless.md — "write the content to a file
#: and reference the file path in your prompt"), never a giant argument.
_SPILL_POINTER = (
    "Your COMPLETE instructions are in the file {path} — read that file "
    "FIRST with the Read tool and follow its entire content as this "
    "session's prompt."
)


def _spill_oversized_args(
    argv: tuple[str, ...],
) -> tuple[tuple[str, ...], tuple[Path, ...]]:
    """Move any argv element past the execve limit into a file + short pointer.

    Small launches pass through byte-identical — the proven path stays
    untouched. `--add-dir` joins once so the session may Read the spill dir."""
    spilled: list[Path] = []
    out: list[str] = []
    for arg in argv:
        if len(arg.encode()) <= _ARGV_SPILL_LIMIT:
            out.append(arg)
            continue
        SPILL_DIR.mkdir(parents=True, exist_ok=True)
        # Shared /tmp: owner-only dir + file, O_EXCL against path squatting
        # (work orders carry internal estate text — no reason to expose them).
        SPILL_DIR.chmod(0o700)
        path = SPILL_DIR / f"{uuid4()}.md"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(arg)
        spilled.append(path)
        out.append(_SPILL_POINTER.format(path=path))
    if spilled:
        out += ["--add-dir", str(SPILL_DIR)]
    return tuple(out), tuple(spilled)


@dataclass(frozen=True, slots=True)
class ClaudeOutcome:
    """One subprocess's result, already reduced to what the conductor needs."""

    ok: bool
    session_id: str | None
    cost_usd: float
    tokens: int
    num_turns: int
    result_text: str
    raw: dict[str, object] | None
    error: str | None


_FAILED = ClaudeOutcome(
    ok=False,
    session_id=None,
    cost_usd=0.0,
    tokens=0,
    num_turns=0,
    result_text="",
    raw=None,
    error=None,
)


#: How many environment deaths one repair row may collect before it is parked
#: for re-equip: without the cap, a work order that reliably kills the CLI eats
#: a worker slot every Saturday forever (design ee25a8030 §4.3).
ENV_DEATH_CAP = 4
#: Two in a row is not a poisoned row — it is a dead environment, and the run
#: stops rather than marching the whole queue through it.
CONSECUTIVE_ENV_DEATHS_ABORT = 2


def is_env_death(outcome: ClaudeOutcome) -> bool:
    """The process died without doing ANY paid work (design ee25a8030 §4.3).

    Covers run 71's root-check exit-1, run 73's argv spawn death and run 74's
    OOM SIGKILL by construction. A TIMEOUT is deliberately excluded — 45
    minutes of work happened, so it stays a real attempt (conservative in the
    direction that never hides a bad fixer).

    EVERY progress signal counts, not just tokens (run 77): repairs 772/773
    ran 16 and 25 turns for ~$1.7 each and then hit their own budget cap, and
    the CLI's error envelope leaves the token counters at zero on that path —
    so a tokens-only test read two real attempts as spawn deaths and aborted a
    healthy run. Reading death out of an unfilled counter is the sentinel-value
    trap; cost and turns are the explicit signals the envelope does carry.
    """
    did_work = outcome.tokens > 0 or outcome.cost_usd > 0 or outcome.num_turns > 0
    return not outcome.ok and not did_work and outcome.error != "timeout"


async def run_claude(launch: Launch, *, claude_bin: str = "claude") -> ClaudeOutcome:
    """Execute `launch` under its own timeout; never raises on CLI failure."""
    logger.info("claude_proc_started", cwd=str(launch.cwd), timeout_s=launch.timeout_s)
    argv, spilled = _spill_oversized_args(launch.argv)
    if spilled:
        logger.info(
            "claude_proc_argv_spilled",
            files=[str(p) for p in spilled],
            bytes=[p.stat().st_size for p in spilled],
        )
    try:
        proc = await asyncio.create_subprocess_exec(
            claude_bin,
            *argv[1:],
            cwd=launch.cwd,
            env=os.environ | launch.env_extra,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            # Own session => own process group, so a timeout can kill the whole
            # tree. A CLI session forks tool subprocesses; killing only the
            # parent leaves them alive holding the inherited pipes, and
            # `proc.wait()` then never returns (proven by the T5 timeout test).
            start_new_session=True,
        )
        try:
            async with asyncio.timeout(launch.timeout_s):
                stdout, stderr = await proc.communicate()
        except TimeoutError:
            _kill_process_group(proc.pid)
            await proc.wait()
            logger.warning("claude_proc_timeout", timeout_s=launch.timeout_s)
            return _failed("timeout")
        except asyncio.CancelledError:
            # The run's wall-clock deadline (or any outer cancellation) fired
            # mid-session. Without this kill the orphaned CLI tree keeps running
            # unattended — in production that is a live paid session.
            _kill_process_group(proc.pid)
            await proc.wait()
            logger.warning("claude_proc_cancelled")
            raise
        if proc.returncode != 0:
            # stdout carries the CLI's error envelope (API errors land there with
            # an empty stderr) — dropping it made run-10's fast deaths undiagnosable.
            err = stderr.decode(errors="replace")[:300]
            out = stdout.decode(errors="replace")[:300]
            logger.warning(
                "claude_proc_nonzero_exit",
                returncode=proc.returncode,
                stderr=err,
                stdout=out,
            )
            # The text rides ON the outcome, not only in the log: the preflight
            # classifier reads `error` to tell a rate limit from a dead
            # environment, and a bare "exit 1" says neither (design ee25a8030 §4.1).
            failure = _failed(f"exit {proc.returncode}: {err} {out}".strip())
            # …and so does the WORK the dead session had already done: the
            # budget-cap envelope carries real `total_cost_usd`/`num_turns`
            # while leaving the token counters at zero, and `is_env_death`
            # must see them or it calls a real attempt a spawn death (run 77).
            return _with_progress(failure, stdout.decode(errors="replace"))
        return _parse_outcome(stdout.decode(errors="replace"))
    finally:
        for path in spilled:
            path.unlink(missing_ok=True)


def _kill_process_group(pid: int) -> None:
    """SIGKILL the timed-out session and every child it spawned."""
    try:
        os.killpg(os.getpgid(pid), signal.SIGKILL)
    except ProcessLookupError:
        # Exited between the timeout firing and the kill — nothing to reap.
        logger.info("claude_proc_already_exited", pid=pid)


def _failed(error: str) -> ClaudeOutcome:
    """The shared failure shape, distinguished only by its `error` reason."""
    return replace(_FAILED, error=error)


def _with_progress(failure: ClaudeOutcome, stdout: str) -> ClaudeOutcome:
    """Carry any progress the dead session's envelope still reports.

    Best-effort by design: a crash with no JSON on stdout leaves the zeros
    (a true spawn death), so the fail-closed shape is unchanged.
    """
    try:
        raw = json.loads(stdout)
    except (json.JSONDecodeError, ValueError):
        return failure
    if not isinstance(raw, dict):
        return failure
    cost = raw.get("total_cost_usd")
    turns = raw.get("num_turns")
    return replace(
        failure,
        cost_usd=float(cost) if isinstance(cost, int | float) else 0.0,
        num_turns=int(turns) if isinstance(turns, int) else 0,
        raw=raw,
    )


def _parse_outcome(stdout: str) -> ClaudeOutcome:
    try:
        raw = json.loads(stdout)
    except json.JSONDecodeError as exc:
        logger.warning("claude_proc_unparseable_json", detail=str(exc))
        return _failed(f"could not parse JSON output: {exc}")
    if not isinstance(raw, dict):
        return _failed("could not parse JSON output: not an object")
    is_error = bool(raw.get("is_error", True))
    outcome = ClaudeOutcome(
        ok=not is_error,
        session_id=_str_or_none(raw.get("session_id")),
        cost_usd=coerce_float(raw.get("total_cost_usd")),
        tokens=sum_model_usage_tokens(raw.get("modelUsage")),
        num_turns=coerce_int(raw.get("num_turns")),
        result_text=str(raw.get("result") or ""),
        raw=raw,
        error=None if not is_error else str(raw.get("subtype") or "is_error"),
    )
    logger.info(
        "claude_proc_completed",
        ok=outcome.ok,
        cost_usd=outcome.cost_usd,
        tokens=outcome.tokens,
        num_turns=outcome.num_turns,
    )
    return outcome


def _str_or_none(value: object) -> str | None:
    return None if value is None else str(value)


def coerce_float(value: object) -> float:
    """A finite non-negative number from an untrusted JSON field; else 0.0.

    Negative is rejected too: a garbled negative cost would DECREASE the
    budget tally and quietly widen the run's spending cap.
    """
    if isinstance(value, int | float):
        out = float(value)
    elif isinstance(value, str):
        try:
            out = float(value)
        except ValueError:
            return 0.0
    else:
        return 0.0
    return out if math.isfinite(out) and out >= 0 else 0.0


def coerce_int(value: object) -> int:
    """An int from an untrusted JSON field; 0 for any non-numeric shape."""
    return int(coerce_float(value))


def sum_model_usage_tokens(model_usage: object) -> int:
    """Real input+output tokens across every model the session used."""
    if not isinstance(model_usage, dict):
        return 0
    total = 0
    for usage in model_usage.values():
        if isinstance(usage, dict):
            total += coerce_int(usage.get("inputTokens"))
            total += coerce_int(usage.get("outputTokens"))
    return total
