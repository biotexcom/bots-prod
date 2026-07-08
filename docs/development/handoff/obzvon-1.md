# Hand-off — Обзвон-1 (card недозвон: cause-codes + 7→4 merge + confirm)

**Backlog row:** `docs/development/backlog.md` → call_bot → "Обзвон-1 …".
**Design:** `docs/development/plans/2026-07-07-obzvon-1-design.md` (READ FIRST — the full spec).
**Seed (context only):** `docs/development/plans/2026-07-07-obzvon-disposition-redesign-archive.md` (§A/§E/§F/§G + owner decisions).
**Plan:** `docs/development/plans/2026-07-07-obzvon-1-plan.md` (9 TDD tasks T1–T9 — the Execute script).

## ⚠️ DEPLOY BLOCKER (surfaced at Post-work 2026-07-07 — OWNER DECISION NEEDED)
The "partial cherry-pick onto `main`" deploy premise (below, and in the backlog + seed
§Деплой) is **NOT VIABLE as written.** `main` (= prod, CI/CD-on-push) still has the
**pre-restructure `call_bot/…` layout**; the `apps/` move `c8efd083`
(*refactor(apps-move): move call_bot/ → apps/call_bot/*) is one of **706 undeployed
`main..master` commits** and is NOT on `main`. This phase touches `apps/call_bot/…`,
which **does not exist on `main`** — so a cherry-pick silently creates orphan files at
`apps/call_bot/…` (T1/T2 "apply" but wrong) then conflicts (T3+), proven in an isolated
worktree off `main`. Evidence: `git cat-file -e main:apps/call_bot/features/trainee/templates/contact_card.py`
→ absent; `main:call_bot/…/contact_card.py` → present; `git merge-base --is-ancestor c8efd083 main` → false.
**The phase CODE is complete + quality-gated + green on master** — only the deploy
MECHANISM is blocked. Owner must choose the deploy path (see «⚠️ Owner — proposals»):
deploy the pure `apps-move` restructure to `main` FIRST (then cherry-pick applies cleanly),
OR port the diff to `main`'s `call_bot/…` paths, OR ship in the big-bang. **Do NOT deploy
until decided.** Every "Деплой ЧАСТИЧНЫЙ (cherry-pick)" note for Обзвон-1/2/3 + WA2 inherits
this precondition.

## Checklist
- [x] Design · commit `f6140f9f`
- [x] Plan · commit `892168ac`
- [x] Execute · commits `579a5065`(T1) → `697c5f93`(T9) — full SHA list in «DEPLOY manifest»
- [x] Post-work · commit `6481898a` (fixes) + docs commit — quality gate PASSED; deploy BLOCKED (above)

## WHAT this phase is
Fix the обзвон "not-reached" card: (A) unknown `(state,cause)` shows "📞 Не дозвонилась" not
"Неизвестная ошибка", and only `FAIL/1` auto-trashes; (E) merge the 7 not-reached buttons to 4
(reuse the `no_answer` disposition; retire `busy`/`phone_off`/`unavailable` to LEGACY, kept in enum);
(F) bold state header above the buttons; (G) confirm every итог before applying (esp. trash), with
the pending итог stored on the Redis `ContactState` blob so it survives a card re-render AND a bot
restart. No migration, no LLM, no external API — all in `apps/call_bot/` + one `libs/models/enums.py`
comment. Absorbs & supersedes the deleted Phase 83.

## LOCKED decisions
- **Confirm mechanism = pending итог on `ContactState` Redis blob** (design §2.4 Option B) — restart-
  safe + reload-safe + max reuse. Round-trip (callback-data-only) REJECTED (confirm lost on any
  re-render); `libs/flows/preconfirm` REJECTED (FSM vs callback-only trainee surface). Do NOT revisit.
- **Reuse `no_answer` for the merged button** — no new enum value, no `assign_batch`/STREAK change.
- **`busy`/`phone_off`/`unavailable` stay in `Disposition` enum** (LEGACY comment) — backward-read of
  old rows + stale cached keyboards. NEVER delete them.
- **Auto-trash = `(FAIL,1)` only** (741-recording evidence); everything else = not-reached, no trash.
- **Bold header REPLACES the plain State-1 status line** (не добавляется); State-2 keeps
  "Результат звонка:" fed by the state-aware combo text. Two different strings, two different states,
  two different fixes (§F header, §A combo). (Owner asked twice — this was the confusing bit.)
- **No migration in this phase.** Snooze/`other`/migration 021 belong to Обзвон-2.

## SCOPE of next step (Post-work)
Execute is COMPLETE — all 9 tasks shipped, one commit each (see «DEPLOY manifest»). Post-work runs
the strict sequential quality gate (`dev-post-work`): `/lint` → `/test-quality` → `/audit` (+ the
other pre-deploy audits) over the phase diff, then `/pr-review-toolkit:review-pr`, fix every
finding, then the orphan sweep + produce the FINAL deploy manifest and set `NEXT:` to the deploy
session (or close the phase). The shift-left pass this Execute session (tighten-types + try-except +
an inline low-effort bug pass, all 0-change) means the gate should CONFIRM, not repair.

## READ-FIRST (Post-work session)
1. `docs/development/ledger.md` — the Execute step ledger (§1–§7 with per-step evidence + the 9
   commit SHAs). Read it FIRST to see exactly what shipped and the one deselected pre-existing
   failure.
2. This hand-off's «DEPLOY manifest» + «NOT DONE» — the cherry-pick SHA list, the single `libs/`
   touch, and the owner's uncommitted `MODEL_SONNET` test-failure caveat.
3. `docs/development/plans/2026-07-07-obzvon-1-plan.md` §Global Constraints (deploy = partial
   cherry-pick) — Post-work runs the FULL suite + audits ON A BRANCH OFF `main` after cherry-pick,
   never trusting green `master`.

## DEPLOY manifest (Post-work FINAL — but see «⚠️ DEPLOY BLOCKER»)
**Precondition (NEW):** these SHAs cherry-pick cleanly ONLY onto a `main` that already has the
`apps/call_bot/…` layout (i.e. after `c8efd083` apps-move is on `main`). Against today's
pre-restructure `main` they do NOT apply as a cherry-pick — resolve the layout first (owner
decision). The `libs/models/enums.py` hunk (T3) is a red herring: it applied cleanly in the
worktree test; the real blocker is the whole `apps/` prefix.
Order (oldest→newest), all inside `apps/call_bot/` + its tests + `docs/` + the manager
skill, EXCEPT the one flagged `libs/` touch:
1. `579a5065` T1 — state-aware call result text (`contact_card.py` + tests)
2. `44b04c39` T2 — widen `_KNOWN_COMBOS` (`call_end.py` + tests)
3. `1b7ca563` T3 — 7→4 merge + relabel + LEGACY comment — **⚠️ touches `libs/models/enums.py`**
   (comment-only, inside `class Disposition` which is identical on both branches → should apply
   cleanly; that file carries 57 undeployed `main..master` lines — the phase's ONLY `libs/` touch)
4. `e03b044d` T4 — bold state headers (`contact_card.py`, `render_card.py` + tests)
5. `3f85a068` T5 — `pending_disposition` blob field + discipline (`call_state.py`,
   `redis_call_state.py`, `call_state_view.py` + tests)
6. `1a4b39dd` T6 — confirm render + keyboard + templates (`render_flags.py`, `render_card.py`,
   `disposition.py` + tests, incl. the `_has_disposition_buttons` drift-lock helper)
7. `2d6e82d0` T7 — `disp_ask`/`disp_back` handlers (`handlers/disposition.py`, `callbacks.py` + tests)
8. `2f189fe1` T8 — E2E confirm gate (new `scenarios/test_disposition_confirm_e2e.py`)
9. `697c5f93` T9 — docs sync (`disposition.md`, `sip-cause-codes.md`, `redis-keys.md`,
   `call-disposition/SKILL.md`)
10. `6481898a` Post-work — not-found toast on the 3 disp handlers (`handlers/disposition.py`
    `_fetch_card_or_not_found`) + `_NOT_REACHED_STATES`/`ANSWER` typed to `CallResult`
    (`contact_card.py`) + 4 test additions (`test_disposition_handler.py`, `test_unitalk.py`,
    `test_disposition_confirm_e2e.py`). All inside `apps/call_bot/`.
The hand-off/ledger/backlog commit that follows is NOT part of the deploy (docs-process only).

## GOTCHAS
- **`action="disposition"` is reused as the confirm-✅ apply action.** Itog buttons switch to
  `disp_ask`; the ONLY remaining emitter of `disposition` becomes the ✅ button → existing
  `_on_disposition` is the confirm-yes handler, unchanged. Verify no other emitter is introduced.
- **`set_result` clears pending** → a duplicate/late `CALL_END` re-render drops an on-screen confirm
  back to the buttons card. This is ACCEPTED (safe, re-tappable); do NOT try to carry pending forward.
- **Stale cached keyboard at deploy** emits `disposition` directly (applies without confirm, one-time)
  or a retired `busy`/`phone_off`/`unavailable` (still classifies) — both safe, self-heal on re-render.
  This is WHY the three stay in the enum.
- **Corrupt `pending_disposition`** must parse via the same `Disposition(raw)`/`ValueError→None` guard
  as `selected_disposition` — falls through to the buttons card, never crashes the render.
- **Card is HTML** (`infra.py:93`), so bold headers use `<b>…</b>`; keep i18n `_t(ru,uz)` + a UZ-branch
  test per new template (`templates.md §11`).
- **`_SELECTED_TEXT["no_answer"]`** points at `btn_no_answer` → relabelling it also changes the
  "Выбранный статус:" text automatically (no separate edit).
- **`call_result_busy`/`call_result_no_answer`/`call_result_dropped`** — caller-grep DONE at Plan
  (2026-07-07): production callers = the combo map only (+ their own direct tests) → T1 DELETES the
  three methods and their direct tests (plan Clarify #2). Do not resurrect them.
- **`_RESULT_BY_COMBO` slimmed to 4 entries** (ANSWER/16, FAIL/1, NOMONEY/16, BUSYOUT/16) — the
  state-aware fallback covers NOANSWER/BUSY/FAIL incl. `cause=None`; behaviour identical to the
  design table (plan Clarify #1). Bonus: `call_result_text` gains `cause: int | None` → REMOVE the
  `# type: ignore[arg-type]` at `render_card.py:71` in T4.
- **`disp_back` pack literal is proven:** `TraineeAction(action="disp_back", contact_id=42).pack()`
  → `'trainee:disp_back:42:'` (trailing colon = empty value). T6's keyboard test uses it verbatim.
- **`disp_ask` on an empty/reset blob** (stale keyboard after `/start`): pending lands in a minimal
  blob, card renders INITIAL/CALLING (pending invisible), next `set_calling`/`set_result` clears it.
  Accepted, no guard (plan Clarify #4).
- **`test_pipeline_entry_e2e.py` stays UNCHANGED** — its direct `action="disposition"` click now
  doubles as the stale-cached-keyboard regression (plan Clarify #8). New confirm E2E is a NEW file
  `tests/apps/call_bot/scenarios/test_disposition_confirm_e2e.py` (T8).
- **R1 rewrite** (`_mutate_fields` shared by `set_answered`/`set_disposition`/new setter): the
  existing `TestDisposition`/`TestSetAnswered` tests must pass UNEDITED — that is the
  behaviour-preservation proof (T5 Step 4).
- **Pipeline итог confirm** (`wants_program`/`thinking`): ✅ still runs the atomic
  `_apply_pipeline_disposition`; confirm only gates the trigger — transaction untouched, popup path kept.

## NOT DONE / residual (mandatory)
- **Pre-existing unrelated test failure (NOT obzvon-1).** `pytest tests/apps/call_bot/ tests/libs/`
  → 2366 passed, 1 failed: `tests/libs/llm/engine/test_normalizer_surface.py::
  test_build_normalizer_config_shape_manager` (`cfg.model` sonnet≠opus). Root cause: the OWNER's
  **uncommitted working-tree change** `libs/llm/engine/normalizer_surface.py:131`
  `model=MODEL_SONNET` («TEMP TEST (uncommitted, owner request 2026-07-07) … revert to MODEL_OPUS
  after testing»). Proven not mine: passes under `git stash -u` at base `cd8281ec` AND at every
  obzvon-1 commit in isolation; `git diff cd8281ec..HEAD` is EMPTY for that file; it is a lab/LLM
  surface outside `apps/call_bot`. Gate deselecting it → **2366 passed**. Do NOT touch the owner's
  file. When Post-work reruns the suite it will see the same 1 failure — deselect it or expect the
  owner to have reverted the TEMP change by then.
- Post-work + the deploy session are pending (Execute complete). The deploy is a **partial
  cherry-pick** of the 9 SHAs in «DEPLOY manifest» onto a branch off `main` — `git merge master →
  main` is FORBIDDEN (master ~689 commits ahead). Owner's explicit go required to deploy.
- `_KNOWN_COMBOS` additions are seed-derived (`FAIL 18/27/28/31/65`); the novel-combo belt still
  logs any truly new combo, so under-listing self-corrects — widen later from prod logs if needed.
- Two mechanical fix-forwards were applied inside their tasks (plan snippets are new code): `import
  pytest` in `test_unitalk.py` (T2); `_has_disposition_buttons` helper flipped `"disposition"` →
  `"disp_ask"` in `test_card_disposition_redis_source.py` (T6, root-caused as the action-rename
  drift — behaviour unchanged, buttons still render). Both listed in the T6 commit / deploy manifest.
- `process-observations.md`: 0 lines appended this session (honest zero — no rule/skill defect hit).

## DEPLOY = partial cherry-pick — MANDATORY (owner 2026-07-07; full rules: seed §Деплой)
This phase ships to prod ALONE — `master` is ~689 commits ahead of `main` (Конвейер/lab held back);
`git merge master → main` is FORBIDDEN for this phase.
- **Execute:** keep the diff inside `apps/call_bot/` + its tests; any `libs/` touch → its own line in
  this hand-off (cherry-pick conflict candidate); never rely on undeployed code (check with
  `git diff main..master -- <file>`) without an explicit note here.
- **⚠️ libs/ touch #1 (T3, planned):** `libs/models/enums.py` — comment-only LEGACY note above
  `Disposition.BUSY/PHONE_OFF/UNAVAILABLE`. That file carries **57 undeployed `main..master`
  inserted lines** (Surface/LlmProvider/etc. enums, verified 2026-07-07) — cherry-pick conflict
  candidate; the hunk sits inside `class Disposition`, which is identical on both branches, so it
  should apply cleanly. The phase's ONLY libs touch.
- **Shared working tree:** конвейер sessions run in PARALLEL in this same checkout — `git add` ONLY
  your own files, NEVER `git add -A`/`git commit -a`. A stray `apps/lab` file inside a phase commit
  rides the cherry-pick straight to prod.
- **Post-work:** produce the **deploy manifest** in this hand-off — exact SHA list of every phase
  commit (cherry-pick order) + the phase files that also carry undeployed `main..master` changes.
- **Deploy session:** branch off `main` → cherry-pick the manifest SHAs → FULL test suite +
  pre-deploy audits ON THAT BRANCH (green `master` proves nothing) → merge to `main` → push/deploy
  ONLY on the owner's explicit go.

## ⚠️ Owner — proposals (Post-work 2026-07-07)
- **[BLOCKER] Deploy path for Обзвон-1 — decide before any deploy.** `main` is pre-`apps/`-restructure
  (see «⚠️ DEPLOY BLOCKER»); cherry-pick onto today's `main` is impossible. Options:
  (1) deploy the pure `apps-move` restructure (`c8efd083`) to `main` on its own first — it is a
  mechanical move (`/prove-pure-move` candidate), after which the 10 SHAs cherry-pick cleanly;
  (2) port the diff onto `main`'s `call_bot/…` paths by hand (fragile — the code also leans on other
  undeployed `apps/call_bot` APIs, so this likely pulls in more than obzvon-1); (3) fold Обзвон-1 into
  the big-bang deploy with конвейер/lab. Recommendation: **(1)** — smallest, safest, and it un-blocks
  Обзвон-2/3 + WA2 which inherit the same premise. This is a deploy-strategy call, not a code change.
- **[docs]** The backlog rows for Обзвон-1/2/3 + WA2 and the seed §Деплой all say "Деплой ЧАСТИЧНЫЙ
  (cherry-pick в `main`)" — that instruction is only true AFTER the layout precondition is met; worth
  a one-line correction when the owner picks a path (backlog is `docs/development/**`, editable).

## NEXT
**Owner deploy-strategy decision (see «⚠️ Owner — proposals» #1).** The dev cycle
Design→Plan→Execute→Post-work is COMPLETE and the quality gate PASSED (ledger `## Step ledger`,
steps 0–8, all green; fixes `6481898a`). Deploy is BLOCKED on the `main` layout precondition — it is
a separate, owner-authorised step and cannot proceed as a cherry-pick until the owner picks a path.
Artifacts (design, plan, this hand-off, backlog row) are **intentionally KEPT, not deleted** at this
Post-work: the deploy is unresolved, so the manifest + blocker context must survive (they stay
referenced by the backlog row → not orphans). Once the owner unblocks and the deploy lands, a
follow-up can delete them (git log = archive).

## OUT of scope
`other`/LLM triage/snooze/migration 021/`contact_triage_events` (Обзвон-2); trash recovery of ~3630
numbers (Обзвон-3); `already_client`; any change to `assign_batch`/`STREAK_DISPOSITIONS`/
`noanswer_streak` or the call-reappear rules (`_CALL_AFTER_DISPOSITIONS`/`_NO_CALL_COMBOS`).
