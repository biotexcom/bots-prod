#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
NORM_DIR="$PROJECT_ROOT/potential-normalizer"

echo "Setting up potential-normalizer project (refreshing specs)..."
mkdir -p "$NORM_DIR/.claude"

# Idempotent: init only when absent so re-runs (every deploy build) are safe.
[ -d "$NORM_DIR/.git" ] || git init "$NORM_DIR" --quiet

# Always rebuild rules from the CURRENT specs: wipe first so the copy
# overwrites stale files AND drops specs that were removed upstream.
rm -rf "$NORM_DIR/.claude/rules"
mkdir -p "$NORM_DIR/.claude/rules"

cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-claude.md" "$NORM_DIR/CLAUDE.md"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-formatting.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-glossary.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-examples.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-actions.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/reason-quality.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/pipeline-knowledge.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/treatment.md" "$NORM_DIR/.claude/rules/"

cat > "$NORM_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"]
  }
}
SETTINGS

echo "Done. potential-normalizer/ specs refreshed at $NORM_DIR"
