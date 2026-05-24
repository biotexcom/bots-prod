#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
QA_DIR="$PROJECT_ROOT/qa-assistant"

if [ -d "$QA_DIR" ]; then
    echo "qa-assistant/ already exists at $QA_DIR"
    exit 0
fi

echo "Creating qa-assistant project..."
mkdir -p "$QA_DIR/.claude/rules"

# Own git repo so Claude Code reads THIS CLAUDE.md, not the parent's
git init "$QA_DIR" --quiet

# Copy specs into .claude/rules/ — auto-loaded at session start
# Exclude technical files and qa-claude.md (goes to CLAUDE.md separately)
EXCLUDE="db-schema.md llm-normalization.md qa-claude.md"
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

echo "Done. qa-assistant/ created at $QA_DIR"
