"""Fixer worktrees + the guarded cherry-pick into master (M2, Clarify 5/12).

One worktree per fixer under `.claude/worktrees/` (gitignored, the same
convention interactive sessions use), branched from local `master`.

Plain `git worktree add` does NOT run Claude's `.worktreeinclude` copy, so
this module copies `.env.test` itself and — for an artifact under the
owner-governed `.claude/` tree — writes the harden marker the installed
`require-harden-marker.sh` demands, or the fixer's own gated edit is blocked.

Calls are synchronous `subprocess.run`; the conductor drives them through
`asyncio.to_thread` (worktree ops are fast and rare).
"""

from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

_WORKTREE_ROOT = ".claude/worktrees"
_GOVERNED_PREFIX = ".claude/"


def branch_for_fixer(run_id: int, worker_n: int) -> str:
    """The one branch name the run/worker pair owns."""
    return f"selfheal/fix-{run_id}-{worker_n}"


def _git(
    repo_root: Path, *args: str, check: bool = True
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_root), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def create_fixer_worktree(
    repo_root: Path, *, run_id: int, worker_n: int, artifact_path: str
) -> Path:
    """Add the worktree, seed `.env.test`, and admit governed edits."""
    branch = branch_for_fixer(run_id, worker_n)
    relative = f"{_WORKTREE_ROOT}/selfheal-fixer-{run_id}-{worker_n}"
    worktree = repo_root / relative
    _git(repo_root, "worktree", "add", "-q", "-b", branch, str(worktree), "master")
    env_test = repo_root / ".env.test"
    if env_test.exists():
        (worktree / ".env.test").write_bytes(env_test.read_bytes())
    if artifact_path.startswith(_GOVERNED_PREFIX):
        _write_harden_marker(worktree, artifact_path=artifact_path, run_id=run_id)
    logger.info(
        "fixer_worktree_created",
        run_id=run_id,
        worker_n=worker_n,
        branch=branch,
        worktree=str(worktree),
    )
    return worktree


def _write_harden_marker(worktree: Path, *, artifact_path: str, run_id: int) -> None:
    marker = worktree / "others" / "harden" / "marker.md"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(
        f"target: {artifact_path}\n"
        f"date: {datetime.now(UTC).date().isoformat()}\n"
        f"docs-fetch: conductor-launch (selfheal f3 run {run_id})\n",
        encoding="utf-8",
    )


def commits_ahead(repo_root: Path, branch: str) -> tuple[str, ...]:
    """The branch's own commits, oldest first — empty means the fixer did nothing."""
    result = _git(repo_root, "rev-list", "--reverse", f"master..{branch}")
    return tuple(result.stdout.split())


def _in_scope(path: str, declared_path: str) -> bool:
    """True when `path` is the declared artifact, inside it, or a test."""
    declared = declared_path.rstrip("/")
    return (
        path == declared or path.startswith(declared + "/") or path.startswith("tests/")
    )


def validate_diff_scope(
    repo_root: Path, branch: str, declared_path: str
) -> tuple[str, ...]:
    """Paths in `master..branch` outside {declared_path, tests/**}; () = OK.

    The write-gate documents its own hole — it gates the Edit/Write TOOLS, so
    a bash redirect slips past it — and a fixer editing hooks in its worktree
    could in principle neuter the in-worktree copy of that gate. This check
    runs at the LANDING choke point on master, where neither is possible, so
    whatever a fixer wrote outside its lease simply never lands (G3).

    `others/**` needs no entry: it is gitignored (.gitignore:34), so it never
    reaches a diff. That matters more than it looks — `create_fixer_worktree`
    writes `others/harden/marker.md` for EVERY `.claude/` artifact, so if
    others/ were ever un-ignored, every governed repair would be refused here.
    """
    listed = _git(repo_root, "diff", "--name-only", f"master...{branch}", check=False)
    if listed.returncode != 0:  # unreadable diff -> nothing may land
        logger.warning(
            "diff_scope_unreadable", branch=branch, stderr=listed.stderr[:300]
        )
        return ("<diff unreadable>",)
    return tuple(
        path for path in listed.stdout.split() if not _in_scope(path, declared_path)
    )


def cherry_pick_into_master(
    repo_root: Path, shas: tuple[str, ...], declared_path: str
) -> str | None:
    """Land a GREEN repair on master; None when it must not be landed.

    Refuses outright when the main checkout has uncommitted work under the
    declared path — foreign work is never clobbered (M2) — or when the branch
    touched anything outside its lease. A conflict aborts the pick and counts
    as a failed attempt.
    """
    if not shas:
        return None
    outside = validate_diff_scope(repo_root, shas[-1], declared_path)
    if outside:
        logger.warning(
            "diff_scope_rejected",
            declared_path=declared_path,
            outside=list(outside),
            reason="the branch touched paths outside {declared, tests/**}",
        )
        return None
    if _has_dirty_path(repo_root, declared_path):
        logger.warning(
            "merge_refused_dirty_path",
            declared_path=declared_path,
            reason="uncommitted foreign work in the main checkout",
        )
        return None
    picked = _git(repo_root, "cherry-pick", *shas, check=False)
    if picked.returncode != 0:
        logger.warning(
            "merge_cherry_pick_conflict",
            declared_path=declared_path,
            stderr=picked.stderr[:500],
        )
        _git(repo_root, "cherry-pick", "--abort", check=False)
        return None
    head = _git(repo_root, "rev-parse", "HEAD").stdout.strip()
    logger.info("merge_completed", declared_path=declared_path, commit_sha=head)
    return head


def _has_dirty_path(repo_root: Path, declared_path: str) -> bool:
    status = _git(repo_root, "status", "--porcelain")
    for line in status.stdout.splitlines():
        path = line[3:].strip()
        if path == declared_path or path.startswith(declared_path.rstrip("/") + "/"):
            return True
    return False


def remove_fixer_worktree(repo_root: Path, worktree: Path, branch: str) -> None:
    """Tear the worktree down; never raises (cleanup must not fail a run)."""
    for args in (
        ("worktree", "remove", "--force", str(worktree)),
        ("branch", "-D", branch),
        ("worktree", "prune"),
    ):
        result = _git(repo_root, *args, check=False)
        if result.returncode != 0:
            logger.warning(
                "worktree_cleanup_failed",
                command=" ".join(args),
                stderr=result.stderr[:300],
            )
