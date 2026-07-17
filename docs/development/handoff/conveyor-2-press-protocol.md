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
- [x] Execute · commits `b7a320b4..ed22e5be` (16 tasks T1–T16 + Amendment 2 `e0a0faee` + baseline `0931b828`)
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

## SCOPE of next step (Post-work)
Execute is DONE — all 16 tasks green, full suite `7087 passed / 1 xfailed`
(`ed22e5be`), belt 14/14 PASS with timing blocks. Post-work runs the code-quality
chain over the Execute diff (`dev-post-work`): `/lint` → `/test-quality` →
`/audit` + the pr-review-toolkit reviewer fan-out over `b7a320b4..ed22e5be`; fix
every finding; run the owner's LIVE-acceptance duties (below, owner-run); then
delete this hand-off + the plan + the backlog row and SEED the f8b hand-off
(`conveyor-2-file-triage`, design §3 rows 15–23) from the design table — carrying
the f9 QUESTIONS block forward. NO merge to `main` (owner big-bang).

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger (§1–§7, what ran + its
   proof) — then `dev-post-work` for the exact chain + seed rules.
2. The design (path above) §4.1–§4.6 (LOCKED protocol — the reviewer measures the
   diff against it) + §3 rows 15–23 (the f8b slice this Post-work SEEDS).
3. The Execute diff at source: `git show b7a320b4..ed22e5be --stat` — the press
   path (doctor + lab `handlers.py`, `decision_rights.py`, `relay_executor.py`,
   `board_service.py`), the conductor (`libs/flows/{observer_proposals,brain_dialog,topic_turns}.py`),
   `scheduled_jobs.py`, migration `conduit/009`.
4. `others/acceptance/conveyor-2/observer/PLAYBOOK.md` §Harness notes + the two
   f8a FINDINGS recorded there (probe-2 corpus-704287 clarify, belt-hygiene
   TRUNCATE + author-id wiring) — the belt is gitignored evidence, not committed.
5. `.claude/rules/process.md` + `dev-post-work`.

## GOTCHAS (Execute outcomes + standing traps for Post-work)
- **All 16 tasks SHIPPED as planned.** The RED wave (matrix pins, e2e press
  suites) was re-pointed in-task; the voice/press split landed as two resolvers
  (`resolve_voiced_actor` VOICED, `resolve_press_actor` FINGER — the shim
  `decision_actor_for` deleted at T4); `dialog_msg_ids` is bot-only (T6, before
  the deletion tasks); the lab General assert became a logged drop (T5); supersede
  strips via the hook seam (T10); the press gate resolves `pending_by_msg_id`
  first on BOTH surfaces (Amendment 1).
- **Plan Amendment 2 (`e0a0faee`) was needed mid-Execute** — the plan claimed
  ManagerAuthChecker is APP-scoped; it is REQUEST-scoped (`ManagerProvider.scope`),
  so T3's qa-relay presser opens a request scope (`board/__init__.py:96` pattern).
  Post-work reviewers: this is correct as shipped, not a defect.
- **Belt findings (PLAYBOOK carries the full record):** (1) REFUTED-then-FIXED —
  the first pass wrongly blessed the brain's clarify on corpus 704287; the owner
  refuted it (the step IS named → the conclusion must enter the record as a
  cure_first plan step the conveyor will later execute). Root cause: the f7
  «conditional is not final — ask» rule in `1-observer.md` beat the T15 cure_first
  paragraph. Brain rule split on named-vs-unnamed step + probe_02 back on the real
  704287 line (oracle cure_first + stepless-conditional canary) — 6/6 PASS live.
  (2) the persistent scratch DB leaked stale rows across probes sharing thread 42
  → `TRUNCATE` in `probe_pool`; the f8a `author_message_id` gate needed
  `ctx.speakers` + a request-scope-capable `fake_container`. (3) session-resume
  harness bug: the fixed `_TID` base made re-runs RESUME prior Claude sessions, so
  brain edits never reached the model — fixed with an epoch-seconds tid base;
  belt results from before that fix are not valid brain-edit evidence.
- **PARALLEL-SESSION COMMIT SWEEP risk STILL STANDING**: commit WITH the pathspec
  (not just stage), `git show --stat` after; stage and commit in SEPARATE Bash
  calls (selfverify hook). The parallel session's dirty file
  `docs/development/plans/2026-07-10-dry-4-research-brief.md` is STILL in the tree
  right now — never stage it.
- **The belt is gitignored** (`others/acceptance/conveyor-2/observer/`): the 14/14
  result + timing blocks are verification EVIDENCE, not committed code. Only the
  brain (`338b1154`) + brain-contract test are the tracked T15 deliverable.
- Reviewer worktrees must be removed before repo-wide rglob drift-locks run.
- The baseline chore `0931b828` regenerated the doctor dry-shard (pre-existing
  Jul-16 drift) — not part of the feature; a reviewer diffing the range will see it.
- Standing invariants the reviewer must confirm survived: `_pending_or_drop`
  re-resolve UNDER the topic lock; RelayExecutor resumability (now via the recorded
  `relay.event_id`, T14); `expire_pending_for_topic` in BOTH sweeps (not re-added);
  the `_classify_reply` `verdict` fallback (mutation-pinned).

## NOT DONE / residual (mandatory)
- **LIVE acceptance of f7+f8a on the real Telegram dev bot still OWED, owner-run** —
  the belt proves brain judgment + fate plumbing with Telegram MOCKED; the aiogram
  press/keyboard glue over a real group is pytest-proven (E2E press suites green),
  not group-live-proven. Restart the dev bot AFTER any merge (METHOD trap 1).
- **Voice transcription never exercised against a real Telegram voice file** (unit +
  fixture proven only) — unchanged, carried.
- **RESOLVED this session (evidence):** the per-turn LATENCY proof — belt 14/14 with
  `--- timing ---` blocks (model turns 2.7–16.2 s; production adds the conductor's
  3 s quiet-window debounce); the RelayExecutor analytics-dup window (T14 `6f98f0f3`,
  the idempotent `doctor_message` event + the potential-side existence guard).
- Full suite re-run FRESH at Execute end: `ENV=test uv run pytest tests/` →
  `7087 passed, 1 xfailed` (the 1 xfail is a pre-existing non-f8a pin).
- The probe scratch DB `observer_probe_f7` persists on the test PG (:5433) — tmpfs,
  clears on container restart; the belt `TRUNCATE`s it per probe now.
- process-observations appended this session: 0 (stated honestly — no rule/skill
  defect surfaced at Execute; every drift-lock and skill behaved as documented).

## NEXT
Post-work — invoke `dev-post-work` → run the code-quality chain + reviewer fan-out
over `b7a320b4..ed22e5be`, fix findings, run the owner LIVE-acceptance duties, then
DELETE this hand-off + the plan + the backlog row and SEED the f8b hand-off
(`conveyor-2-file-triage`, design §3 rows 15–23), carrying the f9 block forward.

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
- **applied-sync (f8a Execute T12, `1bbea41d`, after-the-fact review):** `timezone.md`
  gained the watchman working-hours row (its own keep-in-sync clause required the
  same-change edit — `working_hours_elapsed`, 09:00–21:00 Tashkent).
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
