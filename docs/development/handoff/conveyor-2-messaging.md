# Hand-off — conveyor-2-messaging (ф7)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф7 conveyor-2-messaging".
**Design:** parent `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.23-A row ф7
(map line ~2086) + §4.17-A / §4.9 / §4.11 / §4.15-7 / §4.13 — the deeper spec. NO phase design yet;
Design is this phase's first stage and writes it (carved from the parent, like ф6 was).
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## NEXT: Design
This is a fresh, seeded phase. Open the parent design §4.23-A ф7 map row + the cited §-sections,
then invoke `dev-design` and carve the ф7 phase design (scope, grill, self-review) exactly as ф6
was carved from the parent.

## WHAT this phase is
Messaging + inbox for the doctor conduit: any party writes any party, unread items surface as an
inbox. Map row ф7: §4.17-A (all 11 message standards/storage; girl-less «General» messages follow
A11 but stay DELIVER-ONLY — their §4.19 shelf lands in ф8, until then the Конвейер-1 C26 status
quo holds) · §4.9 inbox (incl. the lab per-item retrofit) · §4.11 `doctor_message` · §4.15-7 ·
`read_case_file` + `file_no` (§4.13 tools). Owner est. ~14–16 tasks.

## LOCKED decisions (inherited — never re-litigate)
- Big-bang: not on prod until fully ready; later-phase gaps are «closes at фN by design», never
  stubbed (`feedback_conveyor_no_interim_stubs`).
- Brain INSTRUCTION text English-only; code↔brain vocabularies are imported enums; interface
  tokens (`[[CONFIRM]]`, `[[TOAST:]]`, `SYNTHETIC_CONFIRM_PRESS`, STATE labels, tool/arg names)
  stay byte-identical (drift-lock pins in `testing.md` §27).
- The ф5а conductor (`libs/flows/topic_turns.py`, CHAT_TOPIC keying, D5 double lock) is the
  substrate — build ON it. Specs: `topic-turns.md`, `doctor/verdict.md`.

## READ-FIRST
1. Parent design §4.23-A ф7 map row + §4.17-A / §4.9 / §4.11 / §4.13 (the spec the phase reads).
2. The shipped ф6 behaviour: `docs/system/apps/potential/track-b.md`, `docs/system/apps/doctor/`
   (core.md, verdict.md), `docs/system/libs/flows/topic-turns.md`.
3. `dev-design` (the stage skill).

## GOTCHAS
- **PARALLEL-SESSION COMMIT SWEEP is live.** An ad-hoc owner session shares this checkout's git
  index and keeps re-staging its files (`dry-4-research-brief.md`, `process-observations.md`,
  `tooling/dry/probe/kpi.json` were dirty through all of ф6 Post-work). Pathspec EVERY commit
  (`git add <exact files>` then `git commit -- <exact files>`), then `git show --stat <sha>` to
  confirm no sweep. Never `git add -A`.
- The `dry` gate auto-stages regen artifacts INCLUDING `tooling/dry/probe/kpi.json` — unstage it
  (it belongs to the parallel dry-4 session) before any phase commit.

## NOT DONE / residual (mandatory)
- **ф7 not started** — this is only the seed. Design writes the phase design.
- **LIVE ACCEPTANCE of the doctor verdict flow still OWED** (owner-run, METHOD.md): the ф5 9-probe
  suite over the batched INPUT format + `probe_10/11/12`. ф6 unblocked end-to-end but did not run
  it. The ф6 review findings below (esp. A) are exactly the paths that acceptance exercises.
- process-observations appended during ф6 Post-work: 0 (honest zero — no rule/skill defect noticed).

## ⚠️ Owner — proposals (ф6 Post-work review findings — owner decides; NOT fixed this session)
The ф6 Post-work reviewer fan-out (6 agents) confirmed 3 correctness findings that were DEFERRED
rather than fixed, because their correct fix needs a design decision or is concurrency-subtle
(HARD RULE: do not guess). All three are exactly what the owner's owed LIVE ACCEPTANCE will hit:

1. **[HIGH] verdict_event_id plan-step stamp is duty-blind — mis-attributes steps across doctors.**
   Two reviewers (code-reviewer #1 + type-design #1), verified in code. `PlanStep`
   (`apps/potential/services/track_state/verdict_plan.py`) drops the per-step `verdict_event_id`
   that its `_Working` accumulator carries, so both stamp call sites re-derive it as the GLOBAL max
   `DOCTOR_VERDICT` id:
   - `apps/potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py:114`
     (🤒 T12) and `apps/potential/mcp_producer_tools.py:_resolve_plan_stamp` (🧪 T11).
   For a сурмама+донор girl with a doctor-1 `cure_first` step under a LATER doctor-2 verdict, the
   `ACTION_SCHEDULED`/`SENT_TO_LAB` is stamped with doctor-2's id + doctor-1's step order →
   `compute_verdict_plan`'s `by_key=(verdict_event_id, order)` never matches (step shows pending
   forever) or mis-marks doctor-2's same-order step. Recommended fix: put `verdict_event_id` back
   on `PlanStep` (T12 uses `step.verdict_event_id`); for T11 the brain passes an UNattributed
   plan_step NUMBER (the advisor STATE `_doctor_plan_part` shows steps with no doctor label), so
   the 🧪 path additionally needs the STATE line to attribute steps by doctor — a DESIGN decision,
   which is why this was not patched blind. Test `test_conveyor_treatment.py:157-181` currently
   locks the global-max behaviour (`conveyor_verdict_event_id == 7 # the LATEST`) — it must be
   re-pointed when this is fixed.
2. **[MED] T15 internal TOCTOU exit skips the honest-stale treatment.** In both
   `apps/doctor/features/dialog/handlers.py:349-352` and the lab mirror, `_confirm_body`'s internal
   `if queue.size(key) > 0` belt only `logger.info("topic_confirm_skipped_stale")` + returns — its
   own comment says it "skips stale like the exit below", but unlike the two `_confirm_stale()`
   exits it does NOT pull the keyboard / re-queue `SYNTHETIC_CONFIRM_PRESS`, so a line landing
   between `try_begin_exclusive` and the body run loses the press with no user feedback. The
   clean-looking fix (route through `_confirm_stale()`) has off-handler callback-lifecycle
   subtlety (`cb.answer`/`callback_answer.disable` after the webhook already returned) — needs the
   owner's call on the correct off-handler treatment.
3. **[LOW] pure-donor reject never `full_stop`; the Вылет toast still says «после заключения 2-го
   врача» after doctor-2 already rejected.** `program_age_block.py:_donor_flight` has no
   `d2_stage=="rejected"` branch; `popup_flight_doctor2_pending()` then reads wrong. This is
   TEST-LOCKED (`test_conduit_gates.py::test_pure_donor_d2_reject_not_full_stop`) = a deliberate
   product decision — owner confirms whether pure-donor rejects should distinguish
   «rejected» from «pending».

Also from the ф6 reviewers (lower priority, owner may fold into ф7 or a cleanup):
- **code-simplifier (5 verified-green refactors, reverted with its worktree — re-derive from
  here):** extract a shared `_dispatch_lock()` async-CM for the duplicated refcounted lock in
  `doctor_dispatch.py` (`dispatch_one`/`forward_donor_slice`); split `compute_verdict_plan`'s
  C901 loop into `_apply_started_mark`/`_apply_done_mark`; add a `VerdictPlanState.both_doctors_remaining`
  property (dedupes the boolean in `formatting.py` + `track_line.py`); type `_resolve_plan_stamp`'s
  `events: Iterable[CandidateEvent]` (drop `type: ignore`); PEP8 blank line in `submenu_handler.py`.
  All touch the finding-1 files → best applied together with the finding-1 fix.
- **pr-test-analyzer coverage gaps (13):** highest-value untested — pure-donor / сурмама+донор
  `flight_cause` arming defaults (only pure-surrogate asserted); the `doctor_forward_stuck` /
  `no_primary_send` escalation paths; `expected_line_for_snapshot` real-snapshot extraction; the
  doctor `context["expected"]` runner wiring; `record_donor_answer`'s `case is None` refusals;
  `_rebuild_rounds` with a still-open latest round; `verdict_plan_hint`'s `text_uz or text_ru`
  UZ-fallback (templates.md §11).
- **comment-analyzer rot notes (LOW):** `case_repo.py::verdicts_committed` relies on an implicit
  `ORDER BY id` ascending + dict-overwrite «latest-per-round wins» with no comment/test — add a
  one-line guard or a test; `doctor_dispatch.py:1-11` module docstring's pre-existing «T15» (ф5а
  T11 blame) now sits ambiguously among ф6 T8/T9 labels — prefix «ф5а» to disambiguate.
- **Pre-existing (NOT ф6) debt, unchanged:** `action_blocked_popup` (`card.py`, born pre-ф6) is
  emitted but unregistered in any logging-events registry; a full `ruff check apps/ tests/ libs/`
  reports ~41 E501/B008/F401 across older files (`/lint` is changed-files-scoped so it never
  surfaces them). Both are separate-cleanup items, not ф7 blockers.
- **applied-sync (ф6, for after-the-fact review):** `timezone.md` gained a CALENDAR-strip registry
  row (T13); `main.md` gained the lifespan boot helpers (`_boot_infra`/`_boot_dispatcher`/
  `_discover_and_include_features`/`_post_startup_catchup`/`_shutdown` + `flush_pending_on_startup`)
  — a proposed rows-for-main.md note carried from ф6, owner-governed, applied only if convenient.

## OUT of scope (ф7 Design will refine)
- ф8 (triage/shelf/§4.19), ф9 (program questions §4.14 incl. §4.1-7 pure-donor surrogacy ask,
  multi-party decisions, repeat entries).
- Конвейер-3 treatment execution.
- Deployment (owner big-bang). Do NOT merge to `main`.
