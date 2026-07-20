#!/bin/bash
# SessionStart — checkout-claim advisory (owner-authorized 2026-07-20). SessionStart cannot
# block (docs: context only); it TELLS a session starting in an already-claimed checkout to
# work via EnterWorktree before its first write. The hard stop lives in checkout-claim-guard.sh.
set -u
. "$(dirname "$0")"/lib-checkout-claim.sh

INPUT=$(cat)
SID=$(printf '%s' "$INPUT" | jq -r '.session_id // empty')
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty')
[ -z "$SID" ] || [ -z "$CWD" ] && exit 0

GITDIR=$(claim_dir "$CWD"); [ -z "$GITDIR" ] && exit 0
if [ "$(claim_state "$GITDIR" "$SID")" = "foreign-live" ]; then
  HOLDER=$(claim_holder "$GITDIR" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')
  _claim_log "$GITDIR" "session-start-advise session=$SID holder=$HOLDER cwd=$CWD"
  printf '{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "MANDATORY (checkout-claim): this checkout is already owned by live session %s. Before your FIRST file write or git mutation, call EnterWorktree and do all work in your own worktree (dev-setup.md \\u00abParallel sessions\\u00bb). Reading is unrestricted."}}\n' "$HOLDER"
fi
exit 0
