# dry cards — libs zone

## Contents
- `libs.core.uzbek_latin` — Uzbek-Latin output guard at human-visible seams
- `libs.vision.prompt` — shared JSON-extraction preamble for every vision eye
- `libs.llm.capture.*` — brain-dialog capture stack → `cards-libs-llm.md`
- `libs.providers.dialog_capture` — DI wiring for the dialog recorder
- `libs.providers.topic_turns` — DI wiring for the per-topic queue + conductor
- `libs.providers.observer_proposals` — DI wiring for the proposal fate repo
- `libs.flows.*` — observer proposals · deliveries map · topic-turn queue → `cards-libs-flows.md`
- `libs.providers.delivered_refs` — DI wiring for the deliveries-map repo
- `libs.files.pdf_preview` — a PDF's first page as a JPEG (a passport must show a FACE)
- `libs.files.markers` — brain-facing glance marker for a captured bare file
- `libs.files.bare_capture` — shared bare-file capture→glance seam (doctor + lab General)
- `libs.files.link_tokens` — temporary file links for the conversation thread
- `libs.providers.link_tokens` — DI wiring for the link-token service
- `libs.api.routes.files` — the HTTP half of the thread's file links
- `libs.templates.thread_speech` — the conversation thread's own bilingual words

### libs.core.uzbek_latin
`libs/core/uzbek_latin.py`
**Card scope:** paths `libs/core/uzbek_latin.py` · verified `fcbcde3b`
- **Use when:** Uzbek text written by a BRAIN is about to be stored or shown to a
  person — call `guard_uzbek_latin(text, **log_fields)` at that seam. It returns
  Latin-only text, is silent on clean input, logs `uzbek_latin_guard_fired` (INFO)
  on a real correction and `uzbek_latin_guard_dropped_char` (WARNING) first if it
  had to DELETE an unmapped codepoint. Measured: the brain leaks Cyrillic into its
  Uzbek line ≈1/3 of runs and no prompt wording stops it, so a NEW Uzbek surface
  must guard at its seam — the brain rule alone is not a guarantee.
- **Extension points:** `latinize_uzbek` (pure, no logging) for a non-seam caller;
  `contains_cyrillic` / `unmapped_cyrillic` for a check without a rewrite. The
  `_CYRILLIC_RANGES` table covers all 507 Cyrillic codepoints (property-tested
  against a `unicodedata` oracle — never re-derive it from a single block).
- **NOT for / do not merge with:** machine payloads and Russian text. `[[FACTS:]]`
  JSON is DB-cross-checked and carries the girl's own Russian name; medical
  `Parameter` values are verbatim off a Russian form; a `ru` turn is legitimately
  Cyrillic. Guard the human-visible Uzbek halves ONLY — the caller decides by the
  turn's resolved OUTPUT-LANGUAGE, never by sniffing the text.
- **Example** (from `brain_dialog._guard_uz_output`):
  `guard_uzbek_latin(body, field="body", **log_extra)`

### libs.vision.prompt
`libs/vision/prompt.py`
**Card scope:** paths `libs/vision/prompt.py` · verified `be9f6869`
- **Use when:** any vision eye (Gemini / Claude / a future third) needs the
  JSON-extraction preamble — prepend `NEUTRAL_VISION_PROMPT` to the per-file
  prompt. One constant, every eye imports it (fix-4 grill §5.3b parity).
- **Extension points:** the doc_type vocabulary inside the constant —
  drift-locked by `tests/libs/vision/test_doc_type_vocabulary.py`.
- **NOT for / do not merge with:** per-surface BRAIN prompts (`ai/`), the
  per-file caller `prompt` argument.
- **Example** (from `gemini_reader.read`):
  `f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}"`

### libs.providers.dialog_capture
`libs/providers/dialog_capture.py`
**Card scope:** paths `libs/providers/dialog_capture.py` · verified `341d0e16`
- **Use when:** the DI wiring for the conveyor-2 phase-2 recorder — `DialogCaptureProvider`
  provides the APP-scope `DialogRecorder` and drains it on teardown. Manually
  listed in `get_libs_providers()` (DI §6 — libs providers are NOT
  auto-discovered).
- **Extension points:** none — one `@provide` with `yield` + `drain()`.
- **NOT for / do not merge with:** `libs.providers.llm_usage` (the accounting
  recorder provider — a distinct APP singleton).
- **Example:** `make_async_container(DialogCaptureProvider(),
  context={asyncpg.Pool: pool})`.

### libs.providers.topic_turns
`libs/providers/topic_turns.py`
**Card scope:** paths `libs/providers/topic_turns.py` · verified `96825d54`
- **Use when:** the DI wiring for the conveyor-2 phase-5a per-topic engine —
  `TopicTurnsProvider` provides the APP-scope `TopicTurnQueue` +
  `TopicTurnConductor` and shuts the conductor down on teardown (queued lines
  survive in Redis, D2). Manually listed in `get_libs_providers()` (DI §6 — libs
  providers are NOT auto-discovered).
- **Extension points:** none — two `@provide`s (queue by-value, conductor with
  `yield` + `shutdown()`).
- **NOT for / do not merge with:** `libs.providers.dialog_capture` (the
  conveyor-2 phase-2 recorder provider — a distinct APP singleton).
- **Example:** `make_async_container(TopicTurnsProvider(), context={Redis: redis})`.

### libs.providers.observer_proposals
`libs/providers/observer_proposals.py`
**Card scope:** paths `libs/providers/observer_proposals.py` · verified `5323a4de`
- **Use when:** the DI wiring for the f7 proposal fate repo —
  `ObserverProposalsProvider` provides ONE APP-scope repo instance served via
  `AnyOf[ObserverProposalsRepo, ProposalRaiseSide, ProposalPressSide,
  ProposalStateReader, ProposalSweepSide]` (f8b T10 — DI §14 narrow slices;
  every key resolves to the same object), with `brain_version_at_boot(
  REPO_ROOT)` computed ONCE at boot (Clarify 7). Manually listed in
  `get_libs_providers()` (DI §6 — libs providers are NOT auto-discovered).
- **Extension points:** none — one `@provide` with `yield`.
- **NOT for / do not merge with:** `libs.providers.dialog_capture` (the
  capture recorder — a distinct APP singleton over the same Pool).
- **Example:** `make_async_container(ObserverProposalsProvider(),
  context={asyncpg.Pool: pool})`.

### libs.providers.delivered_refs
`libs/providers/delivered_refs.py`
**Card scope:** paths `libs/providers/delivered_refs.py` · verified `5323a4de`
- **Use when:** the DI wiring for the deliveries-map repo —
  `DeliveredRefsProvider` provides the APP-scope `DeliveredRefsRepo` over the
  shared Pool. Manually listed in `get_libs_providers()` (DI §6).
- **Extension points:** none — one `@provide` with `yield`.
- **NOT for / do not merge with:** `libs.providers.observer_proposals` (the
  fate repo — a distinct APP singleton over the same Pool).
- **Example:** resolved via `get_libs_providers()`; consumers inject
  `DeliveredRefsRepo`.

### libs.files.pdf_preview
`libs/files/pdf_preview.py`
**Card scope:** paths `libs/files/pdf_preview.py` · verified `HEAD`
- **Use when:** a PDF must be SHOWN as a picture — `first_page_jpeg(data)` renders
  page 1 at 2× and returns JPEG bytes, `None` when the file cannot be drawn
  (encrypted, corrupt, empty). Owner's rule 2026-07-30: a PASSPORT on a card is
  always a FACE, whatever it arrived as; analyses inside a topic stay whatever
  they arrived as. Two consumers today: the save-time passport normalize
  (`mcp_producer_tools._reupload_document_as_photo` — the RENDERING becomes the
  stored photo id, so every later surface gets a face for free) and the display
  arm (`libs.telegram.file_send.send_as_photo_or_document`, for ids stored
  before this shipped).
- **Extension points:** `is_pdf(mime)` is the ONE place the mime string is
  spelled. Render scale / JPEG quality / the Telegram side-sum cap are module
  constants — a second page or a multi-page contact sheet would be a new
  function here, never a flag on this one.
- **NOT for / do not merge with:** vision READING of a document
  (`libs.llm.engine.document_reader` — that extracts facts, this draws pixels);
  the archive copy (the original PDF stays in GCS untouched — this is a preview,
  never a replacement).
- **Example** (a PDF passport at save): `data = first_page_jpeg(raw) or raw` →
  `upload_bytes_as_photo(...)`.

### libs.files.markers
`libs/files/markers.py`
**Card scope:** paths `libs/files/markers.py` · verified `5323a4de`
- **Use when:** a captured BARE file (a clinic member dropped an uncaptioned
  photo/document/video into a doctor topic) must become ONE brain-facing INPUT
  line — `file_marker_line(record_id, category)` renders `[file f{id}]
  {category}`; a capture failure (no id) degrades to `[file] unclassified`.
  `FILE_MARKER_PREFIX` (`[file`) is the token the doctor brain keys on to
  recognise a bare file (pinned in the brain contract test). The file's
  files-row id in the marker is how `read_case_file` deep-reads it later
  (`captured_file_id`).
- **Extension points:** none — one pure formatter + one prefix constant. New
  captured-file surfaces (e.g. f8c lab non-analysis fork) reuse the SAME marker.
- **NOT for / do not merge with:** `libs.flows.delivered_refs.reply_ref_suffix`
  (the reply→file INPUT suffix — a DIFFERENT line shape); the file capture body
  (`libs.files.capture` — this is only the display marker).
- **Example** (doctor bare-file branch): `file_marker_line(rid,
  FileCategory.ANALYSIS_FORM)` → `"[file f77] analysis_form"`.

### libs.files.bare_capture
`libs/files/bare_capture.py`
**Card scope:** paths `libs/files/bare_capture.py` · verified `710e9a54`
- **Use when:** a BARE (or captioned) file dropped into an observed topic must
  become ONE glance marker line — `capture_and_submit_bare_file(bot, capture,
  conductor, BareFileJob(...), source=...)` downloads → total-capture + AWAITED
  classify → submits the `file_marker_line` to the per-topic conductor. A capture
  failure degrades to `[file] unclassified` + an error-topic page (the thread
  stays observed). Two surfaces consume it: the doctor operator topic and the lab
  General thread (PLACE rule 2).
- **Extension points:** `on_captured(record_id, category)` fires BEFORE the submit
  (the lab General path uses it to stash `pending_files`); `caption` on the job is
  appended after one space; `captured_event` / `failed_event` keep each surface's
  own log analytics keys (`doctor_bare_file_*` vs `lab_general_file_*`).
- **NOT for / do not merge with:** the girl-topic ANALYSIS intake
  (`LabIntakeService.intake_file` — different durability substrate: journal row +
  slotting authority, not a bare glance); `libs.files.markers` (only the display
  line); `libs.files.capture` (the capture body this wraps).
- **Example** (doctor `_capture_bare_file`): delegates verbatim with
  `source=FileSource.DOCTOR` + the doctor log-event names.

### libs.files.link_tokens
`libs/files/link_tokens.py`
**Card scope:** paths `libs/files/link_tokens.py` · verified `cd1779d2e`
- **Use when:** a surface must show a Telegram file as a LINK rather than
  re-send the bytes. `LinkTokenService.create(target, conversation_key=…)` mints
  a 128-bit urlsafe token in Redis; `resolve(token)` gives back the
  `{file_id, kind}`; `kill_conversation(key)` kills every token of one
  conversation at once — what the thread's READ button does (fix-2 §4.8). The
  HTTP half is `libs/api/routes/files.py`.
- **Extension points:** `SAFETY_TTL_SECONDS` is the back-stop for a thread
  nobody reads, NOT the primary lifetime — the conversation's read is. A new
  link KIND is a `LinkTarget.kind` string plus a media-type row in the route.
- **NOT for / do not merge with:** `libs.files.repo` / `libs.files.capture`
  (the permanent capture record of a file — this is an ephemeral bearer
  pointer AT one, and it dies); `libs.telegram.dm_files` /
  `libs.telegram.media_albums` (they SEND the bytes; this avoids sending them).
- **Never log the token value** — it is the whole credential (§4.8, pinned by
  a test that greps the captured logs).
- **Example** (thread renderer): `token = await links.create(LinkTarget(
  file_id=fid, kind="photo"), conversation_key=key)` →
  `<a href="{domain}/files/{token}">the file word-link</a>`.

### libs.providers.link_tokens
`libs/providers/link_tokens.py`
**Card scope:** paths `libs/providers/link_tokens.py` · verified `cd1779d2e`
- **Use when:** the DI wiring for `LinkTokenService` — APP scope over the shared
  Redis. Manually listed in `get_libs_providers()` (DI §6 — `libs/providers/` is
  never auto-discovered, and a missing line resolves nowhere).
- **Extension points:** none — one `@provide`.
- **NOT for / do not merge with:** `libs.providers.files` (the permanent file
  repo's wiring).
- **Example:** resolved via `get_libs_providers()`; consumers inject
  `LinkTokenService`.

### libs.api.routes.files
`libs/api/routes/files.py`
**Card scope:** paths `libs/api/routes/files.py` · verified `773fe62be`
- **Use when:** the HTTP half of a thread word-link — `GET /files/{token}`
  resolves the token (`libs.files.link_tokens`), fetches the file from Telegram
  and streams it back with `Cache-Control: no-store, private` (fix-2 §4.8).
  Thin by contract (fastapi-patterns): resolve · fetch · stream, no business
  logic. Included once in `main.py`.
- **Extension points:** `_MEDIA_TYPES` (one row per link kind). The fetch is a
  TWO-branch dispatch on `settings.lab.bot_api_base_url` — the SAME field the
  infra provider reads to decide `is_local`: set → `getFile` returns an
  absolute on-disk path, served by `FileResponse` with no size cap; empty →
  cloud download into memory, capped at 20 MB by Telegram.
- **NOT for / do not merge with:** the webapp routes (`apps/call_bot/api/routes/
  webapp/` — those authenticate a Telegram user; here the TOKEN is the whole
  credential); `libs.telegram.dm_files` (sending bytes into a chat).
- **Failure shapes:** unknown/killed token → 404 (no oracle between them);
  bad file_id → 404; transient Telegram → 502 + `file_link_fetch_failed` at
  ERROR (a manager clicked and got nothing — it must page); 31st request in a
  minute from one host → 429.
- **Example:** `app.include_router(files_router)` in `main.py`.

### libs.templates.thread_speech
`libs/templates/thread_speech.py`
**Card scope:** paths `libs/templates/thread_speech.py` · verified `b16ac2051`
- **Use when:** a surface renders the conversation THREAD and needs one of its
  words — how the manager's own lines are signed, the header role label, the
  registry-less name fallback, or a file word-link's label by kind (fix-2 §4.5).
  All bilingual via `_t` (templates.md §11); it lives in `libs/` because the
  line composers in `libs.telegram.speech` read it.
- **Extension points:** a new file KIND adds its label here and a branch in the
  renderer's `_file_word`.
- **NOT for / do not merge with:** the thread's BUTTON labels, which are
  per-app (`apps/potential/.../templates/thread_templates.py`) — the buttons
  belong to the surface that owns the callback, the words to the composer.
- **Example:** `compose_thread_line(None, body)` signs the line with the
  manager pronoun in her own language.
