#!/bin/bash
# SessionEnd — release this session's checkout claim (owner-authorized 2026-07-20).
# Best-effort: a hard-killed session skips this; claim_state's PID-liveness + TTL fallback
# in lib-checkout-claim.sh make such a leftover claim harmless (state -> stale).
set -u
. "$(dirname "$0")"/lib-checkout-claim.sh

INPUT=$(cat)
SID=$(printf '%s' "$INPUT" | jq -r '.session_id // empty')
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty')
[ -z "$SID" ] || [ -z "$CWD" ] && exit 0

GITDIR=$(claim_dir "$CWD"); [ -z "$GITDIR" ] && exit 0
claim_release "$GITDIR" "$SID"
exit 0
