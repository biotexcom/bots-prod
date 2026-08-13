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
# Only the refusal TEXT grew: it now names the way out, because a bare "ask
# first" leaves a worktree session holding accepted work with no route at all —
# and that route is not a push (dev-setup.md: a worktree branch lands by leaving
# the worktree and merging locally, fast-forward preferred).
# The `&&` chain became an `if` for ONE reason: the gated tag line below returns 1
# whenever HOOK_SHADOW_EXEC is unset, and inside the old chain that would swallow
# `exit 2` and let the push through. Same match, same exit codes.
if echo "$CMD" | grep -qE 'git[[:space:]]+push'; then
  # local-dot-remote (repair 1000, DECLARED in shadow.json): a push naming
  # `.` as its remote reaches no remote at all — a purely LOCAL ref update
  # inside this one repository (the worktree merge route named below), not
  # a real push. Fail-closed: split the command on shell separators and
  # require EVERY span that mentions a push to match the dot-remote shape
  # EXACTLY — anchored start-to-end, remote is a bare `.`, and any refspec
  # after it may hold only safe token characters. A named remote, a URL, a
  # bare push with no remote at all, a span carrying `$(`, backticks, `<(`
  # or any other character outside the safe set, or any span this cannot
  # parse this way keeps the refusal — one non-dot span kills the allowance
  # for the whole command. The anchor is load-bearing: an unanchored
  # PREFIX match would let `git push . $(git push origin master)` through,
  # since bash evaluates the embedded command substitution — a real
  # git push — before the outer `git push .` ever runs, no matter what the
  # hook decides.
  all_dot_remote=1
  while IFS= read -r span; do
    [ -n "$span" ] || continue
    echo "$span" | grep -qE 'git[[:space:]]+push' || continue
    echo "$span" | grep -qE '^[[:space:]]*git[[:space:]]+push[[:space:]]+\.([[:space:]]+[A-Za-z0-9:/_.+-]+)?[[:space:]]*$' \
      || { all_dot_remote=0; break; }
  done < <(printf '%s\n' "$CMD" | tr ';&|' '\n\n\n')
  if [ "$all_dot_remote" = "1" ]; then
    [ -n "${HOOK_SHADOW_EXEC:-}" ] && echo "HOOK_SHADOW_INTENDED: local-dot-remote" >&2
    exit 0
  fi
  # UNDECLARED tag (no `expected_divergences` entry in shadow.json): the added
  # wording moves no exit code, so an exit-code change on this branch must stay
  # killable instead of being excused by this tag.
  [ -n "${HOOK_SHADOW_EXEC:-}" ] && echo "HOOK_SHADOW_INTENDED: push-refusal-route" >&2
  {
    echo "BLOCKED: спроси разрешение перед push"
    echo "Landing accepted work from a worktree needs NO push — the route out is:"
    echo "  1. ExitWorktree(action=keep) — leave the worktree, keep its branch"
    echo "  2. from the MAIN checkout: git merge --ff-only <branch>"
    echo "Publishing to a remote is the only case that needs the owner's ask."
  } >&2
  exit 2
fi
exit 0
