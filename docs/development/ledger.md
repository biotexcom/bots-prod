# Ledger — conveyor-2-fix-5 · Plan session (2026-07-27, Opus 5)

Stage: Plan for fix-5 «manager card & four cases» (`dev-plan`). Ran in worktree `plan-fix5`
(checkout-claim: the fix-5 Design session — PID 3937943, alive — holds the main checkout;
`dev-setup.md` parallel-sessions rule). Deliverable:
`docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` (1958 lines, 17 tasks, two Execute
tracks). Merged to `master` at close.

## Step ledger

- [x] Step 1: DONE — read IN FULL: the design (`2026-07-24-conveyor-2-fix-design.md`, 606 lines,
  §4.5 + §4.6 + §4.7 verbatim), all 12 fix-5 ledger findings in
  `others/acceptance/conveyor-2/conveyor-2-fix.md` (F2-24 · 33 · 37 · 39 · 41 · 42 · 43 · 44 ·
  59 · 65 · 67 · 68 — the last three read whole, incl. the four cases and the cross-cutting
  standards), the hand-off, `docs/development/ledger.md` (fix-4 Post-work gotchas), and the
  source: `render/{track_line,track_b_stage_view,track_b_analyses_line,track_b_doctor_1st_line,
  track_b_treatment_line,idle_line,list_view,formatting,main_card,sub_track_b_menu,question_line}.py`,
  `services/{program_age_block,doctor_dispatch}.py`,
  `services/track_state/{question_state,priority}.py`, `handlers/{card,stale_flow_button}.py`,
  `handlers/track_b/inbox.py`, `mcp_producer_tools.py::_run_ask_doctor`,
  `adapters/donor_try_sink.py`, `lab/adapters/collected_set.py`, plus `handlers-potential.md`
  (auto-loaded) and the rules the design touches.
  look-back: I re-checked that I had read the CARD builders as well as the LIST ones before
  claiming they diverge — that pairing is the whole of T9, and a one-sided read would have
  produced a wrong plan. What I did NOT read end-to-end: `brain_dialog.py` (985 lines) and
  `producer_dialog.py` (682) — I greped their keyboards and states instead, so T5/T6 carry
  explicit executor notes («find the stripping path with this grep») rather than pretending I
  had pinned every line. That is stated in the tasks, not hidden.
- [x] Step 2: DONE — skill audit trail written into the plan §0.6, one line per skill.
  READ IN FULL: `python-idioms`, `error-handling-patterns`, `structured-logging`,
  `python-testing-strategies` (the four mandatory), `telegram-features`, `test-quality`,
  `python-design-patterns`, `python-layered-architecture`, `async-python-patterns`,
  `postgres-patterns`, `mock-telegram-server`, `dry` + all six `cards-*.md` + `dry-registry.md`.
  READ TARGETED: `redis-patterns` (FSM/session only). SKIPPED WITH PROOF: `fastapi-patterns`
  (no `api/` file in the phase map), `docker-*` (no deployment file), `python-performance`
  (no hot path — renders are ≤20 rows/page). `tighten-types`/`try-except` deferred to Execute
  by the skill's own rule.
  look-back: one real finding — `python-testing-strategies` contradicts `.claude/rules/testing.md`
  (strict-vs-auto asyncio mode, Supabase-vs-asyncpg). I did NOT edit the shared skill (not
  ours) and did NOT silently follow it either; it is proposed to the owner in plan §9. The
  habit I nearly missed: reading a skill and then quietly using the PROJECT rule without
  recording the conflict.
- [x] Step 3: DONE — reuse before new. Catalog check recorded as the REUSE-CATALOG ledger line
  (plan §0.7): all six card shards + `docs/system/dry-registry.md` read; per-concept verdicts —
  REUSE the card line builders (T9 is a de-duplication; the list twins ARE the N+1 instance),
  REUSE `format_full_text_block`/`compose_accordion_body` (T8), EXTEND `compute_question_state`
  (T10/T12) and `collected_set` (T14); explicit NON-reuse with reasons for
  `libs.telegram.speech`, `libs.telegram.board_card` (its card's own «3rd surface not migrated»
  verdict) and the group confirm keyboard. No probe re-run owed — the design's own probe
  (`others/acceptance/conveyor-2/reuse-probe-2026-07-24.txt`) covers every concept this Plan
  introduces.
  External-API ledger (plan §0.8) filled: aiogram `CallbackQuery.answer` (signature read from
  the INSTALLED package, `.venv/.../aiogram/types/callback_query.py`; 200-char text cap),
  `InlineKeyboardMarkup`/`styled_button`, `StatesGroup`/`StateFilter`
  (`brain_dialog.py:91-95` + the §34 drift-lock), asyncpg parameterized JSONB
  (`doctor_dispatch.py:80-97`). Zero new dependencies; zero deferred lines.
  look-back: I checked whether this phase introduces ANY new library before writing the ledger
  — it does not, which is why that ledger is short rather than absent. Two dry cards are
  FALSIFIED by this phase (`group_confirm`'s «F2-37 is a later phase», `speech`'s «inbox_items
  — fix-5 sweep»); I caught them while reading the cards and turned them into T17 restamp
  duties instead of leaving them to rot.
- [x] Step 4: DONE — design re-review for completeness. Ten ambiguities found and CLOSED by
  evidence, not by assumption (plan §2, C1–C10): the blue-state audit resolved to «doctor-1,
  doctor-2, analyses diverge; treatment does NOT» (proved by reading both builder sets);
  `_both_doctors_flight` resolved to «only the rare chain retires» (F2-67 «УПРОЩЕНИЕ» names the
  chain; F2-68 case-4 п.6 keeps the both-approved gate); the one-open-question belt resolved to
  per-performer (case-3 requires a scout ask beside an active doctor-1). One design claim that
  is a CODE claim without proof — the F2-67 residue («rejected never re-approved; the brain
  never dispatches, enforced by tool gating») — was NOT assumed true: it became an explicit
  verify-and-close step (T14 step 7) that must answer with file:line evidence.
  look-back: I did not ask the owner a single question this stage, which is correct only because
  every fork closed against the code or a verbatim owner ruling — I re-read each of the ten to
  confirm none was closed by my own preference. The one I nearly closed by assumption was C2
  (the rare chain): my first reading retired the whole gate, which would have opened the queen's
  flight early. Re-reading F2-68 case-4 п.6 caught it.
- [x] Step 5: DONE — plan written to
  `docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` (1958 lines): context briefing +
  architecture map + read-first + exact limits · norms & safeguards (10) · clarify log (10
  closed rows) · the RED evidence section · task graph · 17 tasks each with files (exact paths +
  line numbers), produced interfaces with signatures, TDD steps (RED → run cmd → expect FAIL →
  GREEN → re-run), a concrete Definition of Done and risk/rollback · the knowledge-sync task
  with per-artefact template invocations · spec-coverage map · owner proposals · test scope.
  Rider R1 honoured: the ten load-bearing guard/drift-lock tests are written verbatim and
  copy-pasteable, and the F2-65 toast texts are the owner's own authored strings, not re-worded.
  look-back: I checked that the two XL items the design warned about (grill §5.6) actually got
  split — T2/T3 and T10/T11/T12 — rather than shipped as monoliths. Where a test cites a symbol
  that does not exist YET (T6's `build_confirm_keyboard`, T9's helpers), I added an executor
  note saying so instead of letting him hit a red import and think the plan was wrong.
- [x] Step 6: DONE — self-verify gate run over the finished plan, one item per gate, all 16
  PASS/N-A, none left `[ ]` (plan §11). Machine-checked during the pass, not asserted:
  PATH-PIN — a 14-path existence sweep plus the spec files named in T17; it found ONE bad
  citation (`all_tools` is in `libs/llm/mcp/registry.py:192`, not `apps/doctor/mcp_tools.py`) and
  I fixed the test snippet before claiming the gate. CROSS-REFS — re-greped after the final
  numbering: 17 task headings vs 17 referenced ids, every §-pointer resolves, every clarify id
  used is within C1–C10. RED-FIXTURES — the headline fixture was RUN against live master
  (§3 quotes the output verbatim) and the false-green belt was identified with its cause.
  look-back: the gate earned its keep — I would have shipped the wrong `all_tools` path
  otherwise. What I did NOT do: run the OTHER tasks' fixtures live (only T9's headline and the
  structural T15 asymmetry were probed); T3/T14's new-module fixtures are the trivially-red
  class the skill exempts, but T10's two-histories fixtures are NOT probed — the plan says so
  in §11 rather than implying every fixture was executed.
- [x] Step 7: DONE — test scope recorded as the ONE canonical command `pytest tests/`
  (`testing.md` §1), with the note that subdir narrowing is for the edit-run loop only and every
  DoD «green» claim runs the full suite; the DB-container prerequisite is named.
  look-back: I did not re-run the full suite in this session — Plan writes no production code,
  so there is nothing of mine to go green; the only executions were the read-only RED probe and
  the path/cross-ref sweeps. Stating that plainly beats an unearned «suite green».
- [x] Step 8: DONE — this ledger + the hand-off update (`NEXT: Execute`) + the backlog row +
  the commit; worktree merged to `master`.
  look-back: I re-read the plan's §11 block before writing this ledger to confirm the gate block
  really is complete (the commit hook checks form, not truth — the truth check is mine).
