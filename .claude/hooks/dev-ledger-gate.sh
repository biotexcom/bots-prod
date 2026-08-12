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
    if [ -n "$BRAIN" ] && ! printf '%s' "$CMD" | grep -q 'brain-sync:'; then
      { echo "BLOCKED - commit stages brain files but the message has no"
        echo "'brain-sync: <what>' token. Run the harden brain-template gate,"
        echo "then commit with -m including 'brain-sync: <what changed>'."
        echo "Staged brain files:"; echo "$BRAIN"; } >&2
      exit 2
    fi
  fi
fi
export LEDGER_GLOB='^docs/development/ledger\.md$'
export LEDGER_HEADING='Step ledger'
printf '%s' "$INPUT" | "$(dirname "$0")/commit-ledger-gate.sh"
exit $?
