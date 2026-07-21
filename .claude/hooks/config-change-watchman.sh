#!/usr/bin/env bash
# ConfigChange hook (matchers: project_settings, local_settings) — design D29-C1.
# settings.json and the hook scripts are the machine's own restraints, so they are
# the one surface it must never change quietly. On any settings change the watchman
# recomputes the governed manifest and compares it with the owner-approved stamp:
# a mismatch exits 2, which BLOCKS the change from taking effect.
# Owner-approved a change on purpose? Regenerate the stamp (command in the message).
# Degrade-silent ONLY for a missing manifest (genuinely pre-install) -> exit 0.
# A MISSING sha lib blocks (fail-closed, repair 49): deleting the checker is a
# stronger attack than crashing it and must not be treated more permissively.
set -uo pipefail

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

APPROVED=$(tr -d '[:space:]' < "$MANIFEST")
CURRENT=$(CLAUDE_PROJECT_DIR="$ROOT" bash "$LIB" 2>/dev/null | tr -d '[:space:]')

[ -n "$CURRENT" ] || {
  { echo "BLOCKED - watchman: manifest computation FAILED (lib crashed) -"
    echo "fail-closed; fix .claude/hooks/lib-config-sha.sh or ask the owner."; } >&2
  exit 2
}
[ "$APPROVED" = "$CURRENT" ] && exit 0

{
  echo "BLOCKED — settings/hooks changed without the owner's approval stamp (D29-C1)."
  echo "The machine may not quietly rewrite its own restraints: .claude/settings.json,"
  echo ".claude/settings.local.json and .claude/hooks/*.sh are stamped in"
  echo ".claude/approved-config.sha256, which no longer matches the tree."
  echo "approved: $APPROVED"
  echo "current : $CURRENT"
  echo "If the OWNER approved this change, regenerate the stamp:"
  echo "  bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256"
} >&2
exit 2
