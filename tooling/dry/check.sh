#!/usr/bin/env bash
# tooling/dry — THE Post-work gate entry point (design §4.10).
# Sub-steps print one-line verdicts; the script's exit code is the gate.
set -euo pipefail
# CWD pin — anchored on the SCRIPT's location (plan C14): callable from ANY
# directory, even outside the repo; ast-grep/jscpd globs resolve vs this CWD.
cd "$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"

JSCPD_VERSION="5.0.12"                  # the ONE pinned version (design §2 decision 6)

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

# 4. jscpd harness self-test — the committed 2-file clone MUST be seen (exit 1)
if npx -y "jscpd@${JSCPD_VERSION}" tooling/dry/jscpd/selftest \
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

# 6. registry regen (lockfile behaviour — staged below like uv.lock)
uv run python -m tooling.dry.registry.build_registry

# 7. SIZE ratchet shrink (noqa counts + file-length allowlist)
uv run python -m tooling.dry.size_ratchet --shrink

# 8. stage generated artifacts
git add docs/system/dry-registry.md tooling/dry/baseline.json \
        tooling/dry/size-baseline.json

echo "== dry gate: GREEN =="
echo "reminder: sweep backlog '### dry' rows older than 1 month (do-or-drop)."
