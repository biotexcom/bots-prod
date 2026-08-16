#!/usr/bin/env bash
# Owner-approved config manifest (design D29-C1) — bash twin of the pytest lock in
# tests/test_selfheal_guards.py::_config_map. TWO implementations, ONE contract:
#   ONE LINE PER GOVERNED FILE, `sha256sum` format — "<64 hex>  <repo-relative path>"
#   — sorted by path with LC_ALL=C. Verifiable with `sha256sum -c` from the repo root.
# Governed set: .claude/settings.json, .claude/settings.local.json, .claude/hooks/**/*.sh
# (all tracked; the find RECURSES into hooks/shadows/, so a candidate bundle's
# scripts are governed too). Prints the manifest on stdout. A governed file that
# is ABSENT is simply omitted — its line disappearing IS the drift signal.
#
# PER FILE, not one aggregate digest (2026-08-16). A single sha over the whole set
# cannot say WHICH file moved — it is a function of everything at once — so the only
# possible repair is "re-stamp everything", and that is exactly how an unrelated edit
# to .claude/settings.local.json got silently blessed when the machine re-stamped
# after landing an unrelated hook repair. Per-file entries let the watchman NAME the
# drifted path and let `restamp_config_manifest` bless only the paths its own repair
# touched, leaving any foreign change red. Every mature integrity mechanism examined
# does the same: TUF hashes each target, Debian's Release file lists one line per
# file, npm's package-lock carries an `integrity` per package, OCI manifests digest
# each layer, and git itself hashes every blob — which is why `git diff` can name the
# file that changed instead of only saying the tree did.
#
# Regenerate the approved manifest after an OWNER-APPROVED change:
#   bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256
set -euo pipefail

ROOT=$(git -C "${CLAUDE_PROJECT_DIR:-$(pwd)}" rev-parse --show-toplevel 2>/dev/null) \
  || ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
cd "$ROOT"

{
  printf '%s\n' ".claude/settings.json" ".claude/settings.local.json"
  find .claude/hooks -type f -name '*.sh' 2>/dev/null | sed 's|^\./||'
} | LC_ALL=C sort -u | while IFS= read -r rel; do
  [ -f "$rel" ] || continue
  sha256sum -- "$rel"
done
