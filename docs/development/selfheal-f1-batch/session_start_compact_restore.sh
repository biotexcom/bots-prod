#!/usr/bin/env bash
# SessionStart hook (source=compact) — runs right AFTER compaction.
# Injects a briefing into the fresh context: where the full pre-compaction
# snapshot lives + a reminder to re-anchor on the dev-cycle artifacts.
# POINTER ONLY — never the transcript's content (design D27.3).
set -euo pipefail

input=$(cat)
source_kind=$(jq -r '.source // empty' <<<"$input")
[ "$source_kind" = "compact" ] || exit 0

session=$(jq -r '.session_id // "unknown"' <<<"$input")
dir="${CLAUDE_PROJECT_DIR:-$(pwd)}/docs/compact-snapshots"
pathfile="$dir/latest-${session}.path"
[ -f "$pathfile" ] || exit 0
snap=$(cat "$pathfile")
[ -f "$snap" ] || exit 0

ctx="Context was just compacted; the summary above may have lost nuance. \
Full pre-compaction transcript snapshot: ${snap} — if you are unsure about \
failed approaches, mid-flight decisions, or plan amendments, selectively \
grep/Read that file (NEVER read it whole — it is large). \
If inside a dev-cycle stage: re-open the phase hand-off in \
docs/development/handoff/ and the plan's step ledger before continuing work."

jq -n --arg ctx "$ctx" \
  '{hookSpecificOutput:{hookEventName:"SessionStart", additionalContext:$ctx}}'
