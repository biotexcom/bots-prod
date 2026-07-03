# Conveyor-1a · Foundation "vision + capture + storage" — Implementation Plan

> **For agentic workers:** the dev cycle FORBIDS subagents for Execute work
> (`process.md`). Execute this plan **task-by-task in a fresh `/clear`'d Execute
> session** via the `dev-execute` skill (TDD, one green commit per task). Steps use
> checkbox (`- [ ]`) syntax.

**Goal:** Build the invisible conduit foundation — a `VisionReader` port with a
Gemini-primary / Claude-fallback adapter behind the unchanged `read_file`, a total
file-capture layer writing a `files` row + a GCS blob per inbound file, and a
100 %-coverage `llm_usage` table — and swap the lab intake's vision backend onto it.

**Architecture:** Hexagonal ports & adapters (design §2.1). `DocumentReaderService`
keeps its external contract but delegates to a `VisionReader` port with two adapters:
`GeminiVisionReader` (primary, reads `gs://` natively from the GCS archive) and
`ClaudeVisionReader` (fallback = today's Opus-vision path, with video → ffmpeg
montage). A code-driven `FileCaptureService` (never an MCP tool) writes one `files`
row + one GCS object per inbound file, unconditionally and before the model runs.
All external calls sit behind ports → the suite is green with zero real Gemini/GCS.

**Tech Stack:** Python 3.13, asyncpg (Postgres, `call_bot` schema), Dishka DI,
`google-genai` (Vertex, already present), `google-cloud-storage` (new), `stamina`,
`structlog`, aiogram (lab intake seam), pytest-asyncio (`asyncio_mode="auto"`).

## Global Constraints

- **Language:** every artifact (code, comments, docs, this plan) is **English-only**
  (owner rule 2026-07-03). Bilingual `_t(ru, uz)` applies only to trainee-facing UI —
  1a has NO trainee-facing UI, so no `_t` is needed here.
- **Migrations are additive-only** (`database.md` #18/#19): new `conduit` namespace,
  new tables, no edits to applied migrations, backward-read compatible.
- **`content_hash` is NOT unique** (design grill-3 / §4.4): one `files` row PER
  OCCURRENCE — a global unique index would lose a second girl's identical-bytes file.
- **No real external call in tests** (`testing.md` #25): every adapter is replaced by
  `AsyncMock` / a fake; a real Gemini/GCS run happens only on LAB in Post-work.
- **DB types** (`database.md` #3): `bigint`, `text`, `timestamptz`, `numeric` — PK
  `bigint GENERATED ALWAYS AS IDENTITY`. Index every FK / WHERE column.
- **Structured logging** (`logging.md`): every new path emits `*_started` /
  `*_completed` at INFO with `flow_run_id` + `contact_id` + `provider`; every vision /
  GCS / credit error goes through the single choke point `log_claude_error` /
  `logger.exception` → error topic. NEVER log raw bytes (log `type+size+id`).
- **Async** (`async-python-patterns`): the `google-cloud-storage` client is SYNCHRONOUS
  → every call wrapped in `asyncio.to_thread`. Fire-and-forget only via a strong-ref
  `set()` + `add_done_callback`. Trainee UI never waits >500 ms (capture already runs
  fire-and-forget off the trainee action).
- **Errors** (`error-handling.md`): narrow excepts (never bare `except Exception` for
  degradation); `raise X from e`; log OR raise; the vision empty/SAFETY/error path
  never becomes a silent empty success.
- **Enums, not free text** (design §2.7): `provider` / `source` / `category` are
  `StrEnum` in `libs/models/enums.py`; `FileRef` / `FileRecord` are
  `@dataclass(frozen=True, slots=True)`.
- **Test command** (`testing.md` #1): `pytest tests/apps/lab/ tests/libs/` for this
  phase; the dedicated test-PG container must be up (`dev-setup.md`).

---

## Context briefing

**Read FIRST (in full):**
- The design — `docs/development/plans/2026-07-03-conduit-1a-vision-capture-design.md`
  (the source of truth for every decision here).
- The foundation — `docs/development/plans/2026-07-02-conduit-0-foundation-design.md`
  §7 (vision), §9 (data), §10 (capture/storage), §17 (build-map).
- Rules (auto-loaded, but re-read the touched ones): `dependency-injection.md`
  (§6 provider assembly, §15 Gemini dual-role), `database.md`, `error-handling.md`,
  `logging.md`, `testing.md`, `handlers.md`, `timezone.md`.

**Architecture facts an executor MUST know (verified against the code this session):**
- `read_file` is an MCP tool (`libs/llm/mcp/tools/read_file.py`) whose input schema is
  `{prompt}` only. The lab operator (a Claude subprocess) calls it; its `_run` resolves
  `DocumentReaderService` from `ctx.container` (the APP parent) and calls
  `service.read(telegram_id, prompt)`. Today `DocumentReaderService`
  (`libs/llm/engine/document_reader.py`) holds ONE `ClaudeProcessManager` (the
  DOCUMENT_READER surface, Opus vision) which reads the file from a DISK PATH embedded
  in the free-text prompt. **1a swaps this backend; the tool's external `{prompt}`
  schema does NOT change.**
- `ToolContext` (`libs/llm/mcp/registry.py`) is `frozen=True, slots=True` and already
  carries `file_kind: str | None` — "CODE-supplied … set by the conduit orchestrator at
  the seam — deterministic, never a model arg". **We add `file_id: str | None` the same
  way** (Clarify D1).
- The only production caller of `read_file` / `DocumentReaderService` is the lab
  operator (grep-confirmed). Blast radius = `apps/lab/`.
- Lab intake seam: `apps/lab/features/board/handlers.py::on_premature_file` extracts
  `(file_id, file_kind)` and fire-and-forgets `LabIntakeService.intake_file(...)`
  (`apps/lab/services/lab_intake_service.py`). `intake_file` today: video →
  `extract_montage(local_file)` DIRECTLY (line 235), then the operator reads the montage
  image via `read_file`; photo/document → download to scratch, operator reads the scratch
  path. `intake_queue_poller.py` re-runs `intake_file(attempt>0)` on retry.
- `LabSend` (`apps/lab/models/send.py`) has NO `contact_id` — the lab flow is keyed by
  passport, not a `contacts.id`. So at lab intake `files.contact_id = NULL` and the GCS
  prefix is `unassigned/` (Clarify D2).
- Gemini reuse (`libs/llm/gemini/`): `build_gemini_client(settings)` (Vertex, native
  HTTP retry via `HttpRetryOptions`), `PRICING`/`PriceRow` + `usage_to_cost(usage, model)
  -> CostBreakdown`, the safety-OFF pattern (`_OFF_CATEGORIES` + `SafetySetting(
  threshold="BLOCK_NONE")`), the async call `await client.aio.models.generate_content(
  model, contents, config)`, `resp.usage_metadata` / `.text` / `.candidates`,
  `errors.APIError`, `_error_signal(exc)`.
- `StreamEvent` (`libs/llm/engine/claude_process_manager.py`) carries ONLY `kind` +
  `text` — **no token counts** (Clarify D5 — the Claude-fallback `llm_usage` row records
  best-effort/zero tokens; real Claude accounting is a documented follow-up).
- `db/migrate.py` — `MIGRATION_NAMESPACES` is a hardcoded dict; the tracking table PK is
  `(namespace, filename)` (composite, since migration 003). Adding a namespace = one dict
  entry; the runner already supports arbitrary namespaces (Open-item #1 → resolved).
- `get_libs_providers()` (`libs/providers/__init__.py`) is a MANUAL list, NOT
  auto-discovered — the 4 new libs providers MUST be registered there (Clarify D7; the
  design's "zero edits to composition root" is inaccurate for LIBS providers).

**Out of scope (do NOT build in 1a):** any manager/trainee screen or button; the
`call_bot.managers` split (→1b); `libs/lab_link` ports (→1c); slotting / `record_analysis`
changes / FHIR analysis fields (→1d); passport vision as a distinct flow (→1c); the
per-file Gemini-Flash `category` auto-labelling (later — in 1a everything is
`category='unclassified'`); embeddings / "AI verdict"; surfacing Claude CLI token usage
(follow-up, see Clarify D5).

## Skill audit trail (§2 — MANDATORY)

- **async-python-patterns** — READ in full. `to_thread` copies contextvars (used for
  every sync GCS call); fire-and-forget = strong-ref `set()` + `add_done_callback`
  (the `llm_usage` write); never bare `create_task`.
- **error-handling-patterns** — READ in full. Handler matrix; narrow excepts; `raise X
  from e`; log OR raise; SDK-native retry reused (don't hand-roll what the SDK does).
- **structured-logging** — READ in full. `*_started`/`*_completed`, snake_case events,
  `bound_contextvars(flow_run_id=…)`, `logger.exception`, never raw bytes/PII-as-secrets.
- **python-testing-strategies** — READ in full. Testing pyramid (unit service / repo
  integration / e2e), mock at boundary, `AsyncMock(spec=…)`. NOTE: the PROJECT rule
  `testing.md` overrides the skill's Supabase/strict specifics — this repo uses asyncpg +
  `asyncio_mode="auto"` (no `@pytest.mark.asyncio`), per-worker Postgres, `stamina.set_testing`.
- **python-design-patterns** — READ in full. Adapter (Pattern 9) = the `VisionReader` /
  `BlobStore` ports; Protocol over ABC; start-with-functions.
- **postgres-patterns** — READ in full. `bigint GENERATED ALWAYS AS IDENTITY`,
  `text`/`timestamptz`/`numeric`, index every FK/WHERE, narrow asyncpg excepts, partial
  index for the sparse `contact_id`.
- **context7** — QUERIED (not memory) for `google-genai` + `google-cloud-storage` — see
  the External-API ledger below (every line cited).
- **python-idioms** — SKIP (proof): idiom-level; the canonical patterns are mirrored from
  shipped code (`review.py`, `cost.py`, `lab_repo.py`) and applied throughout; no novel
  idiom surface.
- **python-layered-architecture** — SKIP (proof): the placement is dictated by the design
  §2.6 (`libs/vision`, `libs/storage`, `libs/files`, `libs/llm/usage.py`); deps point down
  (adapters → ports; no `libs/` → `apps/` import); no cross-project import — matches the
  in-context `CLAUDE.md` monorepo-boundary rule.
- **fastapi-patterns / telegram-features / redis-patterns / docker-patterns** — SKIP
  (proof): 1a adds no FastAPI route, no new bot API method/handler-update type (mock parity
  N/A), no new Redis state, no compose change. The lab intake seam reuses the EXISTING
  aiogram handler + fire-and-forget task; no new Telegram surface.
- **test-quality / python-performance** — SKIP (proof): thin adapters/repos (test-quality's
  own "when NOT" excludes them); the only perf-sensitive point (1 GB video) is handled by
  streaming file upload/hash (no full in-memory load) — called out in Task 7/13, not a hot
  CPU path.

## Clarify log (every ambiguity → its resolution; nothing left open)

- **D1 — how `read_file` learns WHICH file to read.** RESOLVED: thread `file_id` into
  `ToolContext` (exactly like the shipped `file_kind`), set by `LabIntakeService._run_operator`
  at the seam. `read_file._run` passes `ctx.file_id` to `DocumentReaderService.read`, which
  looks the `FileRecord` up in `FilesRepository` by `telegram_file_id` (latest row for that
  id) → builds the `FileRef`. This is deterministic and media-group-safe (the design's
  concern, §4.1) — strictly better than parsing the brain's free-text echo, and it satisfies
  the design's stated mechanism ("resolution is a `files`-row lookup by `telegram_file_id`").
  ⚠️ Owner may veto (design §4.1 text says "the file_id the brain echoes"; this sources the
  SAME id deterministically from `ctx`). If `ctx.file_id` is None → `logger.error` → topic +
  `unreadable` (never a silent wrong-file read).
- **D2 — `contact_id` at lab intake.** RESOLVED: `NULL` (`LabSend` has no `contact_id`);
  GCS prefix `unassigned/`. Consistent with `files.contact_id` nullable + `ON DELETE SET NULL`.
- **D3 — `mime` for capture / `Part.from_uri`.** RESOLVED: thread the Telegram-provided mime
  from `handlers.py::_extract_file` (`message.document.mime_type` / `message.video.mime_type`;
  `image/jpeg` for `message.photo`) through `intake_file` → `capture`. Fallback
  `mimetypes.guess_type(local_path)` then `application/octet-stream`.
- **D4 — GCS retry.** RESOLVED: use the SDK's native retry (`google.cloud.storage.retry.
  DEFAULT_RETRY`; uploads retry by default in v3), NOT `@stamina.retry` — consistent with
  `client.py` (which reuses genai's native `HttpRetryOptions`) and the §3 ledger rule "reuse
  the SDK's native retry, don't hand-roll what it does". (Supersedes the design §4.5 "@stamina.retry"
  phrasing.)
- **D5 — Claude-fallback `llm_usage` tokens.** RESOLVED: `StreamEvent` exposes NO tokens.
  The fallback writes a `provider="claude"` row (so 100 % "a row per call" holds) with
  best-effort tokens (0) + `logger.warning("llm_usage_claude_tokens_unavailable")`. Real
  Claude token accounting (parse the CLI result message) is a **follow-up** (owner-proposals).
- **D6 — Gemini "empty/SAFETY" detection.** RESOLVED: a fallback signal (NOT immediate
  `unreadable`) when ANY of: `resp.candidates` empty; `candidates[0].finish_reason` in the
  block set `{SAFETY, RECITATION, PROHIBITED_CONTENT, SPII, BLOCKLIST, IMAGE_SAFETY,
  IMAGE_PROHIBITED_CONTENT}`; `resp.prompt_feedback.block_reason` set; empty `resp.text`.
- **D7 — libs-provider registration.** RESOLVED: edit `get_libs_providers()` to add the 4
  new providers (it is a manual list). Replace the old `DocumentReaderProvider` in
  `claude_pools.py` with the new `VisionProvider` (design §2.6).
- **D8 — package layout.** FOLLOW the design §2.6 proposal (`libs/vision/`, `libs/storage/`,
  `libs/files/`, `libs/llm/usage.py`, `db/migrations/conduit/`). ⚠️ Owner-confirm-before-Execute
  gate (design §2.6) — surfaced in the hand-off.
- **D9 — memory safety for the 1 GB video.** RESOLVED: `BlobStore` streams — `put_file(path)`
  = `upload_from_filename` and `download(gs_uri, dest)` = `download_to_filename`; the content
  hash streams the file in chunks. Bytes are NEVER fully loaded into memory. Gemini reads the
  `gs://` URI directly (no bytes flow through the vision path at all).
- **D10 — `surface` in the `llm_usage` row.** RESOLVED: thread `surface: str` through
  `VisionReader.read(...)` (a small extension of the design §4.1 signature) — `read_file._run`
  passes `ctx.surface.value if ctx.surface else "document_reader"`.

## External-API verification ledger (context7 — every line PROVEN, cited)

**`google-genai` — `/googleapis/python-genai` (already a dependency):**
- [x] Call: `resp = await client.aio.models.generate_content(model=…, contents=[…], config=…)`
  — async form confirmed (docs `client.aio.models.generate_content_stream`; the non-stream async
  form is used in shipped `review.py`).
- [x] File part: `types.Part.from_uri(file_uri="gs://…", mime_type="…")` — confirmed for Vertex
  GCS (docs "Stream Image Content from GCS"). On Vertex there is NO Files API → large files ONLY
  via `gs://` (verified in the design §4.6).
- [x] Config: `types.GenerateContentConfig(safety_settings=[types.SafetySetting(category=c,
  threshold="BLOCK_NONE")], response_mime_type="application/json")` — mirrors shipped `review.py`.
- [x] Response: `resp.candidates[i].finish_reason` (enum `FinishReason`: STOP, MAX_TOKENS, SAFETY,
  RECITATION, LANGUAGE, OTHER, BLOCKLIST, PROHIBITED_CONTENT, SPII, IMAGE_SAFETY,
  IMAGE_PROHIBITED_CONTENT, …); `resp.candidates[i].content.parts[].text`; `resp.text`
  (convenience, empty/None when blocked); `resp.prompt_feedback.block_reason` (set only when NO
  candidate produced due to a content violation).
- [x] Usage: `resp.usage_metadata.{prompt_token_count, candidates_token_count, thoughts_token_count,
  cached_content_token_count, total_token_count}` (all `Optional[int]`) — consumed by the shipped
  `usage_to_cost(usage, model)`.
- [x] Errors: `from google.genai import errors`; `errors.APIError` (base, `.code` + `.message`),
  subclasses `errors.ClientError` (4xx) / `errors.ServerError` (5xx). The client RETRIES 408/429/5xx
  natively (client-level `HttpRetryOptions`, set in `client.py`) → the reader catches `errors.APIError`
  only for EXHAUSTED retries → fallback signal.
- [x] Retry/backoff already provided: yes (client `HttpRetryOptions`) — do NOT stamina-retry the call.
- [x] Schema limits: N/A — the vision reader does NOT use `response_schema` (it parses free JSON via
  the shipped `parse_document_reply`, which strips fences); no nested-schema Vertex-400 risk.

**`google-cloud-storage` — `/googleapis/python-storage` v3.3 (NEW dependency):**
- [x] Client: `from google.cloud import storage; storage.Client(project=…)` — ADC via
  `GOOGLE_APPLICATION_CREDENTIALS` (the same SA env the Gemini client already sets in `client.py`).
- [x] Upload (stream): `blob = client.bucket(name).blob(key); blob.upload_from_filename(path,
  content_type=mime, retry=DEFAULT_RETRY)` — streams from disk (no in-memory load).
- [x] Download (stream): `client.bucket(name).blob(key).download_to_filename(dest, retry=DEFAULT_RETRY)`.
- [x] Retry: `from google.cloud.storage.retry import DEFAULT_RETRY` — uploads/metadata/deletes retry
  by DEFAULT in v3 (README "object upload … methods now have retries enabled by default").
- [x] Errors (retryable set): `from google.api_core import exceptions` — `TooManyRequests` (429),
  `InternalServerError` (500), `BadGateway` (502), `ServiceUnavailable` (503) (docs "Define Custom
  Retryable Exceptions"); non-retryable: `NotFound` (404), `Forbidden` (403). We catch
  `google.api_core.exceptions.GoogleAPIError` at the capture boundary → `logger.exception` → topic.
- [x] Sync client → `asyncio.to_thread` on EVERY call (client is synchronous; verified — no `aio`).
- [x] Thread-safety: the `storage.Client` is safe to share across threads (independent requests); one
  APP-scope client, bucket/blob created per call inside `to_thread`.

---

## File Structure (created / modified)

**Created:**
- `libs/vision/__init__.py`, `libs/vision/reader.py` (`FileRef` + `VisionReader` Protocol),
  `libs/vision/gemini_reader.py`, `libs/vision/claude_reader.py`, `libs/vision/frames.py` (moved).
- `libs/storage/__init__.py`, `libs/storage/blob.py` (`BlobStore` Protocol), `libs/storage/gcs.py`.
- `libs/files/__init__.py`, `libs/files/model.py` (`FileRecord`), `libs/files/repo.py`
  (`FilesRepository`), `libs/files/capture.py` (`FileCaptureService`).
- `libs/llm/usage.py` (`LlmUsageRecorder` + `LlmUsageRow` + repo helper).
- `db/migrations/conduit/001_files.sql`, `db/migrations/conduit/002_llm_usage.sql`.
- `libs/providers/vision.py`, `libs/providers/storage.py`, `libs/providers/files.py`,
  `libs/providers/llm_usage.py`.
- `docs/system/libs/vision-capture.md` (system spec, knowledge-sync).
- Tests mirroring each new module under `tests/libs/…`.

**Modified:**
- `libs/models/enums.py` (+3 StrEnum), `libs/core/config.py` (+`gcs_files_bucket`),
  `pyproject.toml` (+`google-cloud-storage`), `.env` / `.env.test` (+`GCS_FILES_BUCKET`).
- `db/migrate.py` (+`conduit` namespace), `tests/libs/test_migrate_fresh_db.py` (count 21→23).
- `libs/llm/engine/document_reader.py` (`DocumentReaderService` onto the port).
- `libs/llm/mcp/registry.py` (`ToolContext.file_id`), `libs/llm/mcp/tools/read_file.py` (pass it).
- `libs/providers/claude_pools.py` (remove old `DocumentReaderProvider`),
  `libs/providers/__init__.py` (`get_libs_providers` += 4).
- `apps/lab/services/lab_intake_service.py` (capture seam + video rewire; drop direct montage),
  `apps/lab/services/intake_queue_poller.py` (retry path threads mime).
- Repoints for the `video_frames.py` move: `tests/apps/lab/services/test_video_frames.py`,
  `tests/apps/lab/services/test_lab_intake_video.py`, `tests/apps/lab/e2e/test_intake_flow.py`,
  `tests/apps/lab/fixtures/video/README.md`, `docs/system/apps/lab/intake.md`.
- Test updates: `tests/libs/llm/engine/test_document_reader.py`,
  `tests/libs/llm/mcp/test_read_file_tool.py` (+`make_tool_context` fixture),
  `tests/apps/lab/services/test_intake_prompt.py`, `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/services/test_intake_poller.py`, `tests/apps/lab/features/board/test_handlers.py`,
  `tests/apps/lab/providers/test_intake_provider.py`, `tests/libs/providers/test_claude_pools.py`.

## Norms & Safeguards

- **Invariant:** every inbound file → exactly one `files` row, ALWAYS, even if the GCS
  upload or the model call fails (`telegram_file_id` is the second source; `gs_uri` may be NULL).
- **Invariant:** the vision path never returns a silent empty success — empty/SAFETY/error →
  fallback → dead-letter (`unreadable` + error-topic line).
- **Naming:** `FileRef` (vision handle) vs `FileRecord` (DB row) — do not conflate.
- **Do NOT** make capture an MCP tool (the model could forget it) — it is plain code at the seam.
- **Do NOT** load a whole video into memory — stream via `upload_from_filename` / chunked hash.
- **Do NOT** add a `unique(content_hash)` index — a per-occurrence row is mandatory.

---

## Task graph

Order = dependency order. `[P]` = independent of same-batch tasks.

| # | Task | Depends on |
|---|---|---|
| 1 | Enums (`LlmProvider`/`FileSource`/`FileCategory`) `[P]` | — |
| 2 | Config + deps (`gcs_files_bucket`, `google-cloud-storage`) `[P]` | — |
| 3 | Migration namespace `conduit` + `files` + `llm_usage` SQL + runner test | — |
| 4 | `VisionReader` port + `FileRef` `[P]` | — |
| 5 | Move `video_frames.py` → `libs/vision/frames.py` + repoint `[P]` | — |
| 6 | `FileRecord` + `FilesRepository` | 3 |
| 7 | `BlobStore` port + `GcsStore` | 2 |
| 8 | `LlmUsageRecorder` + row/repo | 1, 3 |
| 9 | `GeminiVisionReader` | 4, 8 |
| 10 | `ClaudeVisionReader` fallback | 4, 5, 7, 8 |
| 11 | `DocumentReaderService` onto the port + `FileRef` resolution | 4, 6, 9, 10 |
| 12 | `ToolContext.file_id` + `read_file` passes it | 11 |
| 13 | `FileCaptureService` | 6, 7 |
| 14 | Wire capture into lab intake + queue poller + video rewire | 12, 13 |
| 15 | Dishka providers (4) + `get_libs_providers` + retire old provider | 7, 8, 9, 10, 11, 13 |
| 16 | Knowledge sync — system spec `vision-capture.md` | 1–15 |

---

### Task 1: Enums

**Files:**
- Modify: `libs/models/enums.py`
- Test: `tests/libs/models/test_enums.py`

**Interfaces:**
- Produces: `LlmProvider{GEMINI="gemini", CLAUDE="claude"}`;
  `FileSource{LAB="lab", MANAGER="manager", DOCTOR="doctor", HARVEST="harvest"}`;
  `FileCategory{UNCLASSIFIED="unclassified", PASSPORT="passport", ANALYSIS_FORM="analysis_form",
  CONCLUSION="conclusion", ULTRASOUND_VIDEO="ultrasound_video", RECEIPT="receipt", OTHER="other"}`.

- [ ] **Step 1 — failing test** (append to `tests/libs/models/test_enums.py`):
```python
from libs.models.enums import FileCategory, FileSource, LlmProvider


def test_llm_provider_values() -> None:
    assert LlmProvider.GEMINI == "gemini"
    assert LlmProvider.CLAUDE == "claude"


def test_file_source_values() -> None:
    assert {s.value for s in FileSource} == {"lab", "manager", "doctor", "harvest"}


def test_file_category_default_and_members() -> None:
    assert FileCategory.UNCLASSIFIED == "unclassified"
    assert "ultrasound_video" in {c.value for c in FileCategory}
```
- [ ] **Step 2 — run, expect FAIL:** `pytest tests/libs/models/test_enums.py -q` → ImportError.
- [ ] **Step 3 — implement:** add the three `StrEnum` classes to `libs/models/enums.py`
  (docstrings note: stored as text; only `UNCLASSIFIED` is WRITTEN in 1a — the rest are ready
  for the later Gemini-Flash classifier).
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): file/provider StrEnums"`.

**DoD:** `LlmProvider`/`FileSource`/`FileCategory` importable; all values snake_case strings.

---

### Task 2: Config + dependency `[P]`

**Files:**
- Modify: `libs/core/config.py`, `pyproject.toml`, `.env`, `.env.test`
- Test: `tests/libs/core/test_config.py` (or the existing config test module)

**Interfaces:**
- Produces: `Settings.gcs_files_bucket: str = ""` (env `GCS_FILES_BUCKET`).

- [ ] **Step 1 — failing test:**
```python
def test_gcs_files_bucket_defaults_empty(monkeypatch) -> None:
    monkeypatch.delenv("GCS_FILES_BUCKET", raising=False)
    from libs.core.config import Settings
    s = Settings(bot_token="x", database_url="postgres://x", debug=True)
    assert s.gcs_files_bucket == ""
```
- [ ] **Step 2 — run, expect FAIL** (attribute missing).
- [ ] **Step 3 — implement:**
  - `libs/core/config.py`: add `gcs_files_bucket: str = ""` next to the `gemini_*` fields
    (comment: prod `clinic-bot-files-prod` / dev `clinic-bot-files-dev`; empty → `GcsStore`
    fails loud at resolution, like `build_gemini_client`).
  - `pyproject.toml`: add `google-cloud-storage>=3.3` to the main dependencies; run
    `uv lock` (or `uv add google-cloud-storage`).
  - `.env`: `GCS_FILES_BUCKET=clinic-bot-files-prod`; `.env.test`:
    `GCS_FILES_BUCKET=clinic-bot-files-dev` (buckets already created — hand-off prerequisites).
- [ ] **Step 4 — run, expect PASS;** also `uv run python -c "import google.cloud.storage"` succeeds.
- [ ] **Step 5 — commit:** `git commit -m "chore(conduit-1a): GCS bucket setting + google-cloud-storage dep"`.

**DoD:** `Settings().gcs_files_bucket` reads `GCS_FILES_BUCKET`; the storage lib imports.

---

### Task 3: Migration namespace `conduit` + `files` + `llm_usage`

**Files:**
- Create: `db/migrations/conduit/001_files.sql`, `db/migrations/conduit/002_llm_usage.sql`
- Modify: `db/migrate.py` (register namespace), `tests/libs/test_migrate_fresh_db.py`
- Test: `tests/libs/test_migrate_fresh_db.py`

**Interfaces:**
- Produces: tables `call_bot.files`, `call_bot.llm_usage` (schemas below, verbatim from design
  §4.4/§4.6). Namespace `conduit` applied AFTER `call_bot` (the `files` FK needs `contacts`).

- [ ] **Step 1 — update the runner test** (it is the failing test):
  - In `test_fresh_db_migrations_complete`: change `assert applied == 21` → `assert applied == 23`
    and update the comment to `# 17 call_bot + 2 potential + 2 lab + 2 conduit`.
  - Add to the table-existence loop: `"files"`, `"llm_usage"`.
- [ ] **Step 2 — run, expect FAIL:**
  `pytest tests/libs/test_migrate_fresh_db.py::test_fresh_db_migrations_complete -q` → count 21≠23 /
  missing tables.
- [ ] **Step 3 — implement:**
  - `db/migrate.py`: add `"conduit": _ROOT / "conduit"` to `MIGRATION_NAMESPACES` **after**
    `"lab"` (dict insertion order = apply order; `files` FK → `call_bot.contacts` needs call_bot first).
  - `db/migrations/conduit/001_files.sql`:
```sql
CREATE TABLE IF NOT EXISTS call_bot.files (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contact_id       bigint REFERENCES call_bot.contacts(id) ON DELETE SET NULL,
  category         text NOT NULL DEFAULT 'unclassified',
  telegram_file_id text,
  gs_uri           text,
  content_hash     text NOT NULL,
  mime             text,
  size_bytes       bigint,
  source           text NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  created_by       bigint
);
CREATE INDEX IF NOT EXISTS idx_files_hash    ON call_bot.files (content_hash);
CREATE INDEX IF NOT EXISTS idx_files_contact ON call_bot.files (contact_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_files_tg      ON call_bot.files (telegram_file_id, id DESC);
```
  (`idx_files_tg` supports the D1 "latest row by `telegram_file_id`" resolution;
  `content_hash` index is a dedup LOOKUP, NOT unique — grill-3.)
  - `db/migrations/conduit/002_llm_usage.sql`:
```sql
CREATE TABLE IF NOT EXISTS call_bot.llm_usage (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider     text NOT NULL,
  surface      text NOT NULL,
  contact_id   bigint,
  tokens_in    bigint NOT NULL DEFAULT 0,
  tokens_out   bigint NOT NULL DEFAULT 0,
  cost_usd     numeric(10,4) NOT NULL DEFAULT 0,
  purpose      text,
  created_at   timestamptz NOT NULL DEFAULT now()
);
-- NOTE: tokens_* are bigint (database.md #3 "bigint not int") — corrects the design §4.6 `integer`
-- (Gemini Plan-review 2026-07-03, confirmed). `contact_id` has NO FK by design (an accounting log
-- must survive a contact deletion + may record usage before/without a contacts row) — confirm at Execute.
CREATE INDEX IF NOT EXISTS idx_llm_usage_provider ON call_bot.llm_usage (provider, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_llm_usage_contact  ON call_bot.llm_usage (contact_id) WHERE contact_id IS NOT NULL;
```
- [ ] **Step 4 — run, expect PASS:** `pytest tests/libs/test_migrate_fresh_db.py -q` (needs the
  test-PG container up).
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): conduit migration namespace + files + llm_usage tables"`.

**DoD:** a fresh-DB migrate applies 23 migrations and creates `call_bot.files` + `call_bot.llm_usage`
with the indexes above; `content_hash` is NOT unique.

---

### Task 4: `VisionReader` port + `FileRef` `[P]`

**Files:**
- Create: `libs/vision/__init__.py`, `libs/vision/reader.py`
- Test: `tests/libs/vision/test_reader.py`

**Interfaces:**
- Produces:
```python
@dataclass(frozen=True, slots=True)
class FileRef:
    gs_uri: str | None            # gs://… (None only if the GCS upload failed → Claude fallback)
    mime: str
    size: int
    local_path: Path | None = None
    file_id: str | None = None

class VisionReader(Protocol):
    async def read(self, *, ref: FileRef, prompt: str, telegram_id: int,
                   contact_id: int | None, surface: str) -> DocumentFacts: ...
```
  (`DocumentFacts` imported from `libs.llm.engine.document_reader` — unchanged.)

- [ ] **Step 1 — failing test:**
```python
from pathlib import Path
from libs.vision.reader import FileRef, VisionReader


def test_fileref_is_frozen() -> None:
    ref = FileRef(gs_uri="gs://b/k", mime="application/pdf", size=10)
    with pytest.raises(Exception):
        ref.mime = "x"  # frozen


def test_vision_reader_is_runtime_protocol() -> None:
    assert hasattr(VisionReader, "read")
```
- [ ] **Step 2 — run, expect FAIL** (module missing).
- [ ] **Step 3 — implement** `libs/vision/reader.py` (dataclass + `Protocol`; `from __future__
  import annotations`; import `DocumentFacts` under `TYPE_CHECKING`). Empty `__init__.py`.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): VisionReader port + FileRef"`.

**DoD:** `FileRef` frozen/slotted; `VisionReader` Protocol with the exact `read` signature above.

---

### Task 5: Move `video_frames.py` → `libs/vision/frames.py` `[P]`

**Files:**
- Create: `libs/vision/frames.py` (byte-for-byte the current `apps/lab/services/video_frames.py`)
- Delete: `apps/lab/services/video_frames.py`
- Modify (repoint the OLD path — grepped repo-wide this session):
  `apps/lab/services/lab_intake_service.py` (import), `tests/apps/lab/services/test_video_frames.py`,
  `tests/apps/lab/services/test_lab_intake_video.py`, `tests/apps/lab/e2e/test_intake_flow.py`,
  `tests/apps/lab/fixtures/video/README.md`, `docs/system/apps/lab/intake.md`.
- Test: `tests/libs/vision/test_frames.py` (move `tests/apps/lab/services/test_video_frames.py` here).

**Interfaces:**
- Produces: `libs.vision.frames.{build_ffmpeg_args, extract_montage, VideoExtractError, FRAME_COUNT}`
  — identical to today's `apps.lab.services.video_frames` (a pure move; logic unchanged).

- [ ] **Step 1 — move the file:** `git mv apps/lab/services/video_frames.py libs/vision/frames.py`.
- [ ] **Step 2 — move + repoint its test:**
  `git mv tests/apps/lab/services/test_video_frames.py tests/libs/vision/test_frames.py`, then change
  its imports `apps.lab.services.video_frames` → `libs.vision.frames`.
- [ ] **Step 3 — repoint every other OLD-path hit:**
  - `apps/lab/services/lab_intake_service.py`: `from apps.lab.services.video_frames import …` →
    `from libs.vision.frames import …` (this import is removed entirely in Task 14 — the video branch
    stops montaging — but repoint it now so the tree is green between tasks).
  - `tests/apps/lab/services/test_lab_intake_video.py` + `tests/apps/lab/e2e/test_intake_flow.py`:
    the `monkeypatch.setattr("apps.lab.services.lab_intake_service.extract_montage", …)` patch targets
    stay valid ONLY while `lab_intake_service` still imports `extract_montage` — they are rewritten in
    Task 14. For THIS task, only change any direct `from apps.lab.services.video_frames import
    VideoExtractError` → `from libs.vision.frames import VideoExtractError`.
  - `tests/apps/lab/fixtures/video/README.md` + `docs/system/apps/lab/intake.md`: update the path text
    `lab/services/video_frames.py` → `libs/vision/frames.py`.
- [ ] **Step 4 — run, expect PASS:** `pytest tests/libs/vision/test_frames.py tests/apps/lab/ -q`.
- [ ] **Step 5 — commit:** `git commit -m "refactor(conduit-1a): move video_frames → libs/vision/frames (pure move)"`.

**DoD:** `grep -rn "apps.lab.services.video_frames" .` returns nothing; the frames tests pass at the new
path; no logic change.

---

### Task 6: `FileRecord` + `FilesRepository`

**Files:**
- Create: `libs/files/__init__.py`, `libs/files/model.py`, `libs/files/repo.py`
- Test: `tests/libs/files/test_files_repo.py` (real Postgres, mirrors `tests/apps/lab/…/repositories`)

**Interfaces:**
- Produces:
```python
@dataclass(frozen=True, slots=True)
class FileRecord:
    id: int
    contact_id: int | None
    category: str
    telegram_file_id: str | None
    gs_uri: str | None
    content_hash: str
    mime: str | None
    size_bytes: int | None
    source: str
    created_by: int | None

class FilesRepository:
    def __init__(self, pool: asyncpg.Pool) -> None: ...
    async def insert(self, *, contact_id, category, telegram_file_id, content_hash,
                     mime, size_bytes, source, created_by, gs_uri=None) -> FileRecord: ...
    async def set_gs_uri(self, file_id: int, gs_uri: str) -> None: ...
    async def by_telegram_file_id(self, telegram_file_id: str) -> FileRecord | None: ...  # latest
```

- [ ] **Step 1 — failing test** (use the repo-test conftest pattern — `cleanup_pg`, real pool):
```python
async def test_insert_then_lookup_latest_by_file_id(files_repo, make_contact_row) -> None:
    cid = await make_contact_row()  # inserts a call_bot.contacts row, returns id
    rec = await files_repo.insert(
        contact_id=cid, category="unclassified", telegram_file_id="F1",
        content_hash="h", mime="application/pdf", size_bytes=10, source="lab",
        created_by=42,
    )
    assert rec.id > 0 and rec.gs_uri is None
    await files_repo.set_gs_uri(rec.id, "gs://b/k")
    got = await files_repo.by_telegram_file_id("F1")
    assert got is not None and got.gs_uri == "gs://b/k"


async def test_duplicate_hash_is_a_second_row(files_repo) -> None:
    a = await files_repo.insert(contact_id=None, category="unclassified",
        telegram_file_id="A", content_hash="dup", mime=None, size_bytes=1,
        source="lab", created_by=1)
    b = await files_repo.insert(contact_id=None, category="unclassified",
        telegram_file_id="B", content_hash="dup", mime=None, size_bytes=1,
        source="lab", created_by=1)
    assert a.id != b.id  # NOT unique — a row per occurrence
```
- [ ] **Step 2 — run, expect FAIL** (module missing).
- [ ] **Step 3 — implement:** `model.py` (frozen dataclass + a `_from_row(record)` helper);
  `repo.py` (asyncpg, `$1` params, `INSERT … RETURNING *`, `by_telegram_file_id` =
  `SELECT … WHERE telegram_file_id=$1 ORDER BY id DESC LIMIT 1`). NO `@stamina.retry` (asyncpg Pool
  handles reconnection, `error-handling.md` §4). `__slots__` on the repo.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): FileRecord + FilesRepository"`.

**DoD:** insert returns a `FileRecord`; `set_gs_uri` updates; `by_telegram_file_id` returns the LATEST
row; identical `content_hash` yields two rows.

---

### Task 7: `BlobStore` port + `GcsStore`

**Files:**
- Create: `libs/storage/__init__.py`, `libs/storage/blob.py`, `libs/storage/gcs.py`
- Test: `tests/libs/storage/test_gcs.py` (mock `storage.Client` — never a real bucket)

**Interfaces:**
- Produces:
```python
class BlobStore(Protocol):
    async def put_file(self, path: Path, *, key: str, mime: str) -> str: ...   # returns gs_uri
    async def download(self, gs_uri: str, dest: Path) -> None: ...

class GcsStore:                       # BlobStore adapter
    def __init__(self, client: storage.Client, bucket: str) -> None: ...
```

- [ ] **Step 1 — failing test:**
```python
from pathlib import Path
from unittest.mock import MagicMock
from libs.storage.gcs import GcsStore


async def test_put_file_uploads_and_returns_gs_uri(tmp_path) -> None:
    f = tmp_path / "x.pdf"; f.write_bytes(b"data")
    client = MagicMock()
    blob = client.bucket.return_value.blob.return_value
    store = GcsStore(client, "clinic-bot-files-dev")
    uri = await store.put_file(f, key="test/contact_5/1_F1.pdf", mime="application/pdf")
    assert uri == "gs://clinic-bot-files-dev/test/contact_5/1_F1.pdf"
    client.bucket.assert_called_once_with("clinic-bot-files-dev")
    client.bucket.return_value.blob.assert_called_once_with("test/contact_5/1_F1.pdf")
    _, kwargs = blob.upload_from_filename.call_args
    assert kwargs["content_type"] == "application/pdf"


async def test_download_parses_uri_and_writes_dest(tmp_path) -> None:
    client = MagicMock()
    store = GcsStore(client, "b")
    await store.download("gs://other/some/key.mp4", tmp_path / "out.mp4")
    client.bucket.assert_called_once_with("other")
    client.bucket.return_value.blob.assert_called_once_with("some/key.mp4")
```
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement `gcs.py`:**
  - `put_file`: `def _put(): blob = self._client.bucket(self._bucket).blob(key);
    blob.upload_from_filename(str(path), content_type=mime, retry=DEFAULT_RETRY);
    return f"gs://{self._bucket}/{key}"` → `return await asyncio.to_thread(_put)`.
  - `download`: parse `gs://bucket/key` (`bucket, _, key = gs_uri.removeprefix("gs://").partition("/")`);
    `def _get(): self._client.bucket(bucket).blob(key).download_to_filename(str(dest), retry=DEFAULT_RETRY)`
    → `await asyncio.to_thread(_get)`.
  - `from google.cloud.storage.retry import DEFAULT_RETRY`. `__slots__ = ("_client", "_bucket")`.
  - `structlog`: `logger.info("gcs_put"/"gcs_download", key=…, bucket=…)` (NEVER the bytes).
  - `blob.py`: the `Protocol`.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): BlobStore port + GcsStore (to_thread, streamed)"`.

**DoD:** `put_file` builds `gs://{bucket}/{key}`, calls `upload_from_filename(content_type=mime,
retry=DEFAULT_RETRY)` inside `to_thread`; `download` parses the URI + `download_to_filename`.

---

### Task 8: `LlmUsageRecorder`

**Files:**
- Create: `libs/llm/usage.py`
- Test: `tests/libs/llm/test_usage.py` (real Postgres)

**Interfaces:**
- Produces:
```python
class LlmUsageRecorder:
    def __init__(self, pool: asyncpg.Pool) -> None: ...
    async def record(self, *, provider: str, surface: str, contact_id: int | None,
                     tokens_in: int, tokens_out: int, cost_usd: float,
                     purpose: str) -> None: ...
```
  (A write failure is swallowed with the NARROW type `except (asyncpg.PostgresError,
  asyncpg.InterfaceError): logger.exception(...)` — accounting must never break vision, design §4.6.)

- [ ] **Step 1 — failing test:**
```python
async def test_record_writes_row(llm_recorder, pool) -> None:
    await llm_recorder.record(provider="gemini", surface="lab_operator",
        contact_id=None, tokens_in=100, tokens_out=20, cost_usd=0.0012, purpose="vision")
    row = await pool.fetchrow("SELECT * FROM call_bot.llm_usage ORDER BY id DESC LIMIT 1")
    assert row["provider"] == "gemini" and row["tokens_in"] == 100
    assert float(row["cost_usd"]) == pytest.approx(0.0012)


async def test_record_swallows_db_error(monkeypatch) -> None:
    pool = AsyncMock()
    pool.execute.side_effect = asyncpg.PostgresError("down")
    rec = LlmUsageRecorder(pool)
    await rec.record(provider="gemini", surface="s", contact_id=1,
        tokens_in=1, tokens_out=1, cost_usd=0.0, purpose="vision")  # must NOT raise
```
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement:** `record` = `INSERT INTO call_bot.llm_usage (...) VALUES ($1..$7)`
  wrapped in `try/except (asyncpg.PostgresError, asyncpg.InterfaceError): logger.exception(
  "llm_usage_write_failed", provider=provider)`. `logger.info("llm_usage_recorded", provider,
  surface, contact_id, tokens_in, tokens_out, cost_usd, purpose)` on success. `__slots__`.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): LlmUsageRecorder (100% coverage, narrow except)"`.

**DoD:** `record` writes one row; a DB error is logged and swallowed (never raised).

---

### Task 9: `GeminiVisionReader`

**Files:**
- Create: `libs/vision/gemini_reader.py`
- Test: `tests/libs/vision/test_gemini_reader.py` (mock the genai client — never a real Vertex call)

**Interfaces:**
- Consumes: `FileRef`, `VisionReader` (T4); `build_gemini_client`, `PRICING`/`usage_to_cost`,
  `_OFF_CATEGORIES`/`_error_signal` patterns (`libs/llm/gemini/*`); `LlmUsageRecorder` (T8);
  `parse_document_reply` + `DocumentFacts` (`libs/llm/engine/document_reader.py`).
- Produces: `class GeminiVisionReader` implementing `VisionReader`; module const
  `GEMINI_VISION_SEMAPHORE = asyncio.Semaphore(2)`; the neutral extraction prompt is authored via
  `dev-ai-brain` (draft in this task — a module constant `_NEUTRAL_PROMPT`; NOTE: the caller ALSO
  passes a per-file `prompt` — they are concatenated, model persona-neutral, "extract, never diagnose").

- [ ] **Step 1 — failing tests:**
```python
class _Usage:  # stub usage_metadata
    prompt_token_count = 100; candidates_token_count = 20
    thoughts_token_count = 0; cached_content_token_count = 0


def _resp(text, finish="STOP"):
    cand = MagicMock(); cand.finish_reason = finish
    r = MagicMock(); r.text = text; r.candidates = [cand]
    r.prompt_feedback = None; r.usage_metadata = _Usage()
    return r


async def test_gemini_read_parses_and_records_usage() -> None:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_resp('{"doc_type":"analysis_form","fields":{"hb":"120"}}'))
    recorder = AsyncMock()
    reader = GeminiVisionReader(client=client, model="gemini-3.1-pro-preview", recorder=recorder)
    facts = await reader.read(ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", size=1),
        prompt="read", telegram_id=1, contact_id=7, surface="lab_operator")
    assert facts.parse_ok and facts.doc_type == "analysis_form"
    recorder.record.assert_awaited_once()
    _, kw = recorder.record.call_args
    assert kw["provider"] == "gemini" and kw["contact_id"] == 7 and kw["tokens_in"] == 100


async def test_gemini_safety_finish_returns_unreadable_signal() -> None:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(return_value=_resp("", finish="SAFETY"))
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    facts = await reader.read(ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg", size=1),
        prompt="x", telegram_id=1, contact_id=None, surface="lab_operator")
    assert facts.doc_type == "unreadable" and facts.parse_ok is False


async def test_gemini_api_error_returns_unreadable_signal() -> None:
    from google.genai import errors
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(side_effect=errors.APIError(429, {"message": "rl"}))
    reader = GeminiVisionReader(client=client, model="m", recorder=AsyncMock())
    facts = await reader.read(ref=FileRef(gs_uri="gs://b/k", mime="image/jpeg", size=1),
        prompt="x", telegram_id=1, contact_id=None, surface="lab_operator")
    assert facts.doc_type == "unreadable"
```
  (Verify `errors.APIError(429, {"message": "rl"})` matches the installed constructor at Execute; if the
  signature differs, build it via the SDK's documented constructor — this is the one line to confirm
  against the installed package, GROUND-TRUTH.)
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement:**
```python
_BLOCK_FINISH = frozenset({"SAFETY", "RECITATION", "PROHIBITED_CONTENT", "SPII",
                           "BLOCKLIST", "IMAGE_SAFETY", "IMAGE_PROHIBITED_CONTENT"})

async def read(self, *, ref, prompt, telegram_id, contact_id, surface):
    contents = [types.Part.from_uri(file_uri=ref.gs_uri, mime_type=ref.mime),
                f"{_NEUTRAL_PROMPT}\n\n{prompt}"]
    cfg = types.GenerateContentConfig(
        response_mime_type="application/json",
        safety_settings=[types.SafetySetting(category=c, threshold="BLOCK_NONE")
                         for c in _OFF_CATEGORIES])
    with bound_contextvars(flow_run_id=uuid4().hex, provider="gemini", contact_id=contact_id):
        logger.info("vision_gemini_started", model=self._model, mime=ref.mime, size=ref.size)
        try:
            async with GEMINI_VISION_SEMAPHORE:
                resp = await self._client.aio.models.generate_content(
                    model=self._model, contents=contents, config=cfg)
        except errors.APIError as exc:
            log_claude_error(ClaudeBannerTemplates.classify_error(_error_signal(exc)),
                             "vision_gemini_failed", model=self._model, error=str(exc))
            return DocumentFacts(doc_type="unreadable", parse_ok=False, raw=str(exc))
        await self._record(resp, surface, contact_id)          # usage_to_cost → recorder.record
        if self._blocked_or_empty(resp):
            logger.warning("vision_gemini_blocked", finish=_finish(resp))
            return DocumentFacts(doc_type="unreadable", parse_ok=False, raw=resp.text or "")
        facts = parse_document_reply(resp.text or "")
        logger.info("vision_gemini_completed", doc_type=facts.doc_type, parse_ok=facts.parse_ok)
        return facts
```
  `_record`: `b = usage_to_cost(resp.usage_metadata, self._model); await self._recorder.record(
  provider="gemini", surface=surface, contact_id=contact_id, tokens_in=b.prompt_tok,
  tokens_out=b.candidates_tok + b.thoughts_tok, cost_usd=b.cost_usd, purpose="vision")`.
  `_blocked_or_empty`: candidates empty OR `candidates[0].finish_reason` (str-coerced) in
  `_BLOCK_FINISH` OR `prompt_feedback.block_reason` truthy OR `not (resp.text or "").strip()`.
  `_NEUTRAL_PROMPT` — a draft "extract, do not diagnose" instruction + the video branch question
  ("is this ultrasound? region(s)+timecodes? overlay?"); finalize the wording via `dev-ai-brain`.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): GeminiVisionReader (safety-off, gs:// native, usage recorded)"`.

**DoD:** a valid JSON response parses + records one `gemini` usage row; SAFETY/empty/`APIError` →
`unreadable` (fallback signal) + error/warning logged; the semaphore bounds concurrency.

---

### Task 10: `ClaudeVisionReader` fallback

**Files:**
- Create: `libs/vision/claude_reader.py`
- Test: `tests/libs/vision/test_claude_reader.py`

**Interfaces:**
- Consumes: `FileRef`/`VisionReader` (T4); `BlobStore` (T7); `libs.vision.frames.extract_montage` (T5);
  `LlmUsageRecorder` (T8); `ClaudeProcessManager` (DOCUMENT_READER surface) + `parse_document_reply`.
- Produces: `class ClaudeVisionReader` implementing `VisionReader`. Behaviour = today's Opus path:
  download `ref.gs_uri` → scratch (if `local_path` absent), video → `extract_montage`, build a
  disk-path prompt, `mgr.send(remember=False)`, `parse_document_reply`, record `provider="claude"`
  usage (best-effort tokens=0, Clarify D5).

- [ ] **Step 1 — failing test:**
```python
async def test_claude_fallback_reads_via_process_manager(tmp_path) -> None:
    async def _gen(*a, **k):
        yield StreamEvent(kind="end", text='{"doc_type":"passport","fields":{}}')
    mgr = AsyncMock(spec=ClaudeProcessManager); mgr.send.side_effect = _gen
    blob = AsyncMock()  # download writes a scratch file
    recorder = AsyncMock()
    reader = ClaudeVisionReader(manager=mgr, blob=blob, recorder=recorder)
    facts = await reader.read(ref=FileRef(gs_uri="gs://b/k", mime="application/pdf", size=1,
        local_path=tmp_path / "f.pdf"), prompt="read", telegram_id=1, contact_id=None,
        surface="lab_operator")
    assert facts.doc_type == "passport"
    recorder.record.assert_awaited_once()
    assert recorder.record.call_args.kwargs["provider"] == "claude"


async def test_claude_fallback_montages_video(tmp_path, monkeypatch) -> None:
    montage = tmp_path / "m.jpg"; montage.write_bytes(b"x")
    monkeypatch.setattr("libs.vision.claude_reader.extract_montage", AsyncMock(return_value=montage))
    async def _gen(*a, **k):
        yield StreamEvent(kind="end", text='{"doc_type":"ultrasound","fields":{}}')
    mgr = AsyncMock(spec=ClaudeProcessManager); mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock(), recorder=AsyncMock())
    facts = await reader.read(ref=FileRef(gs_uri="gs://b/v", mime="video/mp4", size=1,
        local_path=tmp_path / "v.mp4"), prompt="read", telegram_id=1, contact_id=None,
        surface="lab_operator")
    assert facts.doc_type == "ultrasound"
```
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement:** if `ref.local_path` missing → `scratch = tempfile…; await
  self._blob.download(ref.gs_uri, scratch)`; if `ref.mime.startswith("video/")` → `input_path =
  await extract_montage(local)` else `input_path = local`; build the disk-path prompt (reuse today's
  DOCUMENT_READER prompt shape), `async for ev in mgr.send(telegram_id, prompt, remember=False)` →
  collect `end`/`error`; parse; `await self._recorder.record(provider="claude", surface=surface,
  contact_id=contact_id, tokens_in=0, tokens_out=0, cost_usd=0.0, purpose="vision_fallback")` +
  `logger.warning("llm_usage_claude_tokens_unavailable")`; clean up scratch/montage in `finally`
  (best-effort unlink). NARROW excepts; `VideoExtractError` → `unreadable`.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): ClaudeVisionReader fallback (Opus path + montage)"`.

**DoD:** the fallback reads a document via `ClaudeProcessManager`, montages a `video/*` `FileRef`, and
records a `provider="claude"` usage row.

---

### Task 11: `DocumentReaderService` onto the port + `FileRef` resolution

**Files:**
- Modify: `libs/llm/engine/document_reader.py`
- Test: `tests/libs/llm/engine/test_document_reader.py`

**Interfaces:**
- Consumes: `VisionReader` (T4), `FilesRepository`/`FileRecord` (T6), `GeminiVisionReader`/
  `ClaudeVisionReader` (T9/T10).
- Produces: `DocumentReaderService(primary: VisionReader, fallback: VisionReader,
  files_repo: FilesRepository)`; new `read` signature
  `read(self, *, telegram_id: int, prompt: str, file_id: str | None, surface: str) -> DocumentFacts`.
  `parse_document_reply` / `DocumentFacts` unchanged.

- [ ] **Step 1 — rewrite the service tests** (the existing `DocumentReaderService(mgr)` tests are
  replaced — the constructor changed):
```python
def _reader(facts):
    r = AsyncMock(); r.read.return_value = facts; return r

async def test_read_resolves_fileref_and_uses_primary() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = FileRecord(id=1, contact_id=7, category="unclassified",
        telegram_file_id="F1", gs_uri="gs://b/k", content_hash="h", mime="application/pdf",
        size_bytes=9, source="lab", created_by=1)
    primary = _reader(DocumentFacts(doc_type="analysis_form", parse_ok=True))
    fallback = _reader(DocumentFacts(doc_type="unreadable"))
    svc = DocumentReaderService(primary=primary, fallback=fallback, files_repo=files)
    facts = await svc.read(telegram_id=1, prompt="x", file_id="F1", surface="lab_operator")
    assert facts.doc_type == "analysis_form"
    fallback.read.assert_not_awaited()
    ref = primary.read.call_args.kwargs["ref"]
    assert ref.gs_uri == "gs://b/k" and ref.mime == "application/pdf"
    assert primary.read.call_args.kwargs["contact_id"] == 7

async def test_read_falls_back_when_primary_unreadable() -> None:
    files = AsyncMock(); files.by_telegram_file_id.return_value = FileRecord(id=1, contact_id=None,
        category="unclassified", telegram_file_id="F", gs_uri="gs://b/k", content_hash="h",
        mime="image/jpeg", size_bytes=1, source="lab", created_by=1)
    primary = _reader(DocumentFacts(doc_type="unreadable"))
    fallback = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    svc = DocumentReaderService(primary=primary, fallback=fallback, files_repo=files)
    facts = await svc.read(telegram_id=1, prompt="x", file_id="F", surface="lab_operator")
    assert facts.doc_type == "passport"
    fallback.read.assert_awaited_once()

async def test_read_dead_letters_when_both_unreadable() -> None:
    files = AsyncMock(); files.by_telegram_file_id.return_value = FileRecord(id=1, contact_id=None,
        category="unclassified", telegram_file_id="F", gs_uri="gs://b/k", content_hash="h",
        mime="image/jpeg", size_bytes=1, source="lab", created_by=1)
    svc = DocumentReaderService(primary=_reader(DocumentFacts(doc_type="unreadable")),
        fallback=_reader(DocumentFacts(doc_type="unreadable")), files_repo=files)
    facts = await svc.read(telegram_id=1, prompt="x", file_id="F", surface="lab_operator")
    assert facts.doc_type == "unreadable"

async def test_read_missing_file_id_is_error_not_silent() -> None:
    svc = DocumentReaderService(primary=AsyncMock(), fallback=AsyncMock(), files_repo=AsyncMock())
    facts = await svc.read(telegram_id=1, prompt="x", file_id=None, surface="lab_operator")
    assert facts.doc_type == "unreadable"  # + logger.error asserted via capture_logs
```
  KEEP the existing `parse_document_reply` unit tests unchanged (they test the pure parser).
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement:** constructor `(primary, fallback, files_repo)` + `__slots__`. `read`:
  guard `file_id is None` → `logger.error("read_file_no_file_id", tid=telegram_id)` → return
  `unreadable`; `rec = await files_repo.by_telegram_file_id(file_id)`; `rec is None` → `logger.error`
  → `unreadable`; build `ref = FileRef(gs_uri=rec.gs_uri, mime=rec.mime or "application/octet-stream",
  size=rec.size_bytes or 0, local_path=None, file_id=file_id)`; `facts = await primary.read(ref=ref,
  prompt=prompt, telegram_id=telegram_id, contact_id=rec.contact_id, surface=surface)`; if
  `facts.doc_type == "unreadable"` → `logger.warning("vision_fallback")` → `facts = await
  fallback.read(...)`; if still `unreadable` → `log_claude_error(...)` (dead-letter). Keep the
  `document_read_started/completed` INFO events.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): DocumentReaderService onto VisionReader port + FileRef resolution"`.

**DoD:** primary happy-path; fallback on `unreadable`; dead-letter on both; missing/unknown `file_id` →
logged error + `unreadable`; `ref` carries the resolved `gs_uri` + `contact_id`.

---

### Task 12: `ToolContext.file_id` + `read_file` passes it

**Files:**
- Modify: `libs/llm/mcp/registry.py`, `libs/llm/mcp/tools/read_file.py`
- Test: `tests/libs/llm/mcp/test_read_file_tool.py` + the `make_tool_context` fixture (its conftest)

**Interfaces:**
- Produces: `ToolContext.file_id: str | None = None` (code-supplied at the seam, like `file_kind`).
  `read_file._run` calls `service.read(telegram_id=ctx.telegram_id, prompt=…, file_id=ctx.file_id,
  surface=ctx.surface.value if ctx.surface else "document_reader")`.

- [ ] **Step 1 — update the tool test:** in `test_read_file_run_resolves_service_from_container` set
  `ctx = make_tool_context(role=…, surface=Surface.LAB_OPERATOR, file_id="F1")` and assert
  `svc.read.call_args.kwargs["file_id"] == "F1"` and `["surface"] == "lab_operator"`. Add `file_id`
  to the `make_tool_context` fixture signature (default `None`).
- [ ] **Step 2 — run, expect FAIL** (`file_id` not accepted / not forwarded).
- [ ] **Step 3 — implement:** add `file_id: str | None = None` to `ToolContext` (docstring: "the
  CODE-supplied Telegram file_id set by the conduit orchestrator at the seam — deterministic, never a
  model arg; `read_file` resolves the FileRef by it"). Update `read_file._run` to forward `ctx.file_id`
  + `surface`.
- [ ] **Step 4 — run, expect PASS:** `pytest tests/libs/llm/mcp/ -q`.
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): ToolContext.file_id + read_file forwards it"`.

**DoD:** `read_file` forwards `ctx.file_id` + `ctx.surface` to `service.read`; `ToolContext` stays frozen.

---

### Task 13: `FileCaptureService`

**Files:**
- Create: `libs/files/capture.py`
- Test: `tests/libs/files/test_capture.py`

**Interfaces:**
- Consumes: `FilesRepository` (T6), `BlobStore` (T7), `FileSource` (T1).
- Produces:
```python
class FileCaptureService:
    def __init__(self, repo: FilesRepository, blob: BlobStore, *, env: str) -> None: ...
    async def capture(self, *, local_path: Path, file_id: str, source: FileSource,
                      contact_id: int | None, created_by: int, mime: str) -> FileRef: ...
```
  Flow (design §4.4, memory-safe D9): stream-hash `local_path` (sha256, chunks, `to_thread`) →
  `repo.insert(...)` (ALWAYS, `gs_uri=None`) → `blob.put_file(local_path, key=…, mime=…)` →
  `repo.set_gs_uri`. Key = `{env}/contact_{contact_id or 'unassigned'}/{ts}_{file_id}.{ext}`
  (`ext` from mime via `mimetypes.guess_extension`, fallback `bin`; `ts` = `now_tashkent()` epoch —
  clock from `libs/core/timezone.py`, NEVER naive). Returns `FileRef(gs_uri=…, mime, size=stat,
  local_path, file_id)`. On a GCS error → `logger.exception("file_capture_gcs_failed", …)` → topic;
  the row still exists (`gs_uri` NULL) and `FileRef.gs_uri=None` (the Claude fallback path).

- [ ] **Step 1 — failing tests:**
```python
async def test_capture_writes_row_uploads_and_returns_fileref(tmp_path) -> None:
    f = tmp_path / "x.pdf"; f.write_bytes(b"hello")
    repo = AsyncMock()
    repo.insert.return_value = FileRecord(id=5, contact_id=None, category="unclassified",
        telegram_file_id="F1", gs_uri=None, content_hash="…", mime="application/pdf",
        size_bytes=5, source="lab", created_by=9)
    blob = AsyncMock(); blob.put_file.return_value = "gs://b/test/contact_unassigned/…_F1.pdf"
    svc = FileCaptureService(repo, blob, env="test")
    ref = await svc.capture(local_path=f, file_id="F1", source=FileSource.LAB,
        contact_id=None, created_by=9, mime="application/pdf")
    assert ref.gs_uri.startswith("gs://") and ref.file_id == "F1" and ref.size == 5
    repo.insert.assert_awaited_once(); blob.put_file.assert_awaited_once()
    repo.set_gs_uri.assert_awaited_once_with(5, ref.gs_uri)
    key = blob.put_file.call_args.kwargs["key"]
    assert key.startswith("test/contact_unassigned/")

async def test_capture_survives_gcs_failure(tmp_path) -> None:
    f = tmp_path / "x.pdf"; f.write_bytes(b"hi")
    repo = AsyncMock(); repo.insert.return_value = FileRecord(id=6, contact_id=None,
        category="unclassified", telegram_file_id="F", gs_uri=None, content_hash="h",
        mime=None, size_bytes=2, source="lab", created_by=1)
    blob = AsyncMock(); blob.put_file.side_effect = GoogleAPIError("gcs down")
    svc = FileCaptureService(repo, blob, env="test")
    ref = await svc.capture(local_path=f, file_id="F", source=FileSource.LAB,
        contact_id=None, created_by=1, mime="application/pdf")
    assert ref.gs_uri is None          # row still written; second source = telegram_file_id
    repo.insert.assert_awaited_once(); repo.set_gs_uri.assert_not_awaited()
```
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement** per the flow above. `content_hash` via a chunked `to_thread` helper
  `_sha256_file(path)`. `except google.api_core.exceptions.GoogleAPIError` around the upload only
  (narrow). `logger.info("file_captured", file_id, source, size, has_gs_uri=…)` (never the bytes).
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): FileCaptureService (unconditional row + streamed GCS put)"`.

**DoD:** capture always inserts a row and returns a `FileRef`; a GCS failure leaves the row with
`gs_uri=NULL` + a topic line; the key prefix is `{env}/contact_{id|unassigned}/`.

---

### Task 14: Wire capture into lab intake + queue poller + video rewire

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py`, `apps/lab/services/intake_queue_poller.py`,
  `apps/lab/features/board/handlers.py` (thread `mime`), `apps/lab/providers/intake.py`
  (inject `FileCaptureService`).
- Test: `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/services/test_lab_intake_video.py`, `tests/apps/lab/e2e/test_intake_flow.py`,
  `tests/apps/lab/services/test_intake_poller.py`, `tests/apps/lab/services/test_intake_prompt.py`,
  `tests/apps/lab/features/board/test_handlers.py`.

**Interfaces:**
- `on_premature_file` → `_extract_file(message) -> (file_id, file_kind, mime)` (add mime:
  `document.mime_type` / `video.mime_type` / `"image/jpeg"` for photo). `intake_file(..., mime: str)`.
- `LabIntakeService` gains `_capture: FileCaptureService`; `_run_operator` sets `ctx.file_id=file_id`.
- The video branch STOPS calling `extract_montage` directly (Gemini reads `gs://` natively); the
  montage lives ONLY in `ClaudeVisionReader` (T10).

- [ ] **Step 1 — failing tests (behaviour):**
  - `test_lab_intake_service`: assert `intake_file` calls `self._capture.capture(local_path=…,
    file_id=…, source=FileSource.LAB, contact_id=None, created_by=operator_id, mime=…)` before
    `_run_operator`, and that the `ToolContext` built in `_run_operator` has `file_id == file_id`.
  - `test_lab_intake_video`: rewrite — the video branch NO LONGER calls `extract_montage`; assert
    `extract_montage` is NOT invoked from `lab_intake_service` (patch it and assert not called) and
    that capture is called with the raw video's `local_path` + `mime="video/mp4"`. The montage
    behaviour moves to `tests/libs/vision/test_claude_reader.py` (T10).
  - `test_intake_prompt`: the prompt no longer embeds a scratch path; assert it names `file_id` and
    tells the operator to `read_file` (no `{scratch}` path). Update `_build_prompt` expectations.
  - `test_intake_flow` (e2e): the `monkeypatch.setattr("apps.lab.services.lab_intake_service.
    extract_montage", …)` patches are REMOVED (the symbol is gone); instead the e2e overrides the
    injected `DocumentReaderService` / `FileCaptureService` (mock boundaries per `testing.md` #25).
  - `test_handlers`: `_extract_file` returns a 3-tuple incl. mime.
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement:**
  - `handlers.py::_extract_file` → 3-tuple; pass `mime` into `_fire_and_forget_intake`/`intake_file`.
  - `lab_intake_service.intake_file`: keep the download-to-`local_path` logic (local Bot API on-disk
    path OR `bot.download` to scratch), then `ref = await self._capture.capture(local_path=local,
    file_id=file_id, source=FileSource.LAB, contact_id=None, created_by=operator_id, mime=mime)`;
    DROP the `if file_kind == "video": extract_montage(...)` branch — for video just capture the raw
    file (Gemini native). Remove the `from libs.vision.frames import … extract_montage` import from
    this module. `_run_operator(... , file_id=file_id)` builds `ToolContext(..., file_id=file_id,
    file_kind=file_kind)`. `_build_prompt` drops the scratch path; the operator reads via `read_file`
    (which resolves the FileRef by `ctx.file_id`). Keep ALL the placeholder-reply / header-animation /
    queue-on-error / cleanup orchestration UNCHANGED. The `finally` still unlinks the local scratch
    (safe — Gemini already read from GCS; the fallback re-downloads).
  - `intake_queue_poller.py`: thread `mime` through the retry re-run (persist mime in the queue row, or
    re-derive from `file_kind` — prefer persisting; if the queue schema lacks a mime column, map
    `file_kind`→mime: video→`video/mp4`, photo→`image/jpeg`, document→`application/octet-stream`, and
    NOTE this in the DoD as a known coarse fallback for retries only).
  - `apps/lab/providers/intake.py`: resolve + inject `FileCaptureService` into `LabIntakeService`.
- [ ] **Step 4 — run, expect PASS:** `pytest tests/apps/lab/ -q`.
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): lab intake captures every file + reads video via Gemini-native (montage → fallback)"`.

**DoD:** every lab-intake file → `capture()` (one `files` row) before the operator runs; the video
branch no longer montages (Gemini native); the operator's `read_file` resolves the FileRef by
`ctx.file_id`; all existing lab-intake tests pass (rewritten where the montage/prompt changed).

---

### Task 15: Dishka providers + `get_libs_providers` + retire the old provider

**Files:**
- Create: `libs/providers/vision.py`, `libs/providers/storage.py`, `libs/providers/files.py`,
  `libs/providers/llm_usage.py`
- Modify: `libs/providers/__init__.py`, `libs/providers/claude_pools.py` (remove the old
  `DocumentReaderProvider`), `tests/libs/providers/test_claude_pools.py`.
- Test: `tests/libs/providers/test_conduit_providers.py`

**Interfaces:**
- APP-scope, `yield`, fail-loud on empty config (mirror `build_gemini_client` / `LabIntakeProvider`):
  - `StorageProvider` → `BlobStore`/`GcsStore` (build `storage.Client()`; fail loud on empty
    `settings.gcs_files_bucket`).
  - `FilesProvider` → `FilesRepository`, `FileCaptureService` (env = `"prod" if not settings.debug
    else "test"` — or a dedicated setting; use `"test"`/`"prod"` consistently with the bucket).
  - `LlmUsageProvider` → `LlmUsageRecorder`.
  - `VisionProvider` → `DocumentReaderService(primary=GeminiVisionReader(build_gemini_client(settings),
    settings.gemini_model, recorder), fallback=ClaudeVisionReader(<DOCUMENT_READER mgr>, blob,
    recorder), files_repo=FilesRepository(pool))` — this REPLACES the old `DocumentReaderProvider`
    (the DOCUMENT_READER `ClaudeProcessManager` build moves here, reusing `build_document_reader_config`
    + `LabPool`). Fail loud on empty `settings.gemini_project` (via `build_gemini_client`).

- [ ] **Step 1 — failing test:** build a container from `get_libs_providers()` + a `Settings` with
  `gemini_project`/`gcs_files_bucket` set, assert it resolves `DocumentReaderService`,
  `FileCaptureService`, `BlobStore`, `LlmUsageRecorder`; and a second test asserts empty
  `gcs_files_bucket` raises `ValueError` at resolution.
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement** the 4 providers; delete `DocumentReaderProvider` from `claude_pools.py`;
  update `get_libs_providers()` to `[InfraProvider(), AdIntakeProvider(), ClaudePoolProvider(),
  StorageProvider(), FilesProvider(), LlmUsageProvider(), VisionProvider()]`; update
  `tests/libs/providers/test_claude_pools.py` (remove the old `DocumentReaderProvider` assertions).
  Keep `libs/providers/__init__` imports tidy.
- [ ] **Step 4 — run, expect PASS:** `pytest tests/libs/providers/ -q`.
- [ ] **Step 5 — commit:** `git commit -m "feat(conduit-1a): Dishka providers for vision/storage/files/llm_usage"`.

**DoD:** the container resolves the new `DocumentReaderService` (Gemini primary + Claude fallback),
`FileCaptureService`, `BlobStore`, `LlmUsageRecorder`; fail-loud on empty bucket/project; the old
`DocumentReaderProvider` is gone; `get_libs_providers()` lists all four.

---

### Task 16: Knowledge sync — system spec

**Files:**
- Create: `docs/system/libs/vision-capture.md`
- Modify: `docs/system/apps/lab/intake.md` (note the vision-backend swap + video-native change)
- Test: n/a (docs). Run `dev-system-spec` to shape it.

- [ ] **Step 1:** invoke `dev-system-spec`; write `docs/system/libs/vision-capture.md` — the ports
  (`VisionReader`/`BlobStore`), the two adapters, the capture flow, the `files`/`llm_usage` schemas,
  the fallback/dead-letter path, the GCS key convention, and the D5 Claude-token gap.
- [ ] **Step 2:** update `docs/system/apps/lab/intake.md` §9a/§ intake — the video path now reads
  Gemini-native (montage = fallback only), capture writes a `files` row, `read_file` resolves by
  `ctx.file_id`.
- [ ] **Step 3 — commit:** `git commit -m "docs(conduit-1a): vision-capture system spec + intake sync"`.

**DoD:** a developer can reconstruct the 1a foundation from `docs/system/libs/vision-capture.md`; the
lab intake spec matches the shipped video-native behaviour.

---

## Spec-coverage map (design → task)

| Design item | Task(s) |
|---|---|
| §2.1 `VisionReader` port + 2 adapters | 4, 9, 10, 11 |
| §2.2 read from GCS by `gs://` (uniform, no inline) | 9, 13 |
| §2.3 `BlobStore` + `GcsStore` (prefix-per-girl, lifecycle=owner) | 7, 13 |
| §2.4 capture = code, unconditional, before the model | 13, 14 |
| §2.5 `llm_usage` + recorder, 100 % | 3, 8, 9, 10 |
| §2.6 package layout + providers + rule §15 (already reconciled) | 4–15 |
| §2.7 conventions (StrEnum, frozen dataclass, logging, error choke point) | 1, 6, 7, 8, 9, 13 |
| §3 change 1 (port + service refactor) | 4, 11 |
| §3 change 2 (`GeminiVisionReader`) | 9 |
| §3 change 3 (`ClaudeVisionReader` + fallback/dead-letter) | 10, 11 |
| §3 change 4 (move frames + rewire video) | 5, 14 |
| §3 change 5 (`files` + repo) | 3, 6 |
| §3 change 6 (capture) | 13, 14 |
| §3 change 7 (`BlobStore` + `GcsStore`) | 7 |
| §3 change 8 (`llm_usage`) | 3, 8 |
| §3 change 9 (enums) | 1 |
| §3 change 10 (settings/deps/migrate namespace) | 2, 3 |
| §3 change 11 (Dishka providers) | 15 |
| §3 change 12 (knowledge sync spec) | 16 |
| §4.1 FileRef resolution by file_id (Clarify D1) | 11, 12, 14 |
| Open-item #1 (migrate namespace) | 3 |
| Open-item #2 (video branch = montage-then-read) | 14 |
| Open-item #3 (context7 full sweep) | ledger above |

Every design change maps to a task; no orphan task.

---

## ⚠️ Owner — confirm / proposals (surfaced, NOT applied)

1. **Package layout (design §2.6 "confirm before Execute").** The plan follows the proposed layout
   (`libs/vision/`, `libs/storage/`, `libs/files/`, `libs/llm/usage.py`, `db/migrations/conduit/`).
   Confirm before Execute, or name a preferred layout.
2. **FileRef resolution via `ctx.file_id` (Clarify D1).** The plan sources the file_id deterministically
   from `ToolContext` (like the shipped `file_kind`) rather than parsing the brain's echoed text — the
   design §4.1 wording says "the file_id the brain echoes". Same `telegram_file_id` lookup, strictly
   safer. Veto if you want the brain-echo-parse instead.
3. **Claude-fallback `llm_usage` tokens (Clarify D5).** `StreamEvent` exposes no token counts, so the
   fallback records a `provider="claude"` row with tokens=0 (the row exists → 100 % "row-per-call").
   **Proposed follow-up phase:** surface the Claude Code CLI result message's `usage`/`total_cost_usd`
   through `StreamEvent` (cross-cutting engine change; could fold into the cost-tracking phase).
4. **Retry policy for GCS (Clarify D4) — a REAL `error-handling.md` §4 tension, owner to decide.** §4
   literally lists "External APIs → `@stamina.retry(on=SpecificError)`", AND it exempts self-retrying
   libs ("asyncpg — no `@stamina.retry` (Pool handles reconnection)", "Redis — no `@stamina.retry`").
   `google-cloud-storage`'s `DEFAULT_RETRY` is the lib retrying natively — exactly like the genai client
   (`client.py` reuses `HttpRetryOptions`; `review.py`: "does NOT stamina-retry HTTP errors"). The plan
   chose native `DEFAULT_RETRY` for consistency with the shipped genai precedent. The Gemini Plan-review
   (2026-07-03) reads §4 strictly and calls this a violation. **Decision needed:** native `DEFAULT_RETRY`
   (my recommendation — matches `client.py`) OR wrap the two GCS calls in `@stamina.retry(on=(
   TooManyRequests, InternalServerError, BadGateway, ServiceUnavailable))`. Either is a one-line change in
   `GcsStore`; pick one so Execute is unambiguous.
5. **Queue-poller retry mime (Task 14).** On a retry re-run the poller re-derives mime from `file_kind`
   (coarse: video→`video/mp4` etc.) unless we add a `mime` column to `lab_intake_queue`. Confirm whether
   to add the column (a tiny extra migration) or accept the coarse map for retries only.
6. **Orphan GCS object on a crash between upload and `set_gs_uri` (Gemini Plan-review §7).** Capture inserts
   the `files` row (`gs_uri=NULL`) → uploads → `set_gs_uri`. A crash AFTER the upload but BEFORE `set_gs_uri`
   leaves a GCS object whose `files` row still has `gs_uri=NULL` — a (rare) inconsistency. The design grill-4
   already anticipates "a re-upload retry job later". **1a scope:** accept it (the file is not LOST — the
   `files` row + `telegram_file_id` remain; the object is re-uploadable), and NOTE the reconciliation job as
   a deferred follow-up (fold into 1d's linking copy+delete). Confirm this deferral.

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design change (§2/§3 table) maps to a task in the coverage map;
  terminology (`FileRef`/`FileRecord`/`VisionReader`/`BlobStore`) matches the design + code; signatures
  are consistent across tasks (`read(ref, prompt, telegram_id, contact_id, surface)` used identically in
  T4/T9/T10/T11).
- [x] COMPLETENESS: PASS — the coverage map has no orphan design item and no orphan task; every vision
  branch (happy / empty / SAFETY / APIError / parse-fail / fallback / dead-letter / missing-file_id) has
  a task + test; the Clarify log ends with nothing open (D1–D10 all resolved; owner-confirm items are
  flagged, not blocking, per the design's own "confirm before Execute" timing).
- [x] GRANULARITY: PASS — 16 tasks, each an independently testable deliverable with its own red→green→
  commit; no mega-step; no "TBD"/"handle errors"/"etc." placeholder (scanned).
- [x] DEPENDENCY: PASS — topological order valid (enums/config/migration/port first; readers before the
  service; service before the tool; capture+tool before the intake wire; providers last); `[P]` tasks
  (1,2,4,5) are genuinely independent; the migration is additive (single deploy — no rename/drop, so no
  two-deploy split needed).
- [x] TESTABILITY: PASS — each task states the exact test file, `pytest …` run command, and expected
  FAIL→PASS; tests pin the requirement (parse, usage row, fallback, dead-letter, per-occurrence row,
  gcs-failure survival, deterministic file_id).
- [x] FRESH-EXECUTOR: PASS — the Context briefing gives the architecture + exact seams; every task names
  exact paths, full test code, and impl sketches; a zero-context engineer can follow without a question.
- [x] SAFETY: PASS — additive migration; the vision swap keeps the `read_file` contract; the
  `ClaudeVisionReader` fallback is today's path; capture never loses a file (row before/independent of
  GCS); the pure move (T5) is grepped repo-wide; irreversible actions: none in 1a (no deploy — big-bang
  §17; LAB validation in Post-work).
- [x] RELOCATIONS: PASS — `video_frames.py` move grepped repo-wide (source + 3 tests + fixtures README +
  system-spec doc); every hit has a repoint step in T5/T14; `test_migrate_fresh_db.py` count-assert
  repointed in T3; the retired `DocumentReaderProvider` repointed in T15
  (`test_claude_pools.py`).
- [x] OBSERVABILITY: PASS — every new path emits `*_started`/`*_completed` at INFO with
  `flow_run_id`+`contact_id`+`provider` (`vision_gemini_*`, `file_captured`, `llm_usage_recorded`,
  `gcs_put`/`gcs_download`, `document_read_*`); DEBUG payloads never include raw bytes; a run is
  reconstructable on prod (INFO) and dev.
- [x] ERROR-SURFACING: PASS — every prod-reachable error forwards to the Telegram error topic via the
  shared `log_claude_error`/`logger.exception` choke point (Gemini `APIError`, GCS `GoogleAPIError` in
  capture, dead-letter in the service); no silent failure; the vision path never returns a silent empty
  success. (1a has no user waiting — the trainee bilingual fallback is the lab-intake queued-line, which
  is preserved unchanged.)
- [x] GROUND-TRUTH: PASS — the External-API ledger is filled for BOTH named deps across the whole
  surface (construct + call + response + errors + retry + limits), each line context7-cited (not memory);
  the one item deferred to Execute is EXPLICITLY flagged (the exact `errors.APIError` test-constructor
  signature — verify against the installed package in T9); the code-side facts (StreamEvent has no
  tokens, LabSend has no contact_id, migrate namespace dict, get_libs_providers is manual) were verified
  by reading the actual source this session.
- [x] GEMINI-REVIEW: ran on the plan + verbatim rules (2026-07-03, cost row in gemini-costs.csv, $0.158,
  7 findings) — verified: `tokens_* → bigint` (applied), GCS-retry §4 tension (owner-decide #4), `llm_usage`
  contact_id no-FK note (applied), orphan-GCS note (owner-confirm #6), `surface`-through-`read` confirmed;
  1 refuted (`llm_usage id ambiguous` = artifact of a condensed review input — a verbatim re-run is the fix).

**Gemini cross-vendor review — DONE (2026-07-03).** Ran `gemini_review` on the plan + verbatim rules +
self-review; $0.158, 7 findings, all verified by evidence. Applied the confirmed ones (see the commit
`763a4327` + owner-confirm block); surfaced the GCS-retry tension + orphan-GCS as owner decisions. Lesson:
the run used a CONDENSED plan as input, which produced one false finding — the dev-plan §6 rule now mandates
FULL verbatim input (a 4th enforced ledger gate GEMINI-REVIEW was added to `require-selfverify.sh`).
