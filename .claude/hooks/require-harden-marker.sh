#!/bin/bash
# PreToolUse(Edit|Write) gate — block file edits into .claude/{skills,commands,rules,hooks}/
# unless the harden-skill work marker exists. The repair pipeline (harden-skill §0) creates
# others/harden/marker.md (target · date · docs-fetch source); repairs outside the pipeline
# therefore cannot happen SILENTLY — hand-crafting the marker is possible but leaves a
# greppable artifact for the weekly retro (accountability, not truth-verification).
# Exceptions coded here, not in settings: .claude/skills/dry/ (owner-granted autonomous
# edit rights), ai/surfaces/** (the LLM-surface brains — CLAUDE.md + nested .claude/rules
# — synced via the harden brain-template (dev cycle knowledge-sync gate), not governed
# project rules; owner-authorized 2026-07-20).
# REMOVED 2026-07-21 (selfheal f1, design D29-C1): the .claude/worktrees/ exemption. A
# worktree session is mechanically indistinguishable from any other session, so the
# carve-out let every gated path be edited from a worktree with no marker. A worktree
# session repairing a gated path now runs the same pipeline (mkdir -p others/harden works
# in worktrees).
# Known limits: gates the Edit/Write TOOLS only — a bash redirect bypasses it (deliberate
# circumvention, owned by the retro loop); memory files under ~/.claude are OUTSIDE the repo
# and cannot be gated here — their repairs rely on marker discipline alone (audit F5).
command -v jq >/dev/null 2>&1 \
  || { echo "BLOCKED - harden gate: jq unavailable (fail-closed)" >&2; exit 2; }
INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty') \
  || { echo "BLOCKED - harden gate: cannot parse hook input (fail-closed)" >&2; exit 2; }
[ -z "$FILE" ] && exit 0
printf '%s' "$FILE" | grep -qE '(^|/)\.claude/(skills|commands|rules|hooks)/|(^|/)CLAUDE\.md$|(^|/)\.claude/settings(\.local)?\.json$' || exit 0
printf '%s' "$FILE" | grep -qE '(^|/)\.claude/skills/dry/' && exit 0
printf '%s' "$FILE" | grep -qE '(^|/)ai/surfaces/' && exit 0
ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) \
  || { echo "BLOCKED - harden gate: not a git repo (fail-closed)" >&2; exit 2; }
MARKER="$ROOT/others/harden/marker.md"
if [ -f "$MARKER" ] && grep -q '^docs-fetch:' "$MARKER"; then exit 0; fi
{
  echo "BLOCKED — edit into .claude/{skills,commands,rules,hooks} without the harden pipeline."
  echo "Invoke the harden-skill skill: its §0 fetches current official docs and writes"
  echo "others/harden/marker.md (target: <path> · date: <today> · docs-fetch: <source url>)."
  echo "Owner-authorized restructure: create the marker manually, citing the authorization."
} >&2
exit 2
