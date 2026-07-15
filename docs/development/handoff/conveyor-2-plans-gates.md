# Hand-off — conveyor-2-plans-gates (ф6)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф6 conveyor-2-plans-gates".
**Design:** `docs/development/plans/2026-07-15-conveyor-2-plans-gates-design.md` (the phase spec;
the parent `2026-07-09-conveyor-2-doctor-design.md` §4.23-A row ф6 + its §4.x slices stay the
deeper source).
**Plan:** `docs/development/plans/2026-07-15-conveyor-2-plans-gates-plan.md` (READ FIRST — the
zero-context 16-task execution spec; its "Context briefing" lists everything else to open).

## Checklist
- [x] Design · commit `d5f9b1b6`
- [x] Plan · commit `cdbd4cac`
- [x] Execute · DONE — 16/16 tasks (T1–T16) + a T9 regression fix, all green + committed.
  Full gate `pytest tests/` → 6892 passed, 1 xfailed (T16 `b0d47b06`). Ledger complete.
- [ ] Post-work · commit `<hash>`

## NEXT: Post-work
Execute is complete. The Post-work chain (`dev-post-work`) owns: `/lint` → `/test-quality` →
`/audit` reviewer fan-out over the whole diff, then the merge decision (owner big-bang — do NOT
merge to `main`). Watch items for Post-work:
- **One parallel-load test flake:** `tests/apps/potential/adapters/test_donor_try_sink.py::
  test_record_yes_switches_program_writes_event_and_forwards` failed once under the full `-n auto`
  suite, passes deterministically in isolation + file scope (real-PG forward timing). Not a T-task
  regression; triage for a stabilization (it joins the doctor_dispatch lock tests as timing-flaky
  under load).
- **Pre-existing repo-wide lint debt (NOT ф6, NOT in `/lint` scope):** a full `ruff check apps/
  tests/ libs/` reports ~41 E501/B008/F401 across older files (incl. call_bot `*_hypothesis.py`,
  test-factory defaults). `/lint` is changed-files-scoped so it never surfaced; flagged for a
  separate cleanup, not this phase.
- **Accepted debt (allowlisted in `tooling/dry/size-baseline.json`):** `board_service.py` at 1013
  lines (crossed the 1000 cap in T10) — a split is out of ф6 scope.
- **Owner — proposals** (carried below, unchanged) + applied-sync `timezone.md` row (T13) and
  `main.md` boot helpers.

## Execute progress (partial — RESUME AT T15)
**T12–T14 + a T9-regression fix landed 2026-07-15 (evening resume session).**
- T12 `a8b3f56f` — conveyor treatment entry (GRILL-9): `on_treatment_stage` opens the pending
  🤒 step into the SAME `VerdictTreatmentSG` flow with `conveyor_mode`; stage-2 records ONE
  stamped `ACTION_SCHEDULED` (no legacy pair). Tests: `test_conveyor_treatment.py` (+ service).
- **T9 follow-up fix `db75aadd`** — T9's `_round_kind_for_send` added an extra `pool.fetchval`
  (is_retake) to `dispatch_one`, but the 3 mock-based lock unit-tests in `test_doctor_dispatch.py`
  had fixed-length `side_effect`s → `StopAsyncIteration`. The interrupted session died mid
  regression-run (17:48) and never caught it. Fed the extra value; real-DB round_kind test was
  already green. **Watch for more T9–T11 fallout the dead session never verified.**
- T13 `380b14b5` — CALENDAR strip + weekday seatbelt. `apps/potential/common/calendar_strip.py`
  (`calendar_strip` + `weekday_mismatch`); wired into `producer_dialog._first_turn_prompt` +
  `text_input_cli` first-input branch; seatbelt in `on_confirm` (refuses a FACTS date that
  clashes with a named weekday → feeds `SEATBELT:` back, one extra confirm turn). Brain rule
  `8-producer.md` rewritten to a CALENDAR lookup; `timezone.md` registry row added (applied-sync).
  **LIVE probe 7 GREEN** (`others/acceptance/conveyor-2/sweep/runs/t13-after/probe-07.md`): the
  strip reached the brain (`пт 17`), «эта пятница» → 2026-07-17, confirm printed «пятница». Bot
  started 18:33 > code — freshness OK. Also fixed `others/acceptance/snap.py` (was missing the
  doctor providers → GraphMissingFactoryError; gitignored throwaway tooling).
- T14 `<this-commit's parent>` (`feat(ф6 T14)`) — ОЖИДАЕТСЯ composers. Pure
  `apps/doctor/services/expected_line.py` + `apps/lab/services/expected_line.py`
  (+ `expected_line_for_snapshot`); `CaseBrainFacts.plan_remaining_ru` (defaulted) filled from
  `card.verdict_plan.remaining()` in the adapter; doctor line appended in `build_verdict_state`
  + rides `context.expected` via the runner (`expected_line_for` + FSM `expected_line`); lab line
  joins the first-turn prompt + `context.expected`, guarded by a `ValidationError` degrade (a
  malformed snapshot → no line, never a dead turn). Golden STATE test updated.

**NEXT = T15** (stale-✅ honesty). NOT started. `try_begin_exclusive` is a clean read-only
pre-check to add to `TopicTurnConductor` (lock free AND `queue.size == 0`); `submit_exclusive`
stays unchanged (its `rt.lock.locked()` check is the TOCTOU belt). Then T16 (full gate +
`/mock-sync` + knowledge sync). See the plan T15/T16 sections — fully specced.

**Still-dirty tree (parallel ad-hoc session, NEVER commit with the phase):**
`docs/development/plans/2026-07-10-dry-4-research-brief.md`,
`docs/development/process-observations.md`, `tooling/dry/probe/kpi.json`. Every phase commit
this session used explicit pathspec + `git show --stat` to confirm no sweep.

---

## Earlier progress (T1–T8, from the pre-resume session)
Done, each its own green pathspec commit (newest last):
- T1 `c7491e91` — verdict_plan fold (+FoldedStates/CandidateRow/PotentialCardData field)
- T2 `c77f4279` + fix `f85d63de` — card verdict lines; **fix**: plan-hint labels are MARKDOWN
  `**…**`, NOT literal `<b>…</b>` (the accordion runs full_ru through `md_to_telegram_html`
  which ESCAPES raw HTML — proven by probe; plan amended with a T2 «Execute amendment» note).
- T3 `3d62a4b0` — list plan hint (`plan_hint_for_row` in formatting.py; idle arms in list_view).
- T4 `3891fd17` — ConduitGates + conveyor-aware `latest_donor_verdict`.
- T5 `3483de2e` — gate paint + cause toasts (owner §4.16-D verbatim; `popup_for_cause`;
  `flight_gate_cause`). Updated 3 pre-existing tests (new verbatim + gate-aware fixtures).
- T6 `74d86cc0` — advisor STATE gates line + `_doctor_plan_part`.
- T8 `b409a03e` (built BEFORE T7 per the graph) — donor-slice forward + duty-scoped marks +
  sweep + sink fire + delivery supplement. Also carries the accumulated T1–T8 docstrings +
  regenerated dry-symbol shards (the W4 ratchet + `test_committed_shards_match_code` only fire
  on FULL runs — regen via `uv run python -m tooling.dry.symbols.build_symbols`).
- T7 `31d28135` — record_donor_answer tool (mcp_tools_donor.py, self-registers via
  operator.py) + DonorTrySink port + EventDonorTrySink adapter/provider + `1-verdict.md` brain
  rewrite (STRICTLY English per owner — describe the RU question's MEANING, do NOT paste legacy
  RU; the RU/UZ surface renders the reply at runtime). «yes» reuses the shipped `fire_forward`
  with the reject payload. Also fixed 2 latent T8 mypy errors (redundant cast, no-any-return).

**OWNER CORRECTION during T7 (memory `feedback_brains_english_only_enums` reinforced):** brain
instruction text is STRICTLY English — even a fixed question the surface asks a human is
described in English, never pasted as legacy RU. Interface tokens (`[[CONFIRM]]`, `[[TOAST: …]]`,
tool/arg names) stay byte-identical.

**[HISTORICAL — T9 is DONE, `a474e26a`. Kept for the mock-parity/`/mock-sync` reminder at
T16: `GroupSender.send_photo`'s `reply_parameters` still needs mock capture + a mock-feature
test in T16.]** NEXT TASK = T9 (secondary rounds). Discrete foundation FIRST (plan gotcha, all
proven absent): `GroupSender.send_photo` gains `reply_parameters` (`send_message` already has it,
group_sender.py:131) → thread through `card_ops.post_card_photo` (the ONE caller of
`sender.send_photo` on this surface) → mock parity (capture `reply_parameters.message_id` as
`reply_to_message` in `tests/mock_server/methods/media.py` + `messages.py` + a mock-feature test
+ `/mock-sync` at T16). Then `doctor_dispatch.dispatch_one` reads `is_retake` (newest SENT_TO_LAB
payload, `mcp_producer_tools.py:457`) → `round_kind`; adapter threads it to `open_case_surface`/
`record_round`/`compose_delivery` (delivery ALREADY done in T8 — `compose_delivery(round_kind=)`
skips анкета on secondary). Reply chain: board card replies to prev round's
`board_card_message_id`, topic anchor to `prev.topic_card_message_id`, via
`ReplyParameters(message_id=…, allow_sending_without_reply=True)`. `record_round` currently
hardcodes `RoundKind.PRIMARY` (board_service.py:762) — thread the kind.
Then T10→T16 in plan order. **T13 needs the LIVE dev bot for probe 7 (real model calls).** T16
is the full-gate closer (`pytest tests/` + `/lint` + `/mock-sync`) + knowledge sync.

**Verified-clean baseline for the resume:** `pytest tests/apps/potential tests/apps/doctor
tests/apps/lab tests/tooling/dry tests/test_conductor_wiring_drift.py` → green (3507, 2026-07-15).
Full `pytest tests/` NOT yet run this session — that is a T16 gate. mypy/ruff clean on all
touched files.

## WHAT this phase is
The manager finally SEES the doctor conduit: verdict plans render live on card + list, the
ДИФ/Вылет gates arm computed from verdict kind + program (owner-approved toasts), doctor-1
rejects branch (donor try / full stop), rounds 2+ loop with SECONDARY cards, plan-step linkage
marks launched flows, ОЖИДАЕТСЯ joins the doctor + lab STATE, and the CALENDAR strip +
FACTS-weekday seatbelt turn ф1's probe 7 green.

## LOCKED decisions (never re-litigate)
- Big-bang: not on prod until fully ready; later-phase gaps are «closes at фN by design», never
  stubbed (`feedback_conveyor_no_interim_stubs`).
- Brain INSTRUCTION text English-only; code↔brain vocabularies are imported enums.
- The ф5а conductor is the substrate (CHAT_TOPIC keying, `libs/flows/topic_turns.py`, D5 double
  lock) — build ON it. Specs: `topic-turns.md`, `doctor/verdict.md`.
- **Stale-✅ = variant А** (owner 2026-07-15): pre-check before the toast (honest toast), stale
  press becomes a batch context line, runner drops it when the round is already committed.
- **Design §2 option calls** (ConduitGates beside ProgramAgeBlock · SECONDARY = creation-time
  retake flag · plan_step channels (tool arg for 🧪, code-stamped for the ф6 🤒 UI flow) ·
  donor-try «нет» writes no new event · per-app ОЖИДАЕТСЯ composers · strip in
  `apps/potential/common/` · zero new candidate_events types) — settled; the Plan reverses NONE.
- **Plan-stage decisions now ALSO locked** (each grounded in a code fact, plan Clarify log):
  «Сдаёт:» text = SENT_TO_LAB `full_ru` · conveyor d2 rejects join `latest_donor_verdict` ·
  forward hooks in `EventCandidateDoctorSink.doctor_verdict` (supervised f&f) · `round_kind`
  read from SENT_TO_LAB `is_retake` and threaded through the widened `dispatch_case` port ·
  weekday seatbelt in `producer_dialog.on_confirm` pre-turn via `feed_input` directive ·
  ОЖИДАЕТСЯ rides `DialogMeta.context` + `CaseBrainFacts.plan_remaining_ru` ·
  `try_begin_exclusive` is async, `submit_exclusive` unchanged.

## SCOPE of next step (Execute)
Implement the plan's 16 tasks IN ITS ORDER (T1→T6, then T8 BEFORE T7, then T9→T16), each
red→green with its own pathspec commit. Exactly 16 — the ≤16 owner cap holds, no re-slice ask.
T13 includes the LIVE probe-7 re-run (dev bot up; RED before the brain edit is design-recorded,
GREEN after is the phase's acceptance evidence). T16 is the knowledge-sync + full-gate closer
(`pytest tests/` + `/lint` + `/mock-sync`).

## READ-FIRST
1. The PLAN top-to-bottom — context briefing, Norms (new log events), Clarify log (14 locked
   resolutions), then execute task-by-task; every hook point carries a file:line pin.
2. The design §4.x for the task at hand (the plan cites the exact section per task) + parent
   §4.16-D for the VERBATIM toast texts and §4.3/§4.4 for the verbatim render formats.
3. `dev-execute` (the stage skill) + `dev-ai-brain` BEFORE any brain-file edit (T7/T11/T13/T15).

## GOTCHAS (discovered during Execute — READ before resuming)
- **Plan-hint accordion is a MARKDOWN field.** Card/list `full_ru`/`full_uz` render through
  `format_full_text_block` → `md_to_telegram_html`, which ESCAPES raw HTML and converts only
  `**bold**`/`*italic*`/`code`. Emit `**1-й врач:**`, NEVER `<b>…</b>` (probe-proven). Same for
  T14 ОЖИДАЕТСЯ if it ever rides an accordion.
- **PARALLEL-SESSION COMMIT SWEEP is live.** An ad-hoc owner session shares this checkout's git
  index and keeps re-staging its files (`backlog.md`, `call-eval-*`, `dry-4-*`, `kpi.json`,
  `process-observations.md`). It ALREADY swept its files into `f85d63de` once. DEFENCE that
  worked for T8: `git add <exact files>` then `git commit -m "…" -- <exact files>` (explicit
  pathspec on the COMMIT restricts it to those paths even if the index gained others between).
  The require-selfverify hook still forces add + commit as SEPARATE Bash calls (dirty plan docs
  in the tree trip it). ALWAYS `git show --stat <sha>` after committing to confirm no sweep.
- **`_already_sent` is now 3-arg (duty-scoped).** `doctor_dispatch._already_sent(contact_id,
  send_id, duty)`. Any new caller passes the duty. `dispatch_one` computes program+expected_duty
  BEFORE the duplicate check now (reordered).
- **`EventCandidateDoctorSink` constructor gained `dispatch`** (2nd positional/kw) — the provider
  + `test_doctor_sink.py` updated; any new construction needs a `DoctorDispatchService`.
- **`dispatch_case` reads `donor_slice` iff `duty == "donor_verdict"` is EXPLICITLY passed** (the
  forward). A pure-donor PRIMARY passes `duty=None` (routed by program) → full `collected_set`.

## GOTCHAS (inherited + new from Plan)
- **CHAT_TOPIC re-key is global** (`main.py::create_dp`) — any new group FSM read mirrors it via
  `topic_storage_key`.
- **Reviewer worktrees must be removed BEFORE any repo-wide rglob drift-lock runs** (bit ф4).
- **`tests/tooling/dry` + wiring drift-locks fire only on FULL runs** — after any task adding a
  public symbol / provider / conductor registration, run `pytest tests/tooling/dry
  tests/test_conductor_wiring_drift.py` explicitly (the plan marks the tasks: T7, T15).
- **`SessionRoute` is frozen kw_only** — construct with keywords.
- **DROPPED commits (LTRIM) delete human lines** — the T15 drop-guard only drops the CODE-made
  synthetic line (log `synthetic_confirm_line_dropped`); never a human line.
- **The treatment flow is legacy-chained** — the conveyor entry (T12) must NOT reuse the legacy
  SAVE (it aborts on `scheduled_event_id is None` and writes an `ANALYSIS_RESULT` pair);
  `record_conveyor_treatment` writes ONLY the stamped `ACTION_SCHEDULED`.
- **`_already_sent` is send_id-only today** (proven) — T8's duty-scoping must be verified BOTH
  ways (d1 mark ≠ forward suppressor; d2 mark ≠ primary-sweep suppressor).
- **`text_input_cli` has NO `[[FACTS]]` channel** — plan_step for the 🤒 UI flow is
  code-stamped; do not «add FACTS» to that flow.
- **The gates read FOLDED states only** — `compute_conduit_gates` takes
  `Doctor1stState`/`Doctor2ndState`; the one events input goes through
  `donor_switch_after_reject` (§5-G7).
- **NEW (Plan): `GroupSender.send_photo` lacks `reply_parameters`** (proven) — T9 adds it AND
  threads through `card_ops.post_card_photo`; the mock server ignores the field today → mock
  parity (capture + mock-feature test + `/mock-sync`) is part of T9, not optional.
- **NEW (Plan): `build_doctor_*_lines` has TWO callers** — `render/track_line.py:104-105` AND
  `render/flow_screen.py:125,131`; missing the second breaks flow screens (blast-grep result,
  baked into T2).
- **NEW (Plan): `filter_counts_service.py:79` is the 2nd `CandidateRow(` construction** — the
  new `verdict_plan` field is DEFAULTED so it needs no edit; do not "fix" it.
- **NEW (Plan): probe-7 live runs cost real model calls** — run probe 7 only (not the whole
  belt) for the T13 before/after; the fresh-process grabля (README grabля 15: a fix in the tree
  ≠ a fix in the RUNNING process) — restart uvicorn after the brain edit, before the GREEN run.
- A parallel session has uncommitted `tooling/dry/*` + `dry-4-research-brief.md` changes in the
  tree — pathspec every commit, never `git add -A`.

## NOT DONE / residual
- **LIVE ACCEPTANCE of the doctor verdict flow still OWED** (owner-run, METHOD.md): the ф5
  9-probe suite over the batched INPUT format + `probe_10/11/12`. ф6 unblocks end-to-end
  acceptance; it does not perform it.
- **ф5-era by-design residuals unchanged:** G10 heal-on-rebuild, `donor_verdict_at` legacy
  field, duplicate `evidence_file_nos` tolerated, lab-sweep-keeps-memory, `run_once`
  placeholder posts bypass GroupSender.
- **Design-accepted grill residuals** (watch at acceptance): unmarked launches leave a hint
  step until the next verdict (G1); weekday-seatbelt false positives cost one extra confirm
  turn (G6); ОЖИДАЕТСЯ shares STATE's first-turn staleness (G8); microsecond optimistic-toast
  TOCTOU window between `try_begin_exclusive` and the run (G4 — both stale exits still enqueue
  the synthetic line).
- No code was written this session (Plan produces only docs) — every "proven/verified" claim
  in the plan cites its runnable probe or file:line; probe 7 GREEN is NOT yet earned (T13).
- process-observations appended this session: 0 (honest zero — no rule/skill defect noticed).

## NEXT
Post-work — invoke `dev-post-work` (see «NEXT: Post-work» at the top for the reviewer chain +
watch items). Execute is COMPLETE: T1–T16 + the T9 fix, all committed, full gate green
(`b0d47b06`; ledger `docs/development/ledger.md`). Do NOT merge to `main` (owner big-bang).
A DROPPED `others/acceptance/logs/bot.log` is from this session's live probe-7 run (dev bot
stopped after); restart the dev bot before any further live probe (грабля 15).

## OUT of scope
- ф7+ (messaging/inbox/voice/`read_case_file`/deliveries map), ф8 (triage/shelf), ф9 (program
  questions §4.14 — incl. the §4.1-7 pure-donor surrogacy ask — multi-party decisions, repeat
  entries).
- Конвейер-3 treatment execution (pre-filled prescription UX, purchase control).
- The ф5а conductor / verdict-recording internals (shipped + specced) — T15 only ADDS the
  try-acquire seam.
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (carried; owner decides — never self-applied)
- **main.md sync (owner-governed rule):** the lifespan gained the flat boot helpers
  (`_boot_infra` → `_boot_dispatcher` → `_discover_and_include_features` →
  `_post_startup_catchup` → `_shutdown`) and the startup step
  `conductor.flush_pending_on_startup()`. Proposed rows for main.md's «Lifespan startup /
  shutdown» lists when convenient.
- **applied-sync (planned at Execute, listed for visibility):** `timezone.md` gains a
  registry-table row for the CALENDAR strip composer (the rule's own «keep in sync» clause —
  standing narrow exception 2; plan T13).
