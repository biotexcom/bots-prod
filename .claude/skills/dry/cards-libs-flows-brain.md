# dry cards — libs/flows brain-reply zone

The brain-reply pipeline, both halves: the marker grammar a reply is parsed
with and the transport that puts the composed reply on the wire. Split out of
`cards-libs-flows.md` when that shard hit the house line cap.

## Contents
- `libs.flows.brain_markers` — the ONE brain-reply marker grammar (parse + scrub)
- `libs.flows.brain_reply_send` — how a turn's reply reaches the room (text · photo · album)

### libs.flows.brain_markers
`libs/flows/brain_markers.py`
**Card scope:** paths `libs/flows/brain_markers.py` · verified `eb4897d54`
- **Use when:** anything touches the `[[NAME…]]` whole-line markers the brains
  emit — `parse_reply_markers(final_text) -> ParsedReply` is THE entry point
  (body + toast + facts + photo_ids (tuple) + reply_to_id + self_report
  (`[[SELF:…]]`) + is_confirm in one pass —
  `[[REPLY:#id]]` joined at fix-2 F2-12, `split_reply_line` parses the int id;
  the engine validates it against the INPUT's exposed ids via
  `libs.flows.group_confirm.reply_marker_params`), and
  `scrub_marker_fragments(text, log_extra)` is the display-path safety net that
  drops ANY surviving marker line (known or not) before a human sees it;
  `strip_leading_question_icon` — its display-path sibling — drops a leading ❓
  (fix-2 ledger 6: the ❓ era is over; wording alone proved insufficient).
  Split out of `brain_dialog` at fix-1 T3 so the parser and the scrubber share
  ONE grammar (`MARKER_LINE_RE`) and can never drift apart.
- **Extension points:** a NEW marker = a `*_PREFIX` constant + a
  `split_*_line` one-liner over `_split_marker_line`, wired into
  `parse_reply_markers`; `MARKER_LINE_RE` already covers it for scrubbing
  (`[[UPPERCASE` + `:` or `]]`), so the display path needs no edit.
- **NOT for / do not merge with:** ORDER is the contract, not an accident —
  value markers are split FIRST and `[[CONFIRM]]` checked LAST (F2-16/F2-46:
  three live confirms were lost to the old CONFIRM-first order); never
  "simplify" the sequence. Not a Markdown/HTML converter
  (`libs.telegram.markdown_html`), not the UZ output guard
  (`libs.core.uzbek_latin`) — both run AFTER this on the display path.
- **Example** (from `_turn_task_body`): `parsed = parse_reply_markers(final_text)`
  then `body = scrub_marker_fragments(parsed.body, log_extra)`.

### libs.flows.brain_reply_send
`libs/flows/brain_reply_send.py`
**Card scope:** paths `libs/flows/brain_reply_send.py` · verified `eb4897d54`
- **Use when:** a brain turn's composed reply has to reach the room. One call,
  `send_reply(deps, body, keyboard, photo_ids, reply_parameters=…)`, picks the
  shape by COUNT: 0 ids → text; 1 → a captioned photo carrying the keyboard;
  2+ → albums of ≤10 with the body captioning the LAST item and the keyboard on
  its own trailing message (an album accepts no `reply_markup`). Returns every
  sent message id in order, for the dialog's collapse ledger.
- **Extension points:** `CAPTION_MAX` / `ALBUM_MAX` (Telegram's own ceilings);
  `send_photo` / `send_album` are the two transport halves — each already picks
  the paced `GroupSender` for group traffic and the raw `bot` on a DM, so a new
  media kind adds a sibling rather than a branch at a call site.
  `BrainTurnDeps.photo_source` (a `libs.telegram.file_send.PhotoLookSource`,
  default None) is what lets a DM re-upload an image document as a picture.
- **COMPOSES (reversed at queue №1, 2026-08-06):** `libs.telegram.file_send` —
  `send_photo` used to hardcode `sendPhoto`, which crashed live on a passport
  stored under a DOCUMENT id. It now resolves the kind and dispatches there:
  GROUP through `send_file` on the paced `GroupSender`, DM through
  `send_as_photo_or_document`. The card's old «NOT for» verdict (group-shaped
  dispatcher · DM carries no thread id) is DEAD — `file_send`'s `thread_id` is
  `int | None` now, matching aiogram. The module is no longer in
  `test_file_send_guard`'s allowlist, and it must never grow a raw single-kind
  send again.
- **NOT for / do not merge with:** `libs.flows.brain_dialog` — split OUT of it at
  vision-speed T10; the engine decides WHAT to say, this module only puts it on
  the wire. Do not fold it back.
- **Example** (`brain_dialog._turn_task_body`):
  `msg_ids = await send_reply(deps, body, keyboard, photo_ids, reply_parameters=reply_params)`
