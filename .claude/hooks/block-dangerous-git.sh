#!/bin/bash
# Block dangerous git commands: reset --hard, clean -f, checkout .
echo "$TOOL_INPUT" | grep -qE 'git\s+(reset\s+--hard|clean\s+-f|checkout\s+\.)' && echo "BLOCKED: опасная git команда" >&2 && exit 2
exit 0
