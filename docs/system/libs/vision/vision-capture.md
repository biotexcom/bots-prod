# System — vision + capture + storage (conduit-1a foundation)

Technical twin of the conduit vision foundation. Source of truth:
`libs/vision/`, `libs/storage/`, `libs/files/`, `libs/llm/usage.py`,
`db/migrations/conduit/`. This layer is INVISIBLE — it has no manager/trainee UI;
it sits behind the unchanged `read_file` MCP tool and the lab intake seam.
Cross-links: `llm/mcp/tools/read-file-service.md`, `llm/gemini.md`,
`../apps/lab/intake.md`.

## What it is
A hexagonal (ports & adapters) vision backend + a total file-capture layer:
- `DocumentReaderService` keeps its external contract but routes the read ORDER
  per file (fix-2b §4.2, `libs/vision/route.py::route_vision_read`: mime → known
  label → surface): it holds two `VisionReader` adapters — `GeminiVisionReader`
  (reads a `gs://` object natively on Vertex) and `ClaudeVisionReader` (the
  Opus 5 document-reader manager (owner 2026-07-27) + an ffmpeg video montage). Whichever the route
  does not pick is the fallback.
- A code-driven `FileCaptureService` writes exactly one `call_bot.files` row + one
  GCS blob per inbound file, unconditionally and BEFORE the model runs.
- `LlmUsageRecorder` writes one `call_bot.llm_usage` row per **Gemini** vision call
  that returns a response (owner 2026-07-03: only Gemini is accounted — the Claude
  fallback records nothing; an errored Gemini call has no `usage_metadata` to record).

## Screens ↔ files
No user-facing surface (invisible foundation). Key symbols:
| Concern | File · symbol |
|---|---|
| Vision port + handle | `libs/vision/reader.py::VisionReader`, `::FileRef` |
| Per-read route (pure) | `libs/vision/route.py::route_vision_read`, `::VisionRoute`, `::RouteRule` |
| Gemini adapter (`gemini=`) | `libs/vision/gemini_reader.py::GeminiVisionReader` |
| Claude adapter (`claude=`, Opus 5) | `libs/vision/claude_reader.py::ClaudeVisionReader` |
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
`category text DEFAULT 'unclassified'` (auto-classified at capture since 1d —
`libs/vision/classifier.py` FileClassifier on Gemini Flash
(`settings.gemini_flash_model`), `FileCategory` enum + `SCREENSHOT`; hash-dedup
via `category_by_hash`, fire-and-forget with `drain_pending_classifications()`
for tests), `telegram_file_id text`, `gs_uri text`,
`content_hash text NOT NULL`, `mime text`, `size_bytes bigint`, `source text`
(`lab` — intake; `manager` — the 1c producer dialog's C20 capture of DM
photos/documents),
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
4. On `GoogleAPIError` OR `GoogleAuthError` (the latter, e.g. a `RefreshError` from a
   rotated SA key, is a DISJOINT hierarchy — NOT a `GoogleAPIError`) → `logger.exception(
   "file_capture_gcs_failed")`; NEVER raised into intake. The row survives with
   `gs_uri=NULL` (the file is not lost — `telegram_file_id` remains) and the poller
   retry re-uploads it. NOTE: on that turn the lab `read_file` path (a `files`-row
   rebuild with `local_path=None`) can read NEITHER eye, so the file parks + retries;
   a true no-GCS local fallback + orphan-object reconciliation is a 1d follow-up.
Returns a `FileRef(gs_uri, mime, size, local_path, file_id)`.

## Read flow (`DocumentReaderService.read`)
Signature: `read(*, telegram_id, prompt, file_id, surface) -> DocumentFacts`.
1. `file_id is None` → `logger.error("read_file_no_file_id")` → `unreadable` (an
   orchestration bug, never a silent wrong-file read).
2. `FilesRepository.by_telegram_file_id(file_id)` → latest row; `None` →
   `logger.error("read_file_unknown_file_id")` → `unreadable`.
3. Build `FileRef(gs_uri=rec.gs_uri, mime=rec.mime or "application/octet-stream",
   file_id=file_id)`; `route_vision_read(mime=ref.mime, category=rec.category,
   surface=surface)` picks the primary eye (Gemini or Claude) — the other is the
   fallback. `logger.info("document_read_started", route=route.primary.value,
   rule=route.rule.value, file_id=…)` (fix-2b §4.2 — MOVED here after resolution so
   the chosen route rides the event; the pre-resolution failure paths keep their
   own events). Call `primary_reader.read(..., contact_id=rec.contact_id)`.
4. Chosen-primary `doc_type == "unreadable"` → `logger.warning("vision_fallback",
   route=route.primary.value)` → `fallback_reader.read(...)`.
5. Still `unreadable` → `logger.warning("document_read_dead_letter")` and return
   `unreadable`. A genuinely-unreadable document is a BUSINESS outcome (blurry photo,
   non-medical file), NOT a pageable infra error — it does NOT page the error topic;
   the underlying INFRA failures (Gemini `APIError`, a Claude stream/credit error)
   are surfaced at their source in the adapters. Never a silent empty success.

The `file_id` reaches `read_file._run` deterministically via `ctx.file_id`
(code-supplied at the seam, exactly like `ctx.file_kind`), NOT the model's echoed
text (1a §4.1 / Clarify D1). `read_file._run` also forwards
`ctx.surface.value if ctx.surface else "document_reader"`.

## GeminiVisionReader (the Gemini eye) branches
`gs_uri is None` → `unreadable` (Gemini reads ONLY gs://; the Claude adapter takes
the local path). Contents = `[types.Part.from_uri(file_uri, mime_type), neutral+caller prompt]`;
config = `response_mime_type="application/json"` + `SafetySetting(threshold="OFF")`
×4 (medical content is neutral clinical data, foundation §7 — `OFF`, NOT `BLOCK_NONE`;
`OFF` disables the filter, `BLOCK_NONE` still scores and can block medical imagery). The client retries
408/429/5xx natively (`HttpRetryOptions`); an exhausted `errors.APIError` →
`vision_gemini_api_error` warning → `unreadable`. Every non-error response records
usage (`usage_to_cost` → `LlmUsageRecorder.record(provider="gemini")`). A blocked
response (`_is_blocked`: no candidates / `finish_reason` in `_BLOCK_FINISH` /
`prompt_feedback.block_reason` / empty text) → `vision_gemini_blocked` → `unreadable`.
Else `parse_document_reply(resp.text)` — **raw_decode-first (1c §4.12)**: the
parser tries `json.JSONDecoder().raw_decode` from the first `{` (parses the
FIRST complete object, ignoring a second object / stray brace in the tail —
5/61 real spike replies), then falls back to the fence-strip + outermost-braces
path, then `unreadable`. Concurrency: module `GEMINI_VISION_SEMAPHORE
= asyncio.Semaphore(2)`. Neutral prompt: the shared `libs.vision.prompt.NEUTRAL_VISION_PROMPT`
(fix-4 §4.5а — was the Gemini-local `_NEUTRAL_PROMPT`; both eyes now import the one constant;
DRAFT — tuned on real LAB samples at acceptance).

## ClaudeVisionReader (the Claude eye, Opus 5 — owner 2026-07-27) branches
Local path = `ref.local_path` or (download `ref.gs_uri` to a scratch temp; both None
→ `vision_claude_no_source` → `unreadable`). A `video/*` mime → `vision_montage_started`
→ `extract_montage` → `vision_montage_completed` (the montage lives ONLY here now, and
the effective mime becomes `image/jpeg`); else read the file directly.

**Two input modes (fix-4 §4.5, `_run`/`_media_for`).** `_media_for(mime, path, tid)`
decides per read and `vision_claude_input_mode` (mode=`media`|`agentic`) logs it:
- **Direct content block (`media`)** — an `image/*` (≤ `_MAX_IMAGE_BYTES` 3.5 MB) or an
  `application/pdf` (≤ `_MAX_PDF_BYTES` 30 MB) is handed to the model AS a streaming-input
  content block (`MediaAttachment` → `send(media=…)`; image block / `document` block,
  spike-proven on claude-agent-sdk 0.2.95). The prompt is the shared preamble + caller
  prompt, with NO disk-path line.
- **Agentic disk path (`agentic`)** — any other mime, or an over-guard image/PDF
  (`vision_claude_media_too_large`), or an `OSError` reading the file
  (`vision_claude_media_read_failed`) → `media=None`; the prompt appends
  `The file to read is on disk at: {input_path}` and the model reads it with `Read`. The
  vision manager is granted the real file homes for this via `add_dirs`
  (`libs/providers/vision.py::vision_add_dirs` = the download tempdir + the local Bot API
  work dir when `settings.lab.bot_api_base_url` is set); without the grant a headless
  session denied `Read` and every read parsed as `unreadable` (fix-4 §4.5а root cause).
  `max_turns` stays 3 (owner 2026-07-09 «не подымаем»).

Both modes prepend `libs.vision.prompt.NEUTRAL_VISION_PROMPT` — the SHARED JSON-extraction
preamble, one constant imported by BOTH eyes (fix-4 §4.5а: its absence on the Claude side
made every successful read parse as `unreadable`; drift-locked by
`tests/libs/vision/test_doc_type_vocabulary.py`). `manager.send(remember=False)` collects
`end`/`error`. A stream error with no answer → `unreadable`; `VideoExtractError` →
`unreadable`. **Claude usage is NOT recorded** to `llm_usage` — only the Gemini primary is
accounted (owner decision 2026-07-03; `StreamEvent` carries no token counts anyway). The
reader takes no `recorder`. Scratch + montage unlinked in `finally` (best-effort).

## Infra-error escalation + kill-switch (1d Task 19)

`DocumentFacts.unreadable(cause=…, raw=…)` is the ONLY way adapters build an
unreadable fact; `cause: InfraErrorCause` (`gemini_api` / `gemini_blocked` /
`claude_stream` / `credit` / `auth`; None = content-level, not infra). The
Claude adapter maps its stream error through
`ClaudeBannerTemplates.classify_error` (credit/auth are the page-immediately
causes). `DocumentReaderService` routes infra outcomes through
`libs/vision/escalation.py::VisionEscalator` — `SET nx ex=3600` on
`vision:err:{source}:{cause}` so the error topic gets ONE `vision_infra_error`
ERROR per cause per hour (repeats → `vision_error_throttled` WARNING; Redis
down → un-throttled ERROR). Taxonomy (fix-2b §4.2 — PROVIDER-keyed, so it names
the ACTUAL primary regardless of read order, via `_SOURCE_OF[route.primary]`):
the chosen primary infra-failed but the fallback read → "degraded" line naming
the real roles (`vision degraded: {route.primary} … running on the
{route.fallback} fallback`); both down → ONE escalation naming both causes, keyed
on the Claude-side cause when it is serious (credit/auth/stream) else the
Gemini-side cause (position-independent — reduces to the old behaviour for the
Gemini-primary order); both content-None → `vision_dead_letter` WARNING (not
infra). A `vision:kill` Redis
key short-circuits every read to `unreadable()` (source="vision",
cause="killed") — the owner's emergency stop. Wired in
`libs/providers/vision.py` (Redis + escalator kwargs).

## GCS reconciliation (1d Task 20)

`libs/files/reconcile.py::GcsReconciler` — two APScheduler jobs
(`scheduled_jobs.py`): `gcs-reupload` (hourly at :17) re-downloads
`gs_uri IS NULL` rows (>15 min old) from Telegram by `telegram_file_id` and
re-uploads (per-row isolation; expired file id → `gcs_reupload_file_gone`
WARNING); `gcs-orphan-sweep` (04:17 Tashkent) lists the bucket
(`BlobStore.list_keys`, fields-projected, 1 Class A call per 1000 objects) and
deletes objects no `files` row points at, >24 h old (epoch parsed from the
capture key; unparseable → kept), with a generation guard
(`delete_key(if_generation_match)`; 412 → survives). `FileRef.size` was
DROPPED (unused; fabricated 0 on the DB path) — the `files.size_bytes` column
is untouched.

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
- `libs/vision/{reader,route,gemini_reader,claude_reader,frames,prompt}.py`
- `libs/llm/engine/claude_process_manager.py` (`MediaAttachment` · `send(media=…)` · `add_dirs`)
- `libs/storage/{blob,gcs}.py`
- `libs/files/{model,repo,capture}.py`
- `libs/llm/usage.py`, `libs/llm/engine/document_reader.py`
- `libs/llm/mcp/{registry.py,tools/read_file.py}`
- `libs/providers/{vision,storage,files,llm_usage,__init__}.py`
- `libs/models/enums.py`
- `db/migrate.py`, `db/migrations/conduit/{001_files,002_llm_usage}.sql`
- Cross-links: `llm/mcp/tools/read-file-service.md`, `llm/gemini.md`, `../apps/lab/intake.md`.
