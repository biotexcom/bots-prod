#!/bin/bash
# PreToolUse(Edit|Write|NotebookEdit|Bash) — single-writer-per-checkout gate
# (owner-authorized 2026-07-20; dev-setup.md «Parallel sessions», 7+ recorded index-sweep /
# tree-stomp incidents). First WRITE claims the checkout; a write into a checkout freshly
# claimed by ANOTHER session warns (advisory week) or blocks with exit 2 (enforce mode) and
# routes the session to EnterWorktree. Read-only sessions never claim, never collide.
# The claim is resolved from the WRITE TARGET (file_path for edits, cwd for bash), so a
# worktree-based agent mutating the MAIN checkout is caught too (07-18 reviewer revert).
# Known limits (deliberate, same class as require-harden-marker.sh): bash redirects,
# sed -i, `sh -c '…'`, `env git …` and `--git-dir=` forms are not classified —
# Edit/Write and command-initial git mutations are the guarded surface.
set -u
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
. "$(dirname "$0")"/lib-checkout-claim.sh
. "$(dirname "$0")"/lib-git-classify.sh

INPUT=$(cat)
SID=$(printf '%s' "$INPUT" | jq -r '.session_id // empty')
TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty')
[ -z "$SID" ] && exit 0

case "$TOOL" in
  Edit|Write|NotebookEdit)
    TARGET=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    [ -z "$TARGET" ] && exit 0
    case "$TARGET" in
      /tmp/*|*/others/*|*/.claude/worktrees/*) exit 0 ;;  # scratch homes stay free
    esac
    ;;
  Bash)
    CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
    is_git_mutation "$CMD" || exit 0
    CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty')
    # `git -C <dir>` mutates THAT checkout, not cwd's (review #1 — the 07-18 class).
    # WHICH `-C` is the classifier's answer, never a read of the whole command
    # string: `git_c_target` strips the quoted segments and heredoc payloads first
    # and anchors command-initially, so a path that merely LIVES in a commit
    # message, a quoted argument or a heredoc body is no longer taken for the
    # checkout this command mutates (repair 776 — the whole-string `sed` made such
    # payload text the write TARGET and false-BLOCKED a session writing at home).
    CDIR=$(git_c_target "$CMD")
    # The ladder's name for the one case whose EXIT moves: the raw text carries a
    # `git -C` the classifier does not recognise, so the old hook aimed the write
    # at a checkout the command never mutates (a foreign claim there = exit 2)
    # where it belongs to cwd (exit 0). Two RECOGNISED mutations on one line still
    # give the first `-C` to both hooks, so that case cannot move an exit.
    if [ -n "${HOOK_SHADOW_EXEC:-}" ] && [ -z "$CDIR" ] \
       && printf '%s' "$CMD" | grep -qE 'git[[:space:]]+-C[[:space:]]+[^[:space:];&|]'; then
      echo "HOOK_SHADOW_INTENDED: payload-text-not-target" >&2
    fi
    if [ -n "$CDIR" ]; then
      case "$CDIR" in /*) TARGET="$CDIR" ;; *) TARGET="$CWD/$CDIR" ;; esac
    else
      TARGET="$CWD"
    fi
    [ -z "$TARGET" ] && exit 0
    ;;
  *) exit 0 ;;
esac

GITDIR=$(claim_dir "$TARGET"); [ -z "$GITDIR" ] && exit 0
case "$(claim_state "$GITDIR" "$SID")" in
  none|stale|mine) claim_take "$GITDIR" "$SID"; exit 0 ;;
  foreign-live)
    HOLDER=$(claim_holder "$GITDIR")
    _claim_log "$GITDIR" "collision mode=$CHECKOUT_CLAIM_MODE tool=$TOOL session=$SID holder=$HOLDER target=$TARGET"
    MSG="This checkout is owned by live session ${HOLDER}. Do NOT write here — use EnterWorktree and continue in your own worktree (dev-setup.md «Parallel sessions»)."
    if [ "$CHECKOUT_CLAIM_MODE" = "enforce" ]; then
      echo "BLOCKED — $MSG" >&2; exit 2
    fi
    printf '{"systemMessage": "⚠️ checkout-claim (advisory): %s"}\n' \
      "$(printf '%s' "$MSG" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"
    exit 0 ;;
esac
exit 0
