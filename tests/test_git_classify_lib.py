"""Behavioural lock for `.claude/hooks/lib-git-classify.sh` — the shared commit/mutation
classifier every commit gate sources (six consumer hooks; audit 2026-07-18 F6).

The lib's promise: a command is classified by what it RUNS, never by what it MENTIONS.
Repair 367 completed it — the old per-line `sed` stripped only same-line quote PAIRS, so a
multi-line quoted payload and, worse, a heredoc body (`cat <<'EOF'` … `git commit -m x` …
`EOF`) classified as a real commit and false-fired every gate on a script that merely WROTE
those words to a file. Each case below is a shell string handed to the real lib.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

_LIB = Path(__file__).resolve().parent.parent / ".claude" / "hooks" / "lib-git-classify.sh"


def _classify(fn: str, command: str) -> bool:
    """Source the real lib under `set -u` (a consumer's mode) and return its verdict."""
    proc = subprocess.run(
        ["bash", "-c", f'set -u\n. "$1"\n{fn} "$2"', "_", str(_LIB), command],
        capture_output=True,
        text=True,
    )
    assert proc.returncode in (0, 1), f"lib crashed: rc={proc.returncode} {proc.stderr}"
    assert not proc.stderr, f"lib wrote to stderr: {proc.stderr}"
    return proc.returncode == 0


_REALLY_COMMITS = [
    "git commit -m x",
    'git commit -m "a message"',
    "cd /tmp && git commit -m x",
    "git -C /repo commit -m x",
    "git status; git commit",
    "git add . | tee log; git commit -m y",
    # a heredoc that ENDS, then a real commit on the next line
    "cat <<EOF > f.sh\nhello\nEOF\ngit commit -m x",
    # a real commit BEFORE the heredoc opener
    "git commit -m x\ncat <<EOF > f.sh\nhello\nEOF",
]

_ONLY_MENTIONS_COMMIT = [
    "echo git commit",
    'echo "git add . && git commit -m x"',
    "echo 'git add . ; git commit -m x'",
    "grep -q 'git commit' file",
    "cat <<< 'git commit'",  # here-string, not a heredoc
    # a quoted payload SPANNING lines — the old per-line sed saw line 2 bare
    "echo 'line one\ngit commit -m x\nline three'",
    # heredoc bodies: quoted, unquoted and tab-stripped delimiters
    "cat <<'EOF' > f.sh\ngit add .\ngit commit -m x\nEOF",
    "cat <<EOF > f.sh\ngit commit -m x\nEOF",
    "cat <<-EOF > f.sh\n\tgit commit -m x\n\tEOF",
    'cat <<"EOF" > f.sh\ngit commit -m x\nEOF',
]


@pytest.mark.parametrize("command", _REALLY_COMMITS)
def test_a_real_git_commit_is_classified_as_a_commit(command: str) -> None:
    assert _classify("is_git_commit", command) is True


@pytest.mark.parametrize("command", _ONLY_MENTIONS_COMMIT)
def test_a_quoted_or_heredoc_git_commit_is_not_a_commit(command: str) -> None:
    assert _classify("is_git_commit", command) is False


@pytest.mark.parametrize(
    "command",
    ["git add .", "git -C /repo reset --hard", "make build && git stash", "git rebase master"],
)
def test_a_real_mutation_is_classified_as_a_mutation(command: str) -> None:
    assert _classify("is_git_mutation", command) is True


@pytest.mark.parametrize(
    "command",
    [
        "echo 'git add .'",
        'echo "git reset --hard"',
        "cat <<'EOF' > f.sh\ngit add .\nEOF",
        "cat <<EOF > f.sh\ngit checkout master\nEOF",
        "grep -rn 'git stash' docs/",
        "git log --oneline",  # a read-only git command mutates nothing
    ],
)
def test_a_quoted_or_heredoc_mutation_is_not_a_mutation(command: str) -> None:
    assert _classify("is_git_mutation", command) is False
