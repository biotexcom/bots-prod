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

import json
import re
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

#: The drift-locked comment every decision hook — and therefore every
#: candidate, since the candidate BECOMES the live hook at the enforce swap —
#: carries as the first line of its dispatch stanza.
STANZA_MARKER = "# hook-shadow dispatch (selfheal-hook-shadow; drift-locked"

#: A `. "<somewhere>/lib-foo.sh"` line in the candidate. The bundle must carry
#: every lib it sources, or the candidate would read half of itself from the
#: LIVE hooks dir and its agreement would prove nothing.
_SOURCED_LIB_RE = re.compile(r"""^\s*[.]\s+["']?[^"'\s]*?/(lib-[\w.-]+\.sh)""", re.M)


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
    for lib in sorted(set(_SOURCED_LIB_RE.findall(candidate_text))):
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
