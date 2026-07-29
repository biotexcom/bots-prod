# Bundled gates — install snippets + the deterministic battery

Loaded from harden-skill §4–§5 when INSTALLING or VERIFYING a ledger gate. Copy scripts
VERBATIM from `scripts/`, configure by env — never hand-write gate bash (a mis-transcribed
template is the one bug class this design removes).

## Commit-gate (skill ends in a `git commit`) — ROBUST, prefer
```bash
cp "${CLAUDE_SKILL_DIR}/scripts/commit-ledger-gate.sh" "$CLAUDE_PROJECT_DIR/.claude/hooks/"
chmod +x "$CLAUDE_PROJECT_DIR/.claude/hooks/commit-ledger-gate.sh"
```
APPEND to `.claude/settings.json` `PreToolUse>Bash>hooks` (env carries the per-skill config):
```json
{ "type":"command",
  "command":"LEDGER_GLOB='^docs/<area>/.*\\.md$' LEDGER_HEADING='Step ledger' \"$CLAUDE_PROJECT_DIR\"/.claude/hooks/commit-ledger-gate.sh",
  "timeout":5 }
```

## Stop-gate (no commit) — ledger in a known FILE, never the transcript
```bash
cp "${CLAUDE_SKILL_DIR}/scripts/stop-ledger-gate.sh" "$CLAUDE_PROJECT_DIR/.claude/hooks/"
chmod +x "$CLAUDE_PROJECT_DIR/.claude/hooks/stop-ledger-gate.sh"
```
Register in the TARGET skill's frontmatter (env carries the ledger path):
```yaml
hooks:
  Stop:
    - hooks:
        - type: command
          command: "LEDGER_FILE='.harden/ledger-<skill>.md' ${CLAUDE_PROJECT_DIR}/.claude/hooks/stop-ledger-gate.sh"
```
Loop-guard (counter capped at 2) is built into the script — it does NOT depend on the
undocumented `stop_hook_active`. The live Stop-block is doc-confirmed but not locally
testable — verify on first real non-commit use.

Both scripts read stdin JSON (NOT `$TOOL_INPUT`), block via `exit 2` (commit) /
`{"decision":"block"}` (Stop).

## Park gates (owner-wired, machine-repairable)
These are NOT bundled-and-copied like the ledger gates above. WIRING a new one into
`settings.json` stays an owner click; REPAIRING an already-wired one is battery-gated since
f5a — the hook's manifest battery runs green in the same change, a red one reverts it, and
`.claude/approved-config.sha256` is re-stamped.
- **rules-gate** — opens the rules door (D18): blocks a commit adding an absolute promise
  (MUST/NEVER/ALWAYS/FORBIDDEN/MANDATORY) to `.claude/rules/*.md` with no staged/cited guard.
- **selfheal-write-gate** — the per-repair "own declared file only" lease: inside a machine
  fixer session, it BLOCKS (exit 2) any Edit/Write outside the repair's declared artifact path
  + `tests/**` + `others/**`; a wider fix belongs in a NEW repair row with its own declared
  path. Landing is bounded again at merge time by `validate_diff_scope`, so anything written
  past the gate still never reaches master.
- **dev-ledger-gate** — gained the look-back per-step self-check (D26) + the brain-sync
  commit-message trigger (repair 26).
- Battery: `tooling/selfheal/batteries/battery-c.sh`.

## The deterministic battery — run with the SAME env you registered
```bash
# commit-gate (export LEDGER_GLOB / LEDGER_HEADING first; stage a matching file):
echo '{"cwd":"<root>","tool_input":{"command":"git commit -m x"}}' | .claude/hooks/commit-ledger-gate.sh; echo $?
#   ledger MISSING → 2 · COMPLETE → 0 · no-matching-file commit → 0 · non-commit → 0
# stop-gate (export LEDGER_FILE):
echo '{"cwd":"<root>"}' | .claude/hooks/stop-ledger-gate.sh
#   ledger MISSING/incomplete → {"decision":"block"} · COMPLETE → empty · 3rd consecutive block → empty (loop cap)
```
ALL expected exits/outputs must match before "done".
