# Hand-off — conveyor-2-file-triage (f8b)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "f8b conveyor-2-file-triage".
**Design:** `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md` (READ
FIRST — the owner-APPROVED spec for ALL THREE f8 phases; f8b = §3 rows 15–23, detail
§4.7–§4.10; §3.1 records the owner resolutions R1–R4; the §4.3 blockquote records the
OWNER REVISION 2026-07-18 — delete-at-press — which is now SHIPPED substrate this phase
builds ON). This hand-off is a BRIEFING with pointers — the design is normative.
**Plan:** `docs/development/plans/2026-07-18-conveyor-2-file-triage-plan.md`
(READ SECOND — 14 tasks, zero-context TDD; its Clarify log C1–C16 and Norms
block are binding on Execute).

## Checklist
- [x] Design · commit `575ddf4c` (shared f8 design; f8b slice = rows 15–23)
- [x] Plan · commits `a024713c` + `cb6e31e8` (plan + ledger; self-verify 16/16
  PASS in-doc; owner-requested hardening pass: exhaustive T5 constructor table
  + full-suite gate after the DI change + T13 bounded brain-tuning protocol,
  ≤3 wording rounds per probe)
- [x] Execute · commit `51283be1` (final work commit — T14 knowledge-sync; the
  14 task commits are `735ba7ab`(T1) `c31b5421`(T2) `df7c72c0`(T3) `e40ca73b`(T4)
  `9c9f2afb`(T5) `47e4799b`(T6) `a186c176`(T7) `eef254aa`(T8) `22d714e7`(T9)
  `7a293709`(T10) `d115dbfa`(T11) `c9243026`(T12) `51283be1`(T14-docs); T13 is
  the gitignored belt — step ledger `docs/development/ledger.md`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Second of the three f8 phases (owner slice R1): the TYPE-DESIGN bundle (owner-ORDERED,
row 15: typed per-kind payloads · `TriggerSpan` · narrow repo Protocols · `BrainTurnDeps`
observer-seam merge · `GateCause`↔popup drift-lock); the `call_bot.delivered_refs`
deliveries map + its four writers (row 16, NEW `libs/flows/delivered_refs.py` + mig
`conduit/010`); reply→file resolution into INPUT lines on both girl-topic surfaces
(row 17); doctor bare-file capture + glance + conductor line + combined-ask brain
protocol (row 18); brain file-reference rules (row 19); ALWAYS-SHOW-FILE — `[[FACTS:]]`
gains `evidence_file_nos`, an album under every file-grounded proposal + the pinned
record, video in preview albums (row 20); the relay preview header names the manager —
`relay_preview_to_manager(name)`, the R2 owner verbatim ships WITH this consumer
(row 21); no-button questions — observer non-confirm keyboard → NONE, questions
permanent (row 22); GUESS-THE-OUTCOME-FIRST + plain human style + at-most-one-question
in both group brains (row 23).

## LOCKED decisions (owner — never re-litigate)
- Design §4.7–§4.10 + §3.1 are the LOCKED content. Brain-touching tasks follow §4.16:
  brain text ENGLISH-ONLY zero Cyrillic (`test_operator_brains_are_pure_english`); the
  PLAN drafts brain rules in English; EXECUTE invokes `dev-ai-brain` BEFORE editing any
  brain file; interface tokens byte-identical (`test_brain_contract.py`).
- **OWNER REVISION 2026-07-18 (shipped at f8a Post-work, commit `8576fadc`) — the press
  substrate f8b extends:** ✅/◀ DELETE the whole dialog screen AT the press (rights gate
  → `_delete_dialog_screen`); the recording runs in the background; a failure pages the
  error topic and closes the dialog (manual owner replay — the row persists in the DB);
  the press-error stash / next-press re-toast / press retry is RETIRED; the verdict
  record is always POSTED FRESH + pinned (edit-in-place dead); the cancel fate-write
  runs UNDER the topic lock (`run_exclusive`) on both surfaces. Row 20's "album under
  the pinned record" therefore attaches to the FRESH record post, never to an edited
  confirm.
- Single-tier Sonnet 5 observer; big-bang — never merge to `main`
  (`feedback_conveyor_no_interim_stubs`); NO interim stubs.
- NO nightly cleanup of abandoned drafts; typing indicator DECLINED — do not re-propose.
- f8c (`conveyor-2-lab-parity`, design rows 24–31) is QUEUED — do NOT pull its rows in.
  The f8c Post-work seeds f9 and moves the f9 questions pointer below into that seed.

## SCOPE of next step (Post-work)
Invoke `dev-post-work`: run the quality chain over the whole f8b diff
(`735ba7ab..51283be1`) — `/lint` → `/test-quality` → `/audit` → the reviewer
fan-out (`pr-review-toolkit:review-pr` + the bug-hunting sub-agents) — and fix
every finding. Execute already shift-lefted mypy/ruff, so these should CONFIRM,
not repair; the reviewer fan-out is the real bug-hunt (owner 2026-07-08). Then
run the OWNER-run LIVE acceptance of f7+f8a+f8b on the dev bot (see NOT DONE),
delete the plan + this hand-off + the backlog row, run the orphan sweep, and
SEED the f8c (`conveyor-2-lab-parity`) hand-off — moving the f9 questions
pointer (now `memory/project_conveyor2_f9_questions.md`) into that seed.
Execute's step ledger is `docs/development/ledger.md`.

**Candidate Post-work task — the relay-reliability brain fix (HOME = Post-work,
owner-agreed 2026-07-18):** apply the ONE-SHOT FIX RECIPE in the headline OPEN
FINDING (GOTCHAS) via `dev-ai-brain` — the fix is small and targeted, so the
full f10 nightly polygon is OVERKILL for it; keep the option to SLIDE it into
f10 if the live acceptance still shows flakiness. Do it as a one-shot wording
pass, smoke-run probe_06/15/16 ONCE, and judge by the owner LIVE acceptance on
fresh phrasings — never iterate wording against the 3 probes (reward-hack guard).

## GOTCHAS (standing traps + f8a Post-work outcomes + PLAN + EXECUTE findings)
- **EXECUTE 2026-07-18 findings (what a reviewer must know):**
  - Two files crossed the 1000-line cap under the phase and were split — the
    plan's pathspecs still hold but the symbols MOVED: doctor media handling is
    now `apps/doctor/features/dialog/media.py` (`DoctorMediaSeam`, `handle_media`,
    `_capture_bare_file`, `_transcribe_and_submit`, `_retire_live_keyboards` —
    moved OUT of `handlers.py`, T7); the four observer-repo Protocol slices are
    now `libs/flows/observer_protocols.py` with a runtime re-export at the bottom
    of `observer_proposals.py` (no circular import — TYPE_CHECKING back-imports,
    T10). A lab-runner C901/PLR0915 the phase introduced was split into
    `_resolve_lab_replies` / `_lab_observer_seam` / `_lab_expected_line` (T10).
  - `observer_protocols.py` needed its own `dry` card (`cards-libs-flows.md`) or
    the registry-drift lock reds; each Protocol method carries a one-line
    docstring (W4 symbol-docstring ratchet). A noqa ratchet (60>59) forced
    bundling `_stamp_posted_relay` params into a `_RelayPost` dataclass — keep it.
  - **BELT HARNESS RE-POINTED (T13):** `run_hook` in
    `others/acceptance/conveyor-2/observer/probes/probe_lib.py` now builds
    `TriggerSpan(...)` (was a raw dict → `AttributeError: 'dict' has no 'dump'` at
    `insert_raise`); two probe ctors take `delivered=`. This was STALE HARNESS,
    not a code defect — probe_03/05 PASS after the fix.
  - **HEADLINE OPEN FINDING — belt full re-run `runs/2026-07-18/` = 13 PASS / 3
    FAIL, all 3 on the RELAY path (`probe_06_relay_files`, `probe_15_replyfile`,
    `probe_16_bare_file`).** ROOT CAUSE (genuine model behaviour, NOT a
    code/harness defect): the observer does not reliably convert a "send this to
    the manager / lab" instruction into a `propose_relay` TOOL CALL — in probe_06
    it emits a `cure_first` verdict instead of the companion relay; in
    probe_15/16a it emits `[[SILENT: proposal posted]]` with NO `RELAY_OUT` row.
    Proof it is not the harness: probe_06 imports + registers the real
    `propose_relay`; probes 15/16 set `speakers` matching their input `#id`, so
    the author-gate WOULD resolve — the tool was simply never called. The CODE
    path (executor→row→delivery) is pytest-proven at T-level and the full suite
    is green. NOT fixed in Execute on purpose: tuning the brain against a 3-probe
    belt reward-hacks it — the owner's **f10 conveyor-2-brain-polish** phase runs
    a frozen-judge NIGHTLY polygon for exactly this. Route to owner-run LIVE
    acceptance + f10; if confirmed live, it is a BRAIN-WORDING tune (row 19/23 —
    make the relay-instruction → `propose_relay` call, and "marker only after the
    tool landed", explicit), never a wiring fix.
  - **→ FIX RECIPE (a ONE-SHOT brain-wording pass — Post-work MAY apply it, else
    defer to f10; the behaviour is already SPECIFIED, so STRENGTHEN wording, do
    NOT add rules, and NEVER iterate wording against these 3 probes):** the
    existing anchors are `doctor-operator/CLAUDE.md` job #2 + its Output
    discipline ("a relay raise is performed by CALLING `propose_relay`, THEN
    replying `[[SILENT: proposal posted]]`"), and `1-observer.md` "The relay
    duty" (trigger, line ~160) + the "companion relay" rule (line ~179 — a
    message that BOTH settles a decision AND addresses the manager raises BOTH
    proposals, side by side). Two sharpenings: (a) state that
    `[[SILENT: proposal posted]]` is valid ONLY after `propose_relay` has
    RETURNED — emitting the marker without the tool call is a SILENT DROP (the
    probe_15/16a mode); (b) tighten the companion-relay trigger so a
    "send/pass this to the manager … and write …" instruction (the exact failing
    phrasings are the probe_06/15/16 INPUT lines in the belt) is read as a relay
    (or verdict + companion relay), never collapsed into a verdict alone (the
    probe_06 mode). **VALIDATION DISCIPLINE (owner-agreed 2026-07-18):** run
    probe_06/15/16 ONCE as a SMOKE test only; the REAL judge is OWNER-run LIVE
    acceptance on FRESH phrasings — 3 probes green after a fix aimed at those 3
    probes proves little (reward-hack guard). Confirmed live → done; still flaky
    → hand to f10's frozen-judge nightly polygon.
- **PLAN 2026-07-18 discoveries (full detail = the plan's Clarify log C1–C16):**
  `FileSource.DOCTOR` already EXISTS (`libs/models/enums.py:53`) — the design's
  "new member" claim is stale, do not re-add. · `write_confirmed_fate`'s
  payload compare MUST strip `album_msg_ids` (C8) or every superseded chain
  reads `edited_confirmed`. · `delivered_refs` gains a `thread_id` column
  beyond the design's four (C4 — the f8c senders query needs it); General is
  stored `thread_id=NULL`. · The bare-file marker carries the files-row id
  (`[file f{id}] {category}`, C2) — the deep-read-by-row-id mandate requires
  it. · Media-group homogeneity: photos+videos mix, documents do NOT
  (`telegram-features/references/messages.md:234`) — `partition_for_albums`
  encodes it. · `capture_and_classify` must NOT double-classify (C12 — skip
  the fire-and-forget spawn on that path). · Deliberate RED wave at T1–T3:
  the `insert_raise`/`BrainTurnDeps`/keyboard test re-points are enumerated in
  the plan — re-point them in the same task, never weaken piecemeal.
- Mock parity pre-verified: `sendMediaGroup`/`deleteMessages`/`pinChatMessage`
  routed (`tests/mock_server/server.py:166,176,191`) — no new Telegram method
  in this phase, `/mock-sync` should be a no-finding pass at Post-work.
- **The f8a Post-work REVISED the phase's own shipped behaviour** (owner decision
  2026-07-18, after a reviewer fan-out found a cancel/confirm race): see the LOCKED
  block above. The revision commit `8576fadc` carries the full proof chain (7092
  passed / 1 xfailed; belt probes 8/11/13/14 re-run PASS — probe 8 on live model
  turns; probe 6 re-pointed but NOT re-run, its executor leg is pytest-proven).
- **Shared fate write:** `write_confirmed_fate` (`libs/flows/observer_proposals.py`)
  is the ONE CONFIRMED/EDITED_CONFIRMED writer (doctor fate / lab commit /
  RelayExecutor). New press paths ride it — never a private copy.
- **Fail-closed press gate:** a decision row with no resolvable presser refuses +
  pages (`observer_press_refused_no_designated_presser`). Keep this invariant when
  touching `_press_gate`.
- **PARALLEL-SESSION COMMIT SWEEP risk STILL STANDING** (a retro P16 session shared
  the checkout this session — its commits interleave the f8b task commits in
  `git log`): commit WITH the pathspec, stage and commit in SEPARATE Bash calls
  (selfverify hook). Foreign dirty files at Execute close:
  `docs/development/plans/2026-07-10-dry-4-research-brief.md`,
  `docs/development/process-observations.md`, and the 7 regenerated
  `docs/system/dry-symbols/*.md` (only the `generated: <commit>` stamp moved —
  symbol counts unchanged; a hook re-stamps them off the retro commits) — NEVER
  stage them into an f8b/cycle commit.
- **The belt is gitignored** (`others/acceptance/conveyor-2/observer/` — PLAYBOOK.md
  carries the revised probe oracles); reviewer worktrees must be REMOVED before
  repo-wide rglob drift-locks run (proven again this Post-work: 3 phantom failures).
- Standing invariants: `_pending_or_drop` re-resolve UNDER the topic lock;
  RelayExecutor resumability via `relay.event_id`; `expire_pending_for_topic` in BOTH
  sweeps; the `_classify_reply` `verdict` fallback (mutation-pinned);
  `TurnOutcome.FAILED` keeps the batch queued (equivalent-mutant note: FAILED
  short-circuits in `_worker` before `commits_batch` is consulted).

## NOT DONE / residual (mandatory)
- All 14 tasks implemented, TDD per task, FULL `pytest tests/` green at Execute
  close: **7164 passed, 1 xfailed** (the 1 xfail is pre-existing, not f8b). Task
  hashes in the checklist; step ledger `docs/development/ledger.md`.
- **Post-work quality chain NOT yet run** — `/lint` → `/test-quality` → `/audit`
  → reviewer fan-out is the Post-work stage's job, not Execute's. Execute
  shift-lefted mypy `--strict` + ruff clean on the diff, so these should CONFIRM.
- **tighten-types / try-except skills NOT invoked as separate passes** (dev-execute
  §6) — the typing/narrow-except discipline was applied per-task instead
  (`mypy --strict` + ruff clean); Post-work's `/lint`+`/audit` is the backstop.
  Recorded honestly, not as a tick.
- **T13 belt: full re-run done — 13 PASS / 3 FAIL** (`runs/2026-07-18/`; 2 new
  probes authored: `probe_15_replyfile`, `probe_16_bare_file`). The 3 FAILs are
  ONE root cause on the relay path (headline OPEN FINDING in GOTCHAS) — genuine
  model behaviour, not a code defect; the CODE path is pytest-proven + suite
  green. ROUTED to owner-run live acceptance + the f10 brain-polish nightly
  polygon (deliberately NOT brain-tuned in Execute — reward-hack risk).
- **LIVE acceptance of f7+f8a+f8b on the real Telegram dev bot still OWED,
  owner-run** — the aiogram press/keyboard/media glue over a real group is
  pytest-proven, not group-live-proven. Restart the dev bot AFTER any merge
  (METHOD trap 1). This is the single biggest residual.
- **Voice transcription never exercised against a real Telegram voice file** (unit +
  fixture proven only) — unchanged, carried; the T7 bare-file capture path shares it.
- process-observations appended this Execute session: **0** (honest zero — no
  rule/skill defect surfaced during Execute).
- The probe scratch DB `observer_probe_f7` persists on the test PG (:5433) — tmpfs,
  clears on container restart; the belt `TRUNCATE`s it per probe.

## ⚠️ Owner — proposals (carried; owner decides)
- **NEW (f8a Post-work 2026-07-18):** `pip-audit` reports `mcp 1.27.2` →
  CVE-2026-59950, fix in `1.28.1` (pre-existing, deps untouched by the phase) —
  schedule a bump. · The code-simplifier's NOT-applied recommendations (its top
  find, the `write_confirmed_fate` dedup, IS applied): further splits of
  `_validate_relay`/`_run_propose_relay`/`toggle_list` — cosmetic, deferred. ·
  The watchman heartbeat is ENGINE-WIDE by design (one lively topic can mask a
  stuck one) — reviewer flagged the blast radius; owner may want per-topic
  granularity later. · `WORKING_DAY` bare 2-tuple decoded positionally at two
  sites — a NamedTuple would name the window; low value, not applied. · The
  untracked `docs/development/retro-reports/2026-07-18.md` (parallel retro
  session) cites the now-deleted f8a hand-off — regenerate or ignore.
- Type-design fixes — owner-ORDERED, THIS phase's row 15 (typed payloads ·
  `TriggerSpan` · narrow repo Protocols · `BrainTurnDeps` observer-seam merge ·
  `GateCause`↔popup drift-lock).
- **`sender_name` additive payload key** on relay events — additive per database.md
  §20; an interface addition beyond the f7 design's explicit key list (informational).
- **pr-test-analyzer coverage gaps that survive f7 (pre-existing):** pure-donor /
  dual-program `flight_cause` arming defaults; `doctor_forward_stuck` /
  `no_primary_send` escalation paths; `expected_line_for_snapshot` real-snapshot
  extraction; `record_donor_answer` `case is None` refusals; `_rebuild_rounds` with a
  still-open latest round; `verdict_plan_hint` `text_uz or text_ru` UZ-fallback.
- **Pre-existing debt (NOT blockers):** `action_blocked_popup` unregistered in
  logging-events; repo-wide ~41 E501/B008/F401 in older files.
- **applied-sync (f6, after-the-fact review):** `timezone.md` CALENDAR-strip row;
  `main.md` lifespan boot-helper rows proposal.
- **applied-sync (f8a Execute T12, `1bbea41d`, after-the-fact review):** `timezone.md`
  gained the watchman working-hours row.
## f9 QUESTIONS PROTOCOL — pointer (record-keeping home moved)
The full owner-decided f9 questions protocol (topic-birth-from-a-question, the two-scenes
standard, the pin/board rules, the consequence matrix, corpus evidence) lives in project
memory: `memory/project_conveyor2_f9_questions.md` (extracted 2026-07-18 to keep this
hand-off English-only per the owner's cycle-doc rule). It is RECORD-KEEPING ONLY for f8b —
the f8c Post-work carries this pointer into the f9 seed. Discussion is ONGOING; the owner
will add items to the memory file, which is the single source of truth for f9 verbatims.

## NEXT
Post-work — invoke `dev-post-work` → run the quality chain + reviewer fan-out
over `735ba7ab..51283be1`, fix findings, run the owner LIVE acceptance, then
delete the plan + this hand-off + the backlog row, orphan-sweep, and SEED the
f8c `conveyor-2-lab-parity` hand-off (carrying the f9 questions pointer).

## OUT of scope
- f8c `conveyor-2-lab-parity` (design rows 24–31) — queued, seeded at its Post-work.
- f9 (the QUESTIONS pointer above is RECORD-KEEPING ONLY — the memory file moves to
  the f9 seed at f8c Post-work).
- Conveyor-3 treatment execution; the manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.
