"""The battery contract — the hooks door's judge (design §4.6).

A battery is a scenario script that asserts a gate still blocks what it must
block and passes what it must pass. Three rules make it a JUDGE rather than a
witness:

- the battery FILE always comes from the main checkout (master), while the
  hooks UNDER TEST are pointed at by `HOOKS_DIR` — the change under test must
  not control its own judge (the SLSA build/attestation split);
- `manifest.json` is the coverage ground truth, because coverage is
  many-to-one (battery-c alone covers eight hooks) and no filename convention
  can express that;
- "couldn't run" is its OWN verdict. A crash, a timeout or a missing file is
  `error`, never `green` (which would wave a change through) and never `red`
  (which would blame it). Fail-closed is the house law.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import asyncpg
import structlog

from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed

logger = structlog.get_logger(__name__)

#: Repo-relative, so the manifest is readable from any checkout or worktree.
MANIFEST_PATH = Path("tooling/selfheal/batteries/manifest.json")
BATTERIES_DIR = Path("tooling/selfheal/batteries")
#: Batteries are seconds-scale bash; ten minutes is a hang, not slowness.
BATTERY_TIMEOUT_S = 600
#: Enough of the tail to diagnose a red from the row and the log.
_OUTPUT_TAIL_CHARS = 4000

BatteryStatus = Literal["green", "red", "error"]


class SweepStore(Protocol):
    """The two calls the sweep needs — narrow, so a test needs no DB."""

    async def insert_repair_seed(self, seed: RepairSeed) -> int | None: ...

    async def has_live_sweep_finding(self, battery: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class BatteryEntry:
    """One hook's coverage: which battery proves it, and how thoroughly."""

    hook_path: str
    battery: str
    scenarios: int
    #: Whether a MACHINE repair of this hook must ride the shadow ladder
    #: instead of editing the live file (selfheal-hook-shadow C2). The manifest
    #: is the ONE ground truth of that, and the default is fail-closed: an
    #: entry that says nothing keeps today's direct-edit flow, byte-identical.
    shadow: bool = False


@dataclass(frozen=True, slots=True)
class BatteryResult:
    """One battery run: its verdict, its exit code, and what it printed."""

    status: BatteryStatus
    exit_code: int | None
    output: str


def load_manifest(repo_root: Path) -> dict[str, BatteryEntry]:
    """Read the coverage ground truth: hook path -> its battery."""
    raw = json.loads((repo_root / MANIFEST_PATH).read_text(encoding="utf-8"))
    return {
        path: BatteryEntry(
            hook_path=path,
            battery=str(entry["battery"]),
            scenarios=int(entry["scenarios"]),
            shadow=bool(entry.get("shadow", False)),
        )
        for path, entry in raw["batteries"].items()
    }


def load_uncovered(repo_root: Path) -> tuple[str, ...]:
    """Wired hooks that still have no battery — a SHRINK-ONLY allowlist."""
    raw = json.loads((repo_root / MANIFEST_PATH).read_text(encoding="utf-8"))
    return tuple(raw["uncovered"])


def battery_for_hook(
    manifest: Mapping[str, BatteryEntry], artifact_path: str | None
) -> BatteryEntry | None:
    """The battery that judges this hook; None when nothing covers it."""
    if artifact_path is None:
        return None
    return manifest.get(artifact_path)


def run_battery(
    *, repo_root: Path, entry: BatteryEntry, hooks_dir: Path
) -> BatteryResult:
    """Run MASTER's battery file against the hooks in `hooks_dir`.

    exit 0 -> green · exit 1 -> red · anything else, a timeout or a missing
    file -> error. The battery is invoked from `repo_root` so its own
    `git rev-parse --show-toplevel` resolves there, never inside the worktree
    whose hooks are on trial.
    """
    script = repo_root / BATTERIES_DIR / entry.battery
    if not script.is_file():
        logger.warning(
            "battery_infra_red", battery=entry.battery, reason="missing_file"
        )
        return BatteryResult(
            status="error",
            exit_code=None,
            output=f"battery file not found: {script}",
        )
    try:
        completed = subprocess.run(
            ["bash", str(script)],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=BATTERY_TIMEOUT_S,
            env={**_base_env(), "HOOKS_DIR": str(hooks_dir)},
            check=False,
        )
    except subprocess.TimeoutExpired:
        return BatteryResult(
            status="error",
            exit_code=None,
            output=f"battery timed out after {BATTERY_TIMEOUT_S}s: {entry.battery}",
        )
    except OSError as exc:
        return BatteryResult(
            status="error", exit_code=None, output=f"battery could not run: {exc}"
        )

    output = (completed.stdout + completed.stderr)[-_OUTPUT_TAIL_CHARS:]
    if completed.returncode == 0:
        status: BatteryStatus = "green"
    elif completed.returncode == 1:
        status = "red"
    else:
        status = "error"
    return BatteryResult(status=status, exit_code=completed.returncode, output=output)


def _base_env() -> dict[str, str]:
    """The environment a battery needs, minus anything it must not inherit."""
    env = dict(os.environ)
    # A caller's HOOKS_DIR must never leak past the explicit one below.
    env.pop("HOOKS_DIR", None)
    # Grill finding 2 (selfheal-hook-shadow §4.8): a battery executes INSTALLED
    # hooks with FAKE stdin, so its firings are synthetic by definition. Without
    # this flag every battery run, the weekly sweep and settle_landed_hook would
    # write synthetic agreements into the real-traffic event log and inflate the
    # promotion streak — the exact battery-is-not-live-fire confusion the shadow
    # ladder exists to cure. Belt AND braces: each battery script exports it too,
    # because a HAND run is the common case and never passes through here.
    env["HOOK_SHADOW_SKIP"] = "1"
    return env


#: The judge's verdict. `battery_red` blames the change; `battery_infra_red`
#: blames the estate (master is red too); `battery_error` means the judge
#: could not run at all — three DISTINCT reasons, so breaker analytics never
#: conflate a flaky judge with a bad fix or with an owner veto.
BatteryVerdict = Literal["green", "battery_red", "battery_infra_red", "battery_error"]


def judge_hook_change(
    *, repo_root: Path, entry: BatteryEntry, worktree: Path
) -> tuple[BatteryVerdict, str]:
    """Judge a hook change: worktree-red -> master -> retry worktree once.

    "Never act on one red signal" is unanimous across the systems that do
    this for real (LUCI Bisection reruns the suspect AND its parent; GitLab
    retries before ejecting). So:

    1. run the battery against the WORKTREE's hooks — green ends it;
    2. red => rerun the SAME battery against MASTER's hooks. Master red too
       means the estate was already broken, and the fix is NOT blamed;
    3. master green => retry the worktree ONCE. Still red => the fix is the
       culprit;
    4. an `error` at any step retries that step once, then stands as its own
       verdict — "couldn't check" is never a pass and never a culprit.
    """
    first = _run_with_retry(
        repo_root=repo_root, entry=entry, hooks_dir=_hooks(worktree)
    )
    if first.status == "error":
        return "battery_error", first.output
    if first.status == "green":
        return "green", first.output

    master = _run_with_retry(
        repo_root=repo_root, entry=entry, hooks_dir=_hooks(repo_root)
    )
    if master.status == "error":
        return "battery_error", master.output
    if master.status == "red":
        logger.warning(
            "battery_infra_red", battery=entry.battery, hook_path=entry.hook_path
        )
        return "battery_infra_red", master.output

    retry = _run_with_retry(
        repo_root=repo_root, entry=entry, hooks_dir=_hooks(worktree)
    )
    if retry.status == "error":
        return "battery_error", retry.output
    if retry.status == "green":
        logger.info("battery_flake_filtered", battery=entry.battery)
        return "green", retry.output
    return "battery_red", retry.output


def _hooks(root: Path) -> Path:
    return root / ".claude/hooks"


def _run_with_retry(
    *, repo_root: Path, entry: BatteryEntry, hooks_dir: Path
) -> BatteryResult:
    """One battery run; a RUNNER failure (not a red) gets one more chance."""
    result = run_battery(repo_root=repo_root, entry=entry, hooks_dir=hooks_dir)
    if result.status != "error":
        return result
    return run_battery(repo_root=repo_root, entry=entry, hooks_dir=hooks_dir)


async def sweep_all_batteries(
    store: SweepStore, *, repo_root: Path, run_id: int
) -> tuple[int, int]:
    """Run EVERY distinct battery against the installed hooks; queue each red.

    Deterministic and tokenless. Hooks corrupt SILENTLY — `install.sh` once
    double-applied its diffs and a guard simply stopped guarding, unnoticed
    until an audit (design E11 / repair 119). A red on an untouched hook is
    exactly that, so it becomes an `open` row with a prefilled action and a
    `cmd:` probe that reruns the battery.

    Deduplicated by battery FILE: battery-c alone covers eight hooks, and
    running it seven times would prove nothing extra.

    Returns (batteries run, findings opened).
    """
    try:
        manifest = load_manifest(repo_root)
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        # DEGRADE, never kill: the sweep is an additive weekly check, and
        # taking the run down would also cost the repairs, the decoy
        # evaluation and the honest remainder. Hook repairs stay safe
        # independently — `battery_admits` refuses any hook with no manifest
        # entry, so a missing manifest shuts those doors rather than opening
        # them.
        logger.warning(
            "battery_sweep_no_manifest", repo_root=str(repo_root), error=str(exc)
        )
        # A log line nobody reads makes (0, 0) look like a clean week while
        # the WHOLE hooks estate goes unchecked — so it queues too.
        opened = 0
        if not await store.has_live_sweep_finding("__manifest__"):
            try:
                inserted = await store.insert_repair_seed(
                    RepairSeed(
                        seed_key=f"battery-sweep-manifest-{run_id}",
                        found_by=FoundBy.CHECKER,
                        repair_class="battery_sweep_manifest",
                        red_evidence=(
                            f"The weekly battery sweep could not read "
                            f"{MANIFEST_PATH} ({exc}) — every battery is "
                            f"skipped and the hooks estate is unchecked "
                            f"until it loads."
                        ),
                        status=RepairStatus.OPEN,
                        # The ruler is the anchor — estate refresh registers
                        # it BEFORE the sweep runs (workload step 1 vs 3b).
                        artifact_path=".claude/rules/selfheal.md",
                        probe=(
                            "cmd: uv run python -c "
                            '"from pathlib import Path; '
                            "from tooling.selfheal.engine.batteries import "
                            'load_manifest; load_manifest(Path.cwd())"'
                        ),
                        action=(
                            f"Repair {MANIFEST_PATH} so load_manifest reads "
                            f"it — the weekly sweep is blind until it does."
                        ),
                        meta={"run_id": run_id, "battery": "__manifest__"},
                    )
                )
                opened = 1 if inserted is not None else 0
            except asyncpg.CheckViolationError:
                # An unseeded estate (no anchor row) refuses the open seed —
                # keep the warning, never kill the sweep's caller.
                logger.warning("battery_sweep_manifest_unqueued", run_id=run_id)
        return 0, opened
    by_file: dict[str, BatteryEntry] = {}
    for entry in manifest.values():
        by_file.setdefault(entry.battery, entry)

    logger.info("battery_sweep_started", run_id=run_id, batteries=len(by_file))
    opened = 0
    for battery, entry in sorted(by_file.items()):
        result = await asyncio.to_thread(
            run_battery,
            repo_root=repo_root,
            entry=entry,
            hooks_dir=repo_root / ".claude/hooks",
        )
        if result.status == "green":
            continue
        if await store.has_live_sweep_finding(battery):
            # Still-red weeks accumulate on the ONE live row (the friction
            # precedent) — but a fixed-then-broken-again battery opens fresh,
            # which a stable seed key would silently block forever.
            logger.info("battery_sweep_still_red", battery=battery, run_id=run_id)
            continue
        covered = sorted(e.hook_path for e in manifest.values() if e.battery == battery)
        inserted = await store.insert_repair_seed(
            RepairSeed(
                seed_key=f"battery-sweep-{battery}-{run_id}",
                found_by=FoundBy.CHECKER,
                repair_class="battery_sweep_red",
                red_evidence=(
                    f"The weekly sweep found {battery} {result.status.upper()} "
                    f"against the INSTALLED hooks (exit {result.exit_code}). It "
                    f"covers: {', '.join(covered)}. Nothing repaired these this "
                    f"week, so a guard has stopped guarding on its own. Output "
                    f"tail:\n{result.output[-1500:]}"
                ),
                status=RepairStatus.OPEN,
                artifact_path=entry.hook_path,
                probe=f"cmd: bash tooling/selfheal/batteries/{battery}",
                action=(
                    f"Run `bash tooling/selfheal/batteries/{battery}` and repair "
                    f"whichever hook it names — or the battery itself if the "
                    f"scenario has rotted."
                ),
                meta={"run_id": run_id, "battery": battery},
            )
        )
        if inserted is not None:
            opened += 1
    logger.info(
        "battery_sweep_completed",
        run_id=run_id,
        batteries=len(by_file),
        findings=opened,
    )
    return len(by_file), opened
