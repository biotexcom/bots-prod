# Hooks repair reference (`.claude/hooks/*.sh` + registrations)

Loaded from harden-skill when the TARGET is a hook script or its registration. MAP, not
territory — re-verify against the §0 fetch (`hooks.md` + `hooks-guide.md`) before relying on
it; the event list and matcher rules evolve.

## Contract a repair must respect
- stdin: one JSON object; common fields `session_id` · `cwd` · `hook_event_name` ·
  `transcript_path` · `permission_mode`; per-event payloads on top (`tool_input.command`,
  `tool_input.file_path`, …). NEVER `$TOOL_INPUT`.
- Exit codes — the #1 trap: **only exit 2 blocks**; exit 1 is a NON-blocking error and the
  action PROCEEDS (despite Unix convention). And exit 2 only blocks for blockable events
  (PreToolUse, UserPromptSubmit, Stop, SubagentStop, PreCompact, WorktreeCreate, …) — for
  PostToolUse-class events the action already happened.
- stdout may return the universal JSON (`continue:false`, `systemMessage`,
  `additionalContext` — capped at 10k chars, must be the ONLY thing on stdout); stderr on
  exit 2 is what Claude reads as the block reason.
- Matchers: plain `[A-Za-z0-9_, |-]` text = exact name / list (`Edit|Write`, `Bash`);
  anything else = unanchored JS regex (`mcp__memory__.*`). Some events take no matcher.
- Registration homes: `~/.claude/settings.json` · project `.claude/settings.json` ·
  `.claude/settings.local.json` · plugin `hooks/hooks.json` · a skill/agent frontmatter
  `hooks:` block (lives only while that component is active). `/hooks` lists what is wired.
- Execution: all matching hooks run in PARALLEL, deduplicated by command string; `timeout`
  per hook; env gives `$CLAUDE_PROJECT_DIR` (+ plugin vars); no controlling terminal —
  desktop signals go through `terminalSequence`, not `/dev/tty`.
- Settings hook edits are picked up LIVE by a file watcher (doc-confirmed; also observed
  same-session in this repo — audit 2026-07-18 refuted the earlier "next session" claim).
  Plugin `hooks/hooks.json` reload behaviour is UNVERIFIED — treat as next-session until a
  §0 fetch proves otherwise.

## Placement & speed laws
- PreToolUse is a GATE (may block, exit 2); PostToolUse is CLEANUP (the action already
  happened — format, notify, never "undo"). Choose the event by whether blocking is needed.
- Budget ~1 second per hook, narrowest possible matcher — a slow PreToolUse taxes EVERY
  matching tool call; heavy work (network, test suites) moves to PostToolUse/Stop.
- Profile-echo trap: hooks run in a non-interactive shell that sources the user profile —
  one unconditional `echo` in `~/.bashrc` pollutes stdout and breaks JSON parsing for ALL
  hooks at once.
- Park wiring is drift-locked by `tests/test_hook_wiring_drift.py`: every hook file is wired
  (registered in settings, or called by another hook/skill), every registration resolves to
  an existing executable file.
- **Fail-closed law (repair 31):** a governance gate exits 2 on its OWN tooling failure —
  `jq`/`git`/`psql` broken, a sourced lib crashed — never silently 0. ONLY feature-ABSENCE
  degrades silently: no manifest to compare against, no marker file present, no DB reachable
  *for a session that is not a machine fixer*, `psql` binary simply absent on a dev box. Every
  rewritten hook states in a comment which branch is which — a reader must never have to guess
  whether a bare `exit 0` means "nothing to check" or "the checker itself broke".

## RED definitions for this type (prove BEFORE editing — the scenario battery)
Build fake-stdin scenarios and read exit codes/output; the battery IS the proof, before and
after:
1. FIRES when it must (the real trigger case → expected exit 2 / expected JSON).
2. SILENT when it must not (neighbouring legitimate action → exit 0).
3. QUOTED/heredoc text does not false-trip (strip-quotes lesson — a payload merely
   MENTIONING the trigger words must pass).
4. Post-fix: the same battery goes fully green.
5. **Fails CLOSED on its own tool failure** (`jq`/`git`/`psql` missing, a sourced lib
   crashed → expected exit 2) — a gate that exits 0 when ITS OWN plumbing is broken is a
   silent hole, not a pass.
Add scenario rows per defect class found (e.g. `-C <dir>` forms, wrapped lines). A hook
whose battery cannot be written (no deterministic trigger) is misdesigned — redesign it.

## Repair recipe
1. §0: marker + live fetch of `hooks.md` / `hooks-guide.md`.
2. Read the CURRENT script + its registration (settings/plugin/frontmatter — all homes).
3. Battery → RED demonstrated → minimal edit → SAME battery green.
4. House style: copy the bundled templates in `scripts/` where one fits; never hand-write
   gate bash from memory; classify git-commit commands ONLY via the shared
   `lib-git-classify.sh` helper (source it — three hand-rolled copies produced audit F6);
   JSON-validate any settings edit; register by APPENDING to existing arrays.
5. Creating a BEHAVIOURAL hook from a conversation pattern → route through the `hookify`
   plugin instead of hand-rolling.
6. Owner-click batch (CLOSED door): stage the fixed copies in `others/<batch>/hooks/` with
   an `apply.sh` that copies WHOLE files (idempotent — repair-30 lesson), restamps
   `approved-config.sha256`, and whose LAST step deletes its own batch directory
   (self-deleting; owner rule 2026-07-21 — an installed batch has zero value and dead
   batches otherwise pile up in `others/`). Re-run the batteries against the INSTALLED set
   before committing.

## Guardrails (house)
- Repairing an EXISTING `.claude/hooks/*` script needs NO owner click at all — it is
  battery-gated instead: the hook's manifest battery
  (`tooling/selfheal/batteries/manifest.json`) runs green in the SAME change, a red one
  reverts it, and `.claude/approved-config.sha256` is re-stamped. Ship it; the owner's veto
  is post-hoc. Two things still need his explicit go, every time: `settings.json`, and hook
  WIRING — adding a hook, removing one, or re-pointing an event at a different script.
- A gate hook never auto-deletes user work; it blocks and explains (never-silent-delete).
