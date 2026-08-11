# Hand-off — selfheal-hook-shadow

**Backlog row:** `docs/development/backlog.md` → §selfheal → "selfheal-hook-shadow".
**Design:** `docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `7642575e8`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
PRE-PHASE 2 before selfheal-ф7 (owner word 2026-08-11): shadow-doubler verification so the
machine can repair HOOKS itself. The FIXED candidate installs as a full bundle beside the
still-enforcing old hook; on EVERY real firing both run on the same live input and process
topology (mechanizes `process.md`'s LIVE-FIRE rule, repair 258); only the old one decides;
exit codes are compared and logged. Promotion ladder `shadow → warn → enforce` moves
automatically on clean real-traffic windows; ONE UNDECLARED disagreement auto-disables the
candidate on the spot. Design §3 has the 11 numbered changes; §4 the per-change detail.

## LOCKED decisions
- **FULL AUTOMATION** — owner word 2026-08-11 (in chat, this session): hooks heal with ZERO
  owner participation; his only touches are the post-hoc veto and reopening a self-closed
  breaker. Any Plan/Execute step that would ask the owner mid-ladder is a design violation.
- **Option A** — synchronous self-exec shadow dispatch (design §2, matrix 465/500); B/C
  rejected, D recorded as future extension only.
- **Disagreement mechanism** (design §2a/§4.4, research verified at source 2026-08-11):
  declared-tag allowlist lives in `shadow.json` (harness-held, Scientist's model); the
  candidate emits `HOOK_SHADOW_INTENDED: <tag>` at its changed branch; only DECLARED tags
  excuse a divergence; one UNDECLARED disagreement kills instantly; candidate
  errors/timeouts are never excusable and never kill (budget ≤3/rung); intended share ≤20%.
- **Pilots = rows 457, 719, 776** — 332/436 were clustered INTO 776 by the retro at run 74
  (re-read from the live DB this session; statuses: 457 `waiting` · 719 `waiting` · 776
  `open`). «Sync at apply time» still binds: re-read the rows again at Execute.
- Shadow rides in hook CONTENT + engine; `settings.json` WIRING never touched (doors table,
  `.claude/rules/selfheal.md`).
- The scenario battery stays NECESSARY, never retired (design driver f; `process.md`
  LIVE-FIRE — the §4.10 rule edit ADDS the shadow clause for machine repairs, changes
  nothing for hand repairs).
- `lib-hook-shadow.sh` never rides its own ladder (verify-the-verifier, design §4.8).
- Folder layout owner-approved 2026-08-11 in chat (design §3 footer): only
  `.claude/hooks/{lib-hook-shadow.sh,shadows/}` + `tooling/selfheal/{engine/shadow.py,
  batteries/battery-shadow.sh}`; runtime traces in the common `.git/hook-shadow/`.
- Row 551 is NOT a pilot (closed `obsolete` at pre-phase-1 T12 — the `_CITATION` regex
  phantom); rule row 550 stays with the machine's own re-equip lane.

## SCOPE of next step
Plan stage: a zero-context TDD plan covering design §3 rows 1–11. The decisions Plan must
nail (deliberately left open by Design, each with its contract fixed in §4): the exact
`set -e`-safe stanza form + the battery scenario pinning it (§4.2); the temp-dir overlay
mechanics inside `battery_admits` (§4.6); the warn-stage visibility branch (systemMessage
when old stdout empty, else stderr — §4.1); events-log rotation mechanics (§4.5-5);
store/report wiring for the `shadowing` status (§4.9); the `_SHADOW_BLOCK` footer wording
for fixer and verifier (§4.6); test layout (extensions to `tests/test_selfheal_guards.py`,
`tests/tooling/selfheal/engine/test_limits.py`, new engine tests under
`tests/tooling/selfheal/`).

## READ-FIRST
1. The design doc, IN FULL — every §4 signature is a contract the plan's tests pin.
2. `docs/system/tooling/selfheal.md` — the shipped machine the phase extends (queue, belts,
   batteries, run order).
3. The seams §4.6 edits: `tooling/selfheal/engine/hook_repair.py` · `batteries.py` ·
   `worktrees.py` · `repair_queue.py` · `launchers.py` (the prompt-block pattern:
   `_FRESHNESS_LINE`/`_rejection_block`) · `conductor.py::_run_workload` +
   `_attempt_repair`/`_verify_and_land` (where `shadowing` lands).
4. The estate patterns the lib copies: `.claude/hooks/lib-checkout-claim.sh` (common-git-dir
   journal `_claim_log`, mode ladder) + `checkout-claim-guard.sh:57` (the advisory
   systemMessage shape) + `tooling/selfheal/batteries/battery-git-guards.sh` (`run_hook` —
   how batteries feed hooks).
5. `psql -d selfheal` rows 457/719/776 — the live prescriptions/probes the §4.11 re-equips
   rewrite («sync at apply time»).

## GOTCHAS
- The pilots park on TWO walls, not one: the live-fire wall AND the division-of-labor wall
  (457's verdict demanded the conductor-owned config re-stamp of the fixer; 332's demanded
  battery scenarios outside the fixer's lease; both verdict texts are quoted in the rows).
  A plan that ships the shadow but drops the §4.6 prompt-footer + lease widening re-parks
  the pilots.
- `checker.py:70` — the unfinished-repair skip is `status IN ('open', 'waiting')`; migration
  008 must widen it to include `shadowing` or the rot checker double-queues a mid-ladder hook.
- `lib-config-sha.sh` globs `.claude/hooks/**/*.sh` RECURSIVELY (`find .claude/hooks -type f
  -name '*.sh'`) — bundle `.sh` files ride the config sha (install/swap/removal each need the
  conductor re-stamp, already existing machinery); `shadow.json` is NOT covered, so engine
  stage flips need no re-stamp.
- Batteries execute installed hooks with fake stdin (`battery-git-guards.sh::run_hook`) —
  without `HOOK_SHADOW_SKIP=1` in `batteries.py::run_battery`'s env, every battery run and
  the weekly sweep write synthetic events into the real-traffic log (grill finding 2).
  `_base_env` currently pops only `HOOKS_DIR`.
- Hooks run under `set -u` (`checkout-claim-guard.sh:12`); the stanza must be `set -e`-safe
  and must NOT consume stdin on fall-through (`require-harden-marker.sh` reads INPUT
  mid-script, line 27). Battery scenario pins both.
- The hook wire timeout is 5s per hook (`settings.json`); old + candidate (`timeout 2`) must
  fit inside it.
- `events.jsonl` lines must stay well under PIPE_BUF for O_APPEND atomicity across concurrent
  sessions.
- `checkout-claim-guard.sh` is wired TWICE (Bash matcher + Edit|Write|NotebookEdit matcher) —
  one hook file, one bundle; events carry the `tool` field to tell the surfaces apart.
- `require-harden-marker.sh` gates `.claude/hooks/**` writes, `shadows/**` included — fixer
  worktrees already receive the marker (`worktrees.py::_write_harden_marker`, `_GOVERNED_RE`
  matches); no new marker logic needed.
- Free migration number: `ls tooling/selfheal/db/migrations/` (008 assumed free at Design —
  re-derive before writing the file).
- `seed_estate.py` must exclude `shadows/**` or the next estate refresh registers candidates
  as hook artifacts with their own rot clocks (design §3 row 3).
- The immediate `$PPID` of a shadow-executed candidate is the dispatcher shell, not the
  harness wrapper — ancestry-walking (`lib-checkout-claim.sh::_session_pid`, ≤10 hops,
  comm=claude) is the required pattern and one extra bash layer costs one hop (design §5-4).

## NOT DONE / residual (mandatory)
- No code written, no rule edited — Design produced only the design doc + this hand-off +
  the backlog row. The §4.10 rule edits (process.md, selfheal.md, the spec section) are
  EXECUTE deliverables; the zero-context wording reader is due in THOSE sessions, not this
  one.
- The exact stanza bash form, the battery_admits overlay mechanics, the warn-visibility
  branch and the log-rotation mechanics are deliberately Plan work — their CONTRACTS are
  fixed in design §4.1/§4.2/§4.5/§4.6, their bash/python forms are not.
- 776's prescription update (§4.11) is drafted as intent only — exact wording at Execute,
  after re-reading the live row.
- Not verified: whether any decision hook beyond `checkout-claim-guard.sh` runs under
  `set -e` (only spot-checked `set -u` there and none in `block-git-push.sh` /
  `require-harden-marker.sh`) — Plan's stanza task must `grep -l "set -e" .claude/hooks/`
  before fixing the form.
- Journaled observations this session: 1 — repair 813 (gate-friction proposal: the dry
  skill's read-ALL-shards step has no estate-zone carve-out; ~1700 bot-domain lines read for
  0 matches while the probe already swept mechanically).

## Self-review (mandatory)
- Found and fixed at §10: the stanza's draft `&& exit $?` would have exited the hook on
  FALL-THROUGH paths too — the dispatcher's exit contract was redefined (it exits only when
  it handled the firing) and pinned to a battery scenario (design §6).
- Near-miss recorded so Plan does not «simplify» it back: the intended-divergence tag was
  first drafted as candidate-only self-certification; the verified Scientist model moved the
  allowlist into `shadow.json` (harness-held, verifier-judged) — the tag alone must never be
  trusted (design §2a/§4.4).
- Time leak: ~10 min reading all 16 bot-domain dry card shards for zero matches → journaled
  as repair 813 (proposal lane), not silently walked past.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-08-11-selfheal-hook-shadow-plan.md`
(or dev-plan's own dated naming if it differs — the stem stays `selfheal-hook-shadow`).

## OUT of scope
`settings.json` and hook WIRING · info/lifecycle hooks (session-start, skill-eval, the
compaction pair, checkout-claim session start/end) · the OOM cause (repair 803) ·
selfheal-ф7's skills merge · frozen-limit changes beyond the design's shadow knobs · bot code
(`apps/`, `libs/`, `webapp/`) · deploy / `main` merge.
