# Conveyor-1a · Foundation "vision + capture + storage" — design

> Date: 2026-07-03 · Status: DESIGN (approved by owner) · Phase: Conveyor-1 (Analyses), sub-phase **1a**.
> Builds on the foundation `2026-07-02-conduit-0-foundation-design.md` (§7 vision, §9 data,
> §10 capture/storage, §13 DRY, §17 build-map) — that doc is the source of truth for cross-cutting
> decisions; this doc is 1a detail only. Manager-facing screens are NOT touched here (that is 1c/1d).

## 0. Conveyor-1 decomposition (agreed with owner 2026-07-03)
The Conveyor-1 build-map (foundation §17) is ~9 workstreams; a monolithic design is forbidden
(`dev-design` §9). It is cut into 4 sub-phases, each a full Design→Plan→Execute→Post-work cycle:
- **1a · Foundation "vision + capture + storage"** — THIS sub-phase. Invisible to the manager:
  `files` + total capture, GCS storage adapter, `llm_usage`, a Gemini vision adapter behind
  `read_file` (+ move the video/dedup helpers into `libs/`). Validated by the spike + tests + on LAB
  against the existing lab intake and the harvest corpus.
- **1b · Manager brain** — split `call_bot.managers` → `staff` / `lab_partners` / `doctor_partners` /
  `nurses` (+M2M) + partner registry; unify the 2 normalizer subclasses onto `SurfaceConfig`;
  `conductor.md`; surface `MANAGER_ANALYSES`; a thin `manager-operator`. (The `managers` split is
  moved HERE, not 1a: it is needed exactly where partner names / routing are read; 1a has no
  dependency on it — this keeps the blast radius contained.)
- **1c · Producer (send to lab)** — rewrite the 🧪 producer (D1–D4): passport vision, identity A/B
  match, dispatch; `libs/lab_link` ports (the first real cross-project call); tools
  `send_to_lab` / `link_by_passport` / `set_switch_program`. (`lab_link` is moved HERE: in 1a/1b no
  app calls another — an empty port package earlier would be YAGNI.)
- **1d · Receive + Q&A + analysis data** — lab events → fold, deviations / colours / 💬 badge,
  composer §5, `deliver_to_topic`; the analysis-data schema §9А(в) (`Slot.parameters` + FHIR fields).
- golden-set / `reason_code` seeding is folded into each sub-phase's Post-work, not a separate sub-phase.

The remaining large conveyor phases (2 Doctor · 3 Treatment · 4 Other) are decomposed when reached
(≈2–3 / 2–3 / 1–2 sub-phases). Order of magnitude for the conveyor: 4 large phases / ≈10 sub-phases,
plus 2 separate ROADMAP projects afterwards.

---

## 1. Problem
**Context.** The foundation decided: move vision Opus→Gemini (cheaper, native video, offloads the
$200/mo Claude pool), and store every inbound file TOTALLY and unconditionally (for analytics and the
future "AI verdict"). Today vision is Opus-vision via `read_file` → `DocumentReaderService`, which reads
the file FROM DISK by a path embedded in the prompt (the lab intake downloads the file to a scratch path
and tells the operator "a file arrived at {scratch}, read it with read_file"). There is NO capture layer,
file registry, storage, or LLM-cost accounting yet (grep confirmed: 0 lines for `files` / `llm_usage` /
`drive` / `content_hash`). 1a builds this invisible foundation.

**Spike (2026-07-03, real harvest files, dev GCP project `biotexcom-ai`) — de-risked the §7 bet:**
- `models.list()` confirmed both IDs: `gemini-3.1-pro-preview` (documents) and `gemini-3.5-flash` (video).
- 3 analysis PDFs (pro + flash): both read type / lab / name / value correctly; **medical content PASSED**
  (`finish=STOP`, no SAFETY block — the key open risk from foundation §18 is resolved). flash is ~5×
  faster (1.5 s vs 8.7 s) but chattier (markdown / preambles); pro is stricter about format.
- 1 ultrasound clip, 6 MB (flash, native): `is_ultrasound=true`, region=kidneys, timecodes, overlay
  measurements, date, even the on-screen Russian UI text; correctly reported "no written conclusion in
  the video".
- Caveats (to close in 1a Execute validation): the 3 PDFs happened to be blood-group forms (single value)
  — a deep multi-parameter panel (CBC / hormones + reference ranges) was not yet tested; the clip was a
  short single-region one — a long 8–14 min multi-organ video (the DOMINANT case, needs `gs://`) was not
  covered. Script: `others/gemini_spike.py`.

**Decision drivers (become the scoring criteria):**
1. **Fit to the foundation** — §7 (Gemini + Opus fallback), §10 (capture = code, not MCP; `files` is a
   table, not JSONB; GCS storage; dedup by `content_hash`), §9 (`llm_usage` 100%), hexagonal ports
   (the seam is a Protocol).
2. **Blast radius / backward compatibility** — 1a swaps the vision BACKEND of the existing lab intake;
   the `read_file` contract and all its callers MUST NOT change; migrations are additive (database.md #19).
3. **Testable without real Gemini / GCS** — adapters behind a port are replaced with `AsyncMock` in tests;
   no real external call is ever spawned (testing.md #25).
4. **Budget** — read-once + dedup by hash; Gemini on a separate GCP bill; 100% accounting in `llm_usage`.
5. **dev/prod separation** — Gemini project and GCS bucket come from `.env` / `.env.test`; dev-parity
   (identical code paths, only the external resources differ; foundation §10).
6. **DRY / layout for growth** — shared vision/capture/storage lives in `libs/` (≥2 projects:
   lab + potential + doctor); adding a partner/provider = a new adapter behind the port, the core is
   untouched.

**Success criteria (measurable):**
- Every inbound file (in the lab intake today; in manager/doctor as later phases land) UNCONDITIONALLY
  produces one `files` row (`telegram_file_id` + `gs_uri` + `content_hash` + `mime` + `size` + `category`),
  even when the model call fails.
- `read_file` returns the same `DocumentFacts`, but reads via Gemini; on empty / SAFETY / error → retry →
  Opus-vision fallback → dead-letter (error topic + `unreadable`). There is never a silent empty success.
- Every Gemini and Claude vision call writes one `llm_usage` row (provider, surface, contact_id, tokens,
  cost).
- All external calls sit behind ports → the suite is green with no real Gemini / GCS; on LAB a real run
  over the harvest corpus produces the verbose trace (foundation §16).

**Out of scope (in 1a):** any manager screen/button; the `managers` split (→1b); `lab_link` ports (→1c);
slotting / `record_analysis` / FHIR analysis fields (→1d); passport vision as a distinct flow (→1c — it
reuses the finished `read_file`); the "anonymize a contact" seam (later); vector search / embeddings
(the future "AI verdict").

## 2. Decision

### 2.1. Vision architecture — a `VisionReader` port + 2 adapters (hexagonal; foundation "ports")
`DocumentReaderService.read()` keeps its contract (in: file handle + prompt; out: `DocumentFacts`) but
internally calls a `VisionReader` port. Two adapters: `GeminiVisionReader` (primary) and
`ClaudeVisionReader` (fallback = today's Opus path). The port is required regardless — otherwise the §7
"empty/SAFETY → Opus" fallback has nowhere to live.

| Criterion (weight) | (a) port + 2 adapters | (b) if/else inside the service | (c) Gemini as a Surface |
|---|---|---|---|
| §7 Opus fallback (30) | 5 — natural | 3 — by hand | 2 — a Surface is not a Gemini process |
| Testability (25) | 5 | 3 | 2 |
| Fit to foundation ports (20) | 5 | 2 | 3 |
| Blast radius (15) | 5 — callers untouched | 4 | 2 — breaks the SurfaceConfig model |
| DRY / growth (10) | 5 | 3 | 3 |
| **Σ** | **500** | **295** | **235** |

(c) does not fit at all: Gemini is an HTTP SDK, not a Claude subprocess, so it does not map onto
`SurfaceConfig` / `ClaudeProcessManager`. **Chosen: (a).**

### 2.2. File handle (the §7↔§10 seam) — read from the GCS archive by `gs://`
Today the file reaches vision as a disk path inside the prompt (the Claude CLI reads from disk). Gemini
cannot read a path — it needs BYTES or a `gs://` URI. Since storage is GCS (§2.3, the Drive→GCS revision
of 2026-07-03), capture has already put the file into GCS → we already hold a `gs://` URI. `read()`
receives `FileRef(gs_uri, mime, size, local_path, file_id)`. `GeminiVisionReader` reads
`types.Part.from_uri(file_uri="gs://…", mime_type=...)` **uniformly for ALL files** (PDF / photo / video,
any size). **context7-verified: on Vertex the Files API (`client.files.upload`) does NOT exist — that is
the Gemini Developer API path; Vertex accepts large files only as `gs://`** (docs: the `if client.vertexai`
branch uses `gs://` URIs). This also SIMPLIFIES the design: the file is already in the archive → there is
no separate staging step and no inline-vs-`gs://` branch, and a large 1 GB ultrasound is handled by the
same path. The intake read happens while the object is still Standard (§2.3) → free.
`ClaudeVisionReader` fallback: it downloads the object from GCS to a scratch path → path in the prompt
(Claude CLI reads from disk); video → a montage via the moved `frames.py`.

### 2.3. Storage — a `BlobStore` port + `GcsStore` (GCS = archive AND Gemini input) (§10; revises §18)
**Drive was REJECTED on 2026-07-03:** the Biotexcom Google Workspace domain policy forbids adding an
external service account as a member of a Shared Drive → the SA is not admitted. GCS has no such barrier
(it is project IAM on `biotexcom-ai`, where the SA is native). Also, Vertex reads `gs://` DIRECTLY from
the archive → one store serves both as storage and as the model input (Drive would require a separate
staging step). Cost with the lifecycle rule is ≈ $1–4 / month per TB (owner confirmed; ≈ $14/year/TB in
Archive) — acceptable.
- Port `BlobStore.put(data, *, key, mime) -> gs_uri` and `.open(gs_uri) -> bytes`. `GcsStore` uses
  `google-cloud-storage`; the client is SYNCHRONOUS → every call is wrapped in `asyncio.to_thread`
  (async-python-patterns). The bucket comes from env (`GCS_FILES_BUCKET`; prod and dev differ).
- **"Folder per girl" = a key PREFIX**, with no table and no folder creation:
  `{env}/contact_{id}/{created_at}_{file_id}.ext`. `contact_id = NULL` (before linking) → prefix
  `unassigned/`; the "move" on linking (1d) is a copy+delete of the object. In the Cloud Console the
  prefixes appear as folders (for a human). The bot never looks a file up by prefix — it reads `gs_uri` /
  `file_id` from the `files` row (§4.4). The filename in 1a is neutral; a "smart" name (organ/type) arrives
  later with the Gemini-Flash classifier (in 1a `category='unclassified'`).
- **Lifecycle on the bucket (owner configures):** Standard → **Coldline** at ≥90 days → **Archive** at
  ≥365 days (a file is read ~once at intake, then rarely touched; there are no early deletions, so the
  minimum-duration fee is irrelevant). The intake read happens in Standard, free; rare future reads cost
  cents.
- Second source — the Telegram `file_id` (in `files`), a fast re-fetch of a recent file without hitting GCS.
- dev/prod are SEPARATED (own bucket; dev-parity — identical code paths).

### 2.4. Capture — code, unconditional, BEFORE and INDEPENDENT of the model (§10)
`FileCaptureService`: for each inbound file → download → `content_hash` → **one `files` row PER
OCCURRENCE** (total capture: one girl ≠ another even with identical bytes — both rows exist). Dedup is NOT
"do not record"; it is: (a) blob — content-addressed by hash (same hash → same GCS object, not re-uploaded);
(b) vision — read-once (same hash already read → reuse the facts; optional, may be deferred). Capture is
NOT an MCP tool (the model could forget to call it). Interpretation (the per-file Gemini-Flash category
label) is a separate step on top; in 1a it is enough to write `category='unclassified'` where there is not
yet a classifier (full auto-labelling arrives in later phases).

### 2.5. LLM accounting — a `llm_usage` table + recorder (§9)
A thin `LlmUsageRecorder.record(provider, surface, contact_id, tokens_in, tokens_out, cost_usd, purpose)`;
called from `GeminiVisionReader` (usage from `resp.usage_metadata`, cost from `PRICING` in
`libs/llm/gemini/config.py`) and from the Claude path (from the engine's token counts). 100% coverage.

### 2.6. Package layout (PROPOSED to the owner — confirm before Execute)
- `libs/vision/` — `reader.py` (the `VisionReader` port + `FileRef`), `gemini_reader.py`,
  `claude_reader.py`, `frames.py` (moved from `apps/lab/services/video_frames.py`).
  `DocumentReaderService` stays in `libs/llm/engine/document_reader.py` but depends on the port.
- `libs/storage/` — `blob.py` (the `BlobStore` port), `gcs.py` (`GcsStore`).
- `libs/files/` — `model.py` (`FileRecord`), `repo.py` (`FilesRepository`), `capture.py`
  (`FileCaptureService`).
- `libs/llm/usage.py` — `LlmUsageRecorder` + the model/repo for the `llm_usage` row (next to the Gemini client).
- Migrations — a NEW namespace `db/migrations/conduit/` (shared conveyor tables: `files`, `llm_usage`;
  partner tables later). `db/migrate.py` — register the namespace (verify in Plan that the runner picks
  it up).
- Dishka providers — own files under `libs/providers/` (port→adapter: `BlobStore`→`GcsStore`,
  `VisionReader`→`GeminiVisionReader` with the fallback, `FilesRepository`, `LlmUsageRecorder`); APP scope
  with `yield`; fail-loud on empty config (like the Gemini client). Zero edits to the composition root
  (auto-discover) — DI-rule §6.
- **⚠️ RULE RECONCILIATION (Gemini review 2026-07-03).** This makes Gemini a **production** vision client
  WITH a Dishka provider. `dependency-injection.md §15` currently states the opposite — "the Gemini
  reviewer (`libs/llm/gemini/`) is the ONE HTTP-SDK LLM client and is a **dev tool** with **NO Dishka
  provider**". The foundation §7 supersedes that (vision → Gemini in production), but the rule TEXT is now
  stale and the 1a design contradicts it. **RESOLVED 2026-07-03 (owner-authorized):** `dependency-injection.md
  §15` was updated to give Gemini TWO roles — (a) the dev-only reviewer (no provider), (b) the production
  vision client (this `GeminiVisionReader` + APP-scope provider). The "no Dishka provider" restriction now
  applies ONLY to the reviewer.
- pyproject dependencies: `google-cloud-storage` (GCS). `google-genai` is already present. No Drive
  libraries are needed.

### 2.7. Project conventions (owner confirmed as a requirement)
`provider` / `source` / `category` → `StrEnum` in `libs/models/enums.py` (never free text);
`FileRef` / `FileRecord` → `@dataclass(frozen=True, slots=True)`; safety categories + the mime allowlist →
`frozenset` / `tuple`; closed sets → `Literal` / `type`; structured logging (`*_started` / `*_completed`
+ `flow_run_id` + `contact_id` + `provider` + tokens, at INFO — logging.md); EVERY vision / GCS / credit
error goes through the single choke point `log_claude_error` / `logger.exception` → the error topic
(error-handling.md §3 — so the owner reacts in time).

## 3. Changes — overview (the §3 completeness gate — owner agreed 2026-07-03)
| # | What changes | Files (create / touch) |
|---|---|---|
| 1 | The `VisionReader` port + `FileRef` + refactor `DocumentReaderService` onto the port (the `read_file` contract does not change) | `libs/vision/reader.py` (new); `libs/llm/engine/document_reader.py` |
| 2 | `GeminiVisionReader` — Gemini behind the port (safety OFF×4, neutral prompt, `Part.from_uri(gs://…)` uniformly) | `libs/vision/gemini_reader.py` (new); reuses `libs/llm/gemini/client.py` |
| 3 | `ClaudeVisionReader` — today's Opus path as the FALLBACK + §7 "empty/SAFETY → fallback → dead-letter" logic | `libs/vision/claude_reader.py` (new); `document_reader.py` |
| 4 | Move `video_frames.py` → `libs/vision/frames.py` (fallback-only) + rewire the `lab_intake` video branch through `read_file` (Gemini native; montage demoted into `ClaudeVisionReader`) + repoint 4 imports | `libs/vision/frames.py`; `apps/lab/services/lab_intake_service.py` + 3 tests |
| 5 | Table `files` + `FileRecord` (frozen) + `FilesRepository`; `gs_uri` + `telegram_file_id`; `content_hash` NOT unique (a row per occurrence) | `db/migrations/conduit/001_files.sql` (new); `libs/files/model.py`, `repo.py` (new) |
| 6 | Capture layer `FileCaptureService` (download → hash → `files` row → `GcsStore.put` → `gs_uri`), code, unconditional | `libs/files/capture.py` (new) |
| 7 | Port `BlobStore` + `GcsStore` (`google-cloud-storage`, `to_thread`, prefix-per-girl); lifecycle on the bucket (owner) | `libs/storage/blob.py`, `gcs.py` (new) |
| 8 | Table `llm_usage` + `LlmUsageRecorder` + calls from both vision paths | `db/migrations/conduit/002_llm_usage.sql` (new); `libs/llm/usage.py` (new) |
| 9 | Enums `LlmProvider` / `FileSource` / `FileCategory` (StrEnum) | `libs/models/enums.py` |
| 10 | Settings + secrets: Gemini prod/dev (exists) + `GCS_FILES_BUCKET` (prod/dev) + the migration namespace; deps | `libs/core/config.py`; `db/migrate.py`; `pyproject.toml`; `.env` / `.env.test` |
| 11 | Dishka providers (port→adapter, APP scope, yield, fail-loud) | `libs/providers/vision.py`, `storage.py`, `files.py`, `llm_usage.py` (new) |
| 12 | Knowledge sync: system spec `docs/system/libs/vision-capture.md` (draft@Design); the Gemini neutral prompt (drafted here) | `docs/system/libs/…` |

## 4. Detail

### 4.1. Vision port + service refactor (change 1)
```python
# libs/vision/reader.py
@dataclass(frozen=True, slots=True)
class FileRef:
    gs_uri: str                      # gs://… — Gemini reads from here (the file is already in the GCS archive)
    mime: str
    size: int
    local_path: Path | None = None   # scratch for the Claude fallback (downloaded from GCS)
    file_id: str | None = None       # telegram; for logs/echo/second source

class VisionReader(Protocol):
    async def read(self, *, ref: FileRef | None, prompt: str,
                   telegram_id: int, contact_id: int | None) -> DocumentFacts: ...
```
`DocumentReaderService` (in `libs/llm/engine/document_reader.py`) no longer holds a `ClaudeProcessManager`
directly — it takes `primary: VisionReader` + `fallback: VisionReader`. `read()`:
1) `facts = await primary.read(...)`; 2) if `facts.doc_type == "unreadable"` OR an empty/SAFETY signal →
`logger.warning("vision_fallback")` → `facts = await fallback.read(...)`; 3) if the fallback is also empty
→ `log_claude_error` (→ topic) + return `unreadable` (dead-letter). `parse_document_reply` and the
defensive JSON parse are reused as-is. **The EXTERNAL `read_file` schema (the brain calls it with a
`prompt`) does not change**, but internally `_run` / `read()` now RESOLVES the `FileRef` from capture
**strictly by the `file_id` the brain echoes** (the lab-intake prompt already forces the operator to echo
the exact `file_id`; resolution is a `files`-row lookup by `telegram_file_id`). "Most recent file for this
`telegram_id`" is deliberately NOT used — it is ambiguous under a Telegram media group / several files
arriving at once (Gemini review 2026-07-03). If the brain echoes no `file_id`, that is a prompt bug →
`logger.error` → topic, never a silent wrong-file read. Invariant: capture (§4.4) runs AT INTAKE, before
the read → the `FileRef` resolves. Callers (`apps/lab/*`) get the same `DocumentFacts`.

### 4.2. GeminiVisionReader (change 2)
- Client — `build_gemini_client(settings)` from `libs/llm/gemini/client.py` (reused; APP scope).
- `contents = [types.Part.from_uri(file_uri=ref.gs_uri, mime_type=ref.mime), prompt]` — **uniform for all
  sizes** (the file is already in the GCS archive; there is no inline-vs-`gs://` branch — a simplification
  over the Drive variant).
- `safety_settings` = 4 categories **OFF** (the spike confirmed OFF works and medical content passes).
- Neutral prompt (draft; §7 "extract, do not diagnose") — one for documents; a video branch asks
  "is this ultrasound? region(s) + timecodes? overlay?" (as in the spike). Final text is authored via
  `dev-ai-brain` in Execute.
- Response → `parse_document_reply` (the same JSON contract). An empty response OR
  `finish_reason ∈ {SAFETY, RECITATION}` → a fallback signal (NOT `unreadable` immediately). An SDK error
  (`errors.APIError`) is retried by the SDK client; on exhaustion → `log_claude_error(classify_error(...))`
  (credit_limit / rate_limit / …) → a fallback signal.
- On success → `LlmUsageRecorder.record(provider="gemini", surface, contact_id, usage…)`.

### 4.3. ClaudeVisionReader fallback + moving frames (changes 3, 4)
`ClaudeVisionReader` = today's Opus path extracted: a wrapper over `ClaudeProcessManager` (the
DOCUMENT_READER surface, `remember=False`), the file as a path in the prompt (the Claude CLI reads from
disk, `ref.local_path`), video → `frames.extract_montage` → photo path. This is the FALLBACK: the primary
video read is Gemini NATIVE (no montage). Hence the `lab_intake` video branch — which today calls
`video_frames` DIRECTLY — is rewired to call `read_file` (which routes to Gemini-native), and the montage
lives only inside the `ClaudeVisionReader` fallback. **Verify the exact current video branch of
`lab_intake_service.py` (montage-then-read vs pass-through) in Plan** — the amount of rewiring depends on
it; the logic of `frames.py` itself is unchanged (a move). Moving `video_frames.py` → `libs/vision/frames.py`
repoints `lab_intake_service.py` + 3 tests (`test_video_frames.py`, `test_lab_intake_video.py`,
`test_intake_flow.py`).

### 4.4. `files` + capture (changes 5, 6)
```sql
-- db/migrations/conduit/001_files.sql   (schema call_bot; namespace conduit)
CREATE TABLE IF NOT EXISTS call_bot.files (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contact_id       bigint REFERENCES call_bot.contacts(id) ON DELETE SET NULL,  -- nullable: file before linking
  category         text NOT NULL DEFAULT 'unclassified',
  telegram_file_id text,
  gs_uri           text,                    -- gs://bucket/{env}/contact_{id}/…
  content_hash     text NOT NULL,
  mime             text,
  size_bytes       bigint,
  source           text NOT NULL,           -- lab / manager / doctor / harvest
  created_at       timestamptz NOT NULL DEFAULT now(),
  created_by       bigint
);
CREATE INDEX IF NOT EXISTS idx_files_hash    ON call_bot.files (content_hash);  -- dedup LOOKUP, NOT unique
CREATE INDEX IF NOT EXISTS idx_files_contact ON call_bot.files (contact_id, created_at DESC);
```
**content_hash is NOT unique** (otherwise a second girl with identical bytes would not be recorded = loss,
§10). One row PER OCCURRENCE. `FileCaptureService.capture(file_id|bytes, *, source, contact_id, created_by)
-> FileRecord`: download (bot API / already on disk with the local Bot API) → `sha256` → `INSERT` the
`files` row (always) → `GcsStore.put(key={env}/contact_{id}/{ts}_{file_id}.ext)` → update `gs_uri`. Code,
unconditional; on a GCS error the `files` row still exists (`telegram_file_id` is the second source, §10)
+ `logger.exception` → topic. Returns `FileRef(gs_uri=…)` for vision. (Optional read-once: before Gemini,
look the facts up by hash; may be deferred to 1d, where read volume grows.)

### 4.5. `BlobStore` + `GcsStore` (change 7)
Port `BlobStore.put(data: bytes, *, key: str, mime: str) -> str` (`gs_uri`) and `.open(gs_uri) -> bytes`
(for the Claude fallback — download to scratch). `GcsStore` — `google-cloud-storage`, SA credentials from
`GOOGLE_APPLICATION_CREDENTIALS`, bucket from env (`GCS_FILES_BUCKET`, prod/dev), **every call wrapped in
`asyncio.to_thread`** (the client is synchronous). Key = `{env}/contact_{id}/{ts}_{file_id}.ext` ("folder
per girl" = a prefix, no table / no creation). I/O retry — `@stamina.retry` on GCS network errors
(error-handling.md §4); on error → `logger.exception` → topic. There is no separate staging logic (the file
is already in the archive; Gemini reads `gs_uri` directly, §2.2).
*Owner prerequisites (before Execute):* create 2 GCS buckets (prod `clinic-bot-files-prod` + dev
`clinic-bot-files-dev`, region `europe-central2` — nearest to Kyiv) + grant the SA `gemini-reviewer-sa@…`
the Storage Object Admin role + **lifecycle: Standard → Coldline ≥90d → Archive ≥365d** + put the names in
`.env` / `.env.test` (`GCS_FILES_BUCKET`). The SA is already in project `biotexcom-ai`. **DONE 2026-07-03:
both buckets created and configured.**

### 4.6. `llm_usage` (change 8)
```sql
-- db/migrations/conduit/002_llm_usage.sql
CREATE TABLE IF NOT EXISTS call_bot.llm_usage (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider     text NOT NULL,          -- gemini / claude
  surface      text NOT NULL,
  contact_id   bigint,
  tokens_in    integer NOT NULL DEFAULT 0,
  tokens_out   integer NOT NULL DEFAULT 0,
  cost_usd     numeric(10,4) NOT NULL DEFAULT 0,
  purpose      text,
  created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_llm_usage_provider ON call_bot.llm_usage (provider, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_llm_usage_contact  ON call_bot.llm_usage (contact_id) WHERE contact_id IS NOT NULL;  -- cost-per-girl (database.md #1: index FK cols)
```
`LlmUsageRecorder.record(...)` never breaks vision: a write failure is caught with the NARROW type
`except (asyncpg.PostgresError, asyncpg.InterfaceError)` → `logger.exception` (no bare `except`,
error-handling.md §6). Gemini cost comes from `PRICING`; Claude cost from the engine token counts (the
provider returns them). (Index on `contact_id` + the narrow except — Gemini review 2026-07-03.)

### 4.7. Config / secrets / deps / providers (changes 9, 10, 11)
- **Enums (`libs/models/enums.py`, StrEnum):** `LlmProvider{gemini,claude}`, `FileSource{lab,manager,
  doctor,harvest}`, `FileCategory{unclassified,passport,analysis_form,conclusion,ultrasound_video,receipt,
  other}` (in 1a only `unclassified` is written, but the enum is ready for the classifier). Safety
  categories — a `frozenset` / `tuple` (as in `review.py::_OFF_CATEGORIES`).
- `Settings`: the Gemini fields exist; add `gcs_files_bucket` via `.env` (prod) / `.env.test` (dev, its own
  bucket). Everything via `.env` (security.md §4), nothing in git.
- `db/migrate.py`: register the `conduit` namespace (verify the runner applies by name + the PK
  `(namespace, filename)` in `applied_migrations`).
- `pyproject.toml`: `google-cloud-storage` (GCS — archive + Gemini input). `google-genai` already present.
  No Drive libraries (Drive rejected, §2.3).
- Providers (`libs/providers/*.py`, separate files): APP-scope `yield`; the `VisionReader` is assembled as
  `DocumentReaderService(primary=GeminiVisionReader(...), fallback=ClaudeVisionReader(...))`; fail-loud on
  empty `gemini_project` / `gcs_files_bucket` (like `build_gemini_client`).

## 5. Grill (pre-mortem / red-team) — "it is 3 months later and this failed — why?"
1. **A long ultrasound 8–14 min / 1 GB.** Solved trivially: the file is already in the GCS archive → Gemini
   reads `gs://` directly (which Vertex requires for large files, context7-verified; no inline limit).
   Montage is the Claude fallback only. On LAB, run a real long 1 GB clip (the spike did not cover it — a
   must-test in Execute).
2. **Gemini occasionally SAFETY-blocks a medical photo** (the spike saw OFF pass, but the sample is small).
   Mitigation: the §7 path empty/SAFETY → retry → Opus fallback already catches this; each case → an
   `llm_usage` row + a warning → visible on LAB.
3. **The same file from DIFFERENT girls** (one template/reformatted) with a GLOBAL unique(content_hash) →
   the second `INSERT` `DO NOTHING` = the girl's file is LOST (a §10 violation). **Fixed in self-review:**
   `content_hash` is NOT unique — a `files` row per occurrence; dedup = do not re-upload the blob
   (content-addressed) + optional read-once, NOT "do not record". In 1a `files.contact_id` is "who sent it";
   "whose result" (with confidence) is 1d.
4. **Capture goes silent on a GCS failure → "nothing is lost" is violated.** Mitigation: the `files` row is
   written BEFORE/INDEPENDENT of GCS (`telegram_file_id` is the second source, §10); a GCS failure =
   `gs_uri NULL` + topic + a re-upload retry job later, not a loss.
5. **The swap breaks the existing lab intake (a regression on the prod clone).** Mitigation: the `read_file`
   contract is unchanged; the `ClaudeVisionReader` fallback is byte-for-byte today's path; the lab-intake
   e2e tests stay green on the mock; on LAB a real run precedes any deploy (big-bang §17).
6. **`llm_usage` / capture add latency to the hot vision path.** Precise split (Gemini review 2026-07-03):
   the GCS upload is SYNCHRONOUS inside capture — vision depends on `gs_uri`, so it must finish first; but
   capture runs at INTAKE (fire-and-forget from the trainee's action, off their ≤500 ms path), not inside
   the `read_file` turn. The `llm_usage` write is the only truly fire-and-forget part, and it uses the
   project pattern: a strong-reference set + `task.add_done_callback(...)` for error logging (async safety,
   error-handling.md §7) — never a bare `create_task`. Vision responds as soon as the model returns.

## 6. Self-review
Done (main context, no subagent). Found and fixed inline:
- **CRIT — a GLOBAL unique(content_hash) on `files` lost the second girl's file with identical bytes**
  (a §10 violation). Removed the unique index → a row per occurrence; dedup redefined as "do not re-upload
  the blob + optional read-once", §2.4 / §4.4 / grill-3.
- **Overstated "read_file unchanged"** → clarified: the external schema is the same, but `_run` / `read()`
  resolves the `FileRef` from capture (§4.1).
- **`frames.py` is not a pure move** → it is a rewire of the `lab_intake` video branch (Gemini native,
  montage → fallback); verify the exact current branch in Plan (§4.3, change 4).

**External APIs verified via context7 (not from memory, 2026-07-03):** google-genai `/googleapis/python-genai`
— `Part.from_bytes` (inline) + `Part.from_uri("gs://…")`; **on Vertex there is no Files API → a large video
goes only via `gs://`** (the `if client.vertexai` branch); the synchronous `google-cloud-storage` client →
`to_thread`. The spike was a real call (not memory): the models, the safety-OFF pass, the native video read.

**Storage revision Drive→GCS (2026-07-03, after approval):** the Biotexcom Workspace domain blocks adding
an external SA as a Shared Drive member → Drive is unavailable. The owner chose the **GCS archive** (see
§2.3): it removes the block, unifies archive + Gemini input (`gs://` directly, the inline/staging branch
removed — a simplification), lifecycle Standard→Coldline→Archive (~$1–4/month/TB). The edits were
propagated across §2.2 / 2.3 / §3 / §4.1 / 4.2 / 4.4 / 4.5 / 4.7 / grill-1,4. Removed: the Drive adapter,
the `drive_folders` table (folder = a key prefix), the inline threshold, and the `google-api-python-client`
/ `google-auth` deps.

Otherwise verified: layers (hexagonal ports, dependency points down), no cross-project imports (all in
`libs/`), additive migrations (namespace `conduit`, backward-read), the hot path (accounting / GCS outside
the response), the vision edge cases (empty / SAFETY / error → fallback → dead-letter).

**Open assumptions carried to Plan:** whether `db/migrate.py` supports the new `conduit` namespace (or a
small runner change is needed); the exact `lab_intake` video branch; the `google-cloud-storage` async
wrapper (`to_thread`).

**Cross-vendor Gemini review (`gemini_review`) — RAN on the full doc + verbatim rules (2026-07-03,
`significant_concerns`, 4 findings, all verified true).** Applied inline: FileRef resolves strictly by the
echoed `file_id`, not "most recent" (§4.1 — media-group ambiguity); `llm_usage` gains a `contact_id` index
(§4.6); the accounting except is narrowed (§4.6); the sync-upload vs fire-and-forget split is made precise
with `add_done_callback` (§5 grill-6). Surfaced as an owner proposal (NOT applied): `dependency-injection.md
§15` is stale — it forbids a Gemini Dishka provider, but 1a needs a production Gemini vision provider (§2.6
rule-reconciliation note). Lesson recorded: the review's value scales with input fidelity — the same
reviewer on a hand-condensed summary found ~1 real issue of 4; on the full doc + verbatim rules it found 4
of 4 including the §15 contradiction.

## 7. Out of scope (key repeats)
Manager screens/buttons (1c/1d); the `managers` split (1b); `lab_link` ports (1c); slotting / FHIR
analysis fields §9А(в) (1d); the per-file Gemini-Flash category auto-labelling (later phases — in 1a
`category='unclassified'`); "anonymize a contact"; embeddings / search (the future "AI verdict").
