# conveyor-1-fix-2a — plan (voice + board polish)

Zero-context TDD plan for the fix-2a slice. READ the design FIRST:
`docs/development/plans/2026-07-08-conveyor-1-fix-2a-design.md` (the full spec; §4.1–§4.16).
Hand-off: `docs/development/handoff/conveyor-1-fix-2a.md`. Commit prefix for this phase:
`lab-fix2a` (round-1 was `lab-fix2` — keep history unambiguous).

## Context briefing

**Architecture.** Modular monolith, layered via Dishka, single uvicorn worker (`.claude/rules/main.md`
— process-local state is safe). The lab surface (`apps/lab/**`) drives a Telegram forum supergroup:
a permanent board topic holds one **card per girl** (`LabSend`), and each girl gets a personal
forum topic on demand. ALL group sends/edits go through ONE paced gateway
`libs/telegram/group_sender.py::GroupSender` (20 actions/min shared budget). Topic lifecycle
(create/rebuild/delete/sweep) is the generic `libs/topics/topic_service.py::TopicService`. The DB
(`lab_sends` + `lab_events` snapshot) is the source of truth; Telegram is a disposable rendering.
Renders are hard-UZ (`force_uz()`). Global bot `parse_mode` is **HTML**
(`libs/providers/infra.py`); the lab card currently overrides it to `parse_mode=None` at every send.

**This phase.** 13 render/brain/UX items on top of shipped round-1. **No new package/service, NO
migration.** Two structural refactors underpin the items and are done FIRST (Tasks T1, T10a):
merge three duplicated card-edit blocks into one helper, and rewrite the orphaned `bootstrap_board`.

**Read these BEFORE coding (in this order):**
1. Design doc §4.1–§4.16 + §5 Grill (7 risks → tests) + this plan's Clarify log.
2. `libs/telegram/group_sender.py` (the gateway — every card op routes here) +
   `libs/telegram/markdown_html.py` (`md_to_telegram_html` — escape+bold; injection-safe).
3. `.claude/rules/handlers.md` §13 (background render) §18 (edit-only) · `middleware.md` §6
   (content-filter) · `logging.md` (100% behavioural capture, drift-locked) · `error-handling.md`
   (matrix; no silent failure) · `timezone.md` (business clock).
4. `telegram-features` skill → `references/forum-topics.md` (General topic semantics) BEFORE items
   13/15. `mock-telegram-server` skill BEFORE the mock-parity task (T9).

**Global constraints (exact values).** Caption budget = 1024 UTF-16 units, code uses
`CAPTION_BUDGET = 1024 - 50 = 974` (`intake_render.py`). Topic title ≤ 128 chars (`TITLE_MAX`).
callback_data ≤ 64 UTF-8 bytes. Group budget 18/min (GroupSender `MAX_ACTIONS_PER_MINUTE`). Trainee
UI < 500ms (design mandate; f&f for heavy work). **General topic `message_thread_id = 1`** (fixed,
always present — verified `telegram-features/references/forum-topics.md:37`).

**Skill audit trail (dev-plan §2).**
- `telegram-features` — READ (forum-topics.md): General = `message_thread_id=1`;
  `editGeneralForumTopic(chat_id, name)` rename-only; `editForumTopic` empty-string icon strips it
  (omit to keep); topic error strings (`THREAD_NOT_FOUND`/`TOPIC_CLOSED`). Grounds items 6/10/13/15.
- `mock-telegram-server` — READ: mock covers create/edit/close/reopen/delete ForumTopic +
  hideGeneral + pin; does NOT cover `editGeneralForumTopic`. Grounds T9 mock-parity.
- `async-python-patterns` — READ: canonical strong-ref set + `add_done_callback(set.discard)` for
  background tasks; `asyncio.Lock` for shared-state serialization; locks released via `async with`;
  never bare `create_task`. Grounds items 6/12.
- `error-handling.md` / `logging.md` / `testing.md` (project rules, in-context in full — the
  binding authority; `logging.md` states CLAUDE.md carries only a short mirror) — READ: handler
  error matrix, 100% behavioural capture, per-worker DB test model, mock-parity gate, drift-locks.
- `python-idioms` — SKIP as a full re-read: no new idiom surface beyond what the touched code
  already uses (StrEnum/Literal/frozen dataclass already in place); TYPING choices named per-task.
- `python-layered-architecture` / `python-design-patterns` — SKIP: no new layer/abstraction; every
  change lands in an existing module or a thin same-layer helper (`card_ops.py` is pure render-layer
  functions, no new class/hierarchy).
- `postgres-patterns` / `redis-patterns` / `fastapi-patterns` / `db-audit` — SKIP: NO migration, no
  new SQL, no new Redis key (item 15 retires keys backwards-compatibly), no API route.
- `test-quality` — SKIP: changes are thin render/handler/template, not complex business logic (the
  skill's own "when NOT" excludes thin CRUD/handlers/templates).

**External-API verification ledger (dev-plan §3) — PROVEN, not recalled.**
| Dep | Fact | Source |
|---|---|---|
| aiogram | 3.29.1, api 10.1 | `uv run python -c "import aiogram"` this session |
| `Bot.edit_general_forum_topic(chat_id, name)` | EXISTS on installed Bot | `hasattr` probe this session |
| General topic | `message_thread_id = 1`, always present; rename via `editGeneralForumTopic` | `telegram-features/references/forum-topics.md:37,41` |
| `editForumTopic` | omit `icon_custom_emoji_id` to keep; `""` strips it | forum-topics.md:29 (matches `group_sender.py:307` comment) |
| topic error strings | `MESSAGE_THREAD_INVALID`/`THREAD_NOT_FOUND`→retry-without-thread/dead; `TOPIC_CLOSED`→reopen/drop | forum-topics.md:189-194 |
| mock coverage | `editGeneralForumTopic` NOT routed (gap → T9); create/edit/delete/hideGeneral/pin covered | grep `tests/mock_server/server.py` + `methods/forum.py` this session |
| aiogram exception tree | `TelegramBadRequest`(400)/`TelegramNotFound`(404)/`TelegramForbiddenError`(403)/`TelegramRetryAfter`(flood, `.retry_after: int`) all subclass `TelegramAPIError`; `check_response` maps status→exc | **context7** `/websites/aiogram_dev_en` (docs.aiogram.dev/en/latest/dispatcher/errors.html + client/session/base.html) this session — confirms the `_EDIT_ERRORS` suppress set + eager-block catches are the correct CURRENT classes, not memory |

> **context7 error-handling note (refinement).** `TelegramRetryAfter` on the eager `createForumTopic`
> is ABSORBED by `GroupSender`'s worker retry loop (`group_sender.py::_execute` sleeps `retry_after`
> and retries the SAME item) — so it does NOT normally surface into `create_send`. The T6 eager-block
> catch of `TelegramRetryAfter` is therefore DEFENSIVE-only; the real fallback triggers are
> `TelegramBadRequest`/`TelegramForbiddenError` (e.g. bot lost `can_manage_topics`). The plan's
> error handling REUSES the already-shipped, already-correct patterns — no new hand-rolled retry.

**Out of scope.** fix-2b items 7 (Sonnet 5), 8 (vision routing), 9 (duplicate guard) — separate
Design. Identity ladder, vision reading, dispatch mechanics, intake correctness (round-1). Any
deploy (conduit is pre-big-bang). The uncommitted `libs/llm/engine/normalizer_surface.py`
(`MODEL_SONNET`) working-tree edit is fix-2b — LEAVE IT UNTOUCHED.

## Norms & Safeguards

- **Naming self-explanatory** (per user pref): `post_card_photo`, `edit_card_caption`,
  `_post_topic_anchor`, `collected` — say what they are.
- **parse_mode boundary (INVARIANT — the single most dangerous line here).** Exactly TWO classes of
  group text:
  - **CARD renders** (caption = `card_caption` + keyboard = `card_keyboard`) → **HTML**, caption
    routed through the escaping helper. Sites: `create_send` board card, `open_topic`/anchor topic
    card, `_edit_board_card`, `_edit_card` (handlers), `_sync_card` (intake ×2). These all go
    through the T1 helpers → ONE parse_mode.
  - **PLAIN operator/verdict/ladder/dialog text** → stays `parse_mode=None`. Sites:
    `deliver_message` manager text (`board_service.py:92`), `not_arrived_yet` (`handlers.py:217`),
    dialog body (`dialog/handlers.py:215`), intake ladder/queued/edit replies
    (`lab_intake_service.py:696,806,882`). Item 14 does NOT touch these. A drift-lock test (T2)
    asserts card sites are HTML and these plain sites are `parse_mode=None`.
- **HTML escaping** — every embedded free field (pseudonym, note_uz, passport_name) passes through
  `md_to_telegram_html` (escapes first, emits only our tags — unescaped `<`/`&` is an injection/parse
  risk). Never f-string a raw field into an HTML caption.
- **Background tasks** — the existing `_INTAKE_TASKS` strong-ref + `add_done_callback` pattern
  (`handlers.py:48-66`) is REUSED for item-6 deferred anchor and item-12 debounce. NEVER a bare
  `create_task`.
- **Logging** — every changed path keeps its `*_started`/`*_completed` events + `flow_run_id`; new
  decision points log at INFO (behavioural capture). Event NAMES are stable analytics keys — do not
  rename existing ones; add new ones (`lab_topic_eager_created`, `lab_intake_batch_ack`).
- **Error surfacing** — card-edit failures already log `lab_board_edit_failed`/`lab_card_sync_failed`
  at WARNING (benign) and propagate real bugs; the T1 helper preserves this exactly. Eager-create
  failure (item 6) logs + falls back, never fails the send.
- **Idempotency invariants that must NOT break:** `open_topic` topic-exists → touch (no re-post);
  eager-create + a later manual `📂` never double-create (both via `ensure_personal_topic`, Redis
  cached). `cancel_send`/`mark_no_show` topic-delete unchanged.

## Clarify log (all resolved — nothing open)

- **C1. General thread id for the board?** → `message_thread_id=1` (verified). The board card
  `send_photo` and the board header post target thread 1; the guard compares against thread 1 for
  "is this the board". (Replaces `board_topic_id` — see C7.)
- **C2. Does `card_caption` degrade path need HTML too?** → YES. When over budget it emits
  `collected_short` + missing `⬜` lines; those are template strings with no user field, but the
  message is sent HTML, so escaping is a no-op-safe pass and the branch must return HTML-valid text
  (no raw `<`). T2 covers the degrade branch with an HTML assertion.
- **C3. `_utf16_len` over-counts HTML tags → false degrade?** → ACCEPTED (conservative/safe). It
  counts `<b>` chars so it over-estimates length → degrades slightly earlier than needed. Design
  §4.14 accepts this. No change; a test documents worst-case still < budget.
- **C4. Item 5 collapsed — does the board card change?** → NO. Board card is already
  `expanded=False`. Only `open_topic`/anchor (topic card) flips `True`→`False` (design §4.5).
- **C5. Item 6 green = ?** → "topic EXISTS" (honest — thread created before green paint). A
  first-second tap lands in a momentarily-empty real topic (no 404). Owner-locked (hand-off).
- **C6. Item 10 glyph source of "complete"?** → `snapshot.collected` (already computed; in hand at
  every rename site). Glyph = f(status, collected): ⏳ ANNOUNCED · 🔵 ARRIVED&¬collected · 🟢
  ARRIVED&collected · ❌ NO_SHOW/CANCELLED.
- **C7. `board_topic_id` retirement — backwards-read?** → The registry column stays (no migration);
  the board simply posts to thread 1 instead of `cfg.board_topic_id`. The guard
  (`topic_group_guard.py`) + both feature `__init__` compare against thread 1. `board_topic_id`
  remains a readable field (legacy value tolerated) but is no longer the board target. NO schema
  change (design §4.13, `database.md §19`).
- **C8. Item 15 general dialog key after reroute?** → `dialog/handlers.py` keys the general branch
  off "thread is General (id 1) AND not a girl topic". `send_id=None` path in `deliver_message`
  targets thread 1. `general_topic_id`/`lab_general:*`/`set_general_topic_id` retired backwards
  (reader tolerates legacy; no writer). The board (thread 1) now ALSO hosts general Q&A — the guard
  must let general text through while still blocking stray files on the board (see C9).
- **C9. Board topic now hosts general Q&A — does the file-guard break?** → The board guard rejects
  FILES on the board thread (`handlers.py:207`), but general Q&A is TEXT → dialog router. Files on
  thread 1 stay rejected («board holds only bot cards»); text on thread 1 with no live girl topic
  → general dialog. Ordering: board router (files) before dialog router (text) — already the case.
- **C10. Item 11 pool determinism.** → `pool[file_seq % len(pool)]` where `file_seq` is the file's
  arrival index within the send (0-based). Deterministic, no RNG. The intake caller already knows
  the file sequence (T7 threads it via `on_stage`).
- **C11. Item 12 debounce window.** → 1.5s (design §4.12). Album (`media_group_id`) coalesces
  immediately by group id; ungrouped rapid drops coalesce by a 1.5s debounce timer. Single file →
  no batching (behaves as today).

## Task graph (topological; `[P]` = parallel-safe)

- **T1** — Extract card helpers `card_ops.py` (merge 3 edit dups + 2 post sites) — FOUNDATION.
- **T2** — Item 14: `card_caption`→HTML + bold pseudonym; flip card helper to HTML; drift-lock. (needs T1)
- **T3** `[P]` — Item 5: topic card opens collapsed (`expanded=False`). (needs T1)
- **T4** `[P]` — Item 10: `STATUS_GLYPH`→`glyph(status, collected)`; `topic_title` gains `collected`.
- **T5** — Item 6a: extract `_post_topic_anchor` from `open_topic`. (needs T1)
- **T6** — Item 6b: eager topic in `create_send` + ANNOUNCED Mavzu + deferred anchor + failure isolation. (needs T4, T5)
- **T7** `[P]` — Item 11: `ladder_stage` rotating pools by file index.
- **T8** — Item 12: per-send `asyncio.Lock` + album/debounce batch ack in `on_premature_file`. (needs T7)
- **T9** — Item 13 mock-parity: `editGeneralForumTopic` + General model in mock + test + `/mock-sync`.
- **T10** — Item 13: `GroupSender.edit_general_forum_topic` + `GroupApi` + rewrite `bootstrap_board` + wire it in + board→thread 1 + guard/config. (needs T9)
- **T11** — Item 15: reroute general Q&A→thread 1; retire `_ensure_general_topic`; dialog key; producer tool target. (needs T10)
- **T12** `[P]` — Item 16: `_IDLE_HOURS` 24→12 + comment.
- **T13** `[P]` — Brain edits: items 1–4, 15-wording (`dialog-output.md`, `8-producer.md`, `6-pipeline-knowledge.md`).
- **T14** `[P]` — Seed: `others/acceptance/seed_lab.py` clean pseudonym (drop "ACC ").
- **T15** — Knowledge-sync: system spec + manager skill (draft here, finalize @Execute).

Test cmd (single source, `testing.md §1`): `pytest tests/apps/lab/ tests/libs/ tests/mock_server/`
(fast subset ~15s). Cross-cutting → `pytest tests/`.

---

## T1 — Extract shared card helpers (`card_ops.py`) — the DRY merge

**Why.** Three near-identical "edit card caption+keyboard, suppress `_EDIT_ERRORS`, warn" blocks
(`send_service._edit_board_card`, `board/handlers._edit_card`, `intake._edit_caption`) and two
"post passport photo as card" blocks (`create_send`, `open_topic`). Merge → item 5/14 become
single-site. This task is behavior-preserving (parse_mode STAYS None here; T2 flips it).

**Files.**
- NEW `apps/lab/features/board/card_ops.py`:
  ```python
  _EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)

  async def post_card_photo(
      sender: GroupSender, *, group_id: int, thread_id: int, photo: str,
      send: LabSend, snapshot: LabSnapshot, place: Literal["board", "topic"],
      expanded: bool, jump_url: str | None, has_topic: bool = False,
  ) -> Message:
      """Post the passport photo as a checklist card (caption + keyboard).
      The ONE place a card is created — board create + topic create/rebuild."""

  async def edit_card_caption(
      sender: GroupSender, *, group_id: int, message_id: int,
      send: LabSend, snapshot: LabSnapshot, place: Literal["board", "topic"],
      expanded: bool, jump_url: str | None, has_topic: bool = False,
  ) -> None:
      """Edit a live card's caption + keyboard in one call; suppress+warn on
      _EDIT_ERRORS (a disposable card must not turn a committed transition into
      error-topic noise — handlers.md §18)."""
  ```
  Both build `card_caption(send, snapshot, expanded=...)` + `card_keyboard(send, place=..., ...)`
  and call `sender.send_photo` / `sender.edit_message_caption` with `parse_mode=None` (T2 changes to
  the shared card constant). `edit_card_caption` wraps in `try/except _EDIT_ERRORS` →
  `logger.warning("lab_board_edit_failed", ...)`.
- `send_service.py`: `create_send` board post → `post_card_photo(..., place="board", expanded=False,
  jump_url=None)`; `_edit_board_card` body → `edit_card_caption(...)`.
- `board_service.py`: `open_topic` rebuild post → `post_card_photo(..., place="topic",
  expanded=True, jump_url=None)`.
- `board/handlers.py`: `_edit_card` (the toggle editor) → delegate to `edit_card_caption`; keep the
  precomputed-caption entry (toggle_* return tuples) — see NOTE.
- `lab_intake_service.py`: `_sync_card`'s two `_edit_caption` calls → `edit_card_caption(...)`.

**NOTE (toggle path).** `handlers._edit_card` receives a PRECOMPUTED `(caption, kb)` from
`board.toggle_list/toggle_topic_card`. To fully unify, keep a thin `edit_card_caption_raw(sender,
group_id, message_id, caption, kb)` that both the render-from-send helper and the toggle path call
(the send-aware helper computes caption+kb then delegates to `_raw`). This removes the third dup
without forcing the toggle handlers to re-fetch. `_raw` owns the `try/except _EDIT_ERRORS` + warn.

**Interfaces.** Consumes: `GroupSender`, `LabSend`, `LabSnapshot`, `card_caption`, `card_keyboard`.
Produces: two (+one raw) async helpers. No new class. Types: `Literal["board","topic"]` for `place`
(already the codebase idiom); `jump_url: str | None`.

**TDD.**
1. NEW `tests/apps/lab/features/board/test_card_ops.py`. Failing test: `test_edit_card_caption_raw_suppresses_edit_errors` — a `GroupSender` mock whose `edit_message_caption` raises `TelegramNotFound`; assert `edit_card_caption_raw` swallows + logs `lab_board_edit_failed` (caplog), does not raise. Run: `pytest tests/apps/lab/features/board/test_card_ops.py -q` → FAIL (ImportError: module new — exempt red).
2. Impl `card_ops.py`. Re-run → PASS.
3. Failing test: `test_post_card_photo_builds_card` — mock sender.send_photo returns a Message; assert caption == `card_caption(send, snap, expanded=False)` and reply_markup == `card_keyboard(...)`. Run → PASS after impl.
4. Repoint the 5 call sites. Run the existing lab suites (`test_send_service*`, `test_board_service*`, `test_lab_intake*`, `tests/mock_server/tests/test_lab_board_feature.py`) → all GREEN (behavior-preserving). This is the regression gate for the merge.
5. Commit: `git add -A && git commit -m "refactor(lab-fix2a): extract card_ops post/edit helpers (T1)"`.

**DoD.** Grep shows the 3 edit-dups and 2 post-blocks replaced by helper calls; full lab suite green;
`parse_mode` still None everywhere (no behavior change). Example: `create_send` no longer contains
`self._sender.send_photo(... caption=card_caption ...)` inline — it calls `post_card_photo`.

**Risk/rollback.** A mis-threaded `has_topic`/`jump_url` param changes a keyboard. Mitigation: the
existing feature tests assert keyboards; they must stay green. Rollback: revert the commit (pure
refactor, isolated).

---

## T2 — Item 14: card → HTML, bold pseudonym

**Files.**
- `apps/lab/features/board/card_ops.py`: add `_CARD_PARSE_MODE = "HTML"`; both helpers pass it.
- `intake_render.py`: `card_caption` builds an HTML caption. Every embedded free field
  (`send.note_uz`, and — see below — the pseudonym) wrapped via `md_to_telegram_html(...)`; the
  fixed template fragments (`base_caption`/`header_caption` — emoji + `_t` words) are HTML-safe
  literals (no `<`/`&`), so they pass through unescaped. The degrade branch (`collected_short` +
  `⬜` lines) likewise HTML-valid.
- Manager pseudonym on the CARD: today the card caption shows NO manager (`base_caption` = emoji +
  state + date). Add a bold pseudonym line to `card_caption` — resolved via a `manager: str | None`
  param threaded from the callers that already fetch it (`open_topic`, `_sync_card`, `mark_came`).
  For the BOARD card (`create_send`) the pseudonym is `manager_pseudonym(send_id)` — fetch once and
  pass. Render as `md_to_telegram_html(f"**{pseudonym}**")` → `<b>escaped</b>`.
  - **Scope note:** `card_caption` gains `manager: str | None = None`; when None (tests/legacy) no
    manager line (backward-safe). Callers pass the pseudonym they already read.
- Topic TITLE stays plain (`topic_title` unchanged — Telegram titles have no HTML).

**Interfaces.** `card_caption(send, snapshot, *, expanded, manager: str | None = None) -> str` (HTML).
`post_card_photo`/`edit_card_caption` gain `manager: str | None = None` forwarded to `card_caption`.

**TDD.**
1. Failing test `test_card_caption_renders_bold_pseudonym_html` (`tests/apps/lab/features/board/test_intake_render.py`): `card_caption(send, snap, expanded=False, manager="Иван")` contains `<b>Иван</b>`. Probe-proven RED (today `card_caption` has no `manager` param — TypeError). Run → FAIL.
2. Failing test `test_card_caption_escapes_manager_angle` — `manager="a<b>&"` → output contains `a&lt;b&gt;&amp;` and NO raw `<b>` around it (only our tag). RED today.
3. Failing test `test_card_caption_degrade_is_html` — a note long enough to force degrade; assert result has no unescaped `<` and starts with `collected_short`. 
4. Impl. Re-run 1-3 → PASS.
5. NEW drift-lock `tests/apps/lab/features/board/test_card_parse_mode_boundary.py`: source-grep asserts (a) `card_ops.py` uses `parse_mode=_CARD_PARSE_MODE`/`"HTML"` and NOT `parse_mode=None`; (b) the six PLAIN sites (`board_service.py` deliver, `handlers.py` not_arrived, `dialog/handlers.py` body, `lab_intake_service.py:696/806/882`) still pass `parse_mode=None`. This freezes the boundary invariant. Run → PASS after impl.
6. Regression: full lab suite + `tests/mock_server/tests/test_lab_board_feature.py` green (mock validates HTML allowlist — `testing.md §26`).
7. Commit `feat(lab-fix2a): bold manager on card, card→HTML (item 14, T2)`.

**DoD.** A board card caption for a send with a manager renders `<b>Pseudonym</b>` on real HTML; a
pseudonym containing `<`/`&` is escaped; the six plain sites unchanged; drift-lock green. Example:
manager "ACC Иван" (pre-T14 seed) → `<b>ACC Иван</b>`; after T14 seed → `<b>Иван</b>`.

**Risk.** A missed card site renders raw `<b>` or throws "can't parse entities". Mitigation: T1
centralised all card sends into 2 helpers → single flip; the drift-lock catches a regression.
Rollback: revert; card_caption `manager=None` default keeps old callers working.

---

## T3 — Item 5: topic card opens collapsed `[P]`

**Files.** `board_service.py::open_topic` — the rebuild `post_card_photo(...)` `expanded=True` →
`expanded=False`; the pinned card opens collapsed, `[📋]` toggle (unchanged) expands. `_post_topic_anchor`
(T5) inherits `expanded=False`. Board card already `expanded=False` — untouched.

**TDD.**
1. Failing test (`test_board_service.py::test_open_topic_posts_collapsed_card`): assert the posted card caption == `card_caption(send, snap, expanded=False, manager=...)` (i.e. NO `panel_marks` block). Probe RED today (open_topic posts `expanded=True`). Run → FAIL.
2. Change the flag. Run → PASS.
3. Regression: existing `open_topic` tests (they assert expanded today — UPDATE those expectations in the same commit; this is an intended UX change, `testing.md §22` quick-fix).
4. Commit `feat(lab-fix2a): girl-topic card opens collapsed (item 5, T3)`.

**DoD.** After `open_topic`, the pinned card has no `✅/⬜` panel until `[📋]` pressed. Risk: none
(a flag). Rollback: flip back.

---

## T4 — Item 10: title glyph = status + completeness `[P]`

**Files.** `render.py`:
- Replace `STATUS_GLYPH: dict[...]` with `def status_glyph(status: LabSendStatus, *, collected: bool)
  -> str`: ⏳ ANNOUNCED · 🔵 ARRIVED&¬collected · 🟢 ARRIVED&collected · ❌ NO_SHOW/CANCELLED.
  Keep total over status (a new status without a branch raises — mirror the verdict-coverage rule).
- `topic_title(send, *, passport_name, manager, collected: bool)` — new required `collected`; glyph
  from `status_glyph(send.status, collected=collected)`.
- Repoint every `topic_title(...)` call to pass `collected=snapshot.collected` (snapshot in hand):
  `board_service.open_topic:136`, `send_service.mark_came:140`, and the T6 eager-create site.

**TDD.**
1. Failing `test_render.py::test_status_glyph_arrived_incomplete_is_blue` — `status_glyph(ARRIVED, collected=False) == "🔵"`; `..., collected=True) == "🟢"`; `ANNOUNCED → "⏳"`; `NO_SHOW → "❌"`. Probe RED (no such function today). Run → FAIL.
2. Failing `test_topic_title_requires_collected` — `topic_title(send, passport_name="Rahmonova Oygul", manager=None, collected=True)` starts with `🟢`. RED (no `collected` param). Run → FAIL.
3. Impl + repoint callers. Run → PASS.
4. Regression: `mark_came` test asserts the renamed title carries 🔵/🟢 by completeness; `test_render.py` glyph table updated.
5. Commit `feat(lab-fix2a): topic title glyph reads status+completeness (item 10, T4)`.

**DoD.** A girl ARRIVED with an incomplete panel shows 🔵 in the topic title; complete → 🟢;
announced → ⏳. Risk: a missed `topic_title` caller → `TypeError` (required arg) — that is the
BLAST-GREP list (3 sites), all repointed. Rollback: revert.

---

## T5 — Item 6a: extract `_post_topic_anchor` from `open_topic`

**Files.** `board_service.py`: extract the tail of `open_topic` (post pinned card via
`post_card_photo(place="topic", expanded=False)` + `pin_chat_message` + `set_header_message_id` +
`set_topic_thread`) into:
```python
async def _post_topic_anchor(self, send: LabSend, cfg: LabConfig, thread_id: int,
                             *, restored: bool, created_by: int) -> None:
```
`open_topic` keeps: idempotent touch-on-exists head, `ensure_personal_topic`, then calls
`_post_topic_anchor`. Behaviour identical for the manual `📂` path.

**TDD.**
1. Regression-only: existing `open_topic` create + rebuild tests stay GREEN (pure extraction). Add `test_post_topic_anchor_pins_and_persists` asserting `pin_chat_message` + `set_header_message_id` called. Run → PASS after extract.
2. Commit `refactor(lab-fix2a): extract _post_topic_anchor (item 6a, T5)`.

**DoD.** `open_topic` create/rebuild behavior unchanged; the anchor tail is a reusable method.
Risk: none (extraction, guarded by existing tests). Rollback: revert.

---

## T6 — Item 6b: eager topic, instant green `📂`

**Files.**
- `render.py::card_keyboard` ANNOUNCED branch: add `_mavzu_btn(send, jump_url=jump_url)` as a second
  row (today only ARRIVED has it). `_mavzu_btn` already renders the 🟢 URL form when `jump_url` set,
  🔵 callback otherwise — REUSED as-is.
- `send_service.py::create_send`: after the board card + `set_board_message_id`, wrap an eager block:
  1. `thread_id = await self._topics.ensure_personal_topic(group_id=cfg.group_id, key=f"send:{send_id}", name=topic_title(send, passport_name=..., manager=..., collected=False), icon_custom_emoji_id=PROGRAM_TOPIC_ICON[send.program])` (ONE fast `createForumTopic`).
  2. `await self._repo.set_topic_thread(send_id, thread_id, restored=False, created_by=0)`.
  3. Repaint the board card keyboard with the 🟢 jump URL (`refresh_board_keyboard` / a direct
     `edit_message_reply_markup` with `jump_url_for`).
  4. Launch `_post_topic_anchor` as a SUPERVISED f&f task (strong-ref set + done-callback, the
     `_INTAKE_TASKS` pattern — add a module-level `_ANCHOR_TASKS: set[asyncio.Task[None]]` in
     send_service, or reuse a shared helper).
  - **Failure isolation:** wrap the eager block in `try/except (TelegramBadRequest, TelegramForbidden
    Error, TelegramRetryAfter)` → `logger.warning("lab_topic_eager_failed", ...)` and RETURN normally
    (card keeps the lazy 🔵 callback button; first `📂` rebuilds via `open_topic`). The send NEVER
    fails on eager-create.
  - Log `lab_topic_eager_created` at INFO.

**Interfaces.** `create_send` unchanged signature. New event names: `lab_topic_eager_created`,
`lab_topic_eager_failed`. `_ANCHOR_TASKS` strong-ref set + `_log_anchor_task` done-callback.

**TDD.**
1. Failing `test_send_service.py::test_create_send_eager_topic_greens_button` — mock topics.ensure_personal_topic returns 77; assert board card keyboard has a URL button (`_mavzu_btn` green) and `set_topic_thread` called with the eager thread. RED today (create_send makes no topic). Run → FAIL.
2. Failing `test_create_send_eager_failure_falls_back` — `ensure_personal_topic` raises `TelegramBadRequest`; assert `create_send` returns the send_id, logs `lab_topic_eager_failed`, board keyboard has the 🔵 callback Mavzu (no URL). Run → FAIL.
3. Impl. Drain the anchor f&f task in the test (await `asyncio.sleep(0)` / gather the strong-ref set) — the E2E harness `_drain_all_renders` must learn the new task set (`testing.md §21`) → add `_ANCHOR_TASKS` drain.
4. Failing E2E (`tests/mock_server/tests/test_lab_board_feature.py`): eager topic → immediate file drop BEFORE the anchor task completes → intake tolerates missing `header_message_id` (no 404, no crash; card syncs once the anchor lands). This is design §5 risk 3's REQUIRED E2E. Assert no exception + the file's verdict posts. Run → FAIL then PASS.
5. Commit `feat(lab-fix2a): eager topic + instant green Mavzu (item 6, T6)`.

**DoD.** On `create_send` the board card shows a 🟢 URL `📂` immediately; tapping it lands in the
(possibly momentarily-empty) real topic; the passport card fills a beat later; eager-create failure
degrades to 🔵 and never fails the send; a file dropped before the anchor lands does not 404.

**Risk.** (a) anchor f&f not drained in tests → `ServerDisconnectedError` — mitigated by the
`_ANCHOR_TASKS` drain addition. (b) `set_topic_thread(created_by=0, restored=False)` before the
anchor: intake `by_thread` must find the send — it does (thread persisted in step 2). (c) sweep
eats an unopened eager topic after 12h → button self-heals to 🔵 (accepted, design §5 risk 7).
Rollback: revert; create_send returns to lazy-only.

---

## T7 — Item 11: lively progress acks `[P]`

**Files.** `templates.py::ladder_stage` — return a bilingual `_t` string from a per-stage pool,
picked by file index:
```python
@staticmethod
def ladder_stage(stage: Literal["received","waiting","reading","crosscheck"], *, seq: int = 0) -> str:
    pool = _LADDER_POOLS[stage]
    return pool[seq % len(pool)]()
```
with `_LADDER_POOLS: dict[str, tuple[Callable[[], str], ...]]` holding the design §4.11 pools
(each entry an `_t(ru=..., uz=...)` lambda). Stage names are the SHIPPED ladder
(`received/waiting/reading/crosscheck` — hand-off GOTCHA). `_STATUS_LINES` (per-verdict) UNTOUCHED
(verdict-coverage test guards them). Caller: `lab_intake_service._run_operator`'s `on_stage` hook
threads the file's arrival `seq` (from the T8 batch index, or 0 for a single file) into the ladder
render call.

**TDD.**
1. Failing `test_templates.py::test_ladder_stage_rotates_by_seq` — `ladder_stage("reading", seq=0) != ladder_stage("reading", seq=1)` (given pool len ≥ 2) and both start with the reading-family icon (🔎/👀/🧐); `ladder_stage("received", seq=len)` wraps to `seq=0`. Probe RED (today returns bare "📥", no `seq`). Run → FAIL.
2. Failing `test_ladder_stage_uz_branch` — under `_lang_var.set("uz")` the returned string is the UZ half (templates.py rule 11). Run → FAIL.
3. Impl. Re-run → PASS.
4. Thread `seq` from the intake caller (default 0 keeps single-file identical). Regression: existing ladder tests updated to pass `seq=` where they assert text.
5. Commit `feat(lab-fix2a): lively rotating progress acks (item 11, T7)`.

**DoD.** Two files in one send show different (but on-topic) reading-stage text; verdict lines and
board headers byte-identical. Risk: a pool with one entry never rotates (fine). Rollback: revert.

---

## T8 — Item 12: sequential + batch file drops

**Files.** `board/handlers.py::on_premature_file` + a small `board/intake_batch.py` (or inline):
- **Per-send lock:** module-level `_SEND_LOCKS: dict[int, asyncio.Lock]` (process-local — single
  worker, `main.md`). `on_premature_file` acquires `_SEND_LOCKS.setdefault(send_id, asyncio.Lock())`
  via `async with` across the slow read+reply so files land in strict arrival order. Reclaim an idle
  entry when its lock is free and its batch drained (guard with a tiny "in-use" count; delete on
  zero to avoid unbounded growth).
- **Batch detection + ONE ack:** a burst = same `media_group_id` (album) OR a ≤1.5s debounce window
  for ungrouped drops per send. Buffer the burst's file messages; post ONE ack
  `BoardTemplates.batch_ack(n)` («📥 Принимаю файлы (N)…»); then process in arrival order (each
  file's verdict still posts per file, T7 `seq` = its batch index). A single file → no ack change
  (behaves as today). The debounce timer is a SUPERVISED f&f task (strong-ref set +
  `add_done_callback`, async-python-patterns) — never a bare `create_task`.
- New template `BoardTemplates.batch_ack(n)` — `_t(ru=f"📥 Принимаю файлы ({n}), обрабатываю по
  очереди…", uz=...)`.

**Interfaces.** `_SEND_LOCKS: dict[int, asyncio.Lock]`, `_BATCH_TASKS: set[asyncio.Task[None]]`.
Types: `media_group_id: str | None` from `message.media_group_id`.

**TDD.**
1. Failing `test_batch.py::test_album_coalesces_to_one_ack` — feed 3 messages sharing `media_group_id="g1"` to the batch collector; assert ONE `batch_ack(3)` posted and 3 intakes dispatched in order. RED (no batching today). Run → FAIL.
2. Failing `test_single_file_no_batch_ack` — one file → no `batch_ack`, same as today. Run → FAIL/PASS.
3. Failing `test_per_send_lock_serializes` — two concurrent `on_premature_file` for the same send do not interleave the read+reply (assert order via a sequencing mock). Run → FAIL.
4. `test_batch_ack_uz_branch`. Impl. Re-run → PASS.
5. Add `_BATCH_TASKS` to the E2E `_drain_all_renders` (`testing.md §21`).
6. Commit `feat(lab-fix2a): sequential + batched file intake (item 12, T8)`.

**DoD.** An album of 3 files → one ack + three ordered verdicts; a single file unchanged; locks
released in `finally`/`async with`; no unbounded lock-dict growth. Risk: a lock never released on a
raised path — mitigated by `async with`. A debounce task GC'd — mitigated by the strong-ref set.
Rollback: revert (intake returns to per-file f&f).

---

## T9 — Item 13 mock-parity: `editGeneralForumTopic`

**Why.** Mock does not route `editGeneralForumTopic` → item 13's `bootstrap_board` would silently
no-op or 404 in tests. `testing.md` Mock-parity gate: adding a production `bot.*` call the mock can't
serve is a REJECTED change.

**Files.**
- `tests/mock_server/chat_state.py`: model a General topic (thread_id 1) per chat + `rename_general`.
- `tests/mock_server/methods/forum.py`: `handle_edit_general_forum_topic(data, chat_state)` — reads
  `chat_id`, `name`; renames General; returns `make_true_response()`.
- `tests/mock_server/methods/__init__.py` + `server.py::_route_method`: register
  `"editGeneralForumTopic"`.
- NEW `tests/mock_server/tests/test_forum_general_rename.py`: drive `bot.edit_general_forum_topic`
  → assert General name updated + response True.

**TDD.**
1. Failing `test_forum_general_rename` — RED (route missing → mock error). Run → FAIL.
2. Impl handler + route + ChatState. Run → PASS.
3. Run `/mock-sync` — assert no remaining gaps for the methods this phase adds.
4. Commit `test(lab-fix2a): mock editGeneralForumTopic parity (item 13, T9)`.

**DoD.** `/mock-sync` clean; the mock renames General statefully. Risk: General thread id collides
with `create_forum_topic` ids — reserve 1 for General in ChatState. Rollback: revert.

---

## T10 — Item 13: consolidate to General «Анализы»

**Files.**
- `libs/telegram/group_sender.py`: add `edit_general_forum_topic(self, chat_id, name)` → `_submit(kind="topic", run=lambda: self._bot.edit_general_forum_topic(chat_id=chat_id, name=name))`. (aiogram method verified.)
- `libs/topics/topic_service.py::GroupApi`: add `edit_general_forum_topic(self, chat_id, name) -> bool | None: ...` to the Protocol (both `Bot` and `GroupSender` satisfy it).
- `topic_service.py::bootstrap_board` — REWRITE: from `hide_general_forum_topic + create_forum_topic`
  (separate topic, OLD "hide General" intent) → `edit_general_forum_topic(chat_id=group_id,
  name=board_name)` then RETURN `1` (the General thread id). Reverses the old intent (design §4.13).
  Update the `topic_service.py:121` comment ("24h" stale mention, item 16 territory — fix here).
- Wire `bootstrap_board` in (it is orphaned — obs 3233). Call at lab startup/registry bootstrap
  (`apps/lab/features/board/__init__.py` `setup()` or the `LabProvider` startup) ONCE per lab group:
  rename General → «Анализы» + post `BoardTemplates.board_header()` (already exists, orphaned) into
  thread 1 + `pin_chat_message`. Idempotent (rename + a fresh header each boot is acceptable; or
  guard by a Redis "board bootstrapped" flag — pick the simpler: rename is idempotent, skip re-pin if
  a pinned header exists is out of scope; a re-posted header each restart is benign for a low-restart
  lab — LOG it, `board_header` is short).
- `send_service.py::create_send`: board card `message_thread_id=cfg.board_topic_id` → `=1` (General).
- `board/handlers.py:207` + `dialog/handlers.py:84` + `topic_group_guard.py:115` +
  `features/board/__init__.py:45` + `features/dialog/__init__.py:46`: the "is this the board thread"
  comparison `== cfg.board_topic_id` → `== 1` (General). Introduce `GENERAL_THREAD_ID = 1` constant
  (`apps/lab/config.py` or `libs/topics`) — no magic number.

**Interfaces.** `GENERAL_THREAD_ID: int = 1`. `bootstrap_board(*, group_id, board_name) -> int`
(returns 1). `GroupApi.edit_general_forum_topic`.

**TDD.**
1. Failing `test_topic_service.py::test_bootstrap_board_renames_general` — mock GroupApi; assert `edit_general_forum_topic(chat_id=G, name="Анализы")` called, NO `create_forum_topic`, returns 1. Probe RED (today it hides+creates). Run → FAIL.
2. Failing `test_group_sender_edit_general` — assert the wrapper submits an `editGeneralForumTopic`. Run → FAIL.
3. Failing E2E (`test_lab_board_feature.py`): board bootstrap renames General + posts header to thread 1 + create_send posts the card to thread 1. Assert via mock ChatState (General name, thread-1 messages). Run → FAIL.
4. Impl (GroupSender method → GroupApi → bootstrap_board rewrite → wire-in → thread-1 retarget → guard/const). Re-run → PASS.
5. BLAST-GREP repoint: every `board_topic_id`-as-board-target site (§ grep list) updated; the guard/`__init__` comparisons use `GENERAL_THREAD_ID`. Full lab + mock suite green.
6. Commit `feat(lab-fix2a): board lives in General «Анализы» (item 13, T10)`.

**DoD.** On lab boot, General is named «Анализы», carries the pinned board header; new girl cards
post into thread 1; the file-guard still rejects stray files on thread 1. Risk: posting to General
with the wrong thread id scatters the board (design §5 risk 5) — mitigated by the verified
`message_thread_id=1` + mock E2E. Risk: `board_topic_id` still referenced as board target somewhere
un-grepped → BLAST-GREP enumerated all 5 sites. Rollback: revert; `board_topic_id` path restored.

---

## T11 — Item 15: reroute girl-less questions into General «Анализы»

**Files.**
- `board_service.py::deliver_message` `send_id is None` branch: `thread_id = GENERAL_THREAD_ID`
  (thread 1) instead of `await self._ensure_general_topic(cfg)`. DELETE `_ensure_general_topic` +
  its `set_general_topic_id` persist. The `send_id`-set branch (girl topic) unchanged.
- `dialog/handlers.py:87`: the general branch `thread_id == cfg.general_topic_id` →
  `thread_id == GENERAL_THREAD_ID`. `dialog_key = -cfg.lab_id`, `place = "general questions"`
  unchanged. Keep DELIVER-ONLY (no answer-routing — future work, backlog input STAYS).
- `apps/potential/mcp_producer_tools.py`: `deliver_to_topic(general=true)` contract KEPT; its
  resolved target is now thread 1 (via `deliver_message` change) — no signature change. Confirm the
  `lab_id`-required-when-general contract still holds (it names WHICH lab's General).
- `8-producer.md`: the "general lab question NOT about this girl → same tool with general:true" line
  stays; adjust wording only if it names a separate «Общие вопросы» topic (it does not — verify).
- `apps/lab/config.py`: `general_topic_id` field STAYS (legacy-read tolerated, no writer);
  `lab_partners_repo.set_general_topic_id` becomes dead → keep for backwards-read or drop the writer
  call only (leave the column). NO migration.

**TDD.**
1. Failing `test_board_service.py::test_deliver_general_targets_general_thread` — `deliver_message(lab_id, send_id=None, text_uz="hi", files=[])`; assert `send_message(message_thread_id=1, ...)` and `_ensure_general_topic`/`ensure_personal_topic` NOT called. Probe RED (today ensures a separate topic). Run → FAIL.
2. Failing `test_dialog_general_keys_off_general_thread` — a text in thread 1 (no live girl) enters the general dialog (dialog_key `-lab_id`). Run → FAIL.
3. Impl + delete `_ensure_general_topic`. Re-run → PASS.
4. BLAST-GREP: no caller recreates the old «❓ Общие вопросы» topic; `_ensure_general_topic`/`lab_general:`/`set_general_topic_id` have no live writer (grep clean except legacy-read). 
5. Commit `feat(lab-fix2a): girl-less questions route into General «Анализы» (item 15, T11)`.

**DoD.** A `general=true` producer message lands in thread 1 (General «Анализы»); an operator text
there is a general reply (deliver-only); the separate «❓ Общие вопросы» topic is never created;
the Конвейер-2 "partner messages without a girl" backlog input is NOT struck. Risk: a dangling
`_ensure_general_topic` caller crashes (design §5 risk 6) — BLAST-GREP enumerated the sole caller.
Rollback: revert.

---

## T12 — Item 16: idle TTL 24 → 12h `[P]`

**Files.** `apps/lab/services/topic_sweep_source.py`: `_IDLE_HOURS = 24` → `12`. Fix the stale "24"
in `topic_service.py:121` comment (also touched by T10 — coordinate).

**TDD.**
1. Failing `test_topic_sweep_source.py::test_idle_cutoff_is_12h` — freeze now; assert `overdue` queries with a `now - 12h` cutoff (patch `overdue_topics`, assert the cutoff arg). Probe RED (24 today). Run → FAIL.
2. Change constant. Run → PASS.
3. Commit `feat(lab-fix2a): idle-topic TTL 12h (item 16, T12)`.

**DoD.** Sweep cutoff = 12h; comment matches. Risk: a still-relevant eager topic swept at 12h →
button self-heals to 🔵 (accepted). Rollback: revert.

---

## T13 — Brain edits (items 1–4, 15-wording) `[P]`

**Files (prose per `dev-ai-brain` — boundaries not examples; English; say-what-to-do).**
- `ai/common/rules/dialog-output.md` (Voice): (item 1) ADD "never a system SYMBOL in speech either
  (`+`, `/`, `&`) — say «суррогатное материнство и донорство», never «сурмама + донор»". (item 2)
  under "The question markers": ADD "more than one gap → a clean VERTICAL list, one question per
  line, still one message, still one `❓`-blocking rule".
- `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`: (item 3) "The target set" — make
  ask order explicit: (1) program, (2) appointment date, (3) lab note — mandatory first, optional
  courtesy last. (item 4) "The lab note" — revise from "NEVER ask ritually" to "OFFER a single
  optional `💬` line the manager may ignore; it never blocks the send and sits LAST; a volunteered
  note is still captured verbatim as `note_uz`". (item 15) verify no "Общие вопросы" separate-topic
  wording; leave `general:true` tool line intact.
- `ai/surfaces/potential-normalizer/.claude/rules/6-pipeline-knowledge.md:5`: reword
  "Surrogate + donor (age ≤ 31)" and later "Surrogate + donor" → "Surrogate and donor" (kill the
  `+` symbol at its source).

**TDD.** Brain rule files are prose — no unit test. Verification: (a) grep the edited files for the
removed patterns (no bare `+` between program names in speech guidance; no "Общие вопросы" separate
topic); (b) a manual read-through against design §4.1–§4.4. Record the greps in the DoD.

**DoD.** `grep -n "Surrogate + donor" 6-pipeline-knowledge.md` → no hits; `dialog-output.md` carries
the symbol + vertical-list rules; `8-producer.md` note-is-optional + explicit ask order.
Commit `docs(lab-fix2a): producer brain voice + note-optional (items 1-4,15, T13)`.

## T14 — Seed pseudonym `[P]`

**Files.** `others/acceptance/seed_lab.py`: drop the "ACC " prefix → a clean pseudonym (design
§4.14). This is a gitignored acceptance seed (`others/`), not tracked — edit + note in hand-off.

**DoD.** Seed writes a clean pseudonym; the T2 bold render shows `<b>Иван</b>` not `<b>ACC Иван</b>`.
Commit: n/a (others/ is gitignored) — note in the hand-off.

## T15 — Knowledge-sync (draft here, finalize @Execute)

- `dev-system-spec` — `docs/system/apps/lab/**`: board (General «Анализы», thread 1, eager topic,
  collapsed card, status+completeness glyph, bold pseudonym), intake (rotating acks, batch), TTL 12h.
- `dev-manager-skill` — the lab/producer manager skill: note-is-optional (4), one-main-topic (13),
  girl-less questions fold into General (15).
- `dev-ai-brain` — items 1-4/15 ARE the T13 brain edits.
Draft the deltas now; finalize at Execute (per process knowledge-sync gate).

---

## Spec-coverage map

| Design item | Task(s) |
|---|---|
| §4.1 program/option naming (no `+`) | T13 |
| §4.2 gaps → vertical list | T13 |
| §4.3 gap priority order | T13 |
| §4.4 lab note offered | T13 |
| §4.5 collapsed topic card | T3 |
| §4.6 eager topic | T5 (anchor) + T6 (eager) |
| §4.10 title glyph status+completeness | T4 |
| §4.11 lively acks | T7 |
| §4.12 sequential + batch | T8 |
| §4.13 General «Анализы» | T9 (mock) + T10 |
| §4.14 bold pseudonym / card→HTML | T1 (merge) + T2 + T14 (seed) |
| §4.15 reroute girl-less questions | T11 |
| §4.16 TTL 12h | T12 |
| §5 risk 3 eager-race E2E | T6 (E2E) |
| §5 risk 4 HTML half-apply | T2 (drift-lock) |
| §5 risk 5 General thread semantics | T9/T10 (verified + mock E2E) |
| §5 risk 6 dangling general caller | T11 (BLAST-GREP) |
| knowledge-sync | T15 |

No orphan requirement; no orphan task (T1 = the merge foundation §6 self-review names; T5 = the
extraction §6 names).

## Execute divergences (recorded per dev-execute §5)

- **T5/T6 `_post_topic_anchor` → public `post_topic_anchor`.** The anchor is reused
  cross-service (open_topic in BoardService + eager create_send in SendService), so it is a
  public `BoardService.post_topic_anchor` (not a private `_`-method reached across classes).
  Signature also takes `snapshot`+`manager` (callers already hold them) to avoid a redundant
  re-read — open_topic stays a single-read extraction.
- **T6 double-`topic_created` fix (design flaw in the plan).** The plan had create_send call
  `set_topic_thread` AND launch `post_topic_anchor`, which ALSO called `set_topic_thread` →
  TWO `topic_created` events per send. Fixed by moving `set_topic_thread` OUT of the anchor into
  the callers: open_topic binds AFTER the anchor (its original order); the eager path binds
  BEFORE its f&f anchor (early, so a file dropped before the anchor lands is found `by_thread`).
  Each path emits `topic_created` exactly once.
- **T6 SendService gains an optional `board` dep** (REQUEST-scope, no cycle — BoardService never
  depends on SendService); wired in `LabProvider.send_service`. The green board repaint is an
  inline `edit_message_reply_markup` (markup-only, plan-allowed) — deterministic, no re-fetch.
- **T6 eager topic is a real behaviour change** (design §4.6): every create_send now emits
  `topic_created` at send time and greens the ANNOUNCED card's 📂 (Mavzu added to the ANNOUNCED
  keyboard). Four scenario tests in `tests/apps/lab/scenarios/test_lab_board_e2e.py` that assumed
  lazy-on-press topic creation were updated to this reality (event order, 4-button card, rebuild
  after a simulated sweep). This E2E blast radius was under-scoped by the plan.
- **T6 race E2E placed in `tests/apps/lab/e2e/test_intake_flow.py`** (real intake, mocked
  operator) rather than the plan's `test_lab_board_feature.py` (a low-level bot-API test that does
  not run the intake flow): `test_eager_topic_race_file_before_anchor` proves a file dropped with
  the thread bound but header still None resolves `by_thread` and processes with no 404/crash.
- **T10+T11 shipped together + a C9 guard change the plan under-specified.** Items 13+15
  converge on ONE General topic (design §3), so the board-target/bootstrap (T10) and the
  girl-less-question reroute (T11) landed as one consolidation. The plan's «== cfg.board_topic_id
  → == 1» line MISSED that `TopicGroupGuard` DELETES every non-bot message on the board thread —
  pointing it at thread 1 would delete general Q&A text too. Fixed per C9: the guard now PASSES an
  allowed operator's TEXT on the General thread (→ dialog general-Q&A) while still deleting stray
  FILES (cards only). `bootstrap_board` is wired into `board/setup()` via `_bootstrap_boards`
  (rename General + post/pin the header, once per lab group, failure-isolated so it never breaks
  startup). `GENERAL_THREAD_ID = 1` lives in `libs/topics/topic_service.py`. The eager-topic
  behaviour change (§4.6) forced 4 scenario-test rewrites (already noted at T6); the board→General
  move added an item-13 E2E (`test_board_lives_in_general`). The C9 chain is ALSO proven end-to-end
  (owner ask, Execute follow-up): `test_general_text_enters_dialog_engine` drives a real operator
  TEXT on thread 1 through the live dispatcher (guard passes → board router ignores → general
  dialog keys `-lab_id`); the scenario container mocks `LabDialogProcessManager` (testing.md §25).
- **T8 REWORKED to the owner's actual intent (owner decision 2026-07-08, Execute follow-up).**
  The initially-shipped shape (per-send lock + album `batch_ack(n)` header + per-file «📥 received»
  frames) misread the owner: he wants ONE dynamic reply per file and NOTHING else, with replies
  attaching only after the pack finished arriving (an instant reply wedges between the still-arriving
  files of an ungrouped run). Final shape: `intake_batch.py` is a BURST COLLECTOR — a quiet window
  (`_QUIET_WINDOW_S`=1.5 s, restarted per arrival, albums and ungrouped runs alike) detects pack
  completeness; on flush, under the per-send lock, ONE ⏳ anchor reply is posted under EACH file in
  arrival order, then the files process strictly sequentially with those anchors
  (`reply_message_id`). The `batch_ack` header and the «received» ladder stage are DELETED;
  `_ensure_reply` reuses an existing anchor UNTOUCHED (posts a fresh ⏳ one only as fallback).
  Trade-off accepted by the owner: a lone file's first ack appears one quiet-window (~1.5 s) later.
  The earlier «received-ack suppression descoped» residual is VOID.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §4.x + §5 risk maps to a task (coverage map); terms match the
  design + code (`card_caption`, `STATUS_GLYPH`→`status_glyph`, `_post_topic_anchor`, `GENERAL_THREAD_ID`).
- [x] COMPLETENESS: PASS — coverage map has no orphan; each item has ≥1 failing test then green;
  the two structural refactors (T1, T5, T10 bootstrap) are explicit tasks; clarify log closed (C1–C11).
- [x] GRANULARITY: PASS — 15 tasks, each independently testable + reviewer-rejectable; no mega-step
  (T10 the largest, but one coherent consolidation with a discrete mock prereq T9).
- [x] DEPENDENCY: PASS — order T1→(T2,T3,T5)→T6; T9→T10→T11; `[P]` tasks (T3,T4,T7,T12,T13,T14)
  truly independent; no migration (no two-deploy split needed).
- [x] TESTABILITY: PASS — each task names the test file, the failing assertion, the run cmd
  (`pytest tests/apps/lab/ tests/libs/ tests/mock_server/`), and the expected transition.
- [x] FRESH-EXECUTOR: PASS — exact paths, signatures, line refs, and the parse_mode boundary spelled
  out; no "TBD"/"handle errors".
- [x] SAFETY: PASS — T1/T5 pure refactors guarded by existing green suites; eager-create failure
  isolated (T6); no irreversible action (no migration, no deploy — explicitly out of scope).
- [x] RELOCATIONS: PASS — no file MOVED/renamed; the "retarget" greps (`board_topic_id`,
  `_ensure_general_topic`/`general_topic_id`/`lab_general`, `parse_mode=None`) were run repo-wide this
  session and every hit is a listed repoint (T2 boundary, T10 board-target, T11 general).
- [x] OBSERVABILITY: PASS — every changed path keeps `*_started`/`*_completed` + `flow_run_id`; new
  INFO events named (`lab_topic_eager_created`/`_failed`, `lab_intake_batch_ack`); card-edit warnings
  preserved via the T1 helper.
- [x] ERROR-SURFACING: PASS — card-edit failures WARNING (benign) / propagate real bugs (unchanged);
  eager-create failure logged + graceful fallback (no silent failure, no user-facing dead silence);
  `TelegramErrorHandler` path intact.
- [x] GROUND-TRUTH: PASS — External-API ledger filled + sourced (aiogram 3.29.1 probe;
  General=thread 1 + `editGeneralForumTopic` rename-only from forum-topics.md; mock gap grep;
  `edit_general_forum_topic` hasattr probe). Nothing deferred to Execute unverified.
- [x] CROSS-REFS: PASS — grepped the doc for `T<N>`/`§4.<n>`/`C<n>`; T1/T5/T9/T10 pointers resolve;
  coverage map task ids match the task headers.
- [x] RED-FIXTURES: PASS — probed live code this session: `STATUS_GLYPH[ARRIVED]='✅'` (no
  completeness), `ladder_stage('received')='📥'` (bare icon, no `seq`), `card_caption`/`topic_title`
  signatures lack `manager`/`collected` → items 4/7/10/14 fixtures are RED. New-module fixtures (T1
  card_ops, T9 mock route) are ImportError/route-missing — trivially red (exempt).
- [x] PATH-PIN: PASS — every cited source path verified to EXIST this session (render.py,
  intake_render.py, board_service.py, send_service.py, handlers.py, templates.py, topic_service.py,
  group_sender.py, markdown_html.py, config.py, topic_sweep_source.py, dialog/handlers.py,
  lab_intake_service.py, mcp_producer_tools.py, mock_server/methods/forum.py); NEW paths
  (`card_ops.py`, `test_card_ops.py`, `test_card_parse_mode_boundary.py`, `test_forum_general_rename.py`,
  `intake_batch.py`) marked «created by Task N».
- [x] BLAST-GREP: PASS — no DI/container graph change in fix-2a (no new provider, no new Dishka key;
  `edit_general_forum_topic` is a new METHOD on the existing `GroupSender`, not a new key). The E2E
  `_drain_all_renders` DOES gain the new f&f sets (`_ANCHOR_TASKS` T6, `_BATCH_TASKS` T8) — listed as
  task steps (`testing.md §21`).
