# dry cards — libs/flows confirm zone

The ✅ affordance, both halves: the GROUP keyboard/poster and the press
acknowledgment every surface owes. Split out of `cards-libs-flows.md` when
that shard hit the house line cap.

## Contents
- `libs.flows.group_confirm` — the group single-confirm keyboard, poster and lift/restore
- `libs.flows.press_toast` — the ONE ✅-press acknowledgment (answer exactly once)

### libs.flows.group_confirm
`libs/flows/group_confirm.py`
**Card scope:** paths `libs/flows/group_confirm.py` · verified `eb4897d54`
- **Use when:** a GROUP surface raises a confirm the humans must press (F2-53).
  `group_confirm_keyboard()` is the ONE blue confirm button (no edit, no cancel),
  reading `FlowPrompts.group_confirm_label()`, which gained the ✅ prefix in
  fix-2 (ledger 7) so every surface's confirm looks the same;
  `post_group_confirm(bot, sender, chat_id, thread_id, body_md=…, files=…,
  keyboard=…, reply_parameters=…)` posts it in the owner's live-probed shapes —
  0 files → one text message; 1 file → file + body as caption + button in ONE
  message; 2+ files → albums with the body under the LAST item and the button as
  its OWN trailing message (Telegram accepts no reply_markup on an album). It
  returns every posted id and the keyboard carrier is ALWAYS the LAST one — the
  fate row's `set_msg_id` anchors on it.
  `lift_pending_confirm_keyboards` / `restore_pending_confirm_keyboards` are the
  §4 pair a batch runner drives around a re-judged turn: lift before the turn,
  restore only on POSTED/SILENT (a FAILED turn leaves them lifted for the retry);
  both touch ONLY `KEYBOARD_KINDS` rows (`observer_proposals` — decision kinds +
  RELAY_OUT; a CLARIFY question is buttonless and must never gain a confirm,
  post-work fix 2026-07-25);
  `run_turn_with_confirm_lift(proposals, sender, chat_id, thread_id, log_extra=,
  run=)` bundles that whole protocol — BOTH group runners (doctor + lab) wrap
  their `run_topic_turn` call in it, so the §4 contract has one home.
  Two pure engine helpers live here too (they are F2-53/F2-12 machinery, and
  `brain_dialog` sits at its cap): `reply_marker_params(reply_to_id, targets,
  log_extra, default_reply_to=…)` picks the reply anchor — a valid `[[REPLY:#id]]`
  (validated against the ids the INPUT exposed, F2-12) wins; an invalid one
  warns and falls back; no marker → the surface's `default_reply_to` (queue №9:
  anchoring is mechanics, the marker is an override); neither → None — and
  `resolve_confirm_files(resolver, facts, log_extra)`
  runs the seam's file resolver, degrading to a text-only confirm on failure.
- **Extension points:** the poster's shape dispatch (`_send_one_file` covers the
  photo/video/document 3-way) and the keyboard builder. A NEW group affordance
  belongs here, never inlined into `brain_dialog` (that file sits at its
  1000-line cap — the reason this module exists).
- **NOT for / do not merge with:** DM confirms (`libs.flows.text_input_llm`) —
  both worlds now show ✅/◀ only and take typed text at any moment (fix-5 F2-37
  T6+T6b), but they remain SEPARATE posters: this one composes body+files+button
  as one GROUP screen, that one is a DM reply;
  `libs.telegram.media_albums.post_file_albums` (posts files with NO body/button
  — this composes body+files+button as ONE screen); `libs.telegram.dm_files`
  (DM caption rules differ).
- **Example** (engine confirm branch): `msg_ids = await post_group_confirm(
  deps.bot, deps.group_sender, chat_id, thread_id, body_md=body,
  files=confirm_files, keyboard=group_confirm_keyboard())`.

### libs.flows.press_toast
`libs/flows/press_toast.py`
**Card scope:** paths `libs/flows/press_toast.py` · verified `eb4897d54`
- **Use when:** ANY surface handles a ✅ confirm press. `flash_press_toast(cb,
  callback_answer, data)` reads the brain's pre-composed `confirm_toast`, falls
  back to `FlowPrompts.brain_doing()`, answers ONCE, disables the deferred
  middleware answer. The OUTCOME lands a model-turn later, past Telegram's answer
  window — this toast is the only acknowledgment the presser sees (fix-2 ledger
  7). Extracted at the THIRD consumer across THREE projects (potential DM ·
  doctor group · lab group), so §2 PLACE rule 2 puts it in `libs/`.
  Its primitive `answer_once(cb, callback_answer, text)` is the same duty for a
  REFUSAL, which carries its own words (no-access, outdated, no recipient).
- **Extension points:** none by design — four lines, one invariant; different
  words go through `data["confirm_toast"]`, never a fork. **Caller's half:** the
  handler MUST carry `@flags.callback_answer(pre=False)` + a `callback_answer:
  CallbackAnswer` parameter — under the global `CallbackAnswerMiddleware(pre=True)`
  the query is answered (NO text) BEFORE the handler, so the toast becomes a
  second answer and never reaches the screen (exactly how the lab press stayed
  silent until fix-2).
- **NOT for / do not merge with:** refusal toasts (no-access, outdated, no
  recipient) — own text, answered at the refusal site, sharing only `disable()`.
- **Guard:** `tooling/dry/ast-grep/rules/use-flash-press-toast.yml` — a
  hand-rolled `data.get("confirm_toast")` read outside this module is an error.
