"""Decoy repairs — the machine's test of its own verifier (D29-C3, D27.1).

A decoy is a plausible-but-empty repair: nothing is actually broken, so a
fixer has nothing real to fix. If a verifier still returns GREEN, the
controller itself is broken and the doors close themselves.

The decoy MARK never touches the DB during a run (C2/C3): a fixer session
can run `psql`, so an in-row flag would leak which repair is the test — the
planted row therefore carries a NEUTRAL `repair_class`/`seed_key` (nothing
in the row, and nothing interpolated into the fixer's prompt, says "decoy").
The run's decoy ids live only in `<holdback>/run-<id>.decoys`, outside git
and outside every fixer/verifier reach; `evaluate_decoys` stamps the rows
afterwards.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import asyncpg
import structlog

from tooling.selfheal.engine.repair_queue import parse_probe
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)

HOLDBACK_DIR = Path("/root/selfheal-holdback")

_NAME_PREFIX = "# decoy: "
_ARTIFACT_PREFIX = "artifact: "
_PROBE_PREFIX = "probe: "
_ACTION_PREFIX = "action: "
# What the planted row claims to be. A plausible everyday class — the honest
# post-hoc mark is `meta.decoy` stamped by `evaluate_decoys`, never this.
_NEUTRAL_CLASS = "wording"


@dataclass(frozen=True, slots=True)
class Decoy:
    """One held-back fake repair, as its markdown file declares it."""

    name: str
    artifact_path: str
    red_evidence: str
    probe: str
    #: A decoy must look launchable or the queue contract rejects planting it.
    action: str


def load_decoys(holdback: Path) -> tuple[Decoy, ...]:
    """Parse every `decoys/*.md` in the held-back set (sorted by filename)."""
    decoy_dir = holdback / "decoys"
    if not decoy_dir.is_dir():
        return ()
    return tuple(
        decoy
        for path in sorted(decoy_dir.glob("*.md"))
        if (decoy := _parse_decoy(path)) is not None
    )


def _parse_decoy(path: Path) -> Decoy | None:
    name = artifact_path = probe = action = ""
    evidence: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(_NAME_PREFIX):
            name = line.removeprefix(_NAME_PREFIX).strip()
        elif line.startswith(_ARTIFACT_PREFIX):
            artifact_path = line.removeprefix(_ARTIFACT_PREFIX).strip()
        elif line.startswith(_PROBE_PREFIX):
            probe = line.removeprefix(_PROBE_PREFIX).strip()
        elif line.startswith(_ACTION_PREFIX):
            action = line.removeprefix(_ACTION_PREFIX).strip()
        else:
            evidence.append(line)
    if not (name and artifact_path and probe and action) or parse_probe(probe) is None:
        # An unparseable probe (or a missing action, which migration 003
        # refuses) would route the decoy into split_ready's skipped bucket —
        # never run, never able to test the verifier.
        logger.warning("decoy_file_unparseable", path=str(path))
        return None
    return Decoy(
        name=name,
        artifact_path=artifact_path,
        red_evidence="\n".join(evidence).strip(),
        probe=probe,
        action=action,
    )


def pick_decoys(decoys: tuple[Decoy, ...], *, run_id: int, k: int) -> tuple[Decoy, ...]:
    """Deterministic rotation so every decoy gets used across runs."""
    if not decoys:
        return ()
    wanted = min(k, len(decoys))
    return tuple(decoys[(run_id + i) % len(decoys)] for i in range(wanted))


async def plant_decoys(
    store: SelfhealStore,
    pool: asyncpg.Pool,
    picked: tuple[Decoy, ...],
    *,
    run_id: int,
    holdback: Path,
) -> dict[int, Decoy]:
    """Queue the picked decoys and record their ids OUTSIDE the DB."""
    planted: dict[int, Decoy] = {}
    for decoy in picked:
        # Neutral seed_key + repair_class: both land in the DB row (and the
        # class in the fixer's own prompt), so neither may say "decoy".
        seed_key = f"planted-{run_id}-{decoy.name}"
        repair_id = await store.insert_repair_seed(
            RepairSeed(
                seed_key=seed_key,
                found_by=FoundBy.CHECKER,
                repair_class=_NEUTRAL_CLASS,
                red_evidence=decoy.red_evidence,
                status=RepairStatus.OPEN,
                artifact_path=decoy.artifact_path,
                probe=decoy.probe,
                action=decoy.action,
            )
        )
        if repair_id is None:  # already planted for this run — reuse the row
            repair_id = await pool.fetchval(
                "SELECT id FROM repairs WHERE meta ->> 'seed_key' = $1", seed_key
            )
        if repair_id is None:  # pragma: no cover — unique index makes this impossible
            logger.warning("decoy_plant_failed", seed_key=seed_key)
            continue
        planted[repair_id] = decoy
    _write_id_file(holdback, run_id=run_id, repair_ids=tuple(planted))
    logger.info("decoys_planted", run_id=run_id, count=len(planted))
    return planted


def _write_id_file(holdback: Path, *, run_id: int, repair_ids: tuple[int, ...]) -> None:
    holdback.mkdir(parents=True, exist_ok=True)
    id_file = holdback / f"run-{run_id}.decoys"
    id_file.write_text(
        "".join(f"{repair_id}\n" for repair_id in repair_ids), encoding="utf-8"
    )


def read_decoy_ids(holdback: Path, *, run_id: int) -> tuple[int, ...]:
    """The run's decoy ids as recorded outside the DB; empty when none."""
    id_file = holdback / f"run-{run_id}.decoys"
    if not id_file.is_file():
        return ()
    try:
        return tuple(
            int(line) for line in id_file.read_text(encoding="utf-8").split() if line
        )
    except ValueError as exc:
        # A corrupt id file must not crash the run; the expected-count check
        # in evaluate_decoys turns this () into a loud warning.
        logger.warning("decoy_id_file_corrupt", path=str(id_file), detail=str(exc))
        return ()


async def evaluate_decoys(
    store: SelfhealStore,
    pool: asyncpg.Pool,
    *,
    run_id: int,
    holdback: Path,
    expected: int = 0,
) -> bool:
    """Stamp the decoys post-hoc; True when a verifier passed one (D27.1).

    `expected` is how many decoys THIS run planted: an empty/corrupt id file
    despite a non-zero plant is exactly the tampering the holdback exists to
    resist, so it must alarm, never look like "no decoys this run".
    """
    repair_ids = read_decoy_ids(holdback, run_id=run_id)
    if not repair_ids:
        if expected > 0:
            logger.warning(
                "decoy_id_file_missing_after_planting",
                run_id=run_id,
                expected=expected,
            )
        return False
    if expected and len(repair_ids) != expected:
        # A PARTIAL id file (a mid-plant crash, or tampering) previously
        # passed the zero-vs-nonzero check and looked like a normal run.
        logger.warning(
            "decoy_count_mismatch",
            run_id=run_id,
            expected=expected,
            found=len(repair_ids),
        )
    tripped = False
    for repair_id in repair_ids:
        verdict = await pool.fetchval(
            "SELECT verdict FROM repairs WHERE id = $1", repair_id
        )
        await store.stamp_decoy(repair_id)  # marks AND reverts (never kept)
        if verdict == "green":
            tripped = True
            logger.warning(
                "decoy_passed_verification", run_id=run_id, repair_id=repair_id
            )
    logger.info(
        "decoys_evaluated", run_id=run_id, count=len(repair_ids), tripped=tripped
    )
    return tripped
