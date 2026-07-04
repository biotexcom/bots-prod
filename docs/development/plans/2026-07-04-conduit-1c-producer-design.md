# Конвейер-1в · Producer (D1–D4) — design

> Date: 2026-07-04 · Status: DESIGN (owner-approved overview 2026-07-04; full doc below).
> Phase 1в of Conveyor-1 (hand-off `docs/development/handoff/conduit.md`). Foundation
> `2026-07-02-conduit-0-foundation-design.md` is the SOLE source of truth for cross-cutting
> decisions; the old unified design §4.2/§4.3 is ARCHIVE mechanics reference only — where they
> conflict, the foundation and THIS doc win (notably: NO program buttons, NO `✍️` button, NO
> calendar — the brain conducts).

## 1. Problem

**Context.** The 🧪 producer today is button-driven (program-choice screen → calendar picker →
`ACTION_SCHEDULED` event) and entirely disconnected from the lab: `lab_sends` has no
`contact_id`, nothing in production calls `SendService.create_send`, and no passport is ever
read. The foundation (pivot #1) demands a brain-conducted manager surface: the manager types or
drops a passport photo, the `manager-operator` brain (surface `MANAGER_ANALYSES`, registered in
1b) works out the rest and dispatches through its own MCP tools.

**Decision drivers.** Brain-as-conductor (no code-driven action choice before the brain) ·
MCP-vs-code split (code keeps only deterministic seatbelts) · no cross-project imports (the only
seam is `libs/lab_link`) · additive-only DB · reuse (engine `run_once`/animation/banners,
capture, vision, fold) · lab side keeps working untouched until 1г · big-bang master validation
(transitional inconsistencies on `master` are invisible to prod).

**Success criteria.** A manager can, in one dialog: state the program in text, drop a passport
photo (read by Gemini via `read_file`), confirm identity (screens A/B), give the date in text,
optionally add a lab note — press ✅ once — and a lab board card appears in the lab group with
the passport, panel and date, while the manager card shows the same `🟡 🧪 <date>` line it shows
today. The contact carries DOB + a passport list; a suspected duplicate is recorded as a link
event; the 3 new MCP tools are visible ONLY to `MANAGER_ANALYSES`; `lab_partners` fully replaces
the config registry with every lab test green; `conductor.md` is attached to both brains; full
suite green.

**Out of scope (→ §7).** Everything after dispatch: receive sink, deviations, 💬 badge, Q&A
composer, `deliver_to_topic`, manager reactions on an active send, lab-engine migration onto the
new dialog engine (all 1г); doctor tables (Conveyor-2).

## 2. Decision

The interaction model, question discipline, confirm frame and formatting vocabulary were closed
with the owner in this Design session (2026-07-04):

- **No action buttons at all.** The 🧪 surface = header + bold **«Напиши, что сделать, или задай
  мне вопрос»** (uz: «Nima qilish kerakligini yozing yoki savol bering») + a single `[◀ Назад]`.
  The manager writes free text / drops photos; the brain conducts.
- **Question discipline.** The brain collects ALL missing points into ONE message, never a
  sequential interrogation. Two classes with FIXED semantic markers: **❓ mandatory** (missing
  program/passport/date, ambiguity; **⚠️** variant when the input contradicts HISTORY) — the flow
  stands until answered; **💬 optional** (e.g. a lab note) — may hang on the confirm card and be
  ignored; ✅ proceeds without it. The manager may answer everything in one message.
- **Confirm frame = boundaries, not a template.** The brain composes the confirm text itself: a
  full verifiable statement of what will happen, each fact on its own line, **bold** for the key
  parts, emoji per line at the brain's own choice (only ❓/💬/⚠️ are fixed markers), nothing
  invented, nothing lost, the manager's language; code renders the standard three buttons
  `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]` (LOCKED convention).
- **Lab note: the brain never rituals “хотите что-то написать лаборатории?”.** If the manager's
  input contains a note — it shows on the confirm (sender's language), is translated to UZ after
  ✅ and rides on the lab board card; absent — nothing is asked (💬 may hang once on the confirm).
- **Payload fields are `full_ru`/`full_uz` ONLY** (no `short_*` — writers dropped them; readers
  keep the legacy fallback). Empty `full_*` = no ▸ accordion; the brain decides editorially
  (trivial/technical → no accordion; material → accordion), same rule as treatment/reschedules.
- **One Claude→Telegram formatting mechanism** for brain replies, confirm texts AND card
  accordions: `md_to_telegram_html` extended with links; vocabulary in shared brain rules.

**Engine choice (options weighed, owner picked B):**
- ~~A — graft photo+MCP mode into `text_input_cli.py`~~ — that module implements the INVERSE
  control flow (code supplies ACTION → one-shot normalize → code saves); grafting the conductor
  in = two régimes in one 655-line module, risk to ~20 live flows.
- **B — new `libs/flows/brain_dialog.py` conductor engine (CHOSEN)** — clean engine with six
  parameterized seams so the LAB adopts it later as an extension; existing text flows untouched;
  low-level pieces (`run_once`, animation, banners, `md_to_telegram_html`, kill-middleware,
  content-filter) reused as-is.
- ~~C — rewrite `text_input_cli` into the conductor now~~ — ~20 flows + tests blast radius;
  foundation §17 forbids rewriting shared machinery in later phases.

No weighted matrix: one dominant criterion (blast-radius containment while the conductor model
is proven on ONE surface) decided it; the owner confirmed B and fixed the lab-migration timing
(engine seams now, lab adapter in 1г).

## 3. Changes — overview (owner-approved 2026-07-04)

| № | What changes | Where |
|---|---|---|
| 1 | `brain_dialog` conductor engine (entry screen, free input loop, ❓/💬/⚠️ rendering, confirm buttons, 6 lab-ready seams) | `libs/flows/brain_dialog.py` (NEW) |
| 2 | Dialog-collapse shared feature (edit last bot msg → fresh card, bulk-delete rest, update Redis anchor) | `libs/flows/dialog_collapse.py` (NEW) |
| 3 | `md_to_telegram_html`: add `[label](url)` links; route ▸ accordions through the converter | `libs/telegram/markdown_html.py`, `render/full_text_block.py` |
| 4 | Producer rewrite: 🧪 tap (EMPTY/CLOSED + retake entries) → brain dialog; program screen + calendar deleted; ACTIVE stage untouched till 1г; total capture of manager files | `apps/potential/features/potential_pipeline/` |
| 5 | 3 MCP tools `send_to_lab` / `link_by_passport` / `set_switch_program` (+ open `read_file` to `MANAGER_ANALYSES`); donor invariant + no-second-active-send in CODE | `apps/potential/mcp_producer_tools.py` (NEW), `libs/llm/mcp/tools/read_file.py` |
| 6 | New event `SENT_TO_LAB` in `candidate_events`; `compute_analyses` folds it as the ACTIVE line (card render unchanged) | `apps/potential/models/enums.py`, `services/track_state/compute_analyses.py` |
| 7 | Passport data model: `contacts.date_of_birth` + `contact_passports` table + apply-passport code + MRZ check digits | mig `call_bot/018`, `libs/core/mrz.py` (NEW), `apps/potential/services/` |
| 8 | Identity discover-and-link: read-only MCP tool `search_identity` (indexed query over contacts + trash by №/DOB/phone); auto-link ONLY on full №+ФИО+DOB match; screens A/B via brain; `contact_link_suspected` event | `apps/potential/mcp_producer_tools.py`, `apps/potential/services/identity_search.py` (NEW) |
| 9 | `lab_partners` (+ operator whitelist) replaces `LAB_REGISTRY` config + `LAB__*` identity env + `role='laboratory'` + `managers.lab_id` usage | mig `call_bot/019`, `apps/lab/`, `libs/core/lab_registry.py` (DELETED) |
| 10 | `libs/lab_link` port `LabDispatcher`; adapter in `apps/lab` over `create_send`; `lab_sends.contact_id` column | `libs/lab_link/` (NEW), `apps/lab/adapters/` (NEW), mig `lab/003` |
| 11 | Brains: attach `conductor.md` (manager + lab-operator retrofit) + refine it; new shared rules (confirm frame, ❓/💬/⚠️, formatting vocabulary); manager producer rules; dedupe lab-operator wording | `ai/common/rules/`, `ai/surfaces/potential-normalizer/` |
| 12 | Vision parser hardening: `raw_decode`-first in `parse_document_reply` (spike finding) | `libs/llm/engine/document_reader.py` |
| 13 | Knowledge-sync: system specs, manager skill, logging-events registry, trace logs | `docs/system/`, `ai/surfaces/qa-assistant/` |

## 4. Detail

### 4.1 `libs/flows/brain_dialog.py` — the conductor dialog engine (№1)

One engine for every operator dialog surface; 1в ships it with the manager adapter, 1г migrates
the lab onto it. It composes EXISTING pieces — `ClaudeProcessManager.send(tool_context=…)`,
`run_once` + busy animation, `ClaudeBannerTemplates.classify_error` → `log_claude_error`,
`send_llm_text`/`md_to_telegram_html`, `NormalizerKillMiddleware` (the manager dialog runs on the
same `NormalizerProcessManager` Dishka key) — and owns only the loop.

**The six seams (lab-ready by construction; dataclass `BrainDialogConfig`):**
1. `target` — where messages go: `chat_id` + optional `message_thread_id` (manager DM = user
   chat; lab later = group+topic).
2. `dialog_key` — session/memory key (manager = `telegram_id`; lab later = topic/send). Feeds
   the engine's FSM scratch and `ClaudeProcessManager` memory (namespace comes from
   `SurfaceConfig.memory_namespace`).
3. Language — inherited from `SurfaceConfig.output_language` (`None` = per-UI-lang → the engine
   prefixes `OUTPUT-LANGUAGE:` like today's flows; `"uz"` later = lab's force-uz).
4. Confirm policy — brain-side (conductor step 5: the surface defines what commits without a
   confirm); the ENGINE only renders the three buttons whenever the brain's reply is a confirm.
5. `collapse` — a `CollapsePolicy` callback pair: `render_anchor()` (what the last bot message is
   edited INTO — the manager's fresh main card) + which Redis anchor to update (§4.2).
6. Input feed — the engine consumes a normalized inbound item (`text` | `file(file_id, mime,
   kind)`); the manager adapter feeds it straight from aiogram handlers, the lab adapter (1г)
   from its intake queue.

**Mechanics (manager adapter):**
- **Entry** (from the track-B submenu, §4.4): render the entry screen — `build_subcard_header`
  (name / age+city / 🎯 program) + bold «Напиши, что сделать, или задай мне вопрос» in «» + one
  `[◀ Назад]` — and set FSM `BrainDialogSG.in_dialog`. Entry runs the `leave_claude_surface`
  catch-all (kill stray runner, clear stale session memory) exactly like today's flows.
- **Inbound message** while `in_dialog`: append the manager's msg id to `dialog_msg_ids`; if a
  photo/document — total capture FIRST (§4.4), then feed the brain with
  `ToolContext(surface=MANAGER_ANALYSES, file_id=<captured telegram file_id>, …)`; busy
  animation; the reply is streamed exactly like `_normalization_task` (busy-state window,
  transition-before-send, banner keyboard on errors — same recoverable/fatal split).
- **Reply rendering:** the brain's markdown goes through `md_to_telegram_html`. If the reply is a
  **confirm** the engine appends the three buttons; a ❓/⚠️ (mandatory) reply gets `[◀ Отмена]`
  only; typed input stays OPEN at all times (no `waiting_llm_review` lock — the uniform-✏️ rule
  is superseded ON THIS ENGINE: writing text = correcting/continuing, pressing ✏️ merely removes
  buttons as visual acknowledgement).
  *Confirm detection is structural, not text-parsing:* the brain ends a confirm with the
  sentinel line the engine strips (same `strip_confirm_line` idea) — final shape fixed at Plan
  from the brain-rules draft (§4.11); the engine must NEVER guess by regexing free text.
- **✅ Подтверждаю:** the engine FIRST transitions out of `in_dialog` into a `committing` FSM
  state (handlers.md §33 discipline — state change BEFORE business logic; a repeat ✅ hits a
  void handler; `events_isolation` + throttle guard the race), THEN sends the brain one
  `CONFIRMED` turn; the brain calls its MCP tool(s) (`send_to_lab` / `link_by_passport` /
  `set_switch_program`). **Code seatbelt — verified against the DB, not the model:** after the
  ✅-turn the engine re-fetches the fold and checks the EXPECTED outcome (e.g. the analyses
  stage became ACTIVE / the link event exists). Outcome absent → error banner +
  `logger.error` (error topic) — a confirmed-but-not-committed dialog can never end silently;
  outcome present → success even if `ToolSignals` was not set (signals drive only the toast,
  never the verdict — Gemini-review F7). On success → dialog-collapse (§4.2) → the manager is
  back on the fresh main card; toast «✅ Отправлено в лабораторию».
- **✏️ Исправить:** strips buttons, nothing else (input already open). **◀ Отмена / Назад:**
  delete the dialog messages, `state.set_state(None)`, re-render the track-B submenu (CANCEL →
  source convention); nothing saved.
- **Content filter:** `BrainDialogSG.in_dialog` registers `ContentRule(allowed={text, photo,
  document})` (photo = passport; document = passport scan/PDF). Busy window keeps today's
  «❗Дождитесь…» rule.
- **Restart-safety:** `dialog_msg_ids`, `entry_msg_id`, `contact_id`, `last_file_id` live in
  FSM (Redis); the Claude session lives in `RedisSessionStore("norm")` — a bot restart
  mid-dialog loses nothing (state rule, CLAUDE.md). Two-store split (§35) honored: the ENTRY
  handler copies `contact_id` from `RedisPotentialSession.opened_contact_id` into the FSM flow
  scratch (the sanctioned flow-entry write); card DISPATCH keeps reading the session.
- **Logging:** `brain_dialog_started` / `brain_dialog_turn` (full prompt + full reply — trace per
  foundation §16) / `brain_dialog_confirmed` / `brain_dialog_cancelled` / `*_completed`, all with
  `manager_id`/`contact_id`/`flow_run_id`; raw button/message capture stays with
  `BehaviourLogMiddleware` (no double-logging).

### 4.2 Dialog-collapse (№2) — `libs/flows/dialog_collapse.py`

The standard ending of EVERY brain dialog from now on (owner 2026-07-04):
1. **Edit the LAST bot message into the fresh anchor** (the re-rendered main card with its
   keyboard) — the screen never “jumps”; bots can only edit their own messages, hence “last BOT
   message”.
2. **Bulk-delete every other dialog message** — the manager's inputs AND the bot's intermediate
   replies (`delete_messages` in chunks of 100, suppressing
   `TelegramBadRequest`/`TelegramNotFound` — the /start pattern).
3. **Update the Redis anchor msg-id** (`RedisPotentialSession` main-message id) so every
   subsequent tap lands on the live message — without this the next flow edits a dead msg_id.
4. The FSM scratch is cleared; the manager continues from the card immediately.

Failure tolerance: a failed delete logs `warning` (cosmetic); a failed EDIT falls back to
send-fresh-card + delete-old (the `repost_main_card_fresh` fallback) so the manager always ends
on a live card.

### 4.3 Markdown bridge extension (№3)

`md_to_telegram_html` gains **links**: `[label](url)` → `<a href="…">` for `https://` and
`tg://user?id=` only (escape label; reject other schemes — injection guard). Hashtags need no
code (clients auto-render `#tag` blue+tappable). `format_full_text_block` routes the accordion
body through `md_to_telegram_html` instead of bare escaping, so **bold**/_italic_ work inside
`<blockquote expandable>` — this touches every existing accordion render; the converter's
escape-first property keeps old plain-text payloads byte-identical (self-check at Plan: a
property test asserting md-less text passes through unchanged).

### 4.4 Producer feature rewrite (№4)

- **Dispatch change** (`submenu_handler.on_analyses_stage`): EMPTY/CLOSED_* → enter the brain
  dialog (anketa-completeness popup guard stays). ACTIVE → the existing waiting sub-card,
  UNCHANGED until 1г (its 🟢 Сдала / 📅 / ❌ flows keep working: they anchor on
  `appointment_event_id`, which `SENT_TO_LAB` provides, §4.6).
- **Deleted:** `program_choice.py` (screen + handlers + templates), `analyses_picker.py`
  (calendar producer entry). Production callers verified this session (grep): ONLY
  `submenu_handler.py` (initial entry) + `program_choice.py`'s own [❓ Другое] branch (the
  retake path — `is_retake` computed from CLOSED_* kinds). The `analyses_picker` docstring's
  «sub-treatment [🧪 Пересдача] button» is STALE — no such production caller exists. A retake
  in the new model = the same brain dialog (the brain sees the CLOSED analyses stage in
  HISTORY; passport freshness ~2 months: reuse → ask only the date; stale → ask a fresh
  photo). Test callers to delete/replace: `test_program_choice*.py` ×3. Relocation
  completeness: re-grep `enter_analyses_picker|enter_program_choice` at Plan — every caller +
  test + drift-lock.
- **Total capture (foundation §10):** every photo/document the manager drops in the dialog goes
  through `FileCaptureService` (one `files` row + GCS blob, `source=MANAGER`,
  `category=UNCLASSIFIED`) BEFORE the brain sees it; `ToolContext.file_id` carries the captured
  Telegram file_id so `read_file` resolves the `FileRef` from the row (1a D1 pattern). Capture
  failures park the file exactly like the lab path (never lost — `telegram_file_id` persists).
- **Program with no age gate change:** the donor invariant moves fully to the code seatbelt
  (§4.5); the brain refuses donor in TEXT (its rule) but the tool re-checks.

### 4.5 The producer MCP tools (№5 + №8) — `apps/potential/mcp_producer_tools.py`

Four tools: three writers (`send_to_lab`, `link_by_passport`, `set_switch_program`) + one
read-only (`search_identity`, №8). Template `apps/lab/mcp_tools.py` (self-registering file,
imported from the producer's provider — zero edits elsewhere). All four: `roles=frozenset()`,
`surfaces=frozenset({Surface.MANAGER_ANALYSES})`. `read_file` gains `MANAGER_ANALYSES` in its
surface set (passport reading; the shared `GEMINI_VISION_SEMAPHORE` already bounds concurrency).

**Where the brain learns the available labs (routing, foundation §9 — the model proposes, the
manager confirms):** the dialog's first turn carries labelled blocks — HISTORY = the existing
`build_advisor_context` output (which the §4.6 audit teaches to render `SENT_TO_LAB`), STATE =
the card fold summary + the ACTIVE `lab_partners` rows (id, name, address) + today's date
(`business_today()`, Tashkent — same clock discipline as every flow), INPUT = the manager's
message. `lab_id` in `send_to_lab` comes from that STATE, shown on the confirm.

- **`send_to_lab`** — args: `contact_id`, `lab_id`, `program` (`surrogate|surrogate_donor|donor`),
  `appointment_date` (ISO), `passport_id` (the `contact_passports` row being sent),
  `note_uz` (optional, already translated by the brain), `full_ru`/`full_uz` (optional ▸ text).
  CODE inside the tool (deterministic seatbelts, judged by nobody):
  1. refuse if the contact already has an ACTIVE analyses stage (no second active send);
  2. donor invariant: `program` contains donor AND passport-derived age > 31 → refuse with the
     reason (the brain relays it);
  3. resolve the lab from `lab_partners` (active), call `LabDispatcher.create_send(…)` (§4.10),
  4. write `SENT_TO_LAB` (§4.6) in the same flow; idempotency: the event carries `send_id`; a
     retried tool call is blocked by seatbelt 1 (the first call created the ACTIVE stage).
  Returns `send_id` + a one-line result; sets `ToolSignals` so the handler's toast fires.
- **`link_by_passport`** — records the identity outcome after the manager's confirm: args
  `contact_id`, passport fields (surname/given/patronymic AS PRINTED, `dob`, `passport_no`,
  `doc_type`, `mrz` nullable), `linked_contact_id` (nullable — the screen-B confirmed match),
  `confirmed_same_name` (screen-A outcome). The photo reference is NEVER a model arg
  (1a principle): the dialog keeps the last captured passport's file id in FSM
  (`last_file_id`) and the adapter supplies it via `ToolContext.file_id` on every turn — the
  tool reads `ctx.file_id` to fill `contact_passports.telegram_file_id` + the `files` row FK
  (Gemini-review F4). CODE: insert into `contact_passports`, apply passport to the contact (name + DOB; age now DERIVED from DOB when
  present — display only, the anketa `age` column stays for passport-less contacts), run the MRZ
  check digits (`libs/core/mrz.py` — document number / DOB / expiry / composite per ICAO 9303;
  a mismatch does NOT block, it returns a ⚠️ warning line the brain must show on the confirm),
  write `contact_link_suspected` when a link was made. NO merge — append-only link only.
  **Returns `passport_id`** (the new `contact_passports` row id) — the brain passes it to
  `send_to_lab`. **Tool order on the single ✅-turn is fixed in the brain rules:**
  `link_by_passport` FIRST (persist + apply the passport, get `passport_id`), THEN
  `send_to_lab`; the engine's DB-outcome seatbelt (§4.1) checks the FINAL expected outcome
  (the dispatch), so a half-completed turn (passport saved, send failed) surfaces as the
  error banner while the passport row safely stays (append-only, reused on retry).
- **`set_switch_program`** — args `contact_id`, `program`, optional `full_ru`/`full_uz`. CODE:
  the same donor-age seatbelt; writes through the existing `ProgramTypeSetter` path (behaviour
  identical to today's `pending_program_type` apply).

**Identity search = a FOURTH, read-only MCP tool `search_identity`** (Gemini-review F3: a
libs-side auto-trigger would cross the project boundary; the brain conducts instead —
foundation §3). Owned by potential, same surface gate. Args: `passport_no`, `dob`, optional
phone. CODE (`identity_search.py`): one indexed query over `contacts` + `contacts_trash` +
`contact_passports` by exact `passport_no`, exact `dob`, and normalized phone; returns the
candidate rows (id, name, dob, matched keys) as the tool result. The brain's producer rules
REQUIRE calling it right after every successful passport read. The LADDER: full `№+ФИО+DOB`
match → the brain auto-links (states it on the confirm); any partial match → the brain MUST
show screen B («та же девушка?»); the A-check (passport name vs card name) is the brain's own
judgment, transliteration-tolerant (spike: Uzbek-Latin vs English page vs MRZ differ; card
names are Cyrillic — byte-equality is never used).

### 4.6 Event & fold (№6)

New `EventType.SENT_TO_LAB = "sent_to_lab"` (foundation §9 name list). Payload: `send_id`,
`lab_id`, `program`, `appointment_date` (ISO), `is_retake`, `passport_id`, optional `full_ru`/
`full_uz` (the brain's editorial ▸ text — empty = no accordion), optional `note_uz`.
`compute_analyses` handles it EXACTLY like `ACTION_SCHEDULED(kind=analysis)`: `chain.start(ev.id)`,
state → ACTIVE with `appointment_date` + `appointment_event_id=ev.id` + the payload `full_*`.
Consequences: the card line renders `🟡/🟠 🧪 <date>` with today's renderer (zero render change);
the transitional manual flows (submit/reschedule/no-show) keep working — they chain on
`previous_event_id = appointment_event_id`. `_row_to_event` readers elsewhere skip unknown types
(back-compatible read, foundation §8).

**Other `ACTION_SCHEDULED` consumers (audited this session — Gemini-review F6):** two sites
filter by `ACTION_SCHEDULED(kind)` and MUST learn `SENT_TO_LAB` or the brain-dispatched send is
invisible there: (a) `services/advisor_context.py:114` — renders scheduled events into the
HISTORY block (this feeds the producer brain ITSELF — without it the brain cannot see its own
dispatch); (b) `services/report/event_query.py` + `report/detailed_rows.py` — the analytics
funnel counts an analyses-stage start by `ACTION_SCHEDULED(kind=analysis)`. Both get an
explicit Plan task + tests. The per-stage folds for OTHER kinds (doctor/treatment/period/coke/
other) and the priority/sort/filter/finale layers read FOLDED states, not raw events —
unaffected (verified by grep).

### 4.7 Passport data model (№7) — migration `call_bot/018_passports_dob.sql`

```sql
ALTER TABLE call_bot.contacts ADD COLUMN IF NOT EXISTS date_of_birth date;
CREATE TABLE IF NOT EXISTS call_bot.contact_passports (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id        bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    surname           text NOT NULL,          -- AS PRINTED (verbatim zone)
    given_name        text NOT NULL,
    patronymic        text,
    dob               date,
    passport_no       text NOT NULL,          -- [A-Z]{2}\d{7}; format NOT enforced by CHECK (series unverified)
    doc_type          text NOT NULL,           -- id_card | booklet | international (reader's judgment)
    mrz               text,
    telegram_file_id  text NOT NULL,
    file_id           bigint REFERENCES call_bot.files(id),
    created_at        timestamptz NOT NULL DEFAULT now(),
    created_by        bigint NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contact_passports_no  ON call_bot.contact_passports (passport_no);
CREATE INDEX IF NOT EXISTS idx_contact_passports_dob ON call_bot.contact_passports (dob);
CREATE INDEX IF NOT EXISTS idx_contact_passports_contact ON call_bot.contact_passports (contact_id);
```
A passport LIST per contact (re-issue ≠ conflict); the newest row is “current”. Apply-passport
(code, inside `link_by_passport`): contact `name` ← «Фамилия Имя Отчество», `date_of_birth` ←
dob; displayed age = computed from DOB when present, else the stored anketa `age` (single helper
`display_age(contact)` in `libs/models` — BOTH projects render age; obzvon + potential renders go
through it — blast: `grep contact.age` at Plan). `libs/core/mrz.py`: pure functions (7-3-1 mod-10 per ICAO 9303, TD1+TD3 field spans) —
reimplemented (~10 lines; the reference lib is GPL-3.0, approach only).

### 4.8 Identity search (№8) — covered in §4.5; adds only the event

`contact_link_suspected` payload: `other_contact_id`, `matched_on` (`passport_no|dob|phone`
array), `confidence` (`exact|partial`), `confirmed` (bool — screen-B ✅), `passport_id`.
Append-only; corrections are compensating events; NO merge, NO history blending (future
identity-layer seeds, foundation §9).

### 4.9 `lab_partners` split (№9) — migration `call_bot/019_lab_partners.sql`

```sql
CREATE TABLE IF NOT EXISTS call_bot.lab_partners (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text NOT NULL,
    address         text,
    language        text NOT NULL DEFAULT 'uz',
    group_id        bigint NOT NULL,
    board_topic_id  bigint NOT NULL,
    panel           text NOT NULL DEFAULT '',
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS call_bot.lab_partner_operators (
    lab_id       bigint NOT NULL REFERENCES call_bot.lab_partners(id) ON DELETE CASCADE,
    telegram_id  bigint NOT NULL,
    added_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (lab_id, telegram_id)
);
DELETE FROM call_bot.managers WHERE role = 'laboratory';   -- dev/LAB rows only; prod has none
```
- **Registry**: `LabProvider.registry` reads `lab_partners` (APP scope, at startup — the board
  router already builds from the container asynchronously). `LabConfig` dataclass moves INTO
  `apps/lab/config.py` (only lab code uses it); `libs/core/lab_registry.py` is DELETED.
- **Auth**: `lab_surface_allowed(manager, lab_id)` → `is_lab_operator(telegram_id, lab_id)`
  against `lab_partner_operators` (+ owner bypass via the managers row). `ManagerRole.LABORATORY`
  enum member is REMOVED (rows deleted above; `Manager.lab_id` field removed from the model;
  the `managers.lab_id` COLUMN stays in place, dead — dropping it is a post-big-bang cleanup
  migration, honoring database.md §19).
- **`.env`**: `LAB__LAB_ID/NAME/GROUP_ID/BOARD_TOPIC_ID/PANEL/OPERATOR_TELEGRAM_ID` are removed
  from lab identity (stay: `LAB__BOT_API_BASE_URL`, `LAB__BOT_API_WORK_DIR` — infra, not
  identity). Seeding a lab = an INSERT (dev: `run_seed`; prod: ops recipe in the system spec) —
  adding a lab needs NO migration and NO deploy (foundation §9/§15).
- **Blast radius (verified this session):** code — `send_service`, `board_service`,
  `intake_queue_poller`, `topic_sweep_source`, `board/__init__` (gate), `lab_intake_service`
  (`role=LABORATORY` site), `apps/lab/config.py`, `libs/core/lab_registry.py`,
  `libs/models/manager.py`, `libs/models/enums.py`; tests — 9 files
  (`tests/libs/test_lab_registry.py`, lab board `test_handlers`, `test_config`,
  `test_lab_providers`, `test_send_service`, `test_intake_poller`, `test_topic_sweep_source`,
  `test_board_service`, e2e `test_intake_flow`) + every `role='laboratory'` fixture. Each site is a Plan task; a drift-lock greps that
  `LAB_REGISTRY`/`lab_registry` no longer exists outside git history.

### 4.10 `libs/lab_link` port (№10)

```python
class LabDispatcher(Protocol):
    async def create_send(self, *, contact_id: int, lab_id: int, program: str,
                          passport_file_id: str, passport_name: str,
                          appointment_date: date, note_uz: str = "") -> int: ...
```
`program` is typed by the PORT's OWN closed set — `type LabLinkProgram =
Literal["surrogate", "surrogate_donor", "donor"]` in `libs/lab_link` (the port cannot import
`apps.lab.LabProgram` — boundary; values are string-identical on both sides, 1b enum-boundary
discipline: coerce at each edge).

Adapter `apps/lab/adapters/lab_link.py` wraps the existing `SendService.create_send` (adds
`contact_id` + `appointment_date` + `note_uz` persistence; the note lands in the board caption;
the date seeds the snapshot). Provided by a lab provider AS the `LabDispatcher` type; potential
imports ONLY `libs.lab_link` (drift-lock: `libs/lab_link` imports nothing but stdlib/typing;
`apps/potential` never imports `apps.lab`). Migration `lab/003_send_contact.sql`:
`ALTER TABLE call_bot.lab_sends ADD COLUMN contact_id bigint REFERENCES call_bot.contacts(id)`,
`ADD COLUMN appointment_date date`, `ADD COLUMN note_uz text` (all nullable — additive).

### 4.11 Brains (№11) — drafted here per dev-ai-brain; final text authored at Execute

- **`conductor.md` refinement** (shared): step 3 «ask ONE focused question» becomes «ask in ONE
  MESSAGE — collect every missing/unclear point into it, marked ❓ (mandatory — the flow waits;
  ⚠️ when it contradicts HISTORY) or 💬 (optional — the person may ignore it); never a
  sequential interrogation». Attached to BOTH brains via `SurfaceConfig.common` (manager:
  `build_normalizer_config` gains the `common` argument wiring like `build_lab_operator_config`
  already has; lab-operator: added to its tuple).
- **NEW `ai/common/rules/dialog-output.md`** (shared, boundaries not examples — owner rule):
  the confirm frame (full verifiable statement; each fact its own line; **bold** key parts;
  emoji per line at the brain's choice; ❓/💬/⚠️ are FIXED markers; nothing invented/lost;
  sender's language; the code renders the buttons); the formatting vocabulary (bold = key +
  paragraph headers when several topics — mandatory; italic = secondary; emoji = situational,
  brain's choice; `#хэштег` = blue marker; a real `[link](url)` ONLY when tapping does
  something); `full_ru`/`full_uz` editorial rule (trivial/technical → empty; material → filled).
- **Manager producer rules** `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`:
  the target set for a send (program → passport → date; what each state means), passport
  freshness ~2 months (reuse → ask only the date), identity A/B judgment (transliteration-
  tolerant name compare; screen-B wording; auto-link only on the exact ladder level), donor
  invariant wording (the tool enforces), lab note handling (never ask ritually; translate to UZ
  after ✅), files = passport only on this surface (a non-passport file → say so, ask for the
  passport; the file is captured regardless), tools contract (when to call which, args).
  4-actions.md gains the producer ACTION context; 6-pipeline-knowledge.md's program-choice
  paragraph is updated (no buttons — text via the dialog).
- **Dedupe:** lab-operator CLAUDE.md drops its own copies of method wording now covered by
  `conductor.md`/`dialog-output.md` (its «unsure → ask one short question», output-discipline
  overlaps) — byte-careful edit; behaviour must stay identical (its per-file reply protocol is
  NOT touched).
- Both normalizer surfaces (`MANAGER_ANALYSES`, `TREATMENT`) share the brain dir; the new rules
  files load for both — treatment flows are unaffected (rules are additive; 8-producer.md is
  scoped by ACTION/PLACE context).

### 4.12 Vision parser hardening (№12)

`parse_document_reply`: try `json.JSONDecoder().raw_decode(text[text.find("{"):])` FIRST (parses
the first valid object, ignores trailing garbage), fall back to the current fence-strip +
outermost-braces path. Spike evidence (`others/spike_passport_vision.py`, 61 real images):
5/61 replies carried trailing garbage or truncation; the current parser lost 4 (needless Opus
fallback ≈ 8%); `raw_decode`-first recovers 3, the truly-truncated 1 keeps falling back.

### 4.13 Knowledge-sync (№13)

- System specs: NEW `docs/system/apps/potential/producer-dialog.md` (the flow, screens, events,
  tools) + `docs/system/libs/lab-link.md` (port contract + adapter) + updates:
  `surfaces.md` (read_file surfaces, common fragments), `vision-capture.md` (parser hardening,
  manager capture source), lab specs (lab_partners registry + operator auth + seeding recipe).
- Manager skill (`ai/surfaces/qa-assistant/potential/skills/`): the producer dialog — how to
  send a girl to the lab, what the brain asks, ❓ vs 💬, passport reuse.
- `docs/potential/logging-events.md`: `brain_dialog_*`, `sent_to_lab`, `contact_link_suspected`,
  `producer_*` events.
- Budget note (CLAUDE.md): the producer adds Opus turns per send — check the Usage «Agent SDK»
  line after the big-bang deploy; levers unchanged (lean memory, history cap).

## 5. Grill results (pre-mortem / red-team; mitigations are IN the design above)

1. **Double dispatch** (double-✅ / tool retry) → ThrottleMiddleware + `events_isolation` +
   the no-second-active-send seatbelt inside `send_to_lab`; event carries `send_id`.
2. **Brain confirms but never calls the tool** → the engine's ✅-turn seatbelt verifies the
   DB/fold OUTCOME (§4.1; `ToolSignals` drives only the toast) → outcome absent = error banner +
   `logger.error` (topic). Never silent, and no false banner after a real dispatch.
3. **Wrong auto-link contaminates a girl's history** → auto-link ONLY on exact №+ФИО+DOB; every
   partial match goes through screen B; links are append-only events, no merge, compensable.
4. **Registry swap breaks the lab** → the full blast catalogue (§4.9: 10 code files + 9 test
   files, greps re-run at Plan) as individual Plan tasks; drift-lock greps `LAB_REGISTRY`
   extinct; the whole lab test suite must stay green.
5. **Wrong passport data confirmed blindly** → D2c-style confirm shows every field; MRZ check
   digits computed in code, mismatch = ⚠️ line the brain must display; nullable-verbatim prompt
   (spike-proven: 3/3 passports extracted 100% incl. a rotated laminated ID card).
6. **Latency/cost creep** (multi-turn Opus per send) → Redis session memory (no context re-send),
   `max_turns` cap, `ClaudePool` bound, per-turn trace logs with token counts; producer runs are
   per-girl occasional, not bulk. Post-deploy: Usage «Agent SDK» check (CLAUDE.md budget rule).
7. **Collapse edits a dead message / anchor drift** → edit-fallback to fresh-card repost + Redis
   anchor update is part of the feature contract (§4.2); mock parity: `delete_messages` and
   `edit_message_text` already served by the mock server.
8. **Prompt injection via a photographed text** → the reader is neutral-extraction; the manager
   brain's tools are all confirm-gated writes on THIS contact; worst case = a bogus confirm card
   the manager cancels.
9. **Prerequisite feasibility** — no new owner-side setup: GCS + Vertex creds shipped in 1a
   (LIVE on LAB), lab group binding moves from `.env` (already known values) into a seed INSERT.
   Inversion check: the failure-guaranteeing moves (no per-turn trace logs; migrating the lab
   engine now; skipping the registry blast catalogue) are each explicitly countered above.

## 6. Self-review

Done 2026-07-04 (author, main context): duplication — the engine reuses run_once/banners instead
of copying `text_input_cli` internals; the ONE overlap left (busy-state naming) is deliberate
until the lab migrates. Bottlenecks — Opus turns bounded by pool+max_turns; identity search is
one indexed query. Contradictions — the uniform-✏️ lock is explicitly superseded ONLY on the new
engine (old flows keep it); `handlers.md §40 short_*` divergence is recorded as an owner
proposal, not silently contradicted. Ambiguity — confirm detection marked “structural sentinel,
fixed at Plan” (the one deliberately-open implementation detail; NOT a behaviour fork). Scope —
13 changes is large but coherent; the lab-engine migration explicitly moved to 1г (owner).

**Gemini cross-review (2026-07-04, full-doc + verbatim rules input) — 7 findings, all verified
by evidence:** CONFIRMED + applied: F3 (identity auto-trigger from the shared `read_file` would
cross the libs→apps boundary → became the `search_identity` MCP tool, §4.5); F4
(`link_by_passport` had no photo reference → `ctx.file_id` via the dialog's `last_file_id`,
§4.5); F6 (two `ACTION_SCHEDULED(kind)` consumers — advisor HISTORY + the analytics funnel —
would miss `SENT_TO_LAB`; audited, §4.6); F7 (✅-seatbelt now verifies the FOLD outcome, not
`ToolSignals`, §4.1); F2 (✅ handler transitions state BEFORE the brain turn, §33 discipline,
§4.1). REFUTED by code: F1 (FSM `contact_id` is the sanctioned flow-entry scratch per §35 —
clarified in §4.1); F5 (`apps/lab/providers/__init__.py` auto-discovers already — LabProvider
works today). Reviewer's two disagreements with the author accepted (dead `lab_id` column =
correct §19 path; `full_*`-only = safe deprecation, not a §40 violation).

## 7. Out of scope (1г unless noted)

Receive sink (lab events → fold, 🔵/🟢/🔴 colours, deviations) · manager reactions on an ACTIVE
send via the brain (D5b semantics) · Q&A composer + `deliver_to_topic` + 💬 badge · **lab-engine
migration onto `brain_dialog` (owner-fixed 2026-07-04: the six seams are built now, the lab
adapter lands in 1г)** · GCS-failure reconciliation + `FileRef.size` (#3) + `DocumentFacts.
unreadable()` (#4) + vision infra-error escalation (#1) · doctor tables (Conveyor-2) ·
`managers.lab_id` column DROP (post-big-bang cleanup migration) · perceptual video hash (F7
roadmap) · Gemini-Flash per-file auto-classification of captured manager files (foundation §10
interpretation layer — first needed at 1г receive).
