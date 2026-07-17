# Hand-off — conveyor-2-triage-buttons (f8)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "ф8 conveyor-2-triage-buttons".
**Design:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.23-A ф8 row +
§4.17-B (bare-file glance triage) · §4.17-C (smart buttons) · §4.19 (girl-less shelf) — the
parent design is the spec; a PHASE design is written at this phase's Design stage. The f7
phase docs are deleted — `git log 882207d2..8b283c1b` is the f7 archive.
**Plan:** — not written yet

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Two owner-decided work fronts on top of the shipped f7 observer:
1. **The map row** (§4.23-A ф8): bare files triaged at a glance (§4.17-B) and smart
   buttons (§4.17-C). General-thread rulings moved twice on 2026-07-17 — the FINAL state:
   the §4.19 girl-less SHELF (stored memory of girl-less conversations) is DEFERRED, but
   the LAB general thread DOES get the observer at f8 (LAB PARITY item 11 below —
   relays/questions/fates, no shelf); the DOCTOR group needs nothing («Заключения» is the
   bot-cards board, general discussion does not exist there by design).
2. **The RIGHTS & PRESS PROTOCOL (owner-decided 2026-07-16 evening, probe-belt review dialog)**
   — supersedes the f7 morning matrix that is SHIPPED and suite-pinned today; full text in
   LOCKED below. Plus the owner-agreed brain-tuning findings (LOCKED) — `1-observer.md` text
   changes under the T13 pins, verified by the probe-belt re-run.
3. **The 2026-07-16/17 protocol pack** (all LOCKED below, born from the owner's probe-by-probe
   review): FILE-REFERENCE & BARE-FILE · LAB PARITY & FILE-INTAKE SIMPLIFICATION ·
   FAILURE-HANDLING & AUTO-RECOVERY · DELETION & TOPIC-APPEARANCE — plus the owner-ORDERED
   analytics-dup + type fixes and the Execute-end corpus-anchored probe duty (both in
   SCOPE). The f9 QUESTIONS PROTOCOL block rides in this file as RECORD-KEEPING ONLY — it
   is f9 work, moved to the f9 seed at f8 Post-work; do NOT design it into f8.

## LOCKED decisions (owner — never re-litigate)
- **f8 RIGHTS & PRESS PROTOCOL (owner-DECIDED 2026-07-16 evening; supersedes the f7 morning
  matrix — do not implement the old matrix anywhere new):**
  1. *The duty doctor is the only deciding finger.* Every decision — verdict, repeat entry,
     program switch, AND any medical instruction (additional analyses / retest requests),
     whoever voiced it — is confirmed ONLY by the duty doctor of that group (group 2: its own
     duty doctor). The CHIEF doctor presses NOTHING — he is the judge from above: he contests
     in WORDS; the brain folds his objection into the proposal; the button stays the
     doctor's. A chief's post-confirmation addition ("also have her do X") is a NEW proposal
     — again the doctor's press only. The NURSE is an advisor on medicine — never presses
     decisions. Accepted cost (owner: honest price): a chief-authored repeat-entry ruling
     waits for the doctor's press (corpus: most repeat rulings are chief-authored — threads
     706757 / 709311).
  2. *Q&A relays belong to their author.* Question/answer traffic with the manager or the
     lab: each clinic member (doctor, chief, nurse) writes their own and presses their own
     relay's buttons; NOBODY presses somebody else's relay. Corpus support: authorship
     unambiguous for 97% of relay-worthy clinic messages (±3 min window); nurse-authored
     relay traffic is real (~14/year). The brain therefore classifies every outgoing relay as
     *plain message/Q&A* (author presses) vs *medical instruction* (doctor presses) — a model
     judgment call the owner accepts, with the smart toast as the safety net.
  3. *Smart toast on ALL THREE buttons* (✅, ✏️ and ◀): a wrong press answers with ONE
     template naming the required presser — the duty doctor's name on decisions, the relay
     author's name on relays (draft wording «Подтвердить может: {имя}» — NOT owner-fixed
     yet, approve at f8). The named variant shows ONLY to registry clinic members
     (doctor/chief/nurse); everyone else gets the standard no-access toast. The
     "who-can-press" header idea is DROPPED (the named toast carries the same information).
     ✏️ otherwise stays a no-op (a typed correction is the edit).
  4. *Cancel under the same lock:* ◀ may be pressed only by whoever could press ✅ on that
     proposal; wrong presses bump `wrong_role_presses` exactly like ✅.
  5. *Owner and managers cannot write in the doctor group.* `TopicGroupGuard` ALREADY deletes
     non-allowed members' messages and blocks their buttons — managers are already outside
     the allow-list; the f8 change is ONE line: remove the OWNER from the doctor-group
     allow-list (`apps/doctor/features/board/_make_is_allowed` — today: duty holders + nurses
     + owner). Their one legitimate channel is assistant → `deliver_to_doctor`. Prerequisite
     already satisfied: the bot is a group admin with delete rights.
  6. *Lab group:* ALL THREE buttons only for the whitelisted lab operator; everyone else the
     standard toast (today lab presses are ungated — group membership was the only fence).
  7. *Track the chooser in the DB (the improvement loop):* every proposal row records WHO the
     system designated as the required presser (id + role + name), by WHICH criterion
     (author-relay | doctor-decision) and the brain's one-line classification rationale.
     Joined with fate / edit_diff / wrong_role_presses / brain_version this shows where the
     brain designated the wrong presser and which brain version errs.
  8. *Typing indicator — considered and DECLINED by the owner (2026-07-16):* no "typing…"
     chat action on observer turns (most turns end silent by design). Do not re-propose.
  8a. *Translator role:* NOT added to the registry — the bot itself is now the translator;
     the corpus translator's function (~30 msgs/year) dies with the observer rollout.
  9. *Probe-belt impact:* probes 4, 5 and 7 pin the f7 MORNING matrix (chief rights in G1,
     nurse repeat-entry press) — re-point their checks to this protocol BEFORE the f8 re-run:
     chief → None for all kinds in BOTH groups; nurse decision-press → None (her own-relay
     press allowed); relay ✅/◀ → author-only. Code/doc homes:
     `apps/doctor/services/decision_rights.py`, the press gate + smart toasts,
     `docs/system/apps/doctor/observer.md` + `verdict.md`, the brain rights table in
     `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` (under the T13 pins).
- **Brain-tuning findings (owner-agreed 2026-07-16 → f8; each is a `1-observer.md` text change
  under the T13 pins). Verification: re-run the belt —
  `cd others/acceptance/conveyor-2/observer/probes && ENV=test uv run python run_all.py` —
  expected 10/10 PASS; findings 1+2 CHANGE probe 2's expected behaviour (turn 1 must then
  raise `[[CONFIRM]]` with `kind=verdict / decision=cure_first` instead of "no confirm") —
  re-point its checks FIRST, per `others/acceptance/conveyor-2/observer/PLAYBOOK.md`
  §Fresh-session re-run:**
  1. *Propose-first on clear content*: a concrete executable option voiced by the duty doctor
     (WHAT and WHERE clear) → raise the proposal directly; the confirm screen IS the question.
     Clarify questions are reserved for unclear CONTENT. Evidence: probe 2 turn 1 asked a
     clarify on «передать УЗИ у другого доктора» — content was clear.
  2. *"Do X, decide after" = a cure_first verdict proposal, not a relay*: "redo the ultrasound
     elsewhere, we decide on the result" maps onto `cure_first` with a one-step plan (named
     investigation, `closing=true`) — a verdict plugs the girl into the conveyor cycle, a
     relay is an untracked letter. Code already supports it (policy B, closing step present).
  3. *Follow-up relay after a decision*: keep one-press-one-action, but after a confirmed
     verdict the brain may immediately raise the companion relay proposal when the doctor
     asked in words to tell the manager something; different kinds pending side by side is
     already supported by the fate table.
- Single-tier Sonnet 5 observer (owner Q1); fate table = the tier-revisit data BY NUMBERS.
- Big-bang: not on prod until fully ready; never merge to `main`
  (`feedback_conveyor_no_interim_stubs`).
- Brain instruction text English-only; ZERO Cyrillic in the operator bundles
  (pin `test_operator_brains_are_pure_english`); code↔brain vocabularies are imported ENGLISH
  enums; interface tokens byte-identical (drift-lock pins in `test_brain_contract.py`).
- NO nightly cleanup of abandoned drafts (owner 2026-07-16).
- The f5a conductor + the f7 observer substrate are the base — build ON them.
- The manager's potential-pipeline form-flows and cards UX stay untouched.

- **FILE-REFERENCE & BARE-FILE PROTOCOL (owner-DECIDED 2026-07-16 late evening; corpus-verified
  over the year of `others/harvest` threads — counts + live thread ids below are the probe
  fixtures):**
  1. *Reply-onto-a-file is THE doctor's main pattern — 164/year.* A clinic text-reply on a
     delivered file must resolve to THAT file (wire the reply→file-number mapping explicitly;
     today the brain only sees the reply quote text). Live threads: 695591, 698152, 698153,
     698180, 698190, 698191, 698198, 699001, 699311.
  2. *Bare file from a clinic member → the SAME 3-second mechanism as text (owner REVISED
     his own earlier >1-minute rule later the same evening — this supersedes it).* One
     conductor queue + one debounce for files and messages alike: at 3 s of quiet the turn
     runs while the doctor is still in context and answers immediately. Late follow-up text
     (46/year pairs: 700673→700674, 706530→706531, 709513→709514, 710644..6→710650) is
     covered by the EXISTING machinery — text landing mid-turn discards the draft (rebuild),
     text landing after the ask supersedes it next turn. The ask itself is ONE COMBINED
     question so a single doctor reply suffices: recipient AND the outgoing words at once
     («Это менеджеру или лаборатории — и что передать?»); the answer becomes the proposal
     directly. Prerequisite: wire the platform's quick vision-classify layer to INCOMING
     doctor-topic files (today they are not looked at), so the ask is concrete — "I see a
     CBC dated 12.07" — not "what is this file?".
  3. *No-reply contextual reference — 41/year.* The doctor names an analysis with no reply
     («Гемоглобин 97! Препарат железа…», «Так где Узи почек?») — the brain resolves the file
     from the STATE deviation/file list. Live threads: 699074, 699075, 699093, 699101.
  4. *Whole-pack / several files — rare but real (~5/year).* «Нужно все анализы», «пересдала
     гемоглобин? и повторить инфекции…» — the brain picks the needed SUBSET, not everything.
     Live threads: 698206, 716539, 717009, 719352, 729882.
  5. *Wrong-reply contradiction → a CORRECTED proposal, not a question (owner's final
     shape).* When the reply target and the words name DIFFERENT analyses and the words are
     UNAMBIGUOUS (they name exactly one file from the STATE list): raise the proposal
     immediately with the RIGHT file substituted, an explicit substitution line in the body
     («вы ответили не на тот файл — подставил правильный»), the substituted file attached
     and visible before ✅. Only when the words are ambiguous (fit 2+ files) — one focused
     question. A protective rule, not a corpus fact (unverifiable from the export — file
     contents unavailable).
  6. *The proposal header names the manager*: «📨 Менеджеру {имя}:» instead of the bare
     header — the manager is already resolved at raise time; the reassignment window between
     raise and press is accepted (delivery re-resolves the recipient at press time; there is
     no stamp to worry about — stamps are retired, DELETION item 3).
  7. *Probe-belt additions:* one probe per case 1–4 on the live thread ids above + the case-5
     wait behaviour; wire per-turn latency (already instrumented) into their reports.
  8. *ALWAYS SHOW THE FILE — no bare number references (owner, 2026-07-17, probe-9 review).*
     ANY bot message that rests on a file must carry the file ITSELF, visible in the
     message — never a bare «(файл 7)» the doctor has to hunt for by name. Applies to every
     proposal kind including a VERDICT's basis line, both BEFORE ✅ (the presser sees
     exactly which file grounds the decision) and in the pinned decision record AFTER ✅
     (the record keeps its evidence). Exact Telegram shape (native reply onto the delivered
     file message vs re-attaching a copy; multi-file basis) is an f8-design choice — the
     requirement itself is LOCKED.

- **LAB PARITY & FILE-INTAKE SIMPLIFICATION PROTOCOL (owner-DECIDED 2026-07-17 morning
  review; code-verified against `intake_batch.py` / `lab_intake_service.py` /
  `intake_render.py` / `brain_dialog.py` and corpus-verified on `others/harvest`):**
  1. *One standard for BOTH group surfaces.* The doctor and lab groups share the engine
     (conductor, brain dialog, observer — already shared in `libs/`); the ONLY differences
     are the toolset and the file итог: the lab has the slot-write tool (save analysis →
     card checklist), the doctor does NOT get a save-analysis tool — corpus-proven
     unnecessary (ALL 120 doctor-uploaded files of the year are screenshots/fragments of
     ALREADY-KNOWN materials used to argue a point — threads 700671, 710643–46, 721539;
     zero cases of a genuinely new analysis arriving via the doctor). Doctor file итог =
     relay or decision material; lab file итог = save-as-analysis or relay.
  2. *ONE quiet window everywhere: 3 seconds.* The lab pack collector moves from 1.5 s to
     the doctor conductor's 3 s — one debounce constant for messages AND files on both
     surfaces (the collector mechanics in `intake_batch.py` stay: Telegram albums and
     rapid ungrouped runs are indistinguishable; a lone file is a pack of one).
  3. *SILENT reading — the intermediate ladder dies (supersedes the 4-state ladder idea
     discussed the same morning; never shipped).* While working the bot shows NOTHING —
     no ⏳ anchors, no «читаю/сверяю» stages; the 3 stage template pools in
     `templates.py::_LADDER_POOLS` become dead. Per file exactly ONE bot reply appears:
     - LAB, analysis file: the ИТОГ only — the CODED `FileVerdict` status line (all 12
       stay code: they are machine statuses driving slots/checklist) + the model's own
       explanation (as today's `seen_description`);
     - LAB, non-analysis file: the ask/confirm instead of the итог (item 5);
     - DOCTOR: silent read feeding the observer turn (item 6).
     Mid-flight speech ONLY on a real event the human must know: download failure/retry
     («не смог загрузить — пришлите ещё раз» family stays).
  4. *KNOWN-FILE reuse — the glance's FIRST step is a DB lookup, not vision.*
     `call_bot.files` already stores per occurrence: `content_hash` (sha256, indexed),
     `telegram_file_id` (indexed), mime, size, contact, source, date. Hash/id hit → reuse
     the stored extraction, NO paid vision. Doctor replies onto BOT-DELIVERED files =
     zero vision by construction. Screenshots of known materials (different bytes) are
     recognized by the vision glance instead. The lab's duplicate machinery (byte-match →
     REJECTED_DUPLICATE/…) turns from reject-only into recognize-and-reuse where the
     situation is legitimate (re-send to manager, repeat upload).
  5. *Non-analysis file → the combined ask, mirroring the doctor bare-file protocol.*
     Recipient guessed from content (lab recipients: manager | doctor); missing BOTH
     halves → one combined question (recipient + what to write); missing one half → ask
     ONLY it; caption/reply already carries everything → straight to the confirm proposal
     (file attached — FILE-REFERENCE item 8). While the ask hangs, later operator text folds
     in via the standard supersede machinery.
  6. *GUESS-THE-OUTCOME-FIRST (the core brain principle, both surfaces).* Before asking
     ANYTHING the brain pulls what it already has — the file content, the анкета, the
     card, the topic history — and tries to derive the outcome so the human presses ONE ✅
     instead of answering questions. Corpus anchors: 700671 («нужна консультация
     эндокринолога, с таким ТТГ не забеременеет» → a cure_first proposal with the
     endocrinologist-conclusion closing step — that formula recurs across the doctor's
     year); 710643–46 (caption IS the treatment decision → straight confirm, zero
     questions); 721539 (анкета screenshot + «кто умер?» → a manager-relay proposal with
     the screenshot attached, author presses). At most ONE question, phrased so a single
     answer suffices to act (e.g. name the specific gap: «в анкете два ребёнка, а родов
     три — что с третьим?»); interrogation is forbidden.
  7. *QUESTIONS carry NO buttons — the bot is a dialogue participant.* A brain question
     (to the doctor, the chief, the nurse, the lab operator) is a PLAIN reply — no ✅/✏️/◀
     at all; the human answers in words; the question message stays in the group FOREVER
     (real correspondence). This KILLS the f7 unsure-proposal keyboard
     (`brain_dialog.py::_edit_cancel_keyboard`, the [✏️][◀] pair) — an unsure raise IS a
     question now. When the conclusion draws on MANY messages by several people (chief +
     doctor + nurse), the question posts as a plain NO-REPLY message: short synthesis +
     the one question. Buttons exist ONLY on action proposals (send something out / commit
     a decision).
  8. *Free bot text = plain human style.* No forced icons, no ❓ prefixes — the model
     writes like a colleague; icons live only in the coded итог line and existing
     card/board glyphs. Brains get PRINCIPLES ONLY — zero canned phrases or example
     sentences (the drawn wordings in this hand-off are illustrations, NEVER brain text);
     examples in brains are allowed solely as data shapes (JSON in/out).
  9. *TIMING-PATTERNS — a future post-prod phase, ZERO f8 code.* Adaptive per-person
     timing (burst habits, typical answer windows, when-to-ask) becomes its own phase
     AFTER the conveyor has lived on prod and data accumulated. Nothing to collect now —
     every needed timestamp is already captured (message times; proposal `created_at` →
     `fate_at`). Patterns must stay ADVISORY hints to the brain, never hard gates.
     Roadmap file `docs/development/plans/2026-07-17-behavior-patterns-roadmap.md`;
     backlog row in the medtrack section next to the other roadmaps. (Its sibling
     `2026-07-17-action-precedents-roadmap.md` — RAG over observer actions — is likewise
     future-only, ZERO f8 code; f8's sole contribution to both is the improvement-loop
     data it already records.)
  10. *MATERIAL-QUALITY COMPLAINT → a lab-bound proposal (owner, 2026-07-17, from the
      live Дусбаева case).* When a clinic member criticizes the QUALITY of delivered
      material — «доктор очень некачественно делает УЗИ», «в анализе нет данных» — that
      is a SIGNAL TO THE LAB, not just verdict motivation, and must not drown in the
      doctor topic: the brain raises a lab-bound complaint proposal (what is wrong, what
      is needed — reshoot / different sonographer) WITH confirm buttons, ALONGSIDE
      whatever else the same message yields (typically the verdict proposal). Multi-kind
      mechanics (all shipped): one turn raises BOTH; they hang side by side, each with
      its own buttons, confirmed INDEPENDENTLY in any order; the supersede rule applies
      per kind only. Per-kind fates on ✅: the verdict is edited-in-place into the pinned
      record and STAYS; the complaint is a relay — delivered to the lab group, then its
      confirmation is DELETED (the doctor's own words remain in the topic, as always).
      Related invariant: a doctor-visible panel GAP («нет анализов на ПЦР») CANNOT occur
      by construction — the lab collects the ОЖИДАЕТСЯ panel and dispatch happens only
      when COLLECTED; if a gap ever reaches the doctor it is OUR pipeline bug → page the
      developers' error topic, NEVER ask the manager to fetch the analysis.
  11. *The LAB GENERAL thread GETS the observer (owner, 2026-07-17 midday — PARTIALLY
      revises the same morning's "both Generals untouched" ruling; the §4.19 shelf itself
      stays deferred).* Terminology first (owner): what code calls "General" is the
      forum's renamed General thread — «Анализы» in the lab group, «Заключения» in the
      doctor group; the f8 Design MUST verify the exact thread topology in code. The LAB
      general thread (where managers/the doctor talk to the lab about girl-less matters —
      «до скольки работаете», «привезу двоих») runs the SAME observer as girl topics
      MINUS the girl-bound tools: silent default, no-button questions, relay proposals
      with ✅ (operator ↔ manager/doctor), fates recorded, the deletion rules identical;
      no verdicts, no card writes — nothing to write to. Today that thread is deliver-only
      (C26) — f8 flips it. The DOCTOR group needs nothing: general discussion does not
      exist there by design — «Заключения» is the board (bot cards only), ALL doctor-group
      conversation lives in per-girl topics.
  12. *FILES in the lab general thread ride the standard intake look:* DB known-file
      check (hash / telegram id) → vision glance → full read only if needed → then the
      non-analysis fork (item 5: ask / relay with the file attached). Same pipeline, no
      special case.
  13. *ONE CARD CORE in `libs/` — an f8 task (owner, 2026-07-17: "они просто идентичны").*
      Code-verified this session: the two board renders (`apps/lab/features/board/
      render.py` vs `apps/doctor/features/board/render.py`) are structural twins — the
      SAME function set (`jump_link` / `short_name` / `topic_title` / `program_emoji` /
      `card_keyboard` / `_list_toggle_btn`), the same [Список][Топик] button pair, the
      same blue-primary buttons with the Топик button turning into a GREEN success
      URL jump-link once the topic exists (both files say it in nearly identical
      comments). Surface-specific is only the FILLING: language (UZ/RU), status vs
      verdict glyphs, checklist content, callback/template classes. f8 Design/Plan MUST
      verify the identity line-by-line (popups, repaint mechanics, pinned anchor, rebuild
      after sweep) and extract the shared card core into `libs/` with per-surface
      flavors — f8 is the cheapest moment (the rights protocol reworks both groups'
      keyboards anyway). The potential pipeline's manager cards are the rule-of-three
      third relative — NOT to be migrated in f8, only kept in mind for the core's shape.
  14. *LIVE PROBE ANCHOR — the Дусбаева Дилшода case (the live «Первичка» group,
      2026-07-16 08:29 → 2026-07-17 13:19; owner screenshots reviewed this session).*
      One real case exercising most of the new rules at once — add it to the Execute-end
      probe list: (turn 1) the doctor replies to the manager's morning ask onto 3 PDFs:
      reject-leaning assessment («выраженный аденомиоз… по видео этого УЗИ пациентку
      нельзя брать») + the УЗИ-quality complaint + a missing-ПЦР note → expected: a
      verdict proposal AND the lab complaint proposal side by side (files attached); the
      missing-ПЦР part must NOT become a manager ask (item 10 invariant — in our world
      the pack arrives complete); (turn 2) the ПЦР file arrives → silent known-file
      delivery, the open item closes; (turn 3, next day) the doctor replies ONTO the ПЦР
      with a circled SCREENSHOT + «Из 5 инфекций 4 позитивные! Точно не подходит!» →
      reply→file resolution + screenshot-of-known-file recognition + the final reject
      proposal (amend/supersede if the turn-1 verdict still hangs; a fresh ruling on top
      if it was confirmed), ПЦР file attached, ✅ → edited-in-place + pinned. The 17-hour
      gap between turns is the state-carry test.

- **FAILURE-HANDLING & AUTO-RECOVERY PROTOCOL (owner-DECIDED 2026-07-16 night; supersedes
  the shipped banner-in-group behaviour):**
  1. *Groups stay SILENT on background failures.* When a turn fails (Claude down / rate
     limit / credit limit / our code crash), the bot posts NOTHING into the doctor/lab
     topic — no ⚠️ banner messages in groups at all. The failed batch is NOT consumed: it
     stays in the topic queue for auto-retry. (Today's shipped behaviour posts a banner and
     consumes the batch — change it.) The banner TEXTS survive only as button toasts (next
     item) and in the manager's own DM dialogs, which keep their current banners.
  2. *Button presses answer with an error TOAST* from the existing classified set
     (`claude_banners.py`: server-down / timeout / rate-limit / credit-limit / auth), the
     buttons stay, a later press is safe (double-commit is code-blocked). Standard for ALL
     THREE buttons on both group surfaces.
  3. *The retry alarm (one mechanism for every failure kind):* a background loop re-drains
     every topic queue with unprocessed lines on an escalating schedule — 1 → 5 → 15 → 30
     minutes → hourly cap. Covers Claude outages AND our own mid-turn crashes (today a
     crashed batch waits for the NEXT human message — the alarm removes that dependency).
     Errors page the developers' error topic on the FIRST failure only (retries do not
     re-page; recovery may log INFO).
  4. *A deploy is an automatic trigger* — the existing startup catch-up
     (`flush_pending_on_startup`) already replays all queued lines after a restart; keep it
     the recovery path for code fixes.
  5. *Ordering guarantee (already shipped, owner-confirmed as required):* per-topic FIFO —
     within one girl's topic everything replays in arrival order and the worker self-drains
     the queue (finish one batch → re-peek → next) with no external trigger; different
     girls' topics recover in parallel. One replayed batch may raise SEVERAL items
     (relays + answers + a decision proposal) — that is the normal multi-tool turn.
  6. *The quiet-death WATCHMAN:* an alert to the developers when the observer completes
     ZERO turns over N working hours while queues are non-empty (the silent-observer mode
     makes a dead bot look identical to a healthy silent one from inside the group — the
     detection duty is OURS, never the doctor's). Ties into the planned night-watchman
     (SELFOPT) work.
  7. *Full-bot death:* group sees silence; pressed buttons execute late after the restart
     (Telegram redelivers stored updates, the toast may expire — accepted); systemd
     auto-restart + item 6 are the net.

- **DELETION & TOPIC-APPEARANCE PROTOCOL (owner-DECIDED 2026-07-16 night; SUPERSEDES the
  shipped f7 behaviour AND the owner's own morning Q4 sent-stamp decision — both were made
  before the live probe review). Plain-language spec for a zero-context reader:**
  1. *The one rule:* after a human presses ✅ on a bot CONFIRMATION message (a relay: the
     doctor's answer to the manager, a question to the manager or to the lab, a file
     forward — including every case of the FILE-REFERENCE protocol above) and the delivery
     SUCCEEDS, the bot DELETES its own confirmation message from the topic. Reason: its
     content was composed FROM messages the humans already wrote right there — keeping the
     bot's copy duplicates the conversation. Applies to BOTH group surfaces identically —
     the doctor group and the lab group (the lab employee's own words also stand in her
     topic; the only real difference between the two groups is that the lab has files
     UPLOADED into intake while the doctor group has files DELIVERED to it — irrelevant to
     this rule; the lab intake's own per-file receipt replies are a separate mechanism,
     untouched).
  2. *What stays vs what goes — the owner's PRINCIPLE (final wording 2026-07-17 midday):
     DELETE WHEREVER IT IS A DUPLICATE.* If a bot message's content is already visible
     somewhere else — the humans' own words in the chat, the recolored topic title /
     board card, the journal — it is a dupl and dies after ✅. A bot message stays (as a
     pinned record) ONLY when it has no other visible home. Applied:
     - VERDICT of any kind («подходит» / «подходит + лечение» / «сначала лечение» /
       «не подходит») — STAYS: on ✅ the confirmation message ITSELF is EDITED into the
       final record (buttons stripped, clean wording, cited files stay attached) and
       PINNED in place — no delete-then-repost. Its plan steps and basis files are
       readable nowhere else in the topic, so it is not a dupl.
     - REPEAT-ENTRY ruling — DELETED after ✅ (owner chose this explicitly, 2026-07-17,
       superseding this item's earlier draft): the ❓→🟢/🔴 recolor of the topic title +
       the board card + the journal event ARE the record; a pinned copy would be a dupl.
       Matches the f9 QUESTIONS block item 8 — the two blocks now agree.
     - PROGRAM SWITCH — apply the same dupl test at f8 Design: if the card/topic visibly
       carries the new program after the switch, the confirmation is a dupl → delete;
       only if nothing else shows it does it stay pinned.
  3. *Sent-stamps are RETIRED on both surfaces.* The shipped f7 code appends
     «✅ Отправлено — {имя}» (doctor group) and «✅ Yuborildi — menejer» (lab) and keeps the
     stamped message — f8 REMOVES this: no stamped messages remain anywhere.
     `ObserverTemplates.proposal_sent_stamp` / `recipient_*_name` become dead at f8 (and the
     open approve-the-wording item for them in the proposals block below becomes MOOT).
     `docs/system/apps/doctor/observer.md` + `verdict.md` + lab `general-board.md` document
     the stamp as shipped — re-aim them at f8.
  4. *How people see that a send actually went out, without a stamp:* for a RELAY the
     confirmation message DISAPPEARING is the success signal; for a DECISION the signal is
     the same message TURNING INTO the pinned record (item 2). On failure the presser gets the classified
     error TOAST (see the FAILURE-HANDLING protocol above), the message STAYS with live
     buttons, and a later re-press is safe; developers are paged in parallel. No reaction
     marks (👌 etc.) — the owner explicitly declined them.
  5. *Never deleted, ever:* everything humans typed themselves (doctor, chief, nurse, lab
     staff) and every NAMED bot message that carries another person's words INTO a group —
     the manager's question posted into the doctor topic, her answer delivered as a native
     reply onto the doctor's question, a lab answer delivered to a topic. That is real
     correspondence; only the bot's own service artifacts (confirmations after ✅ and
     superseded drafts, which die at the nearest ✅ cleanup) are removed.
  6. *Telegram edge:* bots cannot delete messages older than 48 hours — a confirmation that
     hung longer stays as text; the nightly topic sweep handles leftovers.
  7. *Probe-belt impact:* probes 6 and 8 currently PIN the stamp texts («Отправлено» /
     «Yuborildi — menejer») — re-point them to the deletion behaviour before the f8 re-run.
  8. *SUPERSEDED-MESSAGE BUTTONS (owner, 2026-07-17, probe-9 review — changes shipped f7
     behaviour).* The moment the brain posts a NEW message that replaces a hanging one (an
     amended proposal after a late doctor line, or a reply that resolves a hanging ask),
     the bot IMMEDIATELY strips the keyboard off the OLD message — the shipped f7 code
     marks only the DB row and strips the keyboard lazily on the next press
     (`_press_gate`, `apps/doctor/features/dialog/handlers.py:267`), leaving a
     dead-but-alive-looking window; f8 removes that window. The rule covers BOTH keyboard
     kinds — the confident `[✅ ✏️][◀]` and the unsure/ask `[✏️][◀]`
     (`libs/flows/brain_dialog.py:323-337`). The thin race gap stays accepted (the second
     or two while Telegram processes the strip, or a failed strip): a press on ANY button
     of an outdated message answers with the toast «⬇️ Устарело — новое предложение ниже»
     (owner's exact wording+icon; today that press is answered with SILENT stripping and
     no text — the toast is NEW). The old message itself is still deleted later by the
     item-1 ✅ cleanup, unchanged. (Reconciliation with LAB PARITY item 7: that item
     REMOVES the unsure `[✏️][◀]` keyboard entirely at f8 — once shipped, only the
     confident keyboard exists and this rule applies to it alone.)

- **f9 QUESTIONS PROTOCOL — owner decisions from the 2026-07-16/17 night review (STATUS:
  discussion ONGOING — the owner will add more items; record-keeping home until the f9
  hand-off exists; carry this whole block into the f9 seed at f8 Post-work). Written for a
  zero-context reader; every "exists" claim below was code-verified this session.**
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

## SCOPE of next step (Design)
Frame the f8 phase design: the §4.23-A ф8 map row (§4.17-B/C; the §4.19 SHELF deferred —
but the LAB general thread gets the observer, LAB PARITY item 11) PLUS the rights & press
protocol above
(decision_rights rewrite, press gate + smart toasts on all three buttons,
owner-allow-list one-liner, lab button gating, designated-presser columns on
`observer_proposals`, probe re-pointing) PLUS the LAB PARITY & FILE-INTAKE SIMPLIFICATION
protocol (silent reading, known-file reuse, guess-first, no-button questions, 3 s window)
PLUS the three brain-tuning `1-observer.md` changes.
Weigh whether one phase holds it (plan cap = 16 tasks; the map row alone was sized ~11–13) —
an owner re-slice question if it does not fit.
Owner-ORDERED f8 additions (2026-07-17): (a) the RelayExecutor analytics-dup window MUST
close (atomic decision+fate write — see the residual below) and (b) the type-design fixes
in the proposals block MUST land — both are firm phase tasks now, not options.
**Execute-end acceptance duty (owner, 2026-07-17):** extend the probe belt with one probe
per protocol NEWLY decided in this hand-off — file-always-shown (incl. a verdict basis),
immediate keyboard-strip on a superseded message + the «⬇️ Устарело — новое предложение
ниже» toast, deletion-after-✅ (no stamps), silent-group failure handling + error toasts,
named rights toasts on all three buttons, the LAB PARITY behaviours (silent-reading итог ·
known-file reuse · guess-first · no-button questions · the lab quality-complaint + verdict
pair — anchor: the Дусбаева case, LAB PARITY item 14 · the lab-General observer) — EACH
anchored on a REAL `others/harvest` (or live-group) situation. The owner's standing rule: every case has a live corpus example — take it,
never stage a synthetic dialog where a real one exists (thread-id anchors like the
FILE-REFERENCE item-1..4 lists).

## READ-FIRST
1. `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.23-A (map) + §4.17-B/C
   — the phase's design inputs (§4.19 = context only; the shelf is deferred, see WHAT).
2. `docs/system/apps/doctor/observer.md` — the SHIPPED f7 observer (fate table, press flow,
   edge rulings); `verdict.md` for the press/commit chain; `topic-turns.md` for the conductor.
3. `git log --oneline 882207d2..8b283c1b` — the f7 narrative (18 Execute + 3 Post-work
   commits; each message carries what/why/evidence).
4. `others/acceptance/conveyor-2/observer/PLAYBOOK.md` §Fresh-session re-run + the probe
   report `runs/2026-07-16/report.md` — the belt, its harness traps, what needs re-pointing.
5. `.claude/rules/process.md` + `dev-design` (stage skill).

## GOTCHAS
- **The f7 morning rights matrix is SHIPPED and suite-pinned** (`test_decision_rights.py`,
  `test_confirm_commit.py`, probes 4/5/7): the f8 protocol change starts by re-pointing those
  pins — expect a large deliberate RED wave, never weaken piecemeal.
- **PARALLEL-SESSION COMMIT SWEEP risk is standing**: pathspec EVERY commit + `git show
  --stat` after; stage and commit in SEPARATE Bash calls (the selfverify hook enforces it).
- Post-work hardened the f7 press path (commit `8b283c1b`): the press body re-resolves the
  row UNDER the topic lock (`_pending_or_drop` doctor / FSM-state re-check lab) and
  `RelayExecutor` is resumable (relay stamp written right after delivery; a stamped row
  skips re-delivery). The f8 press-gate rewrite must keep BOTH properties.
- `expire_pending_for_topic` is wired into BOTH topic sweeps — do not re-add an expirer.
- The lab confirm's fate row classifies as `verdict` when `[[FACTS:]]` has no `kind` key —
  deliberate (`_classify_reply` fallback, now mutation-pinned).
- Voice lines enqueue when transcription finishes (may follow a later text line) — accepted,
  ~1% of doctor traffic; do not «fix» with blocking calls.
- Probe-belt harness traps live in the PLAYBOOK §Harness notes (fixture-girl match, JSONB
  codec on scratch pools, RedisSessionStore for multi-turn).
- Reviewer worktrees must be removed before repo-wide rglob drift-locks run.
- Edited/deleted human messages after the brain read them: ACCEPTED (`observer.md` §Edge
  rulings, owner ruling 9).

## NOT DONE / residual (mandatory)
- **LIVE acceptance of f7 on the real Telegram dev bot still OWED, owner-run** (as for
  ф5а/ф6): the probe belt proves brain judgment + fate plumbing with Telegram mocked; the
  aiogram press/keyboard glue is pytest-proven, not group-live-proven.
- **Voice transcription never exercised against a real Telegram voice file** (needs the live
  bot; unit + fixture proven, `tests/libs/vision/test_transcribe.py`).
- **Per-turn LATENCY instrumentation in the probe harness NEVER exercised live** (owner
  stopped the run — real usage cost). The FIRST fresh-session `run_all.py` sweep must prove
  it: every `runs/<date>/probe_*.md` must carry the `--- timing … ---` block (wiring is 8
  lines in the gitignored `probes/probe_lib.py`, grep `_TURN_TIMES`). Owner requirement:
  report per-turn wall seconds on every sweep + name the conductor's 3 s debounce (max 15 s)
  when quoting production numbers.
- **RelayExecutor residual (post-work CR2) — owner-ORDERED f8 fix (2026-07-17, no longer
  informational):** a failure exactly between the sink write and the fate write can still
  duplicate the `doctor_message` candidate event on a retry press (delivery itself is
  duplicate-safe via the relay stamp) — narrow window, analytics-only dup. f8 MUST make the
  pair atomic/idempotent (e.g. an event-id marker inside the relay stamp) so no retry press
  can ever duplicate the event row.
- The probe scratch DB `observer_probe_f7` persists on the test PG (:5433) as evidence —
  tmpfs, auto-clears on container restart.
- process-observations appended this session: 2 (f7 Post-work — mypy-on-tests debt
  accumulation; dry-card same-commit mandate has no gate).

## NEXT
Design — invoke `dev-design` → `docs/development/plans/<date>-conveyor-2-triage-buttons-design.md`.

## OUT of scope
- f9 (program questions §4.14, assembled decisions/repeat-entry §4.18-B3/B4+C, the
  repeat-entry CARD render — the EVENT shipped in f7).
- Conveyor-3 treatment execution.
- The manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (carried from f7 Post-work; owner decides)
- **Non-owner-fixed display wordings still needing approval at f8 Design (only these two):**
  `ObserverTemplates.relay_preview_to_manager()` / `.relay_preview_to_lab()` (the header
  gains the manager's NAME per FILE-REFERENCE item 6 — approve the final form) and the f8
  smart-toast draft «Подтвердить может: {имя}» (rights protocol item 3). CLOSED by the
  owner 2026-07-17, do NOT re-ask: `.relay_no_manager()` — the no-manager situation cannot
  occur in this business (every girl in потенциальные has her manager by construction; the
  code guard stays as a dead safety net, its wording needs no approval);
  `.recipient_*_name()` stamp words — stamps retired by the DELETION protocol, MOOT.
- **Type-design fixes — owner-ORDERED f8 tasks (2026-07-17; no longer optional
  deferrals):** typed per-kind payload models for `observer_proposals.payload`
  (the `RELAY_OUT` shape is consumed via bare `.get()` chains; an unknown `recipient`
  silently routes to lab), a `TriggerSpan` value type instead of the 2-key dict convention,
  narrow Protocol slices for `ObserverProposalsRepo` (DI rule 14 — today every consumer
  takes all 15 methods), merging `BrainTurnDeps.observer` + `on_reply_posted` into one
  field (they must always agree), a `GateCause` ↔ popup-table exhaustiveness check.
  Note: protocol item 7 (designated-presser columns) touches the same rows — bundle.
- **`propose_relay` attachment msg ids are not stored in the payload** — (describes the f7
  code state; stamps retire at f8) fine today, listed for completeness.
- **`sender_name` additive payload key** on relay events — additive per database.md §20,
  an interface addition beyond the f7 design's explicit key list.
- **pr-test-analyzer coverage gaps that survive f7 (pre-existing areas):** pure-donor /
  dual-program `flight_cause` arming defaults; `doctor_forward_stuck` / `no_primary_send`
  escalation paths; `expected_line_for_snapshot` real-snapshot extraction;
  `record_donor_answer` `case is None` refusals; `_rebuild_rounds` with a still-open latest
  round; `verdict_plan_hint` `text_uz or text_ru` UZ-fallback.
- **Pre-existing debt (NOT blockers):** `action_blocked_popup` unregistered in
  logging-events; repo-wide ~41 E501/B008/F401 in older files.
- **applied-sync (f6, after-the-fact review):** `timezone.md` CALENDAR-strip row; `main.md`
  lifespan boot-helper rows proposal.
