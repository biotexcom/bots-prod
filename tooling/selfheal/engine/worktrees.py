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

import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

_WORKTREE_ROOT = ".claude/worktrees"
_SHA_TIMEOUT_S = 60
#: The first two arms of `require-harden-marker.sh`'s own `path_matches`
#: expression, verbatim: that hook decides which edits NEED a marker, this
#: decides which leases GET one, so the two must not drift. Its third arm
#: (`.claude/settings*.json`) is deliberately absent — settings is no
#: artifact kind and has no door, so no repair can ever declare it, and
#: copying that arm would only promise a lease that cannot exist.
#: The old `.startswith(".claude/")` test was narrower than the hook on both
#: arms kept here: a global skill is registered ABSOLUTELY
#: (`/root/.claude/skills/x`) and the dev brain as the bare `CLAUDE.md`; the
#: hook matches both, the prefix test matched neither, so such a fixer was
#: blocked on its first edit over a marker it never got the chance to write.
_GOVERNED_RE = re.compile(
    r"(^|/)\.claude/(skills|commands|rules|hooks)/|(^|/)CLAUDE\.md$"
)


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


def _add_worktree_from_master(repo_root: Path, *, branch: str, worktree: Path) -> None:
    """`git worktree add` from master, then seed `.env.test` (module docstring).

    Plain `git worktree add` does NOT run Claude's `.worktreeinclude` copy, so
    every worktree kind — fixer or trial — seeds it here, the ONE place.
    """
    _git(repo_root, "worktree", "add", "-q", "-b", branch, str(worktree), "master")
    env_test = repo_root / ".env.test"
    if env_test.exists():
        (worktree / ".env.test").write_bytes(env_test.read_bytes())


def create_fixer_worktree(
    repo_root: Path,
    *,
    run_id: int,
    worker_n: int,
    artifact_path: str,
    extra_roots: tuple[str, ...] = (),
    probe_tier: str | None = None,
) -> Path:
    """Add the worktree, seed `.env.test`, and admit governed edits.

    `extra_roots` are the prescription grants: when ANY leased root — the
    declared artifact or a grant — is governed, the marker must exist, or
    `require-harden-marker.sh` blocks the granted edit (the hook checks
    marker presence per worktree, never per path).

    `probe_tier` feeds the marker's `form:` line — the machine's form
    decision IS the probe tier, made at equip time (a `cmd:` probe is
    test-shaped proof; a `text:` probe is prose judged by the verifier).
    """
    branch = branch_for_fixer(run_id, worker_n)
    relative = f"{_WORKTREE_ROOT}/selfheal-fixer-{run_id}-{worker_n}"
    worktree = repo_root / relative
    _add_worktree_from_master(repo_root, branch=branch, worktree=worktree)
    _write_lease_permissions(worktree, artifact_path, extra_roots)
    if any(_GOVERNED_RE.search(root) for root in (artifact_path, *extra_roots)):
        _write_harden_marker(
            worktree,
            artifact_path=artifact_path,
            run_id=run_id,
            probe_tier=probe_tier,
        )
    logger.info(
        "fixer_worktree_created",
        run_id=run_id,
        worker_n=worker_n,
        branch=branch,
        worktree=str(worktree),
    )
    return worktree


def _write_lease_permissions(
    worktree: Path, artifact_path: str, extra_roots: tuple[str, ...]
) -> None:
    """Deny every write but the lease's, in the worktree the fixer runs in.

    The THIRD layer, and the only one that acts before the damage exists
    (run 79): the diff-scope gate refuses an out-of-lease change at judgement
    and the landing gate refuses it at merge, but both arrive after a fixer
    has already deleted a sibling's work in its tree. A per-worktree
    permission file makes the write itself impossible.

    `tests/**` rides along because every repair owes its guard test, and
    `others/**` because the harden marker is written there. The file is local
    to the worktree, which is thrown away after the attempt — master never
    sees it.
    """
    leases = [root for root in (artifact_path, *extra_roots) if root]
    allow: list[str] = []
    for root in leases:
        for tool in ("Edit", "Write"):
            allow.append(f"{tool}({root})")
            allow.append(f"{tool}({root}/**)")
    for shared in ("tests/**", "others/**"):
        allow.extend((f"Edit({shared})", f"Write({shared})"))
    settings = {
        "permissions": {
            "allow": allow,
            # The blanket deny is what makes the allow-list load-bearing: with
            # only an allow-list, everything unnamed stays permitted.
            "deny": ["Edit(**)", "Write(**)"],
        }
    }
    target = worktree / ".claude" / "settings.local.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def _write_harden_marker(
    worktree: Path, *, artifact_path: str, run_id: int, probe_tier: str | None
) -> None:
    # `form:` is REQUIRED by require-harden-marker.sh since 2026-08-03 — a
    # marker without it costs every governed repair one BLOCKED round while
    # the fixer hand-adds the line (run 20: all 9 repairs paid it).
    form = (
        "test — fact probe: the registered cmd reruns mechanically after the fix"
        if probe_tier == "fact"
        else "prose — model_opinion probe: the zero-context verifier judges the diff"
    )
    marker = worktree / "others" / "harden" / "marker.md"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(
        f"target: {artifact_path}\n"
        f"date: {datetime.now(UTC).date().isoformat()}\n"
        f"docs-fetch: conductor-launch (selfheal f3 run {run_id})\n"
        f"form: {form}\n",
        encoding="utf-8",
    )


def commit_paths(repo_root: Path, paths: list[str], message: str) -> str | None:
    """Stage exactly `paths` and commit them; None when git refused.

    An EXPLICIT pathspec on both halves, never `git add -u`: the conductor
    commits while a run is live, and a bare add would sweep whatever else sat
    in the tree into the machine's own commit. A refusal is logged, never
    raised — every caller has already done the thing the commit records, so
    losing the commit costs housekeeping, not safety.
    """
    for args in (["add", "-A", "--", *paths], ["commit", "-m", message, "--", *paths]):
        done = _git(repo_root, *args, check=False)
        if done.returncode != 0:
            logger.error(
                "engine_commit_failed", message=message, stderr=done.stderr[:300]
            )
            return None
    return _git(repo_root, "rev-parse", "HEAD", check=False).stdout.strip() or None


def commits_ahead(repo_root: Path, branch: str) -> tuple[str, ...]:
    """The branch's own commits, oldest first — empty means the fixer did nothing."""
    result = _git(repo_root, "rev-list", "--reverse", f"master..{branch}")
    return tuple(result.stdout.split())


def _under(path: str, declared_path: str) -> bool:
    """True when `path` equals `declared_path`, or lives inside it."""
    declared = declared_path.rstrip("/")
    return path == declared or path.startswith(declared + "/")


def _in_scope(path: str, declared_path: str, extra_roots: tuple[str, ...] = ()) -> bool:
    """True when `path` is inside the declared artifact, a grant, or tests."""
    if _under(path, declared_path) or path.startswith("tests/"):
        return True
    return any(_under(path, root) for root in extra_roots)


def base_is_stale(repo_root: Path, branch: str) -> bool:
    """True when master has moved past the branch's base — or git cannot say.

    Run 79's collateral is invisible to git: a cherry-pick is a textual
    three-way merge against the COMMIT'S OWN parent, so a branch built on an
    older master can delete a path a sibling added since, and the patch
    applies cleanly. No conflict is raised, so "it merged" proves nothing
    about what it destroyed. The base's freshness is therefore its own
    question — `master` must still be an ancestor of the branch — asked
    immediately before landing, and fail-closed when git will not answer.
    """
    answered = _git(
        repo_root, "merge-base", "--is-ancestor", "master", branch, check=False
    )
    if answered.returncode == 0:
        return False
    if answered.returncode != 1:  # 1 = "not an ancestor"; anything else = broken
        logger.warning(
            "base_freshness_unreadable",
            branch=branch,
            returncode=answered.returncode,
            stderr=answered.stderr[:300],
        )
    return True


def validate_diff_scope(
    repo_root: Path,
    branch: str,
    declared_path: str,
    extra_roots: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Paths in `master...branch` outside {declared_path, grants, tests/**}.

    THREE dots, as the code below has always used: the branch's own work,
    measured from where it forked. Two dots would compare master's TIP to the
    branch's, and with fixers running in parallel every commit a sibling
    landed meanwhile would read here as a path this branch touched.

    `extra_roots` are the prescription grants (`grant_roots`): registered
    open-door artifacts the work order names beyond the declared one. They
    widen the lease at EVERY enforcement point in lockstep — prompt, marker,
    and this landing check — or a granted edit would be refused here.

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
        path
        for path in listed.stdout.split()
        if not _in_scope(path, declared_path, extra_roots)
    )


def cherry_pick_into_master(
    repo_root: Path,
    shas: tuple[str, ...],
    declared_path: str,
    *,
    extra_roots: tuple[str, ...] = (),
) -> str | None:
    """Land a GREEN repair on master — the normal, non-trial target."""
    return cherry_pick_into(repo_root, shas, declared_path, extra_roots=extra_roots)


def cherry_pick_into(
    target_root: Path,
    shas: tuple[str, ...],
    declared_path: str,
    *,
    source_root: Path | None = None,
    extra_roots: tuple[str, ...] = (),
) -> str | None:
    """Land a GREEN repair on `target_root`; None when it must not be landed.

    `source_root` is where the fixer's commits live when the target is a
    separate worktree (trial mode): the diff-scope check must read the branch
    from the checkout that HAS it, while the pick happens in the target.

    Refuses outright when the target has uncommitted work under the declared
    path or a granted root — foreign work is never clobbered (M2) — or when
    the branch touched anything outside its lease. A conflict aborts the pick
    and counts as a failed attempt.
    """
    if not shas:
        return None
    repo_root = target_root
    scope_root = source_root or target_root
    if base_is_stale(scope_root, shas[-1]):
        # Run 79: master moved while this branch worked, so its diff was
        # computed against a tree that no longer exists — and a deletion of a
        # path the sibling just added applies as a CLEAN patch. Refuse; the
        # attempt is redone on the current tip rather than landed on faith.
        logger.warning(
            "merge_refused_stale_base",
            declared_path=declared_path,
            sha=shas[-1],
            reason="master advanced past this branch's base since it was cut",
        )
        return None
    outside = validate_diff_scope(scope_root, shas[-1], declared_path, extra_roots)
    if outside:
        logger.warning(
            "diff_scope_rejected",
            declared_path=declared_path,
            extra_roots=list(extra_roots),
            outside=list(outside),
            reason="the branch touched paths outside {declared, grants, tests/**}",
        )
        return None
    for leased_root in (declared_path, *extra_roots):
        if _has_dirty_path(repo_root, leased_root):
            logger.warning(
                "merge_refused_dirty_path",
                declared_path=leased_root,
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
    return any(
        _under(line[3:].strip(), declared_path) for line in status.stdout.splitlines()
    )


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


def revert_commit(repo_root: Path, sha: str) -> bool:
    """Undo a landed commit with a NEW commit; False when git refused.

    `git revert`, never a reset: the original commit and its undo both stay in
    the history, so a wrongful auto-revert is auditable rather than invisible.
    Wrongful auto-ejects are documented normal ops in every system that does
    this, so the trail is the point.
    """
    result = _git(repo_root, "revert", "--no-edit", sha, check=False)
    if result.returncode != 0:
        logger.warning("revert_failed", sha=sha, stderr=result.stderr[:300])
        _git(repo_root, "revert", "--abort", check=False)
        return False
    logger.info("revert_completed", sha=sha)
    return True


def restamp_config_manifest(repo_root: Path, repair_id: int) -> str | None:
    """Re-stamp `.claude/approved-config.sha256`; None when already current.

    The owner-config sha covers `settings*.json` AND every `.claude/hooks/**/*.sh`,
    so with the hooks door open a landed hook repair would leave both
    `test_settings_and_hooks_match_owner_approved_sha` and battery-b §3b red,
    and would false-block the owner's next config change (plan C2).

    This CANNOT launder anything: `settings.json` is not an artifact kind, so
    no repair can declare it, and `validate_diff_scope` refuses to land
    anything outside {declared, tests/**}. The fixer cannot reach this file at
    all — the conductor re-stamps, in its own commit, only after the
    post-merge battery came back green.
    """
    lib = repo_root / ".claude/hooks/lib-config-sha.sh"
    manifest = repo_root / ".claude/approved-config.sha256"
    if not lib.is_file():
        logger.warning("restamp_skipped_no_sha_lib", path=str(lib))
        return None
    computed = _git_env_sha(repo_root, lib)
    if computed is None:
        return None
    if manifest.is_file() and manifest.read_text(encoding="utf-8").strip() == computed:
        return None  # nothing changed — never make an empty commit
    manifest.write_text(computed + "\n", encoding="utf-8")
    _git(repo_root, "add", str(manifest.relative_to(repo_root)), check=False)
    committed = _git(
        repo_root,
        "commit",
        "-m",
        f"chore(selfheal): re-stamp approved config after repair {repair_id}",
        check=False,
    )
    if committed.returncode != 0:
        logger.warning("restamp_commit_failed", stderr=committed.stderr[:300])
        return None
    return _git(repo_root, "rev-parse", "HEAD").stdout.strip()


def _git_env_sha(repo_root: Path, lib: Path) -> str | None:
    """Run the sha lib — the ONE implementation, never a second one here."""
    result = subprocess.run(
        ["bash", str(lib)],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
        timeout=_SHA_TIMEOUT_S,
    )
    if result.returncode != 0:
        logger.warning("restamp_sha_failed", stderr=result.stderr[:300])
        return None
    return result.stdout.strip()


def branch_for_trial(run_id: int) -> str:
    """The one branch a TRIAL run lands on — `master` stays untouched."""
    return f"selfheal/trial-run-{run_id}"


def create_trial_worktree(repo_root: Path, *, run_id: int) -> Path:
    """A trial worktree branched from the CURRENT master.

    From CURRENT master every time, never a reused week-old branch: G7's
    failure is a run 2 that cherry-picks onto a stale trial branch, conflicts,
    and reports "trial complete" over an empty diff.
    """
    branch = branch_for_trial(run_id)
    worktree = repo_root / f"{_WORKTREE_ROOT}/selfheal-trial-{run_id}"
    _add_worktree_from_master(repo_root, branch=branch, worktree=worktree)
    logger.info("trial_worktree_created", run_id=run_id, branch=branch)
    return worktree


def remove_trial_worktree(repo_root: Path, worktree: Path) -> None:
    """Remove the WORKTREE and KEEP the branch — the report names it.

    Deliberately NOT `remove_fixer_worktree`, which deletes the branch with
    `git branch -D`: the branch is the whole deliverable of a trial run.
    """
    for args in (
        ("worktree", "remove", "--force", str(worktree)),
        ("worktree", "prune"),
    ):
        result = _git(repo_root, *args, check=False)
        if result.returncode != 0:
            logger.warning(
                "trial_worktree_cleanup_failed",
                command=" ".join(args),
                stderr=result.stderr[:300],
            )
