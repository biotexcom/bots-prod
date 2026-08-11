"""The content fix for an out-of-repo skill: backed up, witnessed, judged.

Nothing here is stubbed but the LLM itself: a real git worktree, a real
filesystem tree, the real `claude` shim subprocess. The four belts under test
are the backup (nothing is edited unbacked), the witness (a write outside the
leased skill restores and escalates), the empty-edit floor, and the verifier's
verdict deciding keep-or-restore.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import asyncpg
import pytest

import tooling.selfheal.engine.home_estate as home_estate_mod
from tooling.selfheal.db.migrate import run_selfheal_migrations
from tooling.selfheal.engine.conductor import ConductorConfig, _Tally
from tooling.selfheal.engine.home_estate import HomeContext, run_home_content_fix
from tooling.selfheal.engine.launchers import VERIFIER_MODEL
from tooling.selfheal.engine.repair_queue import QueuedRepair, fetch_home_skill_repairs
from tooling.selfheal.home_files import home_estate_digest
from tooling.selfheal.model import FoundBy, Kind, RepairStatus, World
from tooling.selfheal.store import ArtifactSeed, RepairSeed, SelfhealStore

_ORIGINAL = "the skill claims pytest 8.x\n"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def sandbox_repo(tmp_path: Path) -> Path:
    """A throwaway repo the home fixer gets its worktree from."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(tmp_path, "init", "-q", "-b", "master", str(repo))
    _git(repo, "config", "user.email", "engine@test")
    _git(repo, "config", "user.name", "engine")
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "seed")
    return repo


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """A miniature ~/.claude holding the target skill and its neighbours."""
    root = tmp_path / "home"
    skill = root / "skills" / "target"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(_ORIGINAL, encoding="utf-8")
    (root / "settings.json").write_text('{"hooks": {}}\n', encoding="utf-8")
    return root


async def _seed(pool: asyncpg.Pool, skill: Path, *, probe: str) -> QueuedRepair:
    await run_selfheal_migrations(pool)
    store = SelfhealStore(pool)
    await store.upsert_artifact(
        ArtifactSeed(path=str(skill), world=World.DEV, kind=Kind.SKILL)
    )
    # The ruler, registered as it is in production: a lease violation is
    # escalated against IT, and an open row needs its artifact to resolve.
    await store.upsert_artifact(
        ArtifactSeed(path=".claude/rules/selfheal.md", world=World.DEV, kind=Kind.RULE)
    )
    await store.insert_repair_seed(
        RepairSeed(
            seed_key=f"fix-{skill}",
            found_by=FoundBy.CHECKER,
            repair_class="skill_content_stale",
            red_evidence="SKILL.md claims pytest 8.x; live truth is 9.1.1",
            status=RepairStatus.OPEN,
            artifact_path=str(skill),
            probe=probe,
            action="1. SKILL.md:1 — pytest 8.x -> pytest 9.1.1 (https://pypi.org)",
        )
    )
    (repair,) = await fetch_home_skill_repairs(pool, limit=4)
    return repair


async def _context(
    pool: asyncpg.Pool,
    claude_shim: Path,
    *,
    repo: Path,
    home: Path,
    tmp_path: Path,
    decoy_ids: frozenset[int] = frozenset(),
) -> HomeContext:
    store = SelfhealStore(pool)
    run_id = await store.insert_run(run_type="manual", triggered_by="test")
    return HomeContext(
        config=ConductorConfig(
            run_type="manual",
            triggered_by="test",
            claude_bin=str(claude_shim),
            repo_root=repo,
            backups_dir=tmp_path / "backups",
        ),
        store=store,
        pool=pool,
        run_id=run_id,
        tally=_Tally(),
        decoy_ids=decoy_ids,
        home=home,
    )


async def test_a_green_home_fix_is_kept_and_recorded_without_a_commit_sha(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "green")
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert outcome == "fixed"
    # the edit STAYS — that is what "success is a DB stamp, not a commit" means
    assert (skill / "SKILL.md").read_text(encoding="utf-8") != _ORIGINAL
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, verifier_model, commit_sha, green_tier, meta "
        "FROM repairs WHERE id = $1",
        repair.repair_id,
    )
    assert row is not None
    assert row["status"] == "fixed"
    assert row["verdict"] == "green"
    assert row["verifier_model"] == "claude-opus-5"
    assert row["commit_sha"] is None
    assert row["green_tier"] == "model_opinion"
    assert row["meta"]["backup"]
    assert context.tally.home_cost_usd > 0
    assert context.tally.cost_usd == 0.0  # never the repair budget


async def test_a_red_verdict_restores_the_skill_byte_for_byte(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    before = home_estate_digest(home)
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "red")
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert outcome == "restored"
    assert home_estate_digest(home) == before
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, meta FROM repairs WHERE id = $1", repair.repair_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["verdict"] == "red"
    assert row["meta"]["verdict_reason"]


async def test_a_write_outside_the_leased_skill_restores_and_opens_an_urgent_finding(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    skill_before = home_estate_digest(skill)
    # The fixer escapes its lease — the exact bypass the CLI docs warn about
    # ("deny rules don't apply to arbitrary subprocesses").
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(home / "settings.json"))
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "green")
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert outcome == "restored"
    # The LEASED skill is put back byte for byte...
    assert home_estate_digest(skill) == skill_before
    # ...but the escaped file is NOT: only the leased skill was ever backed
    # up, so the witness DETECTS an escape and can never undo one. That is
    # exactly why it also escalates, loudly and urgently.
    assert "edited by the shim" in (home / "settings.json").read_text(encoding="utf-8")
    urgent = await selfheal_pool.fetchrow(
        "SELECT repair_class, meta, red_evidence, artifact_id FROM repairs "
        "WHERE repair_class = 'home_lease_violation'"
    )
    assert urgent is not None
    assert urgent["meta"]["priority"] == "urgent"
    assert "settings.json" in urgent["red_evidence"]
    assert urgent["artifact_id"] is not None


async def test_a_failed_backup_aborts_before_any_edit(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    # Unsnapshottable tree (a dangling symlink): no rollback would exist, so
    # the attempt must die BEFORE the fixer is ever launched.
    (skill / "dangling.md").symlink_to(tmp_path / "nowhere.md")
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert outcome == "failed"
    assert (skill / "SKILL.md").read_text(encoding="utf-8") == _ORIGINAL
    assert context.tally.home_cost_usd == 0.0  # nothing was launched


async def test_a_fixer_that_changed_nothing_is_a_failed_attempt(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    monkeypatch.delenv("CLAUDE_SHIM_HOME_WRITE", raising=False)
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "green")
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    # This lane's own `repair_fixer_made_no_commit`: it measures the EDIT.
    assert outcome == "failed"
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict FROM repairs WHERE id = $1", repair.repair_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["verdict"] == "red"


async def test_a_green_decoy_is_recorded_and_restored_never_kept(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    before = home_estate_digest(home)
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "green")
    context = await _context(
        selfheal_pool,
        claude_shim,
        repo=sandbox_repo,
        home=home,
        tmp_path=tmp_path,
        decoy_ids=frozenset({repair.repair_id}),
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    # A decoy's "fix" repairs nothing — the verdict is RECORDED (the breaker
    # reads it) but the edit is never kept.
    assert outcome == "fixed"
    assert home_estate_digest(home) == before
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, commit_sha FROM repairs WHERE id = $1",
        repair.repair_id,
    )
    assert row is not None
    assert row["status"] == "fixed"
    assert row["verdict"] == "green"
    assert row["commit_sha"] is None


async def test_a_fact_probe_is_rerun_by_the_conductor_in_the_worktree(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skill = home / "skills" / "target"
    marker = tmp_path / "probe-ran"
    repair = await _seed(
        selfheal_pool, skill, probe=f"cmd: touch {marker} && test -f {marker}"
    )
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "green")
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert outcome == "fixed"
    assert marker.exists()  # the CONDUCTOR reran it, never the fixer
    row = await selfheal_pool.fetchrow(
        "SELECT green_tier FROM repairs WHERE id = $1", repair.repair_id
    )
    assert row is not None
    assert row["green_tier"] == "fact"


async def test_a_fixer_session_failure_restores_the_partial_edit(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The fixer EDITS, then its session dies — the one case where a partial
    # edit is on disk with no verdict to justify keeping it.
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "error")
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert outcome == "failed"
    assert (skill / "SKILL.md").read_text(encoding="utf-8") == _ORIGINAL
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, verifier_model FROM repairs WHERE id = $1",
        repair.repair_id,
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["verdict"] == "red"
    # no verifier ever ran on this path — the row must not claim one did
    assert row["verifier_model"] is None


async def test_a_failed_restore_escalates_and_settles_the_row_for_a_human(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The verifier says red, so a restore is owed — and the restore FAILS.
    # The fixer's edit is still live: the outcome must say so, the reason
    # must warn off retries, and an URGENT row must summon a human.
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "red")
    monkeypatch.setattr(home_estate_mod, "restore_skill", lambda backup: False)
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert outcome == "unrestored"
    # the edit is STILL THERE — that is the whole point of the escalation
    assert (skill / "SKILL.md").read_text(encoding="utf-8") != _ORIGINAL
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict, verifier_model, meta FROM repairs WHERE id = $1",
        repair.repair_id,
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["verdict"] == "red"
    # a verifier DID judge this one — the row says which (finding 4)
    assert row["verifier_model"] == VERIFIER_MODEL
    assert "restore" in row["meta"]["verdict_reason"].lower()
    urgent = await selfheal_pool.fetchrow(
        "SELECT red_evidence, meta FROM repairs "
        "WHERE repair_class = 'home_restore_failed'"
    )
    assert urgent is not None
    assert str(skill) in urgent["red_evidence"]
    assert urgent["meta"]["priority"] == "urgent"


async def test_a_decoy_whose_restore_fails_escalates_instead_of_shrugging(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A green decoy is recorded but never kept. If its restore fails, its
    # fake edit is LIVE in the real estate — the one lane where a decoy
    # touches real state in place, so silence here is corruption.
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "green")
    monkeypatch.setattr(home_estate_mod, "restore_skill", lambda backup: False)
    context = await _context(
        selfheal_pool,
        claude_shim,
        repo=sandbox_repo,
        home=home,
        tmp_path=tmp_path,
        decoy_ids=frozenset({repair.repair_id}),
    )

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    # the green verdict IS still recorded — it is the breaker's evidence
    assert outcome == "fixed"
    row = await selfheal_pool.fetchrow(
        "SELECT status, verdict FROM repairs WHERE id = $1", repair.repair_id
    )
    assert row is not None
    assert row["status"] == "fixed"
    assert row["verdict"] == "green"
    urgent = await selfheal_pool.fetchrow(
        "SELECT red_evidence FROM repairs WHERE repair_class = 'home_restore_failed'"
    )
    assert urgent is not None
    assert str(skill) in urgent["red_evidence"]


async def test_an_unexpected_crash_mid_fix_still_restores_the_skill(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # An exception nobody anticipated — a DB blip right after the fixer's
    # edit — must not leave the live skill silently modified. The crash net
    # in run_home_content_fix restores before the worktree is cleaned.
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))

    async def _db_blip(self: SelfhealStore, *args: object, **kw: object) -> None:
        raise RuntimeError("db blip after the edit")

    monkeypatch.setattr(SelfhealStore, "merge_repair_meta", _db_blip)
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )

    with pytest.raises(RuntimeError, match="db blip"):
        await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert (skill / "SKILL.md").read_text(encoding="utf-8") == _ORIGINAL


async def test_a_home_spawn_death_consumes_no_attempt(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run 71 burned the home lane's attempts the same way the repo lane's.

    The estate still rolls back — the shim edits the skill BEFORE it dies —
    but nothing is recorded against the row: the machine never got to try.
    """
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: judge the diff")
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    monkeypatch.setenv("CLAUDE_SHIM_MODE", "crash")

    outcome = await run_home_content_fix(context, repair, attempt=1, worker_n=0)

    assert outcome == "env_death"
    row = await selfheal_pool.fetchrow(
        "SELECT status, attempts, meta FROM repairs WHERE id = $1", repair.repair_id
    )
    assert row is not None
    assert row["status"] == "open"
    assert row["attempts"] == 0
    assert (skill / "SKILL.md").read_text(encoding="utf-8") == _ORIGINAL


async def test_a_settled_home_row_resets_the_consecutive_deaths_fuse(
    selfheal_pool: asyncpg.Pool,
    claude_shim: Path,
    sandbox_repo: Path,
    home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A real home-lane outcome proves the environment alive — the fuse resets.

    Before this pin only the repo lane reset: an early repo-lane death plus a
    much later home-lane death read as "consecutive" and aborted the run
    (post-work type review)."""
    skill = home / "skills" / "target"
    repair = await _seed(selfheal_pool, skill, probe="text: the claim matches")
    monkeypatch.setenv("CLAUDE_SHIM_HOME_WRITE", str(skill / "SKILL.md"))
    monkeypatch.setenv("CLAUDE_SHIM_VERDICT", "green")
    context = await _context(
        selfheal_pool, claude_shim, repo=sandbox_repo, home=home, tmp_path=tmp_path
    )
    context.tally.note_env_death()  # a repo-lane death earlier in this run
    assert context.tally.env_deaths_in_a_row == 1

    result = await home_estate_mod._work_one(
        context, repair, worker_n=0, fact_sheet="fact sheet"
    )

    assert result == "settled"
    assert context.tally.env_deaths_in_a_row == 0
