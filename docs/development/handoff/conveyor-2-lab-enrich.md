# Hand-off — conveyor-2-lab-enrich (ф3)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф3 conveyor-2-lab-enrich".
**Design:** the MULTI-PHASE parent `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
is the spec of record — read its §4.23-A map row ф3, plus the sliced sections §4.6-6/7/8 and
§4.11 (`blood_type_verified`). ф3 has NO own phase-design yet: writing it is this phase's Design
stage (refine the parent slice into a phase spec, as ф2 did with §4.20).
**Design:** WRITTEN — `docs/development/plans/2026-07-13-conveyor-2-lab-enrich-design.md`
(refines the parent §4.6-6/7/8 + §4.11 slice; forks resolved: №1 Variant A, №2 confidence gate,
№4 additive-only; capture carry-ins 2/3/4 collapsed to one task to hold Plan ≤16).
**Plan:** WRITTEN — `docs/development/plans/2026-07-13-conveyor-2-lab-enrich-plan.md`
(14-task zero-context TDD plan; self-verify gate PASS; done-gate `pytest tests/`).

## Checklist
- [x] Design · commit `33726c07`
- [x] Plan · commit `34e8c597`
- [x] Execute · commits `89a7247f`→`8c1b93e3` (T1–T14) + gate-fix `33377f05`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Lab-side enrichment of the doctor conduit: the УЗИ (ultrasound) Slot fields + panel fixes
(анкета/questionnaire slot, fluoro removal, AFC — antral follicle count), the blood hook, and the
`⚠️ УЗИ` card line. Slices §4.6-6/7/8 + §4.11 `blood_type_verified` of the parent design. ф3 is
INDEPENDENT of ф2 (both depend only on ф1, which is DONE); the owner may still re-slice.

## LOCKED decisions
- The parent design `2026-07-09-conveyor-2-doctor-design.md` is the single spec of record for all
  nine phases and SURVIVES until ф9's Post-work — never delete it here.
- ф3's scope = the parent's §4.23-A map row ф3 (+ §4.6-6/7/8, §4.11). Do not pull in ф4+ scope.
- Each Plan ≤16 tasks (exceed → owner re-slices) — a hard conveyor-2 constraint.

## SCOPE of next step
**Post-work** (`dev-post-work`) — the strict sequential quality gate that finishes the phase. Run
its chain over the Execute diff (the phase's commit range `89a7247f..HEAD`, NOT `main..HEAD` —
`main` = prod, ~1000 commits behind): `/lint` → `/test-quality` → `/audit` (+ its sub-audits) →
the `pr-review-toolkit:review-pr` reviewer fan-out (worktree-isolated; REMOVE every reviewer
worktree before the step-7 verify — a leftover copy reds every `rglob` drift-lock, retro P-note
2026-07-13). Fix every finding. Then delete this hand-off + the plan + the backlog row and SEED
the next phase (ф4 conveyor-2-core) from the parent design's §4.23-A map row ф4. The parent design
`2026-07-09-conveyor-2-doctor-design.md` SURVIVES (it lives until ф9's Post-work) — never delete it.

## Carry-in from ф2 Post-work — the Design MUST fold these in (owner decision 2026-07-13)
Four capture (ф2) residuals from the ф2 Post-work reviewer fan-out (full context in the close
commit `310264cb` body). They are NOT lab-enrich topic, but the owner folded them into ф3 so this
Design accounts for them. All touch only the `brain_dialogs` capture store, never the live lab UI.
Design each into the plan (or explicitly reject with a reason):

1. **Concurrent-operator dialog attribution.** The `open()` orphan is already FIXED (re-check after
   `find_or_create`, `libs/llm/capture/recorder.py`). RESIDUAL: the open-handle registry keys on
   `(surface, dialog_key)` where the lab `dialog_key` is the TOPIC (`send_id` / `-lab_id`), not the
   operator. Two lab operators typing in ONE topic at once → last-writer-wins, so operator A's ✅
   (`leave_claude_surface` → `close_for`) can close operator B's `brain_dialogs` row instead.
   **DECIDED — Variant A (owner 2026-07-13):** key the open-handle registry on
   `(surface, dialog_key, operator_id)` — each operator gets their OWN dialog per topic, so two
   operators never share a slot and A's ✅ can only ever close A's own dialog. Touches:
   `libs/llm/capture/model.py` (`DialogMeta.registry_key` → add the operator id to the tuple),
   `recorder.py` (`open`/`close_for`), AND — CRITICAL, do not miss — every `close_for` /
   `leave_claude_surface(surface, tid, …)` call site must now pass the operator id too, or the close
   key won't match the open key and the dialog leaks open. Reconcile with ф3's lab-side edits
   (shared files). Test: two operators, one topic, interleaved opens → two distinct `brain_dialogs`
   rows, each closed by its OWN operator's terminal action.

2. **Lost capture tail on graceful restart.** `libs/llm/engine/claude_runner.py::drain_pending_streams()`
   awaits every in-flight fire-and-forget stream, but `main.py`'s lifespan shutdown never calls it —
   so a deploy/restart can drop the last enqueued-but-unwritten turns of an in-flight dialog. NOT a
   Redis problem: the store is Postgres (durable); the fix is ORDER at shutdown — `await
   drain_pending_streams()` before `container.close()` in the `main.py` lifespan shutdown. One line,
   low risk; pre-existing + best-effort by design (D7 re-attaches on the next `open()`).

3. **`_close_capture` key source (Low).** `libs/flows/brain_dialog.py::_close_capture` passes
   `deps.dialog_key` to `close_for`, while `open()` registers under `meta.registry_key`. Current call
   sites agree, but it is an unenforced convention — a future adapter mismatch makes `close_for`
   silently no-op, leaking an open dialog. Fix: derive the close key from `capture_meta` (one source)
   or assert equality.

4. **`test_dialog_id_drift` is presence-only.** `tests/libs/llm/capture/test_dialog_id_drift.py`
   greps for `signals.dialog_id` PRESENCE, not per-write-tool count — a future write tool that omits
   the two-way `payload.dialog_id` stamp could ship green. Fix: assert per-tool (or count the stamps).
   Relevant because ф3 may add/adjust lab write tools.

## READ-FIRST
0. `docs/development/ledger.md` (Execute stage — the step-by-step record) + the plan's «Execute
   micro-divergence» / «Execute divergence (carry-in 2)» notes — what changed vs the frozen plan.
1. Parent design `2026-07-09-conveyor-2-doctor-design.md` — §4.23-A (the nine-phase map, row ф3),
   §4.6-6/7/8 (УЗИ slot fields + panel fixes), §4.11 (`blood_type_verified`, blood hook).
2. The ф1 lab intake / slotting code the enrichment builds on: `apps/lab/services/slotting.py`
   (`SlottingInput`, `apply_slotting`, `is_complete`), `apps/lab/services/lab_intake_service.py`,
   `apps/lab/models/snapshot.py`, `apps/lab/features/board/` (card render + УЗИ line).
3. The dry catalog (`.claude/skills/dry/SKILL.md`) BEFORE designing new slot/render helpers —
   the lab already has slotting + board-render machinery to reuse.

## GOTCHAS (from Plan — read before Execute)
- **SURROGATE_DONOR pelvic swap (T1, subtle).** `_SURROGATE_DONOR` is built by spreading
  `*_SURROGATE`, which carries `us_pelvis` (NOT the AFC variant) — probe-confirmed
  `SUR_DONOR pelvic ids == ['us_pelvis']`. The design wants the donor AFC pelvic there. So T1
  rebuilds `_SURROGATE_DONOR` with a comprehension that swaps `us_pelvis` → `us_pelvis_afc` in
  the spread; SURROGATE (non-donor) KEEPS `us_pelvis`. DONOR ALREADY has `us_pelvis_afc`.
- **Panel counts (T1).** Post-change: SURROGATE 33→34 (+анкета), SURROGATE_DONOR 36→36
  (−fluoro +анкета, pelvic swap net 0), DONOR 11→11 (−fluoro +анкета). Hardcoded count
  assertions to update: `tests/apps/lab/features/board/test_render.py:33` (33→34) and `:34`
  (stays 36); `tests/apps/lab/scenarios/test_lab_board_e2e.py:224` (SURROGATE 33→34). Анкета is
  `kind="analysis"` (a DOCUMENT), so the ultrasound-count tests (SUR=5, DON=2) are UNAFFECTED.
- **Blood validation lives in the TOOL layer (T6), not the service.** `_run_record` re-validates
  `blood_type` against `BloodType` (UNKNOWN="Не знаю" EXCLUDED) → `None` on garbage, mirroring
  the `_parameter` confidence re-validation (`mcp_tools.py:157`). `record()` receives an
  already-valid `str | None`. The hook fires only when a `blood_group_rh` slot was filled THIS
  call (`slot.filled and slot.file_id == inp.file_id`).
- **Variant A close-key (T11) — the 7 sites + `operator_id`.** `leave_claude_surface` gains a
  required `operator_id`; lab dialog passes `cb.from_user.id` (×2:
  `apps/lab/features/dialog/handlers.py` ~277/~321), producer/qa/text_input_cli pass `tid`
  (dialog_key == initiator_id == manager tid there): `producer_dialog.py` ~157/~554,
  `text_input_cli.py` ~188, `qa_tab_service.py` ~28/~39. `registry_key` → 3-tuple
  `(surface, key, initiator_id)`. `_close_capture` uses NEW `recorder.close_meta(capture_meta,…)`
  (single source, carry-in 3) — drops `deps.dialog_key`. The required kwarg makes a missed site a
  mypy/TypeError, not a silent leak. Automint handles (`register=False`) are unaffected.
- **Carry-in 2 is ordering only (T12).** `recorder.drain()` is ALREADY wired at container
  teardown (`libs/providers/dialog_capture.py:23`); the fix is `await drain_pending_streams()`
  (the fire-and-forget STREAM tasks in `claude_runner._pending`) BEFORE `container.close()` in
  `main.py` (~line 369), so producers finish enqueuing before the recorder drain flushes.
- **DRY cards (T11).** The `libs.llm.capture.model` + `.recorder` cards document the registry key
  `(surface, dialog_key)` — update both to the 3-tuple IN THE SAME COMMIT (CLAUDE.md standing
  exception 3).
- ф1 fixture traps that recur in lab tests: `period_started` is a ReasonCode (NOT an EventType);
  `contact_passports.doc_type` is a closed Literal; HISTORY renders only the CURRENT cycle.
- Timezone: any manager-facing date/day arithmetic uses `business_today()` / `now_tashkent()`
  from `libs/core/timezone.py` — never a naive clock (see `.claude/rules/timezone.md`).
- **NO migration** — all changes additive JSONB / existing columns. `tests/libs/test_migrate_fresh_db.py:77`
  (`applied == 37`) MUST stay 37; a task adding a `db/migrations/**` file is WRONG.

## GOTCHAS discovered in Execute (Post-work MUST read)
- **Full-suite gate ≠ per-module runs.** The scoped `pytest <path>` per task was green, but the
  FIRST full `pytest tests/` red 6 cross-task failures (noqa-count ratchet, `close_for` signature
  in `test_brain_dialog`, a missing symbol docstring, stale dry symbol shards, manager-skill
  Cyrillic). All fixed in `33377f05`. Lesson for any future edit here: run FULL `pytest tests/`,
  not a subdir.
- **The noqa-count ratchet is a hard gate.** `test_noqa_counts_do_not_grow` (baseline C901=52,
  PLR0912=10, PLR0915=37) forbids ADDING any `# noqa`. Two spots forced a refactor instead of a
  suppression: `apply_slotting` extracted `_fill_decisions(...)` (branches ≤12); `main.py`'s drain
  is a BARE exception-safe `await drain_pending_streams()` (complexity-neutral, no wrapper). See
  the plan's «Execute divergence (carry-in 2)» note.
- **`main.py::lifespan` carries PRE-EXISTING C901+PLR0912+PLR0915** (latent on HEAD — no test
  enforces ruff on it; `/lint` is git-diff-scoped). ф3's change is complexity-NEUTRAL, so
  `ruff check main.py` shows the SAME 3 errors as HEAD — NOT a ф3 regression. Do NOT "fix" them
  with a noqa (breaks the ratchet). Flagged to owner in process-observations.
- **Regenerate dry shards after ANY public-symbol change:** `uv run python -m
  tooling.dry.symbols.build_symbols` then commit `docs/system/dry-symbols/*` (the embedded sha
  bumps all six shards; `check_shards` compares symbol content, not the sha).

## NOT DONE / residual (mandatory)
- **Execute DONE, verified:** `pytest tests/` → `6380 passed, 1 xfailed` (25.15s, `-n auto`), the
  fresh full-suite done-gate. `/lint` clean on every touched Python file EXCEPT `main.py` (3
  PRE-EXISTING latent complexity violations, unchanged from HEAD — see GOTCHAS). All 14 tasks +
  the gate-fix committed (`89a7247f`→`8c1b93e3`, `33377f05`).
- **Post-work NOT started** — the reviewer fan-out / `/audit` / `/test-quality` chain is the
  remaining gate. The T12 drift-lock was mutation-verified this session but the broader
  mutation/property pass (`/test-quality`) is Post-work's.
- **ф3 is NOT DEPLOYED** (whole conveyor-2 waits for the owner's big-bang; cherry-pick to prod is
  blocked by the apps-move, per the Обзвон-1 deploy-blocker note). ф3 inherits this.
- **Two plan micro-divergences** (both NOTED in the plan, both green): T6 folds the minimal
  `record(blood_type=…)` param in (T8 adds the fire logic); carry-in 2's noqa resolution → bare
  drain + `_fill_decisions` extraction (ratchet). No design change.
- **Pre-existing lab-intake MANAGER-SKILL freshness drift** found but NOT fixed (out of ф3 scope):
  §4/§5 say «week / 2 months», code is a 14-day threshold; `⛔ Старше 2 месяцев / 2 oydan eski` is
  stale (code = `2 недель / 2 haftadan eski`); `ACCEPTED_STALE` shown as live but is legacy-read
  only. Its own follow-up doc-sync — flagged to owner.
- **process-observations: 2 lines appended this session** — (1) main.py latent-complexity gate
  tension vs the noqa ratchet; (2) the pre-existing lab-intake skill freshness drift + the
  rule-7 audit only firing when a phase touches the skill.

## NEXT
Post-work — invoke `dev-post-work` → run the quality-gate chain over `89a7247f..HEAD`, fix every
finding, then delete this hand-off + plan + backlog row and seed ф4 conveyor-2-core.

## OUT of scope
- ф4+ scope (core tables/groups/dispatch, verdict, plans-gates, messaging, triage, questions).
- Any redesign of the parent §4.x sections (the 4 capture carry-ins above are bug/hardening fixes,
  NOT a redesign of the capture spec).
- Deployment — separate, owner-authorised step.
