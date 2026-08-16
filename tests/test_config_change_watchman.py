"""Guard: config-change-watchman.sh fails CLOSED on its own tool failure.

selfheal repair 377 (split of parked 256). The watchman's only crash signal used to be
"the sha lib printed nothing"; the lib's EXIT STATUS was thrown away by the command
substitution and its stderr by `2>/dev/null`. A lib that crashes AFTER printing a digest
(`set -euo pipefail` + an unreadable governed file: `sha256sum` still emits a digest of the
TRUNCATED stream, the pipeline still exits non-zero) was therefore read as a successful
computation — a crashed checker either waved the settings change through or was misreported
as owner-less tampering, with "regenerate the stamp" as the advertised remedy.

The blocking behaviour these tests pin is the repair-48 pattern the ledger and rules gates
already follow: a broken checker BLOCKS, and says it was the checker that broke.
"""

import subprocess
from pathlib import Path

from tests.boundary_helpers import _REPO_ROOT

_WATCHMAN = _REPO_ROOT / ".claude" / "hooks" / "config-change-watchman.sh"
# ONE LINE PER FILE (`sha256sum` shape) since 2026-08-16 — the watchman
# refuses a bare aggregate digest, so the fixture must speak the real format.
_DIGEST = "a" * 64 + "  .claude/settings.json"


def _sandbox(tmp_path: Path, lib_body: str, approved: str = _DIGEST) -> Path:
    """A minimal governed tree: a manifest plus a stand-in sha lib."""
    hooks = tmp_path / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    (tmp_path / ".claude" / "settings.json").write_text('{"a":1}\n', encoding="utf-8")
    (tmp_path / ".claude" / "approved-config.sha256").write_text(approved + "\n", encoding="utf-8")
    (hooks / "lib-config-sha.sh").write_text(lib_body, encoding="utf-8")
    return tmp_path


def _run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(_WATCHMAN)],
        input='{"source":"project_settings"}',
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(root)},
        check=False,
    )


def test_crashing_sha_lib_blocks_even_when_it_printed_a_matching_digest(tmp_path: Path) -> None:
    root = _sandbox(
        tmp_path,
        f"#!/bin/bash\nprintf '{_DIGEST}\\n'\necho 'cat: unreadable file' >&2\nexit 1\n",
    )
    result = _run(root)
    assert result.returncode == 2, f"crashed lib must block, got {result.returncode}"


def test_crash_is_diagnosed_as_a_crash_not_as_tampering(tmp_path: Path) -> None:
    """A non-zero lib must never be reported as an unapproved settings change."""
    root = _sandbox(tmp_path, f"#!/bin/bash\nprintf '{'b' * 64}\\n'\nexit 1\n")
    result = _run(root)
    assert result.returncode == 2
    assert "lib crashed" in result.stderr
    assert "regenerate the stamp" not in result.stderr


def test_lib_stderr_is_surfaced_not_discarded(tmp_path: Path) -> None:
    root = _sandbox(
        tmp_path,
        "#!/bin/bash\necho 'sha256sum: command not found' >&2\nexit 127\n",
    )
    result = _run(root)
    assert result.returncode == 2
    assert "sha256sum: command not found" in result.stderr


def test_healthy_matching_lib_still_passes(tmp_path: Path) -> None:
    root = _sandbox(tmp_path, f"#!/bin/bash\nprintf '{_DIGEST}\\n'\n")
    result = _run(root)
    assert result.returncode == 0, result.stderr
