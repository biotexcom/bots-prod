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

# Copy the manager specs into .claude/rules/ — auto-loaded at session start.
# The glob is NON-RECURSIVE, so anything under docs/potential/system/** (e.g.
# db-schema, logging-events, the LLM-normalizer prompt) stays invisible to the
# assistant — no name blacklist needed.
for f in "$PROJECT_ROOT"/docs/potential/*.md; do
    [ -f "$f" ] || continue
    cp "$f" "$QA_DIR/.claude/rules/$(basename "$f")"
done

# CLAUDE.md is the assistant's system prompt — the qa feature's brain, not a
# manager spec. It lives under docs/qa/system/, which the NON-RECURSIVE glob
# never reaches, so it is never copied as a rule. (Same placement as the
# potential-normalizer prompt under docs/potential/system/normalizer/.)
cp "$PROJECT_ROOT/docs/qa/system/assistant-claude.md" "$QA_DIR/CLAUDE.md"

cat > "$QA_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"]
  }
}
SETTINGS

echo "Done. qa-assistant/ specs refreshed at $QA_DIR"
