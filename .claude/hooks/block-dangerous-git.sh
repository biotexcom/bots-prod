#!/bin/bash
# Block dangerous git commands: reset --hard, clean -f, checkout .
# PreToolUse passes the tool call as JSON on stdin (NOT $TOOL_INPUT) — read .tool_input.command.
CMD=$(jq -r '.tool_input.command // empty')
echo "$CMD" | grep -qE 'git[[:space:]]+(reset[[:space:]]+--hard|clean[[:space:]]+-f|checkout[[:space:]]+\.)' && echo "BLOCKED: опасная git команда" >&2 && exit 2
exit 0
