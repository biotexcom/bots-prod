#!/bin/bash
# PreToolUse(Bash) gate — block a Plan-stage commit unless the staged plan doc
# carries a COMPLETE `## Self-verify` block: no unchecked `- [ ]`, AND the
# always-required gates are present (OBSERVABILITY, ERROR-SURFACING, GROUND-TRUTH,
# plus CROSS-REFS + RED-FIXTURES, owner-authorized 2026-07-04: stale Task-N pointers
# and already-green "failing" fixtures survived a first self-verify pass; plus
# PATH-PIN + BLAST-GREP, owner-authorized retro P2 2026-07-04: unpinned paths and
# un-enumerated DI construction sites survived the same pass).
# plus REUSE-CATALOG, owner-authorized 2026-07-08 (dry design §4.8 — Plan catalog-check gate).
# exit 2 is the only mechanism immune to the git-commit allow-list bypass.
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
REQUIRED_GATES="OBSERVABILITY ERROR-SURFACING GROUND-TRUTH CROSS-REFS RED-FIXTURES PATH-PIN BLAST-GREP REUSE-CATALOG"
# Birth-date clause (repair 368): a gate is demanded only of plans first committed AFTER
# that gate existed — a plan born earlier is judged by the bar of its own day. The epochs
# are LITERAL unix seconds on purpose: date-string conversion flags are GNU-only and this
# hook must run on any POSIX box, so nothing here parses a human date at runtime.
EPOCH_2026_07_04=1783123200   # CROSS-REFS + RED-FIXTURES (owner 2026-07-04) and PATH-PIN + BLAST-GREP (retro P2, same day)
EPOCH_2026_07_08=1783468800   # REUSE-CATALOG (dry design §4.8)
gate_epoch() {   # gate_epoch <GATE> -> unix seconds the gate became required; 0 = always
  case "$1" in
    CROSS-REFS|RED-FIXTURES|PATH-PIN|BLAST-GREP) printf '%s' "${EPOCH_2026_07_04:-0}" ;;
    REUSE-CATALOG)                               printf '%s' "${EPOCH_2026_07_08:-0}" ;;
    *)                                           printf '0' ;;
  esac
}
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
# Shared classifier (repair 366/split-245a): quote/heredoc stripping + command-initial
# anchoring live in the lib, not here (repair-48 pattern — fail closed if it's missing/broken).
. "$(dirname "$0")/lib-git-classify.sh"
declare -F is_git_commit >/dev/null \
  || { echo "BLOCKED - require-selfverify: lib-git-classify.sh missing/broken (fail-closed, repair 48)" >&2; exit 2; }
# `git -C <dir> commit` counts as a commit too, and ROOT follows the -C target (retro P1,
# owner-applied 2026-07-12: a worktree commit otherwise resolved ROOT from the session cwd,
# read the WRONG index — no staged plans there — and passed silently).
is_git_commit "$CMD" || exit 0      # only commits

CD=$(printf '%s' "$CMD" | grep -oE '(^|[;&|[:space:]])git[[:space:]]+-C[[:space:]]+[^[:space:];&|]+' | head -1 | awk '{print $NF}' | sed -e "s/^['\"]//" -e "s/['\"]\$//")
ROOT=$(git -C "${CD:-$(printf '%s' "$INPUT" | jq -r '.cwd // "."')}" rev-parse --show-toplevel 2>/dev/null) || exit 0

# Bypass guard (retro P3, owner-authorized 2026-07-04; extended to design docs 2026-07-09):
# a combined `git add … && git commit` (or `git commit -a…`) stages the doc AFTER this hook
# reads --cached → the gate sees nothing. If any plan OR design doc is dirty/untracked while
# the command both stages and commits, force separate calls so the staged docs are inspectable.
if printf '%s' "$CMD" | grep -qE '(^|[;&|])[[:space:]]*git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+(add|commit[[:space:]]+-[A-Za-z]*a)'; then
  # TOUCH SCOPE (repair 368, six recorded false-fires): only a doc this very command would
  # STAGE can hide from the --cached read below. A plan that is merely dirty (or untracked)
  # while the commit never touches it was blocked for nothing — parse the `git add`
  # pathspecs and keep only the docs this command actually stages.
  ADD_SEG=$(printf '%s' "$CMD" | grep -oE '(^|[;&|])[[:space:]]*git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+add([[:space:]][^;&|]*)?' | head -1)
  HAS_ADD=0; STAGES_ALL=0; PATHSPECS=""
  if [ -n "$ADD_SEG" ]; then
    HAS_ADD=1
    for w in $(printf '%s' "$ADD_SEG" | sed -E 's/.*[[:space:]]add([[:space:]]|$)/ /'); do
      case "$w" in
        -A|--all|-u|--update|.|:/|'*') STAGES_ALL=1 ;;
        -*) ;;                                       # any other flag carries no pathspec
        *)  PATHSPECS="$PATHSPECS $(printf '%s' "$w" | sed -e "s/^['\"]//" -e "s/['\"]\$//")" ;;
      esac
    done
    [ -z "${PATHSPECS// /}" ] && STAGES_ALL=1        # bare `git add` → treat as stage-all
  fi
  commit_touches() {   # commit_touches <path> <tracked|untracked> -> 0 when this command stages it
    if [ "$HAS_ADD" = 0 ]; then                      # `git commit -a` stages tracked-modified only
      [ "$2" = tracked ]; return $?
    fi
    [ "$STAGES_ALL" = 1 ] && return 0
    local p
    for p in $PATHSPECS; do
      p=${p%/}
      [ "$1" = "$p" ] && return 0
      case "$1" in "$p"/*) return 0 ;; esac
    done
    return 1
  }
  touched_only() {     # touched_only <tracked|untracked> — filters stdin paths
    local f
    while IFS= read -r f; do
      [ -z "$f" ] && continue
      commit_touches "$f" "$1" && printf '%s\n' "$f"
    done
  }
  # GENRE (repair 368): ONLY *-plan.md carries a Self-verify duty — a case bank, an
  # accumulator or any other doc parked in plans/ is not a plan and was never gated.
  DIRTY_PLANS=$( { git -C "$ROOT" diff --name-only 2>/dev/null \
        | grep -E '^docs/development/plans/.+-plan\.md$' | touched_only tracked
    git -C "$ROOT" ls-files --others --exclude-standard 2>/dev/null \
        | grep -E '^docs/development/plans/.+-plan\.md$' | touched_only untracked; } || true)
  # untracked (would-be-added) design docs also hide from the reuse-verdict gate below
  DIRTY_DESIGNS=$(git -C "$ROOT" ls-files --others --exclude-standard 2>/dev/null \
        | grep -E '^docs/development/plans/.+-design\.md$' | touched_only untracked || true)
  if [ -n "$DIRTY_PLANS$DIRTY_DESIGNS" ]; then
    {
      echo "BLOCKED — combined stage+commit hides plan/design docs from this gate."
      echo "MATCHER: your command matched grep -E 'git (add|commit -[A-Za-z]*a)' — it BOTH stages"
      echo "and commits, and this gate reads --cached BEFORE the staging runs."
      echo "SCOPE: only dirty/untracked 'docs/development/plans/*-plan.md' (and untracked"
      echo "'*-design.md') that THIS command's pathspecs would actually stage — a dirty plan the"
      echo "command never touches is not listed here and never blocks."
      echo "Stage (git add) and commit in SEPARATE Bash calls so the staged docs can be inspected. Dirty docs:"
      echo "$DIRTY_PLANS"
      echo "$DIRTY_DESIGNS"
    } >&2
    exit 2
  fi
fi

# Reuse-verdict gate (owner-authorized 2026-07-09, closes the unenforced dev-design reuse gate):
# a NEWLY ADDED design doc must carry a literal 'Reuse verdict:' line (dev-design §3 —
# extend existing X / compose X+Y / build new + the ladder rung). Modified older designs are
# exempt (--diff-filter=A) so a later phase can touch a shared multi-phase design without
# retrofitting the line.
NEW_DESIGNS=$(git -C "$ROOT" diff --cached --name-only --diff-filter=A 2>/dev/null \
        | grep -E '^docs/development/plans/.+-design\.md$' || true)
while IFS= read -r f; do
  [ -z "$f" ] && continue
  BLOB=$(git -C "$ROOT" show ":$f" 2>/dev/null) || continue
  # (1) R4 verdict floor — the line must exist, be line-anchored (the 2026-07-04
  #     string-literal rake: indented/quoted verdict-like text no longer satisfies),
  #     and name >=1 backticked catalog key OR the honest build-new hatch.
  #     PARAGRAPH SCOPE (repair 274): the catalog KEY is searched across the whole
  #     verdict PARAGRAPH — the verdict line plus every following line up to the next
  #     blank line — not just the verdict line itself. A fully compliant verdict whose
  #     `key` an editor wrapped onto the continuation line was blocked twice on correct
  #     plans. The EXISTENCE check below stays LINE-anchored, so the indented/quoted rake
  #     is still caught.
  VERDICT_LINE=$(printf '%s\n' "$BLOB" | grep -m1 -E '^\*{0,2}Reuse verdict:' || true)
  if [ -z "$VERDICT_LINE" ]; then
    {
      echo "BLOCKED — new design doc '$f' has no 'Reuse verdict:' line."
      echo "MATCHER: grep -E '^\*{0,2}Reuse verdict:'   SCOPE: every line of the STAGED blob."
      echo "The verdict must START its own line (at most two leading '*' for bold); an indented,"
      echo "quoted or mid-sentence 'Reuse verdict:' does NOT match."
      echo "dev-design §3 reuse gate: invoke the dry skill + docs/system/dry-registry.md, then state"
      echo "'Reuse verdict: extend <X> / compose <X+Y> / build new (ladder rung — why)' in the design."
    } >&2
    exit 2
  fi
  # the verdict PARAGRAPH: from the verdict line to the next blank line (or EOF).
  VERDICT_PARA=$(printf '%s\n' "$BLOB" | awk '
      !seen && /^\*?\*?Reuse verdict:/ { seen=1 }
      seen && /^[[:space:]]*$/         { exit }
      seen                             { print }')
  if ! printf '%s\n' "$VERDICT_PARA" | grep -qE '`[^`]+`|build new \(no catalog neighbour'; then
    {
      echo "BLOCKED — '$f' Reuse verdict names no catalog key."
      echo 'MATCHER: grep -E "`[^`]+`|build new \(no catalog neighbour"'
      echo "SCOPE: the whole Reuse-verdict PARAGRAPH — the 'Reuse verdict:' line plus every"
      echo "following line up to the next BLANK line, so a line-WRAPPED verdict is fine. A key"
      echo "that sits past a blank line is a different paragraph and is NOT in scope."
      echo "R4 floor: cite >=1 concrete key in backticks (an index symbol / a registry module / a card)"
      echo "OR the honest hatch: 'build new (no catalog neighbour — <why>)'."
    } >&2
    exit 2
  fi
  # (2) R2 probe-report gate — a non-empty '## New components/concepts' section.
  SECTION=$(printf '%s\n' "$BLOB" | awk '/^## New components\/concepts/{i=1;next} i&&/^## /{i=0} i{print}')
  if ! printf '%s' "$SECTION" | grep -qE '[^[:space:]]'; then
    {
      echo "BLOCKED — '$f' is missing a non-empty '## New components/concepts' section."
      echo "MATCHER: awk '/^## New components\/concepts/' — the heading must START the line at"
      echo "EXACTLY two '#': '### New components/concepts', an indented or bolded form, and any"
      echo "reworded title do NOT match."
      echo "SCOPE: the lines from that heading down to the next '^## ' heading; that span must"
      echo "contain at least one non-whitespace character."
      echo "R2: list the design's new components/concepts and paste the reuse-probe report under it"
      echo "(tooling/dry/probe/reuse_probe.py). 'Nothing found' output is a valid report."
    } >&2
    exit 2
  fi
done <<EOF
$NEW_DESIGNS
EOF

# plan docs staged for THIS commit. GENRE (repair 368): the gate binds *-plan.md ONLY —
# a design (*-design.md), an archive, a case bank or any other doc that merely lives in
# plans/ has no Self-verify duty and blocking it was a false-fire.
PLANS=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null \
        | grep -E '^docs/development/plans/.+-plan\.md$' || true)
[ -z "$PLANS" ] && exit 0      # not a Plan-stage commit → allow

PROBLEMS=""
while IFS= read -r f; do
  [ -z "$f" ] && continue
  # TOUCH SCOPE (repair 368): re-validate a plan ONLY when this commit changes the plan's
  # OWN BODY. A staged entry with no hunk (a mode-only / metadata-only change) brings no
  # new content to verify, so re-opening the whole gate on it is a false-fire.
  git -C "$ROOT" diff --cached -U0 -- "$f" 2>/dev/null | grep -q '^@@' || continue
  BLOB=$(git -C "$ROOT" show ":$f" 2>/dev/null) || continue          # the STAGED version
  # birth date of THIS file — the bar it is judged by (empty/garbage → judged as new: the
  # fallback is always the STRICTER side, never a silent skip)
  BIRTH=$(git -C "$ROOT" log --diff-filter=A --format=%ct -- "$f" 2>/dev/null | tail -1)
  case "$BIRTH" in ''|*[!0-9]*) BIRTH=$(date +%s) ;; esac
  if ! printf '%s' "$BLOB" | grep -qE '^## *[0-9.]* *Self-verify'; then
    PROBLEMS="${PROBLEMS}
  - ${f}: missing '## Self-verify' block"
    continue
  fi
  # scope the unchecked-box scan to the Self-verify section only
  SECTION=$(printf '%s\n' "$BLOB" | awk '/^## *[0-9.]* *Self-verify/{i=1;print;next} i&&/^## /{i=0} i{print}')
  if printf '%s' "$SECTION" | grep -qE '^[[:space:]]*- \[ \]'; then
    PROBLEMS="${PROBLEMS}
  - ${f}: Self-verify still has unchecked '- [ ]' items"
  fi
  # the always-required gates (REQUIRED_GATES — eight as of 2026-07-08) must be PRESENT
  # (not just complete) — a plan that omits them would otherwise pass the unchecked-box scan.
  for kw in $REQUIRED_GATES; do
    GATE_TS=$(gate_epoch "$kw")
    case "$GATE_TS" in ''|*[!0-9]*) GATE_TS=0 ;; esac   # unknown epoch → gate always required
    [ "$BIRTH" -lt "$GATE_TS" ] && continue             # the plan predates this gate
    printf '%s' "$SECTION" | grep -q "$kw" || PROBLEMS="${PROBLEMS}
  - ${f}: Self-verify missing required gate '${kw}'"
  done
done <<EOF
$PLANS
EOF

[ -z "$PROBLEMS" ] && exit 0      # gate satisfied → allow silently
{
  echo "BLOCKED — Plan commit without a complete Self-verify gate:"
  echo "$PROBLEMS"
  echo
  echo "THE MATCHERS THIS GATE USED, AND WHAT EACH ONE LOOKED AT — check your text against"
  echo "these before rewriting anything; the block may be about SHAPE, not content:"
  echo "  * heading — grep -E '^## *[0-9.]* *Self-verify'"
  echo "    SCOPE: every line of the STAGED blob (git show :<file>), not your working copy."
  echo "    The heading must START the line at EXACTLY two '#'. So these do NOT match:"
  echo "      '### Self-verify' (three '#') · '  ## Self-verify' (indented) ·"
  echo "      '**## Self-verify**' (bolded) · '## Task 8 — Self-verify' (words before it)."
  echo "    A NUMBERED heading DOES match — '## 8. Self-verify' and '## 8 Self-verify' are both"
  echo "    accepted (the matcher allows digits and dots after '##'; repair 183)."
  echo "  * unchecked boxes — grep -E '^[[:space:]]*- \[ \]'"
  echo "    SCOPE: only the Self-verify SECTION — from the heading above to the next '^## '."
  echo "    An unchecked box elsewhere in the plan is not what blocked you."
  echo "  * required gates — a plain substring grep for each of: $REQUIRED_GATES"
  echo "    SCOPE: the same Self-verify section. The keyword must appear VERBATIM and in"
  echo "    UPPERCASE, inside the section — naming it in prose above the heading does not count."
  echo "    A gate is demanded only of plans first committed after that gate existed."
  echo
  echo "This is an AUTOMATED QUALITY GATE, not a user denial. Continue autonomously:"
  echo "1. Run dev-plan §6 — one todo per checklist item."
  echo "2. Fix every finding; write the '## Self-verify (gate — Plan)' block into the plan."
  echo "3. git add the plan and re-run the exact same commit."
} >&2
exit 2
