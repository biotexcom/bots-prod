#!/bin/bash
echo "MANDATORY before responding:"
echo ""
echo "1. GLOBAL SKILLS (Read SKILL.md if relevant to this task):"
seen=""
for dir in ~/.claude/skills/*/ ~/.agents/skills/*/; do
    [ -f "$dir/SKILL.md" ] || continue
    name=$(basename "$dir")
    echo "$seen" | grep -q "$name" && continue
    seen="$seen $name"
    desc=$(grep "^description:" "$dir/SKILL.md" | head -1 | sed 's/^description: *//')
    real_path=$(readlink -f "$dir/SKILL.md")
    echo "   - $name: $desc"
    echo "     Path: $real_path"
done
echo ""
echo "2. CONTEXT7: For aiogram, Pydantic, Supabase, Dishka — use context7-plugin:docs"
echo "   for current API docs. Do NOT rely on training knowledge for library APIs."
exit 0
