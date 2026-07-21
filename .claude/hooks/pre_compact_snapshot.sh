#!/usr/bin/env bash
# PreCompact hook — runs right BEFORE Claude Code compacts the conversation.
# Saves a full snapshot of the pre-compaction transcript so the post-compaction
# session can recover nuance (failed approaches, mid-flight decisions) on demand.
# Snapshots live in docs/compact-snapshots/ (gitignored — they carry secrets and
# PII, design D28) and are pruned PER SESSION so parallel sessions never evict
# each other's history.
set -euo pipefail

input=$(cat)
transcript=$(jq -r '.transcript_path // empty' <<<"$input")
session=$(jq -r '.session_id // "unknown"' <<<"$input")
trigger=$(jq -r '.trigger // "auto"' <<<"$input")

[ -n "$transcript" ] && [ -f "$transcript" ] || exit 0

dir="${CLAUDE_PROJECT_DIR:-$(pwd)}/docs/compact-snapshots"
mkdir -p "$dir"
ts=$(date +%Y%m%d-%H%M%S)
snap="$dir/${session}-${ts}-${trigger}.jsonl"
cp "$transcript" "$snap"

# Pointer the SessionStart(compact) hook reads to find the latest snapshot.
printf '%s' "$snap" > "$dir/latest-${session}.path"

# Retention: keep the 3 newest snapshots OF THIS SESSION, drop the rest.
ls -1t "$dir/${session}-"*.jsonl 2>/dev/null | tail -n +4 | xargs -r rm --

exit 0
