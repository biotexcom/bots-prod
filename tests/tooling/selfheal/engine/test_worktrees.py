"""Fixer worktree lifecycle + the guarded cherry-pick merge (M2, Clarify 5/12).

Every test runs against a sandbox repo under `tmp_path` — the real checkout is
never touched.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tooling.selfheal.engine.worktrees import (
    branch_for_trial,
    cherry_pick_into,
    cherry_pick_into_master,
    commits_ahead,
    create_fixer_worktree,
    create_trial_worktree,
    foreign_config_drift,
    remove_fixer_worktree,
    remove_trial_worktree,
    restamp_config_manifest,
    revert_commit,
    validate_diff_scope,
)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def sandbox_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "art").mkdir(parents=True)
    _git(tmp_path, "init", "-q", "-b", "master", str(repo))
    _git(repo, "config", "user.email", "engine@test")
    _git(repo, "config", "user.name", "engine")
    (repo / "art" / "x.md").write_text("original\n", encoding="utf-8")
    (repo / ".env.test").write_text("ENV=test\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "seed")
    return repo


def test_create_copies_env_and_skips_marker_for_plain_paths(
    sandbox_repo: Path,
) -> None:
    worktree = create_fixer_worktree(
        sandbox_repo, run_id=7, worker_n=1, artifact_path="art/x.md"
    )
    assert worktree.is_dir()
    assert (worktree / ".env.test").read_text(encoding="utf-8") == "ENV=test\n"
    assert not (worktree / "others" / "harden" / "marker.md").exists()
    assert "selfheal/fix-7-1" in _git(sandbox_repo, "branch", "--list", "selfheal/*")


def test_create_writes_harden_marker_for_governed_artifacts(
    sandbox_repo: Path,
) -> None:
    worktree = create_fixer_worktree(
        sandbox_repo,
        run_id=7,
        worker_n=2,
        artifact_path=".claude/rules/x.md",
        probe_tier="fact",
    )
    marker = worktree / "others" / "harden" / "marker.md"
    assert marker.exists()
    text = marker.read_text(encoding="utf-8")
    assert "target: .claude/rules/x.md" in text
    # require-harden-marker.sh greps ^docs-fetch: AND ^form: — a marker
    # missing either costs the fixer one BLOCKED round (run 20: 9 of 9 paid).
    assert "\ndocs-fetch: " in text
    assert "\nform: test — fact probe" in text


def test_a_home_skill_lease_still_writes_the_harden_marker(
    sandbox_repo: Path,
) -> None:
    # A global skill is registered under its ABSOLUTE path, which does not
    # start with ".claude/" — but the hook's own regex (`(^|/)\.claude/…`)
    # matches it, so without the marker every home fix was BLOCKED on its
    # first edit and burned the attempt.
    worktree = create_fixer_worktree(
        sandbox_repo,
        run_id=7,
        worker_n=5,
        artifact_path="/root/.claude/skills/python-testing-strategies",
        probe_tier="model_opinion",
    )

    marker = worktree / "others" / "harden" / "marker.md"
    assert marker.exists()
    text = marker.read_text(encoding="utf-8")
    assert "target: /root/.claude/skills/python-testing-strategies" in text
    assert "\ndocs-fetch: " in text
    assert "\nform: prose — model_opinion probe" in text


def test_a_root_claude_md_lease_writes_the_harden_marker(sandbox_repo: Path) -> None:
    # The dev brain is registered as the bare path `CLAUDE.md`, which the
    # hook's `(^|/)CLAUDE\.md$` arm matches — same latent block, same cure.
    worktree = create_fixer_worktree(
        sandbox_repo,
        run_id=7,
        worker_n=6,
        artifact_path="CLAUDE.md",
        probe_tier="fact",
    )

    marker = worktree / "others" / "harden" / "marker.md"
    assert marker.exists()
    assert "target: CLAUDE.md" in marker.read_text(encoding="utf-8")


def test_a_non_governed_lease_writes_no_marker(sandbox_repo: Path) -> None:
    # The widening is BOUNDED: a path the hook does not gate gets no marker.
    worktree = create_fixer_worktree(
        sandbox_repo, run_id=7, worker_n=7, artifact_path="docs/x.md"
    )

    assert not (worktree / "others" / "harden" / "marker.md").exists()


def test_marker_form_line_says_prose_for_opinion_probes(sandbox_repo: Path) -> None:
    worktree = create_fixer_worktree(
        sandbox_repo,
        run_id=7,
        worker_n=4,
        artifact_path=".claude/rules/x.md",
        probe_tier="model_opinion",
    )
    marker = worktree / "others" / "harden" / "marker.md"
    assert "\nform: prose — model_opinion probe" in marker.read_text(encoding="utf-8")


def test_commits_ahead_then_cherry_pick_lands_on_master(sandbox_repo: Path) -> None:
    worktree = create_fixer_worktree(
        sandbox_repo, run_id=8, worker_n=0, artifact_path="art/x.md"
    )
    (worktree / "art" / "x.md").write_text("repaired\n", encoding="utf-8")
    _git(worktree, "add", "-A")
    _git(worktree, "commit", "-qm", "fix(selfheal repair 1): repair it")

    shas = commits_ahead(sandbox_repo, "selfheal/fix-8-0")
    assert len(shas) == 1

    head = cherry_pick_into_master(sandbox_repo, shas, "art/x.md")
    assert head is not None
    assert (sandbox_repo / "art" / "x.md").read_text(encoding="utf-8") == "repaired\n"
    assert head == _git(sandbox_repo, "rev-parse", "HEAD")


def test_cherry_pick_refuses_when_declared_path_is_dirty(sandbox_repo: Path) -> None:
    worktree = create_fixer_worktree(
        sandbox_repo, run_id=9, worker_n=0, artifact_path="art/x.md"
    )
    (worktree / "art" / "x.md").write_text("repaired\n", encoding="utf-8")
    _git(worktree, "add", "-A")
    _git(worktree, "commit", "-qm", "fix(selfheal repair 2): repair it")
    shas = commits_ahead(sandbox_repo, "selfheal/fix-9-0")
    before = _git(sandbox_repo, "rev-parse", "HEAD")

    # foreign uncommitted work under the declared path — never clobber it
    (sandbox_repo / "art" / "x.md").write_text("owner edit\n", encoding="utf-8")

    assert cherry_pick_into_master(sandbox_repo, shas, "art/x.md") is None
    assert _git(sandbox_repo, "rev-parse", "HEAD") == before
    assert (sandbox_repo / "art" / "x.md").read_text(encoding="utf-8") == "owner edit\n"


def test_remove_drops_worktree_and_branch(sandbox_repo: Path) -> None:
    worktree = create_fixer_worktree(
        sandbox_repo, run_id=10, worker_n=3, artifact_path="art/x.md"
    )
    remove_fixer_worktree(sandbox_repo, worktree, "selfheal/fix-10-3")
    assert not worktree.exists()
    assert _git(sandbox_repo, "branch", "--list", "selfheal/fix-10-3") == ""


def test_cherry_pick_conflict_aborts_and_leaves_master_clean(
    sandbox_repo: Path,
) -> None:
    # A real content conflict (not the dirty-path pre-check) must abort the
    # pick, return None, and leave master exactly where it was.
    worktree = create_fixer_worktree(
        sandbox_repo, run_id=9, worker_n=0, artifact_path="art/x.md"
    )
    (worktree / "art" / "x.md").write_text("fixer version\n", encoding="utf-8")
    _git(worktree, "add", "-A")
    _git(worktree, "commit", "-qm", "fix(selfheal repair 9): edit")
    shas = commits_ahead(sandbox_repo, "selfheal/fix-9-0")
    assert shas
    # master moves the SAME line after the branch point -> guaranteed conflict
    (sandbox_repo / "art" / "x.md").write_text("master moved on\n", encoding="utf-8")
    _git(sandbox_repo, "add", "-A")
    _git(sandbox_repo, "commit", "-qm", "conflicting master change")
    master_before = _git(sandbox_repo, "rev-parse", "HEAD")

    result = cherry_pick_into_master(sandbox_repo, shas, "art/x.md")

    assert result is None
    assert _git(sandbox_repo, "rev-parse", "HEAD") == master_before
    assert _git(sandbox_repo, "status", "--porcelain") == ""  # abort left no mess


def _branch_with(repo: Path, branch: str, files: dict[str, str]) -> None:
    """Commit `files` on a fresh branch off master, then return to master."""
    _git(repo, "checkout", "-q", "-b", branch)
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", f"work on {branch}")
    _git(repo, "checkout", "-q", "master")


def test_diff_scope_accepts_the_declared_file_and_tests(sandbox_repo: Path) -> None:
    _branch_with(
        sandbox_repo,
        "b1",
        {"art/x.md": "edited\n", "tests/test_guard.py": "def test_x(): ...\n"},
    )

    assert validate_diff_scope(sandbox_repo, "b1", "art/x.md") == ()


def test_diff_scope_accepts_a_file_under_a_declared_directory(
    sandbox_repo: Path,
) -> None:
    _branch_with(sandbox_repo, "b2", {"art/nested/deep.md": "new\n"})

    assert validate_diff_scope(sandbox_repo, "b2", "art") == ()


def test_diff_scope_accepts_a_granted_extra_root(sandbox_repo: Path) -> None:
    # Run 20 repairs 19/232: a prescription naming files inside OTHER
    # registered open-door artifacts must land once the lease is widened.
    _branch_with(
        sandbox_repo,
        "b-grant",
        {"art/x.md": "edited\n", "tooling/dry/check.sh": "fixed\n"},
    )

    assert validate_diff_scope(sandbox_repo, "b-grant", "art/x.md") == (
        "tooling/dry/check.sh",
    )
    assert (
        validate_diff_scope(
            sandbox_repo, "b-grant", "art/x.md", extra_roots=("tooling/dry",)
        )
        == ()
    )


def test_create_writes_marker_when_only_a_grant_is_governed(
    sandbox_repo: Path,
) -> None:
    # The marker hook checks presence per WORKTREE, never per path — a
    # governed GRANT with an ungoverned declared artifact still needs it.
    worktree = create_fixer_worktree(
        sandbox_repo,
        run_id=7,
        worker_n=3,
        artifact_path="art/x.md",
        extra_roots=(".claude/rules/logging.md",),
    )

    assert (worktree / "others" / "harden" / "marker.md").exists()


def test_diff_scope_rejects_an_unrelated_file(sandbox_repo: Path) -> None:
    _branch_with(
        sandbox_repo, "b3", {"art/x.md": "edited\n", "libs/secret.py": "oops\n"}
    )

    assert validate_diff_scope(sandbox_repo, "b3", "art/x.md") == ("libs/secret.py",)


def test_diff_scope_rejects_a_sibling_with_the_same_prefix(
    sandbox_repo: Path,
) -> None:
    """`art/x.md` must not admit `art/x.md.bak` — prefix != path boundary."""
    _branch_with(sandbox_repo, "b4", {"art/x.md.bak": "sneaky\n"})

    assert validate_diff_scope(sandbox_repo, "b4", "art/x.md") == ("art/x.md.bak",)


def test_cherry_pick_refuses_a_branch_that_touched_settings(
    sandbox_repo: Path,
) -> None:
    """G3: whatever a fixer wrote outside its lease can never LAND."""
    _branch_with(
        sandbox_repo,
        "b5",
        {"art/x.md": "edited\n", ".claude/settings.json": '{"hooks": {}}\n'},
    )
    before = _git(sandbox_repo, "rev-parse", "HEAD")
    shas = commits_ahead(sandbox_repo, "b5")

    landed = cherry_pick_into_master(sandbox_repo, shas, "art/x.md")

    assert landed is None
    assert _git(sandbox_repo, "rev-parse", "HEAD") == before


def test_cherry_pick_still_lands_an_in_scope_branch(sandbox_repo: Path) -> None:
    _branch_with(sandbox_repo, "b6", {"art/x.md": "edited\n", "tests/t.py": "x = 1\n"})
    before = _git(sandbox_repo, "rev-parse", "HEAD")

    landed = cherry_pick_into_master(
        sandbox_repo, commits_ahead(sandbox_repo, "b6"), "art/x.md"
    )

    assert landed is not None
    assert _git(sandbox_repo, "rev-parse", "HEAD") != before


def _config_repo(repo: Path) -> None:
    """Give a sandbox repo the governed-config shape lib-config-sha.sh reads."""
    hooks = repo / ".claude/hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    (repo / ".claude/settings.json").write_text('{"hooks": {}}\n', encoding="utf-8")
    (hooks / "a.sh").write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    real_lib = Path(__file__).resolve().parents[4] / ".claude/hooks/lib-config-sha.sh"
    (hooks / "lib-config-sha.sh").write_text(
        real_lib.read_text(encoding="utf-8"), encoding="utf-8"
    )
    # A VALID per-file stamp for this tree. A placeholder would now read as
    # the LEGACY shape and every call would refuse — which is correct
    # behaviour, and useless as a starting point for these cases.
    (repo / ".claude/approved-config.sha256").write_text(
        subprocess.run(
            ["bash", ".claude/hooks/lib-config-sha.sh"],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout,
        encoding="utf-8",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "config")


def test_revert_commit_undoes_the_landed_change(sandbox_repo: Path) -> None:
    (sandbox_repo / "art" / "x.md").write_text("landed\n", encoding="utf-8")
    _git(sandbox_repo, "add", "-A")
    _git(sandbox_repo, "commit", "-qm", "landed")
    sha = _git(sandbox_repo, "rev-parse", "HEAD")

    assert revert_commit(sandbox_repo, sha) is True
    assert (sandbox_repo / "art" / "x.md").read_text(encoding="utf-8") == "original\n"
    # a revert is a NEW commit, never a rewrite — the audit trail survives
    assert _git(sandbox_repo, "rev-parse", "HEAD") != sha
    assert sha in _git(sandbox_repo, "log", "--format=%H")


def test_revert_commit_reports_failure_instead_of_raising(
    sandbox_repo: Path,
) -> None:
    missing = "0000000000000000000000000000000000000000"
    assert revert_commit(sandbox_repo, missing) is False


def _owns_everything(repo: Path) -> tuple[str, ...]:
    """Every governed root — what a first stamp of a fresh sandbox may bless."""
    return (".claude/settings.json", ".claude/settings.local.json", ".claude/hooks")


def test_restamp_writes_the_current_manifest_and_commits(sandbox_repo: Path) -> None:
    _config_repo(sandbox_repo)
    before = _git(sandbox_repo, "rev-parse", "HEAD")
    (sandbox_repo / ".claude/hooks/a.sh").write_text(
        "#!/bin/bash\nexit 1\n", encoding="utf-8"
    )

    sha = restamp_config_manifest(
        sandbox_repo, repair_id=42, owned=(".claude/hooks/a.sh",)
    )

    assert sha is not None
    stamped = (sandbox_repo / ".claude/approved-config.sha256").read_text(
        encoding="utf-8"
    )
    expected = subprocess.run(
        ["bash", ".claude/hooks/lib-config-sha.sh"],
        cwd=sandbox_repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert stamped == expected
    # One line per governed file, `sha256sum` shape — not one aggregate digest.
    assert all(line.count("  ") == 1 for line in stamped.splitlines()), stamped
    assert _git(sandbox_repo, "rev-parse", "HEAD") != before
    assert "42" in _git(sandbox_repo, "log", "-1", "--format=%s")


def test_restamp_refuses_when_a_path_it_does_not_own_drifted(
    sandbox_repo: Path,
) -> None:
    """The seal must record what somebody APPROVED, not what happened to be
    in the tree.

    Live defect (2026-08-16): a human session committed an edit to
    `.claude/settings.local.json` without re-stamping, and the next repair —
    on an unrelated hook — recomputed one aggregate digest over the whole tree
    and blessed that edit on its way past. Same rule as `npm ci` refusing to
    absorb a lockfile mismatch instead of silently "fixing" it.
    """
    _config_repo(sandbox_repo)
    head = _git(sandbox_repo, "rev-parse", "HEAD")
    # A change nobody approved, in a governed file this repair does not own.
    (sandbox_repo / ".claude/settings.json").write_text(
        '{"hooks": {"tampered": true}}\n', encoding="utf-8"
    )

    refused = restamp_config_manifest(
        sandbox_repo, repair_id=2, owned=(".claude/hooks/a.sh",)
    )

    assert refused is None
    assert _git(sandbox_repo, "rev-parse", "HEAD") == head, "no commit was made"
    # The manifest stays RED so the next session's watchman names the path.
    assert foreign_config_drift(sandbox_repo, (".claude/hooks/a.sh",)) == (
        ".claude/settings.json",
    )


def test_restamp_blesses_only_its_own_path_when_that_is_all_that_moved(
    sandbox_repo: Path,
) -> None:
    """The ordinary case still works: a repair that changed its own hook, and
    nothing else, re-stamps normally."""
    _config_repo(sandbox_repo)
    (sandbox_repo / ".claude/hooks/a.sh").write_text(
        "#!/bin/bash\nexit 1\n", encoding="utf-8"
    )

    sha = restamp_config_manifest(
        sandbox_repo, repair_id=2, owned=(".claude/hooks/a.sh",)
    )

    assert sha is not None
    assert foreign_config_drift(sandbox_repo, ()) == ()


def test_a_legacy_shaped_stamp_reads_as_UNREADABLE_not_as_mass_drift(
    sandbox_repo: Path,
) -> None:
    """The two twins must name the SAME condition the same way.

    `config-change-watchman.sh` recognises a stamp in the old single-digest
    shape and says so. `foreign_config_drift` used to parse it to nothing and
    therefore report every governed file as foreign drift — formally true,
    substantively useless, and it pointed the reader at the hooks directory
    instead of at the stale manifest. A zero-context reader caught this by
    running both sides against the same fixture.
    """
    _config_repo(sandbox_repo)
    (sandbox_repo / ".claude/approved-config.sha256").write_text(
        "a" * 64 + "\n", encoding="utf-8"
    )

    assert foreign_config_drift(sandbox_repo, ()) is None
    # ...and the caller refuses rather than "re-approving" its way out of it.
    assert restamp_config_manifest(sandbox_repo, repair_id=3, owned=()) is None


def test_restamp_is_a_no_op_when_already_current(sandbox_repo: Path) -> None:
    _config_repo(sandbox_repo)
    head = _git(sandbox_repo, "rev-parse", "HEAD")

    assert (
        restamp_config_manifest(
            sandbox_repo, repair_id=2, owned=_owns_everything(sandbox_repo)
        )
        is None
    )
    assert _git(sandbox_repo, "rev-parse", "HEAD") == head  # no empty commit


def test_trial_branch_is_named_for_the_run() -> None:
    assert branch_for_trial(7) == "selfheal/trial-run-7"


def test_trial_worktree_removal_keeps_the_branch(sandbox_repo: Path) -> None:
    """The branch IS the deliverable — the report names it for review."""
    worktree = create_trial_worktree(sandbox_repo, run_id=3)
    assert worktree.is_dir()
    branches = _git(sandbox_repo, "branch", "--list", "selfheal/*")
    assert "selfheal/trial-run-3" in branches

    remove_trial_worktree(sandbox_repo, worktree)

    assert not worktree.exists()
    branches = _git(sandbox_repo, "branch", "--list", "selfheal/*")
    assert "selfheal/trial-run-3" in branches


def test_trial_worktree_branches_from_current_master(sandbox_repo: Path) -> None:
    """Never a week-old branch: G7's conflict-then-empty-diff failure."""
    (sandbox_repo / "art" / "x.md").write_text("moved on\n", encoding="utf-8")
    _git(sandbox_repo, "add", "-A")
    _git(sandbox_repo, "commit", "-qm", "master moved")
    head = _git(sandbox_repo, "rev-parse", "HEAD")

    create_trial_worktree(sandbox_repo, run_id=9)

    assert _git(sandbox_repo, "rev-parse", "selfheal/trial-run-9") == head


def test_cherry_pick_into_lands_on_a_named_target(sandbox_repo: Path) -> None:
    """The trial target takes the same diff-scope check master does."""
    _branch_with(sandbox_repo, "work", {"art/x.md": "fix\n"})
    shas = commits_ahead(sandbox_repo, "work")
    trial = create_trial_worktree(sandbox_repo, run_id=11)
    master_before = _git(sandbox_repo, "rev-parse", "HEAD")

    landed = cherry_pick_into(trial, shas, "art/x.md", source_root=sandbox_repo)

    assert landed is not None
    assert _git(sandbox_repo, "rev-parse", "HEAD") == master_before  # master untouched
    assert (trial / "art" / "x.md").read_text(encoding="utf-8") == "fix\n"


def test_cherry_pick_into_refuses_an_out_of_scope_branch(sandbox_repo: Path) -> None:
    _branch_with(sandbox_repo, "bad", {"art/x.md": "fix\n", "libs/oops.py": "x = 1\n"})
    shas = commits_ahead(sandbox_repo, "bad")
    trial = create_trial_worktree(sandbox_repo, run_id=12)

    landed = cherry_pick_into(trial, shas, "art/x.md", source_root=sandbox_repo)
    assert landed is None


def test_a_branch_whose_base_master_left_behind_is_stale(sandbox_repo: Path) -> None:
    """Run 79: agent B branched from master, agent A landed while B worked, and
    B's diff — computed against the OLD master — deleted A's freshly-landed
    files. Git applied it without a whisper: cherry-pick is a textual 3-way
    merge against the commit's own parent, so a deletion of a path that only
    exists on the NEW master is a clean patch, never a conflict.

    Therefore "no conflict" can never mean "safe" here. The base's freshness
    is its own question, asked in git, immediately before landing.
    """
    from tooling.selfheal.engine.worktrees import base_is_stale

    _git(sandbox_repo, "checkout", "-q", "-b", "worker", "master")
    (sandbox_repo / "worker.md").write_text("worker work\n")
    _git(sandbox_repo, "add", "-A")
    _git(sandbox_repo, "commit", "-qm", "worker commit")

    assert base_is_stale(sandbox_repo, "worker") is False

    _git(sandbox_repo, "checkout", "-q", "master")
    (sandbox_repo / "sibling.md").write_text("a sibling landed\n")
    _git(sandbox_repo, "add", "-A")
    _git(sandbox_repo, "commit", "-qm", "sibling landed while worker worked")

    assert base_is_stale(sandbox_repo, "worker") is True


def test_an_unreadable_base_reads_as_stale(sandbox_repo: Path) -> None:
    """Fail-closed, the repair-31 law: git could not answer, so nothing lands."""
    from tooling.selfheal.engine.worktrees import base_is_stale

    assert base_is_stale(sandbox_repo, "no-such-branch") is True


def test_a_stale_based_commit_is_never_landed(sandbox_repo: Path) -> None:
    """The freshness gate at the LANDING choke point (run 79).

    A branch built before a sibling landed may delete that sibling's files
    with a patch git applies cleanly. The pick is refused until the work is
    rebuilt on the current master, because the alternative — landing it and
    hoping the verifier noticed — is exactly what failed that night.
    """
    _git(sandbox_repo, "checkout", "-q", "-b", "worker", "master")
    (sandbox_repo / "art").mkdir(exist_ok=True)
    (sandbox_repo / "art" / "x.md").write_text("worker edit\n")
    _git(sandbox_repo, "add", "-A")
    _git(sandbox_repo, "commit", "-qm", "worker edit")
    worker_sha = _git(sandbox_repo, "rev-parse", "HEAD").strip()

    _git(sandbox_repo, "checkout", "-q", "master")
    (sandbox_repo / "sibling.md").write_text("landed meanwhile\n")
    _git(sandbox_repo, "add", "-A")
    _git(sandbox_repo, "commit", "-qm", "sibling landed")

    landed = cherry_pick_into(sandbox_repo, (worker_sha,), "art/x.md")

    assert landed is None
    assert (sandbox_repo / "sibling.md").exists()


def test_a_fixer_worktree_leaves_the_governed_config_untouched(
    tmp_path: Path,
) -> None:
    """The lease file is gone: it never bound, and it broke a whole battery.

    It was added as a third layer that would refuse an out-of-lease write
    before it happened. It cannot: the fixer is launched with
    `--dangerously-skip-permissions`, which the CLI documents as "Bypass all
    permission checks", and run 81 proved it live — repair 974's fixer wrote
    `tooling/selfheal/batteries/battery-checkout-claim.sh`, a path its
    allow-list did not name (`lib-checkout-claim.sh` is a shadow:false entry,
    so no battery root was granted), and only the diff-scope gate caught it.

    Worse, it wrote into `.claude/settings.local.json` — a TRACKED file inside
    the owner-approved config manifest (`lib-config-sha.sh` hashes
    settings.json, settings.local.json and every hook). So every fixer
    worktree computed a digest that could not match the committed stamp, and
    battery-b scenario 3b ("bash sha == committed manifest") failed by
    construction. Repairs 906 and 946 — both on `lib-config-sha.sh`, whose
    battery IS battery-b — burned four attempts and $6.78-plus on a task no
    diff could have passed.

    The two layers that DO bind stay: `validate_diff_scope` before the
    verifier, and the landing check on master.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "master")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    (repo / ".claude").mkdir()
    (repo / ".claude" / "settings.local.json").write_text(
        '{"permissions": {"allow": ["Bash(git status)"]}}\n', encoding="utf-8"
    )
    (repo / "seed.md").write_text("seed\n")
    # `-f`: the machine's own global ignore lists **/.claude/settings.local.json,
    # while THIS repo tracks the file (and hashes it into the approved-config
    # manifest). The sandbox has to mirror that, or the trap under test cannot
    # exist here.
    _git(repo, "add", "-A", "-f", ".claude/settings.local.json", "seed.md")
    _git(repo, "commit", "-qm", "seed")

    worktree = create_fixer_worktree(
        repo,
        run_id=9,
        worker_n=0,
        artifact_path=".claude/hooks/block-git-push.sh",
        extra_roots=(".claude/hooks/shadows/block-git-push",),
    )

    assert _git(worktree, "status", "--porcelain", ".claude/settings.local.json") == ""
    assert json.loads((worktree / ".claude" / "settings.local.json").read_text()) == {
        "permissions": {"allow": ["Bash(git status)"]}
    }


def test_a_root_covering_a_whole_governed_directory_is_refused(
    sandbox_repo: Path,
) -> None:
    """The delegation must be a RULE, not a habit.

    Every call site builds `owned` narrowly today, so the scoped re-stamp
    works — but nothing stopped a future caller from passing `.claude/hooks`,
    which would bless every hook in the estate and quietly restore the blanket
    re-approval this design replaced. Gatekeeper and Kyverno bound exceptions
    the same way: an exception names a resource, never a kind.
    """
    _config_repo(sandbox_repo)
    (sandbox_repo / ".claude/hooks/a.sh").write_text(
        "#!/bin/bash\nexit 1\n", encoding="utf-8"
    )

    # The over-broad root is DROPPED, so its file still reads as foreign...
    assert foreign_config_drift(sandbox_repo, (".claude/hooks",)) == (
        ".claude/hooks/a.sh",
    )
    # ...and the re-stamp refuses, exactly as if nothing had been claimed.
    assert (
        restamp_config_manifest(sandbox_repo, repair_id=5, owned=(".claude/hooks",))
        is None
    )
    # The narrow, honest claim still works.
    assert (
        restamp_config_manifest(
            sandbox_repo, repair_id=6, owned=(".claude/hooks/a.sh",)
        )
        is not None
    )


def test_the_repo_root_and_the_claude_dir_are_unownable(sandbox_repo: Path) -> None:
    """Bare `.claude` and `.` are the widest possible claims — both dropped."""
    _config_repo(sandbox_repo)
    (sandbox_repo / ".claude/settings.json").write_text(
        '{"hooks": {"x": 1}}\n', encoding="utf-8"
    )

    for root in (".", ".claude", ".claude/", ""):
        assert foreign_config_drift(sandbox_repo, (root,)) == (
            ".claude/settings.json",
        ), root
