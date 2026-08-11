"""check.sh structural drift-lock: CWD pin, canary grep, pinned jscpd (dry-1 T10)."""

import os
import re
from pathlib import Path

_SH = Path(__file__).resolve().parents[3] / "tooling/dry/check.sh"


def test_check_sh_exists_executable_and_pinned() -> None:
    text = _SH.read_text()
    assert os.access(_SH, os.X_OK)
    assert 'rev-parse --show-toplevel)"' in text  # CWD pin (script-anchored, C14)
    assert '"$(dirname "${BASH_SOURCE[0]}")"' in text  # …resolved from the script
    assert "set -euo pipefail" in text
    # shape only — the version VALUE lives ONLY in check.sh (№28)
    assert re.search(r'^JSCPD_VERSION="\d+\.\d+\.\d+"', text, re.MULTILINE)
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
    assert "check_new_symbols --prune" not in text  # prune = explicit local command
    assert "check_new_symbols --shrink" in text
    assert "check_new_symbols --check" in text
    # 7c reds on a stale stamp — the bare (never-red) call is gone
    assert "tooling.dry.cards_freshness --check" in text
    assert "report-only, never red" not in text
    assert text.count("tooling.dry.registry.build_registry") == 2  # regen + --check
    assert text.count("tooling.dry.features.build_feature_index") == 2
    assert "tooling.dry.probe.kpi print" in text
    assert "docs/system/dry-symbols" in text  # staged
    assert "docs/system/FEATURES.md" in text  # staged
    assert "tooling/dry/symbols/baseline.json" in text  # staged (distinct path, m13)
    assert "tooling/dry/probe/kpi.json" in text  # staged
    assert text.count("jscpd@${JSCPD_VERSION}") == 2  # clusters runs npx ITSELF


def test_symbols_ratchet_order_check_before_shrink() -> None:
    # --shrink re-stamps `hatches_previous` to the CURRENT count; if it ran before
    # --check, the hatch-growth delta would compare a number against itself and
    # print +0 forever (the dev-post-work owner-escalation trigger could never
    # fire). Locked order: check (vs the LAST green gate's stamp) → shrink.
    # --prune left the gate (dry-3-fix №10): a dead hatch reds --check with a
    # remediation command; the gate never rewrites apps/ or libs/ source.
    lines = [ln for ln in _SH.read_text().splitlines() if "check_new_symbols" in ln]
    order = [
        flag
        for ln in lines
        for flag in ("--prune", "--check", "--shrink")
        if flag in ln
    ]
    assert order == ["--check", "--shrink"]
