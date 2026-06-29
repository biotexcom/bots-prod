# LAB2 — topic intake + lab-operator (photo/PDF core) — DESIGN

> Phase `medtrack/LAB2`. Design step of the cycle (`superpowers:brainstorming`).
> Source design: `docs/plans/2026-06-18-lab-system-unified-design.md` §3.6 / §3.7 / §3.10 / §3.16
> (cited `design §X`). Build spine: `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (cited `reuse §X`).
> Builds on LAB1 (board, send lifecycle, per-send topics — `docs/lab/general-board.md` + system twin) and
> MED0 (`DocumentReaderService`, `read_file` MCP tool, `ClaudePool`, `Surface`/`SurfaceConfig`, engine).
>
> **This doc drafts BOTH specs** (manager `docs/lab/intake.md` + system `docs/lab/system/intake.md`) and the
> events it adds — finalized as the FINAL Execute task. Markdown style per `CLAUDE.md` (no blank lines between
> bullets).

## 0. Scope & sequencing (re-sliced 2026-06-26)

LAB2 originally bundled video УЗИ. Video needs a heavy orthogonal infra layer (local `telegram-bot-api`
`--local` container, `ffmpeg`, `API_ID`/`API_HASH`, 4→8 GB instance) unrelated to the vision-intake core, so
it is split to **LAB2b** (own Design→Plan→Execute; backlog row added 2026-06-26 with owner authorization —
the only allowed edit to `development-plan.md` outside completion-removal, made once on explicit instruction).

| Phase | Owns |
|---|---|
| **LAB2 (this)** | photo/PDF intake: `read_file` vision → slot/match → 2 freshness thresholds → deviations → typed snapshot → AI «collected» → NO picker (AI-down → queue + auto-retry). УЗИ slotted by SPECIFIC type via photo/screenshot. lab Claude pool. |
| **LAB2b** | video УЗИ: local Bot API + ffmpeg frame-extract + `read_file` «is this an ultrasound?» + infra upgrade. Same УЗИ slots as LAB2. |
| **LAB3** | manager wiring 🧪: producer, receive states, Q&A (deliver-to-topic, general-questions topic, 💬 badge), board cleanup, history. |

**The lab-operator brain (`lab-operator.md`) spans two jobs** (slot forms · carry lab↔manager Q&A). LAB2 ships
ONLY the **form-intake half**: tools `read_file` + `record_analysis`. The Q&A half (`deliver_to_topic`, the
`❓ Общие вопросы` topic, the "for the manager?" bundling, text-reported no-show) needs a manager-side target
(card + 💬 badge) → **LAB3**. In LAB2 a non-form file gets a per-file reply «not a recognized result, kept»
and is recorded in the trail — no Q&A.

**No-show stays the LAB1 board buttons** (`✅ Пришла` / `❌ Не пришла` confirm). The operator's text-reported
no-show path is Q&A-shaped → LAB3.

**DO NOT deploy `master`→`main` this phase** — `treatment.md` / `analyses.md` brains are already changed for the
conduit but unwired (reuse §8).

## 1. Architecture — the intake flow (operator-orchestrated; design §3.16, reuse §2/§5)

**The seam.** `lab/features/board/handlers.py::on_premature_file` today replies «🔴 ещё не пришла» to any
photo/document/video in a personal topic. LAB2 splits it:
- topic not bound to a send, or send status ≠ `arrived` → keep the «mark her arrived first» reply;
- status `arrived` → route the file into the **lab-operator** (fire-and-forget; the UI answers instantly).

Needs a reverse lookup `send_id` by `topic_thread_id` (new `LabRepository.by_thread`).

**Per file (background, `fire_and_forget`):**
1. Handler downloads the file to a scratch path (photo/PDF ≤ 20 MB → `bot.download`; video > 20 MB is LAB2b)
   and posts a placeholder reply under it: `⏳ Юкланмоқда…`.
2. The **lab-operator** runs (Sonnet, light memory) with **STATE** = passport full name + today's date +
   program panel (filled/missing) + current snapshot + the scratch path. INPUT = "a file arrived at <path>".
3. The operator calls **`read_file`** → spawns `document-reader` (Opus, vision-on, lab pool, memory-less, one
   fresh session per file) → returns the full structured facts AS TEXT.
4. The operator judges: name-match (tolerant), is-it-a-form, which panel slot(s) → calls **`record_analysis`**.
5. **`record_analysis` = CODE** (reuse §5 determinism): freshness (form date vs today), duplicate/replace (by
   form date per slot), deviation collection (from the printed-reference flags), typed-snapshot + `lab_event`
   write. Returns a per-slot status code.
6. CODE edits the reply: a **fixed status line** (set by code) + the **model's "what I saw" line** (operator,
   Uzbek).
7. Recompute completeness → update the aggregate header (board ↔ topic).

**«Собрано» — AI judgment, not a bare counter (design §0b / §3.16).** When CODE sees every panel slot filled, it
invokes the operator for a FINAL check ("each slot closed by the RIGHT analysis, no mis-slot"); on approval →
`collected` event → green `🟢 Йиғилди`. Recorded in the audit.

**AI / code split (locked, reuse §5):**
- **AI (operator, Sonnet):** name-match · form-or-not · analysis→panel-slot mapping · the "what I saw" line ·
  the final «collected» check.
- **CODE:** freshness · duplicate/replace · deviation extraction · snapshot/event write · the reply status line
  · completeness · aggregate header · the AI-down queue + retry.
- **VISION (document-reader, Opus):** read the file → structured facts. Never judges/slots (the operator's job).

### 1.1 Models — a decisive correction to MED0

`document-reader` reads phone photos / multi-page PDFs → **Opus** per design §3.6. MED0
`DocumentReaderProvider` builds its `ClaudeProcessManager` with no `model=` → defaults Sonnet. **Fix in LAB2:**
add `model: ClaudeModel` to `SurfaceConfig`, set `DOCUMENT_READER` → `opus`, thread it into the provider. The
operator-orchestrator stays **Sonnet** (text reasoning over the facts — cheaper; Opus vision is the accurate
part). This keeps the $200/mo pool draw on the one place that needs Opus.

### 1.2 The lab-operator surface (new registry row + engine)

- `Surface.LAB_OPERATOR` already exists in `libs/models/enums.py`; add `build_lab_operator_config` +
  `register_surface` (mirror `build_document_reader_config`): `bundle_dir` = the lab-operator brain bundle,
  `output_language="uz"`, `tools=""` (no SDK built-ins; its tools are the MCP `read_file` + `record_analysis`),
  `pool=lab`, `memory=False`, `model=sonnet`.
- A `setup_lab_operator.sh` (clone of `scripts/setup_potential_normalizer.sh`) builds the bundle: the
  lab-operator brain + the shared `messaging.md` (Q&A text is LAB3, but the brain references it) + a deny-all
  `settings.json`. The document-reader bundle already ships (MED0 `DOCUMENT_READER_PROJECT_PATH`); add
  `LAB_OPERATOR_PROJECT_PATH`.
- The lab pool: MED0 keeps the `lab` `ClaudePool` INTERNAL to `DocumentReaderProvider`. LAB2 needs it shared by
  BOTH the reader and the operator. Promote it to an injectable: add a thin `LabPool(ClaudePool)` DI key (per
  the MED0 note "a later phase that needs the lab pool on its own can add a thin subclass") so both managers
  hold the same `Semaphore(2)`.
- The operator's `send()` passes a `ToolContext(surface=Surface.LAB_OPERATOR, …)`; `build_assistant_server`
  then exposes exactly `read_file` + `record_analysis` (surface-gated). LAB2 MUST `import lab.mcp_tools` (and
  the `read_file` module) to trigger `register_tool` — MED0 leaves them unregistered in prod.

### 1.3 `read_file` enrichment (libs, additive)

`DocumentFacts` is flat (`fields: dict[str, str]`) — an analysis form needs nesting (analyses[], per-parameter
value/unit/reference/flag). Add a `structured: dict[str, Any]` (the full parsed object) to `DocumentFacts`;
`read_file` returns the whole JSON to the operator. The flat `fields` stays for passport/receipt. MED0's
defensive parse (fences + `json.loads` + the `unreadable` fallback + the `log_claude_error` choke point) is
preserved. The `document-reader.md` brain already specifies the rich analysis-form shape — no brain change.

### 1.4 `record_analysis` MCP tool (new, lab-operator only)

`lab/mcp_tools.py`, self-registering on import (template: `potential/mcp_tools.py`). `surfaces={LAB_OPERATOR}`,
`roles=frozenset()`. Resolves a `LabIntakeService` from `ctx.container` (APP parent — the MCP1 lesson). Input:
the operator's slotting decision (`send_id`, per-slot `{panel_item, analysis_name, form_date, is_result,
parameters[]}`, the "what I saw" line). The tool is the CODE authority: freshness, dup/replace, deviations,
snapshot/event write, returns the status codes for the reply. A sibling `mark_collected` (or a `collected` flag
on `record_analysis`) records the final AI approval.

## 2. Data

### 2.1 Typed snapshot — `lab/models/snapshot.py` (frozen Pydantic, into `lab_sends.snapshot jsonb`)

- `LabSnapshot{ version, program, passport_name, slots: list[Slot], trail: list[FileTrail], collected: bool,
  collected_by, collected_at }`
- `Slot{ panel_item, filled: bool, stale: bool, file_id, form_date, analysis_name, parameters: list[Parameter],
  filled_by, filled_at }`
- `Parameter{ name, value, unit, reference, flag: normal|above|below }`
- `FileTrail{ file_id, verdict, form_date, seen_description, processed_at }` — `verdict` ∈ accepted /
  accepted_stale / rejected_foreign / rejected_old / not_in_panel / duplicate / not_a_form / unreadable / queued
- **Deviations are a derived view** over `slots` (parameters with `flag != normal`), NOT stored separately — no
  drift. Surfaced to the manager in LAB3.
- The snapshot is initialized with one empty `Slot` per panel item at first intake (or lazily); completeness =
  every panel `Slot.filled`.

### 2.2 Panel restructure — `lab/features/board/panels.py`

Today a `tuple[str]`; the УЗИ battery is one line. Design §0b: «УЗИ by SPECIFIC type, 5 distinct slots». Model
`PanelItem{ id, display, kind: analysis|ultrasound }`. Surrogate ultrasound → 5 items (pelvis / abdomen /
kidneys+bladder / thyroid / breast); donor → 2 (pelvic-with-AFC + breast). `panel_block` renders `display`;
slotting + completeness run over `id`. Items stay language-neutral medical terms (Latin/English).

### 2.3 New events — `LabEventType` (`lab/models/enums.py`, persisted text, in `lab_events`)

`analysis_slotted` · `analysis_rejected` · `file_queued` · `collected`. They live in the lab namespace's
`lab_events` (LAB1 pattern); the manager-card-driving join into `candidate_events` is LAB3. Each gets a
`logging-events.md` row (drift-lock).

### 2.4 Intake queue — migration `db/migrations/lab/002_intake_queue.sql`

`call_bot.lab_intake_queue{ id, send_id FK→lab_sends ON DELETE CASCADE, file_id, file_kind, thread_id,
reply_message_id, attempts, next_attempt_at timestamptz, status (queued|done|dead), created_at }`. Indexes:
`(status, next_attempt_at)` partial `WHERE status='queued'` (the poller's claim query, `FOR UPDATE SKIP
LOCKED`), `send_id`. Bytes are never stored — only `file_id`; the poller re-downloads on retry.

## 3. Signalling (design §3.7)

**Per-file reply** (one per file, edited through stages): `⏳ Юкланмоқда…` → `🔎 Текширяпман…` → result =
**fixed status line (code)** + **"what I saw" line (operator, UZ)**. Status lines (code, from the structured
result): `🟢 Қабул қилинди` · `🟢 Қабул қилинди, бир ҳафтадан эски` · `⚠️ Таҳлил натижаси эмас` · `⛔ … (boshqa
ism / 2 oydan eski / ro'yxatda yo'q)` · `🔁 Дубликат` · `⏳ танишишни кутмоқда`. Exact UZ verbatim from
`templates.py` → the spec "All strings" table.

**Aggregate header** (board card caption ↔ topic header, single contract): `🤰 · ⏳ Текшираман N/M` →
`🟡 Йиғяпман N/M` → `🟢 Йиғилди M/M`. The walking-dots animator (`claude_runner._animate`, reused) runs **only
on the topic header — one animator per actively-collecting topic**; the board mirrors **only on counter
change** (no own timer → no flood, design §3.7). Sync rule: arrival edits a live topic header; a queued file
does NOT move the counter (header may sit on `⏳ Текшираман N/M` while the board shows the last `🟡 Йиғяпман
N/M` — expected, both reconcile when the file resolves; the DB snapshot is the truth, `📂 Топик` rebuild
restores both).

## 4. Resilience (design §3.10) — NO picker

Claude down / `credit_limit` → the file is accepted by `file_id` + enqueued (`⏳ танишишни кутмоқда`); **no
banner to the lab**. APScheduler worker (the sweep pattern in `scheduled_jobs.py`) claims due rows
(`FOR UPDATE SKIP LOCKED`) and re-runs the operator → edits the reply. **Two intervals by error category:**
transient (`server_overloaded`/`timeout`/`rate_limit`) → ~60 s; `credit_limit` (the $200/mo pool, won't recover
for days) → ~1 h. The real error reaches our error-topic **throttled ~1/h per category** via Redis
`SET lab:err_throttle:{category} NX EX 3600` before `logger.error` (the global `TelegramErrorHandler` is NOT
modified). Category comes from `ClaudeBannerTemplates.classify_error` (already returns `credit_limit`). A row
that exhausts a retry cap → `status=dead` + a one-time error-topic line (never silent).

## 5. Access / guard (unchanged from LAB1)

`TopicGroupGuard` already gates the lab group (operator-or-owner; junk-cleanup). LAB2 adds NO new guard logic —
the post-arrival file routing rides the existing handler. Pre-arrival reply stays. The board topic stays
bot-cards-only. Managers remain read-only observers. Hard-UZ (`force_uz()`) on every render.

## 6. Video → LAB2b (out of scope, noted)

УЗИ slots exist in LAB2 (filled by photo/screenshot). Video files > 20 MB cannot be downloaded via the standard
Bot API → LAB2b adds the local Bot API container + ffmpeg frame-extract (uniform `fps` + `mpdecimate`, ≤ 2576
px, 4–6 frames Tier-A "is this an ultrasound?") + the instance upgrade. The `read_file` path is identical (the
operator asks "is this an ultrasound?"); only the file-acquisition + frame pipeline are new.

## 7. Test harness — the vision-normalizer probe + regression bank (SELFOPT precursor)

**Probe script** `scripts/probe_lab_document_reader.py` (mirror `scripts/probe_full_text_format_v2.py`): feed a
document path → `DocumentReaderService.read` → print doc_type + the structured extraction + the would-be
slotting decision (name-match / freshness / deviations). Built INTO the plan, not an afterthought.

**Regression case bank** `tests/lab/fixtures/documents/`: a growing set — every caught misread becomes a
permanent case. Sources (owner-confirmed):
- **Web samples (Claude gathers)** — WebSearch/tavily + curl to disk: blank analysis-form templates,
  multilingual forms, deliberately blurry / rotated / wrong-doc / stale-dated, receipts/selfies (the "not a
  form" path). **NO real third-party PII pulled from the web.**
- **Real anonymized phone-photos (owner adds a handful)** — the true distribution.

**Cost discipline:** vision cases call the real Opus reader → the $200/mo pool + non-determinism. They are
**opt-in** (`@pytest.mark.vision`, excluded from the default `pytest tests/call_bot tests/libs tests/potential`
run); the normal suite mocks `DocumentReaderService` with canned `DocumentFacts`. Run the bank on demand / in
the probe loop. **Sample, don't replay everything**; check the Usage "Agent SDK" line after a probe loop.

## 8. Specs, logging, follow-ups

- **New spec pair** (do NOT bloat `general-board.md`): manager `docs/lab/intake.md` (English skill + STRICT-RULE
  banner + screen mock-ups + a `## All strings (RU / UZ)` table, UZ VERBATIM from `lab/features/board/
  templates.py`) + system `docs/lab/system/intake.md`. Written as the FINAL Execute task. `lab` is already in
  `SKILL_PROJECTS` (LAB1) — extend, don't recreate. Drift-lock suite (`tests/libs/docs/`) already covers `lab`.
- **Logging** (`module=lab`): `lab_intake_started`/`lab_intake_completed` per file (flow_run_id), `lab_analysis_
  slotted`, `lab_analysis_rejected`, `lab_file_queued`, `lab_collected`, `lab_intake_retry`. Behavioural capture
  inherited from `BehaviourLogMiddleware`. Extend `docs/lab/system/logging-events.md` + events-catalog. NEVER
  log raw bytes — facts summary + parse flag (design §10). PII (name) logged in full per the project exception.
- **Carry-forward (LAB1):** `LabCardCb.act` → `StrEnum` (8 magic-string tokens across callbacks/render/handlers
  — dead-button drift risk). Fold in if convenient during Execute.
- **Mock parity:** LAB2 calls `bot.download` / `getFile` for intake — confirm the mock server serves `getFile`
  (it serves file flows already); add any missing method in the SAME phase (`testing.md` mock-parity rule).

## 9. Claude budget (the first lab phase to spend the $200/mo Agent-SDK pool)

Each file = one Opus vision read + a Sonnet orchestration turn. Bulk drops (~15 files cover the 28-item panel)
are the biggest new draw (reuse §8). Levers already in the design: Sonnet orchestrator, Opus only for vision,
lab pool `Semaphore(2)` caps concurrency, light memory (no resume). CHECK the Usage "Agent SDK" line after the
first probe loop AND after deploy.

## 10. File map (proposed; refined at Plan)

| Path | What |
|---|---|
| `lab/features/board/handlers.py` | split `on_premature_file`: post-arrival → operator; pre-arrival reply stays |
| `lab/services/lab_intake_service.py` | NEW — orchestrate operator run, code slotting (freshness/dup/deviation), snapshot/event write, reply edit, completeness, header sync |
| `lab/services/lab_operator.py` (or provider) | NEW — the `ClaudeProcessManager` for `LAB_OPERATOR` surface |
| `lab/mcp_tools.py` | NEW — `record_analysis` (+ `mark_collected`), self-registering |
| `lab/models/snapshot.py` | NEW — typed `LabSnapshot` / `Slot` / `Parameter` / `FileTrail` |
| `lab/models/enums.py` | add `LabEventType` values |
| `lab/features/board/panels.py` | restructure to `PanelItem` with УЗИ sub-slots |
| `lab/features/board/render.py` / `templates.py` | per-file status lines + aggregate header (hard-UZ) |
| `lab/repositories/lab_repo.py` | `by_thread`, snapshot read/write, queue CRUD |
| `lab/services/intake_queue_poller.py` + `scheduled_jobs.py` | NEW — APScheduler retry worker |
| `libs/services/document_reader.py` | enrich `DocumentFacts` with `structured` |
| `libs/services/normalizer_surface.py` | `model` field + `build_lab_operator_config` |
| `libs/providers/claude_pools.py` | promote `lab` pool to an injectable `LabPool` |
| `libs/mcp/tools/read_file.py` | imported live (was unregistered in MED0) |
| `db/migrations/lab/002_intake_queue.sql` | the queue table |
| `scripts/setup_lab_operator.sh` | NEW — lab-operator brain bundle |
| `scripts/probe_lab_document_reader.py` | NEW — the probe |
| `tests/lab/...` + `tests/lab/fixtures/documents/` | unit (mocked reader) + handler (MockTelegramBot) + E2E + opt-in vision bank |
| `docs/lab/intake.md` + `docs/lab/system/intake.md` | the spec pair (final Execute task) |

## 11. Acceptance test (reuse §0d — after post-work, fresh session)

Document-driven (first phase where it applies). Drive intake over EVERY variant — accepted / stale / foreign
name / >2 mo / not-in-panel / not-a-form / duplicate / unreadable / one-file-many-slots / Claude-down→queue→retry
/ all-slots→collected — from REAL (owner photos) + SYNTHETIC (web-gathered) inputs. Show, per run: the operator
conversation as seen + the resulting card/topic header + events written + the per-file replies. Fix-forward any
deviation (amend design + brain), then the owner repeats by hand. Done only when both pass.

## 12. Skill audit — to READ in MAIN CONTEXT at the Plan step

Likely RELEVANT (read): `async-python-patterns` (fire-and-forget intake, the pool semaphore, the poller),
`postgres-patterns` (new queue table + indexes + `SKIP LOCKED`, snapshot JSONB), `python-design-patterns`
(surface-as-config, MCP tool as command, code-vs-AI split), `python-layered-architecture` (lab service/repo
boundaries, libs vs lab placement), `error-handling-patterns` (queue/retry, throttle, no silent failure),
`structured-logging` (new events + drift-lock), `telegram-features` (forum-topic file replies, `getFile` /
download), `python-testing-strategies` + `test-quality` (mocked-reader unit + opt-in vision bank).
Likely SKIP (justify at Plan): `fastapi-patterns` (no new HTTP route), `docker-*` (video infra is LAB2b),
`redis-patterns` (only the throttle SET — confirm), `telegram-webapp` / webapp/ios skills (no Mini App).
The Plan's audit trail lists READ (why) + SKIPPED (proof) per `development-plan.md`.
