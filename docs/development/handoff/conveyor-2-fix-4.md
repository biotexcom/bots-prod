# Hand-off — conveyor-2-fix-4 (doctor delivery & cards)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-4".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.4 fix-4 detail · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design serves all 5 phases).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-4-plan.md` — 15 TDD tasks, all
shipped. Its T2 section carries an **AMENDED AT EXECUTE** block (`f49cf369`) — read it before
judging the checklist implementation.

## Checklist
- [x] Plan · commit `a82df4a2` (re-run on Opus 5; the earlier `bcb9242d` Sonnet pass is superseded)
- [x] Execute · commit `690ac7b1` (19 commits, `287fb7db..690ac7b1`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-4 «doctor delivery & cards» — 12 ledger items, all shipped: F2-11 persisted dispatch/ask
dates · F2-64 questionnaire-as-evidence guards · F2-55-доп-2 the full delivery format
(panel-position filenames, ONE analyses summary with categories and both variants, ONE ultrasound
album with the video last, the questionnaire album) · F2-56 the delivery-side video belt · F2-57
the name-style sweep · F2-58 auto-crosscheck (ONE surviving check) · F2-59 the verdict never
pinned + the brain's composed text rendered on the manager accordion · F2-60 the doctor card
layout + the redraw-loses-verdict bug · F2-62 twin cards recreate a lost copy, doctor AND lab ·
F2-67 the `preliminary_approved` verdict kind · F2-68 case-2 standards · F2-08 plan hints grouped
by TYPE with attribution dropped.

## LOCKED decisions (inherited — never re-litigate)
- 5 phases · ONE design; belt escalation contract; brains change ONLY at the Conveyor-5 polygon
  (carrier: `docs/development/conveyor-5-brain-case-bank.md`). Riders R1–R3.
- Reconciliation (§4.6) rows binding fix-4: F2-68 главнее F2-67; each doctor owns HIS treatment
  (`_both_doctors_flight` retires at fix-5, not here).
- fix-2 mechanism in force (F2-53); fix-3 shipped mechanisms fix-4 built on (the shared
  `board_card` layout core — the doctor half is wired NOW; lazy lab topics; the watchman).
- Stage-model policy (owner 2026-07-25): Design + Plan + Execute on Opus 5, **Post-work on Fable**
  (writer ≠ reviewer).
- **NEW, settled this session:** the questionnaire hard-facts digest and F2-58 checks 2/3/4/7 are
  CLOSED, not deferred — the owner cancelled questionnaire parsing outright on 2026-07-25. The
  code says so at the site, and the Conveyor-5 case bank was corrected (it still described an
  8-check crosscheck + the digest, which would have taught the brain work that will never exist).

## SCOPE of next step (Post-work)
Invoke `dev-post-work`. The phase's whole diff is `3c5c3007..690ac7b1` (46 Python files, +2710
/ −538, plus specs and dry cards). Nothing is half-finished; the suite is green and the audits
of Step 6 have already run, so Post-work's `/lint` → `/test-quality` → `/audit` chain should
CONFIRM rather than repair. Run the reviewer fan-out over the delivery chain first (T11–T14 are
where the behaviour changed most).

## READ-FIRST
1. `docs/development/ledger.md` — this session's Step ledger, including the look-back lines. It
   names what the sweeps caught that the symbol-level sync missed.
2. `docs/system/apps/doctor/core.md` §Delivery composition + §Card layout + §Caption budget +
   §Twin cards — the shipped behaviour in one place; the code was synced to it, not the reverse.
3. `apps/doctor/services/delivery.py` and `board_service.py::_post_items` — the two files a
   reviewer should open first: delivery composition changed shape, and the post seam now owns
   both the batching and the caption-length rule.

## GOTCHAS
- **Every delivered file is now downloaded and re-uploaded** (T11). A full surrogate panel is up
  to 35 files per dispatch. That is the owner's explicit «обязательно переименуем» and the cost
  is stated in the plan — do NOT "optimize" it back to `file_id` reuse: a `file_id` cannot be
  renamed at all, which was the whole defect.
- **An unresolved DOCUMENT still rides the album under its raw `file_id`**; only photos/videos
  take a separate route. The first version of T11 put unresolved documents in the photo-leftover
  bag, which would have sent a mixed album (400) — caught by an existing photo-fallback test.
  Keep that asymmetry.
- **The composer no longer chunks.** It emits ONE message per content kind; `post_to_topic`
  batches into albums of ten and hangs the caption on the LAST one. A reviewer expecting the old
  «packs of ≤10 from the composer» will misread `_analyses_message`.
- **`board_caption`'s `status` argument is REQUIRED on purpose.** That is the mechanical fix for
  F2-60 §6 — a default would let a call site silently forget the verdict again.
- **`_repaint_decided` is PASSED its status, never looks it up**: `commit_verdict_surface` writes
  the VERDICT_COMMITTED event AFTER the repaint, so a lookup there paints the previous verdict.
- **Two grep-based drift-locks cannot tell code from prose** and false-fired on my comments:
  `test_clock_freeze_drift` (a comment naming `business_today()`) and
  `test_no_hardcoded_action_icons` (emoji in a docstring). I reworded the prose rather than
  weakening either guard — but the next author will hit the same wall. RESOLVED as a route:
  owner 2026-07-26 sent it to the Saturday run — selfheal repair 179 (strip comments/
  docstrings before grepping, guards stay strict on code). Post-work owes nothing here.
- **`ruff format` on a whole directory reformats the inherited debt.** I did that once and had to
  revert 24 unrelated files. Format only the files you changed.
- The two fold guard tuples in `compute_doctor_1st/2nd` are still raw strings, invisible to mypy
  — but they now have a drift-lock (`test_every_verdict_kind_is_known_to_both_folds`), so the
  NEXT verdict kind fails a test instead of paging the error topic.

## NOT DONE / residual (mandatory)
- **No owner decisions remain open.** The ultrasound zone-name decision was RESOLVED
  (owner in chat 2026-07-26, «да сделай сейчас» + wording delegated): the УЗИ caption now
  uses short organ names via `_ZONE_SHORT_RU` in `apps/doctor/services/delivery.py`
  («Почки», «Малый таз», …; unmapped zone falls back to `label_ru`); filenames and the
  card checklist keep the full panel label on purpose. Shipped `ab0e06d6`, full suite
  7941 green — Post-work audits this commit as part of the phase's follow-up range.
- **The donor-forward decision is RESOLVED (owner in chat, 2026-07-26):** the queen forward
  fires after ANY doctor-1 verdict (F2-68 case-4); the sweep reworks at fix-5 together with
  the ф6 donor-try node retirement (role separation — design §4.5 Track B, §4.6 last row,
  case-bank entry 2026-07-26). The owner then explicitly ordered the belt line NOW
  («делай»): `preliminary_approved` added to `_FORWARD_PENDING_SQL` + RED-first sweep test,
  shipped `ca9d84aa` (full suite 7942 green) — it dissolves into fix-5's any-verdict
  rework. Post-work audits `ab0e06d6` + `ca9d84aa` alongside the phase range.
- **The brain's STATE plan list does not name WHICH doctor prescribed each step**
  (`advisor_context.py::_doctor_plan_part` prints `step N {icon} {text}`). F2-08's ruling assumed
  attribution «живёт в мозге»; the HISTORY line does carry «doctor 1 verdict: …», but the STATE
  list does not. Not changed — it is brain-facing contract text and out of this plan's scope.
- **F2-58: seven of eight checks do not ship, and all of it is CLOSED** (plan §2.4). Only check 8
  (endometrium + follicles) ships. No owner decision is pending.
- **The questionnaire hard-facts digest is CANCELLED**, superseding that part of the ledger's
  F2-55-доп-2. Recorded in code, in `core.md`, and in the case bank.
- `_key_numbers` still renders «Эндометрий 11 мм. Фолликулы: 8–10.» in its ф4 wording, now placed
  under its zone label. The owner's example reads «эндометрий 8 мм, антральные фолликулы 5-8,
  доминантный 14 мм» — that is the READER's output wording, not the composer's, so it was not
  touched.
- The 17 pre-existing repo-wide ruff errors and the format drift outside conveyor-2 scope remain
  untouched (inherited debt; none in a file this phase changed).
- **Journaled to the selfheal DB this session: 0.** The one estate finding worth a row — the two
  grep drift-locks that cannot distinguish prose from code — is a TEST change in `tests/`, an
  open door, but it is also a guard whose behaviour the owner should rule on before it is
  loosened; it goes to him in the chat table (🔵 saturday) instead of a silent DB row.

## Self-review (mandatory)
- **What I MISSED:** T15 synced every symbol and still left four sentences claiming the old world
  («posted + pinned» in `verdict.md`'s own description, its Screens row, the generated
  FEATURES.md and a logging row). Only the Step-6 marker sweep found them. The habit worth
  keeping: after syncing a spec, grep the RETIRED behaviour's ordinary ENGLISH words, not just
  its symbol names.
- **What I did TWICE:** ran `ruff format` over whole directories twice and had to revert
  unrelated files the first time. Formatting is per-file work in this repo.
- **What could be SIMPLER:** the lab twin-recreate duplicates the post→pin→persist sequence that
  `BoardService.post_topic_anchor` and `SendService.ensure_surface` already own, because
  `LabIntakeService` is APP-scoped and both of those are REQUEST-scoped. It is the SECOND copy,
  so the rule of three says leave it — but the docstring names the extraction point, and a third
  copy should trigger it rather than a fourth.
- **Where TIME leaked:** trusting the plan's BLAST-GREP enumerations at T3. Re-running its own
  grep command found three more consumers (`verdict_plan._VERDICT_KINDS`,
  `program_age_block._doctor_stage`, the tool's kind description) — two of which would have
  failed SILENTLY. Re-run a plan's greps before implementing against them; they are a starting
  point, not a finished list.

## NEXT
Post-work — invoke `dev-post-work`. **Run on Fable** per the stage-model policy (writer ≠
reviewer). Deliverable: the audit chain over `3c5c3007..690ac7b1`, then the phase close
(delete this hand-off + the plan + the backlog row, seed fix-5).

## OUT of scope
Phase fix-5 (backlog row: DM surfaces F2-37, the manager-card machine F2-65, the
`_both_doctors_flight` retirement) · any `ai/**` brain edit (polygon-only) · the Sonnet→Opus
builder switch (F2-17, Conveyor-5) · F2-58 checks 2/3/4/7 and the questionnaire digest (closed,
no data source) · the pre-existing repo-wide ruff/format debt · any deploy or merge to `main`.
