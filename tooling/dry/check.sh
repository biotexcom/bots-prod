#!/usr/bin/env bash
# tooling/dry — THE Post-work gate entry point (see tooling/dry/README.md
# "Running the gate"). Sub-steps print one-line verdicts; the script's exit
# code is the gate.
set -euo pipefail
# CWD pin — anchored on the SCRIPT's location: callable from ANY
# directory, even outside the repo; ast-grep/jscpd globs resolve vs this CWD.
cd "$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"

JSCPD_VERSION="5.0.12"   # the ONE pinned version — probe/clusters.py reads it at runtime; shape drift-locked in tests/tooling/dry/test_probe_clusters.py

echo "== dry gate =="

# 1. ast-grep blacklist scan (error-severity hit => nonzero exit => red)
scan_out="$(uv run ast-grep scan -c tooling/dry/ast-grep/sgconfig.yml .)" || {
  printf '%s\n' "$scan_out"
  echo "dry gate: RED — unmigrated old-pattern sites (fix or ignores:+### dry row)"
  exit 1
}
# 2. canary — grep the OUTPUT (a 0-findings scan is a broken harness, never clean)
if ! grep -q "dry-canary" <<<"$scan_out"; then
  echo "dry gate: RED — canary missing: harness broken (CWD/config), NOT a clean repo"
  exit 1
fi
echo "ast-grep scan: OK (canary hit)"

# 3. ast-grep rule-tests (Missing/Wrong => nonzero exit)
uv run ast-grep test -c tooling/dry/ast-grep/sgconfig.yml --skip-snapshot-tests
echo "ast-grep rule-tests: OK"

# 4. jscpd harness self-test — the committed 2-file clone MUST be seen (exit 1).
#    Uses the REAL --config so config drift (minTokens/mode/ignore) is exercised
#    here too, not only the bare binary (a broken config that scans 0 clones in
#    step 5 would otherwise pass unnoticed — see gate.py's 0-pairs floor guard).
if npx -y "jscpd@${JSCPD_VERSION}" tooling/dry/jscpd/selftest \
    --config tooling/dry/jscpd/config.json \
    --silent --no-tips --exit-code 1 >/dev/null 2>&1; then
  echo "dry gate: RED — jscpd self-test saw 0 clones: radar harness broken"
  exit 1
fi
echo "jscpd self-test: OK"

# 5. jscpd radar vs baseline (new-debt-only red; ratchet auto-shrinks)
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
npx -y "jscpd@${JSCPD_VERSION}" apps libs --absolute \
  --config tooling/dry/jscpd/config.json \
  --reporters json --silent --no-tips --output "$tmp"
uv run python -m tooling.dry.jscpd.gate "$tmp/jscpd-report.json"

# 6. registry regen (lockfile behaviour) + determinism/hand-edit tooth
uv run python -m tooling.dry.registry.build_registry
uv run python -m tooling.dry.registry.build_registry --check

# 7. SIZE ratchet — shrink counts down (auto), then RED on any GROWTH. --shrink
#    alone always exits 0; --check is what makes a new noqa or >1000-line file red
#    the gate's own exit code (not only the pytest drift-lock).
uv run python -m tooling.dry.size_ratchet --shrink
uv run python -m tooling.dry.size_ratchet --check

# 7a. symbols index — regen (+delta/stats), then the hand-edit/determinism tooth
uv run python -m tooling.dry.symbols.build_symbols
uv run python -m tooling.dry.symbols.build_symbols --check

# 7b. W4 docstring ratchet — CHECK against the stamp the last green gate wrote,
#     then shrink/re-stamp for the next gate. --shrink rewrites
#     `hatches_previous` to the current count, so it MUST run after --check — the
#     other order makes the hatch-growth delta compare a number against itself
#     (structurally +0, and the dev-post-work escalation trigger could never fire).
#     Verb split (№10): a dead hatch reds --check; pruning is an explicit LOCAL
#     command (`check_new_symbols` with the prune mode) — the gate never rewrites
#     apps/ or libs/ source. See README "Running the gate".
uv run python -m tooling.dry.symbols.check_new_symbols --check
uv run python -m tooling.dry.symbols.check_new_symbols --shrink

# 7c. cards freshness — a stale stamp REDS the gate (--check is the failing
#     mode): a card whose scope paths moved after its verified sha documents code
#     that has since changed, so it blocks until re-read and restamped.
uv run python -m tooling.dry.cards_freshness --check

# 7d. feature index regen + determinism tooth
uv run python -m tooling.dry.features.build_feature_index
uv run python -m tooling.dry.features.build_feature_index --check

# 7e. probe KPI (report-only)
uv run python -m tooling.dry.probe.kpi print

# 7f. language policy — the gate runs the SAME test the full suite runs, so an
#     RU quote written into a card reds HERE, not half an hour later on the
#     full run (owner word 2026-08-11: the gate showed green while three RU
#     card quotes waited for the suite). -n 0 disables xdist for two tests.
uv run pytest tests/tooling/dry/test_language_policy.py -q -n 0
echo "language policy: OK"

# 8. stage generated artifacts
git add docs/system/dry-registry.md tooling/dry/baseline.json \
        tooling/dry/size-baseline.json docs/system/dry-symbols \
        docs/system/FEATURES.md tooling/dry/symbols/baseline.json \
        tooling/dry/probe/kpi.json

echo "== dry gate: GREEN =="
echo "reminder: sweep backlog '### dry' rows older than 1 month (do-or-drop)."
