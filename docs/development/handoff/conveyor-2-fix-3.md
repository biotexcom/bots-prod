# Hand-off — conveyor-2-fix-3 (lab board)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-3".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.3 fix-3 detail · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design serves all 5 phases).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md` (2140 lines, 15 tasks,
self-verify gate PASS — 16 named checks).

## Checklist
- [x] Plan · commit `4a34e4db`
- [x] Execute · commit `e50f4896`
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

## SCOPE of next step (Post-work)
Invoke `dev-post-work`. All 15 plan tasks are shipped (T1-T14 each their own commit, T15
final gate needed no code fix) plus a Step 6 self-audit commit (`e50f4896`) — see
`docs/development/ledger.md` for the full per-step evidence trail (Execute-session ledger,
this session). Run the pre-deploy audits (`/lint`, `/test-quality`, `/audit` per
`.claude/rules/process.md`'s Pre-deploy gate) and the Post-work reviewer fan-out (bug-hunting
review of the whole diff is explicitly Post-work's job, not Execute's, per
`.claude/rules/process.md`). fix-3 is phase 3 of 5 under ONE design (fix-1..fix-5) — the
design SURVIVES this Post-work (only deleted at fix-5's Post-work); THIS phase's plan +
hand-off + backlog row are what get deleted here, per the lifecycle rule. fix-4 (doctor
delivery & cards) is next in the backlog — seed its hand-off from the design's §4.4 +
backlog row per `dev-hand-off`'s SEED exception.

## READ-FIRST
1. `docs/development/ledger.md` (THIS Execute session's ledger) — the full per-step
   evidence trail: which 14 commits shipped which task, the 5 in-task test reconciliations
   (Step 5), and the Step 6 self-audit's full findings (retired-behaviour sweep: 9 stale
   comment/docstring/test hits + 2 stale living-doc hits fixed; tighten-types: zero findings;
   try-except: 1 over-scoped catch tightened in `lab_send_watchman.py`).
2. `docs/system/apps/lab/general-board.md` + `docs/system/apps/lab/intake.md` +
   `docs/system/apps/lab/logging-events.md` — all three resynced at T14/Step 6 to 100% match
   the shipped code (spec-template.md's self-review gate run on each); read the CURRENT
   state, it already reflects fix-3's shipped behaviour.
3. `apps/lab/services/lab_send_watchman.py` (NEW, F2-29/F2-01) — the background
   surface-post retry + one-page-per-stuck-row escalation; mirrors
   `apps/potential/services/doctor_dispatch.py`'s structural template with one deliberate
   deviation (Clarify 2: the inline attempt swallows transients at WARNING, only the
   periodic sweep pages at ERROR).

## GOTCHAS (Execute session, 2026-07-25 — every Plan-session gotcha below was resolved
during Execute; kept here as PROVEN facts about the shipped code, not open risks)
- `has_topic` is now GONE from `apps/lab/` entirely (T4 deleted the parameter and let
  mypy/ruff point at all 3 call sites — `board_service.refresh_board_keyboard`,
  `board_service.toggle_list`, `send_service._edit_board_card`). `grep -rn "has_topic"
  apps/lab/` returns empty; any remaining `has_topic` hits repo-wide are either
  ephemeral plan/handoff docs (fine, deleted at Post-work) or `apps/doctor`'s own unrelated
  test naming (`test_card_keyboard_board_has_topic_button` — different project, false match).
- `_maybe_eager_topic`/`_ANCHOR_TASKS`/`_log_anchor_task`/`drain_pending_anchor_tasks` are
  DELETED (T5). `tests/mock_server/client.py::_drain_all_renders` was checked and did NOT
  reference them (the surface-post drain list uses `drain_pending_surface_tasks` from the
  NEW `lab_send_watchman.py` instead, wired at T11).
- `LabSendWatchmanService` (T11) takes `ensure_surface: Callable[[int], Awaitable[None]]`,
  never a `SendService` instance — confirmed this sidesteps the import cycle cleanly (no
  `TYPE_CHECKING` needed); `apps/lab/providers/lab.py`'s `lab_send_watchman` provider binds
  `send_service.ensure_send_surface`.
- `SendService.__init__` gained `bot: Bot` (T6) — all 4 construction sites (1 production +
  3 test files) were updated in that same commit; confirmed by `mypy` clean at every
  subsequent task.
- `MISSING_FOLLICLE_COUNT`'s partial-bold UZ line (T8) shipped as designed — only the label
  before the em dash bolds, the explanation after stays plain; drift-locked by its own test.
- `panels.py`'s `_UZI_VIDEO_ITEM` (T10) was added ONLY to `_SURROGATE`'s tuple —
  `_SURROGATE_DONOR` inherited it automatically via its derivation comprehension, confirmed
  by `test_panel_special_slots_drift.py` staying green without a second edit.
- Post-work-specific: the Step 6 self-audit's retired-behaviour sweep (ledger Step 6) fixed
  every stale "eager topic" reference IT found — but that sweep was grep-based (`eager`,
  `has_topic`, `cancelled_rescheduled`, "region routing"), not exhaustive by construction.
  If Post-work's own reviewer fan-out surfaces a marker phrase this sweep's word-list
  missed, that is a genuine NEW finding, not a re-check of ground already covered.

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
- RESOLVED this Execute session (were open at Plan, closing them out here so Post-work
  doesn't re-litigate): (a) the 4 illustrative test-fixture names all resolved cleanly
  against the live tree (`db_pool`/`cleanup_lab` are the real fixtures, not the plan's
  illustrative `lab_repo`/`make_lab_send_row`) — used throughout, no guessing; (b) T11's
  `Callable[[int], Awaitable[None]]` shape for `fire_lab_surface` held — no circular import
  materialized, confirmed by `mypy` clean; (c) still NOT independently verified — no live
  Telegram probe was run for `bot.delete_messages` on the specific lab group this session
  either (still judged equivalent to the existing `service_messages.py` 3-group usage, per
  the plan's External-API ledger — a live probe was out of scope for a code-only session).
- Post-work's reviewer fan-out (bug-hunting review of the whole diff) has NOT run yet — by
  design, that is explicitly Post-work's job per `.claude/rules/process.md`, not Execute's.
- The retired-behaviour sweep (Step 6, ledger) was grep-based on 4 marker-phrase searches
  (`eager`, `has_topic`, `cancelled_rescheduled`, "region routing") — thorough but not a
  formal exhaustive proof; if Post-work's reviewer surfaces a stale reference this word-list
  missed, treat it as a genuine new finding.
- Re-confirmed this session (still out of scope for fix-3): the 18 pre-existing repo-wide
  ruff errors are all in `tests/test_hook_wiring_drift.py`, untouched by this phase's diff.
- No selfheal-DB observations journaled this Execute session (0) — every stale
  reference the retired-behaviour sweep found was fixed IN this stage's own commit (the
  mandatory Step 6 duty dev-execute already assigns), not journaled as a separate estate
  defect; no broken rule/skill/hook was tripped over.

## Self-review (mandatory, Execute session, 2026-07-25)
- MISS avoided, not missed: at Step 6 I almost treated
  `test_eager_topic_race_file_before_anchor` as a delete-candidate (its name/comment
  screamed "tests the retired mechanism") — reading `_harness` first showed it seeds the
  thread-bound-no-header state via direct repo calls, independent of any topic-creation
  code path, so the scenario it proves is still real (now via F2-29's background post
  racing F2-32's lazy open). Renamed + rewrote the comment instead of deleting a still-valid
  test. Recording it because the near-miss was real, not because it was caught.
- DID (effectively) TWICE, a pattern worth naming: five separate tasks (T1, T4, T5, T6, T8)
  each hit a pre-existing test encoding behaviour that task's own change superseded, and
  each was discovered only via the AFTER-task full-suite re-run, never up front. A faster
  version of the same discipline: `grep` for the symbol/method being deleted or changed
  across `tests/` BEFORE writing the task's new code, not just after — would have surfaced
  all 5 in one pass instead of five separate red-suite iterations. Worth trying on the next
  multi-task plan with a retirement task in it.
- SIMPLER: the try-except tightening in `LabSendWatchmanService.run_sweep_once` (Step 6)
  was a real, if small, defect that shipped at T11 and sat for 3 more tasks before the
  mandatory final self-audit caught it — exactly why dev-execute reserves this as a
  whole-diff pass rather than trusting per-task vigilance alone; still, applying the
  try-except checklist mentally at WRITE time (not just at the Step 6 sweep) would have
  caught the over-scoped try immediately, before it ever needed a follow-up commit.
- TIME leak: none significant — regenerating `docs/system/dry-symbols/` twice (once at T12
  for that task's own changes, again at Step 6 after the comment/docstring rewording) is
  expected, not wasted: the shards are code-state-derived and MUST be regenerated after any
  docstring edit, however small.

## NEXT
Post-work — invoke `dev-post-work` → run the pre-deploy audits (`/lint`, `/test-quality`,
`/audit`) + the reviewer fan-out over the whole fix-3 diff (`b853ba28..e50f4896`), then
close this phase (delete this hand-off + its plan + its backlog row per the lifecycle rule;
the design SURVIVES — fix-4/fix-5 remain) and seed fix-4's hand-off.

## OUT of scope
- Phases fix-4/fix-5 (backlog rows); any `ai/**` brain edit (polygon-only); the
  Sonnet→Opus builder switch (F2-17, Conveyor-5); DM surfaces (F2-37 is fix-5);
  card/inbox renders of relayed speech (fix-5 sweep); the pre-existing repo-wide
  ruff/format debt.
