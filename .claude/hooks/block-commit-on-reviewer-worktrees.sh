#!/bin/bash
# Block `git commit` while a REVIEWER worktree copy (.claude/worktrees/agent-*)
# is still on disk. A leftover copy is a full second checkout of the repo:
# repo-walking tools (grep -rn, dry scans) read its files, and it holds edits
# a mutating reviewer made there (retro 2026-07-18 proposal 1). Named
# aux-session worktrees (claude --worktree <name>) are NOT matched — only the
# agent-* pattern the reviewer fan-out produces.
# Never auto-delete: a copy may hold unharvested reviewer work (the §9
# never-silent-delete principle) — the gate tells the session to sweep it.
INPUT=$(cat)
# Strip quoted segments first so "git commit" inside a message/echo payload
# does not false-trip (the require-selfverify.sh lesson, retro proposal 7).
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty' | sed -E "s/'[^']*'//g; s/\"[^\"]*\"//g")
printf '%s' "$CMD" | grep -qE 'git[[:space:]]+commit' || exit 0
ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) || exit 0
LEFTOVER=$(git -C "$ROOT" worktree list --porcelain 2>/dev/null | grep -E '^worktree .*/\.claude/worktrees/agent-' | sed 's/^worktree //')
[ -z "$LEFTOVER" ] && exit 0
{
  echo "BLOCKED — reviewer worktree copies still on disk:"
  echo "$LEFTOVER"
  echo "Harvest their findings first, then: git worktree remove --force <path> && git worktree prune — and re-run the same commit. (Not auto-deleted: a copy may hold unharvested reviewer edits.)"
} >&2
exit 2
