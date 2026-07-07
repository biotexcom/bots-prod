# Hand-off — Обзвон-1 (card недозвон: cause-codes + 7→4 merge + confirm)

**Backlog row:** `docs/development/backlog.md` → call_bot → "Обзвон-1 …".
**Design:** `docs/development/plans/2026-07-07-obzvon-1-design.md` (READ FIRST — the full spec).
**Seed (context only):** `docs/development/plans/2026-07-07-obzvon-disposition-redesign-archive.md` (§A/§E/§F/§G + owner decisions).
**Plan:** `docs/development/plans/2026-07-07-obzvon-1-plan.md` (9 TDD tasks T1–T9 — the Execute script).

## Checklist
- [x] Design · commit `f6140f9f`
- [x] Plan · commit `892168ac`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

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

## SCOPE of next step (Execute)
Implement the plan task-by-task (TDD, one task = one commit, `dev-execute`): T1 state-aware text
(`contact_card.py`) → T2 `[P]` `_KNOWN_COMBOS` (`call_end.py`) → T3 7→4 + relabel + LEGACY comment
(`render_card.py`, `templates/disposition.py`, `libs/models/enums.py` ⚠️) → T4 bold headers →
T5 blob field + discipline (R1 `_mutate_fields` + R2 `_parse_disposition` extractions) → T6 confirm
render/keyboard/templates + `disp_ask` emission → T7 `disp_ask`/`disp_back` handlers → T8 E2E +
full per-project gate → T9 knowledge-sync (disposition.md, sip-cause-codes.md, redis-keys.md,
call-disposition SKILL.md). Every task's commit step pins its exact `git add` file list — follow it
verbatim (shared working tree).

## READ-FIRST (Execute session)
1. `docs/development/plans/2026-07-07-obzvon-1-plan.md` — the FULL script: code for every step,
   run commands, expected FAIL/PASS, commit commands. Execute needs no other planning input.
2. `docs/development/plans/2026-07-07-obzvon-1-design.md` §4.5 (blob-clear discipline table) +
   §5 (accepted edge verdicts) — the correctness-critical context behind T5/T6.
3. Plan's «Reuse & rewrite-for-extension register» (R1–R5) — R1/R2 rewrite existing methods;
   their old tests MUST stay green untouched (behaviour-preservation proof).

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
- No production code written — Plan only. Execute/Post-work pending; every RED-fixture claim in the
  plan was probe-proven this session (see plan «Self-verify» RED-FIXTURES line).
- Knowledge-sync files (`disposition.md`, `sip-cause-codes.md`, `redis-keys.md`,
  `call-disposition/SKILL.md`) untouched — they document SHIPPED code; edited in Execute T9.
- `_KNOWN_COMBOS` additions stay seed-derived (`FAIL 18/27/28/31/65`); Execute may widen if logs
  show more — the novel-combo belt makes under-listing self-correcting.
- Plan test snippets were NOT executed as files (they are new code by definition); only the
  underlying red-probes ran. If a snippet needs a mechanical fix at Execute (import/line), fix
  forward inside its task.
- `process-observations.md`: 0 lines appended this session (honest zero).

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

## NEXT
Execute — invoke `dev-execute` → implement plan T1–T9 (one commit per task; then update this
hand-off + backlog and set `NEXT: Post-work`).

## OUT of scope
`other`/LLM triage/snooze/migration 021/`contact_triage_events` (Обзвон-2); trash recovery of ~3630
numbers (Обзвон-3); `already_client`; any change to `assign_batch`/`STREAK_DISPOSITIONS`/
`noanswer_streak` or the call-reappear rules (`_CALL_AFTER_DISPOSITIONS`/`_NO_CALL_COMBOS`).
