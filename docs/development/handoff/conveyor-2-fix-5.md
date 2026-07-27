# Hand-off — conveyor-2-fix-5 (manager card & four cases)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-5".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.5 fix-5 detail — TWO Execute tracks · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design
serves all phases; fix-6 §4.5b is NEXT-next).
**Plan:** — not written yet

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-5 «manager card & four cases» — the manager-side card machine and DM surfaces, CODE ONLY
(brains untouched until fix-6): buttons never removed (red + toast, F2-65 door machine) · age
pinned at process entry · DM buttons ✅/◀ + always-writable (F2-37) · cancel while thinking ·
accordion parity + drift · bold verdict labels · blue-state list audit · F2-68 cases 1/3/4 +
the question accordion model (accordion-first, doctor AND lab) · the universal line law (a
row shows ONLY the current state) · role separation EXPLICIT: the ф6 donor-try node retires
(`record_donor_answer`/`EventDonorTrySink` — the brain-dialog half moves to fix-6), forwards
carry ALL cycle submissions (`donor_slice` retires), the queen sweep fires after ANY verdict
incl. `preliminary_approved`, scout asks carry her analyses when they exist.

## LOCKED decisions (inherited — never re-litigate)
- 5+1 phases · ONE design; brains change ONLY at fix-6 (§4.5b) and the Conveyor-5 polygon
  (case-bank carrier: `docs/development/conveyor-5-brain-case-bank.md`). Riders R1–R3.
- `_both_doctors_flight` retires HERE (deferred from fix-4 — reconciliation §4.6).
- fix-4 shipped mechanisms fix-5 builds on: the shared `board_card` layout core, the F2-62
  twin-recreate (now failure-isolated per copy — post-work), `preliminary_approved`
  (F2-67; its composed summary is `__post_init__`-mandatory since post-work), the F2-68
  case-2 nine-state glyph grammar (owner-pinned — do not add glyphs). The bare-🧪
  topic-title collision (`preliminary_approved` vs a treatment-less `cure_first`
  both title as «🧪 Фамилия И.») is ACCEPTED — owner in chat 2026-07-27,
  «оставляем как есть», shown the rendered list — never re-raise it.
- Stage-model policy (owner 2026-07-27, `agent-models.md` table): phase-scoped Design on
  Opus 5 + ultracode · Plan/Execute Opus 5 + xhigh + fast · Post-work on Fable.

## SCOPE of next step (Design — IN PROGRESS)
Design is being written in a PARALLEL live session (owner rulings landing directly on
`master` as `conveyor-2-fix-5:` commits since 2026-07-26 — question model, universal line
law, ONE action line, bold verdict labels). Do NOT start a second Design session. When that
session completes, it updates THIS hand-off (ticks Design, re-aims SCOPE at Plan).

## READ-FIRST
1. Design §4.5 (both Execute tracks + the preparatory confirm-flow-duplicate-families
   refactor) and §4.6 (the reconciliation rows that bind fix-5).
2. `git log --oneline --grep="conveyor-2-fix-5"` — the owner-ruling commits the parallel
   Design session has already landed; they supersede older §4.5 wording where they conflict.
3. `docs/development/ledger.md` — fix-4 Post-work's step ledger: the reviewer findings that
   touched files fix-5 will edit (board_service recreate isolation, card_ops not-modified
   semantics, the checklist derivation).

## GOTCHAS (inherited from fix-4 post-work — the next stages touch these files)
- `card_ops.edit_card_caption` now returns True on a benign «message is not modified» —
  callers must NOT re-add a lost-twin recreate on that path (post-work fix, tests pin it).
- Each `_recreate_copy`/`_recreate_card` degrades on its OWN (Telegram + asyncpg); the lab
  binds the fresh id BEFORE pinning. Tests pin both — do not "simplify" the guards away.
- The two grep-based drift-locks (`test_clock_freeze_drift`, `test_no_hardcoded_action_icons`)
  false-fire on PROSE naming their markers — reworded comments are the workaround; the
  Saturday run owns the real fix (selfheal repair 179).
- Rule-guard tests that read git state false-fire in WORKTREES — only a main-checkout run
  is a verdict (`dev-post-work` step-6 rule).
- `ruff format` on whole directories reformats inherited debt — format only files you changed.

## NOT DONE / residual (mandatory)
- Design not started by a cycle session — it is mid-flight in the parallel owner session
  (see SCOPE); nothing else attempted.
- Journaled to the selfheal DB this session: 0 (fix-4 post-work journaled its findings into
  the owner report instead — nothing estate-defect-shaped remained after the in-session
  repairs).

## Self-review (mandatory)
- Seed grounded on the design §4.5 + backlog row + the fix-5 commits already on `master`
  (`78203df2..b43b9513` at seed time); the parallel-session status is the one fact a fresh
  session could not learn from the docs alone — stated twice (SCOPE + backlog row) on purpose.

## NEXT
Design — ALREADY RUNNING in the parallel session; a fresh session must NOT invoke
`dev-design` while that session lives (check `git log --grep="conveyor-2-fix-5"` freshness
/ ask the owner). After it completes: NEXT becomes Plan — invoke `dev-plan` →
`docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md`.

## OUT of scope
Any `ai/**` brain edit (fix-6 + polygon only) · fix-6's case-bank application · the
Sonnet→Opus builder switch (F2-17, Conveyor-5) · the pre-existing repo-wide ruff/format
debt · any deploy or merge to `main`.
