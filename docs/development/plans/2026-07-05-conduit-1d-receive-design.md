# Конвейер-1г · Receive + Q&A + analysis data — design

> Date: 2026-07-05 · Status: DESIGN (owner Clarify marathon 2026-07-04/05 closed every UX fork; doc
> pending owner approval). Phase 1г of Conveyor-1 (hand-off `docs/development/handoff/conduit.md`).
> Foundation `2026-07-02-conduit-0-foundation-design.md` is the SOLE source of truth for
> cross-cutting decisions; the 1c design `2026-07-04-conduit-1c-producer-design.md` §4.1 defines the
> engine seams this phase consumes; the 2026-06-18 unified design §4.5/§5/§4.7a is ARCHIVE reference —
> where it conflicts with this doc, THIS doc wins (notably: lab no-show now AUTO-CLOSES the stage;
> the 💬 unread is read through the brain + an MCP mark-seen, not a static render).

## 1. Problem

**Context.** After 1c a manager can dispatch a girl to a lab, but nothing comes back: the lab's
пришла/не пришла/collected milestones live only in `lab_events`, the manager card never
recomputes, deviations are never surfaced, Q&A does not exist, and the transitional manual flows
(🟢 Сдала / 📅 / ❌) still drive the ACTIVE stage by buttons. Analysis values captured by the lab
lack provenance fields (§9А(в)). Several infra items are owner-mandated MUSTs before the big-bang
deploy (vision infra-error escalation, GCS reconciliation, two producer seatbelt gaps).

**Decision drivers.** Follow existing mechanics — no new UI machinery where a mechanism exists
(owner: «не выдумывать велосипед») · brain-as-conductor (reactions & Q&A via the dialog, not
buttons) · connection = a DB row, no pings · one fold/read-model · no cross-project imports
(seam = `libs/lab_link` only) · additive-only DB · big-bang master validation.

**Success criteria.** On dev, the manager↔lab loop closes end-to-end with no doctor and no
«Другое»: dispatch → lab board «пришла» → files → «collected» → the manager card shows
🟢 + deviations; «не пришла» auto-closes red and the manager resolves it in the dialog; a
question rides to the lab topic in Uzbek and the answer comes back through the 💬 badge + the
brain; the LAB surface talks through the `brain_dialog` engine; every captured file gets a
category; the four pre-deploy infra items are shipped; full suite green.

**Out of scope (→ §7).** Doctor auto-transition + doctor surface (Conveyor-2) · money/treatment
(Conveyor-3) · pgvector/embeddings (§9А(д)) · perceptual video hash · Uzbek-MT quality design.

## 2. Decision — owner-closed model (2026-07-04/05 Clarify session)

No weighted matrix: the interaction model was decided point-by-point with the owner; the engine
and its seams are inherited from 1c (single dominant criterion: reuse what is already proven).
The locked decisions:

1. **Receive state machine (🧪 line after dispatch).** 🟡 waiting-day / 🟠 day passed, lab silent
   (existing circles) → `lab_came` → **🔵** «сегодня сдаёт анализы» / «{date} ждём результат N дн.»
   (no ⚠️ — waiting for results is normal) → `analyses_collected` → **🟢 auto-close** + deviations
   accordion → OR `lab_no_show` → **stage AUTO-CLOSES negative** (supersedes the archive's
   "signal stays open"): 🔴 + bare fact «Лаборатория: девушка не пришла» (the lab knows no reason —
   it works by passport only). The manager resolves from the closed state: enters the reason →
   the same closed line turns the standard **❌** with the precise reason; reschedules → a NEW send
   (existing retake path), 🟡 new date + the no-show history in the accordion.
2. **List = existing mechanics, zero new rows.** Active states show as the girl's winner line
   WITHOUT a circle (as today; ⚠️ marks overdue); 🔴 lab-no-show closes ⇒ she drops to the idle
   line `💤 🔴 🧪 <date>` + accordion — mirroring the existing doctor-reject red exception; the
   manager's reasoned close = `💤 ❌ 🧪 <date>`; collected success = `💤 ✅ 🧪 <date>` (existing ✅
   convention — NOT 🟢; green lives on the card only). Deviations are CARD-ONLY (owner: variant а).
3. **Expandable = a structured fact-sheet, brain-composed.** Always present on a dispatch; first
   line = program in short form («Сурмама + донор»), then lab name, then one line per material
   fact (note to lab, passport update, suspected duplicate, no-show history). The brain re-composes
   the whole accordion on every event: material lines are carried forward, trivia dropped; a
   plain date change adds nothing; **a no-show/refusal fact is ALWAYS kept**. On 🟢 the accordion
   is REPLACED by the deviations block (result beats process; the full trail stays in the DB).
4. **💬 unread = through the brain.** No static message render: the badge (tab `[💎 💬3]` → list
   row `Камила 💬2` → section button `[🧪🥼🤒 💬]`) tells the manager there is something; she opens
   the 🧪 dialog and ASKS; the brain surfaces the message in her language and calls the MCP
   `mark_messages_seen` — the badge clears. Self-healing (a forgotten tool call just leaves the
   badge; the next ask clears it). A code-rendered hint «💬 есть ответ лаборатории — спроси меня»
   sits on the dialog entry screen. The same read-model + tool serves the doctor in Conveyor-2.
5. **Identity confrontation («похожая девушка»).** Standard buttons ALWAYS
   (`[✅ Подтверждаю][✏️ Исправить][◀ Отмена]` — LOCKED convention). The bot shows ONE message:
   the matched card's passport PHOTO + comparison text (❓ first char; ALL her phones listed, the
   matching one **bold**; card №, DOB match, which manager had her, when) + the three buttons.
   ✅ → link flag written («old and new records = one person»), the card takes the new passport
   data, the dispatch proceeds — one confirmation. ✏️ + «подожди, проверю» → the brain wraps up
   with a confirm; ✅ → dialog collapses and the card carries a pending line
   `⚠️ жду ответа: та же ли девушка` (+ accordion); re-entry resumes the question.
   **Ladder:** exact №+ФИО+DOB → auto-link (stated on the confirm) → partial passport/DOB match →
   photo confrontation → phone-only match (no passport match exists) → confrontation with her
   card data (photo if that card has a passport) — kept because the «re-issued passport after
   marriage» duplicate is caught ONLY by the phone/DOB arm → a REFUTED pair is recorded and never
   re-asked.
6. **Age gates.** Surrogate limit = code, like the donor: **> 40 → refuse** in the write tools
   (40 inclusive allowed; donor stays > 31). At > 40 NO program is possible ⇒ the card enters a
   full stop mode: every action answers a clear popup, **only Архив works** (mirrors the existing
   doctor-reject mode mechanics). Donor-only ban (> 31 ≤ 40): nothing new — the existing red
   Врач-2 button condition (`_doctor_2nd_btn_style`, already in code) now feeds from the passport
   DOB via `display_age`; the brain proposes switching the card program to the honest one.
7. **File auto-classification runs NOW, at capture** (owner overruled deferral): a Gemini-Flash
   label per captured file, dedup by `content_hash`.
8. **Lab-engine scope (flagged for owner).** The `brain_dialog` adapter covers the lab's DIALOG
   surfaces — topic text messages, Q&A composer, corrections — where the confirm frame/collapse
   add value. The per-file intake pipeline (queue → download → capture → operator one-shot →
   verdict reply) KEEPS its shipped shape: it is a batch loop with its own retry/queue and no
   confirm semantics; forcing it through dialog seams would rewrite working machinery right
   before the big-bang. (The hand-off's anticipated «input feed = the intake queue» is narrowed
   accordingly — surfaced to the owner in the design presentation.)

## 3. Changes — overview

| № | What changes | Where |
|---|---|---|
| 1 | Reverse port `CandidateLabSink` — lab milestones/messages become `candidate_events` rows | `libs/lab_link/`, adapter `apps/potential/adapters/` (NEW), wiring in `apps/lab/services/` |
| 2 | Events `LAB_CAME` / `LAB_NO_SHOW` / `ANALYSES_COLLECTED` / `LAB_MESSAGE` / `PARTNER_MESSAGES_SEEN` / `IDENTITY_CHECK_PENDING` + fold: 🔵 substates, no-show auto-close, deviations payload, `send_id` anchoring | `apps/potential/models/enums.py`, `services/track_state/compute_analyses.py`, `models/analyses_state.py` |
| 3 | Renders: card 🔵/🟢+deviations/🔴; idle 🔴-exception (`lab_no_show`); accordion fact-sheet; pending-identity ⚠️ line | `render/track_b_analyses_line.py`, `idle_line.py`, `sub_track_b_menu.py`, `main_card.py` |
| 4 | `advisor_context` + report funnel learn the new event types (incl. LAB scope slice) | `services/advisor_context.py`, `services/report/{event_query,detailed_rows}.py` |
| 5 | D5b: ACTIVE 🧪 → the same brain dialog; manual flows DELETED (`analyses_submit`, `analyses_reschedule_flow`, `analyses_cancel_flow`, waiting sub-card) | `handlers/track_b/`, `render/sub_analyses_waiting.py` |
| 6 | Manager MCP tools: `reschedule_send`, `close_send`, `deliver_to_topic`, `mark_messages_seen` (+ existing 4) — all with code seatbelts | `apps/potential/mcp_producer_tools.py`, `libs/lab_link` (dispatcher gains `cancel_send`/`deliver`) |
| 7 | Q&A: manager→lab (translated UZ, manager-name prefix, girl topic / «Общие вопросы»); lab→manager (reply→UZ confirm→translated event); media by `file_id` | `apps/lab/` adapter + `apps/potential` sink events |
| 8 | 💬 read-model: unseen per (contact, section) derived from events; badges tab/list/section; entry-screen hint | fold + `list_view`/`main_keyboard`/`sub_track_b_menu`, tab render |
| 9 | Lab surface onto `brain_dialog`: adapter over the six seams; `message_thread_id` plumbed through `run_once`/`send_llm_text`/engine sends; topic draft-cleanup collapse policy | `apps/lab/features/dialog/` (NEW), `libs/llm/engine/claude_runner.py`, `libs/telegram/llm_message.py`, `libs/flows/brain_dialog.py` |
| 10 | §9А(в): `Parameter` + `record_analysis` schema gain `lab_source` (code-filled), `ref_version`, `extraction_confidence`, `needs_review`; FHIR field-shape guidance (no dependency) | `apps/lab/models/snapshot.py`, `apps/lab/mcp_tools.py`, `services/slotting.py` |
| 11 | Auto-classification at capture: Flash label → `files.category`; hash-dedup copies the label; never blocks capture | `libs/files/capture.py`, `libs/vision/`, `libs/models/enums.py::FileCategory` |
| 12 | Identity upgrade: `[[PHOTO:]]` engine marker (code-whitelisted file_id) for the photo+caption+buttons message; all-phones-bold; ladder + refuted-pair suppression in `search_identity`; pending-identity event+line | `libs/flows/brain_dialog.py`, `apps/potential/services/identity_search.py`, `mcp_producer_tools.py` |
| 13 | Age gates: `SURROGATE_AGE_MAX_INCLUSIVE=40` in write tools; card AGE_STOP mode (only Архив); Врач-2 red via `display_age` | `apps/potential/common/constants.py`, `mcp_producer_tools.py`, `services/track_state/card_mode.py`, renders |
| 14 | Vision infra-error escalation: `DocumentFacts.infra_error` + 4-line taxonomy → error topic + Redis throttle (`SET nx ex 3600`, key source+cause) + `DocumentFacts.unreadable()` factory | `libs/vision/*`, `libs/llm/engine/document_reader.py` |
| 15 | GCS reconciliation job: re-upload `gs_uri=NULL` rows + orphan sweep (`list_blobs` prefix, `if_generation_match` delete); `FileRef.size` DROPPED | `libs/storage/`, `scheduled_jobs.py`, `libs/vision/reader.py` |
| 16 | Seatbelts: `ToolContext.confirmed` (write tools refuse pre-✅) + `[[FACTS:]]` confirm cross-check (payload vs confirm keys) | `libs/llm/mcp/registry.py`, engine, producer tools |
| 17 | Small debts: `contact_passports` FK CASCADE→SET NULL + `original_contact_id`; `lab_partners.language` consumed by Q&A translation; send+event atomicity residual documented | mig `conduit/005`, `apps/potential/` |
| 18 | Brains: `8-producer.md` (D5b actions, fact-sheet accordion, identity ladder, FACTS/PHOTO contracts), lab-operator dialog rules, `dialog-output.md` additions | `ai/surfaces/potential-normalizer/`, `ai/surfaces/lab-operator/`, `ai/common/rules/` |
| 19 | Knowledge-sync: system specs, manager skill, logging/event registries | `docs/system/`, `ai/surfaces/qa-assistant/` |

## 4. Detail

### 4.1 `CandidateLabSink` — the lab→potential seam (№1)

`libs/lab_link` gains the second port (Protocol, stdlib/typing only):

```python
class CandidateLabSink(Protocol):
    async def lab_came(self, *, contact_id: int, send_id: int, came_on: date) -> None: ...
    async def lab_no_show(self, *, contact_id: int, send_id: int, on_date: date) -> None: ...
    async def analyses_collected(self, *, contact_id: int, send_id: int,
                                 collected_on: date, deviations: list[dict]) -> None: ...
    async def lab_message(self, *, contact_id: int, send_id: int | None,
                          text_uz: str, text_ru: str, file_ids: list[str]) -> None: ...
```

- **Adapter lives in `apps/potential/adapters/lab_sink.py`** (potential owns `candidate_events`),
  provided AS `CandidateLabSink`; `apps/lab` services consume the port — the import boundary
  stays one-way in each direction through `libs/lab_link` only (drift-lock extended).
- **Wiring:** `SendService.mark_came` / `mark_no_show` and the collected path
  (`LabIntakeService` `mark_collected` commit) call the sink AFTER their own transaction commits,
  passing `lab_sends.contact_id` (rows with NULL contact_id — pre-1c sends — skip the sink).
  Deviations payload = `snapshot.deviations()` serialized (`panel_item`, `name`, `value`, `unit`,
  `reference`, `flag`) at collected time.
- **Idempotency:** each sink write carries the natural key (`send_id` + event type) inside the
  payload; the writer checks-and-skips an existing (contact_id, event_type, payload.send_id) row
  — a poller/manual replay can never double-write. Sink failure NEVER breaks the lab UI: it logs
  `lab_sink_write_failed` at ERROR (→ topic) — the milestone is replayable from `lab_events`
  (residual: no automatic replay job in 1г; documented, mirrors the 1c send/event split residual).

### 4.2 Events + fold (№2)

New `EventType` members (foundation §9 names): `LAB_CAME = "lab_came"`,
`LAB_NO_SHOW = "lab_no_show"`, `ANALYSES_COLLECTED = "analyses_collected"`,
`LAB_MESSAGE = "lab_message"`, `PARTNER_MESSAGES_SEEN = "partner_messages_seen"`,
`IDENTITY_CHECK_PENDING = "identity_check_pending"`.

`AnalysesState` gains `send_id: int | None`, `came_on: date | None`, `wait_days` (derived at
render). `compute_analyses`:
- `SENT_TO_LAB` also stashes `payload.send_id` into the state.
- `LAB_CAME(send_id)` — accepted only when state is ACTIVE and `send_id` matches (a stale event
  for a superseded send is ignored — archive D8#4): sets `came_on`.
- `ANALYSES_COLLECTED(send_id)` — ACTIVE + match → CLOSED_SUCCESS, `closed_at=collected_on`,
  deviations payload stored on the state for the render; manual `ANALYSIS_SUBMITTED` keeps its
  branch (read-compat with history; its writers are deleted in №5).
- `LAB_NO_SHOW(send_id)` — ACTIVE + match → **CLOSED_NEGATIVE**, `closed_reason_code="lab_no_show"`,
  `full_ru/full_uz` = the bare fact line (code-set bilingual constant — the lab knows no reason).
- Manager's later reasoned close = the existing `ACTION_CANCELLED(reason_code=no_show)` branch —
  BUT after a lab_no_show close the chain is reset; make the branch also accept when the previous
  close was `lab_no_show` for the same send (payload carries `supersedes_send_id`): it overwrites
  the closed state (`closed_reason_code="no_show"`, brain `full_*`) — the fold stays
  last-event-wins, exactly today's convention.

### 4.3 Renders (№3)

- **Card ACTIVE:** `came_on is None` → today's 🟡/🟠 branch (unchanged). `came_on == today` →
  `🔵 🧪 сегодня сдаёт анализы`; else `🔵 🧪 {came_on} ждём результат N дн.` (N from
  `business_today() - came_on`; never ⚠️/🟠 after came).
- **Card CLOSED_SUCCESS:** line unchanged (`🟢 🧪 {date}`); accordion = the deviations block
  (replaces `full_*`): one line per out-of-range parameter
  `• {name}: {value} {unit} (норма {reference}) ↑/↓` — direction words are already colour-free
  (owner is colour-blind: circles are the only colour carriers, and every circle state also
  differs by TEXT). Empty list → `✅ Отклонений не обнаружено — все показатели в норме`.
- **Card CLOSED_NEGATIVE:** `closed_reason_code == "lab_no_show"` → `🔴 🧪 {date}`; any other
  reason → today's `❌ 🧪 {date}`. Accordion always (owner rule).
- **Idle line:** the doctor-style exception extends: winner is analyses AND
  `closed_reason_code == "lab_no_show"` → `💤 🔴 🧪 {date}`; success stays `✅`; other closes `❌`.
- **List:** no new machinery — active winner lines (blue states = text only), idle per above,
  accordions ride the existing `ListExpandable`/`format_full_text_block` paths.
- **Pending identity:** new card-level line (main card + track-B submenu, NOT the list):
  `⚠️ жду ответа: та же ли девушка` + accordion (`Паспорт совпал с карточкой №… — проверь и
  вернись: «да, она» или «нет, другая»`). Set by `IDENTITY_CHECK_PENDING`, cleared by the next
  `CONTACT_LINK_SUSPECTED` (confirmed True/False) for the same pair.

### 4.4 advisor_context + report (№4)

`_EVENT_RENDERERS` gains the five new types (came / no-show / collected+deviation count /
lab message with its text / messages-seen skipped); `HistoryScope.LAB` allow-list gains
`LAB_MESSAGE` + `ANALYSES_COLLECTED` (its own uploads + Q&A — never routing);
`_render_current_state` analyses part reflects came/waiting. Report funnel
(`event_query`/`detailed_rows`): `ANALYSES_COLLECTED` counts as the analyses-stage success
(today keyed on `ANALYSIS_SUBMITTED`), `LAB_NO_SHOW` as a no-show; `_ChainBuilder` gains the
registry rows (one method + one line each, per the 1c refactor).

### 4.5 D5b — ACTIVE stage through the dialog (№5)

`submenu_handler.on_analyses_stage`: the ACTIVE branch now also enters `enter_producer_dialog`
(the brain sees the ACTIVE state + `came_on` in STATE/HISTORY and conducts: reschedule / close /
question / «что там у неё?»). DELETED: `analyses_submit.py`, `analyses_reschedule_flow.py`,
`analyses_cancel_flow.py`, `render/sub_analyses_waiting.py` + their templates/callbacks/tests
(relocation completeness: `grep -rn` each module name at Plan — callers, drift-lock `_SCOPE`
tuples, content-filter registrations, CANCEL StateFilter locks). The `ANALYSIS_SUBMITTED` writer
disappears with `analyses_submit` (the fold branch stays read-compat).

### 4.6 Manager MCP tools (№6) — same file, same seatbelt style as 1c

All gated `surfaces={MANAGER_ANALYSES}`, `roles=∅`; every closed set re-validated in code;
`ToolContext.confirmed` required for writers (№16):
- **`reschedule_send`** — args `contact_id`, `new_date` (ISO), optional `full_ru/full_uz`.
  CODE: fold must be ACTIVE (else `refused:`); resolve the ACTIVE `send_id`;
  `LabDispatcher.cancel_send(send_id, reason="rescheduled")` (board card → «Перенесено», topic
  deleted — lab side keeps the row as history); `LabDispatcher.create_send(...)` reusing the
  stored program/lab/passport; write `SENT_TO_LAB` (new send_id, `is_retake` per fold,
  `supersedes_send_id`); the brain's accordion MUST carry the history line.
- **`close_send`** — args `contact_id`, `close_date?`, `full_ru/full_uz` (mandatory — refusals
  are always written). CODE: fold ACTIVE **or** CLOSED by `lab_no_show` (the resolve-after-red
  path); when a live send exists → `cancel_send(reason="closed_by_manager")`; write
  `ACTION_CANCELLED(kind=analysis, reason_code=no_show, supersedes_send_id)`.
- **`deliver_to_topic`** — args `contact_id | None` (None = general), `text_uz` (brain-translated),
  optional echo `text_ru`. CODE: resolve the girl's ACTIVE/latest send topic via
  `LabDispatcher.deliver(send_id|None, text_uz, file_ids)` — girl-with-send → her topic (created
  on demand), no send / general → the lab's «❓ Общие вопросы» topic; message prefixed with the
  manager's name only; media from the dialog (captured file_ids) pass through as-is; write
  `LAB_MESSAGE(direction="manager")`. `lab_partners.language` becomes the translation target the
  brain is told (first non-`uz` partner later needs zero code).
- **`mark_messages_seen`** — args `contact_id`, `section` (`analyses` now). CODE: write
  `PARTNER_MESSAGES_SEEN(up_to_event_id=max unseen id)`. Deliberately NOT confirm-gated (a read
  acknowledgement, harmless mid-dialog).

`LabDispatcher` (port) gains `cancel_send` + `deliver`; the lab adapter implements them over
`SendService`/`BoardService`/topic machinery. Migration `lab/005`: `lab_sends.status` gains
`cancelled` (additive enum value; text column).

### 4.7 Q&A — lab side + delivery (№7)

- **Manager → lab:** №6 `deliver_to_topic`. The question is posted as a normal topic message.
- **Lab → manager:** a topic/general TEXT message from a whitelisted operator enters the lab
  dialog adapter (№9): the operator's raw text → the lab brain cleans it → **confirm in Uzbek**
  (`[✅][✏️][◀]` — the composer confirm is in the SENDER's language so the lab can verify) → on ✅
  the brain translates (RU+UZ both stored), the sink writes
  `LAB_MESSAGE(direction="lab", text_uz, text_ru, file_ids, reply_to_event_id?)`, drafts+confirm
  are deleted from the topic (collapse policy = leave only the final message). A native
  Telegram reply binds an answer to its question — mechanically: `deliver_to_topic` records the
  POSTED topic `message_id` in its `LAB_MESSAGE(direction="manager")` payload; a lab reply's
  `reply_to_message.message_id` resolves back to that event (`reply_to_event_id`), so the
  manager-side render/brain can pair Q↔A deterministically. A no-reply message is a free note.
- **Manager reads through the brain** (№8): HISTORY carries `lab_message` lines verbatim; the
  producer rules instruct the brain to open with unread partner messages when present and call
  `mark_messages_seen` after surfacing them.

### 4.8 💬 read-model + badges (№8)

Unseen(contact, section) = `LAB_MESSAGE(direction="lab")` events with `id >` the last
`PARTNER_MESSAGES_SEEN.up_to_event_id` (per section). Computed in the fold (card) and by one
aggregate SQL for the list page / tab count (count of assigned girls with unseen > 0 — same
query window as the list fetch; no Redis state, restart-proof by construction). Index support
(Gemini-review F5): a `potential`-namespace migration (that project owns `candidate_events`)
adds a PARTIAL index
`(contact_id, id DESC) WHERE event_type IN ('lab_message','partner_messages_seen')` — the two
message types are a thin slice of the event stream, so the aggregate never scans girls' full
histories (database.md #1: index every WHERE column; additive migration). Badges:
- tab row: `[💎 💬3]` — label suffix on the existing `build_tab_row` button (layout stays ONE row
  of three — the archive's 3-row idea is NOT taken; no new rows without need);
- list row: `N. 🤰 **Камила Каримова** 💬2` (suffix after the name, `💬` when 1);
- card: track-B button `🧪🥼🤒 💬2`; submenu: `🧪 💬` on the analyses button;
- dialog entry screen: code-rendered hint line «💬 есть ответ лаборатории — спроси меня».

### 4.9 Lab surface on the `brain_dialog` engine (№9)

- **Thread plumb (engine prerequisite):** `run_once`, `send_llm_text`, the busy-animation
  placeholder and `_send_banner` gain `message_thread_id: int | None = None`;
  `DialogTarget.thread_id` finally honored. Manager adapter passes None — behaviour-neutral.
- **Adapter `apps/lab/features/dialog/`:** seams → target = (group_id, thread_id);
  `dialog_key = f"lab:{thread_id}"` (session memory per topic); output_language = `"uz"`
  (force-uz); collapse policy = topic draft-cleanup (delete raw+confirm, keep the final message —
  no card anchor to edit, `render_anchor=None` branch); input feed = topic text messages from
  whitelisted operators (the guard already exists). Confirm = the composer ✅ (№7). The lab
  dialog's FSM busy states register their `ContentRule`s with the global content filter exactly
  like the manager adapter (checklist item — drift-locked by the existing content-filter test).
- **The file-intake pipeline is NOT migrated** (§2 п.8): `intake_file`'s operator one-shot,
  queue, retries, per-file replies stay as shipped. The engine serves text dialogs only.
- **ACTIVE-stage lab BOARD buttons stay** (пришла/не пришла confirm rows — LAB1 mechanics,
  untouched); what 1г adds lab-side is the sink call after each.

### 4.10 §9А(в) analysis-data fields (№10)

`Parameter` gains `ref_version: str | None` (as printed: form revision/date if visible),
`extraction_confidence: Literal["high","medium","low"] | None`, `needs_review: bool = False`
(code-derived: confidence == "low"); `Slot` gains `lab_source: str | None` (CODE fills from the
send's `lab_partners.name` — never a model arg). `record_analysis`'s `_RECORD_SCHEMA` gains the
two model-supplied fields; `slotting.py` threads them. FHIR mapping documented in the system spec
(Observation.valueQuantity ↔ value+unit; referenceRange.text ↔ reference-as-printed — free text
is legal per HL7; confidence has NO core FHIR field → ours is a custom extension by design;
package `fhir.resources` NOT added — models are the whole-catalog Pydantic graph, Reference
objects mismatch our int FKs; field NAMES follow it). Existing snapshots (no new keys) parse via
defaults — additive JSONB evolution (database.md §20).

### 4.11 Auto-classification at capture (№11)

`FileCaptureService.capture` step 5 (after the row insert, fire-and-forget, never blocks/parks):
1. hash-dedup: an existing categorized row with the same `content_hash` → copy its category, no
   model call;
2. else a Gemini-Flash classify call (the vision layer's flash model, neutral prompt, JSON
   `{category}`) → `FilesRepository.set_category`. New `FileCategory` members: `PASSPORT`,
   `ANALYSIS_FORM`, `MEDICAL_CONCLUSION`, `ULTRASOUND_VIDEO`, `RECEIPT`, `SCREENSHOT`, `OTHER`
   (add-member-first discipline). `llm_usage` row `purpose="classify"`. Bounded by the existing
   `GEMINI_VISION_SEMAPHORE`.

Supervision (error-handling §7 — Gemini-review F2): the task joins a module-level strong-ref set
with a done-callback that discards + logs failures — never a bare `create_task`. Failure levels
(F3): a per-file classify miss (model returned garbage / business-unreadable) stays WARNING
`file_classify_failed` + `unclassified` (labels are best-effort — F4 precedent, no topic noise);
an INFRA-level Gemini failure (APIError/auth/credit) is the vision layer's — it rides the №14
`vision:err:gemini:*` throttled error-topic escalation like every other vision call, so an
outage pages once, not per file.

### 4.12 Identity upgrade (№12)

- **`[[PHOTO: <telegram_file_id>]]` engine marker** (same structural family as `[[TOAST:]]`):
  when present, the engine sends `send_photo(photo=file_id, caption=body, reply_markup=…)`
  instead of text (caption ≤1024 → overflow falls back to photo + follow-up text message).
  **Code whitelist:** `search_identity` stashes the returned passport file_ids into the dialog
  FSM (`identity_photo_ids`, via the tool's request-scope access to state — the same pattern as
  `ToolSignals`); the engine drops a marker whose file_id is not whitelisted (logs
  `brain_dialog_photo_rejected`) — the model can never post an arbitrary file.
- **`search_identity` result** now returns per match: card №, name, DOB, ALL phones (the matched
  one flagged so the brain bolds it), the latest passport `telegram_file_id` (if any), owning
  manager + month, match keys. Matches whose pair has a refuted link
  (`CONTACT_LINK_SUSPECTED(confirmed=false)`) are EXCLUDED in SQL. Passport-key matches order
  first; phone-only matches are surfaced ONLY when no passport-key match exists (owner ladder).
- **Pending flow:** ✏️ + «подожди» → the brain wraps up with a confirm; ✅ → the (already
  confirm-gated) write tool `record_identity_pending` writes `IDENTITY_CHECK_PENDING`
  (payload `other_contact_id`, `matched_on`) → collapse → the ⚠️ card line (§4.3). Re-entry: the
  producer rules make the brain re-open the question first (it is in HISTORY).

### 4.13 Age gates (№13)

- `SURROGATE_AGE_MAX_INCLUSIVE: Final[int] = 40` beside the donor constant. The three dispatch
  writers (`send_to_lab`, `set_switch_program`, `reschedule_send`) refuse ANY program when
  `display_age > 40` («программы недоступны — ей 42») and donor programs when `> 31` (existing).
- **Card AGE_STOP mode:** `compute_card_mode` gains the age arm (needs the contact — signature
  extended; REJECTED keeps precedence). In AGE_STOP every action button renders red and answers
  the mode-guard popup («Ей 42 — программы недоступны»); ONLY Архив stays live (owner: no
  Передать). The mechanics reuse the existing finalized-mode guard (handlers.md §32).
- **Врач-2 red:** `_doctor_2nd_btn_style(kind, contact_age)` switches to
  `display_age(contact)` (DOB-first, anketa fallback — `libs/models/age.py`).

### 4.14 Vision infra-error escalation + unreadable factory (№14)

Per the hand-off's agreed spec (proposal 1), built in the SHARED vision layer:
- `DocumentFacts.infra_error: InfraErrorCause | None` (`gemini_api` / `gemini_blocked` /
  `claude_stream` / `credit` / `auth`; None = business-unreadable). Adapters set it in their
  APIError / blocked / stream / credit / auth branches; `DocumentFacts.unreadable(cause=None)`
  classmethod replaces the 9 duplicated construction sites (#4).
- `document_reader` message taxonomy → error topic: (1) Gemini down but Claude read it →
  throttled degradation notice; (2) Claude fallback broke → ERROR via `log_claude_error`
  (credit/auth = serious→instant); (3) both eyes down (dead-letter with cause) → ERROR
  «document not read: Gemini=<cause>, Claude=<cause>»; (4) both business-unreadable → WARNING
  only (F4 — no noise from blurry photos). Every line names surface + contact/file + source+cause.
- Throttle lifted into the vision layer: Redis `SET nx ex` keyed `vision:err:{source}:{cause}`,
  `ex=3600` — first hit fires instantly, repeats within the hour are suppressed.
- Kill-switch: the existing per-surface `NormalizerKillMiddleware` covers dialog surfaces; the
  vision path honors a `vision_kill` Redis flag checked at `DocumentReaderService.read` (returns
  unreadable(infra_error=None) + one throttled notice) — the cheap per-surface lever (§11–12).

### 4.15 GCS reconciliation (№15)

`ScheduledJob(id="gcs-reconcile", CronTrigger(minute=17))` (hourly, off-peak minute):
1. **Re-upload:** rows `gs_uri IS NULL AND created_at < now()-15min` (limit N per run) →
   `bot.get_file` → download to scratch → `BlobStore.put_file` → `set_gs_uri`; per-row isolation;
   Telegram-expired file_id → WARNING + skip (row stays as the honest record).
2. **Orphan sweep:** `list_blobs(prefix=f"{env}/", fields="items(name,generation),nextPageToken")`
   (one Class A page per 1000 objects — fractions of a cent; strongly consistent), diff against
   the `files.gs_uri` set (paged SQL); an object absent from the DB and older than 24h →
   `blob.delete(if_generation_match=<listed generation>)` — a concurrently re-written object 412s
   and survives. Deletes are free. Sync client stays in `asyncio.to_thread`; the SDK's
   `DEFAULT_RETRY` is the only retry (no stamina double-retry — error-handling §4 note).
3. `FileRef.size` is DROPPED — a field of the in-memory vision handle (`libs/vision/reader.py`
   dataclass), NOT a DB column; the `files.size_bytes` COLUMN stays untouched (no two-deploy
   concern — Gemini-review F1 clarification). The no-GCS read gap is closed by (1): the parked
   file's next poller attempt follows a successful re-upload.

Cadence (Gemini-review F7): the re-upload arm runs hourly (it unblocks parked reads); the orphan
sweep runs DAILY (04:17 Tashkent) — orphans are cosmetic cost, and a daily single-prefix listing
keeps the job O(bucket) once a day, not 24×. Scale note: if the bucket ever outgrows a nightly
listing, the sweep narrows to the newest `{env}/contact_*` prefixes by day; Storage Insights
stays rejected.

### 4.16 Producer seatbelts (№16)

- **`ToolContext.confirmed: bool = False`** (additive field). Both dialog adapters set it True
  ONLY on the ✅ `CONFIRMED` turn. Every producer WRITE tool (`send_to_lab`, `link_by_passport`,
  `set_switch_program`, `reschedule_send`, `close_send`, `record_identity_pending`) refuses with
  `error: not confirmed` when unset; read-only tools + `mark_messages_seen` + the lab intake
  tools (auto-commit surface by design — LOCKED «analyses auto-commit») are exempt.
- **`[[FACTS: {...}]]` confirm cross-check:** on a dispatch/reschedule confirm the brain appends
  one structural line with the cheap keys (`appointment_date`, `lab_id`, `program`); the engine
  strips + stashes it (like the toast). After a verified outcome the adapter compares the stash
  against the new `SENT_TO_LAB` payload; mismatch → `brain_dialog_outcome_mismatch` ERROR (topic)
  + the failure banner INSTEAD of the success collapse (the send happened — the banner says the
  card may not match what was confirmed and to re-open; no silent wrong-date dispatch). A missing
  FACTS line on a dispatch confirm → same ERROR path (contract violation, drift-locked in the
  brain-rules pin test).

### 4.17 Small debts (№17)

- Mig `conduit/005`: `contact_passports.contact_id` DROP NOT NULL, FK → `ON DELETE SET NULL`;
  new `original_contact_id bigint` (no FK) backfilled = contact_id and set on insert — a trashed
  girl's passports stay searchable (the return-from-trash duplicate is the identity layer's main
  catch); `identity_search` treats a NULL-contact passport row as a trash hit (resolved via
  `contacts_trash` by `original_contact_id`).
- `lab_partners.language` first reader = №6 `deliver_to_topic` / the brain's LABS block (the
  translation target stops being hardcoded `uz`). `panel` is already consumed by
  `registry_from_partners` (verified — no change).
- Send-row + `SENT_TO_LAB` two-transaction residual: unchanged (loud + duplicate-safe since 1c);
  the sink's idempotency keys now make a manual replay safe — full atomicity remains out of
  scope (documented).

### 4.18 Brains (№18) — drafted per dev-ai-brain; final text at Execute

- **`8-producer.md`:** D5b ACTIVE actions (reschedule/close/question — tool contract, when
  which); the accordion fact-sheet composition rules (program first line, lab, material facts,
  ALWAYS carry no-show/refusal, re-compose whole); the identity ladder + confrontation content
  (photo marker, ALL phones with the match bold, card №/DOB/manager lines); `[[FACTS:]]` on
  dispatch confirms; pending wrap-up; unread-first + `mark_messages_seen` duty; surrogate-40
  wording (the tool enforces).
- **lab-operator:** the dialog/composer mode (reply→clean→UZ confirm→✅; free note vs reply);
  its per-file intake protocol is NOT touched.
- **`dialog-output.md`:** `[[PHOTO:]]` + `[[FACTS:]]` contracts (structural lines, exact shapes)
  + the fact-sheet accordion rule.

### 4.19 Knowledge-sync (№19)

New `docs/system/apps/potential/lab-receive.md` (events, states, colours, badges) + updates:
`producer-dialog.md` (D5b, new tools, FACTS/PHOTO, confirmed flag), `lab-link.md` (both ports),
`apps/lab/intake.md` (§9А fields, sink), `general-board.md` (sink calls, cancelled status),
`vision-capture.md` (classification, escalation, reconcile, FileRef change); manager skill
(colours/deviations/💬/reactions in the dialog); `logging-events.md` registries both projects;
budget note — classification adds Flash volume (separate GCP bill; `llm_usage` slice per purpose).
**timezone.md registry row (rule-mandated same-change sync — Gemini-review F6):** the receive
render adds manager-facing day arithmetic (`came_on` → «ждём результат N дн.», idle dates) — all
via `business_today()`; timezone.md's own «keep in sync» clause REQUIRES a table row, applied at
Execute under the standing applied-sync exception (CLAUDE.md) and listed in the hand-off's
«⚠️ Owner — proposals» block as `applied-sync: …`.

## 5. Grill results (pre-mortem / red-team; mitigations bound into §4)

1. **Sink write fails after a lab click** → lab UI unaffected; ERROR → topic; idempotent key
   makes replay safe; accepted residual: no auto-replay job (manual recipe in the spec).
2. **Stale lab event for a superseded send** → `send_id` anchoring in the fold ignores it (D8#4).
3. **Double reschedule / double ✅** → throttle + `events_isolation` + `committing` window +
   `cancel_send` idempotent (already-cancelled → no-op) + `SENT_TO_LAB` carries `send_id`.
4. **The brain calls a write tool mid-dialog** → `ToolContext.confirmed` refuses (№16) — the
   1c gap closed in code, not prose.
5. **Confirm says the 5th, tool sends the 6th** → `[[FACTS:]]` cross-check → ERROR + honest
   banner; missing line = contract violation, same path.
6. **`[[PHOTO:]]` exfiltration** (model posts an arbitrary file) → code whitelist from the
   `search_identity` stash; rejected marker logs and falls back to text.
7. **Badge stuck / brain forgets mark_seen** → self-healing (next ask clears); the entry-screen
   hint is code-driven from the same read-model, so it never lies.
8. **Engine in a group topic** — keyboards on group messages are bot-owned (editable);
   whitelisted operators only (existing guard); `dialog_key` per topic prevents cross-send
   session bleed; thread plumb is additive (manager passes None — regression-safe).
9. **Deviations wrong/misleading** → values come from the operator-recorded parameters the lab
   already trusts (LAB2 CODE authority); `needs_review`/confidence (№10) marks shaky extraction;
   the original file stays the source of truth.
10. **Flash classification runaway cost** → hash-dedup + semaphore + fire-and-forget + separate
    GCP bill + `llm_usage(purpose="classify")` slice visible; failure never parks a file.
11. **Age-stop from a wrong anketa age** → passport DOB wins when present; the stop is
    render/mode-level (no data written) — fixing the anketa or reading the passport lifts it
    instantly; REJECTED precedence prevents mode flapping.
12. **Deleting manual flows breaks history renders** → folds keep every legacy branch
    (`ANALYSIS_SUBMITTED`, `ACTION_*`) — read-compat; only writers die.
13. **Prerequisite feasibility** — no new owner-side setup: GCS/Vertex live since 1a; the lab
    group + `lab_partners` seeding recipe shipped in 1c; dev video = local Bot API compose (LAB2c).
    Inversion: the guaranteed-failure moves (skip send_id anchoring; render badge from Redis
    state; migrate the intake pipeline onto the engine pre-deploy) are each explicitly avoided.

## 6. Self-review

Done 2026-07-05 (author, main context). Duplication — receive renders reuse every existing
mechanism (winner line, idle line, ListExpandable, mode-guard, retake path); the one new render
primitive is the pending-identity line (justified: no existing surface can carry it). Bottleneck —
the aggregate unseen SQL joins the list query (one indexed pass; no per-row queries). Contradiction
check — «lab no-show auto-closes» supersedes archive D5 (recorded in the header + §2.1);
`ANALYSIS_SUBMITTED` writer removal vs fold read-compat reconciled (§4.2/§4.5); tab badge keeps
ONE row (archive 3-row idea explicitly not taken — §4.8). Scope — 19 numbered changes is the
owner-fixed 1г scope; the intake-pipeline narrowing (§2.8) is flagged for the owner rather than
silently decided. Unproven assumptions eliminated: fhir shape + GCS listing/delete semantics
verified by cited research; caption-1024 fallback specified; `contact_passports` trash behaviour
decided (§4.17), not deferred.

**Gemini cross-review (2026-07-05, full doc + verbatim rules + honest self-review) — 7 findings,
each verified by evidence:** CONFIRMED + applied — F2 (fire-and-forget classification lacked the
§7 supervision spec → strong-ref set + done-callback, §4.11); F3 (classify-failure severity split
clarified: per-file miss = WARNING per the F4 precedent, INFRA failure rides the №14 escalation,
§4.11); F5 (the unseen aggregate had no index — partial index on the two message event types
added to mig `conduit/005`, §4.8); F6 (timezone.md registry row was deferred → now a same-change
applied-sync item, §4.19); F7 accepted as tuning (orphan sweep hourly → daily, §4.15). REFUTED by
code — F1 (`FileRef.size` is an in-memory dataclass field, not a DB column — no two-deploy issue;
wording clarified in §4.15); F4-dirs (migrations `lab/`/`conduit/` ARE registered namespaces in
`db/migrate.py::MIGRATION_NAMESPACES` since LAB1/1a — the reviewer saw only the rules excerpt).

## 7. Out of scope

Doctor surface + auto-transition analyses→doctor (Conveyor-2; the girl idles at `💤 ✅ 🧪` until
then — manager drives the doctor manually via existing buttons) · money/purchase control
(Conveyor-3) · re-take/«Другое» beyond the existing retake path (Conveyor-4) · pgvector /
similar-case search (§9А(д), future «ИИ-вердикт») · perceptual video hash (F7 roadmap) ·
Uzbek-MT quality (separate roadmap design) · automatic sink replay job · `managers.lab_id`
column DROP (post-big-bang) · Storage Insights inventory reports (rejected — overkill).
