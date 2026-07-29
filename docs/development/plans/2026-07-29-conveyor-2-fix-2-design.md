# conveyor-2-fix-2 — design

Input ledger: `others/acceptance/conveyor-2/conveyor-2-fix-2.md` (11 findings, owner live
run 2026-07-28/29, stand fix-6 merged `51453fb53`). Every finding carries owner-verbatim
rulings; this design turns them into architecture. Owner approved the look of the core
rework via live mocks in his own chat (thread message, file links) on 2026-07-29.

## 1. Problem

Context: the first live owner run after fix-6 exposed that the manager-facing surface
still talks like a machine: wall-of-text passport replies, a robot ❓ icon, a Cancel
button on the progress animation, three different unread-badge rules, a correspondence
model split into two invisible kinds (tracked «question» vs untracked «message»), a
question line + expandable the owner wants gone, and a ✅ confirm that makes the manager
wait out the brain turn before the card updates.

Decision drivers:
- D1 Human voice: the bot writes like a colleague, never narrates internals.
- D2 One conversation surface: correspondence manager↔lab/doctor is ONE thing with one
  look, decoupled from the action lifecycle.
- D3 Instant feedback: ✅ answers in под-секунду; the card never lies past one restart.
- D4 One look: confirm buttons, badges, prompts identical across surfaces.
- D5 No silent failure: every background failure pages the error topic (estate law).
- D6 Truth stays in events: no second source of truth beside `candidate_events`.

Success criteria: the owner re-runs the same live scenario and (а) every reply reads
human; (б) correspondence appears only as thread messages with working file links;
(в) ✅ redraws instantly; (г) badges show 💬N everywhere and count down in sync;
(д) no question line / expandable / «спроси меня» hint anywhere; (е) polygon probes
for the brain-voice principles pass (Конвейер-5 harness).

Out of scope: §7.

## 2. Decision

**Conversation storage — event-fold (chosen) vs dedicated tables.** A conversation is
derived from the girl's `candidate_events` (the messages are ALREADY events:
`LAB_MESSAGE` / `DOCTOR_MESSAGE`, both directions); [Прочитано] appends a new
`CONVERSATION_READ` event (payload: `performer`, `up_to_event_id`); the current thread
= that performer's messages after his last read. Dedicated `conversations` tables were
rejected: a second source of truth beside the event lane inevitably drifts (D6), and
the fold pattern (watermark + per-item ids) is already proven in
`unread_partner_message_events` (`fold.py`). Redis keeps only ephemera: the on-screen
thread `message_id` per (manager, contact, performer) and the temp file-link tokens.
Two options, one dominant driver (D6) — no matrix (dev-design §7).

**File links — temp-token endpoint over our own domain.** The word-link in a thread
points to `GET /files/{token}` on our FastAPI (served via Caddy, same as the webapp).
The token maps (Redis, TTL) to `{file_id, kind}`; the endpoint streams the file from
Telegram by file_id. ONE bot serves every surface (`libs/core/config.py:70` single
`bot_token`, `libs/providers/infra.py:90` single `Bot`) — verified, so a file received
in the lab/doctor group is fetchable for the manager link. Cloud Bot API caps getFile
at 20 MB (official FAQ, verified 2026-07-29); prod runs the local Bot API for the same
bot (files land on disk, no cap) — the endpoint reads the local-api path when
configured, cloud getFile otherwise. GCS is NOT in this path (owner ruling).

**Phases — COLLAPSED INTO ONE (owner 2026-07-29, «одной фазой»).** The original split
(A quick UX → B correspondence → C instant ✅ → D brain voice) is RETIRED. The owner's
reasoning, which beat the split: nothing ships to prod until the whole conveyor is ready
(big-bang, `feedback_conveyor_no_interim_stubs`), so a half-finished stand costs nothing,
and the phase boundaries only bought inspection points he did not ask for. ONE design →
ONE plan → ONE Execute, covering changes 1–15.

Consequence for the cycle: the single phase authors brain wording verbatim (changes 12,
13, 15), so its Plan AND Execute run on **Fable + ultracode** — `.claude/rules/agent-models.md`,
the brain-wording row wins over the Plan/Execute row.

Reuse verdict: extend `libs.telegram.speech` (the ONE relayed-human-speech line format
— thread lines ride it) and the `repost` delete-send-persist pattern
(`render/repost.py::_delete_then_send_persist` — the thread message is its third
consumer moment); compose `libs.flows.delivered_refs` (reply→message binding),
`libs.telegram.dm_files` + `libs.telegram.media_albums` (outbound file transport to
groups stays as is), `unread_partner_message_events` (`fold.py` — the read-watermark
mechanics the CONVERSATION_READ fold generalizes), `libs.flows.brain_markers` +
`libs.telegram.markdown_html` (display boundary for §4.4); build new
`conversation_state` fold, `libs/files/link_tokens.py`, `libs/api/routes/files.py`,
`unfinished_confirms` table (no catalog neighbour — the repo has no temp-link/file-serving
or confirm-outbox surface yet; probe report below).

## 3. Changes — overview

| № | Phase | What changes | Files (primary) |
|---|---|---|---|
| 1 | A | Progress bubble loses its keyboard | `libs/flows/brain_dialog.py:695` |
| 2 | A | Universal bold prompt «Что делаем дальше?» / «Endi nima qilamiz?» | `templates/main_card.py`, `analysis_templates.py` |
| 3 | A | One confirm-button template ✅ + toast on every confirm press | `libs/templates/flows.py:64`, `libs/flows/group_confirm.py`, lab press path |
| 4 | A | Markdown→HTML at every brain-text display boundary (no raw `**`) | inbox/DM composers, `libs/telegram/markdown_html.py` |
| 5 | B | Thread-message renderer (names from registry, «— Ты:», file word-links) | new `render/thread_message.py`, `libs/telegram/speech.py` |
| 6 | B | `ConversationState` fold + `CONVERSATION_READ` event | new `services/track_state/conversation_state.py`, `models/enums.py` |
| 7 | B | One message kind: untracked delivery semantics die; tool/caller migration | `mcp_producer_tools.py`, `ai/**` producer rules, RelayExecutor |
| 8 | B | Temp file-link service + endpoint | new `libs/files/link_tokens.py`, new `libs/api/routes/files.py` |
| 9 | B | Badges 💬N everywhere, live decrement, one rule | `list_view.py:85`, `sub_track_b_menu.py:114`, `main_card.py:63`, `main_keyboard.py:78` |
| 10 | B | Removals: «спроси меня» line, question line + expandable, dialog re-telling, inbox duplication | `question_line.py`, `track_line.py`, `track_b_stage_view.py`, `idle_line.py`, `analysis_templates.py`, `inbox.py`, producer brain |
| 11 | C | Instant ✅: toast → redraw → background work; `unfinished_confirms` + startup check | confirm press path, new migration, `main.py` lifespan |
| 12 | D | Normalizer human-voice principles + frames (ledger §1) | `ai/surfaces/potential-normalizer/**` |
| 13 | D | Brain bans: caption never sets a date; no ❓; no re-telling; shorter questions | `ai/surfaces/potential-normalizer/**` |
| 14 | A | Age plural: «33 лет» → «33 года» on the card header | `render/header.py:32`, `libs/core/i18n.py::_plural_ru` |
| 15 | — | 🥼 1-й врач + 🥼🥼 2-й врач lose EVERY button but ◀ Назад — the brain dialog takes over. Pure deletion: no new tools, no new brain rules. 🤒 Лечение untouched (conveyor 3) | `render/sub_doctor_1st.py`, `render/sub_donor_verdict.py`, `handlers/track_b/{verdict_ok,verdict_rejected_flow,donor_verdict_ok,donor_verdict_rejected_flow,doctor_reschedule_flow,doctor_1st_entry_picker,doctor_2nd_entry_picker}.py`, `verdict_treatment_flow.py` (entry filter ONLY) |
| 16 | — | The doctor's ADMISSION decision returns to the card: an open `ask_doctor` question paints the performer's blue wait line (question in its ▸), the ruling closes it 🟢/🔴 with a standard bold label; the ruling stops travelling as a thread message and as the named DM; `cancel_doctor_question` is retired; two label gaps closed (`rejected` had no opener; treatment+retake hid the retake) | `render/track_b_doctor_{1st,2nd}_line.py`, `templates/analysis_templates.py`, `services/track_state/question_state.py`, `relay_executor.py`, `mcp_producer_tools.py`, `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` |
| 17 | — | The correspondence thread gets its missing caller: `ThreadNotifier` posts an incoming lab/doctor message under the girl's card. fix-2 shipped the thread unreachable — the lab's answer was a badge number and nothing else | new `services/thread_notify.py` + `providers/thread_notify.py`, `adapters/{lab_sink,doctor_sink}.py`, `handlers/track_b/thread.py` |

## New components/concepts

Probe: `uv run python -m tooling.dry.probe.reuse_probe "conversation thread message
render under card, correspondence history message, temporary file link endpoint serve
telegram file, unfinished confirm outbox reconciliation on startup, unread badge
counter sync, reply binding to message"` (2026-07-29). Findings summary — full report
at 171 lines, key halves:

- similar symbols: nothing conversation/link/outbox-shaped — top matches are i18n and
  enum vocabulary noise (`current_lang`, `detect_lang`, `BloodType` …) — no existing
  thread renderer, link service or outbox to extend.
- similar FEATURES: docs matches are logging/i18n registries, none overlapping.
- duplicate families in the touched area (repo-wide 31): the track_d picker/flow
  quartets and `sub_*` render header family — pre-existing families NOT touched by
  this design (the thread renderer is a new module, not a 5th instance of those); no
  family gains an instance from this design.

Verdict feeds §2 `Reuse verdict:` above: the genuinely new pieces
(`conversation_state`, `link_tokens`, `files route`, `unfinished_confirms`) have no
catalog neighbour; everything else extends or composes existing components.

## 4. Detail

### 4.1 (A) Progress bubble: no keyboard
`brain_dialog.py:695` passes `placeholder_markup=_cancel_keyboard()` — the «⏳
Запускаюсь…» placeholder wears ◀ Отмена. Change: `placeholder_markup=None`. Cancel
stays only on screens that WAIT for the manager (question keyboard, confirm keyboard —
`build_question_keyboard` / `build_confirm_keyboard` untouched). Group surfaces
already run buttonless placeholders (observer seam) — no change there.

### 4.2 (A) Universal prompt
The card hint «Напиши, что сделать, или задай мне вопрос» and the per-surface prompt
variants on the FOUR action surfaces (analyses 🧪, treatment 🤒, doctor-1, doctor-2)
become ONE bold line via `_t`: **Что делаем дальше?** / **Endi nima qilamiz?** — no
quotes around it. SCOPE GUARD: mid-flow per-action prompts («укажите причину…»,
date-picker labels) are NOT touched — `handlers-potential.md` §39 keeps per-flow
prompts; this change replaces only the idle «what now» hint (grill §5.8).

### 4.3 (A) Confirm buttons: one look + toast
`libs/templates/flows.py:64` (`Подтвердить/Tasdiqlash`) gains the ✅ prefix and
becomes the ONE confirm label template; the DM confirm (`build_confirm_keyboard`,
`FlowPrompts.confirm_label`) and the group confirm (`group_confirm_keyboard`) all
render ✅ + word (RU/UZ per surface). Every confirm PRESS answers with a toast:
DM presses already toast; the lab/doctor group press handlers answer the callback
with the turn's `[[TOAST:]]` text when present, else a default ✅ toast — find the
silent path (owner repro: Tasdiqlash press showed nothing) and close it.

### 4.4 (A) Markdown boundary
Owner saw literal `**bu tahlilni ham topshiradi**` in a lab reply delivered to the
manager. The display law: brain text reaches a human only through
`md_to_telegram_html` (`libs/telegram/markdown_html.py`) + `scrub_marker_fragments`.
Fix the leaking path (the inbox/DM delivery of partner messages) and add a guard test
sweeping every site that prints brain-authored text (inbox items, thread lines, card
folds, DM relays): rendered output carries no `**`/`__` pairs.

### 4.5 (B) Thread message — the ONE conversation surface
New `render/thread_message.py`: builds the living conversation message for
(contact, performer):
- Header, bold, names from the DB registry, never invented: lab → the lab operator's
  name «💬 Айнура (лаборатория)» (source: `lab_partner_operators`); doctor-1/2 → the
  doctor's name «💬 Наталья Николаевна (врач)» (source: the doctor registry — the
  fix-6 T5c `doctor_names()` seam). No name in DB → «Лаборатория» / «Врач».
- Lines top-to-bottom chronological, no fold: «— Ты: …» for the manager;
  counterpart lines signed by the REAL author from the registry, role in brackets
  when needed («— Гульнора (медсестра): …»). The line format extends
  `libs.telegram.speech` (the ONE relayed-speech format) — one home, both groups
  and this thread render.
- Files as word-links with type icon: «📎 фото», «📎 документ», «🎥 видео»;
  repeated type numbered, separated by SPACES only («📎 фото 1  📎 фото 2  🎥 видео»);
  links = `<a href="{domain}/files/{token}">` (§4.8). The manager's own files are
  linked too.
- Buttons: [Ответить] [Прочитано] (reuse `InboxCb`-style callback with the
  performer key).
- Lifecycle (owner-fixed): every card open redraws the thread fresh — exactly one
  copy (the `repost.py::_delete_then_send_persist` pattern; the thread msg_id lives
  in `RedisPotentialSession` beside `main_msg_id` and joins the /start cleanup +
  navigation cleanup lists — this ALSO closes ledger §9 duplication); a new
  counterpart reply while her card is open → repost to the bottom with full history
  (notification + badges); a reply while elsewhere → badges only; [Прочитано] →
  delete the message, kill its link tokens, append `CONVERSATION_READ`.
- Burst guard (grill §5.7): thread reposts on incoming replies are debounced a few
  seconds so a 5-message lab burst produces one repost, not five.
- Girl-less (general) lab/doctor conversations wear the SAME look and buttons, not
  bound to a card; their thread lives at the bottom of the chat when the reply
  arrives (no card to anchor to), read/badge mechanics identical.

### 4.6 (B) ConversationState fold + CONVERSATION_READ
New `services/track_state/conversation_state.py`:
- Input: the girl's events. Output per performer (lab / doctor_1st / doctor_2nd):
  the CURRENT conversation = `LAB_MESSAGE`/`DOCTOR_MESSAGE` rows (both directions)
  with `id >` the performer's last `CONVERSATION_READ.up_to_event_id`; plus
  `unseen_count` = incoming rows among them the manager has not read.
- `CONVERSATION_READ` (new `EventType`, payload `{performer, up_to_event_id}`) is
  written by [Прочитано] and by the manager's own reply (answering = read). It is
  strictly per-performer — a lab read never closes a doctor thread (grill §5.1).
- The old `PARTNER_MESSAGES_SEEN` stays readable for history; new writes stop. The
  generalized watermark mechanics of `unread_partner_message_events` are the
  implementation base.
- `question_state.py` STAYS (gates «уже спрошено», Q↔A pairing, brain STATE) —
  ledger §11 keep-list; only its RENDER consumers die (§4.10).

### 4.7 (B) One message kind — tool/caller migration
The tracked/untracked split dies (ledger §8): every manager→performer message is a
conversation message. Tool surface after the change: `ask_lab` / `ask_doctor` /
`deliver_to_topic` / `deliver_to_doctor` keep their transport duties but ALL write
the same conversation-message event shape (the `question` payload split stops
mattering for display; it stays for the gate). Caller map (grill §5.5 — every one
migrates in the same phase): producer brain rules (`8-producer.md` tool sections),
the inbox reply path (`inbox.py` → `deliver_to_doctor` with quote anchor → becomes
the thread [Ответить] path), RelayExecutor (doctor→manager relays land as
conversation messages + thread repost instead of bare `send_named_dm`), lab General
relays. Drift-lock: no brain rule may instruct an untracked «no trace» delivery;
grep-guard over `ai/**`.

### 4.8 (B) Temp file links
New `libs/files/link_tokens.py` (service) + `libs/api/routes/files.py` (DishkaRoute):
- `create_token(file_id, kind, conversation_key) -> token` — 128-bit random urlsafe;
  Redis `SET link:{token} json` with TTL (safety default 7 days); tokens are
  registered per conversation so [Прочитано] kills them (`kill_conversation(key)`).
- `GET /files/{token}`: resolve → fetch → stream with `Content-Type` by kind and
  `Cache-Control: no-store, private`; unknown/expired token → 404. No auth beyond
  the token (opened from the manager's own chat); rate-limited like the webapp
  error route (TTLCache pattern).
- Fetch: local Bot API configured (prod) → the file already lies on disk
  (`getFile.file_path` IS a local path — LAB2b) → stream from disk, no size cap;
  cloud (dev) → `getFile` + download URL, ≤20 MB (official FAQ, verified) — bigger
  files degrade to a plain «файл больше 20 МБ — открой в теме» line in dev only.
- Security posture (grill §5.3): no PII in the URL, token unguessable, short-lived,
  killed on read, never logged at INFO with the token value, no-store headers.

### 4.9 (B) Badges — one rule
`💬N` always with the number, every place, one computation source
(`ConversationState.unseen_count` summed per scope): main tab row
(`main_keyboard.py:78` — already numbered), list row (`list_view.py:85` — drop the
`>1` special case), card tab (`main_card.py:63` — already numbered), submenu
«Анализы»/«Врач» (`sub_track_b_menu.py:114` — add the number). Decrement per item
read; zero → icon gone. The card text line «💬 есть ответ лаборатории — спроси меня»
(`analysis_templates.py:543`) is DELETED.

### 4.10 (B) Removals
- `render/question_line.py` — whole file; call sites `track_line.py:175-178`,
  `track_b_stage_view.py:64,106`; the closed-question rung in `idle_line.py:17,222`;
  templates `question_to_doctor(_days)/question_to_lab(_days)`
  (`analysis_templates.py:569-595`) + `question_answer_full` (`:809+`); the question
  rung in the LIST ladder (fix-5 `build_b_winner_line` owns/stage maps — re-mapped,
  grill §5.10).
- Dialog re-telling: the producer rule «Unread lab messages — first duty» dies; the
  `mark_messages_seen` tool is RETIRED (grill §5.6 — leaving it lets the brain wipe
  badges silently); read happens ONLY via [Прочитано]/reply.
- The old inbox item flow (`build_inbox_items` + posting sites) is replaced by the
  thread message; `inbox.py` handlers become the thread's [Ответить]/[Прочитано].

### 4.11 (C) Instant ✅ + unfinished_confirms
Press ✅ → (1) toast; (2) synchronous single INSERT into new
`call_bot.unfinished_confirms` (migration `db/migrations/potential/0NN`): girl,
action kind, the confirm [[FACTS]] payload, pre-composed card texts, confirm
message_id, created_at; (3) IMMEDIATELY redraw the last message into the card and
store its message_id in Redis as the current card message (buttons alive); (4) the
heavy work (today: the brain confirmed-turn with its fixed tool order — the fix may
restructure it, the row works under any implementation) runs in the background;
success → DELETE the row. Any failure/refusal after ✅ → error topic + repaint the
card back to the real state (D5). Startup: one lifespan step beside migrations
selects stale rows (older than N seconds) → pages the error topic + repaints back —
the card can never lie past one restart. No replay machinery (owner: «я исправлю
сразу сам»). Bonus: the instant redraw kills double-✅ presses.

### 4.12 (D) Normalizer voice — principles into the brain
Ledger §1 verbatim: the 7 principles (outcome first, name+DOB only, technique only
when it IS the reason, no internal kitchen, say only what you know and only what the
manager needs, one simple question on inexact match, no unrequested references) +
Frame A (dialog replies only — normalized card records keep their format) + Frame B
(the confirm stays but becomes one human sentence carrying program · lab · weekday
date). The «present every field» rule in `8-producer.md` §Reading a passport is
REWRITTEN to name+DOB in prose (the code saves the rest to the card). Calibration
examples от the ledger are NOT transferred into the brain in any form (3-examples.md
included) — the fixer composes different ones from the principles if needed. Texts
are authored VERBATIM at Plan (R1 rider) and owner-approved before Execute.

### 4.13 (D) Brain bans
- Appointment date comes ONLY from the manager's dialog words; captions inside
  photos / file names never set it — at most mentioned; missing → ask (ledger §3).
- No ❓ (or any icon) on questions; questions are short human text (ledger §6).
- No re-telling of unread correspondence; the brain knows it silently, discusses
  only when asked (§4.10's brain half).
- The doctor/lab bundles get a consistency sweep only (their message duties are
  code-side in this design); R2 rider: every brain edit starts with a whole-artifact
  contradiction sweep.

### 4.14 (A) Age plural
`render/header.py:32` hardcodes `suffix = _t(ru="лет", uz="yosh")` — «33 лет».
Change: `_plural_ru(age, "год", "года", "лет")` (helper exists in
`libs/core/i18n.py:46`); the UZ «yosh» is invariant. Sweep for other hardcoded
age suffixes in потенциальные renders (list rows) in the same task. Ordered by
the owner 2026-07-29 («да сделай») — ledger entry 12.

### 4.15 (—) The two doctor screens lose every button

Owner rulings, chat 2026-07-29 (all three in one session, later ones narrowing the
earlier):
1. «🥼 врач, 🤒 лечение и 🥼🥼 2-й врач было так же, как на 🧪 — нигде из этих не будет
   кнопок кроме назад» — the 🧪 precedent (1c §4.4 / 1d D5b: EMPTY, CLOSED_* and ACTIVE
   all enter ONE buttonless brain dialog) extends to the doctor surfaces.
2. «у врача нет переноса ни у первого ни у второго, у него есть синий кружок — действие
   которое не зависит от менеджера, и отменить тоже нельзя» — the doctor wait
   (`build_doctor_wait_line` → `🔵 🥼 {дата} ждём заключение N дн.`) is a state the
   manager cannot move or cancel. NO reschedule tool is built.
3. «лечение не трогаем пока вообще, это конвейер 3» — 🤒 Лечение is OUT of this design
   entirely. Its sub-card (`render/sub_treatment.py`) and its three buttons
   (🟢 Готова · ✏️ Изменить · ❌ Не лечится) stay exactly as they are.
4. «[🤒 Лечение на экране врача] тоже убираем, в конвейере 3 всё будет идти через
   лечение — отдельное действие» — the doctor screen's treatment launcher goes with the
   screen.

**Net result: change 15 is a PURE DELETION. Zero new brain tools, zero new brain rules.**
That is the whole point — the conveyor already does the work.

**Why they were dead weight.** Conveyor-2 delivers the doctor's verdict by itself:
`apps/potential/adapters/doctor_sink.py:60-105` writes `DOCTOR_VERDICT` carrying `kind`
(подходит / не подходит / лечение), `motivation`, `reason_code`, the full `plan`
(step · drug · dose · duration · closing), evidence files and the doctor's own
`composed_ru/uz` card line; it folds in at `compute_doctor_1st.py:185` /
`compute_doctor_2nd.py:193` and `verdict_plan.py`. The dispatch to the doctor is
automatic too (`services/doctor_dispatch.py` — `ANALYSES_COLLECTED` with no
`SENT_TO_DOCTOR`). So 🟢/🔴 and both entry calendars are pre-conveyor relics: the
manager was re-typing what now arrives on its own.

**What the two screens become.** Pressing 🥼 1-й врач or 🥼🥼 2-й врач enters the SAME
buttonless brain dialog 🧪 already enters (`enter_producer_dialog`) — state block, the
universal prompt (§4.2), typed input open, ◀ Назад the only button. What the manager
does there is CORRESPONDENCE with the doctor, and every tool it needs already exists:
`ask_doctor` / `deliver_to_doctor` / `cancel_doctor_question`
(`mcp_producer_tools.py:1384, 1206, 1502`), rendered by the §4.5 thread message with the
real author's name and role — «— Гульнора (медсестра): …», «— Наталья Николаевна: …»
(`SpeakerRole` already carries NURSE + CHIEF_DOCTOR, `libs/telegram/speech.py:16-25`).

**Deleted outright** (doctor-only, no other entry point):
- renders `render/sub_doctor_1st.py`, `render/sub_donor_verdict.py`;
- flows `verdict_ok.py`, `verdict_rejected_flow.py`, `donor_verdict_ok.py`,
  `donor_verdict_rejected_flow.py`, `doctor_reschedule_flow.py`;
- entry pickers `doctor_1st_entry_picker.py`, `doctor_2nd_entry_picker.py`;
- their `TrackBSubAction` members and `SubDoctor1stTemplates` / `SubDonorVerdictTemplates`
  button labels.

**Deleted PARTIALLY — read this before touching it.** `verdict_treatment_flow.py` has
TWO entry points (verified 2026-07-29): the doctor screen's
`TrackBSub.filter(F.action == VERDICT_TREATMENT)` at `:154`, which dies with the screen,
and `enter_conveyor_treatment` at `:98`, called from `submenu_handler.py:306` for the
🤒 track button, which SURVIVES (ruling 3). **The module stays; only its doctor-screen
entry filter is removed.** Deleting the file breaks 🤒 Лечение.

**Untouched** (ruling 3 — conveyor 3 territory): `render/sub_treatment.py`,
`treatment_done_picker.py`, `treatment_prolong_flow.py`, `treatment_cancel_flow.py`.

**KNOWN GAP, closed by conveyor 3 BY DESIGN — do not patch it.** The 🤒 Лечение button
on the doctor screen was the only writer of `ACTION_SCHEDULED(kind="treatment")` against
a doctor's plan step, i.e. the only way to mark a prescribed treatment step as `started`
(`verdict_plan.py:8`). With it gone and conveyor 3 not yet built, a doctor's treatment
step stays un-launched. This is the sanctioned pattern, not an oversight
(`feedback_conveyor_no_interim_stubs`, owner 2026-07-14: big-bang, nothing on prod until
ready, «дыру поздней фазы не пластырить»). Conveyor 3 makes treatment its own action and
owns the launch.

### 4.16 (—) The doctor's admission decision returns to the card

Change 10 deleted `render/question_line.py` on the principle «questions live in the
thread». Right for correspondence, wrong for ONE class: a question about ADMISSION —
may she enter at all, may she come back after her last program — is answered by a
DECISION, and a decision belongs on the card. Today `PRE_ENTRY_DECISION` /
`REPEAT_ENTRY_DECISION` are written to the event store and rendered NOWHERE: the
manager reads the ruling once in the thread, presses [Прочитано], and the card keeps
no trace of it.

Owner rule, 2026-07-29: **a decision about the girl → the card accordion; everything
else → the thread.** Correspondence keeps [Прочитано] untouched.

1. **The open question paints the performer's blue wait line** — the SAME
   `build_doctor_wait_line` the dispatch already uses, so the wording is one
   («ждём заключение», + the days counter) and there is never a second doctor line.
   Its accordion carries the question text: without it the blue line says nothing.
2. **The ruling closes that line** — 🟢 on `yes`/`when`, 🔴 on `no`. The accordion is
   the standard three-part body: bold label · the doctor's own `full_ru`/`full_uz` ·
   no plan steps. The question is NOT echoed under the answer.
3. **Two new labels** — `PROGRAM_ALLOWED` «Подходит в программу» / «Dasturga to'g'ri
   keladi» and `PROGRAM_DENIED` «Не подходит в программу» / «Dasturga to'g'ri
   kelmaydi». Owner-locked: **labels are always the standard constant** — a `when`
   answer never grows a date in its header; the date lives in the doctor's words,
   which arrive as the question-and-answer pair anyway.
4. **The ruling stops duplicating itself** — it no longer travels as a thread message,
   and `RelayExecutor._deliver_manager` no longer sends it as the named DM. The card
   states it; two more copies are noise.
5. **`cancel_doctor_question` is RETIRED** (owner: «нельзя действие отменить» — asked
   means waited for): the MCP tool, its result message and the producer-brain rule
   line all go. `DOCTOR_QUESTION_CANCELLED` stays in the enum and in the fold's READ
   branch — old rows must keep folding (`database.md` §19) — but nothing writes it.
   No parking risk: an open question HOLDS the quiet-topic sweep
   (`apps/doctor/repositories/case_repo.py:235`), correspondence into the same case is
   never blocked, and a second admission question now appends (item 8) instead of
   being refused.
8. **A second admission question APPENDS to the open one** (owner 2026-07-29) — the
   «already asked» refusal for the SAME performer dies. One performer still owns ONE
   blue line; her follow-up («и ещё выкидыш был в прошлом году — это меняет дело?»)
   becomes another line inside that line's accordion, and the doctor's single ruling
   closes all of them together. Rationale: the refusal made the manager re-ask through
   correspondence, where the answer would land in the thread — exactly the split this
   change removes.
6. **`rejected` gets its bold opener.** Both CLOSED_NEGATIVE branches bypass
   `verdict_opener` today, so `VerdictLabel.REJECTED` exists in the enum and reaches
   no screen, and the raw body opens with a duplicate 🔴 the label makes redundant.
7. **`verdict_label_for` gains the both-flags branch** — `APPROVED_TREATMENT_RETAKE`
   «Подходит, лечение и досдача» / «To'g'ri keladi, davolash va qayta topshirish».
   Today `has_treatment` returns first, so a collect-list ordered ALONGSIDE a treatment
   never reaches the collapsed header and the manager closes the treatment believing
   the work is done.

**Untouched, verified by running the renderer** (`plan_hint_texts`, 2026-07-29): the
step layout — one icon per KIND group, one line per step — is already what the owner
wants; the earlier «two icons» reading came from a mock, not the code. Also untouched:
the 🔵 wording, the lab question, `deliver_to_doctor` correspondence.

### 4.17 (—) The correspondence thread gets its missing caller

Change 5 built the thread — renderer, [Ответить]/[Прочитано], temp file links,
💬N badge, fold — and it shipped UNREACHABLE: `post_thread_fresh` had no
production caller, and T18 had already deleted the inbox flow it replaced. Net
effect on a live bot: **the lab's answer reached the manager as a badge NUMBER and
nothing else**; the doctor's words arrived only because the old relay DM survived.
Found 2026-07-29 while explaining change 16's residuals to the owner, who said to
fix it in the same session.

`ThreadNotifier` (`apps/potential/services/thread_notify.py`, APP scope, the
`DoctorDispatchService` precedent: pool-built, provider auto-discovered) resolves
the girl's manager, reads her events and posts the round. The two sinks that write
an INCOMING message fire it as supervised, debounced fire-and-forget
(`fire_thread_notify`) — `lab_sink.lab_message` always, `doctor_sink.doctor_message`
only on the `recipient="manager"` lane (a message to the lab has no thread of hers).

`post_thread_fresh` now takes `contact_id` + `events` instead of a card: the
notifier runs at APP scope where the REQUEST-scoped card service cannot resolve,
and the fold was all it ever read out of the card.

The wiring itself is pinned by a test that asserts each sink CALLS the notifier —
not merely that the notifier works when called. That inversion is what «built but
unwired» defeats.

**17b, same session: the named DM is retired.** With the thread posting on arrival
the DM became a pure duplicate — the same words twice in the same chat. The worry
that its `MANAGER_MSG` ref carried a native-reply path did not survive a grep: NO
handler in the manager's private chat reads an inbound reply (`apps/potential` never
touches `DeliveredRefsRepo`, and the only reader keys on the LAB group's chat id), so
the refs were write-only. `_deliver_manager` now resolves the manager and sends
nothing; `_compose_dm` went with it as dead code. The lab's GENERAL relay keeps its
DM — a girl-less question has no card and no thread.

## 5. Grill results

1. Cross-performer read bleed — a global read watermark would close the doctor
   thread on a lab read. Mitigated: `CONVERSATION_READ` is per-performer (§4.6).
2. Repaint-back itself fails after a background error → card lies with no page.
   Mitigated: page the error topic BEFORE attempting the repaint; the startup
   unfinished-row check is the second net (§4.11).
3. Link privacy: guessable/logged/cached URLs. Mitigated: 128-bit tokens, Redis
   TTL, kill-on-read, `no-store`, no token at INFO, rate limit (§4.8).
4. file_id scope across surfaces — would break the endpoint if groups used other
   bots. Verified moot: ONE bot serves every surface (`libs/providers/infra.py:90`).
   Big files: prod local Bot API keeps them on disk (no 20 MB cap); dev degrades
   honestly (§4.8).
5. Tool merge misses a caller (RelayExecutor, lab General, inbox reply) → runtime
   refusals. Mitigated: the caller map is part of §4.7 and each migrates in the
   same phase + an `ai/**` grep-guard.
6. `mark_messages_seen` left alive → the brain silently wipes badges. Mitigated:
   the tool is retired in the same phase as the re-telling rule (§4.10).
7. Reply burst → 5 reposts/notifications. Mitigated: debounce (§4.5).
8. «Что делаем дальше?» flattens mid-flow prompts, contradicting
   handlers-potential §39. Mitigated: explicit scope guard (§4.2).
9. Badge fan-out cost on the main tab (all girls). Mitigated: the tab badge
   already exists — same source, extended, no new query class (§4.9).
10. List ladder breaks when the question rung is deleted (fix-5 winner maps).
    Mitigated: the ladder re-map is named in §4.10, not left for discovery.
Inversion check: the guaranteed-failure moves (second truth beside events, GCS
links, shipping B without badge unification) are all explicitly avoided (§2, §4.8,
phase B scope). Prerequisites: domain+Caddy exist on both stands; local Bot API
runs on prod (LAB2b) — no owner-side setup needed.

## 6. Self-review

Passed 2026-07-29: sections cross-checked against all 11 ledger entries (each maps
to a §3 row; §9 folds into §4.5 lifecycle + §4.10 inbox replacement); no
contradiction found between §4.6 (question_state stays) and §4.10 (its renders die);
scope split into 4 phases each Plan-sized; wording ambiguities fixed (scope guard
§4.2, per-performer read §4.6). Known open detail deferred to Plan: exact new
callback prefixes and the debounce constant.

## 7. Out of scope

- Mini App chat view (stage 2 candidate — full scrollable history).
- Native Telegram private-chat topics (Bot API 9.3/9.4 — too raw, May 2026
  regression; recorded so no future session re-opens it).
- General-topic conversation HISTORY beyond the same-look thread (girl-less threads
  keep no long history surface).
- Telephony/observer surfaces — untouched.
