# Hand-off — conveyor-2-press-protocol (f8a)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "f8a conveyor-2-press-protocol".
**Design:** `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md` (READ
FIRST — the owner-APPROVED spec for ALL THREE f8 phases; f8a = §3 rows 1–14, detail
§4.1–§4.6 + §4.14/§4.15 slices; §3.1 records the owner resolutions R1–R4; §2 carries the
Reuse verdict + the supersession record over parent §4.17-B/C). The parent design's
§4.23-A now carries the re-slice blockquote. This hand-off is a BRIEFING with pointers —
the design is normative; do not re-derive protocol content from older docs.
**Plan:** `docs/development/plans/2026-07-17-conveyor-2-press-protocol-plan.md`
(READ SECOND — 16 tasks, zero-context TDD; its Clarify log + Global constraints
bind Execute).

## Checklist
- [x] Design · commit `575ddf4c`
- [x] Plan · commit `8a96da4f`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
First of the three f8 phases (owner-approved slice R1): the RIGHTS & PRESS PROTOCOL
(duty doctor = the only deciding finger; voice/press split; named toasts; owner off the
doctor allow-list; lab buttons operator-only; designated-presser columns), the DELETION
& TOPIC-APPEARANCE protocol (confirmations deleted after ✅ on BOTH surfaces; verdict
edited-in-place + pinned; stamps retired), the superseded-keyboard immediate strip + the
«⬇️ Устарело — новое предложение ниже» toast, the FAILURE-HANDLING & AUTO-RECOVERY
protocol (silent groups, `TurnOutcome.FAILED`, escalating retry alarm, watchman,
press-error toasts), the RelayExecutor idempotent-event fix (owner-ORDERED), the three
brain-tuning findings, and the probe-belt re-points (2/4/5/6/7/8) + new f8a probes.

## LOCKED decisions (owner — never re-litigate)
- Design §4.1–§4.6 + §3.1 are the LOCKED protocol content for this phase. Highlights the
  Plan must not soften:
  - **Voice ≠ press** (§4.1): `resolve_press_actor` (duty doctor ONLY, both groups, all
    kinds) vs `resolve_voiced_actor` (the f7 matrix, unchanged) — a chief-authored
    repeat-entry ruling stays recordable, it just waits for the doctor's press.
  - Relays are pressed by their AUTHOR; `propose_relay` gains `author_message_id` +
    `press_class` (`qa` | `instruction`) + `press_rationale`; `instruction` → duty
    doctor presses.
  - Owner-FIXED wordings (R2): «Подтвердить может: {имя}» (named toast, shown ONLY to
    registry clinic members; everyone else the standard no-access toast) and
    «📨 Менеджеру {имя}:» (relay preview header — lands at f8b, the template ships when
    its consumer does).
  - ◀ and ✏️ under the same lock as ✅; wrong presses bump `wrong_role_presses`.
  - DELETION (§4.3 + R3): after ✅ EVERY confirmation leaves the group (relay → deleted
    after delivery; verdict → EDITED in place into the pinned record; repeat-entry +
    program-switch → deleted). Sent-stamps retired everywhere. Success signal =
    disappearance / becoming-the-record. **The 48 h edge is DISSOLVED** — bot-own group
    messages are deletable at any age (verified `telegram-features/references/messages.md`);
    the nightly sweep stays as generic safety net only.
  - FAILURE (§4.5): groups stay SILENT on turn failures — no banners, batch NOT
    consumed (`TurnOutcome.FAILED`); first failure pages via `log_claude_error`,
    retries INFO; retry alarm 60s→300→900→1800→3600 cap in the conductor + a
    every-minute cron row; watchman = Redis heartbeat `observer:last_turn_done` + a
    30-min job paging when queues non-empty and heartbeat older than 2 working hours
    (09:00–21:00 Tashkent); decisions move to strip-on-success (no strip on flash);
    press failures stash the classified category → the NEXT press toasts it and
    retries. DM surfaces keep their banners unchanged.
- Single-tier Sonnet 5 observer; big-bang — never merge to `main`
  (`feedback_conveyor_no_interim_stubs`); NO interim stubs.
- Brain text English-only, ZERO Cyrillic in operator bundles
  (`test_operator_brains_are_pure_english`); code↔brain vocabularies = imported English
  enums; interface tokens byte-identical (`test_brain_contract.py`).
- NO nightly cleanup of abandoned drafts; typing indicator DECLINED — do not re-propose.
- The f5a conductor + f7 observer substrate are the base — build ON them.
- f8b (`conveyor-2-file-triage`, design rows 15–23) and f8c (`conveyor-2-lab-parity`,
  rows 24–31) are QUEUED phases — do NOT pull their rows into f8a. Each Post-work seeds
  the next phase's hand-off from the design §3 table.

## SCOPE of next step (Execute)
Implement the plan task-by-task, T1→T16, TDD, one commit per green task
(`dev-execute`). The plan is self-contained: exact files, signatures, failing
tests, run commands, commit pathspecs. Task order/deps: T1→T2→T3→T4; T5[P after
T1]; T6→T7→T8→T9; T10; T11→T12; T13[P after T1+T4]; T14[P after T1]; T15 (brain
via `dev-ai-brain` FIRST, then belt re-point + full re-run, expected 14/14 with
timing blocks); T16 knowledge-sync. RU/UZ display strings are copied at Execute
from the verbatims memory (`project_conveyor2_f7_observer_verbatims.md`, f8
table) — never invented.

## READ-FIRST
1. The plan (path above) — IN FULL, including Global constraints + Clarify log
   (12 resolved ambiguities; #5 human-ids deletion trap and #6 lab never-post
   refinement change shipped behaviour deliberately).
2. Design §4.1–§4.6 + §4.14–§4.16 + §3.1 (LOCKED protocol content; §4.16
   brain-authoring rule: `dev-ai-brain` BEFORE any brain edit, English-only).
3. The press path at source (same list as before): doctor + lab dialog
   `handlers.py`, `decision_rights.py`, `relay_executor.py`,
   `libs/flows/{observer_proposals,brain_dialog,topic_turns}.py`,
   `board_service.py::commit_verdict_surface`, `scheduled_jobs.py`.
4. `others/acceptance/conveyor-2/observer/PLAYBOOK.md` §Fresh-session re-run +
   §Harness notes (fixture-girl match, JSONB codec, RedisSessionStore) — before
   T15.
5. `.claude/rules/process.md` + `dev-execute`.

## GOTCHAS
- **The f7 morning matrix is suite-pinned** (`test_decision_rights.py`,
  `test_confirm_commit.py`, probes 4/5/7): expect a large deliberate RED wave — re-point
  pins in the SAME tasks as the behaviour change, never weaken piecemeal.
- **The voice/press split is the subtle half** — collapsing the two resolvers back into
  one matrix makes chief-authored rulings unrecordable (grill №1). `record_response` /
  `record_decision` keep the VOICED matrix; only the finger gate changes.
- The press path MUST keep both post-work properties: `_pending_or_drop` re-resolve
  UNDER the topic lock, and RelayExecutor resumability via the relay stamp.
- Decisions currently strip the keyboard on the toast flash (`_flash_toast(strip=…)`) —
  §4.5 moves them to strip-on-success; the old «confirm turn re-presents on failure»
  path dies WITH the banners (a failed confirm now keeps live buttons + silence).
- `expire_pending_for_topic` is wired into BOTH topic sweeps — do not re-add an expirer;
  sweeps also close the fate rows of deleted-topic proposals (questions have no buttons
  but CLARIFY rows still expire there).
- The lab confirm's fate row classifies as `verdict` when `[[FACTS:]]` has no `kind` —
  deliberate, mutation-pinned (`_classify_reply` fallback).
- Lab General updates arrive with `message_thread_id=None`, never 1 (F-2A-1) — the lab
  press gate must not assume a thread id (General presses stay out of scope until f8c,
  but the gate lands now and must not crash there; `_confirm_gate` currently asserts
  `thread_id is not None`).
- Lab owner-bypass scope: the guard KEEPS the owner's message bypass; ONLY the three
  buttons refuse non-operators (design §4.1 last paragraph).
- Voice lines enqueue when transcription finishes (may follow a later text line) —
  accepted ~1%; do not «fix» with blocking calls.
- **PARALLEL-SESSION COMMIT SWEEP risk standing**: commit WITH the pathspec (not just
  stage), `git show --stat` after; stage and commit in SEPARATE Bash calls (selfverify
  hook). A parallel session's dirty files live in the tree right now
  (`2026-07-10-dry-4-research-brief.md`).
- Probe-belt harness traps: PLAYBOOK §Harness notes (fixture-girl match, JSONB codec on
  scratch pools, RedisSessionStore for multi-turn).
- Reviewer worktrees must be removed before repo-wide rglob drift-locks run.
- Edited/deleted human messages after the brain read them: ACCEPTED (`observer.md`
  §Edge rulings).
- NEW at Plan — **both runners feed HUMAN line ids into `dialog_msg_ids`**
  (doctor `runner.py:238-241`, lab `runner.py:296-303`), so today ✅/◀ cleanup
  DELETES what humans typed; plan T6 fixes it at source BEFORE the deletion tasks
  — do T6 before T7/T8/T9, never patch per-site.
- NEW at Plan — `delete_messages_chunked` calls `bot.delete_messages(chat_id,
  list(chunk))` POSITIONALLY; mock asserts must use `.await_args.args`.
- NEW at Plan — T2 leaves a one-line `decision_actor_for` shim (marked
  `# f8a T4 removes`) so T2 lands green; T4 MUST delete it.
- NEW at Plan — T3 adds two strict-xfail brain-contract pins that T15 un-marks;
  do not "fix" them early (the brain text lands only in T15, via `dev-ai-brain`).
- NEW at Plan — the lab General ✅ today CRASHES on `assert thread_id is not None`
  (`_confirm_gate`) when a confirm keyboard appears in the General thread; T5
  replaces the assert with a logged drop.
- NEW at Plan — the belt grows to 14 probes (4 new: press-toasts, silent-failure
  retry, deletion protocol, supersede strip); the T15 sweep is the FIRST fresh
  `run_all.py` that must prove the latency `--- timing ---` blocks (owed duty).
- NEW at Plan (Amendment 1) — **supersede is PER-KIND, so two pending proposals
  (verdict + relay) legally coexist**: the press resolve goes BY THE PRESSED
  MESSAGE ID first (`pending_by_msg_id`, plan T1) on BOTH surfaces; only the
  fallback classifies outdated-vs-stale. Do NOT implement the outdated check as
  a bare stash-vs-pressed-id comparison — it mis-toasts the second pending kind.
- NEW at Plan (Amendment 1) — e2e press suites join the RED wave:
  `tests/apps/lab/e2e/test_lab_dialog_e2e.py` presses as user 9001 (seed it into
  `lab_partner_operators` after T5's gate) and
  `tests/apps/doctor/scenarios/test_verdict_flow_e2e.py` must press as the duty
  doctor after T4.

## NOT DONE / residual (mandatory)
- **LIVE acceptance of f7 on the real Telegram dev bot still OWED, owner-run** — the
  belt proves brain judgment + fate plumbing with Telegram mocked; the aiogram
  press/keyboard glue is pytest-proven, not group-live-proven.
- **Voice transcription never exercised against a real Telegram voice file** (unit +
  fixture proven only).
- **Per-turn LATENCY instrumentation never exercised live** — the FIRST fresh-session
  `run_all.py` sweep (f8a Execute-end) must prove it: every `runs/<date>/probe_*.md`
  carries the `--- timing … ---` block; report per-turn wall seconds + name the 3 s
  debounce when quoting production numbers (owner requirement).
- **RelayExecutor analytics-dup window** — plan T14 (owner-ORDERED), not fixed yet.
- Plan stage wrote NO code — suite last known green at f7 close (`8b283c1b`,
  `7028 passed / 1 xfailed`); not re-run this session (docs-only changes; the
  RED-probe sweep ran read-only imports, evidence in the plan's Self-verify).
- The probe scratch DB `observer_probe_f7` persists on the test PG (:5433) — tmpfs,
  clears on container restart.
- process-observations appended this session: 0 (stated honestly — no rule/skill
  defect surfaced at Plan).

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-17-conveyor-2-press-protocol-plan.md` T1→T16.

## OUT of scope
- f8b `conveyor-2-file-triage` (design rows 15–23) + f8c `conveyor-2-lab-parity` (rows
  24–31) — queued, seeded at the respective Post-works.
- f9 (the QUESTIONS block below is RECORD-KEEPING ONLY — carry it forward in each f8
  hand-off; it moves to the f9 seed at f8c Post-work).
- Conveyor-3 treatment execution; the manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (carried; owner decides)
- CLOSED at f8 Design (2026-07-17, do NOT re-ask): the two display wordings (R2 —
  approved verbatim); `relay_no_manager()` (situation cannot occur; dead safety net);
  `recipient_*_name()` stamp words (stamps retired — MOOT); the `propose_relay`
  attachment-msg-ids note (stamps retired; f8b's album-id tracking replaces it —
  design grill №10).
- Type-design fixes — owner-ORDERED, scheduled as f8b row 15 (typed payloads ·
  `TriggerSpan` · narrow repo Protocols · `BrainTurnDeps` observer-seam merge ·
  `GateCause`↔popup drift-lock). Designated-presser columns land HERE (f8a row 6) —
  the same-rows bundle note is honored across the two phases.
- **`sender_name` additive payload key** on relay events — additive per database.md §20;
  an interface addition beyond the f7 design's explicit key list (unchanged, informational).
- **pr-test-analyzer coverage gaps that survive f7 (pre-existing):** pure-donor /
  dual-program `flight_cause` arming defaults; `doctor_forward_stuck` /
  `no_primary_send` escalation paths; `expected_line_for_snapshot` real-snapshot
  extraction; `record_donor_answer` `case is None` refusals; `_rebuild_rounds` with a
  still-open latest round; `verdict_plan_hint` `text_uz or text_ru` UZ-fallback.
- **Pre-existing debt (NOT blockers):** `action_blocked_popup` unregistered in
  logging-events; repo-wide ~41 E501/B008/F401 in older files.
- **applied-sync (f6, after-the-fact review):** `timezone.md` CALENDAR-strip row;
  `main.md` lifespan boot-helper rows proposal.
- **Upcoming applied-sync (f8a Execute T12):** `timezone.md` gains the watchman
  working-hours row (its own keep-in-sync clause requires the same-change edit).
- **Informational (plan Clarify #6, no question):** the lab ✅ commit stops
  POSTING the body message instead of post-then-delete — the visible outcome of
  design §4.3/R3 is identical (confirm screen disappears, operator words remain,
  manager badge lights via the sink event) and a paced group send is saved.

## f9 QUESTIONS PROTOCOL — owner decisions from the 2026-07-16/17 night review (STATUS:
discussion ONGOING — the owner will add more items; record-keeping home until the f9
hand-off exists; carry this whole block into the f9 seed at f8c Post-work). Written for a
zero-context reader; every "exists" claim below was code-verified 2026-07-17.
1. *Scope & trigger.* The manager can ask the doctor a question about a girl BEFORE any
   lab workup. Two kinds are foreseen — a REPEAT-entry ask («can she enter the program
   again?») and a PRE-ENTRY health ask («she has kidney-related hypertension — can she
   join at all?») — but the MECHANISM keys on "any doctor-bound question about a girl",
   so unforeseen kinds still flow; the kind only decides WHAT gets recorded (a structured
   decision vs plain Q&A).
2. *Gate: the girl MUST exist in потенциальные.* Questions about girls not in the system
   are refused by the assistant («add her to потенциальные first» — manual add exists).
   Rationale: a ruling needs a card to land on. This kills the "write to the board topic
   for unknown girls" idea entirely — ONE path only.
3. *What the manager must provide:* exact surname+name ONLY (the assistant confirms the
   spelling against the card BEFORE sending; a mismatch → fix the card). Age is taken
   from the card; missing → the assistant asks for the exact age. Birth/caesarean details
   are NOT required (corpus: the clinic looks the girl up itself — nurse: «Знайду карту —
   напишу», «Напишіть прізвище як по паспорту»). Which program the ask concerns — one
   clarify if unclear.
4. *Code-side age belts run BEFORE the doctor is bothered* (both shipped:
   `apps/potential/common/constants.py` — `DONOR_AGE_MAX_INCLUSIVE = 31`,
   `SURROGATE_AGE_MAX_INCLUSIVE = 40`; the producer tools already refuse over-age
   programs). Donor asked & she is >31 → instant refusal, no doctor round-trip.
5. *Routing: EVERYTHING to doctor 1* (owner: simpler; mirrors the existing
   reject→donor-try flow which also runs through doctor 1). Doctor 2 keeps only the
   formal donor verdict after a real workup.
6. *Topic birth (the ONE genuinely new mechanism).* Today a girl's doctor topic is born
   only at dispatch-after-analyses; `deliver_manager_message`
   (`apps/doctor/adapters/doctor_link.py:183`) raises `DoctorCaseNotFoundError` without a
   case. f9: the FIRST doctor-bound question about the girl CREATES her case+topic as the
   case's FIRST STAGE, WITHOUT a photo (no passport yet). Everything downstream reuses
   shipped machinery verbatim:
   - topic ICON: the existing per-program custom-emoji map `PROGRAM_TOPIC_ICON`
     (`apps/doctor/features/board/render.py` — 🤰 surrogate / 👶 donor / 👑 both), keyed
     by the ASKED program;
   - topic TITLE: the existing glyph machinery `topic_title()` —
     `{glyph} Фамилия И.О. (Менеджер)`; NEW glyph ❓ while the question is open, → 🟢 on
     an allow, 🔴 on a deny; if she later enters real workup the SAME topic continues
     under the standard glyph rules (one girl = one topic forever);
   - the question posts EXACTLY like today's shipped manager messages
     (`{sender_name}:\n{text}` — the manager's pseudonym), delivered by the same seam;
   - the first-stage case card (photo-less, button-less) is ALSO posted INSIDE the topic
     and PINNED — the pre-entry twin of the shipped anchor-card pattern;
   - PIN RULE (owner REVISION 2026-07-17, replaces the earlier "pin every question"):
     questions are NEVER pinned. ONLY milestone cards pin — the first-stage case card,
     later the full anchor (photo), and verdicts — and a pin is NEVER removed, so the pin
     bar reads as the girl's milestone history. Persist the first-stage card's pin id in
     the EXISTING `DoctorCaseSnapshot.pinned_message_ids`
     (`apps/doctor/models/snapshot.py:74`) — the post-sweep rebuild already re-posts and
     re-pins from that list, so no new storage;
   - the topic lives under the standard 12h-idle sweep + self-heal (the deliver seam
     already heals a swept topic — verified in code).
7. *The board («Заключения») card — first stage, photo-less.* Reuse `_post_board_card` /
   `board_caption` (real caption shape verified: «🤰 Каримова Камила · 17 июля») with a
   ❓ glyph prefix and NO photo; keyboard = ONLY the existing jump button «📂 Топик»
   (green, direct topic link — already shipped). The «📋 Список» button NEVER appears on
   pre-entry cards — not even on a second question (there are no files to list).
   BOARD-CARD RULE (owner REVISION 2026-07-17, replaces the earlier "new card per
   question"): the board card is posted EXACTLY ONCE — at topic birth. Follow-up
   questions NEVER touch the board (they go into the topic only — see item 12). The
   shipped reply-chain (`_post_board_card` reply parameter, round ≥2 replies to the
   previous round's cards) stays reserved for REAL rounds — dispatch-after-analyses and
   the conveyor 3–4 retakes / new-doctor conclusions. After the ruling, the card's glyph
   recolors ❓ → 🟢/🔴 via the existing caption-tail repaint mechanism.
8. *The ruling and its recording.* The doctor answers in WORDS in the topic; the f7
   observer raises the decision proposal; the DUTY DOCTOR presses ✅ (the f8 rights
   protocol); the confirmation message is DELETED after success (the f8 deletion
   protocol; NOT pinned — unlike verdicts). Recorded as a NEW journal event carrying the
   manager's question text + the doctor's answer + the outcome, so any brain reading the
   girl's history sees the full decision chain automatically (the assistant's HISTORY
   block is built from the same journal — no extra wiring). Decision vocabulary = the
   repeat-entry shape: yes / no / with-a-date / with-a-condition; counter-questions from
   the doctor are a normal round (the open-questions machinery already handles them).
   An allow is PROVISIONAL («на этот момент по анамнезу подходит») — the real verdict
   still comes after analyses; an allow only opens the road.
9. *Consequence matrix (what a deny does to the card):*
   - «сурмаму нельзя», donor age gate open (≤31): the 💉 DIF button goes RED (DIF is a
     surrogate-only step; new gate cause + popup wording to approve at design); the 🧪
     analyses stay ALIVE (donor workup possible) — the analyses-dialog brain gets one
     STATE line («surrogate closed by the doctor pre-entry; donor available») and the
     send-to-lab code belt refuses surrogate programs (extend the existing
     `_program_gate` — the same mechanism that refuses donor programs after a d2
     reject). The assistant HINTS: «сурмама закрыта, по возрасту донор возможен —
     спросить врача про донора?» — the manager decides, never auto-asked (the standing
     no-auto-chaining rule); the follow-up ask rides the same topic.
   - «донора нельзя» (pre-entry, from doctor 1): feed the EXISTING donor-closed
     machinery — the 🥼🥼 submenu button goes red with the SAME shipped popups
     («⚠️ Врач отказал — не может быть донором» / «⚠️ Девушка старше 31, не может быть
     донором»); the surrogate flow is untouched.
   - BOTH programs closed (by rulings, age, or any mix — incl. the doctor explicitly
     closing both): FULL STOP, same family as the shipped doctor-reject stop (popup
     «🔴 Врач отказал — девушку можно только в архив» — wording variant for the
     pre-entry cause to approve at design). OWNER CHANGE to the full-stop card: it keeps
     EXACTLY THREE live buttons — ✏️ анкета (webapp edit), 🗑 Архив, ◀ к списку (blue) —
     everything else REMOVED (today's shipped behaviour keeps all buttons red; change it
     for the existing reject-stop too so both stops look identical).
   - Nothing is ever invented on the card header — no extra text lines (owner explicit).
10. *Corpus evidence (others/harvest, the year of real chat):* ~35 pre-screening asks
    overall; 7 clean FIRST-TIME condition asks with no analyses — live thread ids
    721740, 737747, 737992, 741721, 743018, 743764, 753403; real answer shapes: terse
    «Да»/«Нет», reasoned deny («гипертоническая болезнь — противопоказание…»),
    provisional allow («на этот момент по анамнезу подходит»), counter-questions
    («Сколько ей лет? Родов 2?»), date terms («Не раньше мая 2026»). The doctor HERSELF
    complains managers do not pre-ask («Почему не спросили сначала можно ли её брать? А
    уже набрали анализы?») — the feature has clinic-side demand.
11. *New vs reuse:* NEW = (a) topic birth from a question (light first-stage case, no
    photo), (b) the pre-entry decision event + its gate feed, (c) the ❓ glyph + board
    question-card variant + the milestone-pin rule. EVERYTHING else — topic service,
    icons, titles, named delivery, observer/proposals/presses, board repaint, pins
    storage, sweeps/heal, age belts, donor-closed reddening, full-stop mode — is shipped
    code reused as is.
12. *THE TWO-SCENES STANDARD (owner, 2026-07-17 morning) — the whole feature is exactly
    two visual scenes, for ANY question kind (health pre-ask, repeat entry,
    program-switch-after-reject, any future kind). The kind changes ONLY the question
    wording and what gets journaled/gated — never the pictures.*
    - SCENE 1 — no topic exists in THIS doctor's group: topic is born (item 6) + the
      board card is born (item 7). Topic content: the pinned photo-less first-stage card
      (no buttons) + the question as a PLAIN UNPINNED message `{sender_name}:\n{text}`.
    - SCENE 2 — the topic already exists: the question posts into the topic as a plain
      unpinned message. The board is NOT touched; nothing else changes.
13. *Kind → scene mapping (all four known cases):*
    - rejected as DONOR by doctor 2 → manager asks doctor 1 about SURROGATE = SCENE 1 in
      doctor 1's group (her doctor-2 topic stays where it is, untouched; the question
      text carries the reject context — «doctor 2 rejected her as a donor; can she join
      the surrogacy program?»);
    - rejected for SURROGATE by doctor 1 → ask about DONOR = SCENE 2 (her doctor-1 topic
      already exists — the reject happened there);
    - REPEAT entry: topic existed in a past round = SCENE 2 (a swept topic self-heals via
      the shipped deliver seam); girl never had a topic (pre-bot history) = SCENE 1;
    - health PRE-ASK: new girl = SCENE 1; topic exists = SCENE 2.
14. *Title status lifecycle + the scene-2 rule (owner chose variant A).* The title's
    FIRST CHARACTER always shows the girl's STAGE — never an "unread question" flag:
    ❓ question open → 🟢 allowed / 🔴 denied → 🔵 in workup (shipped) → verdict glyphs
    🟢 / 🟢🤒 / 🤒 / 🔴 (shipped). Example full path: ❓ → 🟢 → 🔵 → 🟢🤒. A SCENE-2
    question NEVER changes the title (no temporary ❓ prefix): question visibility is the
    topic's unread badge + the no-sweep-while-unanswered rule (item 16). The topic ICON
    (program custom emoji) never changes after creation.
15. *Program is REQUIRED before topic creation* — it fixes the icon AND feeds the
    downstream gates (a pre-entry donor deny must redden the donor path in analyses).
    Extraction order: (a) the question text itself (corpus: managers usually name the
    program), (b) the girl's card, (c) the brain's history; if NONE has it, the assistant
    asks the manager ONE clarify («which program — surrogate, donor, or both?») BEFORE
    creating anything (extends item 3's required-minimum rule).
16. *Sweep & reminders (owner, 2026-07-17).* The question topic obeys the standard
    12h-idle sweep, but the clock counts FROM THE DOCTOR'S ANSWER; while a question is
    UNANSWERED the topic is NOT swept — it hangs in the topic list as its own reminder.
    NO reminder pings — the owner explicitly declined them (the hanging topic + unread
    badge suffice).
