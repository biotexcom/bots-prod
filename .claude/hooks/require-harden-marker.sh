#!/bin/bash
# PreToolUse(Edit|Write) gate — block file edits into .claude/{skills,commands,rules,hooks}/
# unless the harden-skill work marker exists. The repair pipeline (harden-skill §0) creates
# others/harden/marker.md (target · date · docs-fetch source); repairs outside the pipeline
# therefore cannot happen SILENTLY — hand-crafting the marker is possible but leaves a
# greppable artifact for the weekly retro (accountability, not truth-verification).
# Exceptions coded here, not in settings: .claude/worktrees/ (aux checkouts),
# .claude/skills/dry/ (owner-granted autonomous edit rights).
# Known limit: gates the Edit/Write TOOLS only — a bash redirect bypasses it; that class is
# deliberate circumvention, owned by the retro loop, not this gate.
INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
[ -z "$FILE" ] && exit 0
printf '%s' "$FILE" | grep -qE '/\.claude/(skills|commands|rules|hooks)/' || exit 0
printf '%s' "$FILE" | grep -qE '/\.claude/worktrees/' && exit 0
printf '%s' "$FILE" | grep -qE '/\.claude/skills/dry/' && exit 0
ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) || exit 0
MARKER="$ROOT/others/harden/marker.md"
if [ -f "$MARKER" ] && grep -q '^docs-fetch:' "$MARKER"; then exit 0; fi
{
  echo "BLOCKED — edit into .claude/{skills,commands,rules,hooks} without the harden pipeline."
  echo "Invoke the harden-skill skill: its §0 fetches current official docs and writes"
  echo "others/harden/marker.md (target: <path> · date: <today> · docs-fetch: <source url>)."
  echo "Owner-authorized restructure: create the marker manually, citing the authorization."
} >&2
exit 2
