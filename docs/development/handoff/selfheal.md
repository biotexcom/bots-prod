# Hand-off — selfheal-ф5 (CLAUDE.md rewrite)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» → "selfheal-ф5 — CLAUDE.md rewrite".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — §D
CLAUDE.md, §I file deaths, D4 blocks, D13 "where to find things" map, D28 compact-instructions;
ONE design serves all nine phases, no further designs; it lives until ф9's Post-work).
**Plan:** `docs/development/plans/2026-07-23-selfheal-f5-plan.md` (executed; carries 3 Execute
amendments — clarify 9 + T3 numbering/staging note — read them, they narrate real traps).

## Checklist
- [x] Plan · commit `404d1248`
- [x] Execute · commits `9074b8f1` (T1) `e6aac815` (T2) `a8bbdd2d` (T3 «да») `620a76af` (T4 «ok»)
  `69f8cdf2` (T5) `4954102c` (T6) + amendments `81f3d75b` `1382bf90`
- [ ] Post-work · commit `<hash>`

## WHAT shipped at Execute (all 6 tasks, in order)
- T1: «Claude budget» → `.claude/rules/claude-budget.md` (pure move, proof: multiset 33004=33004);
  DI:19 repointed; zero-broken-links guard born (`_DEAD_CLAUDE_ANCHORS` +
  `test_no_stale_claude_md_citations`, backtick-stripping — clarify 9).
- T2: `.claude/rules/architecture.md` + `.claude/rules/markdown-style.md` born; Pre-deploy gate +
  Git workflow → `process.md`; `.env` line → `dev-setup.md`; 4 repoints (process/logging/
  dev-hand-off/dev-design). Proof: 33004→33001, −3 = the dying `## Stack` duplicates.
- T3 (owner «да»): `rules-gate.sh` covers root `CLAUDE.md` (RULES filter + guard-strip);
  `require-agent-model-tag.sh` cites `agent-models.md`; battery cases 8c/8d/8e (NOT 9 — collision);
  `approved-config.sha256` regenerated.
- T4 (owner «ok» on the full text in chat): CLAUDE.md 85→**31 lines** — `# Clinic Bot` + process +
  self-heal order + 8 principles + D13 map + `# Compact instructions`; agent-models NOTE deleted;
  shape guard `test_claude_md_rewrite_shape` + final anchors (incl. `"During development"` —
  clarify-8 timing honoured).
- T5: doors table row → **OPEN — rules-gate live** (guard pair named); spec check: no
  `docs/system/tooling/selfheal.md` edit needed (grep 0 hits).
- T6: harden `claude-md.md` Guardrails synced to the post-ф5 estate (self-check §1–§4b run;
  §5 probes deferred — see NOT DONE).
Suite green after every task: `pytest tests/` → 7642 passed, 1 xfailed (was 7641; +1 = shape test).

## LOCKED decisions (ф1–ф4 ones stand — never re-litigate)
- ONE design for all nine phases; no further designs (D30 map, owner-locked 2026-07-21).
- Limits FROZEN (D22); doors reopening is the owner's alone (D27.2); ф4 works caps stand.
- Machine time UTC (D25); only the systemd trigger is 03:00 Europe/Kyiv.
- Report = DB rows only, NO Telegram (owner word, ф4).
- The $10/run budget meters the REPAIR LOOP only (owner «оставить 10», 2026-07-22 — CLOSED).
- File accumulators are DEAD (ф4 T10); observations via `uv run python -m tooling.selfheal.journal`.
- ф5 Execute (owner, 2026-07-23): T3 hook batch installed on the «да»; T4 rewrite committed on the
  «ok» — both checkpoints honoured, quoted in the ledger (git `efbde77e`..`4954102c`).
- The CLAUDE.md door is now OPEN via rules-gate (D18) — the doors table in `selfheal.md` is the
  authority; CLAUDE.md carries ONE governance line only.

## SCOPE of next step (Post-work)
Run `dev-post-work` over the ф5 delivery (8 commits, `81f3d75b`..`4954102c`): /lint →
/test-quality → /audit → reviewer fan-out (allowed at Post-work) → fixes → close the phase
(delete plan + this hand-off + backlog row, seed nothing — ф6+ are AUTONOMOUS after the TRIAL).
Owner report per `owner-report.md`.

## READ-FIRST
1. The plan (with its 3 Execute amendments) — the map of what moved where.
2. `docs/development/ledger.md` — the Execute step ledger + session findings block.
3. `tests/test_selfheal_guards.py` — both new guards (citations + shape).
4. `git log efbde77e..4954102c` — every commit narrates its own proof.

## GOTCHAS (carry-overs + NEW from Execute)
- **NEW — inert hooks (repair 138):** the Execute session ran from `/root`, NOT the repo root →
  NO repo hook fired all session (marker gate, rules-gate, ledger gates, session-start line).
  Every gate was satisfied by construction (battery + staged guard tests), but if Post-work runs
  the same way, its ledger/commit gates will be inert too — LAUNCH THE SESSION FROM
  `/root/clinic-bot`, and treat gate-silence as suspect.
- **NEW — foreign dirty file:** `docs/development/conveyor-5-brain-case-bank.md` (+14 lines,
  F2-65, owner-dated 2026-07-23) sat uncommitted in the tree mid-Execute — not ф5's, left
  untouched, every ф5 commit staged explicit paths. Needs an owner word (whose commit is it?).
- **NEW — `/prove-pure-move` defect (repair 134):** its `find` scans gitignored trees → 2.5MB
  phantom output on this repo; the working substitute is the same multiset over
  `git grep -hE '.' <ref> -- '*.md'` at both refs.
- rules-gate law unchanged: a promise-adding edit to rules/CLAUDE.md stages the guard-test file.
- Naked promises relocated AS-IS into `architecture.md` (500ms, Redis-state) — pre-existing guard
  debt, surfaced not fixed; a Post-work reviewer flagging them should read plan §Norms first.
- `tests/libs/docs/test_docs_system_structure.py` pins `docs/system/tooling/selfheal.md` — T5
  proved no spec edit needed; keep it that way unless a reviewer finds a real contradiction.
- Agent-tool worktrees IGNORE the `worktree.baseRef` pin — give any dispatched reviewer the
  expected HEAD sha (`4954102c`) and make it verify (bit ф4's Post-work live).

## NOT DONE / residual (mandatory)
- Post-work itself (this hand-off's NEXT) — nothing of the /lint → reviewers → close chain ran.
- harden self-check §5 zero-context probes over the edited `claude-md.md` — deferred from T6
  (subagents forbidden at Execute); run at Post-work if judged worth it.
- The TRIAL (2 Saturdays, dedicated branch) — AFTER ф5 closes; then ф6–ф9 autonomous.
- The repair loop has still never run against a real `claude`; `state.doors` in the DB stays
  closed (owner-only).
- Rot checker live yield unjudgeable until ф6 passportization (144 artifacts in newborn grace).
- Open repairs waiting on the owner: `retro18-p9-brain-cyrillic-guard`, 59 (others/ sweep),
  130, 131, 132 (D28 provenance), 133 (Commands doors row). NEW this session: 134, 138.
- Hook fire-log accounting (D7) still has no substrate — owner button (proposal row exists).
- Deferred ф4 test coverage (reasoned, unchanged): exception-path tests for `retro.revert_landed`
  + `archive.py` OSError branches + `checker.scan_artifact` absolute-path branch.
- `process.md` «Hard boundaries» still says rules are READ-ONLY while the rules door is open
  since ф2 — NOW ALSO stale about `CLAUDE.md` (door open since T5) — candidate reword through
  the open rules door; surfaced again, still out of ф5 scope.

## Self-review (mandatory)
- MISS (caught in-session): the plan's guard anchors were backtick-blind — the T1 guard came up
  VACUOUSLY GREEN where the plan promised RED. Caught by refusing the unexpected PASS; plan
  amended BEFORE any file moved. Lesson recorded in clarify 9.
- MISS (plan, caught at T3): battery case numbers 9/9b/9c collide with cases 9–16 of other
  hooks; and the staged-hooks dir needs the WHOLE `.claude/hooks/` copy (lib sourcing = case 8b's
  own law). Both amended in `1382bf90`.
- Process finding: hooks inert all session (repair 138) — the accountability layer needs the
  session launched from the repo root; nothing in the estate warns about this today.
- Observations journaled this session: 2 (repairs 134, 138).

## NEXT
Post-work — invoke `dev-post-work` over commits `81f3d75b`..`4954102c` (8 commits, the ф5
delivery). Launch the session from `/root/clinic-bot` (see GOTCHAS).

## OUT of scope
The TRIAL itself (owner-gated, after ф5) · ф6–ф9 (autonomous) · reopening the DB `state.doors`
switch (owner-only) · editing `.claude/hooks/**`/`settings.json` beyond the T3 owner-clicked
batch (shipped) · prod brains · Telegram delivery · frozen owner limit values · the Commands
doors-table row (repair 133, owner) · any non-CLAUDE.md estate restructuring (ф7/ф8 own those).
