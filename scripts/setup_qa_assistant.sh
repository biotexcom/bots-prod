#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
QA_DIR="$PROJECT_ROOT/qa-assistant"

# Projects whose flat manager specs ship as Claude Code Skills (progressive
# disclosure: only the skill DESCRIPTIONS load at session start; a spec body
# loads only when its topic is asked). Add a project here once its flat specs
# carry skill frontmatter — one word, zero other edits.
SKILL_PROJECTS=(call)

echo "Setting up qa-assistant project (refreshing specs)..."
mkdir -p "$QA_DIR/.claude"

# Own git repo so Claude Code reads THIS CLAUDE.md, not the parent's.
# Idempotent: init only when absent so re-runs (every deploy build) are safe.
[ -d "$QA_DIR/.git" ] || git init "$QA_DIR" --quiet

# --- Rules: potential stays on the legacy eager-load mechanism (a byte-for-byte
# copy of docs/potential/*.md, auto-loaded at session start). Migrates to Skills
# in a later phase. Wipe first so removed upstream specs drop out. The glob is
# NON-RECURSIVE, so docs/potential/system/** never reaches the assistant. ---
rm -rf "$QA_DIR/.claude/rules"
mkdir -p "$QA_DIR/.claude/rules"
for f in "$PROJECT_ROOT"/docs/potential/*.md; do
    [ -f "$f" ] || continue
    cp "$f" "$QA_DIR/.claude/rules/$(basename "$f")"
done

# --- Skills: each flat manager spec of every SKILL_PROJECTS project becomes a
# self-contained <proj>-<basename>/SKILL.md (folder prefix avoids cross-project
# name collisions). The NON-RECURSIVE glob never reaches docs/<proj>/system/**,
# so technical twins stay invisible. Wipe+rebuild keeps the run idempotent. ---
rm -rf "$QA_DIR/.claude/skills"
mkdir -p "$QA_DIR/.claude/skills"

# specs-index: a table-of-contents skill the assistant consults FIRST to find
# which topic skill to open. Auto-assembled from each spec's name + H1 title.
INDEX_DIR="$QA_DIR/.claude/skills/specs-index"
mkdir -p "$INDEX_DIR"
{
    echo "---"
    echo "name: specs-index"
    echo "description: Start here for any обзвон question. This is the table of contents of all обзвон topics — read it first to find which topic skill to open, then open that skill by name."
    echo "---"
    echo
    echo "# Обзвон — topic index"
    echo
    echo "Find the topic below, then open its skill by name and answer strictly from it."
    echo
} > "$INDEX_DIR/SKILL.md"

skill_count=0
for proj in "${SKILL_PROJECTS[@]}"; do
    for f in "$PROJECT_ROOT"/docs/"$proj"/*.md; do
        [ -f "$f" ] || continue
        base="$(basename "$f" .md)"
        skill="$proj-$base"
        skill_dir="$QA_DIR/.claude/skills/$skill"
        mkdir -p "$skill_dir"
        cp "$f" "$skill_dir/SKILL.md"
        title="$(grep -m1 '^# ' "$f" | sed 's/^# //')"
        echo "- **$skill** — $title" >> "$INDEX_DIR/SKILL.md"
        skill_count=$((skill_count + 1))
    done
done

# Fail loud, not silent: a deploy checkout that lost docs/<proj>/*.md would
# otherwise exit 0 and ship an assistant with an empty specs-index (a mute Q&A
# surface) while CI stays green. Zero skills is always a build error.
if [ "$skill_count" -eq 0 ]; then
    echo "ERROR: no manager specs found for SKILL_PROJECTS=(${SKILL_PROJECTS[*]}) — refusing to ship an empty assistant." >&2
    exit 1
fi

# CLAUDE.md is the assistant's system prompt — the qa feature's brain, not a
# manager spec. It lives under docs/qa/system/, which the NON-RECURSIVE rules
# glob never reaches, so it is never copied as a rule.
cp "$PROJECT_ROOT/docs/qa/system/assistant-claude.md" "$QA_DIR/CLAUDE.md"

# Read-only Q&A sandbox: deny everything that reads or mutates the filesystem,
# allow only the Skill tool (the assistant invokes a topic skill to load its
# body; the Skill tool loads content directly, so Read can stay denied).
cat > "$QA_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"],
    "allow": ["Skill"]
  }
}
SETTINGS

echo "Done. qa-assistant/ specs refreshed at $QA_DIR"
