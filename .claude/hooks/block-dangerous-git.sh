#!/bin/bash
# Block dangerous git commands: reset --hard, clean -f, checkout .
# PreToolUse passes the tool call as JSON on stdin (NOT $TOOL_INPUT).
# Strip quoted strings first so the pattern inside a commit message / echo does
# not false-trip; the bare command keeps matching with a simple greedy pattern.
# NOTE: best-effort self-guard (a denylist), NOT a hard security boundary — a
# deliberately obfuscated command can still evade it.
CMD=$(jq -r '.tool_input.command // empty' | sed -E "s/'[^']*'//g; s/\"[^\"]*\"//g")
echo "$CMD" | grep -qE 'git[[:space:]]+(reset[[:space:]]+--hard|clean[[:space:]]+-f|checkout[[:space:]]+\.)' \
  && echo "BLOCKED: опасная git команда" >&2 && exit 2
exit 0
