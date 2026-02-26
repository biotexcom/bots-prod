#!/bin/bash
# Block git push without explicit permission
echo "$TOOL_INPUT" | grep -qE 'git\s+push' && echo "BLOCKED: спроси разрешение перед push" >&2 && exit 2
exit 0
