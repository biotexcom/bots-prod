#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
QA_DIR="$PROJECT_ROOT/qa-assistant"

echo "Setting up qa-assistant project (refreshing specs)..."
mkdir -p "$QA_DIR/.claude"

# Own git repo so Claude Code reads THIS CLAUDE.md, not the parent's.
# Idempotent: init only when absent so re-runs (every deploy build) are safe.
[ -d "$QA_DIR/.git" ] || git init "$QA_DIR" --quiet

# Always rebuild rules from the CURRENT specs: wipe first so the copy
# overwrites stale files AND drops specs that were removed upstream.
rm -rf "$QA_DIR/.claude/rules"
mkdir -p "$QA_DIR/.claude/rules"

# Copy specs into .claude/rules/ — auto-loaded at session start
# Exclude technical files and qa-claude.md (goes to CLAUDE.md separately).
# logging-events.md is a technical log registry — the QA assistant must never
# surface log/event/DB details, so it stays out of its knowledge base.
EXCLUDE="db-schema.md qa-claude.md logging-events.md"
for f in "$PROJECT_ROOT"/docs/potential/*.md; do
    [ -f "$f" ] || continue
    base=$(basename "$f")
    echo "$EXCLUDE" | grep -qw "$base" && continue
    cp "$f" "$QA_DIR/.claude/rules/$base"
done

# Copy CLAUDE.md from tracked source
cp "$PROJECT_ROOT/docs/potential/qa-claude.md" "$QA_DIR/CLAUDE.md"

cat > "$QA_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"]
  }
}
SETTINGS

echo "Done. qa-assistant/ specs refreshed at $QA_DIR"
