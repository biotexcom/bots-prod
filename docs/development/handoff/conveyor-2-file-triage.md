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
- [ ] Execute · commit `<hash>`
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
  The f8c Post-work seeds ф9 and moves the f9 QUESTIONS block below into that seed.

## SCOPE of next step (Execute)
Invoke `dev-execute`: implement the plan's 14 tasks IN ORDER (task graph in the
plan; [P] marks true independence), TDD per task, commit per task with the
plan's pathspecs. Brain tasks T11/T12 invoke `dev-ai-brain` BEFORE editing;
T13 runs the probe belt; T14 is the knowledge-sync + full-suite gate. The
plan's Interfaces blocks are the source of truth for names/signatures — do not
re-derive them.

## GOTCHAS (standing traps + f8a Post-work outcomes + PLAN-session findings)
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
- **PARALLEL-SESSION COMMIT SWEEP risk STILL STANDING:** commit WITH the pathspec,
  stage and commit in SEPARATE Bash calls (selfverify hook). Foreign dirty files in
  the tree right now: `docs/development/plans/2026-07-10-dry-4-research-brief.md`,
  `docs/development/process-observations.md`, `docs/development/skill-scoreboard.md`,
  untracked `docs/development/retro-reports/` — NEVER stage them.
- **The belt is gitignored** (`others/acceptance/conveyor-2/observer/` — PLAYBOOK.md
  carries the revised probe oracles); reviewer worktrees must be REMOVED before
  repo-wide rglob drift-locks run (proven again this Post-work: 3 phantom failures).
- Standing invariants: `_pending_or_drop` re-resolve UNDER the topic lock;
  RelayExecutor resumability via `relay.event_id`; `expire_pending_for_topic` in BOTH
  sweeps; the `_classify_reply` `verdict` fallback (mutation-pinned);
  `TurnOutcome.FAILED` keeps the batch queued (equivalent-mutant note: FAILED
  short-circuits in `_worker` before `commits_batch` is consulted).

## NOT DONE / residual (mandatory)
- Plan session wrote NO code — every f8b behaviour change is still pending
  Execute; the plan's RED probes prove current behaviour, not new.
- process-observations appended this session: 0 (honest zero — no rule/skill
  defect surfaced; the stale design claim C1 is design content, handled in the
  plan's Clarify log).
- **LIVE acceptance of f7+f8a (incl. the delete-at-press revision) on the real
  Telegram dev bot still OWED, owner-run** — the aiogram press/keyboard glue over a
  real group is pytest-proven, not group-live-proven. Restart the dev bot AFTER any
  merge (METHOD trap 1).
- **Voice transcription never exercised against a real Telegram voice file** (unit +
  fixture proven only) — unchanged, carried.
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


## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-18-conveyor-2-file-triage-plan.md` task-by-task
(14 tasks, TDD, commit per task).

## OUT of scope
- f8c `conveyor-2-lab-parity` (design rows 24–31) — queued, seeded at its Post-work.
- f9 (the QUESTIONS block above is RECORD-KEEPING ONLY — it moves to the f9 seed at
  f8c Post-work).
- Conveyor-3 treatment execution; the manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.
