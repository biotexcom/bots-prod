# dry cards — libs.telegram zone

## Contents
- `libs.telegram.group_sender` — the ONE flood-aware forum-group send/edit gateway
- `libs.telegram.direct_address` — «is the bot being addressed» predicate for group dialogs
- `libs.telegram.file_send` — the ONE type-aware single-file send (kind→method + photo look)
- `libs.telegram.media_albums` — file→album build/partition/post over GroupSender
- `libs.telegram.dm_files` — named-DM composer (locked rule 8; doctor + lab relays)
- `libs.telegram.board_card` — forum-card geometry core (lab + doctor board renders)
- `libs.telegram.transient_retry` — session-level retry for idempotent Telegram calls
- `libs.telegram.download` — the ONE `bot.download` retry home (bytes / to-path)
- `libs.telegram.speech` — the ONE relayed-human-speech format (icon + bold name + words)

### libs.telegram.group_sender
`libs/telegram/group_sender.py`
**Card scope:** paths `libs/telegram/group_sender.py` · verified `eb4897d54`
- **Use when:** ANY send/edit into a forum group — the ONE flood-aware gateway
  (per-chat FIFO paced at ~20 actions/min, RetryAfter pauses the whole queue,
  no-op edit suppression, same-message edit coalescing). Never call
  `bot.send_*`/`bot.edit_*` directly for group traffic.
- **Extension points:** `send_message/photo/document/video`,
  `send_rich_message` (Bot API 10.2 block trees — the lab checklist card, queue
  №10; the tree carries its own formatting, so this send takes NO `parse_mode`),
  all file sends take `InputFile | str` (fix-4 T11: an `FSInputFile` upload
  carries a display filename — the only way to NAME a delivered file, since a
  `file_id` cannot be renamed),
  `send_media_group` (2–10 items — a `Sequence[MediaUnion]`, caption on the
  LAST item (F2-55 — it renders under the whole pack), one paced group action;
  the CALLER partitions for Telegram homogeneity — see
  `libs.telegram.media_albums`),
  `edit_message_text/caption/reply_markup` (`edit_message_text` also takes
  `rich_message` — 10.2 grew the EXISTING method rather than adding one — and
  its no-op dedup hashes the tree; native
  `reply_parameters` quoting on EVERY send — fix-2 F2-12 extended it to
  `send_document`/`send_video`/`send_media_group`, and the two file sends also
  take `reply_markup` so a single-file confirm carries its button, F2-53),
  `pin_chat_message`;
  `set_message_reaction` (T36 — a reaction is a paced group action like any
  other, so the mirror never puts one on the wire itself; an EMPTY sequence IS
  the removal, which is how Telegram reports one);
  `message_thread_id` accepts the General pseudo-id and translates it to the
  wire-correct `None` (`_general_to_none`, F-2A-1).
- **NOT for / do not merge with:** demote VETOED — owner 2026-07-08: the doctor
  project (conduit) becomes its 2nd consuming project soon, so `libs/` is
  the correct home per PLACE rule 2; the registry's machine ⬇️ candidate line
  for this module is expected and stays report-only — do NOT file a `### dry`
  backlog row for it.
- **Example** (from `card_ops.post_card_photo`):
  `await sender.send_photo(group_id, photo, message_thread_id=thread_id, caption=..., reply_markup=..., parse_mode="HTML")`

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

### libs.telegram.file_send
`libs/telegram/file_send.py`
**Card scope:** paths `libs/telegram/file_send.py` · verified `773e009eb`
- **Use when:** posting ONE stored/relayed file into a group OR a DM (queue №1
  2026-08-06 widened `thread_id` to `int | None`, matching aiogram, so the
  brain's DM replies dispatch here too) — `send_file(api,
  chat_id, file_id, kind, thread_id=…, opts=SendOpts(...))` is the 3-way
  kind→method dispatch (photo→sendPhoto · video→sendVideo · document→
  sendDocument) over a `FileSendApi`-shaped transport (`GroupSender` or raw
  `Bot`). `resolve_kind(file_id, stored_kind=…, mime=…)` answers WHICH method an
  id may ride (stored truth → mime family → id prefix → document). A CARD that
  wants a picture uses `send_as_photo_or_document(...)`: a photo id goes
  straight out, an image behind a document id is re-uploaded from `fetch_bytes`,
  and anything else degrades to a document post with the SAME `SendOpts`
  (caption + keyboard). `upload_bytes_as_photo(bot, chat_id, data)` mints a photo
  file_id from raw bytes and deletes its own carrier message.
- **Extension points:** `SendOpts` (frozen: caption / parse_mode / reply_markup /
  reply_parameters) is the decoration value both arms post with — a new Telegram
  field is added there, not as another parameter. `FileSendApi` is the narrow
  transport port; a new transport satisfies it structurally. `PhotoLookSource`
  is the mime+bytes port the photo-look arm reads — defined HERE, with its
  consumer, so `libs` never imports `apps` to type it.
- **NOT for / do not merge with:** `libs.telegram.media_albums.input_media_for`
  (that table dispatches InputMedia CLASSES for an ALBUM — one concept each);
  `libs.telegram.dm_files` (DM caption/album rules differ — the recorded
  wrong-abstraction tripwire); fresh-upload sites that already hold
  `BufferedInputFile`/`FSInputFile` bytes and know their kind.
- **Guard:** `tests/libs/telegram/test_file_send_guard.py` walks every
  `apps/**`+`libs/**` module and reds a hardcoded single-kind send of a stored
  file id outside its (libs-only) allowlist — the 2026-07-30 «can't use file of
  type Document as Photo» board crash cannot come back by copy-paste.
- **Example** (lab board card): `await post_card_photo(sender, …,
  photo_source=self._photo_source)` → `send_as_photo_or_document`.

### libs.telegram.media_albums
`libs/telegram/media_albums.py`
**Card scope:** paths `libs/telegram/media_albums.py` · verified `2d55b100`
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
  reusable on their own; a caption on the LAST item is the caller's job (F2-55 —
  first-item captions render MID-pack, proven by the owner's live probe).
- **NOT for / do not merge with:** `libs.telegram.dm_files.send_named_dm` (DM
  caption/text-first rules differ — recorded wrong-abstraction tripwire); the
  fate-row album BOOKKEEPING (`observer_proposals.record_album_msg_ids` /
  `album_ids_for_topic` — this module only POSTS, the repo tracks the ids).

### libs.telegram.dm_files
`libs/telegram/dm_files.py`
**Card scope:** paths `libs/telegram/dm_files.py` · verified `2d55b100`
- **Use when:** a `text` + `(file_id, kind)` files must go out as a NAMED DM
  (plain `bot.*`, NOT the 20/min group budget) — `send_named_dm(bot, chat_id,
  text, files)` applies locked rule 8 and returns the message ids (0 files → text;
  1 file → captioned; N same-kind → album CAPTIONED ON THE LAST ITEM (F2-55
  revision — it renders under the pack); oversize/mixed → text then bare files).
  Two surfaces share it: the doctor manager-relay (`RelayExecutor._compose_dm` is
  now a thin wrapper) and the lab General manager relay (f8c Task 12).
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
**Card scope:** paths `libs/telegram/board_card.py` · verified `eb4897d54`
- **Use when:** building a forum group's CARD geometry — the pieces the lab and
  doctor board renders share byte-identically: `SUPERGROUP_OFFSET` / `TITLE_MAX`,
  `jump_link(group_id, thread_id)` (the private-supergroup deep link),
  `short_name(full)` (surname + initials), `compose_topic_title(glyph, name,
  manager)` (title compose + 128-clamp), `topic_jump_button(label, *, jump_url,
  callback_data=None)` (🟢 URL / 🔵 callback flip; `callback_data` OPTIONAL since
  T30 — the lab's topic always exists so its button is always the green URL;
  BOTH absent raises), `card_button_rows(toggle, topic, *,
  place)` (`[toggle]` in a topic, `[toggle, topic]` on a board — DOCTOR-only
  since queue №10: the lab's rich-message card has no toggle), the two
  program maps `PROGRAM_TOPIC_ICON` / `PROGRAM_EMOJI` (str-keyed — a `StrEnum`
  member hashes equal, so the lab's enum lookup resolves against them), and
  (F2-60) `bold_card_header(name, date_str)` (the bold `<b>{name} {date}</b>`
  header line, HTML-escaped) + `compose_card_body(*, header, status, blocks)`
  (header/blank/status/blank-separated-blocks layout, collapsed = header+status).
- **Extension points:** `bold_card_header` / `compose_card_body` — the F2-60
  shared card-layout pair. BOTH surfaces are wired now: lab at fix-3
  (`intake_render.card_caption`), doctor at fix-4
  (`apps/doctor/features/board/render.py::board_caption`, which passes the
  program emoji INSIDE the header name and a required `status` argument).
  Everything else is pure geometry with no extension point: each
  surface passes its own glyph (status vs verdict), label, and callback; the
  maps are read totally by the lab and with an unknown→🩺 fallback by the doctor.
- **NOT for / do not merge with:** the per-surface FLAVOR — `force_uz`/`force_ru`,
  status/verdict glyphs, `base_caption`/`board_caption` (HTML-escape), the lab's
  arrival/no-show rows. Potential-pipeline cards are the 3rd surface but were NOT
  migrated (different model — revisit if a 4th appears).
- **Example** (doctor `_topic_btn`): `topic_jump_button(topic_lbl,
  jump_url=jump_url, callback_data=DoctorCardCb(...).pack())`.

### libs.telegram.transient_retry
`libs/telegram/transient_retry.py`
**Card scope:** paths `libs/telegram/transient_retry.py` · verified `2d55b100`
- **Use when:** never call it — it is a SESSION middleware registered once on the
  bot built by `libs.providers.infra` (fix-1 F2-38), so every idempotent Telegram
  call in the repo already retries a stale connection or a 5xx a couple of times
  (3 tries, 0.5→2s backoff, 10s ceiling). Read the card before adding ANY new
  hand-rolled retry around a `bot.*` call — that layer already exists.
- **Extension points:** `RETRYABLE_API_METHODS` — the frozenset of idempotent
  `__api_method__` wire names. A new idempotent method (a new edit/delete/read
  shape) joins the set; `_is_transient` is the retry predicate.
- **NOT for / do not merge with:** SEND-class methods — deliberately absent, since
  a retried send after an ambiguous network death can duplicate a confirm screen
  (their story is the idempotent-posting resume, `architecture.md`).
  `TelegramRetryAfter` (429) belongs to `libs.telegram.group_sender`'s queue ALONE
  and `TelegramEntityTooLarge` (413) is a hard failure despite subclassing the
  network error. Lab intake's `_download_with_retries` overlap is benign — keep it.
- **Example** (the only wiring, `InfraProvider.bot`):
  `bot.session.middleware(TelegramTransientRetryMiddleware())`

### libs.telegram.download
`libs/telegram/download.py`
**Card scope:** paths `libs/telegram/download.py` · verified `eb4897d54`
- **Use when:** you need a Telegram file's CONTENT — raw bytes
  (`download_file_bytes(bot, file_id)`) or streamed to disk
  (`download_file_to_path(bot, file_id, dest)`). `bot.get_file` rides the session
  retry middleware but `bot.download` does NOT (it streams, it is not an
  `__api_method__` call), which is why every download site used to hand-roll the
  same stamina wrap. Three sites collapsed here at vision-speed T7; the producer
  dialog's video capture was born on it.
- **Extension points:** `DOWNLOAD_RETRY_ATTEMPTS` / `DOWNLOAD_RETRY_TIMEOUT_S` —
  the shared values, imported by the lab intake for its own wrap. The helper
  RAISES; each call site keeps its own degrade policy (the lab lets the poller
  re-due, the card sources return None and post a document instead).
- **NOT for / do not merge with:** `apps/lab/services/lab_intake_service._download`
  — it branches on the local Bot API server, where a video comes back as an
  absolute ON-DISK PATH rather than bytes. Absorbing it would put a per-consumer
  branch inside the shared helper; it keeps its own body and reuses only the
  CONSTANTS. Do not "finish" that extraction — it breaks video intake.
- **Example** (`PassportPhotoSource.fetch_bytes`):
  `return await download_file_bytes(self._bot, file_id)` inside the call site's
  own `except _FETCH_DEGRADE` → `None`.

### libs.telegram.speech
`libs/telegram/speech.py`
**Card scope:** paths `libs/telegram/speech.py` · verified `eb4897d54`
- **Use when:** the bot re-posts a HUMAN's words anywhere — a doctor's line
  relayed to a manager DM or a lab topic, a manager's question relayed into a
  doctor topic, a lab answer relayed to a manager (F2-45). One call,
  `compose_relayed_speech(role, name, text)`, returns the whole body: role ICON +
  bold real name + blank line + the words. The NAME is a DB value → plain escape;
  the WORDS are brain-composed at every call site, so they ride
  `md_to_telegram_html(text, quote=False)` (fix-2 ledger 10 — escaping alone let
  `**bold**` reach the manager as literal asterisks). `quote=False` on both halves:
  a text node needs only `< > &`, and Uzbek is apostrophe-heavy. The SEND must
  pass `parse_mode="HTML"`. The fix-2 §4.5 conversation-thread pair lives here
  too: `compose_thread_header(display_name, role_label)` (the 💬 bold-name
  header with the role label) and `compose_thread_line(author, body_html)`
  (a dash line signed with the you-pronoun for the manager, the name for
  everyone else; `body_html` arrives ALREADY converted — never
  double-escape it).
- **Extension points:** `SPEAKER_ICONS` — the `SpeakerRole`→emoji map, pinned
  forever by the owner (2026-07-22) and complete by test. A new speaker role adds
  its member in `libs.models.enums.SpeakerRole` AND its icon here; nothing else.
- **NOT for / do not merge with:** the brain speaking in its OWN voice to the
  same person (`send_llm_text` composes that — this composes a THIRD party's words
  under a speaker header; both now share the one converter); the `[HH:MM #id] Name (role)`
  prompt prefix the brains READ (`apps.doctor.services.speakers.speaker_prefix` —
  machine-facing, no icons); card / list / inbox renders of stored speech
  (`inbox_items` — they render what was SAID, they do not compose a speaker
  line; the fix-5 sweep confirmed the split holds); `libs.telegram.dm_files` (that names the FILE
  sender, a different rule).
- **Example** (lab `_general_relay_body`): `compose_relayed_speech(
  SpeakerRole.LAB_OPERATOR, cfg.name, text_ru)` → `🔬 <b>{lab name}</b>\n\n{words}`.
