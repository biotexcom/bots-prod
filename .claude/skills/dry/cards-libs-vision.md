# dry cards — libs.vision zone

## Contents
- `libs.vision.prompt` — the eyes' prompt home: shared preamble + per-type perception
- `libs.vision.prefetch` — capture-time speculative read, claimed later by `read_file`

### libs.vision.prompt
`libs/vision/prompt.py`
**Card scope:** paths `libs/vision/prompt.py` · verified `eb4897d54`
- **Use when:** any vision eye (Gemini / Claude / a future third) needs its prompt.
  TWO contracts live here: `NEUTRAL_VISION_PROMPT`, the JSON-extraction preamble
  every eye prepends to the per-file prompt (fix-4 grill §5.3b parity — the
  LAB/DOCTOR contract), and the vision-speed PERCEPTION layer for the manager
  surface — `PERCEPTION_PROMPT_IMAGE` / `PERCEPTION_PROMPT_VIDEO`, picked by
  `perception_prompt_for(mime)`, where CODE fixes the whole contract and the
  model's own prompt no longer shapes the read. lab-one §4.11 added the SECOND
  surface: `LAB_PERCEPTION_PROMPT`, selected by `perception_prompt_for(mime,
  surface=Surface.LAB_OPERATOR)` — transcription-first like the manager contract,
  plus the lab-shaped typed fields CODE consumes (`patient_name` · `form_date` ·
  `analyses[]` with per-row name/value/unit/reference/flag · `conclusion_text` /
  `recommendation_text` · `names_pathology` · `blood_group` ·
  `afc_counts_present` · `extra_fields[]` `{label, value}` as printed — the
  catch-all the anketa branch fills, so a questionnaire's every answered field
  survives without a typed row each).
- **Extension points:** the doc_type vocabulary inside every constant
  (drift-locked by `tests/libs/vision/test_doc_type_vocabulary.py`, which walks
  the perception prompts too); `PASSPORT_FIELDS` — the FIXED passport key set
  with three consumers (this prompt · `_LINK_SCHEMA` · `libs.core.passport_dates`)
  drift-locked together in `tests/libs/vision/test_perception_contract.py`.
  A new per-type perception branch is a new constant beside these; a new SURFACE
  is a new constant plus a `surface=` arm in `perception_prompt_for` (never an
  `if` at a call site). `perception_schema_for` is the paired typed
  `response_schema` — a field added to a prompt without its schema row is a
  field the eye may answer in free text.
- **NOT for / do not merge with:** per-surface BRAIN prompts (`ai/`); the
  per-file caller `prompt` argument (still live on lab/doctor). Do NOT retire
  `NEUTRAL_VISION_PROMPT` in favour of the perception constants — they are
  different surfaces' contracts, and the conveyor owns its own.
- **Example** (from `gemini_reader.read`):
  `f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}"`

### libs.vision.prefetch
`libs/vision/prefetch.py`
**Card scope:** paths `libs/vision/prefetch.py` · verified `eb4897d54`
- **Use when:** CODE knows a file will be read before the model asks for it.
  `start(file_id=…, mime=…, telegram_id=…, contact_id=…)` fires the read at
  CAPTURE time (idempotent per file_id, supervised named task); `claim(file_id)`
  awaits it — `asyncio.shield`ed, so a cancelled brain turn never kills the
  shared read. A miss returns None and the caller reads live. APP scope, one
  registry per process (`libs.providers.vision`).
- **Extension points:** `_PREFETCH_TTL_S` / `_MAX_ENTRIES` — the lazy-eviction
  budget (a RUNNING task is never evicted). `drain()` for shutdown/test flush.
  A second prefetching surface starts its own `start(...)` call site; the
  registry is keyed by file_id alone. lab-one §4.11 wired the SECOND surface —
  `LabIntakeService._capture_or_classify` starts the read at capture and
  `_perceive` claims it, which is what makes the phase's zero-Claude-turn intake
  fast rather than merely cheap.
- **NOT for / do not merge with:** a cache inside `DocumentReaderService` — that
  would give the ONE shared service a second responsibility and silently share
  manager reads with the lab/doctor surfaces. Not Redis either: it is
  process-local BY DESIGN (`architecture.md`'s lossy-cache class), so a restart
  degrades to today's live read instead of persisting PII for no gain.
- **Example** (`producer_dialog.on_dialog_input`, right after a successful capture):
  `prefetcher.start(file_id=file_id, mime=mime, telegram_id=tid, contact_id=contact_id or None)`
- **Second surface** (`LabIntakeService._perceive`, claiming what capture started):
  `claimed = await self._prefetcher.claim(file_id)`
