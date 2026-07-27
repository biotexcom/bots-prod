# dry cards — libs/flows zone

## Contents
- `libs.flows.topic_turns` — per-topic Redis line queue + debounce/FIFO conductor
- `libs.flows.observer_proposals` — observer proposal fate persistence + STATE lines
- `libs.flows.observer_protocols` — narrow DI §14 slices of the fate repo
- `libs.flows.delivered_refs` — deliveries map: (chat, message) → what the bot delivered
- `libs.flows.brain_markers` — the ONE brain-reply marker grammar (parse + scrub)
- `libs.flows.group_confirm` — the group single-confirm keyboard, poster and lift/restore

### libs.flows.topic_turns
`libs/flows/topic_turns.py`
**Card scope:** paths `libs/flows/topic_turns.py` · verified `284724ad`
- **Use when:** ANY group surface where MANY writers drive ONE brain dialog and
  their lines must be batched (debounce) + FIFO-ordered + restart-safe. Push each
  human line as a `TopicLine` via `conductor.submit(key, line, urgent=…)` (f7:
  a line may carry additive `file_id`/`file_kind` — captioned media; old queued
  lines still load, add-with-default); register ONE `TopicBatchRunner` per
  `Surface` with `register_runner`. The conductor debounces a burst into one
  runner call (`QUIET_WINDOW_S`/`MAX_BATCH_WAIT_S`/`MAX_BATCH_LINES`),
  serializes per topic, and re-runs uncommitted batches on restart via
  `flush_pending_on_startup`. The runner returns a `TurnOutcome`
  (`POSTED`/`SILENT`/`REBUILD`/`DROPPED`/`FAILED`); the self-documenting
  `TurnOutcome.commits_batch` decides the trim — `REBUILD` (newer lines landed)
  and `FAILED` (f8a §4.5 engine error, retry pending) KEEP the lines queued,
  every other outcome trims them (peek-then-commit — a crash never loses a human
  line).
- **Extension points:** `register_runner(surface, runner)` per surface;
  `run_exclusive(key, coro_factory)` spawns a supervised task that AWAITS the
  topic lock (f7 press path — never a try-acquire): an in-flight turn finishes
  first, then the press executes — a racing line neither blocks nor voids the
  press (the old `submit_exclusive`/`try_begin_exclusive`/`SYNTHETIC_CONFIRM_PRESS`
  trio died with it, f7 T4); `BatchInfo.force_post` caps the rebuild loop.
  Timers/locks/workers are process-local BY DESIGN (D2) — single process is
  architecture-LOCKED (`main.md`). f8a failure surface: a `FAILED` turn arms an
  escalating retry in the conductor and records the `observer:last_turn_done`
  heartbeat on success; `working_hours_elapsed(since, now)` (09:00–21:00 Tashkent,
  `WORKING_DAY`) is the watchman's staleness clock — a night stall does not age
  until the working day resumes.
- **NOT for / do not merge with:** `apps.lab.features.board.intake_batch` — a
  per-SEND *file-pack* UX collector with DB-journal durability and per-consumer
  anchor branching. Recorded wrong-abstraction verdict (design §2): different
  durability substrate (DB vs Redis LIST), different unit (send vs topic),
  per-consumer branching. Do NOT unify.
- **Example** (doctor dialog `setup`):
  `conductor.register_runner(Surface.DOCTOR_OPERATOR, build_doctor_batch_runner(container))`
### libs.flows.observer_proposals
`libs/flows/observer_proposals.py`
**Card scope:** paths `libs/flows/observer_proposals.py` · verified `56935109`
- **Use when:** a group brain surface raises a PROPOSAL (decision / clarify /
  relay) and its fate must persist for analytics + the brain-improvement loop —
  `ObserverProposalsRepo` (insert-before-post `insert_raise`, first-terminal-wins
  `set_fate`, `mark_superseded`, relay sent/answered stamps, `bump_wrong_role`,
  pending/open/recent readers, sweep `expire_pending_for_topic`); plus the pure
  STATE composer `build_observer_state_lines` (the three English-labelled brain
  lines — labels are pinned interface tokens),
  `brain_version_at_boot` (git sha of `ai/`, fallback `unknown`), and
  `resolve_pending_row` (the ✅ PRESS-side row resolve — fix-2 F2-53 §5 retired
  ✏️/◀ in groups: FSM stash first, the
  topic's latest pending row as the fallback, None on a stale keyboard) — the
  doctor and lab dialog handlers each had a byte-identical private copy of this
  until the simplification pass unified them here (post-f7). f8a press protocol:
  `DesignatedPresser` (+ `PresserCriterion`) is the who-may-press snapshot stamped
  at raise (duty doctor for decisions, author for a `qa` relay — `PressClass`);
  `pending_by_msg_id` resolves the pressed row under the topic lock;
  `build_strip_keyboard_cb` strips a superseded proposal's keyboard;
  `write_confirmed_fate` is the shared CONFIRMED/EDITED_CONFIRMED write
  (post-work dedup — doctor fate, lab commit and RelayExecutor all ride it);
  `record_relay_event_id` makes the RelayExecutor resume idempotent;
  `FateHookSeams` bundles the hook's injectable side-effects. Owner revision
  2026-07-18: the press-error stash (`set_press_error`/`last_press_error`) is
  RETIRED — press failures page the error topic. fix-2 (F2-53 §8): group
  screens are NEVER deleted — a passed ✅ STRIPS the pressed keyboard (the
  handlers' job); the old delete-at-press world is gone. f8b typed
  boundary: `RelayOutPayload` / `DecisionPayload` / `ClarifyPayload` (frozen
  Pydantic, `extra="allow"` for jsonb evolution) + `parse_payload(kind, dict)`
  — an unknown recipient/shape is a LOUD `ValidationError`, never a silent
  route; `TriggerSpan` (frozen dataclass, `dump()`/`parse()`) replaces the
  2-key span dict; `insert_raise` takes the typed payload + span,
  `ProposalRow.payload` stays the raw jsonb dict (consumers parse). f8c row 29:
  `recipient` gains `"doctor"`, and the reply-fate hook builds a lab RELAY_OUT's
  `RelayOutPayload` at RAISE time — glance files read via the optional
  `FateHookSeams.pending_files` async reader (lab-only; None elsewhere). fix-2
  (F2-53 §3): evidence files ride IN the confirm itself
  (`libs.flows.group_confirm.post_group_confirm`) — the under-proposal album
  world (`post_evidence_album` seam, `record_album_msg_ids`,
  `album_ids_for_topic`, `collect_dialog_screen_ids`) is RETIRED;
  `write_confirmed_fate` still strips a LEGACY row's `album_msg_ids` before the
  edit compare (C8 — old rows carry the key, `_without_album_ids`). fix-2
  (F2-06): `_classify_reply` maps the `[[FACTS:]]` kind → (kind, confidence) —
  `donor_answer` joins the enum; a PRESENT-but-unrecognized kind files
  CLARIFY/unsure, an ABSENT kind stays confident VERDICT (legacy lenient
  default). f9: `PRE_ENTRY` joins
  the kind enum, `_PAYLOAD_MODEL_BY_KIND` (→ `DecisionPayload`) and
  `_DECISION_HOOK_KINDS` (duty doctor presses it) — purely additive.
- **Extension points:** new fate/kind = new `ProposalFate`/`ObserverProposalKind`
  member (no db enum) — a kind whose posted message carries the confirm button
  ALSO joins `KEYBOARD_KINDS` (inclusion-list; lift/restore + the press gates
  filter on it — an unknown kind fails SAFE, buttonless); the analytics
  derivatives stay SQL QUERIES — never new
  code; `build_reply_fate_hook` is the runners' shared `on_reply_posted` impl
  (`FateHookSeams`-parameterised).
- **NOT for / do not merge with:** `libs.llm.capture.*` (conversations, not
  proposals — capture records what was SAID, this records what was PROPOSED and
  what became of it); `libs.flows.preconfirm` (manager-side DM confirm flow).
  The repo RAISES; callers own the degrade policy (capture.repo pattern).
- **Example:** `pid = await repo.insert_raise(contact_id=…, surface="doctor_1st",
  chat_id=…, thread_id=…, kind=ObserverProposalKind.RELAY_OUT,
  confidence=ProposalConfidence.CONFIDENT, summary=…, payload=…,
  trigger_span=…, model=…)`.
### libs.flows.delivered_refs
`libs/flows/delivered_refs.py`
**Card scope:** paths `libs/flows/delivered_refs.py` · verified `59aa1096`
- **Use when:** a bot delivery (file / person-message) into a group topic or a
  manager DM must be findable LATER by its (chat_id, message_id) — the f8b
  deliveries map (`call_bot.delivered_refs`, mig conduit/010, design §4.8).
  `DeliveredRefsRepo`: UPSERT `record` (rebuilds re-write), batched `get_many`
  (`= ANY`, one round-trip), `recent_manager_senders` (the f8c asking-manager
  resolve — distinct newest-first `manager_msg` senders per thread),
  `latest_with_origin` (the f8c R4 back-route — newest `manager_msg` whose ref
  carries an `origin` = a doctor question delivered here; `ref ? 'origin'`, two
  thread-WHERE variants). The `manager_msg` ref gains an optional `origin`
  `{pid, contact_id, case_id, duty, doctor_group_id}` (jsonb-additive). Pure
  helpers: `reply_ref_suffix(ref)` renders the INPUT-line suffix
  `(reply to: file {no} — {label})` for kind FILE, None otherwise;
  `reply_line_suffix(reply_to_message_id, reply_quote, resolved)` is the ONE
  reply-suffix rule both group surfaces share (resolved FILE ref → file
  reference, else the raw `«quote»`, else None — doctor `compose_batch` + lab
  `_compose_prompt` both call it). Delivery
  call sites NEVER call `repo.record` raw — they ride the degrading wrapper
  `record_delivered_ref(...)` (C15: narrow asyncpg catch →
  `delivered_ref_record_failed` at ERROR — pages, post-work finding; a lost
  row only costs the raw-quote fallback, never the delivery). READ twin
  `resolve_delivered_refs(repo, chat_id, message_ids)` degrades the same way
  (`delivered_ref_resolve_failed` ERROR → `{}`) so a DB blip never stalls a
  topic turn — both group runners resolve replies through it.
- **Extension points:** new delivered kind = `DeliveredKind` member + a ref-key
  contract line in the `DeliveredRef` docstring (jsonb-additive, database.md
  §20); `lab_answer` is reserved — its first writer is f8c General relays.
- **NOT for / do not merge with:** `libs.flows.observer_proposals` (what was
  PROPOSED and its fate — this maps what was DELIVERED); the FSM
  `dialog_msg_ids` (screen-cleanup tracking, ephemeral). General thread rows
  store `thread_id=NULL`.
- **Example:** `await record_delivered_ref(repo, chat_id=cfg.tg_group_id,
  message_id=mid, thread_id=case.topic_thread_id, kind=DeliveredKind.FILE,
  ref={"file_no": 1, "file_id": fid, "case_id": case_id}, case_id=case_id)`.

### libs.flows.observer_protocols
`libs/flows/observer_protocols.py`
**Card scope:** paths `libs/flows/observer_protocols.py` · verified `56935109`
- **Use when:** a consumer needs to inject ONLY the slice of the fate repo it
  uses (DI §14) — `ProposalRaiseSide` (insert/set_msg_id/mark_superseded/
  pending_of_kind — the fate hook, propose_relay, runners; the album
  bookkeeping members RETIRED at fix-2 F2-53 §3),
  `ProposalPressSide` (get/latest_pending/pending_by_msg_id/set_fate/
  bump_wrong_role/chain_first_payload/relay stamps — press handlers +
  RelayExecutor), `ProposalStateReader` (pending_for_topic/open_relays/
  recent_confirmed_relays — the STATE composers), `ProposalSweepSide`
  (expire_pending_for_topic — the cron sweeps). The provider yields them via
  `AnyOf` so all keys resolve to the ONE `ObserverProposalsRepo`. Re-exported
  from `observer_proposals` for a stable import path (split out only to keep
  that file under the size cap).
- **Extension points:** a new repo method joins the slice its consumers use; the
  structural-conformance test asserts the repo satisfies every slice.
- **NOT for / do not merge with:** `ObserverProposalsRepo` (the concrete impl —
  these are its typed surfaces); a consumer that genuinely spans slices injects
  the concrete repo.
- **Example** (a press handler): `proposals: FromDishka[ProposalPressSide]`.

### libs.flows.brain_markers
`libs/flows/brain_markers.py`
**Card scope:** paths `libs/flows/brain_markers.py` · verified `8bc0ad34`
- **Use when:** anything touches the `[[NAME…]]` whole-line markers the brains
  emit — `parse_reply_markers(final_text) -> ParsedReply` is THE entry point
  (body + toast + facts + photo_id + reply_to_id + is_confirm in one pass —
  `[[REPLY:#id]]` joined at fix-2 F2-12, `split_reply_line` parses the int id;
  the engine validates it against the INPUT's exposed ids via
  `libs.flows.group_confirm.reply_marker_params`), and
  `scrub_marker_fragments(text, log_extra)` is the display-path safety net that
  drops ANY surviving marker line (known or not) before a human sees it.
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

### libs.flows.group_confirm
`libs/flows/group_confirm.py`
**Card scope:** paths `libs/flows/group_confirm.py` · verified `26befaa4`
- **Use when:** a GROUP surface raises a confirm the humans must press (F2-53).
  `group_confirm_keyboard()` is the ONE blue confirm button (no edit, no cancel);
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
  log_extra)` validates a `[[REPLY:#id]]` against the ids the INPUT exposed
  (foreign → None + WARN) and `resolve_confirm_files(resolver, facts, log_extra)`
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
