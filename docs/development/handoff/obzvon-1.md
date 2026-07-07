# Hand-off — Обзвон-1 (card недозвон: cause-codes + 7→4 merge + confirm)

**Backlog row:** `docs/development/backlog.md` → call_bot → "Обзвон-1 …".
**Design:** `docs/development/plans/2026-07-07-obzvon-1-design.md` (READ FIRST — the full spec).
**Seed (context only):** `docs/development/plans/2026-07-07-obzvon-disposition-redesign-archive.md` (§A/§E/§F/§G + owner decisions).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `f6140f9f`
- [ ] Plan · commit `<hash>`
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

## SCOPE of next step (Plan)
Turn design §3/§4 into a zero-context TDD task plan. 13 change items (§3 table). Concrete files:
`features/trainee/templates/contact_card.py` (§4.1 state-aware text + §4.4 bold headers),
`api/routes/call_end.py` (§4.2 `_KNOWN_COMBOS`), `features/trainee/render_card.py` (§4.3 4 buttons,
§4.6 confirm render branch + `disp_ask`), `features/trainee/templates/disposition.py` (§4.3 relabel,
§4.8 confirm templates), `libs/models/enums.py` (§4.3 LEGACY comment),
`models/call_state.py` (§4.5 field), `repositories/redis_call_state.py` (§4.5 blob discipline),
`models/render_flags.py` (§4.6 `confirm_disposition` flag),
`features/trainee/handlers/disposition.py` (§4.7 `disp_ask`/`disp_back` handlers).

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-07-07-obzvon-1-design.md` — the spec; §4 is task-ready, §4.5 blob
   discipline table is the correctness-critical spot.
2. `apps/call_bot/repositories/redis_call_state.py` — the blob methods (`set_disposition:177` is the
   clone template; `set_calling:92`/`set_result:120`/`set_error:148` dicts get `pending_disposition:None`).
3. `apps/call_bot/features/trainee/render_card.py:46-233` — `format_card_text` branch order +
   `build_card_keyboard`/`build_disposition_keyboard`; the confirm branch inserts between State-2 and
   the `not in SYSTEM_ERRORS` block.
4. `tests/apps/call_bot/features/trainee/test_render_disposition.py` — drift-locks to flip
   (count 7→4; `"disposition"`→`"disp_ask"` substring).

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
- **`call_result_busy`/`call_result_no_answer`/`call_result_dropped`** become unused by the combo map
  after §4.1 — grep callers before deleting; may be kept for history/tests.
- **Pipeline итог confirm** (`wants_program`/`thinking`): ✅ still runs the atomic
  `_apply_pipeline_disposition`; confirm only gates the trigger — transaction untouched, popup path kept.

## NOT DONE / residual (mandatory)
- No code written — this is Design only. Plan/Execute/Post-work pending.
- Knowledge-sync (`disposition.md`, `sip-cause-codes.md`, `call-disposition/SKILL.md`) is DRAFTED in
  design §3/§4 but will be EDITED in Execute (they document shipped code) — not done now, by design.
- Exact final `_KNOWN_COMBOS` additions are seed-derived (`FAIL 18/27/28/31/65`); Execute may widen if
  logs show more — the novel-combo belt makes under-listing self-correcting, not dangerous.
- `process-observations.md`: 0 lines appended this session (honest zero).

## DEPLOY = partial cherry-pick — MANDATORY (owner 2026-07-07; full rules: seed §Деплой)
This phase ships to prod ALONE — `master` is ~689 commits ahead of `main` (Конвейер/lab held back);
`git merge master → main` is FORBIDDEN for this phase.
- **Execute:** keep the diff inside `apps/call_bot/` + its tests; any `libs/` touch → its own line in
  this hand-off (cherry-pick conflict candidate); never rely on undeployed code (check with
  `git diff main..master -- <file>`) without an explicit note here.
- **Shared working tree:** конвейер sessions run in PARALLEL in this same checkout — `git add` ONLY
  your own files, NEVER `git add -A`/`git commit -a`. A stray `apps/lab` file inside a phase commit
  rides the cherry-pick straight to prod.
- **Post-work:** produce the **deploy manifest** in this hand-off — exact SHA list of every phase
  commit (cherry-pick order) + the phase files that also carry undeployed `main..master` changes.
- **Deploy session:** branch off `main` → cherry-pick the manifest SHAs → FULL test suite +
  pre-deploy audits ON THAT BRANCH (green `master` proves nothing) → merge to `main` → push/deploy
  ONLY on the owner's explicit go.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-07-obzvon-1-plan.md`.

## OUT of scope
`other`/LLM triage/snooze/migration 021/`contact_triage_events` (Обзвон-2); trash recovery of ~3630
numbers (Обзвон-3); `already_client`; any change to `assign_batch`/`STREAK_DISPOSITIONS`/
`noanswer_streak` or the call-reappear rules (`_CALL_AFTER_DISPOSITIONS`/`_NO_CALL_COMBOS`).
