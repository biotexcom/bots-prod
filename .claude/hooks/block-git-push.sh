#!/bin/bash
# Block git push without explicit permission.
# PreToolUse passes the tool call as JSON on stdin (NOT $TOOL_INPUT) — read .tool_input.command.
CMD=$(jq -r '.tool_input.command // empty')
echo "$CMD" | grep -qE 'git[[:space:]]+push' && echo "BLOCKED: спроси разрешение перед push" >&2 && exit 2
exit 0
