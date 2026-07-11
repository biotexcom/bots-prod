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


def test_check_sh_dry3_chain_wired() -> None:
    text = _SH.read_text()
    assert text.count("tooling.dry.symbols.build_symbols") == 2  # regen + --check
    assert "check_new_symbols --prune" in text
    assert "check_new_symbols --shrink" in text
    assert "check_new_symbols --check" in text
    assert "tooling.dry.cards_freshness" in text
    assert "tooling.dry.features.build_feature_index" in text
    assert "tooling.dry.probe.kpi print" in text
    assert "docs/system/dry-symbols" in text          # staged
    assert "docs/system/FEATURES.md" in text          # staged
    assert "tooling/dry/symbols/baseline.json" in text  # staged (distinct path, m13)
    assert "tooling/dry/probe/kpi.json" in text       # staged
    assert text.count("jscpd@${JSCPD_VERSION}") == 2  # clusters runs npx ITSELF
