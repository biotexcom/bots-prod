#!/bin/bash
# Dev-cycle ledger gate. Each dev-* stage (design/execute/post-work) writes its per-step
# ledger to `docs/development/ledger.md` (heading `## Step ledger`) and stages it in the stage's
# finish commit; this blocks that commit until the ledger is complete (no `- [ ]` left).
# Extra check (retro P5, owner-authorized 2026-07-04): a commit that DELETES plan/hand-off docs
# must carry `citation-sweep` evidence in the staged ledger — dev-post-work §9 greps every doomed
# filename repo-wide and repoints hits BEFORE deleting; without recorded evidence the sweep is
# presumed skipped. Then delegate to the generic pre-tested commit-ledger-gate.sh.
# Fail-closed (repair-31 law, repair-48 pattern, widened by repair 379): a jq OR git
# tooling failure BLOCKS. A git that answers `rev-parse` but fails on `diff`/`show`
# used to hand every check an EMPTY staged list, so the gate passed the commit it
# exists to stop — each read below now carries its own fail-closed guard.
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
command -v jq >/dev/null 2>&1 \
  || { echo "BLOCKED - ledger gate: jq unavailable (fail-closed)" >&2; exit 2; }
command -v git >/dev/null 2>&1 \
  || { echo "BLOCKED - ledger gate: git unavailable (fail-closed)" >&2; exit 2; }
INPUT=$(cat)
. "$(dirname "$0")/lib-git-classify.sh"
declare -F is_git_commit >/dev/null \
  || { echo "BLOCKED - ledger gate: lib-git-classify.sh missing/broken (fail-closed, repair 48)" >&2; exit 2; }
# --- effective commit message (repair 1001) ----------------------------------
# The brain-sync branch below used to grep the COMMAND LINE for its token, so
# `git commit -F <file>` — the documented long-message form — was refused
# however correct the message was (live 2026-08-06, lab-dob-cross-check: three
# refusals before the message was re-typed inline). These helpers rebuild the
# message git will actually use, from -F/--file and -m/--message, and the token
# is looked for in THAT. A message that cannot be read is fail-closed, with its
# own wording, never a silent pass.
_LEDGER_TOKS=()

_ledger_tokenize() { # <raw command> -> _LEDGER_TOKS; every shell operator -> ';'
  # The shell's own quoting rules, one left-to-right scan (the lib-git-classify
  # pattern) — but KEEPING the quoted text, because the -m value and the -F path
  # are exactly what a stripping scan throws away.
  local raw=$1 c tok='' has=0 i=0
  local n=${#raw}
  _LEDGER_TOKS=()
  while ((i < n)); do
    c=${raw:i:1}
    case $c in
      "'")  has=1; i=$((i + 1))
            while ((i < n)) && [[ ${raw:i:1} != "'" ]]; do tok+=${raw:i:1}; i=$((i + 1)); done
            i=$((i + 1)) ;;
      '"')  has=1; i=$((i + 1))
            while ((i < n)) && [[ ${raw:i:1} != '"' ]]; do
              if [[ ${raw:i:1} == '\' ]] && ((i + 1 < n)); then
                case ${raw:i+1:1} in '"' | '\' | '$' | '`') i=$((i + 1)) ;; esac
              fi
              tok+=${raw:i:1}; i=$((i + 1))
            done
            i=$((i + 1)) ;;
      '\')  i=$((i + 1)); if ((i < n)); then has=1; tok+=${raw:i:1}; i=$((i + 1)); fi ;;
      ' ' | $'\t')
            ((has)) && { _LEDGER_TOKS+=("$tok"); tok=''; has=0; }
            i=$((i + 1)) ;;
      $'\n' | ';' | '&' | '|' | '<' | '>' | '(' | ')')   # a newline ends a command too
            ((has)) && { _LEDGER_TOKS+=("$tok"); tok=''; has=0; }
            _LEDGER_TOKS+=(';')
            i=$((i + 1)) ;;
      *)    has=1; tok+=$c; i=$((i + 1)) ;;
    esac
  done
  ((has)) && _LEDGER_TOKS+=("$tok")
  return 0
}

_ledger_commit_message() { # <raw command> <cwd> -> the message; exit 1 + the path tried
  # On failure the ONLY thing printed is the path that could not be read, so the
  # caller reads it back out of the same capture (a subshell cannot hand a
  # variable back).
  local raw=$1 cwd=$2 msg='' t path full body cmdpos=1 i j n
  _ledger_tokenize "$raw"
  n=${#_LEDGER_TOKS[@]}
  i=0
  while ((i < n)); do
    t=${_LEDGER_TOKS[i]}
    if [ "$t" = ';' ]; then cmdpos=1; i=$((i + 1)); continue; fi
    # Only a token at COMMAND position starts an invocation, and EVERY
    # `git [-C dir] commit` on the line contributes: taking the first one alone
    # would let a heredoc body that merely CONTAINS such a line answer for the
    # commit that really runs.
    if ((cmdpos)) && [ "${t##*/}" = "git" ]; then
      j=$((i + 1))
      while ((j < n)); do                # git's own options, before the verb
        case ${_LEDGER_TOKS[j]} in
          -C | -c | --git-dir | --work-tree | --namespace) j=$((j + 2)) ;;
          -*) j=$((j + 1)) ;;
          *) break ;;
        esac
      done
      if ((j < n)) && [ "${_LEDGER_TOKS[j]}" = "commit" ]; then
        i=$((j + 1))
        while ((i < n)); do
          t=${_LEDGER_TOKS[i]}
          [ "$t" = ';' ] && break        # the next command's -m is not this message
          path=''
          case $t in
            -m | --message | -[!-]*m)    # `-m x`, and bundled short flags like `-am x`
              i=$((i + 1)); ((i < n)) && msg+="${_LEDGER_TOKS[i]}"$'\n' ;;
            --message=*) msg+="${t#--message=}"$'\n' ;;
            -m*)         msg+="${t#-m}"$'\n' ;;
            -F | --file | -[!-]*F)
              i=$((i + 1))
              if ((i < n)); then path=${_LEDGER_TOKS[i]}
              else printf '%s' "(no path after $t)"; return 1; fi ;;
            --file=*)    path=${t#--file=} ;;
            -F*)         path=${t#-F} ;;
          esac
          if [ -n "$path" ]; then
            case $path in
              /*) full=$path ;;
              *)  full="${cwd:-.}/$path" ;;   # git reads -F against the shell's cwd
            esac
            if [ ! -f "$full" ] || [ ! -r "$full" ]; then printf '%s' "$full"; return 1; fi
            body=$(cat -- "$full" 2>/dev/null) || { printf '%s' "$full"; return 1; }
            msg+="$body"$'\n'
          fi
          i=$((i + 1))
        done
        continue                          # sitting on the ';' or past the end
      fi
    fi
    cmdpos=0
    i=$((i + 1))
  done
  printf '%s' "$msg"
  return 0
}

CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty') \
  || { echo "BLOCKED - ledger gate: cannot parse hook input (fail-closed)" >&2; exit 2; }
if is_git_commit "$CMD"; then
  CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // "."') \
    || { echo "BLOCKED - ledger gate: cannot parse hook input cwd (fail-closed)" >&2; exit 2; }
  ROOT=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null) \
    || { echo "BLOCKED - ledger gate: not a git repo (fail-closed)" >&2; exit 2; }
  if [ -n "$ROOT" ]; then
    # One staged-file read, fail-closed, reused by every check below (repair 379):
    # a swallowed `git diff` failure used to look exactly like "nothing staged".
    STAGED=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null) \
      || { echo "BLOCKED - ledger gate: git diff failed (fail-closed)" >&2; exit 2; }
    DELETED_ALL=$(git -C "$ROOT" diff --cached --name-only --diff-filter=D 2>/dev/null) \
      || { echo "BLOCKED - ledger gate: git diff (deletions) failed (fail-closed)" >&2; exit 2; }
    DELETED=$(printf '%s\n' "$DELETED_ALL" \
              | grep -E '^docs/development/(plans|handoff)/.+\.md$' || true)
    if [ -n "$DELETED" ]; then
      LEDGER=$(git -C "$ROOT" show :docs/development/ledger.md 2>/dev/null || true)
      if ! printf '%s' "$LEDGER" | grep -qi 'citation-sweep'; then
        {
          echo "BLOCKED — this commit deletes plan/hand-off docs, but the staged ledger has no 'citation-sweep' evidence."
          echo "dev-post-work §9: grep each doomed filename across docs/ .claude/ ai/ apps/ libs/, repoint every hit,"
          echo "then record it in the Step 9 ledger line as 'citation-sweep: <files> → <hits repointed>'. Doomed docs:"
          echo "$DELETED"
        } >&2
        exit 2
      fi
    fi
    # NOT-DONE gate (owner-authorized 2026-07-05): every added/modified hand-off must carry the
    # honest '## NOT DONE / residual' section (dev-hand-off §Integrity). Deletions are exempt
    # (diff-filter=AM) — they are covered by the citation-sweep check above.
    CHANGED_ALL=$(git -C "$ROOT" diff --cached --name-only --diff-filter=AM 2>/dev/null) \
      || { echo "BLOCKED - ledger gate: git diff (added/modified) failed (fail-closed)" >&2; exit 2; }
    CHANGED=$(printf '%s\n' "$CHANGED_ALL" \
              | grep -E '^docs/development/handoff/.+\.md$' || true)
    while IFS= read -r F; do
      [ -n "$F" ] || continue
      if ! git -C "$ROOT" show ":$F" 2>/dev/null | grep -qE '^## NOT DONE / residual'; then
        {
          echo "BLOCKED — hand-off '$F' has no '## NOT DONE / residual' section."
          echo "dev-hand-off §Integrity: list what was NOT done / not verified, or 'none — honestly'."
          echo "Add the section, restage, recommit."
        } >&2
        exit 2
      fi
      # Self-review gate (selfheal f1, design D3): the stage closes with a fresh-eyes pass —
      # what did I miss · what did I do twice · what could be simpler · where did time leak.
      # The section must exist AND carry content (an empty heading is not a review).
      FILLED=$(git -C "$ROOT" show ":$F" 2>/dev/null \
               | awk '/^## Self-review/{f=1;next} /^## /{f=0} f' \
               | grep -c '[^[:space:]]')
      if [ "$FILLED" = "0" ]; then
        {
          echo "BLOCKED — hand-off '$F' has no non-empty '## Self-review' section."
          echo "dev-hand-off: run the D3 ruler §9 pass (what did I miss · what did I do twice ·"
          echo "what could be simpler · where did time leak) and record >=1 finding, or"
          echo "'clean pass — <what was checked>'. Add the section, restage, recommit."
        } >&2
        exit 2
      fi
    done <<< "$CHANGED"

    # Look-back gate (f2, D26): every ledger step line carries its per-step
    # self-check - "look-back: <what did I re-check / miss>" - inline or on an
    # indented continuation line. Steps without it block the commit. Scoped to
    # commits that actually STAGE the ledger (any dev stage close).
    if printf '%s\n' "$STAGED" | grep -qx 'docs/development/ledger.md'; then
      LEDGER=$(git -C "$ROOT" show :docs/development/ledger.md 2>/dev/null) \
        || { echo "BLOCKED - ledger gate: cannot read the staged ledger (fail-closed)" >&2; exit 2; }
      SEC=$(printf '%s\n' "$LEDGER" \
        | awk '/^## Step ledger/{f=1;next} f&&/^## /{f=0} f')
      # repair 50: per-step association - a duplicated look-back on one step
      # must not mask a missing one on another. Each "- [x|skip] Step" block
      # (up to the next step line) must contain its OWN look-back.
      MISSING_LB=$(printf '%s\n' "$SEC" | awk '
        /^- \[(x|skip)\] Step /{
          if (cur != "" && !seen) miss = miss cur "\n"
          cur = $0; seen = ($0 ~ /look-back:/); next }
        /look-back:/{ seen = 1 }
        END{ if (cur != "" && !seen) miss = miss cur "\n"; printf "%s", miss }')
      if [ -n "$MISSING_LB" ]; then
        { echo "BLOCKED - ledger steps missing their OWN look-back line:"
          printf '%s' "$MISSING_LB"
          echo "Each step adds:"
          echo "  look-back: <did I call everything - what did I miss>"; } >&2
        exit 2
      fi
    fi

    # Brain-sync trigger (f2, repair 26): a commit that stages a prod-brain
    # file must declare its sync in the message - mechanical, not recall.
    BRAIN=$(printf '%s\n' "$STAGED" \
      | grep -E '^ai/surfaces/.+/(CLAUDE\.md|\.claude/rules/.+)$' || true)
    if [ -n "$BRAIN" ]; then
      CMD_TOKEN=1
      printf '%s' "$CMD" | grep -q 'brain-sync:' || CMD_TOKEN=0
      if MSG=$(_ledger_commit_message "$CMD" "$CWD"); then
        if printf '%s' "$MSG" | grep -q 'brain-sync:'; then
          # The token is where it counts. It reached the message from a file
          # whenever the command line itself never carried it.
          [ -n "${HOOK_SHADOW_EXEC:-}" ] && [ "$CMD_TOKEN" = 0 ] \
            && echo "HOOK_SHADOW_INTENDED: brain-sync-message-from-file" >&2
        else
          [ -n "${HOOK_SHADOW_EXEC:-}" ] && [ "$CMD_TOKEN" = 1 ] \
            && echo "HOOK_SHADOW_INTENDED: brain-sync-token-outside-message" >&2
          { echo "BLOCKED - commit stages brain files but the message has no"
            echo "'brain-sync: <what>' token. Run the harden brain-template gate,"
            echo "then commit with -m including 'brain-sync: <what changed>'."
            echo "Staged brain files:"; echo "$BRAIN"; } >&2
          exit 2
        fi
      else
        # Fail-closed, and NOT the wording above: the two failures must stay
        # apart in the transcript — one says the token is missing, this one says
        # the message was never read.
        if [ "$CMD_TOKEN" = 1 ]; then
          [ -n "${HOOK_SHADOW_EXEC:-}" ] \
            && echo "HOOK_SHADOW_INTENDED: brain-sync-token-outside-message" >&2
        else
          [ -n "${HOOK_SHADOW_EXEC:-}" ] \
            && echo "HOOK_SHADOW_INTENDED: brain-sync-message-unreadable" >&2
        fi
        { echo "BLOCKED - commit stages brain files and the commit MESSAGE could not be read,"
          echo "so its 'brain-sync: <what>' token cannot be checked (fail-closed)."
          echo "path tried: $MSG"
          echo "Point -F/--file at a readable file, or commit with -m '... brain-sync: <what>'."
          echo "Staged brain files:"; echo "$BRAIN"; } >&2
        exit 2
      fi
    fi
  fi
fi
export LEDGER_GLOB='^docs/development/ledger\.md$'
export LEDGER_HEADING='Step ledger'
# While this file rides the shadow ladder it runs from
# .claude/hooks/shadows/<hook>/, so the sibling GATE it delegates to is resolved
# against the live hooks dir (its own libs still come from the bundle — a
# candidate is the FULL candidate). Installed at its live name this strips
# nothing and the path is unchanged.
HOOKS_HOME=$(dirname "$0")
case "$HOOKS_HOME" in */shadows/*) HOOKS_HOME=${HOOKS_HOME%/shadows/*} ;; esac
printf '%s' "$INPUT" | "$HOOKS_HOME/commit-ledger-gate.sh"
exit $?
