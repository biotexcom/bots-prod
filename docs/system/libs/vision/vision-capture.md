# System — vision + capture + storage (conduit-1a foundation)

Technical twin of the conduit vision foundation. Source of truth:
`libs/vision/`, `libs/storage/`, `libs/files/`, `libs/llm/usage.py`,
`db/migrations/conduit/`. This layer is INVISIBLE — it has no manager/trainee UI;
it sits behind the unchanged `read_file` MCP tool and the lab intake seam.
Cross-links: `llm/mcp/tools/read-file-service.md`, `llm/gemini.md`,
`../apps/lab/intake.md`.

## What it is
A hexagonal (ports & adapters) vision backend + a total file-capture layer:
- `DocumentReaderService` keeps its external contract but delegates the read to a
  `VisionReader` port with two adapters — `GeminiVisionReader` (primary, reads a
  `gs://` object natively on Vertex) and `ClaudeVisionReader` (fallback = today's
  Opus document-reader manager + an ffmpeg video montage).
- A code-driven `FileCaptureService` writes exactly one `call_bot.files` row + one
  GCS blob per inbound file, unconditionally and BEFORE the model runs.
- `LlmUsageRecorder` writes one `call_bot.llm_usage` row per LLM call (100 %).

## Screens ↔ files
No user-facing surface (invisible foundation). Key symbols:
| Concern | File · symbol |
|---|---|
| Vision port + handle | `libs/vision/reader.py::VisionReader`, `::FileRef` |
| Gemini adapter (primary) | `libs/vision/gemini_reader.py::GeminiVisionReader` |
| Claude adapter (fallback) | `libs/vision/claude_reader.py::ClaudeVisionReader` |
| ffmpeg montage (moved from lab) | `libs/vision/frames.py::extract_montage` |
| Service (port owner) | `libs/llm/engine/document_reader.py::DocumentReaderService` |
| FileRef resolution seam | `libs/llm/mcp/registry.py::ToolContext.file_id`, `libs/llm/mcp/tools/read_file.py::_run` |
| Blob port + adapter | `libs/storage/blob.py::BlobStore`, `libs/storage/gcs.py::GcsStore` |
| Files row + repo | `libs/files/model.py::FileRecord`, `libs/files/repo.py::FilesRepository` |
| Capture seam | `libs/files/capture.py::FileCaptureService` |
| Usage recorder | `libs/llm/usage.py::LlmUsageRecorder` |
| DI (APP scope) | `libs/providers/{vision,storage,files,llm_usage}.py`; listed in `libs/providers/__init__.py::get_libs_providers` |
| Enums | `libs/models/enums.py::{LlmProvider,FileSource,FileCategory}` |

## Data
`call_bot.files` (`db/migrations/conduit/001_files.sql`): `id` (identity PK),
`contact_id bigint NULL REFERENCES contacts(id) ON DELETE SET NULL`,
`category text DEFAULT 'unclassified'`, `telegram_file_id text`, `gs_uri text`,
`content_hash text NOT NULL`, `mime text`, `size_bytes bigint`, `source text`,
`created_at timestamptz`, `created_by bigint`. Indexes: `(content_hash)` (dedup
LOOKUP — **NOT unique**: one row per OCCURRENCE), `(contact_id, created_at DESC)`,
`(telegram_file_id, id DESC)` (the "latest row by file_id" resolution).

`call_bot.llm_usage` (`db/migrations/conduit/002_llm_usage.sql`): `id`,
`provider text` (`gemini`|`claude`), `surface text`, `contact_id bigint` (**no FK** —
an accounting log must survive a contact deletion + may record usage before a
contacts row), `tokens_in/out bigint`, `cost_usd numeric(10,4)`, `purpose text`,
`created_at timestamptz`. Namespace `conduit` registered in
`db/migrate.py::MIGRATION_NAMESPACES` AFTER `call_bot` (the `files` FK needs
`contacts`).

## Capture flow (`FileCaptureService.capture`)
1. Stream-hash the local file (`_sha256_file`, 1 MiB chunks, `asyncio.to_thread`)
   + `stat` its size — a 1 GB video never loads into memory.
2. `FilesRepository.insert(..., gs_uri=None)` — the row ALWAYS exists first, so the
   file is never lost even if GCS fails (`telegram_file_id` is the second source).
3. `BlobStore.put_file` streams the file to GCS; on success `FilesRepository.set_gs_uri`.
   Key = `{env}/contact_{contact_id|unassigned}/{tashkent_epoch}_{file_id}.{ext}`
   (`env` = `test` on debug, else `prod`; `ext` from mime via `mimetypes.guess_extension`,
   fallback `bin`; clock from `libs/core/timezone.py`, never naive).
4. On `google.api_core.exceptions.GoogleAPIError` → `logger.exception(
   "file_capture_gcs_failed")` (→ error topic); the returned `FileRef.gs_uri` is
   `None` → the Claude fallback reads the local path. Reconciliation of an orphan
   GCS object (crash between upload and `set_gs_uri`) is a deferred follow-up (1d).
Returns a `FileRef(gs_uri, mime, size, local_path, file_id)`.

## Read flow (`DocumentReaderService.read`)
Signature: `read(*, telegram_id, prompt, file_id, surface) -> DocumentFacts`.
1. `file_id is None` → `logger.error("read_file_no_file_id")` → `unreadable` (an
   orchestration bug, never a silent wrong-file read).
2. `FilesRepository.by_telegram_file_id(file_id)` → latest row; `None` →
   `logger.error("read_file_unknown_file_id")` → `unreadable`.
3. Build `FileRef(gs_uri=rec.gs_uri, mime=rec.mime or "application/octet-stream",
   size=rec.size_bytes or 0, file_id=file_id)`; call `primary.read(..., contact_id=rec.contact_id)`.
4. Primary `doc_type == "unreadable"` → `logger.warning("vision_fallback")` →
   `fallback.read(...)`.
5. Still `unreadable` → dead-letter via `log_claude_error(..., "document_read_dead_letter")`
   (→ error topic); returns `unreadable`. Never a silent empty success.

The `file_id` reaches `read_file._run` deterministically via `ctx.file_id`
(code-supplied at the seam, exactly like `ctx.file_kind`), NOT the model's echoed
text (1a §4.1 / Clarify D1). `read_file._run` also forwards
`ctx.surface.value if ctx.surface else "document_reader"`.

## GeminiVisionReader (primary) branches
`gs_uri is None` → `unreadable` (Gemini reads ONLY gs://; the Claude adapter takes
the local path). Contents = `[types.Part.from_uri(file_uri, mime_type), neutral+caller prompt]`;
config = `response_mime_type="application/json"` + `SafetySetting(threshold="BLOCK_NONE")`
×4 (medical content is neutral clinical data, foundation §7). The client retries
408/429/5xx natively (`HttpRetryOptions`); an exhausted `errors.APIError` →
`vision_gemini_api_error` warning → `unreadable`. Every non-error response records
usage (`usage_to_cost` → `LlmUsageRecorder.record(provider="gemini")`). A blocked
response (`_is_blocked`: no candidates / `finish_reason` in `_BLOCK_FINISH` /
`prompt_feedback.block_reason` / empty text) → `vision_gemini_blocked` → `unreadable`.
Else `parse_document_reply(resp.text)`. Concurrency: module `GEMINI_VISION_SEMAPHORE
= asyncio.Semaphore(2)`. Neutral prompt: `_NEUTRAL_PROMPT` (DRAFT — tuned on real
LAB samples at acceptance).

## ClaudeVisionReader (fallback) branches
Local path = `ref.local_path` or (download `ref.gs_uri` to a scratch temp). A
`video/*` mime → `vision_montage_started` → `extract_montage` → `vision_montage_completed`
(the montage lives ONLY here now); else read the file directly. Prompt = the caller
prompt + `The file to read is on disk at: {input_path}`; `manager.send(remember=False)`
collects `end`/`error`. A stream error with no answer → `unreadable`;
`VideoExtractError` → `unreadable`. `StreamEvent` exposes **no token counts** (Clarify
D5) → records a `provider="claude"` row with tokens=0 + cost=0 +
`llm_usage_claude_tokens_unavailable` warning (the row EXISTS → 100 % "row-per-call";
real Claude token accounting is a documented follow-up). Scratch + montage unlinked
in `finally` (best-effort).

## Invariants
- Every inbound file → exactly one `files` row, ALWAYS (even if GCS or the model
  fails). `content_hash` is NOT unique — a per-occurrence row is mandatory.
- The vision path never returns a silent empty success — empty/SAFETY/error →
  fallback → dead-letter.
- `FileRef` (vision handle) ≠ `FileRecord` (DB row) — do not conflate.
- Capture is plain code at the seam, NEVER an MCP tool (the model could forget it).
- `google-cloud-storage` is synchronous → every call in `asyncio.to_thread`; retries
  use the SDK-native `DEFAULT_RETRY` (consistent with the genai client), not `@stamina.retry`.

## Lab intake wiring (the one production caller)
`apps/lab/services/lab_intake_service.py::intake_file` gains a `mime` param and a
`FileCaptureService`; it captures the raw file (video included — Gemini reads gs://
natively, no montage at intake) BEFORE `_run_operator`, which sets `ctx.file_id`.
`apps/lab/features/board/handlers.py::_extract_file` returns `(file_id, file_kind, mime)`;
`apps/lab/services/intake_queue_poller.py` re-derives mime from `file_kind` on a retry
(`_MIME_BY_KIND`). See `../apps/lab/intake.md`.

## Files
- `libs/vision/{reader,gemini_reader,claude_reader,frames}.py`
- `libs/storage/{blob,gcs}.py`
- `libs/files/{model,repo,capture}.py`
- `libs/llm/usage.py`, `libs/llm/engine/document_reader.py`
- `libs/llm/mcp/{registry.py,tools/read_file.py}`
- `libs/providers/{vision,storage,files,llm_usage,__init__}.py`
- `libs/models/enums.py`
- `db/migrate.py`, `db/migrations/conduit/{001_files,002_llm_usage}.sql`
- Cross-links: `llm/mcp/tools/read-file-service.md`, `llm/gemini.md`, `../apps/lab/intake.md`.
