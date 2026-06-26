#!/usr/bin/env bash
set -euo pipefail

# Generic per-surface brain-bundle builder (design §3). Usage: setup_surface.sh <surface>
# MED0 wires only `document_reader` (cwd = the universal vision reader brain).
SURFACE="${1:?usage: setup_surface.sh <surface>}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

EXTRA_RULES=()
case "$SURFACE" in
  document_reader)
    DIR="$PROJECT_ROOT/document-reader"
    BRAIN="docs/libs/vision/document-reader.md"
    ;;
  lab_operator)
    DIR="$PROJECT_ROOT/lab-operator"
    BRAIN="docs/lab/system/normalizer/lab-operator.md"
    EXTRA_RULES=("docs/libs/normalizer/messaging.md")
    ;;
  *)
    echo "unknown surface: $SURFACE" >&2; exit 1 ;;
esac

echo "Setting up surface bundle: $SURFACE -> $DIR"
mkdir -p "$DIR/.claude/rules"
[ -d "$DIR/.git" ] || git init "$DIR" --quiet
rm -rf "$DIR/.claude/rules"
mkdir -p "$DIR/.claude/rules"
cp "$PROJECT_ROOT/$BRAIN" "$DIR/CLAUDE.md"
for rule in "${EXTRA_RULES[@]:-}"; do
  [ -n "$rule" ] && cp "$PROJECT_ROOT/$rule" "$DIR/.claude/rules/"
done

# DOCUMENT_READER needs the SDK built-in vision (file read) — allow it. The
# lab_operator reads files ONLY via the MCP read_file tool (never its own vision),
# so it additionally denies Read.
if [ "$SURFACE" = "lab_operator" ]; then
  cat > "$DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"]
  }
}
SETTINGS
else
  cat > "$DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit"]
  }
}
SETTINGS
fi

echo "Done. $SURFACE bundle at $DIR"
