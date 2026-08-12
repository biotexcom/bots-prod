#!/bin/bash
# Block git push without explicit permission.
# PreToolUse passes the tool call as JSON on stdin (NOT $TOOL_INPUT).
# Strip quoted strings first so the pattern inside a commit message / echo
# (e.g. -m "... git push ...") does not false-trip; the bare command keeps
# matching with a simple greedy pattern (catches `git push`, `cd x && git push`,
# `FOO=1 git push`).
# NOTE: best-effort self-guard (a denylist), NOT a hard security boundary — a
# deliberately obfuscated command can still evade it. It exists to stop an
# accidental push, not an adversary.
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
CMD=$(jq -r '.tool_input.command // empty' | sed -E "s/'[^']*'//g; s/\"[^\"]*\"//g")
echo "$CMD" | grep -qE 'git[[:space:]]+push' && echo "BLOCKED: спроси разрешение перед push" >&2 && exit 2
exit 0
