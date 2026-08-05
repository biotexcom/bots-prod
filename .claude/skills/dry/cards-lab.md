# dry cards — apps/lab zone

## Contents
- `apps.lab.features.board.card_ops` — the ONE lab checklist-card post/edit site
- `apps.lab.services.board_service` — pinned passport-card topic anchor
- `apps.lab.features.board.card_dates` — the date a card's header shows
- `apps.lab.models.snapshot::merge_snapshot_for_program` — the ONE panel re-cutter
- `apps.lab.services.slot_matcher` — the ONE perception→slot authority (code slotting)

### apps.lab.features.board.card_ops
`apps/lab/features/board/card_ops.py`
**Card scope:** paths `apps/lab/features/board/card_ops.py` · verified `c60434a7`
- **Use when:** posting or repainting a lab checklist card (board or topic) —
  the ONE card post/edit site; every caption edit in `apps/lab` MUST route here
  (ast-grep rule `use-card-ops-edit-card-caption`).
- **Extension points:** the `bool` RETURN of `edit_card_caption` /
  `edit_card_caption_raw` — `False` = the card is gone (fix-4 F2-62), which the
  caller turns into `lab_card_copy_lost` + a re-post instead of a silent skip;
  `log_event` (per-caller warn event name);
  `edit_card_caption_raw(sender, group_id, message_id, caption, kb)` for
  precomputed caption+keyboard paths — `kb=None` strips the keyboard (tombstone
  path); the single `_CARD_PARSE_MODE = "HTML"` constant.
- **NOT for / do not merge with:** plain operator/verdict/ladder/dialog text —
  those keep a None parse mode at their own sites (frozen by the parse-mode
  boundary drift-lock `tests/apps/lab/features/board/test_card_parse_mode_boundary.py`).
- **Example** (from `send_service._edit_board_card`):
  `await edit_card_caption(self._sender, group_id=group_id, message_id=send.board_message_id, send=send, snapshot=snapshot, place="board", expanded=snapshot.board_expanded, jump_url=jump_url, closed_at=closed_at, manager=manager)`

### apps.lab.services.board_service
`apps/lab/services/board_service.py`
**Card scope:** paths `apps/lab/services/board_service.py` · verified `2bedf626`
- **Use when:** a lab send needs its pinned passport-card anchor posted into a
  personal topic — `post_topic_anchor(send, cfg, thread_id, snapshot, manager,
  *, restored)` is THE reuse surface, called from `open_topic`'s
  create/rebuild (F2-32: the ONLY topic-open path — eager creation at
  `create_send` was retired fix-3). fix-3 §4.16 split the press from the
  anchor: `open_topic` creates + BINDS and returns, and
  `ensure_topic_anchor(send_id)` — idempotent on `snapshot.header_message_id` —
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
**Card scope:** paths `apps/lab/features/board/card_dates.py` · verified fix-3 T11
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
- **Example** (from `open_topic`):
  `await self.post_topic_anchor(send, cfg, thread_id, snapshot, manager, restored=prior)`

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
**Card scope:** paths `apps/lab/services/slot_matcher.py` · verified `9bac8ffb3`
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
  row→`Parameter` coercion, moved here verbatim when `mcp_tools.py` was retired.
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
