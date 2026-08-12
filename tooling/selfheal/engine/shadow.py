"""The shadow ladder's impure half: the candidate judge and its CLI.

`admit_candidate` is ONE implementation with TWO consumers, and the difference
between them is deliberate (§C5):

- `battery_admits` (the install-time gate) calls it with MASTER's battery file
  against the fixer's worktree — the change under test must not control its own
  judge;
- the repair row's `cmd:` probe calls it from inside the worktree, so the
  fixer's OWN new scenarios actually run and its self-check means something.

Either way the battery is run against an OVERLAY — the hooks dir with the
bundle's files at their LIVE names — so the candidate is judged as if
installed, without a byte being written into the tree under judgement.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import structlog

from tooling.selfheal.engine.batteries import (
    BatteryEntry,
    BatteryVerdict,
    judge_hook_change,
    load_manifest,
)
from tooling.selfheal.engine.shadow_bundle import (
    STANZA_MARKER,
    build_candidate_hooks_dir,
    validate_bundle,
)

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class AdmitResult:
    """Whether a candidate bundle may be installed, and why not when it may not."""

    ok: bool
    #: "" when ok; otherwise ONE sentence, quoted into the prompt and the row.
    reason: str
    battery_verdict: BatteryVerdict | None = None
    battery_output: str = ""


def shadow_lane_for(
    manifest: Mapping[str, BatteryEntry], hook_path: str | None
) -> bool:
    """Does a MACHINE repair of this hook ride the shadow ladder?

    The manifest flag is the ONE predicate (C2) — read by the lease, the
    prompt footers, `battery_admits`, the landing refusal and the merge stamp,
    so all six can never disagree. An unknown path is False: the six
    info/lifecycle hooks, the three libs and `commit-ledger-gate.sh` keep the
    direct-edit flow they have today, byte for byte.
    """
    if hook_path is None:
        return False
    entry = manifest.get(hook_path)
    return entry is not None and entry.shadow


def admit_candidate(*, repo_root: Path, hook_path: str) -> AdmitResult:
    """Judge one candidate bundle: flagged, valid, and green as if installed."""
    manifest = load_manifest(repo_root)
    entry = manifest.get(hook_path)
    if entry is None or not entry.shadow:
        return AdmitResult(
            ok=False,
            reason=(
                f"{hook_path} is not on the shadow lane — its manifest row "
                "carries no `shadow: true`, so it is repaired by editing it"
            ),
        )
    problems = validate_bundle(
        repo_root=repo_root,
        hook_path=hook_path,
        battery_file=entry.battery,
        stanza_marker=STANZA_MARKER,
    )
    if problems:
        return AdmitResult(ok=False, reason="; ".join(problems))
    logger.info("shadow_admit_started", hook=hook_path, battery=entry.battery)
    with tempfile.TemporaryDirectory(prefix="shadow-admit-") as raw_dest:
        dest = Path(raw_dest)
        build_candidate_hooks_dir(
            hooks_dir=repo_root / ".claude/hooks", hook_path=hook_path, dest=dest
        )
        verdict, output = judge_hook_change(
            repo_root=repo_root, entry=entry, worktree=dest
        )
    logger.info(
        "shadow_admit_completed", hook=hook_path, battery=entry.battery, verdict=verdict
    )
    if verdict != "green":
        return AdmitResult(
            ok=False,
            reason=(
                f"the battery {entry.battery} is {verdict} against the candidate "
                "overlaid at its live name"
            ),
            battery_verdict=verdict,
            battery_output=output,
        )
    return AdmitResult(
        ok=True, reason="", battery_verdict=verdict, battery_output=output
    )


def _main() -> int:
    """`--admit <hook path>` is the shadow lane's probe; `--list` is for a human.

    One line on stdout on success, one on stderr on failure, because a `cmd:`
    probe's captured output is quoted into the verifier's prompt.
    """
    parser = argparse.ArgumentParser(prog="tooling.selfheal.engine.shadow")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--admit", metavar="HOOK_PATH")
    group.add_argument("--list", action="store_true")
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[3]
    if args.list:
        for path, entry in sorted(load_manifest(repo_root).items()):
            if entry.shadow:
                print(f"{path}\t{entry.battery}")
        return 0
    result = admit_candidate(repo_root=repo_root, hook_path=args.admit)
    if not result.ok:
        print(f"NOT ADMITTED {args.admit}: {result.reason}", file=sys.stderr)
        if result.battery_output:
            print(result.battery_output[-2000:], file=sys.stderr)
        return 1
    print(f"ADMITTED {args.admit}: the battery is green against the candidate")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
