# dry cards — apps/lab zone

## Contents
- `apps.lab.features.board.card_ops` — the ONE lab checklist-card post/edit site
- `apps.lab.features.board.card_sync` — the ONE seam that repaints EVERY card copy
- `apps.lab.features.board.rich_card` — the checklist card's BODY, as a rich message
- `apps.lab.services.board_service` — pinned passport-card topic anchor
- `apps.lab.features.board.card_dates` — the date a card's header shows
- `apps.lab.models.snapshot::merge_snapshot_for_program` — the ONE panel re-cutter
- `apps.lab.services.slot_matcher` — the ONE perception→slot authority (code slotting)
- `apps.lab.repositories.lab_rooms_repo` — where one send lives in EACH room

### apps.lab.features.board.card_ops
`apps/lab/features/board/card_ops.py`
**Card scope:** paths `apps/lab/features/board/card_ops.py` · verified `773e009eb`
- **Use when:** posting or repainting a lab checklist card (board or topic) —
  the ONE card post/edit site; every caption edit in `apps/lab` MUST route here
  (ast-grep rule `use-card-ops-edit-card-caption`).
- **Extension points:** the `bool` RETURN of `edit_card_caption` /
  `edit_card_rich_raw` (`edit_card_caption_raw` until queue №10 — there is no
  caption left to edit) — `False` = the card is gone (fix-4 F2-62), which the
  caller turns into `lab_card_copy_lost` + a re-post instead of a silent skip;
  `log_event` (per-caller warn event name);
  `edit_card_rich_raw(sender, group_id, message_id, rich_message, kb)` for
  precomputed tree+keyboard paths — `kb=None` strips the keyboard (tombstone
  path); `card_url=` (T32) for the topic copy's link back to the board copy.
- **NOT for / do not merge with:** plain operator/verdict/ladder/dialog text —
  those keep a None parse mode at their own sites (frozen by the parse-mode
  boundary drift-lock `tests/apps/lab/features/board/test_card_parse_mode_boundary.py`).
- **Do NOT call it directly to REPAINT** (queue №7, T7): a repaint touches EVERY
  copy of the card, so it goes through `apps.lab.features.board.card_sync`.
  Direct `card_ops` calls are for CREATING a copy, or for a deliberately
  single-copy write (a toggle on the pressed message, the cancel tombstone) —
  and each of those is recorded in `tests/apps/lab/test_card_edit_seam_drift.py`'s
  shrink-only allowlist with its reason.
- **Example** (from `card_sync.sync_card_copies`, the every-copy seam):
  `await edit_card_caption(deps.sender, group_id=room.group_id, message_id=room.board_message_id, send=send, snapshot=snapshot, place="board", jump_url=jump_url_for(room.group_id, send), manager=manager, dates=dates, log_event="lab_card_sync_failed")`
  (`expanded` went with queue №10 — the card is a rich message and the CLIENT
  expands a group; `card_url=` is the topic copy's 🗂 link back to the board
  copy, T32.)

### apps.lab.features.board.card_sync
`apps/lab/features/board/card_sync.py`
**Card scope:** paths `apps/lab/features/board/card_sync.py` · verified `660494010`
- **Use when:** ANY change to a girl has to show up on her card — one call,
  `sync_card_copies(deps, send_id=…, group_id=…, snapshot=…)`, repaints EVERY
  copy (pinned topic + board) from one snapshot, each through `card_ops`, each
  with its own keyboard, re-posts any copy that has gone missing (F2-62), and
  degrades per ROOM on a Telegram transient — one room's blip never blocks
  the next room's repaint.
  The owner's rule it enforces: «the manager must never press anything to see
  the truth» (queue §7, live 2026-08-05).
- **Extension points:** `CardSyncDeps(sender, repo, files=None, bot=None)` — the
  bundle exists because the two callers live in DIFFERENT Dishka scopes
  (`LabIntakeService` APP, `SendService` REQUEST), so neither may hold the other;
  omit `files`/`bot` and a recreate posts the stored id instead of re-uploading
  the photo. `rooms`/`registry` (T31) turn the pair into N pairs — one per room
  of the lab — and their absence keeps the single pre-rooms pair. Each room is
  painted BOARD copy first, then TOPIC (T32): the topic card's 🗂 link carries
  the board card's message id, so a re-posted board copy is rewritten into the
  topic side in the same pass.
- **NOT for / do not merge with:** `card_ops` itself (that is the write
  primitive, this is the both-copies POLICY over it); `board_service.post_topic_anchor`
  (creating the topic copy, not repainting it).
- **Guard:** `tests/apps/lab/features/board/test_card_sync.py` (both copies, the
  expand-state split, per-copy recreate, degrade-never-raise) +
  `tests/apps/lab/test_card_edit_seam_drift.py` (nothing repaints outside it).

### apps.lab.features.board.rich_card
`apps/lab/features/board/rich_card.py`
**Card scope:** paths `apps/lab/features/board/rich_card.py` · verified `773e009eb`
- **Use when:** something needs the checklist card's BODY —
  `build_rich_card(send, snapshot, *, manager, dates=…, photo_file_id=…,
  language=…)` returns the
  `InputRichMessage` both copies are painted from (passport photo FIRST, header,
  the 8-cell bar with a BOLD counter, the dated state line, the manager, then
  three COLLAPSED `InputRichBlockDetails` whose rows are NATIVE checkboxes). The
  layout is the one the owner accepted on live probes 4497–4506; it is CODE, not
  a judgement call.
- **Extension points:** the three zone seams it calls — `intake_render.
  header_line` · `card_state_zone` · `checklist_groups` — are where wording
  changes belong, so the body and any other renderer of the same zones can never
  drift apart. `group_titles()` exposes the three details titles for a caller
  that needs to match them.
- **NOT for / do not merge with:** `render.card_keyboard` (the buttons beside
  this body — a separate argument to the same send); `card_ops` (the write
  primitive that puts this tree on the wire); `intake_render` itself (the zones,
  not the tree). A caption builder is NOT what you want: `card_caption` and its
  1024-unit budget died with queue №10.
- **Trap:** `is_open=False` is INPUT-ONLY — Telegram accepts it and never echoes
  it back (proven live at T10), which is why every repaint re-sends the whole
  tree instead of us storing a collapse preference.
- **Guard:** `tests/apps/lab/features/board/test_rich_card.py` (block order, the
  bold counter, collapsed groups, an omitted empty group, checkbox state).

### apps.lab.services.board_service
`apps/lab/services/board_service.py`
**Card scope:** paths `apps/lab/services/board_service.py` · verified `660494010`
- **Use when:** a lab send needs its pinned passport-card anchor posted into a
  personal topic — `post_topic_anchor(send, room, thread_id, snapshot, manager,
  *, restored, card_url=None, primary=True)` is THE reuse surface, called from
  `open_topic`'s
  create/rebuild (F2-32: the ONLY topic-open path — eager creation at
  `create_send` was retired fix-3). fix-3 §4.16 split the press from the
  anchor: `open_topic` creates + BINDS and returns, and
  `ensure_topic_anchor(send_id)` — which loops the lab's rooms and is
  idempotent per (send, room) on `room_send_surfaces.header_message_id` (T32) —
  is the surface the background task AND the watchman sweep both call. A method
  never gets its own
  card key — it is documented here, inside its module's card. f7: `deliver`
  is the second reuse surface — a named UZ message into the girl's lab topic
  (doctor relays ride it; `lab_id` optional, resolved from `send_id` when the
  caller knows only the round's send; `reply_to_message_id` natively quotes
  the p-anchor, dropped when the rebuilt topic lost it). f8b row 16: every
  delivered message/file also lands its `delivered_refs` row via the
  degrading `record_delivered_ref` (writer 3 — the lab deliver seam).
- **Extension points:** `restored=` flag switches the restored-header variant;
  the anchor is persisted as the topic header (repo side) so callers never
  hand-manage message ids.
- **NOT for / do not merge with:** —

### apps.lab.features.board.card_dates
`apps/lab/features/board/card_dates.py`
**Card scope:** paths `apps/lab/features/board/card_dates.py` · verified `eb4897d54`
- **Use when:** anything renders a lab checklist card and needs the date its
  header shows — `card_dates_for(repo, send)` is THE resolver (fix-3 §4.10):
  it decides which `lab_events` row a given status needs, converts to the
  operator's Tashkent day, and hands back a frozen `CardDates(closed_at,
  came_on)` that rides through `card_ops` into `card_caption`.
- **Extension points:** a new status arm belongs INSIDE `card_dates_for`, never
  at a call site — five render sites share it.
- **NOT for / do not merge with:** the COLLECTED day, which the snapshot
  already stamps (`LabSnapshot.collected_at`) — a second source for one fact
  could only ever disagree with it.
- **Example** (from `card_sync.py`, one of the five render sites):
  `dates = await card_dates_for(deps.repo, send)`

### apps.lab.models.snapshot::merge_snapshot_for_program
`apps/lab/models/snapshot.py`
**Card scope:** paths `apps/lab/models/snapshot.py` · verified `0551bb0f3`
- **Use when:** a panel must be re-cut for a DIFFERENT program while keeping what
  survives. TWO callers, two meanings, one function: `send_service`'s
  `rebuild_send_program` (she switched program mid-flight — fix-3 §4.14) and, since
  primary-and-transition §4.6, `create_send(carry_from_send_id=…)`, where it is the
  CARRY-FORWARD constructor that seeds a top-up round from the previous round's
  final snapshot so she is asked only for the diff.
- **Extension points:** it is PURE (`snap → snap`), which is why the §4.4 belt can
  run the fill-check and the re-cut inside one `apply_to_snapshot` transaction.
  Keep it pure — `lab_repo.apply_to_snapshot`'s contract depends on it.
- **NOT for / do not merge with:** it does NOT reset a round's bookkeeping. A slot
  the new panel does not ask for DROPS (a filled `cbc_esr` vanishes on a re-cut to
  donor), so carry-forward credit is bounded by the panel INTERSECTION, not by what
  she gave. The carry caller resets collected marks / header id / board state /
  trail itself — never fold that into the merge.
- **Example** (from `send_service.create_send`):
  `snapshot = merge_snapshot_for_program(previous, program).model_copy(update={"trail": [], "collected": False, ...})`

### apps.lab.services.slot_matcher
`apps/lab/services/slot_matcher.py`
**Card scope:** paths `apps/lab/services/slot_matcher.py` · verified `eb4897d54`
- **Use when:** a file's READING must become a slot decision — `match_perception(
  facts, snapshot, file_kind)` is THE perception→slot authority (lab-one §4.12),
  returning either a `SlottingInput` for the unchanged `apply_slotting` rulebook
  or an `Escalation` a human sentence answers. It is what replaced the paid
  intake operator: a clean file now costs ZERO Claude turns.
- **Extension points:** `EscalationReason` (the four exception classes the ONE
  conversational operator answers) · `MAX_TOKEN_EDITS` / `MIN_MATCHED_TOKENS`
  (the name band — tighten, never loosen: the corpus gate measured 0 false
  accepts over 3532 real-name pairings at these values) · `DOB_FIELD` (the ONE
  spelling of the printed-birthdate field; a rename must also move in
  `libs/vision/prompt.py`, which
  `tests/apps/lab/services/test_dob_field_sync.py` enforces) ·
  `_second_signature` (the DOB gate + the ARRIVED-sibling belt, both keyword-only
  and defaulted: `passport_dob` / `arrived_sibling_names` /
  `disarm_sibling_belt` — a SECOND signature beside the name band, never a
  re-tune of it) · `PanelItem.aliases` (`panels.py`) is where a new printed
  spelling belongs, NOT a new rule here · `parameter_from_row` is the shared
  row→`Parameter` coercion, moved here verbatim when `mcp_tools.py` was retired ·
  two more PUBLIC doors: `slots_for_words(words, snapshot)` maps a manager's
  spoken words ("this is the anketa") through the SAME alias vocabulary + panel labels
  (the `place_file` hand), and `merge_decision(decisions, new)` appends a later
  block's values into an already-claimed cell (owner 2026-08-09 fix 1: one file
  printing one analysis as several blocks lands in ONE cell; the brain-mapping
  arm merges through the same door).
- **NOT for / do not merge with:** `apps/lab/services/slotting.py`. The two are
  deliberately separate authorities: this module decides WHICH slots a reading
  claims, `apply_slotting` decides whether the claim is allowed (freshness,
  dedup, the ultrasound gate, the foreign-duplicate guard). Folding them would put a
  perception concern inside the rulebook that must stay pure and mutation-tested.
  Also NOT a place for I/O — it takes no clock, no repo, no logger.
- **Example** (from `LabIntakeService._match_and_record`):
  `verdict = match_perception(facts, snapshot, ctx.file_kind,
  passport_dob=passport_dob, arrived_sibling_names=siblings,
  disarm_sibling_belt=disarm_sibling_belt)`

### apps.lab.repositories.lab_rooms_repo
`apps/lab/repositories/lab_rooms_repo.py`
**Card scope:** paths `apps/lab/repositories/lab_rooms_repo.py` · verified `773e009eb`
- **Use when:** anything needs a send's card/topic ids. A lab holds a PAIR of
  rooms, so a send has surfaces in each: `surfaces_for(send_id)` is what the
  repaint seam enumerates, `surface_in(send_id, room_id)` is the single-room
  read, `send_id_for_thread(room_id, thread_id)` resolves an update arriving in
  a girl's topic. `upsert_surface` writes only the ids it is GIVEN — a None
  leaves the stored value — so a crash between «card posted» and «topic opened»
  loses neither.
- **Extension points:** a new per-room surface id is a column here plus a keyword
  on `upsert_surface`; nothing else changes, because every reader goes through
  `SendSurface`. `transfer_surfaces(old, new)` is the reschedule's ONE move (C7)
  and is atomic on purpose: two sends pointing at one message id, even briefly,
  is how a repaint hits the wrong card.
- **NOT for / do not merge with:** `lab_sends.board_message_id` /
  `.topic_thread_id`, which this REPLACES — they are backwards-read only, with no
  writer after the cutover, and a later migration drops them (`database.md` §19);
  `libs.rooms.repo`, which owns the rooms themselves rather than what a send put
  in them.
- **Example:** the repaint seam reads `surfaces_for(send_id)` and edits every row
  it returns — that is what makes «repaint all copies» mean four copies, not two.
