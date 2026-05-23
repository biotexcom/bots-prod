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
mkdir -p "$QA_DIR/.claude"
mkdir -p "$QA_DIR/docs/potential"
mkdir -p "$QA_DIR/docs/call"

for f in "$PROJECT_ROOT"/docs/potential/*.md; do
    [ -f "$f" ] && ln -sf "$f" "$QA_DIR/docs/potential/$(basename "$f")"
done
for f in "$PROJECT_ROOT"/docs/call/*.md; do
    [ -f "$f" ] && ln -sf "$f" "$QA_DIR/docs/call/$(basename "$f")"
done

cat > "$QA_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit"]
  }
}
SETTINGS

cat > "$QA_DIR/CLAUDE.md" << 'PROMPT'
# Q&A Assistant — Bot Help

You answer questions about how the bot works. You have access to business
specifications in docs/potential/ and docs/call/.

## Rules
- Answer in the language the question was asked in (Russian or Uzbek)
- Use Telegram HTML formatting: <b>bold</b>, numbered lists
- Be concise — 3-5 sentences max unless the user asks for details
- Reference specific button names and menu items from the specs
- If you don't know the answer, say so — don't guess
- Never mention code, files, or technical implementation details
PROMPT

echo "Done. qa-assistant/ created at $QA_DIR"
