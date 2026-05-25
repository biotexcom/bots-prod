#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
NORM_DIR="$PROJECT_ROOT/potential-normalizer"

if [ -d "$NORM_DIR" ]; then
    echo "potential-normalizer/ already exists at $NORM_DIR"
    exit 0
fi

echo "Creating potential-normalizer project..."
mkdir -p "$NORM_DIR/.claude/rules"

git init "$NORM_DIR" --quiet

cp "$PROJECT_ROOT/docs/potential/potential-normalizer-claude.md" "$NORM_DIR/CLAUDE.md"
cp "$PROJECT_ROOT/docs/potential/potential-normalizer-formatting.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/potential-normalizer-glossary.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/potential-normalizer-examples.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/potential-normalizer-tracks.md" "$NORM_DIR/.claude/rules/"

cat > "$NORM_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"]
  }
}
SETTINGS

echo "Done. potential-normalizer/ created at $NORM_DIR"
