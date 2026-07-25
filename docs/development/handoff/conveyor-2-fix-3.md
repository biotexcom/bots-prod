# Hand-off — conveyor-2-fix-3 (lab board)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-3".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.3 fix-3 detail · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design serves all 5 phases).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md` (2140 lines, 15 tasks,
self-verify gate PASS — 16 named checks).

## Checklist
- [x] Plan · commit `4a34e4db`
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

## SCOPE of next step (Execute)
Invoke `dev-execute`: follow `docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md`
task by task (T1→T15), TDD, one commit per task, starting at T1 (shared card-layout
core). T5 (F2-32) and T7 (F2-30) are marked `[P]` — genuinely file-independent, but the
executor still runs them in listed order (no parallel agents this stage — subagents
FORBIDDEN for Execute per `.claude/rules/process.md`). The plan's per-task "Files" list
names every exact path; several test-fixture names are flagged INSIDE the plan as
"verify via `ls`/`grep` first" (T1's `test_intake_render.py` home, T2's repo-fixture
names, T11's `test_doctor_dispatch.py` pattern to mirror) — resolve those against the
LIVE fixture files before writing, per the plan's own notes, not by guessing.

## READ-FIRST
1. `docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md` IN FULL before touching
   any code — it already carries every verbatim test body, every exact file:line, the
   13-item Clarify log, and the External-API ledger. Do not re-derive decisions the Plan
   already made (rider R1 — Execute implements against ready tests/texts, never authors
   brain or rule wording itself).
2. `docs/system/apps/lab/general-board.md` — T14 (knowledge-sync) resyncs it; read its
   CURRENT state first (rider R2 — contradiction-first editing) since T1-T11 change the
   very sections it describes (card-states table, topic-lifecycle, resumable-surface).
3. `apps/potential/services/doctor_dispatch.py` — the F2-01/F2-29 structural template
   T11's `LabSendWatchmanService` mirrors (`fire_*`/`run_sweep_once`/`_page_row`); read it
   BEFORE T11 even though the plan already quotes the pattern, so the deviations
   (Clarify 2: the inline attempt swallows transients, only the sweep pages) are
   understood, not just copied.

## GOTCHAS (Plan session, 2026-07-25 — read BEFORE Execute touches the named file)
- `has_topic` is computed at 3 SEPARATE call sites (`board_service.refresh_board_keyboard`,
  `board_service.toggle_list`, `send_service._edit_board_card`'s `mark_no_show` caller) —
  T4 must delete the computation at ALL THREE, not just the `card_keyboard` parameter, or a
  stray site will pass a now-unused `has_topic=` kwarg and mypy/ruff will not catch a
  SILENTLY-ignored one if the parameter deletion is done sloppily (delete the PARAMETER
  first, let the type-checker point at every orphaned call site).
- `_maybe_eager_topic`'s deletion (T5) drags `_ANCHOR_TASKS`/`_log_anchor_task`/
  `drain_pending_anchor_tasks` with it — the LAST one is called from
  `tests/mock_server/client.py::_drain_all_renders` (testing.md §21's drain list). Grep
  `drain_pending_anchor_tasks` in `tests/mock_server/` BEFORE deleting the lab-side symbol,
  or the E2E harness breaks on an `ImportError` that has nothing to do with lab code.
- T11's `LabSendWatchmanService` importing `SendService` for a type hint while
  `send_service.py` calls `fire_lab_surface` creates a CIRCULAR import if done naively — the
  plan recommends a `Callable[[int], Awaitable[None]]` param shape instead of a `SendService`
  instance to sidestep it. Confirm this still holds once T5/T6's edits to `send_service.py`
  land (they do not change its import graph, but re-check).
- `SendService`'s constructor gains a `bot: Bot` param at T6 — every one of the 4
  `SendService(...)` construction sites (1 production, 3 test files, enumerated in T6) needs
  the new kwarg THAT SAME COMMIT or the test suite red-lines on a `TypeError`, not a subtle
  bug — do not let T6 land partially.
- The `MISSING_FOLLICLE_COUNT` status line (T8) is the ONE verdict where only part of the UZ
  string bolds (before the em dash) — do not "fix the inconsistency" by bolding the whole
  string; the ledger's rule is explicit about label-vs-explanation, verified against the
  live owner example in the ledger text.
- `panels.py`'s `_SURROGATE_DONOR` tuple is DERIVED from `_SURROGATE` via a comprehension
  (`*(_AFC_PELVIS_ITEM if i.id == "us_pelvis" else i for i in _SURROGATE), ...`) — adding
  `_UZI_VIDEO_ITEM` to `_SURROGATE`'s tuple is enough; do NOT also add it to
  `_SURROGATE_DONOR`'s explicit tail (that would duplicate the slot).

## NOT DONE / residual (mandatory)
- Inherited residuals at OTHER phases (unchanged): F2-21's ✅ confirm path builds
  `BrainTurnDeps` without `group_sender` for the DOCTOR (five-dep cap — slot: fix-4);
  doctor fallback string RENDER — fix-4 by design.
- Inherited (fix-2 Post-work, test-analyzer finding, deferred): `post_group_confirm`'s
  multi-message album post has NO partial-failure idempotency — album posted + carrier
  send fails → turn FAILED → conductor retry can re-post the same album (visual dup, no
  data loss). Slot: fix-4 (owns delivery formats + the F2-21 GroupSender residual); the
  architecture.md idempotent-posting pattern is the template.
- The 18 pre-existing repo-wide ruff errors (untouched hypothesis/render test files) +
  42-file `ruff format` drift (38 outside fix-2's scope) remain out of scope for fix-3 too.
- 5 stale dry cards predate fix-2 (topic_turns, delivered_refs, claim_guard, vision.prompt,
  bare_capture) — report-only, earlier phases' debt, untouched by this Plan.
- NEW (this Plan session, honest gaps left for Execute to close, not guessed at): (a) 4
  test-fixture NAMES are illustrative in the plan (T1's `test_intake_render.py` home, T2's
  repo-test fixture names, T6's `_service()` helper's exact bot-passthrough shape, T11's
  4 watchman test bodies) — the plan explicitly flags each with the verification command;
  not resolved at Plan because the repo-test conftest fixtures are Execute-time-verifiable
  in seconds and guessing them wrong would have been worse than flagging; (b) T11's
  `Callable` vs `SendService`-instance shape for `fire_lab_surface` is a RECOMMENDATION,
  not a locked decision — Execute may find the circular import isn't real once it tries the
  direct import (Python's lazy-attribute resolution sometimes tolerates what looks circular
  on paper) and simplify; (c) no live Telegram probe was run this session for
  `bot.delete_messages` on the specific lab group (the External-API ledger cites the
  EXISTING `service_messages.py` usage instead, in the SAME 3 groups — judged equivalent,
  not independently re-verified).
- No selfheal-DB observations journaled this session (0) — no broken instruction,
  contradiction, or estate defect was tripped over; every ambiguity found had a resolution
  reachable from the code/ledger/design themselves (recorded in the Clarify log instead).

## Self-review (mandatory)
- (Plan session, fresh eyes) MISS-avoided, not missed: I nearly designed a NEW
  `GroupSender.delete_message` method for F2-35 before re-reading
  `tests/apps/lab/test_no_direct_group_io.py`'s own comment, which already exempts
  deletes from the GroupSender budget — caught before writing the task, not after.
  Recording it here anyway (selfheal ruler §9 — "what did I almost do wrong" is as
  valuable as "what did I miss") so a future session doesn't re-litigate the same near-miss.
- DID TWICE (avoided): the F2-51 "auto-forward both directions" language could have been
  read as needing a NEW code mechanism on the reverse leg — traced it to the ALREADY-SHIPPED
  `propose_relay` (fix-2 T10) before writing any task, avoiding a redundant build.
- SIMPLER: F2-56's video-slot fix turned out to be a pure ADDITIVE panel-data change once
  `is_complete()` was re-read (it already gates on ALL slots filled, generically) — no new
  gate code was needed, only the slot itself + a prompt-text precision fix. Worth noting as
  a pattern: before designing a new gate, re-check whether an EXISTING generic gate already
  covers the new case once the DATA changes.
- TIME leak: none significant this session — the up-front code study (board_service.py,
  send_service.py, lab_intake_service.py, slotting.py, panels.py, doctor_dispatch.py,
  passport_service.py, group_sender.py, board_card.py, mcp_producer_tools.py, the 5 test
  files this plan rewrites/extends) was the bulk of the work and is NOT reusable time-saved
  work for Execute to skip — Execute still needs to re-read each task's cited file:line at
  the moment it edits it (the plan's citations are pointers, not a substitute for reading).
- Inherited from fix-2 Post-work (still true, still worth repeating): batching doc-sync at
  ONE late task cost fix-2 a missed-registry-rows finding. THIS plan's T14 (knowledge-sync)
  is still a single late task, not per-task — accepted risk, flagged explicitly so Execute's
  own completion gate (not just Post-work) greps the diff for stale doc claims before
  calling T14 done, rather than trusting the task list alone.

## NEXT
Execute — invoke `dev-execute` → follow
`docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md` task by task, T1 first.

## OUT of scope
- Phases fix-4/fix-5 (backlog rows); any `ai/**` brain edit (polygon-only); the
  Sonnet→Opus builder switch (F2-17, Conveyor-5); DM surfaces (F2-37 is fix-5);
  card/inbox renders of relayed speech (fix-5 sweep); the pre-existing repo-wide
  ruff/format debt.
