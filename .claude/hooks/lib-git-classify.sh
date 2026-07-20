#!/bin/bash
# Shared classifier for commit gates — source this, never hand-roll the sed (audit 2026-07-18
# F6: three hooks carried three copies, two with only half the proposal-7 lesson).
# is_git_commit "<raw command>" -> exit 0 when the command REALLY runs `git commit`:
# quoted segments are stripped first (a payload MENTIONING the words must not count), then the
# match is anchored to command-initial position (start of line or after ; & | && ||), with an
# optional `-C <dir>`.
is_git_commit() {
  local stripped
  stripped=$(printf '%s' "$1" | sed -E "s/'[^']*'//g; s/\"[^\"]*\"//g")
  printf '%s' "$stripped" | grep -qE '(^|[;&|])[[:space:]]*git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+commit'
}

# is_git_mutation "<raw command>" -> exit 0 when the command REALLY mutates the index or
# working tree (checkout-claim gate). Same discipline as is_git_commit: quotes stripped
# first, match anchored to command-initial position, optional `-C <dir>`.
is_git_mutation() {
  local stripped
  stripped=$(printf '%s' "$1" | sed -E "s/'[^']*'//g; s/\"[^\"]*\"//g")
  printf '%s' "$stripped" | grep -qE '(^|[;&|])[[:space:]]*git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+(commit|add|rm|mv|restore|reset|checkout|switch|stash|clean|am|apply|cherry-pick|rebase|merge|revert)\b'
}
