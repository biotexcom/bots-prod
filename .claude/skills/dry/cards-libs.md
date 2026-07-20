# dry cards — libs zone

## Contents
- `libs.core.uzbek_latin` — Uzbek-Latin output guard at human-visible seams
- `libs.telegram.group_sender` — the ONE flood-aware forum-group send/edit gateway
- `libs.vision.prompt` — shared JSON-extraction preamble for every vision eye
- `libs.llm.capture.*` — brain-dialog capture stack → `cards-libs-llm.md`
- `libs.providers.dialog_capture` — DI wiring for the dialog recorder
- `libs.providers.topic_turns` — DI wiring for the per-topic queue + conductor
- `libs.telegram.direct_address` — «is the bot being addressed» predicate for group dialogs
- `libs.providers.observer_proposals` — DI wiring for the proposal fate repo
- `libs.flows.*` — observer proposals · deliveries map · topic-turn queue → `cards-libs-flows.md`
- `libs.providers.delivered_refs` — DI wiring for the deliveries-map repo
- `libs.files.markers` — brain-facing glance marker for a captured bare file
- `libs.files.bare_capture` — shared bare-file capture→glance seam (doctor + lab General)
- `libs.telegram.media_albums` — file→album build/partition/post over GroupSender
- `libs.telegram.dm_files` — named-DM composer (locked rule 8; doctor + lab relays)
- `libs.telegram.board_card` — forum-card geometry core (lab + doctor board renders)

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

### libs.telegram.group_sender
`libs/telegram/group_sender.py`
**Card scope:** paths `libs/telegram/group_sender.py` · verified `5323a4de`
- **Use when:** ANY send/edit into a forum group — the ONE flood-aware gateway
  (per-chat FIFO paced at ~20 actions/min, RetryAfter pauses the whole queue,
  no-op edit suppression, same-message edit coalescing). Never call
  `bot.send_*`/`bot.edit_*` directly for group traffic.
- **Extension points:** `send_message/photo/document/video`,
  `send_media_group` (2–10 items — a `Sequence[MediaUnion]`, caption on the
  first item, one paced group action; the CALLER partitions for Telegram
  homogeneity — see `libs.telegram.media_albums`),
  `edit_message_text/caption/reply_markup` (native
  `reply_parameters` quoting on sends), `pin_chat_message`;
  `message_thread_id` accepts the General pseudo-id and translates it to the
  wire-correct `None` (`_general_to_none`, F-2A-1).
- **NOT for / do not merge with:** demote VETOED — owner 2026-07-08: the doctor
  project (conduit) becomes its 2nd consuming project soon, so `libs/` is
  the correct home per PLACE rule 2; the registry's machine ⬇️ candidate line
  for this module is expected and stays report-only — do NOT file a `### dry`
  backlog row for it.
- **Example** (from `card_ops.post_card_photo`):
  `await sender.send_photo(group_id, photo, message_thread_id=thread_id, caption=..., reply_markup=..., parse_mode="HTML")`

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

### libs.telegram.direct_address
`libs/telegram/direct_address.py`
**Card scope:** paths `libs/telegram/direct_address.py` · verified `177b5216`
- **Use when:** a group-dialog handler must decide «is this human line addressed
  to the BOT right now» — reply-to-bot, `@username`, or the bot's first-name
  token (§4.18-A2). Conductor consumers pass the result as `submit(urgent=…)`
  to flush the topic batch immediately instead of waiting out the debounce.
- **Extension points:** none on purpose — one async predicate
  `is_direct_address(msg: Message) -> bool`; a new address form (e.g. a slash
  command) extends THIS function so doctor + lab never drift.
- **NOT for / do not merge with:** DM surfaces (everything is addressed to the
  bot there); `ContentFilterMiddleware` (type gating, not addressing);
  aiogram's `F.reply_to_message` filters (those gate handlers — this feeds a
  batching decision inside an already-matched handler).
- **Example** (both dialog handlers):
  `await conductor.submit(key, line, urgent=await is_direct_address(msg))`.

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
**Card scope:** paths `libs/files/bare_capture.py` · verified `b8415605`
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

### libs.telegram.media_albums
`libs/telegram/media_albums.py`
**Card scope:** paths `libs/telegram/media_albums.py` · verified `5323a4de`
- **Use when:** a set of `(file_id, kind)` files must ride as native albums
  directly under a group message (f8b §4.9 ALWAYS-SHOW-THE-FILE) —
  `post_file_albums(sender, chat_id, thread_id, pairs)` posts them over the
  paced `GroupSender` and returns every posted message id: a single file →
  one kind-dispatched send, each ≥2 chunk → one `send_media_group`. It
  encapsulates Telegram album homogeneity (`partition_for_albums`:
  photos+videos share an album, documents go in their own; chunked at ≤10) and
  the 3-way `input_media_for(kind, file_id, caption)` (`FilePair` kinds are
  the `FileKind` Literal from `libs.models.enums` — post-work type fix; moved out of
  `relay_executor._input_media` — one home). Videos ride natively (closes the
  documents-only preview gap).
- **Extension points:** `input_media_for` / `partition_for_albums` are pure and
  reusable on their own; a caption on the first item is the caller's job.
- **NOT for / do not merge with:** `libs.telegram.dm_files.send_named_dm` (DM
  caption/text-first rules differ — recorded wrong-abstraction tripwire); the
  fate-row album BOOKKEEPING (`observer_proposals.record_album_msg_ids` /
  `album_ids_for_topic` — this module only POSTS, the repo tracks the ids).

### libs.telegram.dm_files
`libs/telegram/dm_files.py`
**Card scope:** paths `libs/telegram/dm_files.py` · verified `59aa1096`
- **Use when:** a `text` + `(file_id, kind)` files must go out as a NAMED DM
  (plain `bot.*`, NOT the 20/min group budget) — `send_named_dm(bot, chat_id,
  text, files)` applies locked rule 8 and returns the posted message ids: no
  files → one text message; text + 1 file → one captioned send; text + N
  same-kind → one album (caption on the first item); oversize caption or mixed
  kinds → the text message first, then bare files. Two surfaces share it: the
  doctor manager-relay (`RelayExecutor._compose_dm` is now a thin wrapper) and
  the lab General manager relay (f8c Task 12).
- **Extension points:** none — one composer + a private `_send_one` kind
  dispatch. Reuses `libs.telegram.media_albums.input_media_for` for the album
  arm.
- **NOT for / do not merge with:** group posts (`libs.telegram.group_sender` /
  `media_albums` — GROUP caption/album rules differ, the wrong-abstraction
  tripwire; this is a MOVE out of the executor, not a merge).
- **Example** (propose-relay / evidence-album seam): `album_ids = await
  post_file_albums(sender, chat_id, thread_id, [(fid, kind), ...])`.

### libs.telegram.board_card
`libs/telegram/board_card.py`
**Card scope:** paths `libs/telegram/board_card.py` · verified `248a0d9a`
- **Use when:** building a forum group's CARD geometry — the pieces the lab and
  doctor board renders share byte-identically: `SUPERGROUP_OFFSET` / `TITLE_MAX`,
  `jump_link(group_id, thread_id)` (the private-supergroup deep link),
  `short_name(full)` (surname + initials), `compose_topic_title(glyph, name,
  manager)` (title compose + 128-clamp), `topic_jump_button(label, *, jump_url,
  callback_data)` (🟢 URL / 🔵 callback flip), `card_button_rows(toggle, topic, *,
  place)` (`[toggle]` in a topic, `[toggle, topic]` on a board), and the two
  program maps `PROGRAM_TOPIC_ICON` / `PROGRAM_EMOJI` (str-keyed — a `StrEnum`
  member hashes equal, so the lab's enum lookup resolves against them).
- **Extension points:** none — pure geometry. Each surface passes its own glyph
  (status vs verdict), label, and callback; the maps are read totally by the lab
  and with an unknown→🩺 fallback by the doctor.
- **NOT for / do not merge with:** the per-surface FLAVOR — `force_uz`/`force_ru`,
  status/verdict glyphs, `base_caption`/`board_caption` (HTML-escape), the lab's
  arrival/no-show button rows. The potential-pipeline manager cards are the
  rule-of-three THIRD surface but were NOT migrated (different card model —
  revisit if a 4th appears).
- **Example** (doctor `_topic_btn`): `topic_jump_button(topic_lbl,
  jump_url=jump_url, callback_data=DoctorCardCb(...).pack())`.
