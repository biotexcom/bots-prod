"""check.sh structural drift-lock: CWD pin, canary grep, pinned jscpd (dry-1 T10)."""

import os
from pathlib import Path

_SH = Path(__file__).resolve().parents[3] / "tooling/dry/check.sh"


def test_check_sh_exists_executable_and_pinned() -> None:
    text = _SH.read_text()
    assert os.access(_SH, os.X_OK)
    assert 'rev-parse --show-toplevel)"' in text  # CWD pin (script-anchored, C14)
    assert '"$(dirname "${BASH_SOURCE[0]}")"' in text  # …resolved from the script
    assert "set -euo pipefail" in text
    assert 'JSCPD_VERSION="5.0.12"' in text  # the ONE version site
    assert text.count("jscpd@${JSCPD_VERSION}") == 2  # selftest + radar
    assert 'grep -q "dry-canary"' in text  # output-grep, never exit code
    assert "--skip-snapshot-tests" in text
    assert "--absolute" in text
    assert "size_ratchet --shrink" in text
    assert "size_ratchet --check" in text  # growth reds the gate's own exit code
    assert "git add docs/system/dry-registry.md" in text
