#!/bin/bash
# PreToolUse(Bash) gate — a commit that stages .claude/skills/harden-skill/** files requires
# the self-check stamp others/harden/selfcheck-pass (written by the battery's close step in
# self-check.md). Accountability bar, same class as the ledger: skipping the repairman's own
# battery cannot be SILENT — hand-faking the stamp is a conscious act with a trail.
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty' | sed -E "s/'[^']*'//g; s/\"[^\"]*\"//g")
printf '%s' "$CMD" | grep -qE 'git[[:space:]]+commit' || exit 0
ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) || exit 0
git -C "$ROOT" diff --cached --name-only 2>/dev/null | grep -q '^\.claude/skills/harden-skill/' || exit 0
[ -f "$ROOT/others/harden/selfcheck-pass" ] && exit 0
{
  echo "BLOCKED — commit stages harden-skill files without a self-check run."
  echo "Run the battery in .claude/skills/harden-skill/self-check.md; when ALL sections are"
  echo "green its close step writes others/harden/selfcheck-pass. Then re-run the same commit."
} >&2
exit 2
