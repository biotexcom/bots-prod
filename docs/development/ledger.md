# Ledger — selfheal-hook-shadow DESIGN (2026-08-11)

Session: main context authoring; subagents ONLY as read-only web research at Discover
(3 × Sonnet, the `process.md` Design-research exception). Design doc:
`docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md`.

## Step ledger

- [x] Step 1 (Triage): DONE — NON-TRIVIAL (a new verification mechanism spanning 13 hooks,
  the engine, the DB and two rules) → full chain ran. look-back: nothing to shortcut; the
  only trivial-looking part (the stanza) is exactly where the grill found rot risk (§5-7).
- [x] Step 2 (Appetite): DONE — one working day set before research; Discover stayed inside
  it (local deep-read + 3 timeboxed web agents). look-back: the owner's mid-session research
  order (the disagreement question) fit the same appetite; no balloon.
- [x] Step 3 (Discover): DONE — LOCAL (by hand, in full): `docs/system/tooling/selfheal.md`,
  `hook_repair.py`, `batteries.py`, `repair_queue.py`, `worktrees.py`, `limits.py`,
  `launchers.py` (prompt blocks), `conductor.py::_process_repair/_attempt_repair/
  _verify_and_land`, `checker.py:70`, `model.py::RepairStatus`, `manifest.json`, the 4 pilot
  hooks + `lib-checkout-claim.sh` + `lib-config-sha.sh` + `session-start.sh`,
  `settings.json` hook wiring, and the LIVE pilot rows via `psql -d selfheal` («sync at
  apply time»: 332/436 turned out re-clustered into row 776 — the seed's pilot list was
  stale). EXTERNAL: the industry angle was pre-researched 2026-08-11 (session 293d8b91,
  owner-worded into the backlog row); on the owner's word this session added 3 read-only
  Sonnet web agents (Scientist family · traffic-diff tools · policy/progressive delivery).
  External-dependency checks: none exist — every mechanism is in-repo bash/python/psql;
  Claude Code hook semantics (stdin JSON, exit 2, 5s timeout, `$CLAUDE_PROJECT_DIR`) read
  from the repo's own working hooks + `settings.json`, not from memory. No spike — no
  external capability bet to prove. KEY FACTS re-verified at source in main context:
  Scientist `ignore` lives in the experiment definition, fires on VALUE mismatches only,
  `raise_on_mismatches` fails CI on any unignored mismatch (github.com/github/scientist
  README, fetched); Kayenta `critical: true` «immediately sets the canary score to 0» —
  the one named single-event kill (spinnaker.io/docs/guides/user/canary/judge/, fetched);
  Gatekeeper dryrun/warn semantics + NO automated dryrun→deny promotion exists
  (open-policy-agent.github.io/gatekeeper/website/docs/violations/, fetched). Reuse
  verdict: compose `batteries.py::judge_hook_change` + the `hook_repair.py` belts +
  `worktrees.py::restamp_config_manifest`/`revert_commit` + the `lib-checkout-claim.sh`
  pattern; build new (no catalog neighbour) `lib-hook-shadow.sh` + `engine/shadow.py` —
  probe report pasted in the design's `## New components/concepts` (0 relevant symbols,
  0 duplicate families in scope). look-back: I re-read the pilots' VERDICT texts, not just
  their statuses — that is where the second wall (division of labor) surfaced; missing it
  would have re-parked the pilots under a working shadow mechanism.
- [x] Step 4 (Define): DONE — design §1: context (two walls), 8 drivers, success criteria,
  out-of-scope. look-back: the owner's mid-session directive (full automation, zero
  participation) was added as driver (a) and §6 confirms it is inlined where it binds.
- [x] Step 5 (Clarify): DONE — resolved with the owner in chat, one question at a time, RU
  prose: folder layout approved; «тень», «журнал», «что после тени» explained; the
  one-disagreement challenge raised and settled by his order «посмотри в интернете» →
  §2a; his automation directive recorded. look-back: no question left open; the §3
  overview ask («чего не хватает?») was answered by «заканчивай полностью дизайн».
- [x] Step 6 (Brainstorm): DONE — `superpowers:brainstorming` invoked for its solution
  discipline; 4 approaches (A synchronous self-exec shadow · B detached async · C generic
  dispatcher · D engine-driven live-fire probe) in §2. look-back: D was kept as a recorded
  future extension for near-zero-traffic hooks instead of being silently dropped.
- [x] Step 7 (Decide): DONE — weighted matrix, 6 criteria, weights fixed before scoring;
  A=465 vs 390/395/350; sensitivity check recorded in §2. look-back: D's disqualifying
  evidence score is argued (it cannot find the 332-class defect), not just scored.
- [x] Step 8 (Grill): DONE — `pre-mortem` invoked in design-grill mode (its I/O ritual
  skipped per dev-design §8); 11 findings + inversion + prerequisite feasibility → §5, every
  finding mitigated in §4. look-back: finding 2 (battery scenarios polluting the
  real-traffic log) forced `batteries.py` into the change set — caught at Design, not at
  Execute.
- [x] Step 9 (Write doc): DONE — `docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md`,
  all sections numbered, §3 presented to the owner BEFORE §4 detail (chat, RU), folder
  layout owner-approved in chat, conventions applied (StrEnum status member, frozen
  `EngineLimits` fields + drift-lock, guard tests named per promise). No relocation, no
  symbol deletion → no path/symbol grep sweeps due. Spec drafting deferred honestly: the
  spec section ships at Execute with the code (design §4.10), per the knowledge-sync gate.
  look-back: after §2a research landed I re-swept §3 against §4 (decision-reversal sweep) —
  the `intended` verdict, the `shadow.json` allowlist and the two ceilings now appear in
  BOTH; no stale row left.
- [x] Step 10 (Self-review): DONE — design §6; the SIGNATURE-VS-PROSE pass found one live
  conflict (the stanza's `&& exit $?` draft would have exited on fast paths too) — fixed by
  redefining the dispatcher's exit contract (§4.1/§4.2) and pinning the `set -e`-safe form
  to a battery scenario. look-back: re-read every §4 signature against its consuming prose;
  the event-log line, `shadow.json` and the limits fields each have exactly one authoritative
  shape.
- [x] Step 11 (Finish): DONE — owner approval in chat 2026-08-11 («заканчивай полностью
  дизайн что бы можно было переходить к плану»); this ledger written and staged; hand-off
  updated to `NEXT: Plan` via `dev-hand-off`; backlog row updated; finish commit; session-end
  mechanical check (design doc committed, hand-off exists) run before reporting done.
  look-back: no rule/CLAUDE.md file is edited in THIS session (rule edits are §4.10
  Execute work), so no zero-context wording reader is due now — verified against the door
  contract before skipping it.
