#!/bin/bash
# Block `git commit` while a REVIEWER worktree copy (.claude/worktrees/agent-*)
# is still on disk. A leftover copy is a full second checkout of the repo:
# repo-walking tools (grep -rn, dry scans) read its files, and it holds edits
# a mutating reviewer made there (retro 2026-07-18 proposal 1). Named
# aux-session worktrees (claude --worktree <name>) are NOT matched — only the
# agent-* pattern the reviewer fan-out produces.
# Never auto-delete: a copy may hold unharvested reviewer work (the §9
# never-silent-delete principle) — the gate tells the session to sweep it.
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
INPUT=$(cat)
. "$(dirname "$0")/lib-git-classify.sh"
is_git_commit "$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')" || exit 0
ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) || exit 0
# LOCKED agent-* worktrees are LIVE reviewer runs (possibly another session's fan-out) — a
# commit must not be collateral-blocked by them (audit 2026-07-18, proven live). Leftovers
# are the UNLOCKED ones: agent finished, copy stayed.
LEFTOVER=$(git -C "$ROOT" worktree list --porcelain 2>/dev/null | awk '
  /^worktree /{wt=substr($0,10); locked=0}
  /^locked/{locked=1}
  /^$/{if (wt ~ /\/\.claude\/worktrees\/agent-/ && !locked) print wt; wt=""}
  END{if (wt != "" && wt ~ /\/\.claude\/worktrees\/agent-/ && !locked) print wt}')
[ -z "$LEFTOVER" ] && exit 0
{
  echo "BLOCKED — reviewer worktree copies still on disk:"
  echo "$LEFTOVER"
  echo "Harvest their findings first, then: git worktree remove --force <path> && git worktree prune — and re-run the same commit. (Not auto-deleted: a copy may hold unharvested reviewer edits.)"
} >&2
exit 2
