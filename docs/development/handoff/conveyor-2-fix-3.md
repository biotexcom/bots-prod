# Hand-off — conveyor-2-fix-3 (lab board)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-3".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.3 fix-3 detail · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design serves all 5 phases).
**Plan:** — not written yet.

## Checklist
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-3 «lab board» — 12 items (design §4.3): F2-32 no eager topic at send (remove
`_maybe_eager_topic` from `create_send` ONLY; blue-button fast-shell stays; auto-create on
«Keldi» / first delivered question; sync the fix-2a spec + `general-board.md`); F2-34+доп
live card shows VISIT date, closed card CLOSE date (Tashkent); F2-35 reschedule/program-change
deletes the OLD board card; F2-40 closed send has NO topic button (both repaint + toggle
sites; spec row sync; dev cleanup: delete stray thread 442); F2-29 background send after ✅
(instant main-card redraw; background delivery retries to success; 10 min undelivered →
ONE error-topic page — the F2-01 pattern; watchman reads `lab_sends.status`+`sent_to_lab`);
F2-28 tail («попробуйте позже» manager texts die with backgrounding — verify none remain);
F2-30 Title Case at passport save (hyphens/compound names; MRZ stays caps); F2-50 bold
verdict word in all 12 `_STATUS_LINES`; F2-51 glance=router only, deep-read wins, files
auto-re-route both directions, UZI protocol → analyses path; F2-54 card auto-refresh
preserves expanded/collapsed state (persist it — today nowhere); F2-56 UZI-video slot
(recognized at intake, stored, checklist position, «собрано» gate requires it, human ask
when missing); F2-60 lab card layout (bold «Фамилия И.О. + дата» header, one date in header,
status without date, blank lines, 3-block checklist — shared geometry in
`libs.telegram.board_card`).
Case-bank duty: the collection-gate voice line («пришлите видео УЗИ») principles ride the
existing lab voice entries.

## LOCKED decisions (inherited — never re-litigate)
- 5 phases · ONE design; belt escalation contract; brains change ONLY at the Conveyor-5
  polygon (the case bank in `docs/development/plans/…fix-design.md`-referenced bank is the
  carrier). Riders R1–R3 (Plan on Fable carries ALL tests+texts verbatim · contradiction
  sweep before touching any brain/rule · live belt map).
- Reconciliation (§4.6): F2-32 — fix-2a was about BUTTON speed (kept), eager-create-at-send
  retires, spec synced in THIS phase; F2-40 — closed sends lose the button, the
  `general-board.md` «[📂 Mavzu] iff topic_created» row updates in THIS phase.
- fix-2 mechanism now in force (F2-53): ONE blue «Подтвердить»; strip-not-delete (group
  bot messages are NEVER deleted); lift/restore touches ONLY `KEYBOARD_KINDS` rows;
  ✏️/◀ retired in groups. Do not re-open.
- `donor_answer`/`LAB_OPERATOR` are engine-added but BRAIN-named only at the polygon; the
  two enum-iteration pins scope them out until then.

## SCOPE of next step (Plan)
Invoke `dev-plan`: read the design §4.0/§4.3/§4.6/§4.7 IN FULL, the specs
`docs/system/apps/lab/general-board.md` + `docs/system/apps/lab/logging-events.md`, then
study `apps/lab/` (board/send/intake services + `libs/telegram/board_card.py`) for reuse
and write the zero-context TDD plan `docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md`.
Per the fix-2 Self-review HABIT: the plan's BLAST-GREP must enumerate the SHRINK-ONLY
ratchets (`test_noqa_counts_do_not_grow`, `test_no_container_get_in_business_code`) and
per-app F2-21 drift-locks (`test_no_direct_group_io`) against every new dep/arg the plan
introduces — fix-2 paid 10 plan-amendment cycles for under-enumerating exactly these.

## READ-FIRST
1. Design §4.3 (the 12 items) + §4.6 reconciliation rows for F2-32/F2-40 — the spec-sync
   duties land in THIS phase.
2. `docs/system/apps/lab/general-board.md` — T15 (fix-2) synced it; fix-3 changes it again
   (topic-button rows, eager-topic retirement).
3. `apps/lab/services/board_service.py` + `apps/lab/services/send_service.py` — the
   background-send (F2-29) rebuild-resume precedent lives in
   `tests/apps/lab/services/test_send_service_resume.py` (architecture.md idempotent
   multi-step posting).

## GOTCHAS (inherited from fix-2 close)
- Post-work fixed a live fix-2 bug: restore was attaching the confirm button to buttonless
  CLARIFY questions → `KEYBOARD_KINDS` filter + press-gate refusals (`56935109`). If fix-3
  touches lift/restore or press gates, keep the inclusion-list contract (an unknown kind
  fails SAFE, buttonless).
- The press bodies RE-ASSERT the strip after the fate write (press-vs-turn race) — do not
  "simplify" the second strip away; GroupSender's no-op dedup already collapses it when
  nothing changed.
- `observer_confirm_keyboard_stripped` fires ONLY on a landed edit; the noop twin is
  `observer_confirm_strip_noop` (log truthfulness — keep the pattern in new strip sites).
- `spawn_service_delete` takes `content_type` and logs the deleted-event from the task's
  success path; its failure-logging done-callback is the house pattern for any new
  fire-and-forget.
- The doctor confirm handler sits at the 5-`FromDishka` cap + `container.get` shrink pin —
  its strip stays a raw `cb.bot` edit (fix-4 residual F2-21); the lab strip MUST ride
  GroupSender (`test_no_direct_group_io`).

## NOT DONE / residual (mandatory)
- Inherited residuals at OTHER phases (unchanged): F2-21's ✅ confirm path builds
  `BrainTurnDeps` without `group_sender` for the DOCTOR (five-dep cap — slot: fix-4);
  doctor fallback string RENDER — fix-4 by design.
- NEW (fix-2 Post-work, test-analyzer finding, deferred): `post_group_confirm`'s
  multi-message album post has NO partial-failure idempotency — album posted + carrier
  send fails → turn FAILED → conductor retry can re-post the same album (visual dup, no
  data loss). Slot: fix-4 (owns delivery formats + the F2-21 GroupSender residual); the
  architecture.md idempotent-posting pattern is the template.
- The 18 pre-existing repo-wide ruff errors (untouched hypothesis/render test files) +
  42-file `ruff format` drift (38 outside fix-2's scope) remain out of scope.
- 5 stale dry cards predate fix-2 (topic_turns, delivered_refs, claim_guard, vision.prompt,
  bare_capture) — report-only, earlier phases' debt.

## Self-review (mandatory)
- (fix-2 Post-work session pass, fresh eyes) MISS: the phase's own T15 doc-sync missed the
  LAB logging registry rows + 16 in-code delete-at-press comments — the comment-analyzer
  reviewer caught what the spec-template gate did not, because the gate re-greps SYMBOLS,
  not PROSE CLAIMS; batching all doc-sync at one task (T15) repeated the fix-1 time leak.
  HABIT for this Plan: per-task spec/comment sync, and the Execute completion gate should
  grep the diff for era-markers («deleted at the press»-class phrases) of whatever
  behaviour the phase retires.
- TIME leak: two rounds of card restamping (8bc0ad34 → 56935109) because cards were
  stamped before the step-6 fixes landed — next Post-work: restamp cards ONCE, after the
  last code commit.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md`.

## OUT of scope
- Phases fix-4/fix-5 (backlog rows); any `ai/**` brain edit (polygon-only); the
  Sonnet→Opus builder switch (F2-17, Conveyor-5); DM surfaces (F2-37 is fix-5);
  card/inbox renders of relayed speech (fix-5 sweep); the pre-existing repo-wide
  ruff/format debt.
