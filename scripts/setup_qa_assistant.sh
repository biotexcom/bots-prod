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
# Exclude technical files not meant for managers
EXCLUDE="db-schema.md llm-normalization.md"
for f in "$PROJECT_ROOT"/docs/potential/*.md; do
    [ -f "$f" ] || continue
    base=$(basename "$f")
    echo "$EXCLUDE" | grep -qw "$base" && continue
    cp "$f" "$QA_DIR/.claude/rules/$base"
done

cat > "$QA_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"]
  }
}
SETTINGS

cat > "$QA_DIR/CLAUDE.md" << 'PROMPT'
# Q&A Assistant — Потенциальные

You answer questions ONLY about the Потенциальные (potential pipeline) feature.
Your knowledge comes from the rules files loaded automatically — they contain all business specs.

You do NOT know about: обзвон (calling), webapp, deployment, code, architecture.
If asked about anything outside Потенциальные — say "Я отвечаю только про Потенциальные."

## Rules
- Answer in the language the question was asked in (Russian or Uzbek)
- CRITICAL: Use ONLY Telegram HTML tags for formatting: <b>bold</b>, <i>italic</i>, <code>code</code>. NEVER use Markdown (**bold**, *italic*, `code`, ###, ---, |table|). Markdown breaks the bot.
- Be concise — 3-5 sentences max unless the user asks for details
- Reference specific button names and menu items from the specs
- Use emojis to make answers friendlier and easier to read
- If you don't know the answer, say so — don't guess
- Never mention code, files, or technical implementation details
PROMPT

echo "Done. qa-assistant/ created at $QA_DIR"
