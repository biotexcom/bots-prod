# conveyor-1-fix-2 — design

> STATUS: **WORK IN PROGRESS** — the owner is still field-testing and adding items.
> Do NOT treat §3 as complete yet; more changes will be appended before finalization.
> Foundation: `docs/development/plans/2026-07-02-conduit-0-foundation-design.md`.
> Producer-dialog brain: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` +
> shared voice `ai/common/rules/dialog-output.md`.

## 1. Problem

Live acceptance of the potential → 🧪 analyses producer dialog (2026-07-07, girl id 26
SHERMAMATOVA UMIDA, `program_type=NULL`) confirmed the core flow works — document read,
identity match, dispatch, lab intake all "отработало супер". But the owner found rough
edges in HOW the buttonless brain talks and in two surface/UX details.

**Decision drivers**
- The brain must talk like a colleague — natural, principle-driven phrasing, no system
  artefacts leaking into speech.
- Gaps must be asked clearly and in a sensible priority order.
- Lab-side and card-side rendering must be consistent and instant.

**Success criteria**
- On a program-less girl the brain asks the program in plain words, each gap on its own
  line, in priority order; the lab note is offered, never demanded.
- The girl's lab topic shows the analyses list collapsed like every other accordion.
- The card's topic button turns active at the same instant the topic is created.

**Out of scope (this phase)** — the identity ladder, vision reading, dispatch mechanics,
lab intake (all verified working).

## 2. Decision — approach

Principle-first brain edits (per `dev-ai-brain`: brains are "boundaries, not examples",
English, high-signal, say-what-to-do). Voice-level principles that every operator surface
shares live in `ai/common/rules/dialog-output.md`; producer-specific ordering + the note
policy live in `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`. The two
non-brain items are a lab render change and a latency fix in the topic-button path.

## 3. Changes — overview (INCOMPLETE — WIP)

| № | What changes | Where (surface / file) |
|---|---|---|
| 1 | Name programs & options in plain colleague words — NO system symbols (`+`, slashes, enum tokens) | brain — `ai/common/rules/dialog-output.md` (Voice) |
| 2 | Several missing gaps → a clean vertical list, one question per line (not run together) | brain — `ai/common/rules/dialog-output.md` |
| 3 | Gap priority order: program → appointment date → lab note | brain — `8-producer.md` |
| 4 | Lab note becomes an OFFERED, optional `💬` question (3rd), never a blocking ritual | brain — `8-producer.md` (revises the current "never ask ritually") |
| 5 | Girl's lab topic shows the analyses checklist as a collapsed/expandable accordion | lab render (file TBD) |
| 6 | Card's topic button becomes active in the same moment the topic is created (kill the ~2 s lag) | code/UX — topic-button render path (root-cause TBD) |
| 7 | **DECISION (owner-approved 2026-07-07):** move the Claude REASONING surfaces (normalizer/producer dialog + treatment + lab-operator) Opus → **Sonnet 5**; the Claude vision fallback follows too | `libs/llm/engine/normalizer_surface.py` (`build_normalizer_config`, `build_lab_operator_config`, `build_document_reader_config`) |
| 8 | **DECISION (owner-approved 2026-07-07 after live video test):** per-category vision routing — **passport → Claude/Sonnet frontier vision** (reliable MRZ, where Gemini missed a clear one); **analyses + video (УЗИ) → Gemini** (video is a COMMON case; Gemini reads video natively + cheap bulk on Vertex, off the $200 pool). NOT a Gemini removal | `libs/llm/engine/document_reader.py` / `libs/vision/*` (per-`FileCategory` reader routing: passport→Claude, analyses/video→Gemini) |
| 9 | **CHANGE (owner-required 2026-07-07, anti-fraud — NOT a candidate):** cross-contact duplicate-file guard — a file whose `content_hash` was already slotted as an analysis for a DIFFERENT girl must NOT be silently accepted. Reject with a new `FileVerdict` (e.g. `rejected_duplicate_foreign`), record it in the `FileTrail` (same mechanism as every verdict), and warn the operator/manager naming the other girl. Builds on the EXISTING `content_hash` + `idx_files_hash` (no new column) | `apps/lab/services/slotting.py` (new gate) · `apps/lab/models/enums.py::FileVerdict` (+value) · `libs/files/repo.py` (cross-contact `contact_by_hash` lookup) · lab reply/board render |
| 11 | **CHANGE (owner-approved 2026-07-07) — NARROW:** lively PROGRESS acks only. Verdicts/итог/retry-banners/card-headers UNCHANGED. Add per-stage rotating pools (icon+words, on-topic) for **received → queued → processing/reading**, SAME stages for video & documents (video's processing just lasts longer). Fills today's silence during the read | pools = small `_t` lists in `apps/lab/features/board/templates.py::BoardTemplates` (NO new file) + `received_ack(is_video, file_seq)` picker (rotate `% len`); sent from `handlers.py` intake task; `FileVerdict` result texts untouched |
| 10 | **CHANGE (owner-approved 2026-07-07):** girl's lab-topic NAME emoji prefix (text emoji, NOT the topic `icon_custom_emoji_id`) — distinguish "arrived" from "all collected". Scheme: **⏳** `ANNOUNCED` (sent, awaiting arrival) · **🔵** `ARRIVED` + slots INCOMPLETE (arrived, still collecting) · **🟢** `ARRIVED` + slots COMPLETE (all analyses collected — done) · **❌** `NO_SHOW`/`CANCELLED`. File-level problems (duplicate/foreign/unreadable) are surfaced INSIDE the topic (verdict lines), NOT in the name glyph. Glyph must now read `status` + completeness (`snapshot` N/N), available at the rename points (arrival + each file intake) | `apps/lab/features/board/render.py::topic_title` + `STATUS_GLYPH` (→ status+completeness) · `send_service.py` rename call sites |
| 12 | **CHANGE (owner-approved 2026-07-07):** group/batch file drops — process **sequentially in arrival order (1→2→3→4)** and coalesce a burst into ONE batch ack instead of N replies. Today: per-message handler fires a fire-and-forget task per file, no ordering, no batching, `media_group_id` unread → parallel out-of-order processing + N replies in a row | `apps/lab/features/board/handlers.py` (per-`send_id` FIFO/lock serialization + `media_group_id`/debounce batching) · ties into §4.12 acks |
| 13 | **CHANGE (owner-approved 2026-07-07):** CONSOLIDATE to one main topic. The **General** topic becomes **«Анализы»** (`editGeneralForumTopic`) and hosts the board (card + list), pinned via `pinChatMessage` (Bot API has no "pin topic" — General is inherently first). The **separate regular board topic** (old 🧪 «Анализы», `board_topic_id`) is **DELETED** as redundant — the board now lives in General. Reverses the old "hide General" intent | `libs/topics/topic_service.py::bootstrap_board` · `apps/lab/services/board_service.py` · config/`lab_partners` (`board_topic_id` retired → board lives in `general_topic_id`) |
| 14 | **CHANGE (owner-approved 2026-07-07):** manager shown as ONLY `managers.pseudonym` (the acceptance "ACC …" is SEED data, not a system prefix — reseed test to a clean name). Render the pseudonym **BOLD in the board CARD message**. Forum-topic TITLES are plain text (Telegram — no bold/HTML), so the topic title keeps a plain pseudonym; bold lives in the card only | `apps/lab/features/board/render.py` (card header) · seed data (`others/acceptance/seed_lab.py`) |
| 15 | **DECISION (owner 2026-07-07) — REMOVE the girl-less "general lab question" feature ENTIRELY** (not this phase, not Конвейер-2). Everything is per-girl in her topic; General→«Анализы» is only the board/main topic. Drop the `8-producer.md` general-question rule + `deliver_to_topic(general=true)` branch + general-topic dialog handling (`-lab_id` key); STRIKE the "partner messages without a girl" REQUIRED design-input from the Конвейер-2 backlog row | `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` · `apps/potential/mcp_producer_tools.py` (`deliver_to_topic`) · `apps/lab/features/dialog/handlers.py` (general branch) · `docs/development/backlog.md` (Конвейер-2 row) |
| 16 | **CHANGE (owner-approved 2026-07-07):** lab topic auto-delete after **12 hours, not 24** — a hard rule, 12h in any case | `apps/lab/services/topic_sweep_source.py::_IDLE_HOURS` (24 → 12) · comment in `libs/topics/topic_service.py:121` |

## 4. Detail

### 4.1 Program & option naming — plain words, no symbols (principle)
Voice principle to add: name programs, procedures and options the way a manager says them —
plain words in her language; never a system symbol or token in speech (`+`, `/`, enum
values). The three programs read as «суррогатное материнство», «донорство», «суррогатное
материнство и донорство» (short forms «сурмама», «донор», «сурмама и донор» equally fine) —
never «сурмама + донор». (Source of the `+`: `6-pipeline-knowledge.md:5` "Surrogate +
donor"; adjust the naming there too so nothing seeds the symbol.)

### 4.2 Several gaps → a vertical list (principle)
When more than one thing is missing, still one message (conductor step 3), but as a clean
vertical list — one question per line — not a comma-run inside a sentence.

### 4.3 Gap priority order (producer principle)
Order the gaps by what the send cannot happen without: (1) program, (2) appointment date,
(3) lab note. The mandatory ones first, the optional courtesy last.

### 4.4 Lab note — offered, not demanded (producer principle; revises current rule)
Current `8-producer.md` §"The lab note": "NEVER ask for a note ritually." Revise to: OFFER a
lab note as a single optional `💬` line the manager may ignore — it never blocks the send and
sits last in the gap list. A note the manager volunteered is still picked up verbatim as
before. Draft wording (RU, illustrative only — the brain composes freely): «Что-то передать
лаборатории по этой девушке? Если нет — пропустите.»

### 4.5 Lab topic — collapsed analyses list
The analyses checklist shown in the girl's lab topic should render as a collapsed/expandable
accordion (`<blockquote expandable>`), matching the accordion convention used elsewhere
(`templates.md` §13). Exact render site + template: TBD (locate the girl-topic board render).

### 4.6 Topic button — no lag
Observed: after the manager sends the girl, the lab topic is created immediately, but the
card's topic button stays inactive for ~2 s, then turns green with a popup. Make the button's
active state land in the same moment as topic creation. Root cause TBD — likely a separate
fire-and-forget render firing after the create; the fix is to update the button in the same
step as the create (or optimistically), not on a later render pass.

### 4.7 Model → Sonnet 5 (DECISION)
Move the Claude REASONING surfaces to Sonnet 5: `build_normalizer_config` (producer/analyses
dialog + treatment), `build_lab_operator_config` (lab-operator), and the Claude vision fallback
in `build_document_reader_config`. Sonnet 5 is within a few pts of Opus 4.8 on our (non-frontier-
coding) tasks at ~40% lower $/token — and the whole surface bills the shared $200/mo pool, so the
saving is direct. Escape hatch: revert a specific surface to Opus if acceptance shows a quality
drop. (A TEMP uncommitted `MODEL_SONNET` edit is live for testing; Execute makes it the committed
value.)

### 4.8 Vision routing — passport → Claude, analyses/video → Gemini (DECISION)
Per-`FileCategory` reader selection in the `read_file` path (`document_reader.py` / `libs/vision/*`):
- **passport → Claude (Sonnet 5) frontier vision** — it reads the MRZ reliably; Gemini missed a
  clearly-legible MRZ at acceptance (contact 27, verified by downloading the sent photo).
- **analyses + video (УЗИ) → Gemini** — video is a COMMON case; Gemini reads video natively and is
  cheap bulk on Vertex (off the $200 pool). This is NOT a Gemini removal — both readers stay; only
  the per-category route changes. Raw-video montage (`FRAME_COUNT=6`) is a gist/gate, not a full
  measurement read — acceptable because УЗИ normally arrives as a photo/PDF form with the
  radiologist's conclusion; `FRAME_COUNT` is owner-tunable if raw clips need more.

### 4.9 Cross-contact duplicate-file guard (anti-fraud) — DB mechanism
A file whose `content_hash` was already slotted as an analysis for a DIFFERENT girl must not be
silently accepted (e.g. one surrogate's УЗИ reused for another). Uses the EXISTING infra — no new
column: `call_bot.files.content_hash` + `idx_files_hash`. Flow: new lookup `contact_by_hash`
(`libs/files/repo.py`) → if a hit belongs to another `contact_id` with an analysis slot, `apply_slotting`
rejects with a NEW `FileVerdict.rejected_duplicate_foreign`. Persisted via the SAME atomic mechanism
as every file outcome (`lab_repo.py`): (1) the verdict is appended to `lab_sends.snapshot.file_trail[]`
(JSONB), and (2) a `lab_events` row (`analysis_rejected`, payload carrying the other `contact_id`) is
written in the SAME transaction. The operator/manager is warned inside the topic, naming the other girl.

### 4.9а Sanitation migration — DROP the retired lab_partners columns (fix-2a aftermath)
Fix-2a moved the board AND the girl-less Q&A into the built-in General topic (thread 1), and the
post-work sanitation (`1c3a6229`, 2026-07-08) already shipped deploy 1 of the two-deploy rule
(database.md §19): code no longer READS `lab_partners.board_topic_id` / `general_topic_id`
(dropped from `LabConfig`, `LabPartner`, and the `active()` SELECT; `set_general_topic_id` deleted).
Fix-2b ships deploy 2: a new migration `NNN_drop_lab_partners_topic_columns.sql` —
`ALTER TABLE call_bot.lab_partners DROP COLUMN board_topic_id, DROP COLUMN general_topic_id;`
(`board_topic_id` is NOT NULL, so the drop also unblocks seeds/INSERTs from carrying it).
Update the test seeds (`tests/apps/lab/scenarios/conftest.py`, `test_lab_sweep_job.py`,
`test_lab_partners_repo.py`, `test_identity_search.py`, `test_producer_dialog_e2e.py` +
`others/acceptance/seed_lab.py`) to stop inserting the columns in the SAME change.

### 4.10 Girl's lab-topic name emoji (DECISION)
`topic_title` glyph (text emoji in the NAME — NOT the topic `icon_custom_emoji_id`): **⏳** `ANNOUNCED`
(sent, awaiting arrival) · **🔵** `ARRIVED` + slots incomplete (arrived, still collecting) · **🟢**
`ARRIVED` + slots complete (all analyses collected) · **❌** `NO_SHOW`/`CANCELLED`. The glyph now reads
`status` + completeness (`snapshot` N/N), available at the rename call sites (arrival + each file
intake). File-level problems (duplicate/foreign/unreadable) stay INSIDE the topic (verdict lines), not
in the name.

### 4.11 Negative-markers map (reference — where "bad events" are recorded today)
So new anomaly signals (4.9 duplicate, 4.10 emoji) land consistently with the existing model. There is
NO single unified "problem flag" — negatives live in three mechanisms:
- **Potential `candidate_events`** (append-only, per girl): `contact_rejected`, `contact_archived`,
  `contact_returned_to_queue`, `contact_not_joined_program`, `action_cancelled`, `dif_skipped`,
  `not_flown`, `lab_no_show`, `analysis_donor_result`(payload `verdict=rejected`),
  `identity_check_pending`, `contact_link_suspected`.
- **Lab**: `lab_sends.status` (`no_show`/`cancelled`); `lab_events` (`analysis_rejected`, `no_show`,
  `cancelled`, `file_queued`); `FileVerdict` in `snapshot.file_trail[]` (`rejected_foreign`,
  `rejected_old`, `not_in_panel`, `duplicate`, `not_a_form`, `unreadable`, `queued`, `not_an_ultrasound`).
- **Derived status**: `CardMode` (`rejected`, `age_stop`, `other_active`), `FinalStatus`
  (`rejected`/`archived`/`returned_to_queue`), `ReasonCode` (`no_show`, `lab_no_show`, `not_treated`,
  `doctor_reject`, …); passport `mrz_ok=false` → ⚠️ MRZ mismatch on the confirm.
- **Fraud-adjacent precedent** for 4.9: `identity_check_pending` + card `pending_identity`,
  `contact_link_suspected`, MRZ mismatch. Money anti-fraud (purchase-control) is DESIGNED but NOT built
  (Конвейер-3 Treatment).

### 4.12 Lab intake — lively PROGRESS acks (verdicts/итог UNCHANGED)
Scope is NARROW and applies ONLY to the progress/waiting moments (the "smiley" places). The RESULT
verdicts stay **exactly as they are** (`🟢 Принято`, `🟢 Принято, старше недели`, `⛔ Другое имя`,
`⛔ Старше 2 недель`, `⛔ Нет в списке`, `🔁 Дубликат`, `⚠️ Не результат анализа`, `⚠️ Не удалось
прочитать`, `⚠️ Это не видео УЗИ`) and so do the retry banners (`⚠️ Не удалось загрузить…`,
`⚠️ Не удалось обработать…`). The board card headers (`⏳ Проверяю`/`🟡 Собираю`/`🟢 Собрано`) also stay.

What changes = the PROGRESS block, made lively via small per-stage POOLS (icon+words rotate, on-topic).
**Same stages for video AND documents** (video's "processing" step just lasts longer — same text):
- **received** (immediate on file arrival — today it is SILENT): `📥 Получил файл` · `📄 Есть, вижу файл`
  · `📎 Файл у меня`
- **queued** (when it waits — `lab_intake_queue` / `FileVerdict.QUEUED`, today `⏳ Ожидает обработки`):
  `⏳ В очереди, скоро обработаю` · `🕐 Встал в очередь, подождите`
- **processing/reading** (during montage+vision — today SILENT; this is what shows WHILE waiting):
  `🔎 Читаю…` · `👀 Смотрю…` · `🧐 Разбираю…`

Then the EXISTING verdict reply follows, unchanged. Sequence in the topic: `[получил/обрабатываю…]` →
`[verdict]`.

Mechanism (owner-shown 2026-07-07): **NO new file** — the pools are small lists in the existing
`apps/lab/features/board/templates.py` (`BoardTemplates`), each entry a bilingual `_t(ru=…, uz=…)`; one
picker `received_ack(is_video, file_seq)` / per-stage picker returns `pool[file_seq % len(pool)]` —
**deterministic rotation** by file index ("каждый раз чуть разный"). Code-side, NOT brain-composed (the
ack must fire before the read). The received/processing acks are sent from the intake task
(`apps/lab/features/board/handlers.py`), the queued one at enqueue.

### 4.13 Group/batch file drops — sequential order + one batch ack (DECISION)
**Today (the bug):** the lab file handler `@router.message(F.photo|F.document|F.video)`
(`handlers.py:188`) fires per message and dispatches a fire-and-forget task per file
(`_fire_and_forget_intake` → `asyncio.create_task(intake_file)`, `handlers.py:51-55`). A Telegram
album arrives as N separate messages sharing `media_group_id`, which is NOT read. So N files → N
parallel tasks → non-deterministic order (the 2nd or last can start first) AND N separate replies in
a row.

**Fix — two parts:**
1. **Sequential per send (1→2→3→4).** Serialize intake per `send_id` — a per-send FIFO queue (or an
   `asyncio.Lock` keyed by `send_id`) so files are processed strictly in arrival order, one at a time,
   not as racing tasks. (The DB write is already row-locked in `record`; this serializes the slow
   read+reply too, which is what currently reorders.)
2. **Batch detection + ONE ack.** Coalesce a burst into a single batch: by `media_group_id` (album)
   AND a short debounce window (~1.5 s) for rapid UNGROUPED drops. On a batch, post ONE ack
   `📥 Принимаю файлы (N), обрабатываю по очереди…` instead of N, process them in arrival order, then
   the existing per-file verdicts. A single file — or one chosen later, separately — behaves exactly as
   today (no batching).

**Interplay with §4.12:** for a batch, the received/processing pool collapses to the single batch ack
above; each file's VERDICT still posts per file (verdicts unchanged).

## 5. Grill results
_TBD at finalization._

## 6. Self-review
_TBD at finalization._

## 7. Out of scope
See §1. Further items pending from ongoing owner testing.
