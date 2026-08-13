#!/bin/bash
# Shared classifier for commit gates — source this, never hand-roll the sed (audit 2026-07-18
# F6: three hooks carried three copies, two with only half the proposal-7 lesson).
# _git_classify_strip "<raw command>" -> prints the command with every QUOTED segment and every
# HEREDOC payload removed, so the callers below only ever match text that really RUNS.
# The old per-line `sed` could not do this (repair 367): a quoted string may SPAN lines, and a
# heredoc body is made of whole lines that merely LOOK like commands — `cat <<'EOF' > f` /
# `git commit -m x` / `EOF` classified as a commit though it only WRITES those words to a file.
# One left-to-right scan; the shell's own rules: '…' verbatim, "…" with \-escapes, \x escape,
# `<<[-]delim` (quoted or not) swallows lines up to its terminator, `<<<` is a here-string.
_git_classify_strip() {
  local raw=$1 out='' i=0 c j delim tabs line
  local n=${#raw}  # own line: bash expands all words of a `local` BEFORE assigning any of them
  local -a pending=() pending_tabs=()
  while ((i < n)); do
    c=${raw:i:1}
    case $c in
      "'")  # single quotes: verbatim to the next '
        i=$((i + 1))
        while ((i < n)) && [[ ${raw:i:1} != "'" ]]; do i=$((i + 1)); done
        i=$((i + 1))
        ;;
      '"')  # double quotes: \ escapes the next char
        i=$((i + 1))
        while ((i < n)) && [[ ${raw:i:1} != '"' ]]; do
          [[ ${raw:i:1} == '\' ]] && i=$((i + 1))
          i=$((i + 1))
        done
        i=$((i + 1))
        ;;
      '\')  # escaped char (incl. a line continuation) — never a command start
        i=$((i + 2))
        ;;
      '<')
        delim=''
        if [[ ${raw:i:2} == '<<' && ${raw:i+2:1} != '<' ]]; then
          j=$((i + 2))
          tabs=0
          if [[ ${raw:j:1} == '-' ]]; then tabs=1; j=$((j + 1)); fi
          while [[ ${raw:j:1} == ' ' || ${raw:j:1} == $'\t' ]]; do j=$((j + 1)); done
          while ((j < n)); do  # the delimiter word, quoted or backslashed like in shell
            case ${raw:j:1} in
              "'") j=$((j + 1))
                   while ((j < n)) && [[ ${raw:j:1} != "'" ]]; do delim+=${raw:j:1}; j=$((j + 1)); done
                   j=$((j + 1)) ;;
              '"') j=$((j + 1))
                   while ((j < n)) && [[ ${raw:j:1} != '"' ]]; do delim+=${raw:j:1}; j=$((j + 1)); done
                   j=$((j + 1)) ;;
              '\') j=$((j + 1)); delim+=${raw:j:1}; j=$((j + 1)) ;;
              ' '|$'\t'|$'\n'|';'|'&'|'|'|'<'|'>'|'('|')') break ;;
              *)   delim+=${raw:j:1}; j=$((j + 1)) ;;
            esac
          done
        fi
        if [[ -n $delim ]]; then
          pending+=("$delim")
          pending_tabs+=("$tabs")
          i=$j
        else
          out+=$c
          i=$((i + 1))
        fi
        ;;
      $'\n')  # end of the opener line: swallow the body of every heredoc it opened
        out+=$'\n'
        i=$((i + 1))
        while ((${#pending[@]} > 0)); do
          delim=${pending[0]}
          tabs=${pending_tabs[0]}
          pending=("${pending[@]:1}")
          pending_tabs=("${pending_tabs[@]:1}")
          while ((i < n)); do
            line=''
            while ((i < n)) && [[ ${raw:i:1} != $'\n' ]]; do line+=${raw:i:1}; i=$((i + 1)); done
            i=$((i + 1))
            if ((tabs == 1)); then
              while [[ $line == $'\t'* ]]; do line=${line#$'\t'}; done
            fi
            [[ $line == "$delim" ]] && break
          done
        done
        ;;
      *)
        out+=$c
        i=$((i + 1))
        ;;
    esac
  done
  printf '%s' "$out"
}

# is_git_commit "<raw command>" -> exit 0 when the command REALLY runs `git commit`:
# quoted segments and heredoc payloads are stripped first (a payload MENTIONING the words must
# not count), then the match is anchored to command-initial position (start of line or after
# ; & | && ||), with an optional `-C <dir>`.
is_git_commit() {
  _git_classify_strip "$1" | grep -qE '(^|[;&|])[[:space:]]*git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+commit'
}

# is_git_mutation "<raw command>" -> exit 0 when the command REALLY mutates the index or
# working tree (checkout-claim gate). Same discipline as is_git_commit: quotes and heredoc
# payloads stripped first, match anchored to command-initial position, optional `-C <dir>`.
is_git_mutation() {
  _git_classify_strip "$1" | grep -qE '(^|[;&|])[[:space:]]*git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+(commit|add|rm|mv|restore|reset|checkout|switch|stash|clean|am|apply|cherry-pick|rebase|merge|revert)\b'
}

# git_c_target "<raw command>" -> prints the `-C <dir>` argument of the git invocation
# `is_git_mutation` recognises, and NOTHING when that invocation has none. Same two
# disciplines as the matchers above, in the same order: strip the quoted segments and heredoc
# payloads FIRST, then anchor command-initially — so the `-C` of a git command that merely
# LIVES in a commit message, a quoted argument or a heredoc body is never mistaken for the
# checkout being mutated (repair 776: the checkout-claim gate used to `sed` the WHOLE command
# string, so that payload text became the write TARGET and false-BLOCKED the session).
# The subcommand list below is is_git_mutation's, character for character, and must stay so:
# a verb known to only one of them sends a real `git -C <dir> <verb>` at cwd instead of <dir>.
# Under-matching is otherwise unchanged and deliberate: with two recognised mutations on one
# line the FIRST `-C` still wins, and the un-classified forms in checkout-claim-guard.sh's
# header (redirects, `sh -c`, `env git`) stay outside the guarded surface.
git_c_target() {
  _git_classify_strip "$1" \
    | grep -oE '(^|[;&|])[[:space:]]*git[[:space:]]+-C[[:space:]]+[^[:space:]]+[[:space:]]+(commit|add|rm|mv|restore|reset|checkout|switch|stash|clean|am|apply|cherry-pick|rebase|merge|revert)\b' \
    | head -n1 \
    | sed -E 's/.*[[:space:]]-C[[:space:]]+([^[:space:]]+).*/\1/'
}
