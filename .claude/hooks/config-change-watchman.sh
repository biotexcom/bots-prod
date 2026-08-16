#!/usr/bin/env bash
# ConfigChange hook (matchers: project_settings, local_settings) — design D29-C1.
# settings.json and the hook scripts are the machine's own restraints, so they are
# the one surface it must never change quietly. On any settings change the watchman
# recomputes the governed manifest and compares it with the owner-approved stamp:
# a mismatch exits 2, which BLOCKS the change from taking effect.
# The manifest is ONE LINE PER FILE (`sha256sum` format) since 2026-08-16, so this
# refusal NAMES the drifted paths instead of only saying the tree moved. A manifest
# in the old single-aggregate-digest shape blocks with its own message: it cannot be
# compared per path, and silently treating it as "fine" is the whole defect.
# Owner-approved a change on purpose? Regenerate the stamp (command in the message).
# Degrade-silent ONLY for a missing manifest (genuinely pre-install) -> exit 0.
# A MISSING sha lib blocks (fail-closed, repair 49): deleting the checker is a
# stronger attack than crashing it and must not be treated more permissively.
# A CRASHING sha lib blocks too (fail-closed, repair 377 — the repair-48 pattern the
# ledger and rules gates already follow): the lib's EXIT STATUS decides, and its
# stderr is QUOTED instead of discarded, so a broken checker is told apart from an
# absent feature and from real tampering. Stdout is inspected for ONE thing only —
# emptiness. A lib that exits 0 having printed NOTHING (no governed file present at
# all) would otherwise compare equal to an empty stamp and wave everything through;
# its CONTENT is never second-guessed. A lib that
# dies AFTER printing a digest (an unreadable governed file under `set -euo pipefail`
# still yields a sha256sum of the truncated stream) used to read as a successful
# computation — waved the change through when that digest happened to match, and
# advertised "regenerate the stamp" with a garbage digest when it did not.
set -uo pipefail
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi

ROOT=$(git -C "${CLAUDE_PROJECT_DIR:-$(pwd)}" rev-parse --show-toplevel 2>/dev/null) \
  || ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
MANIFEST="$ROOT/.claude/approved-config.sha256"
LIB="$ROOT/.claude/hooks/lib-config-sha.sh"

[ -f "$MANIFEST" ] || exit 0
[ -f "$LIB" ] || {
  { echo "BLOCKED - watchman: lib-config-sha.sh MISSING (fail-closed, repair 49) -"
    echo "restore .claude/hooks/lib-config-sha.sh or ask the owner."; } >&2
  exit 2
}

APPROVED=$(cat "$MANIFEST")
# Legacy shape: a lone 64-hex digest with no path. Fail closed and say so — a
# per-path comparison is impossible against it, and waving it through is exactly
# the blanket re-approval this format replaced.
if ! printf '%s\n' "$APPROVED" | grep -qE '^[0-9a-f]{64}  '; then
  { echo "BLOCKED - watchman: .claude/approved-config.sha256 is in the OLD"
    echo "aggregate-digest shape (one hash, no paths). Regenerate it:"
    echo "  bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256"; } >&2
  exit 2
fi
LIBERR=$(mktemp 2>/dev/null) || LIBERR=""
[ -n "$LIBERR" ] && trap 'rm -f "$LIBERR"' EXIT
CURRENT=$(CLAUDE_PROJECT_DIR="$ROOT" bash "$LIB" 2>"${LIBERR:-/dev/null}")
LIBRC=$?

[ "$LIBRC" = 0 ] && [ -n "$CURRENT" ] || {
  { echo "BLOCKED - watchman: manifest computation FAILED (lib crashed, rc=$LIBRC) -"
    echo "fail-closed (repair 377): a crashed checker is NOT an absent feature, and"
    echo "whatever it printed proves nothing — matching or not."
    echo "Fix .claude/hooks/lib-config-sha.sh or ask the owner. lib stderr:"
    if [ -n "$LIBERR" ] && [ -s "$LIBERR" ]; then sed 's/^/  | /' "$LIBERR"
    else echo "  | (empty)"; fi; } >&2
  exit 2
}
[ "$APPROVED" = "$CURRENT" ] && exit 0

# NAME the drifted paths. `comm` over the two sorted line sets: a path whose
# content moved appears in both directions, an added/removed file in one.
DRIFT=$(comm -3 <(printf '%s\n' "$APPROVED" | LC_ALL=C sort) \
                <(printf '%s\n' "$CURRENT"  | LC_ALL=C sort) \
        | awk '{print $NF}' | LC_ALL=C sort -u)

{
  echo "BLOCKED — settings/hooks changed without the owner's approval stamp (D29-C1)."
  echo "The machine may not quietly rewrite its own restraints: .claude/settings.json,"
  echo ".claude/settings.local.json and .claude/hooks/*.sh are stamped in"
  echo ".claude/approved-config.sha256, one line per file."
  echo "paths whose stamp no longer matches the tree:"
  printf '%s\n' "$DRIFT" | sed 's/^/  - /'
  echo "If the OWNER approved these changes, regenerate the stamp:"
  echo "  bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256"
} >&2
exit 2
