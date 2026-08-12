#!/bin/bash
# PreToolUse(Edit|Write) gate — block file edits into .claude/{skills,commands,rules,hooks}/
# unless the harden-skill work marker exists. The repair pipeline (harden-skill §0) creates
# others/harden/marker.md (target · date · docs-fetch source); repairs outside the pipeline
# therefore cannot happen SILENTLY — hand-crafting the marker is possible but leaves a
# greppable artifact for the weekly retro (accountability, not truth-verification).
# Exceptions coded here, not in settings: .claude/skills/dry/ (owner-granted autonomous
# edit rights), ai/surfaces/** (the LLM-surface brains — CLAUDE.md + nested .claude/rules
# — synced via the harden brain-template (dev cycle knowledge-sync gate), not governed
# project rules; owner-authorized 2026-07-20).
# REMOVED 2026-07-21 (selfheal f1, design D29-C1): the .claude/worktrees/ exemption. A
# worktree session is mechanically indistinguishable from any other session, so the
# carve-out let every gated path be edited from a worktree with no marker. A worktree
# session repairing a gated path now runs the same pipeline (mkdir -p others/harden works
# in worktrees).
# Known limits: gates the Edit/Write TOOLS only — a bash redirect bypasses it (deliberate
# circumvention, owned by the retro loop); memory files under ~/.claude are OUTSIDE the repo
# and cannot be gated here — their repairs rely on marker discipline alone (audit F5).
# FAIL-CLOSED on the gate's OWN tool failure: a missing/broken jq, git or grep, or an empty
# stdin, must never be read as "nothing to gate" — that silently passes the edit it exists to
# block. Every tool this hook depends on is checked present up front; every later failure of
# one exits 2. (The marker grep at the bottom already falls through to BLOCKED on error.)
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
for _tool in jq git grep find; do
  command -v "$_tool" >/dev/null 2>&1 \
    || { echo "BLOCKED - harden gate: $_tool unavailable (fail-closed)" >&2; exit 2; }
done
INPUT=$(cat) \
  || { echo "BLOCKED - harden gate: cannot read hook input (fail-closed)" >&2; exit 2; }
[ -z "$INPUT" ] \
  && { echo "BLOCKED - harden gate: empty hook input (fail-closed)" >&2; exit 2; }
FILE=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty') \
  || { echo "BLOCKED - harden gate: cannot parse hook input (fail-closed)" >&2; exit 2; }
[ -z "$FILE" ] && exit 0
# grep exit status: 0 = match, 1 = NO match, >1 = grep ITSELF failed. Only 1 may be read as
# "no match"; >1 is a tool failure and exits 2 instead of falling through to a pass.
path_matches() { # path_matches <ere> -> 0 match / 1 no match; grep failure exits the hook
  local rc
  printf '%s' "$FILE" | grep -qE "$1"
  rc=$?
  [ "$rc" -gt 1 ] \
    && { echo "BLOCKED - harden gate: grep failed rc=$rc (fail-closed)" >&2; exit 2; }
  return "$rc"
}
path_matches '(^|/)\.claude/(skills|commands|rules|hooks)/|(^|/)CLAUDE\.md$|(^|/)\.claude/settings(\.local)?\.json$' || exit 0
path_matches '(^|/)\.claude/skills/dry/' && exit 0
path_matches '(^|/)ai/surfaces/' && exit 0
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // "."') \
  || { echo "BLOCKED - harden gate: cannot parse cwd (fail-closed)" >&2; exit 2; }
ROOT=$(git -C "${CWD:-.}" rev-parse --show-toplevel 2>/dev/null) \
  || { echo "BLOCKED - harden gate: not a git repo (fail-closed)" >&2; exit 2; }
[ -z "$ROOT" ] \
  && { echo "BLOCKED - harden gate: empty repo root (fail-closed)" >&2; exit 2; }
MARKER="$ROOT/others/harden/marker.md"
# EXPIRY — a marker older than 24h is treated as ABSENT, not merely stale. A marker holds
# this gate open for ONE repair; without an expiry a forgotten one holds it open for WEEKS
# (a 2026-07-20 marker was still live weeks later) — every gated edit after that runs
# silently ungoverned. `find -mmin +1440` reads the marker's OWN mtime, a fact about the
# file the session cannot dodge by editing an unrelated line back in.
if [ -f "$MARKER" ] \
   && find "$MARKER" -mmin +1440 -print -quit 2>/dev/null | grep -q .; then
  [ -n "${HOOK_SHADOW_EXEC:-}" ] && echo "HOOK_SHADOW_INTENDED: stale-marker-expiry" >&2
  {
    echo "BLOCKED — the harden marker is older than 24h, so it is treated as ABSENT: a"
    echo "forgotten marker must not hold this gate open for days. Run:"
    echo "  rm others/harden/marker.md"
    echo "then invoke the harden-skill pipeline again to write a fresh one before editing."
  } >&2
  exit 2
fi
# A marker must be COMPLETE, not merely present. `form:` was added 2026-08-03 after
# an independent verifier showed that gating on presence alone leaves the message
# silent in every legitimate repair: §0 writes the marker BEFORE the first edit, so
# a session that never opens SKILL.md never meets the routing rule. Completeness
# fires on the first edit of EVERY repair, which is the only moment that reaches
# a session already inside the pipeline — the exact case that was missed live.
if [ -f "$MARKER" ] && grep -q '^docs-fetch:' "$MARKER" \
   && grep -q '^form:' "$MARKER"; then exit 0; fi
{
  if [ -f "$MARKER" ] && grep -q '^docs-fetch:' "$MARKER"; then
    echo "BLOCKED — the harden marker has no 'form:' line, so the FORM of this repair"
    echo "was never decided. Read superpowers:writing-skills FIRST (the harden routing"
    echo "makes it mandatory), then add ONE line to others/harden/marker.md:"
    echo "  form: test | prose — <why this failure needs that form>"
    echo "It decides the shape: a mechanical constraint belongs in a test, never in the"
    echo "prose you are about to write. Deciding after the prose exists is how the prose"
    echo "survives a check it should have failed."
  else
    echo "BLOCKED — edit into .claude/{skills,commands,rules,hooks} without the harden pipeline."
    echo "Invoke the harden-skill skill: its §0 fetches current official docs and writes"
    echo "others/harden/marker.md — target: <path> · date: <today> · docs-fetch: <source url>"
    echo "· form: test | prose — <why>. Read superpowers:writing-skills FIRST for that last"
    echo "line; the harden routing makes it mandatory, not advisory."
    [ -n "${HOOK_SHADOW_EXEC:-}" ] && echo "HOOK_SHADOW_INTENDED: marker-bypass-wording"
    echo "Owner-authorized CONTENT-FREE restructure ONLY (multi-file moves/renames, zero"
    echo "content change): create the marker manually, citing the authorization. ANY"
    echo "content edit goes through harden-skill §0 instead — no manual marker for that."
  fi
} >&2
exit 2
