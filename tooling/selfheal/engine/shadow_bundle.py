"""The shadow bundle — everything decided BEFORE anything runs.

A bundle is the FULL candidate for one hook: the hook file itself plus every
lib it sources, sitting at `.claude/hooks/shadows/<hook>/` beside the still
enforcing live hook, with a `shadow.json` declaring its rung and its expected
divergences (selfheal-hook-shadow §4.3).

This module is PURE: models, validation, the overlay build and — in the second
half — event parsing and the rung evaluator. No DB, no git, no subprocess, so
its tests need none of the three. The impure half (the Saturday leg, the
battery judge, the CLI) lives in `shadow.py`.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal, TypeIs, get_args

import structlog

from tooling.selfheal.engine.limits import EngineLimits

logger = structlog.get_logger(__name__)

#: The drift-locked comment every decision hook — and therefore every
#: candidate, since the candidate BECOMES the live hook at the enforce swap —
#: carries as the first line of its dispatch stanza.
STANZA_MARKER = "# hook-shadow dispatch (selfheal-hook-shadow; drift-locked"

#: The dispatcher itself — the one lib a bundle may neither be missing nor
#: carry (invariant I8; see `_lib_problems`).
DISPATCHER_LIB = "lib-hook-shadow.sh"

#: A `. "<somewhere>/lib-foo.sh"` line in the candidate. The bundle must carry
#: every lib it sources, or the candidate would read half of itself from the
#: LIVE hooks dir and its agreement would prove nothing. The path part is
#: matched as "anything on the line before /lib-*.sh" because the live hooks
#: use TWO idioms — `${0%/*}/lib-x.sh` and `$(dirname "$0")/lib-x.sh` — and
#: the second embeds quotes AND a space that a tighter character class cannot
#: cross (Post-work review: six of the twelve hooks' libs were invisible to a
#: quote-excluding class, so an incomplete bundle was admitted).
_SOURCED_LIB_RE = re.compile(r"""^\s*[.]\s+[^\n]*?/(lib-[\w.-]+\.sh)""", re.M)


class ShadowStage(StrEnum):
    """The two rungs a bundle may claim on disk.

    `enforce` is deliberately absent: it is not a state a bundle sits in but
    the ENGINE's act of swapping the candidate over the live hook and deleting
    the bundle (§4.5-3).
    """

    SHADOW = "shadow"
    WARN = "warn"


@dataclass(frozen=True, slots=True)
class ExpectedDivergence:
    """One DECLARED exit-code change, with the case it is declared for."""

    tag: str
    description: str


@dataclass(frozen=True, slots=True)
class ShadowManifest:
    """`shadow.json` — the harness-held half of the disagreement mechanism.

    The fixer writes `stage`, `repair_id` and `expected_divergences`; the
    other three are CONDUCTOR stamps (invariant I6) and are absent until the
    install lands.
    """

    stage: ShadowStage
    repair_id: int
    expected_divergences: tuple[ExpectedDivergence, ...] = ()
    old_sha: str | None = None
    installed_at: datetime | None = None
    stage_since: datetime | None = None


#: What the dispatcher wrote about one real firing (design §4.4). `agree` is
#: the guardrail surface; `intended` is a DECLARED exit-code change; only
#: `disagree` kills; the two error verdicts are noise, budgeted but never fatal.
ShadowVerdict = Literal["agree", "intended", "disagree", "cand_error", "cand_timeout"]
_VERDICTS = frozenset(get_args(ShadowVerdict))


@dataclass(frozen=True, slots=True)
class ShadowEvent:
    """One real firing, as the dispatcher logged it."""

    ts: datetime
    hook: str
    stage: ShadowStage
    verdict: ShadowVerdict
    tag: str | None = None


@dataclass(frozen=True, slots=True)
class RungTally:
    """One rung's window, counted."""

    firings: int = 0
    agreements: int = 0
    intended: int = 0
    disagreements: int = 0
    errors: int = 0

    def __post_init__(self) -> None:
        parts = self.agreements + self.intended + self.disagreements + self.errors
        if self.firings != parts:
            raise ValueError(
                f"a tally must partition its firings: {self.firings} != {parts}"
            )

    @property
    def intended_share(self) -> float:
        """Declared divergences as a share of firings; 0.0 on an empty window."""
        return self.intended / self.firings if self.firings else 0.0


@dataclass(frozen=True, slots=True)
class RungVerdict:
    """Whether the rung may promote, and — when it may not — why not."""

    clean: bool
    #: "" when clean; otherwise ONE sentence naming the gate that stopped it.
    reason: str

    def __post_init__(self) -> None:
        if self.clean != (self.reason == ""):
            raise ValueError(
                "a clean verdict carries no reason; an unclean one names its gate"
            )


def sha256_of(path: Path) -> str | None:
    """A file's sha256 hex digest; None when the file is not there.

    The ONE reader of a hook's bytes on this lane: `stamp_shadow_install`
    records it as `old_sha` at install and the enforce swap compares against
    it weeks later. Two implementations of that would be two answers to
    "did the world move?".
    """
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bundle_dir(hooks_dir: Path, hook_path: str) -> Path:
    """Where the candidate for `hook_path` lives under a hooks directory."""
    return hooks_dir / "shadows" / hook_name(hook_path)


def hook_name(hook_path: str) -> str:
    """`.claude/hooks/require-harden-marker.sh` -> `require-harden-marker`."""
    return Path(hook_path).stem


def read_manifest(bundle: Path) -> ShadowManifest:
    """Parse `<bundle>/shadow.json`, or raise ValueError naming the field."""
    path = bundle / "shadow.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"shadow.json is unreadable: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("shadow.json must hold a JSON object")
    # Explicit guard clauses, never `**payload`: the file is written by a
    # fixer session, so an unknown key must not become a constructor argument.
    raw_stage = payload.get("stage")
    if raw_stage not in tuple(ShadowStage):
        raise ValueError(
            f"shadow.json stage must be 'shadow' or 'warn', not {raw_stage!r}"
        )
    repair_id = payload.get("repair_id")
    if not isinstance(repair_id, int):
        raise ValueError(f"shadow.json repair_id must be an int, not {repair_id!r}")
    return ShadowManifest(
        stage=ShadowStage(raw_stage),
        repair_id=repair_id,
        expected_divergences=_read_divergences(payload.get("expected_divergences")),
        old_sha=_read_str(payload, "old_sha"),
        installed_at=_read_stamp(payload, "installed_at"),
        stage_since=_read_stamp(payload, "stage_since"),
    )


def write_manifest(bundle: Path, manifest: ShadowManifest) -> None:
    """Rewrite `shadow.json` — the conductor's stage flips and stamps."""
    payload: dict[str, object] = {
        "stage": manifest.stage.value,
        "repair_id": manifest.repair_id,
        "expected_divergences": [
            {"tag": d.tag, "description": d.description}
            for d in manifest.expected_divergences
        ],
    }
    if manifest.old_sha is not None:
        payload["old_sha"] = manifest.old_sha
    if manifest.installed_at is not None:
        payload["installed_at"] = manifest.installed_at.isoformat()
    if manifest.stage_since is not None:
        payload["stage_since"] = manifest.stage_since.isoformat()
    (bundle / "shadow.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def validate_bundle(
    *, repo_root: Path, hook_path: str, battery_file: str, stanza_marker: str
) -> tuple[str, ...]:
    """Everything a bundle must satisfy to be admissible — `()` means valid.

    Each problem is ONE human sentence, because it reaches a fixer's prompt
    and the repair row's verdict reason verbatim.
    """
    hooks_dir = repo_root / ".claude/hooks"
    bundle = bundle_dir(hooks_dir, hook_path)
    candidate = bundle / f"{hook_name(hook_path)}.sh"
    if not candidate.is_file():
        return (f"no candidate bundle for {hook_path}",)
    try:
        manifest = read_manifest(bundle)
    except ValueError as exc:
        return (str(exc),)
    text = candidate.read_text(encoding="utf-8")
    problems: list[str] = []
    if stanza_marker not in text:
        problems.append(
            "the candidate has no dispatch stanza; it becomes the live hook at "
            "the enforce swap and a stanza-less hook can never be shadowed again"
        )
    problems.extend(_lib_problems(text, bundle))
    problems.extend(_tag_problems(manifest, text, repo_root, battery_file))
    return tuple(problems)


def build_candidate_hooks_dir(*, hooks_dir: Path, hook_path: str, dest: Path) -> Path:
    """Copy the hooks dir to `dest`, with the bundle's files at their LIVE names.

    Returns the new `.claude/hooks` path — laid out so `judge_hook_change`,
    which computes `worktree / ".claude/hooks"`, can be pointed at `dest` and
    judge the candidate AS IF INSTALLED. The source tree is never written to.
    """
    overlay = dest / ".claude/hooks"
    overlay.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(hooks_dir, overlay, dirs_exist_ok=True)
    for file in sorted(bundle_dir(hooks_dir, hook_path).glob("*.sh")):
        shutil.copy2(file, overlay / file.name)
    return overlay


def parse_shadow_events(lines: Iterable[str], *, hook: str) -> tuple[ShadowEvent, ...]:
    """Read one hook's events out of the shared JSONL log.

    A line that will not parse is SKIPPED and counted, never fatal: parallel
    sessions append concurrently, and while every line is written far under
    PIPE_BUF a torn line must cost one event rather than the whole window.
    """
    events: list[ShadowEvent] = []
    unparseable = 0
    for line in lines:
        if not line.strip():
            continue
        try:
            event = _parse_event(line)
        except ValueError:
            # ValueError ONLY — `json.JSONDecodeError` is one, and `_parse_event`
            # raises it for every malformed shape. `KeyError`/`TypeError` are
            # deliberately NOT caught: those would be bugs in the parser itself,
            # and counting them as torn lines would silently shrink the rung's
            # window instead of failing loudly.
            unparseable += 1
            continue
        if event.hook == hook:
            events.append(event)
    if unparseable:
        logger.warning("shadow_events_unparseable", hook=hook, count=unparseable)
    return tuple(events)


def tally_rung(events: Iterable[ShadowEvent], *, since: datetime) -> RungTally:
    """Count the verdicts of one rung — the events since its last transition."""
    firings = agreements = intended = disagreements = errors = 0
    for event in events:
        if event.ts < since:
            continue
        firings += 1
        if event.verdict == "agree":
            agreements += 1
        elif event.verdict == "intended":
            intended += 1
        elif event.verdict == "disagree":
            disagreements += 1
        else:
            errors += 1
    return RungTally(
        firings=firings,
        agreements=agreements,
        intended=intended,
        disagreements=disagreements,
        errors=errors,
    )


def evaluate_rung(
    tally: RungTally, *, age_days: float, limits: EngineLimits
) -> RungVerdict:
    """Is this rung's window clean enough to promote? (design §4.7)

    A flat sequence of guard clauses, most decisive first, so an unclean
    verdict names exactly ONE gate — the sentence the owner reads in the
    report and in `meta.shadow`.
    """
    if tally.disagreements:
        return RungVerdict(
            clean=False,
            reason=f"{tally.disagreements} undeclared disagreement(s) in the window",
        )
    if age_days < limits.shadow_min_days_per_rung:
        return RungVerdict(
            clean=False,
            reason=(
                f"{age_days:.1f} days on this rung, "
                f"fewer than {limits.shadow_min_days_per_rung}"
            ),
        )
    if tally.firings < limits.shadow_min_firings_per_rung:
        return RungVerdict(
            clean=False,
            reason=(
                f"{tally.firings} firings, "
                f"fewer than {limits.shadow_min_firings_per_rung}"
            ),
        )
    if tally.errors > limits.shadow_error_budget:
        return RungVerdict(
            clean=False,
            reason=(
                f"{tally.errors} candidate errors or timeouts, "
                f"over the budget of {limits.shadow_error_budget}"
            ),
        )
    if tally.intended_share > limits.shadow_intended_share_max:
        return RungVerdict(
            clean=False,
            reason=(
                f"declared divergences are {tally.intended_share:.0%} of firings, "
                f"over the {limits.shadow_intended_share_max:.0%} ceiling"
            ),
        )
    return RungVerdict(clean=True, reason="")


def _is_verdict(value: object) -> TypeIs[ShadowVerdict]:
    """Narrow a foreign JSON value to the closed verdict set."""
    return value in _VERDICTS


def _parse_event(line: str) -> ShadowEvent:
    """One event line, or ValueError — the ONE failure this parser reports.

    Every missing or wrong-shaped field is a `.get()` plus an explicit guard,
    never a `KeyError` the caller has to catch: a bare KeyError could just as
    well come from a bug in here, and the caller must be able to tell a torn
    line from a broken parser.
    """
    payload = json.loads(line)
    if not isinstance(payload, dict):
        raise ValueError("an event line must hold a JSON object")
    verdict = payload.get("verdict")
    if not _is_verdict(verdict):
        raise ValueError(f"unknown verdict {verdict!r}")
    stage = payload.get("stage")
    if stage not in tuple(ShadowStage):
        raise ValueError(f"unknown stage {stage!r}")
    hook = payload.get("hook")
    if not isinstance(hook, str) or not hook:
        raise ValueError(f"an event line has no hook: {hook!r}")
    raw_ts = payload.get("ts")
    if not isinstance(raw_ts, str):
        raise ValueError(f"an event line has no timestamp: {raw_ts!r}")
    tag = payload.get("tag")
    return ShadowEvent(
        ts=datetime.fromisoformat(raw_ts.replace("Z", "+00:00")),
        hook=hook,
        stage=ShadowStage(stage),
        verdict=verdict,
        tag=tag if isinstance(tag, str) and tag else None,
    )


def _read_divergences(raw: object) -> tuple[ExpectedDivergence, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ValueError("shadow.json expected_divergences must be a list")
    out: list[ExpectedDivergence] = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("tag"), str):
            raise ValueError(f"expected_divergences entry has no tag: {item!r}")
        description = item.get("description")
        out.append(
            ExpectedDivergence(
                tag=item["tag"],
                description=description if isinstance(description, str) else "",
            )
        )
    return tuple(out)


def _read_str(payload: dict[str, object], key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"shadow.json {key} must be a string, not {value!r}")
    return value


def _read_stamp(payload: dict[str, object], key: str) -> datetime | None:
    raw = _read_str(payload, key)
    if raw is None:
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"shadow.json {key} is not an ISO timestamp: {raw!r}") from exc


def _lib_problems(candidate_text: str, bundle: Path) -> Iterable[str]:
    # I8, both directions. Every decision hook's STANZA sources the dispatcher,
    # so "carry every lib you source" would make every bundle ship a copy of it
    # — and the enforce swap installs a bundle's .sh files at their live names,
    # so that copy would overwrite the LIVE dispatcher: `lib-hook-shadow.sh`
    # riding its own ladder through a candidate for some other hook. Excluding
    # it costs nothing (a candidate always runs with HOOK_SHADOW_INNER=1, so
    # its own stanza never sources anything), and carrying it is refused.
    if (bundle / DISPATCHER_LIB).exists():
        yield (
            f"the bundle carries {DISPATCHER_LIB}; the enforce swap would install "
            "it over the live dispatcher, which never rides its own ladder"
        )
    for lib in sorted(set(_SOURCED_LIB_RE.findall(candidate_text))):
        if lib == DISPATCHER_LIB:
            continue
        if not (bundle / lib).is_file():
            yield (
                f"the candidate sources {lib} but the bundle does not carry it; "
                "copy it in verbatim so the candidate is the FULL candidate"
            )


def _tag_problems(
    manifest: ShadowManifest, candidate_text: str, repo_root: Path, battery_file: str
) -> Iterable[str]:
    battery_path = repo_root / "tooling/selfheal/batteries" / battery_file
    battery_text = (
        battery_path.read_text(encoding="utf-8") if battery_path.is_file() else ""
    )
    seen: set[str] = set()
    for divergence in manifest.expected_divergences:
        tag = divergence.tag
        if tag in seen:
            yield f"duplicate declared tag {tag!r} in shadow.json"
            continue
        seen.add(tag)
        if f"HOOK_SHADOW_INTENDED: {tag}" not in candidate_text:
            yield (
                f"declared tag {tag!r} is never emitted by the candidate — a "
                "declaration the code cannot spend only widens the allowlist"
            )
        if tag not in battery_text:
            yield (
                f"declared tag {tag!r} has no scenario in {battery_file}; every "
                "tag needs a TAG PIN proving it fires exactly on its declared case"
            )
