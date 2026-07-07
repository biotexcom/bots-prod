# Конвейер-1-fix-2 — visible UX — Implementation Plan

> **Executor:** run via `dev-execute` (single main context, TDD, checkpoint commits).
> Steps use checkbox (`- [ ]`) syntax for tracking. Design:
> `docs/development/plans/2026-07-06-conveyor-1-fix-design.md` §4.10–§4.13 +
> §4.11а + §4.11б + §4.15 (rows 10–13 + 15 of §3). Hand-off:
> `docs/development/handoff/conveyor-1-fix-2.md`.

**Goal:** ship the VISIBLE half of the live-acceptance fixes — per-file reply
ladder + ONE unified checklist card (deletes `HeaderAnimator`), the 🟢/🔵
[📂 Mavzu] button, the §4.11а download-failure closure + §4.11б grace-window
double-run closure, girl-topic titles/icons + 👶-replaces-🥚, DROP
`lab_partners.panel`, and the H1–H4 hardening batch.

**Architecture:** everything rides fix-1's mechanics — the flood-aware
`GroupSender` (all lab-group I/O), the queue journal + poller, archive-first
capture. fix-2 restructures `intake_file` (journal FIRST OF ALL as
`processing`), unifies the board card and the pinned topic card onto one
renderer, and moves all in-flight signal to per-file reply ladders (icons,
edited in place, coalesced by the sender).

**Tech stack:** Python 3.13, aiogram 3.29.1, asyncpg, stamina 25.2.0, Dishka,
structlog, pytest-asyncio (+xdist), mock_server.

## Global constraints

- Lab group is hard-UZ: every render entrypoint calls `force_uz()`; every new
  user-facing string via `libs.core.i18n._t(ru, uz)` + a UZ-branch test.
- ALL lab-group sends/edits/pins/topic calls ride `GroupSender`
  (drift-locked: `tests/apps/lab/test_no_direct_group_io.py`).
- Caption limit: 1024 UTF-16 code units; render budget `1024 − 50 = 974`
  (design §4.11C; measured worst case 831).
- Group flood budget 20 actions/min shared sends+edits — NO tick animation
  anywhere in a group (owner #10.2a); `SAME_MESSAGE_EDIT_SPACING_S = 1.1`.
- `PROCESSING_DEADLINE_S = 900`; `JOURNAL_GRACE_S = 300` DIES (§4.11б J1).
- `DEDUP_CACHE_MAX = 512` (H3). `MAX_ATTEMPTS = 5` unchanged.
- Topic name ≤ 128 chars (createForumTopic limit); renames ONLY on
  arrival-status change; rename-only `edit_forum_topic` calls OMIT
  `icon_custom_emoji_id` (None = keep; `""` would strip).
- Topic icons (live-probed 2026-07-07 via `getForumTopicIconStickers`, 112
  stickers): 🤰 = `5386609083400856174`, 👶 = `5377675010259297233`;
  🥚 is NOT in the set.
- Migration count drift-lock: 32 → **33** after Task 7 (lab/006) → **34**
  after Task 15 (call_bot/021) — `tests/libs/test_migrate_fresh_db.py:77`.
- Editing a card caption WITHOUT passing `reply_markup` STRIPS the inline
  keyboard (Bot API editMessageCaption semantics) — every card-caption edit
  in this phase MUST pass the keyboard.
- Commits: one per task (pre-authorized checkpoint commits), message prefix
  `feat(lab-fix2):` / `fix(lab-fix2):`.
- Test commands: fast subset `pytest tests/apps/lab/ tests/libs/ -n auto`
  (lab paths explicit — the testing.md §1 trio predates the lab suite);
  full `pytest tests/` at Task 16. Lint: `/lint` per task at Execute.

## READ FIRST (executor)

1. Design §4.10–§4.15 in full (`2026-07-06-conveyor-1-fix-design.md`).
2. `apps/lab/services/lab_intake_service.py` (the orchestrator being
   restructured), `apps/lab/features/board/intake_render.py`,
   `apps/lab/features/board/render.py`, `apps/lab/services/board_service.py`,
   `libs/telegram/group_sender.py`.
3. Rules: `.claude/rules/{handlers,middleware,templates,logging,error-handling,database,testing,timezone}.md`.

## Skill audit trail (§2 gate)

| Skill | Verdict | Why |
|---|---|---|
| python-idioms | READ | line-level style for every task (guard clauses, EAFP, comprehensions) |
| error-handling-patterns | READ | download-failure park, narrow excepts (H2), retry policy, log-or-raise |
| structured-logging | READ | new events (`lab_intake_rescued`, stage events); bound_contextvars pattern |
| python-testing-strategies | READ | AAA, factory fixtures, AsyncMock at boundary, stamina testing mode |
| telegram-features | READ | ReplyParameters, editMessageCaption keyboard-strip gotcha, colored buttons 9.4+, forum-topic limits, callback-answer window, error matrix |
| postgres-patterns | READ | mig lab/006 partial index re-create; `$1` params; SKIP LOCKED claim |
| async-python-patterns | READ | fire-and-forget stage edits (strong-ref set + done_callback), Semaphore probe, task naming |
| python-design-patterns | READ | on_stage = plain callback seam (functions over classes); no new hierarchies |
| python-layered-architecture | READ | placement calls: `jump_link` pure fn in board render layer, repo method for pseudonym, handler-thin rule |
| test-quality | READ | J2 idempotence property, drift-lock design (source-grep over introspection) |
| redis-patterns | SKIP | proof: fix-2 adds NO Redis state — toggle is stateless (action encodes direction), topic thread cache untouched, `_ERR_THROTTLE` key unchanged |
| fastapi-patterns | SKIP | proof: no `api/` route touched (webhook/webapp surface out of scope) |
| python-performance | SKIP | proof: no new hot path; H3 eviction is O(1) `next(iter(d))`; pacing constants unchanged |
| docker-patterns / docker-networking-images | SKIP | proof: no compose/deploy change; migrations run in-app at startup |
| tighten-types / try-except | Execute-time audit skills — run on written code per `dev-execute`, not Plan reads |

## External-API verification ledger (§3 gate)

| Fact | Source (verified 2026-07-07 unless noted) |
|---|---|
| stamina 25.2.0 `retry_context(on, attempts, timeout, wait_initial, wait_max, wait_jitter, wait_exp_base)` returns async-iterable of `Attempt` (sync `with` ctx) | installed package: `inspect.signature(stamina.retry_context)` run in-session |
| stamina `set_testing(testing, *, attempts=1, cap=False)` returns a restore CM — a test may re-enter with `attempts=3` to exercise the mini-retry | installed package: `inspect.signature` + docstring read in-session |
| stamina retries STOP on exceptions not in `on`; native backoff+jitter built in (no hand-rolled sleep) | stamina docs shipped w/ package; error-handling-patterns §6 |
| aiogram 3.29.1 `Bot.send_message` accepts `reply_parameters: ReplyParameters` and `message_thread_id`; `ReplyParameters(message_id, allow_sending_without_reply, …)` | installed package: `SendMessage.model_fields` + `Bot.send_message` signature probed in-session |
| `InlineKeyboardButton` has `url` AND `style` fields; style orthogonal to the one-action-field rule (Bot API 9.4+) | installed package probe + design §4.10 live probe 2026-07-06 (`others/acceptance/probe_button_colors.py`, msg 2786) |
| `EditForumTopic` fields = `chat_id, message_thread_id, name, icon_custom_emoji_id`; aiogram omits `None` fields from the request (None = keep icon) | installed package `EditForumTopic.model_fields`; design §4.12 rename-hygiene verification vs Bot API 10.1 |
| `TelegramNetworkError` ⊂ `TelegramAPIError`; raised for timeouts/connection/SSL on any API call incl. `get_file`/`download` | installed package MRO probe + telegram-features error matrix |
| editMessageCaption/Text with `reply_markup` omitted REMOVES the existing keyboard — every card edit must re-send the keyboard | telegram-features `references/messages.md` edit semantics; Bot API docs |
| Caption limit 1024 UTF-16 code units after entity parsing; worst-case card measured 831 | design §4.11C live measurement 2026-07-06 |
| Topic rename posts a visible «topic renamed» service message; no getForumTopic read-back; name 1–128 chars | design §4.12 (verified vs Bot API 10.1, 3 research agents 2026-07-06) |
| Pins stack, photo messages pin fine, `disable_notification=True` silences only the push; pin drops one service line the §4.4 guard skips | design §4.11B pin facts (verified 2026-07-06) |
| `t.me/c/<internal>/<thread>` resolves only for members of the private supergroup | design §4.10 deep-link scope (verified 2026-07-06) |
| Topic icon custom-emoji ids: 🤰 `5386609083400856174`, 👶 `5377675010259297233` | LIVE PROBE this session: `getForumTopicIconStickers` via dev bot, 112 stickers, 🥚 absent |
| answerCallbackQuery window ~10–15 s (unpublished) — a late toast dies with «query is too old» | design §4.10 toast-timing edge (community measurements, accepted by owner) |
| mock server already routes `pinChatMessage` (`tests/mock_server/server.py:187`) + tracker `get_pin_chat_message_requests` — NO mock-parity gap for this phase's API surface | repo grep this session |

No line deferred to Execute — nothing unverifiable at Plan remained.

## Clarify log (every fork closed — Plan asks the owner NOTHING)

| # | Ambiguity | Resolution (ground) |
|---|---|---|
| C1 | URL button construction (design §4.10 “Plan picks”) | extend `styled_button` with `url=` XOR `callback_data` (one helper, mock validators already accept URL buttons) |
| C2 | Topic-card callback scope (design §4.11B “Plan picks the LabCardCb shape”) | two new `LabCardAction` values `tshow`/`thide` on the existing `labc` prefix — explicit, testable, ≤64 bytes (`labc:tshow:99999` ≈ 16 bytes) |
| C3 | Card toggle state on sync edits | stateless (as today): every `_sync_card` render uses the DEFAULTS — board collapsed, topic expanded. Today's `_sync_header` already resets the board caption; no state store added (YAGNI) |
| C4 | Status line of the unified card pre-first-file | preserve today's wording exactly: ARRIVED + empty `snapshot.trail` → `arrived_waiting_results()` + date; ARRIVED with trail → `header_caption` state line; ANNOUNCED/NO_SHOW/CANCELLED → today's `base_caption` branch. No owner-undecided UX change |
| C5 | Ladder icons and bilingual rule | icons are language-neutral; still centralized as `BoardTemplates.ladder_stage(stage)` (templates.py stays the single string source; no `_t` needed for bare emoji) |
| C6 | `run_once` static-in-group gate | `chat_id < 0` (any Telegram group/supergroup id is negative) → no `_animate` task; DM (positive id) untouched. Matches design test 5 wording «addressed at a group chat id» |
| C7 | stamina inline form for the mini-retry | `async for attempt in stamina.retry_context(on=TelegramNetworkError, attempts=3, timeout=10.0): with attempt: …` (verified installed API; decorator form doesn't fit two adjacent awaits) |
| C8 | Idempotent-capture probe predicate (§4.11а B2 wording «non-NULL gs_uri → skip; else capture» vs its own «no second row is ever inserted» invariant) | probe on ROW EXISTENCE: any `files` row for this `telegram_file_id` → SKIP capture (a NULL-`gs_uri` row is repaired by the hourly `gcs-reupload` job the design itself cites); no row → capture. This is the only reading under which the design's explicit invariant “no second row is ever inserted” holds — re-capturing a NULL-gs_uri row would insert the shadowing second row the design declares void |
| C9 | Manager pseudonym source for the title | new `LabRepository.manager_pseudonym(send_id)` — one JOIN `lab_sends → contacts(assigned_to) → managers.pseudonym`; `contact_id IS NULL` → None → title has no `(Manager)` part |
| C10 | Title fallback when `passport_name` is None | name part falls back to today's `format_day_month(send.created_at.date())`; manager part appended when known. Deterministic, unit-tested |
| C11 | Legacy TEXT topic headers (pre-fix-2 dev sends) | `_sync_card` edits captions; editing a legacy TEXT header raises `TelegramBadRequest` («there is no caption…») → caught by the existing `_EDIT_ERRORS` warn; self-heals on topic rebuild. Dev-only data; accepted |
| C12 | `final_check` failure contract (H1) across intake and poller | `final_check` returns `str` error_text (`""` = ok). `intake_file`: error → choke-point ERROR + `redue(queued, retry_seconds(cat))` (attempt-0 row) + return False. `repaint_from_trail` returns frozen `RepaintOutcome(repainted, final_check_error)`; poller: repainted+error → `bump_attempt` (dead-letter at cap), repainted+ok → `mark_done` |
| C13 | Dead-letter reply wording is download-flavoured but fires for any dead row | owner-worded UZ verbatim («⚠️ Yuklab bo'lmadi — shu faylni qayta yuboring», §4.11а); RU mirror «⚠️ Не удалось обработать — пришлите этот файл ещё раз». One line for all dead-letter causes — resend is the correct operator action either way |
| C14 | `QueueStatus` typing (design H4 names only Category/Kind) | status is a closed set → `type QueueStatus = Literal["queued","processing","done","dead"]` lands with Task 7 (standing typing mandate: bare `str` for a closed set is a DEFECT) |
| C15 | ⏳ contention probe | `LabOperatorPool.slot().locked()` non-blocking check before the operator run; `LabIntakeService` gains the pool via DI (provider already holds it) |
| C16 | 👶 sweep scope vs WA1/WA2 design docs that still specify 🥚 badges | code paths only (`apps/**.py`, `libs/**.py`); other phases' design DOCS are owner-governed artifacts — surfaced as an owner proposal in the hand-off, NOT edited here |
| C17 | Sweep repaint wiring | `BoardService.refresh_board_keyboard(send_id)` (service owns registry+sender+repo); called from `scheduled_jobs._run_lab_topic_sweep_once::on_deleted` after `mark_topic_swept`, and from the 🔵 handler after `open_topic` |
| C18 | `_run_operator("final_check")` file_kind typing under H4 | `_run_operator`'s `file_kind` stays `str` (carries the `"final_check"` pseudo-kind); only the queue/repo/intake-entry surface narrows to `FileKind` |

## Norms & safeguards

- Logging: every new/changed path emits `*_started`/`*_completed` or a named
  event with `flow_run_id`/`lab_send_id` bound (see per-task events; registry
  synced in Task 16 → `docs/system/apps/lab/logging-events.md`).
- ERROR-SURFACING: dead-letter stays `logger.error` (→ error topic); H1
  routes `final_check` failures through `_throttled_error_topic`
  (`log_claude_error` choke point); download failures WARN while retryable,
  ERROR at dead-letter; the lab worker ALWAYS sees a reply-ladder edit —
  never silence (design driver 1).
- Invariants that must never break: (a) a file with a journal row is never
  lost; (b) a recorded file is NEVER parked (#11); (c) archive before any
  operator run; (d) no direct group I/O outside `GroupSender`; (e) one
  journal row per file.
- Two-store split, FSM rules, monorepo boundaries per `.claude/rules/*`.
- Rollback: every task is one commit; `git revert <sha>` per task. Migrations
  are append-only — a bad lab/006 is fixed by lab/007, never edited.

## Task graph

| Task | What | Depends on | [P] |
|---|---|---|---|
| 1 | GroupSender: reply-anchored sends + H3 dedup cap | — | |
| 2 | `styled_button` URL support | — | [P] |
| 3 | Unified card caption renderer + 1024 guard | — | |
| 4 | Card keyboards + callbacks + `jump_link` + call sites | 2, 3 | |
| 5 | Pinned topic card at `open_topic` + topic toggle + card sync | 1, 3, 4 | |
| 6 | `ToolContext.on_stage` seam (read_file + record_analysis) | — | [P] |
| 7 | `intake_file` restructure §4.11а + §4.11б-J1 + mig lab/006 | 1, 5, 6 | |
| 8 | §4.11б-J2 slotting same-file idempotency | — | [P] |
| 9 | H1 `final_check` + H2 `_report_collected` replay | 7 | |
| 10 | [📂 Mavzu] handler + sweep repaint + transient post removal | 4, 5 | |
| 11 | Girl-topic titles + program icons | 5 | |
| 12 | 👶 replaces 🥚 everywhere + drift-lock | — | [P] |
| 13 | `run_once` static placeholder in groups | — | [P] |
| 14 | H4 queue Literals | 7 | |
| 15 | DROP `lab_partners.panel` + mig call_bot/021 | — | |
| 16 | E2E ladder/card + regression pins + docs sync + full suite | all | |

Red-proofs executed at Plan time (RED-FIXTURES gate): J2 same-file re-record
currently yields `DUPLICATE` (probe run, `accepted`→`duplicate`); H3 dicts
hold 600/600 entries after 600 distinct edits (probe run); `run_once` at a
group chat id currently tick-edits (probe run: 2 edits in 3.5 s). Fixtures on
NEW functions/params (`card_caption`, `enqueue(status=…)`, `on_stage`,
`tshow`, `RepaintOutcome`, `collected_reported`) are structurally red
(AttributeError/TypeError — the “new module” exemption class).

---

### Task 1: GroupSender — reply-anchored sends + H3 dedup-dict cap

**Files:**
- Modify: `libs/telegram/group_sender.py`
- Test: `tests/libs/telegram/test_group_sender.py`

**Interfaces:**
- Produces: `GroupSender.send_message(chat_id, *, message_thread_id, text,
  parse_mode=None, reply_markup=None, reply_parameters: ReplyParameters |
  None = None) -> Message`; module constant `DEDUP_CACHE_MAX = 512`.
- Consumed by Task 7 (ladder reply) and existing callers (param additive).

- [ ] **Step 1: failing tests**

```python
async def test_send_message_passes_reply_parameters(sender_env) -> None:
    sender, bot = sender_env
    rp = ReplyParameters(message_id=42, allow_sending_without_reply=True)
    await sender.send_message(
        -100, message_thread_id=7, text="📥", reply_parameters=rp
    )
    assert bot.send_message.call_args.kwargs["reply_parameters"] is rp


async def test_dedup_dicts_capped_at_512(sender_env) -> None:
    sender, _bot = sender_env
    for i in range(DEDUP_CACHE_MAX + 1):
        await sender.edit_message_text(-100, i, f"t{i}")
    assert len(sender._last_content) == DEDUP_CACHE_MAX
    assert len(sender._last_edit_at) == DEDUP_CACHE_MAX
    assert (-100, 0) not in sender._last_content  # oldest evicted


async def test_dedup_still_suppresses_within_window(sender_env) -> None:
    sender, bot = sender_env
    await sender.edit_message_text(-100, 1, "same")
    await sender.edit_message_text(-100, 1, "same")  # no-op dropped locally
    assert bot.edit_message_text.call_count == 1
```

`sender_env` fixture: `GroupSender(AsyncMock(), clock=fake, sleeper=advance)`
(fake clock advancing on sleep — the Plan probe pattern; a real clock with an
instant sleeper spins forever in `_pace`).

- [ ] **Step 2: run — expect FAIL** (`reply_parameters` unexpected kwarg;
  cap asserts 512 vs 513)
  `pytest tests/libs/telegram/test_group_sender.py -n 0 -k "reply_parameters or capped or suppresses" -v`
- [ ] **Step 3: implement** — `send_message` threads `reply_parameters`
  into `bot.send_message`; add:

```python
DEDUP_CACHE_MAX = 512  # H3: per-message dedup state, oldest-insert evicted


def _cap_oldest(cache: dict[EditKey, object]) -> None:
    while len(cache) > DEDUP_CACHE_MAX:
        del cache[next(iter(cache))]
```

call `_cap_oldest(self._last_content)` after the `_last_content[...]=` write
in `_execute`, and `_cap_oldest(self._last_edit_at)` at the end of
`_record_sent`. Eviction consequence is benign by design (one redundant
no-op slot / one missed 1.1 s spacing) — comment it.
- [ ] **Step 4: run — expect PASS**, then the whole sender file:
  `pytest tests/libs/telegram/test_group_sender.py -n 0 -v`
- [ ] **Step 5: commit** `fix(lab-fix2): sender reply-anchored sends + H3 dedup cap (T1)`

**DoD:** reply parameter reaches `bot.send_message`; 513th distinct edit key
evicts the first; suite green. **Risk:** none (additive param + bounded
cache). Rollback: revert commit.

### Task 2: `styled_button` URL support [P]

**Files:**
- Modify: `libs/telegram/colored_button.py`
- Test: `tests/libs/telegram/test_colored_button.py` (create if absent —
  PATH-PIN: no such file today, created here)

**Interfaces:**
- Produces: `styled_button(text: str, callback_data: str | None = None, *,
  url: str | None = None, style: ButtonStyle = "primary") ->
  InlineKeyboardButton` — exactly one of `callback_data`/`url`, else
  `ValueError`.

- [ ] **Step 1: failing tests**

```python
def test_url_button() -> None:
    btn = styled_button("📂 Mavzu", url="https://t.me/c/1/2", style="success")
    assert btn.url == "https://t.me/c/1/2" and btn.callback_data is None
    assert btn.style == "success"


@pytest.mark.parametrize(
    ("cb", "url"), [(None, None), ("x", "https://t.me/c/1/2")]
)
def test_exactly_one_action_field(cb: str | None, url: str | None) -> None:
    with pytest.raises(ValueError, match="exactly one"):
        styled_button("t", cb, url=url)
```

- [ ] **Step 2: run — expect FAIL** (unexpected kwarg `url`)
  `pytest tests/libs/telegram/test_colored_button.py -n 0 -v`
- [ ] **Step 3: implement** (guard clause raising
  `ValueError("styled_button needs exactly one of callback_data/url")`).
- [ ] **Step 4: run — expect PASS** (plus existing callers unaffected:
  `pytest tests/apps/lab/ -n auto -q` stays green).
- [ ] **Step 5: commit** `feat(lab-fix2): styled_button url support (T2)`

**DoD:** URL+style button constructible; both-or-neither raises. Rollback:
revert.

### Task 3: Unified checklist-card caption renderer + 1024 guard

**Files:**
- Modify: `apps/lab/features/board/intake_render.py` (add `card_caption`,
  `panel_marks`, `_utf16_len`; keep `file_reply`/`header_state`/
  `header_caption`), `apps/lab/features/board/templates.py` (add
  `collected_short`)
- Test: `tests/apps/lab/features/board/test_card_caption.py` (new)

**Interfaces:**
- Produces:

```python
CAPTION_BUDGET = 1024 - 50  # UTF-16 code units (design §4.11C)

def panel_marks(snapshot: LabSnapshot) -> str: ...
    # "✅ <display>" for filled slots / "⬜ <display>" otherwise, in
    # panel_items(snapshot.program) order (slot.panel_item -> display)

def card_caption(send: LabSend, snapshot: LabSnapshot, *, expanded: bool) -> str: ...
```

- `card_caption` line 1 (clarify C4): ANNOUNCED/NO_SHOW/CANCELLED → today's
  `base_caption(send)` text; ARRIVED + `snapshot.trail == []` →
  `card_line(program_emoji, arrived_waiting_results(), date)`; ARRIVED with
  trail → `header_caption(send, snapshot)`. Then `📝 {send.note_uz}` line
  when set. When `expanded`: blank line + `panel_marks(snapshot)`.
- Degrade (deterministic): if `_utf16_len(full) > CAPTION_BUDGET` → status
  line + note line + `BoardTemplates.collected_short(n)` («✅ Yig'ildi {n}» /
  «✅ Собрано {n}») + ONLY the missing-⬜ lines.
- Consumed by Tasks 4/5/7 (`_sync_card`, toggles, pinned card).

- [ ] **Step 1: failing tests** (new file; import errors = trivially red)

```python
def test_marks_from_snapshot(make_lab_send) -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "Rahmonova Oygul")
    snap = snap.model_copy(update={"slots": [
        snap.slots[0].model_copy(update={"filled": True, "file_id": "f1"}),
        *snap.slots[1:],
    ]})
    block = panel_marks(snap)
    lines = block.split("\n")
    assert lines[0].startswith("✅ ") and lines[1].startswith("⬜ ")
    assert len(lines) == len(snap.slots)


def test_worst_case_caption_fits_budget(make_lab_send) -> None:
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR,
                         note_uz="N" * 120)  # realistic long note
    snap = build_initial_snapshot(LabProgram.SURROGATE_DONOR, "X")
    snap = snap.model_copy(update={"slots": [
        s.model_copy(update={"filled": True}) for s in snap.slots
    ]})
    cap = card_caption(send, snap, expanded=True)
    assert _utf16_len(cap) <= CAPTION_BUDGET


def test_overflow_degrades_to_missing_only(make_lab_send) -> None:
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR,
                         note_uz="N" * 900)  # unbounded note pushes over
    snap = build_initial_snapshot(LabProgram.SURROGATE_DONOR, "X")
    snap = snap.model_copy(update={"slots": [
        snap.slots[0].model_copy(update={"filled": True}), *snap.slots[1:]
    ]})
    cap = card_caption(send, snap, expanded=True)
    assert _utf16_len(cap) <= CAPTION_BUDGET
    assert "✅" in cap.split("\n\n")[-1].split("\n")[0]  # collected_short line
    assert cap.count("⬜") == sum(1 for s in snap.slots if not s.filled)
    assert cap.count("✅ ") == 1  # no per-item ✅ lines survive the degrade


def test_arrived_no_trail_keeps_waiting_wording(make_lab_send) -> None:
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    snap = build_initial_snapshot(send.program, "X")
    assert "natijani kutyapmiz" in card_caption(send, snap, expanded=False)
```

(`_utf16_len(s) = len(s.encode("utf-16-le")) // 2` — module helper, also
exported for tests.)
- [ ] **Step 2: run — expect FAIL** (ImportError: `card_caption`)
  `pytest tests/apps/lab/features/board/test_card_caption.py -n 0 -v`
- [ ] **Step 3: implement** in `intake_render.py` (force_uz by callers as
  today); `collected_short(n)` in templates with `_t` + UZ-branch test in
  `tests/apps/lab/features/board/test_templates.py`.
- [ ] **Step 4: run — expect PASS** + templates file:
  `pytest tests/apps/lab/features/board/ -n 0 -v`
- [ ] **Step 5: commit** `feat(lab-fix2): unified card caption renderer (T3)`

**DoD:** one caption builder; marks from snapshot; measured-worst-case test
green; degrade deterministic. Rollback: revert (nothing consumes it yet).

### Task 4: Card keyboards + callbacks + `jump_link` + all call sites

**Files:**
- Modify: `apps/lab/features/board/callbacks.py` (add `TOPIC_LIST_SHOW =
  "tshow"`, `TOPIC_LIST_HIDE = "thide"`),
  `apps/lab/features/board/render.py` (add `jump_link`, `card_keyboard`,
  `PROGRAM_TOPIC_ICON`; DELETE old `keyboard`; keep `confirm_keyboard`),
  `apps/lab/services/board_service.py` (`toggle_list` → snapshot-based;
  `jump_link` method delegates to the pure fn),
  `apps/lab/services/send_service.py` (create_send/_edit_board_card call
  sites)
- Test: `tests/apps/lab/features/board/test_render.py` (update
  `test_arrived_keyboard_has_topic_button`,
  `test_no_show_keyboard_topic_only_when_topic_existed`,
  `test_list_button_label_and_action_flip_with_panel_state` + new cases),
  `tests/apps/lab/services/test_board_service.py`

**Interfaces:**
- Produces:

```python
def jump_link(group_id: int, thread_id: int) -> str: ...  # pure, moved here

def card_keyboard(
    send: LabSend,
    *,
    place: Literal["board", "topic"],
    expanded: bool,
    collected: bool,
    jump_url: str | None,
    has_topic: bool = False,
) -> InlineKeyboardMarkup: ...
```

- Rules: list-toggle button = `LIST_SHOW/LIST_HIDE` on board,
  `TOPIC_LIST_SHOW/TOPIC_LIST_HIDE` in topic; its style flips to `"success"`
  when `collected` (green [📋], design §4.11B). ANNOUNCED board: rows
  `[list]`, `[came, not_came]`. ARRIVED board: `[list, mavzu]`. NO_SHOW
  board: `[mavzu]` only when `has_topic`. Topic place: NEVER a mavzu button.
  Mavzu button: `jump_url` set → `styled_button(text, url=jump_url,
  style="success")` (🟢); else callback `TOPIC` `style="primary"` (🔵).
- `BoardService.toggle_list(send_id, *, show)` now reads
  `repo.read_snapshot` and returns `(card_caption(send, snap,
  expanded=show), card_keyboard(send, place="board", expanded=show,
  collected=snap.collected, jump_url=..., has_topic=...))`; `jump_url` =
  `jump_link(cfg.group_id, send.topic_thread_id)` when thread set (registry
  lookup by `send.lab_id`).
- `SendService.create_send` posts with `card_caption(send, snapshot,
  expanded=False)` + board keyboard; `_edit_board_card` reads the snapshot
  (`repo.read_snapshot`) and passes snapshot + jump_url; `cancel_send`
  branch unchanged (builds its `card_line` body directly, markup None).
- The old `caption(send, *, show_panel)` becomes UNUSED → delete it; its
  tests repoint: `test_caption_with_largest_panel_fits_1024` (superseded by
  T3's budget test — delete), `test_caption_appends_note_line_when_set` /
  `test_caption_no_note_line_when_absent` (rewritten against
  `card_caption`).
- BLAST-GREP (all `keyboard(`/`caption(` lab call sites, enumerated):
  `send_service.py:113,258`, `board_service.py:187`,
  `tests/.../test_handlers.py:113`, `tests/.../test_render.py:50-110` —
  every one updated in THIS task; `base_caption` stays for
  `cancel_send`/rebuild.

- [ ] **Step 1: failing tests** (extend `test_render.py`)

```python
def test_arrived_board_keyboard_green_url_when_topic_live(make_lab_send):
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    kb = card_keyboard(send, place="board", expanded=False, collected=False,
                       jump_url="https://t.me/c/1/2")
    mavzu = kb.inline_keyboard[0][1]
    assert mavzu.url == "https://t.me/c/1/2" and mavzu.style == "success"
    assert mavzu.callback_data is None


def test_arrived_board_keyboard_blue_callback_without_topic(make_lab_send):
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    kb = card_keyboard(send, place="board", expanded=False, collected=False,
                       jump_url=None)
    mavzu = kb.inline_keyboard[0][1]
    assert mavzu.url is None and mavzu.style == "primary"
    assert LabCardCb.unpack(mavzu.callback_data).act is LabCardAction.TOPIC


def test_topic_place_has_no_mavzu_and_own_toggle_scope(make_lab_send):
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    kb = card_keyboard(send, place="topic", expanded=True, collected=False,
                       jump_url=None)
    (toggle,) = kb.inline_keyboard[0]
    assert LabCardCb.unpack(toggle.callback_data).act is (
        LabCardAction.TOPIC_LIST_HIDE
    )


def test_list_button_goes_green_on_collected(make_lab_send):
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    kb = card_keyboard(send, place="board", expanded=False, collected=True,
                       jump_url=None)
    assert kb.inline_keyboard[0][0].style == "success"


def test_jump_link_strips_supergroup_prefix():
    assert jump_link(-1001234567890, 55) == "https://t.me/c/1234567890/55"
```

- [ ] **Step 2: run — expect FAIL** (ImportError `card_keyboard`)
  `pytest tests/apps/lab/features/board/test_render.py -n 0 -v`
- [ ] **Step 3: implement** render + callbacks; update `board_service`,
  `send_service` and the enumerated test call sites; delete old
  `keyboard()`.
- [ ] **Step 4: run — expect PASS**:
  `pytest tests/apps/lab/ -n auto -q` (board/service/handler suites green).
- [ ] **Step 5: commit** `feat(lab-fix2): unified card keyboards + Mavzu button states (T4)`

**DoD:** every keyboard state per design §4.10/§4.11B; all call sites
compile; suite green. **Risk:** many call sites — the BLAST list above is
exhaustive (grep re-run at Execute:
`grep -rn "keyboard(send" apps/lab tests/apps/lab`). Rollback: revert.

### Task 5: Pinned topic card at `open_topic` + topic toggle + `_sync_card`

**Files:**
- Modify: `apps/lab/services/board_service.py` (`open_topic` create/rebuild
  post FULL card + pin + `set_header_message_id`; new
  `toggle_topic_card(send_id, *, show)`),
  `apps/lab/services/lab_intake_service.py` (DELETE `_ensure_header`;
  `_sync_header` → `_sync_card` editing BOTH captions WITH keyboards),
  `apps/lab/features/board/handlers.py` (handler for
  `TOPIC_LIST_SHOW/TOPIC_LIST_HIDE`)
- Test: `tests/apps/lab/services/test_board_service.py`,
  `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/features/board/test_handlers.py`

**Interfaces:**
- Consumes: `card_caption`/`card_keyboard` (T3/T4);
  `GroupSender.send_photo(..., reply_markup=...)`, `.pin_chat_message`,
  `.edit_message_caption(..., reply_markup=...)` (existing).
- Produces: `BoardService.toggle_topic_card(send_id, *, show: bool) ->
  tuple[str, InlineKeyboardMarkup]`;
  `LabIntakeService._sync_card(send_id, group_id, snapshot)` (replaces
  `_sync_header`; reads `snapshot.header_message_id` = the pinned card id).
- Behaviour: `open_topic` BOTH branches (create + rebuild) post the passport
  photo with `card_caption(send, snapshot, expanded=True)` + topic keyboard,
  pin it (`disable_notification=True`), persist its id via
  `repo.set_header_message_id`. The rebuild no longer goes through
  `topics.rebuild_from_files` (the card IS the one file). The separate
  header message + `_ensure_header` mechanics retire. `_sync_card` edits:
  topic pinned card caption (expanded default) + board card caption
  (collapsed default), EACH with its keyboard (Global constraint: an edit
  without `reply_markup` strips buttons).
- Logging: `lab_topic_card_pinned` (INFO, send_id, message_id, rebuilt).

- [ ] **Step 1: failing tests**

```python
async def test_open_topic_posts_and_pins_card(board_env) -> None:
    board, sender, repo, send_id = board_env
    thread = await board.open_topic(send_id, operator_id=5)
    photo_call = sender.send_photo.call_args
    assert photo_call.kwargs["message_thread_id"] == thread
    assert "⬜" in photo_call.kwargs["caption"]        # expanded by default
    assert photo_call.kwargs["reply_markup"] is not None
    sender.pin_chat_message.assert_awaited_once()
    snap = await repo.read_snapshot(send_id)
    assert snap.header_message_id is not None


async def test_rebuild_restores_current_state_and_repins(board_env) -> None:
    # arrange: prior TOPIC_CREATED event + one filled slot, thread lost
    ...
    await board.open_topic(send_id, operator_id=5)
    caption = sender.send_photo.call_args.kwargs["caption"]
    assert "✅" in caption                              # current marks kept
    sender.pin_chat_message.assert_awaited()


async def test_sync_card_edits_both_captions_with_keyboards(intake_env):
    svc, repo, send_id = intake_env
    snap = await repo.read_snapshot(send_id)
    await svc._sync_card(send_id, group_id=-100, snapshot=snap)
    calls = svc._sender.edit_message_caption.await_args_list
    assert len(calls) == 2                     # pinned card + board card
    assert all(c.kwargs.get("reply_markup") is not None for c in calls)


async def test_topic_toggle_handler_edits_topic_card(mock_bot_env) -> None:
    # click thide on the pinned card -> edit_message_caption on that message
    ...
```

- [ ] **Step 2: run — expect FAIL**
  (`AttributeError: toggle_topic_card` / `_sync_card`)
  `pytest tests/apps/lab/services/test_board_service.py -n 0 -v`
- [ ] **Step 3: implement**; extend `on_list_toggle` (or a sibling handler)
  for the topic scope: `LabCardCb.filter(F.act.in_({TOPIC_LIST_SHOW,
  TOPIC_LIST_HIDE}))` → `board.toggle_topic_card` → `_edit_card`.
- [ ] **Step 4: run — expect PASS**: `pytest tests/apps/lab/ -n auto -q`
  (existing header-message assertions in `test_lab_intake_service.py` /
  `test_intake_regressions.py` updated here: header posts become caption
  edits of the pinned card; `_ensure_header` references removed).
- [ ] **Step 5: commit** `feat(lab-fix2): pinned unified topic card + card sync (T5)`

**DoD:** topic creation/rebuild posts+pins the card; toggles work in both
places; sync edits both captions with keyboards; no `_ensure_header` left.
**Risk:** intake tests coupled to the old header — the enumerated updates
keep assertions on BEHAVIOUR (caption edits), not message shape. Rollback:
revert.

### Task 6: `ToolContext.on_stage` seam [P]

**Files:**
- Modify: `libs/llm/mcp/registry.py` (field), `libs/llm/mcp/tools/read_file.py`
  (invoke `"reading"`), `apps/lab/mcp_tools.py` (invoke `"crosscheck"` in
  `_run_record`)
- Test: `tests/libs/llm/mcp/test_read_file_tool.py` (existing file — extend),
  `tests/apps/lab/test_mcp_tools.py`

**Interfaces:**
- Produces: `ToolContext.on_stage: Callable[[str], None] | None = None`
  (frozen-dataclass field, default None — additive, no construction site
  breaks; registry stays project-import-free — plain `Callable`).
  Stage vocabulary consumed by Task 7: `"reading"`, `"crosscheck"`.

- [ ] **Step 1: failing tests**

```python
async def test_read_file_fires_reading_stage(reader_ctx) -> None:
    stages: list[str] = []
    ctx = dataclasses.replace(reader_ctx, on_stage=stages.append)
    await _run({"prompt": "read it"}, ctx)
    assert stages == ["reading"]


async def test_record_analysis_fires_crosscheck_stage(record_ctx) -> None:
    stages: list[str] = []
    ctx = dataclasses.replace(record_ctx, on_stage=stages.append)
    await _run_record(_valid_args(), ctx)
    assert stages == ["crosscheck"]
```

- [ ] **Step 2: run — expect FAIL** (`on_stage` unexpected field)
- [ ] **Step 3: implement** — first line of each tool run:
  `if ctx.on_stage is not None: ctx.on_stage("reading")` (resp.
  `"crosscheck"` before the service call). Brains see nothing (schemas
  untouched — design grill §5.6).
- [ ] **Step 4: run — expect PASS** + drift-lock
  `pytest tests/libs/llm/mcp/ tests/apps/lab/test_mcp_tools.py -n 0 -v`
- [ ] **Step 5: commit** `feat(lab-fix2): ToolContext.on_stage seam (T6)`

**DoD:** both tools report their stage; `None` context unaffected. Rollback:
revert.

### Task 7: `intake_file` restructure — §4.11а + §4.11б-J1 + mig lab/006

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py`,
  `apps/lab/repositories/lab_repo.py`,
  `apps/lab/services/intake_queue_poller.py`,
  `apps/lab/features/board/handlers.py` (`source_message_id` pass-through),
  `apps/lab/features/board/templates.py` (ladder + download lines),
  `apps/lab/providers/intake.py` (inject `FilesRepository` +
  `LabOperatorPool`)
- Create: `db/migrations/lab/006_queue_processing_claim.sql`
- Test: `tests/apps/lab/repositories/test_lab_repo_intake.py`,
  `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/services/test_intake_poller.py`,
  `tests/apps/lab/services/test_intake_regressions.py` (pins stay green),
  `tests/libs/test_migrate_fresh_db.py` (count 33),
  `tests/apps/lab/features/board/test_templates.py` (UZ branches)

**Interfaces (produced):**

```python
# lab_repo.py
type QueueStatus = Literal["queued", "processing", "done", "dead"]

async def enqueue(..., status: QueueStatus = "queued") -> int  # INSERT + status
async def redue(queue_id, *, next_attempt_at, category) -> None
    # SET next_attempt_at=$2, category=$3, status='queued'  (J1)
async def claim_due(...)  # WHERE status IN ('queued','processing')
@dataclass QueueRow: + status: QueueStatus, next_attempt_at: datetime

# lab_intake_service.py
PROCESSING_DEADLINE_S = 900          # JOURNAL_GRACE_S deleted
DOWNLOAD_RETRY_ATTEMPTS = 3
DOWNLOAD_RETRY_TIMEOUT_S = 10.0
async def intake_file(..., source_message_id: int | None = None, ...) -> bool
async def edit_reply(group_id: int, reply_id: int, text: str) -> None  # poller
LabIntakeService.__init__(..., files: FilesRepository,
                          operator_pool: LabOperatorPool, ...)

# templates.py
BoardTemplates.ladder_stage(stage: Literal["received","waiting",
                                           "reading","crosscheck"]) -> str
    # {"received": "📥", "waiting": "⏳", "reading": "👀", "crosscheck": "🧾"}
BoardTemplates.download_retrying() -> str
    # _t(ru="⚠️ Не удалось загрузить, попробую ещё раз",
    #    uz="⚠️ Yuklab ololmadim, yana urinib ko'raman")
BoardTemplates.dead_letter_line() -> str
    # _t(ru="⚠️ Не удалось обработать — пришлите этот файл ещё раз",
    #    uz="⚠️ Yuklab bo'lmadi — shu faylni qayta yuboring")
```

Retire `uploading()/recognizing()/video_uploading()/video_checking()`
(usage sites enumerated: `lab_intake_service.py:349-351`,
`tests/.../test_templates.py:44-45` — updated here).

**New `intake_file` order (full contract — the executor implements exactly
this; today's steps 1–5 reordered):**

1. `attempt == 0` → `queue_id = enqueue(send_id, file_id, file_kind,
   thread_id, reply_message_id=None, category="transient",
   next_attempt_at=now_tashkent() + timedelta(seconds=PROCESSING_DEADLINE_S),
   status="processing")` — FIRST OF ALL, before download (only Postgres can
   fail before it). `logger.info("lab_intake_journaled", queue_id=...)`.
2. `📥` immediately: `reply_id = await self._ensure_reply(group_id,
   thread_id, reply_id, text=BoardTemplates.ladder_stage("received"),
   reply_to=source_message_id)`; `set_queue_reply(queue_id, reply_id)`.
   `_ensure_reply` gains `reply_to: int | None = None` → when sending a NEW
   reply passes `ReplyParameters(message_id=reply_to,
   allow_sending_without_reply=True)` (T1).
3. Download inside the stamina mini-retry:

```python
try:
    async for attempt_ctx in stamina.retry_context(
        on=TelegramNetworkError,
        attempts=DOWNLOAD_RETRY_ATTEMPTS,
        timeout=DOWNLOAD_RETRY_TIMEOUT_S,
    ):
        with attempt_ctx:
            file = await self._bot.get_file(file_id)
            ...  # existing video/photo path split + bot.download
except (TelegramNetworkError, VideoExtractError) as exc:
    await self._on_download_failure(
        group_id, reply_id, queue_id, error=str(exc)
    )
    return False
```

   `_on_download_failure`: edit reply → `download_retrying()`; if
   `queue_id is not None` → `redue(queue_id, next_attempt_at=now +
   retry_seconds("transient"), category="transient")`;
   `logger.warning("lab_intake_download_failed", error=...)`. (On a poller
   re-run `queue_id is None` → returning False makes the poller bump/dead.)
4. Idempotent capture (clarify C8): `existing = await
   self._files.by_telegram_file_id(file_id)`; `None` → capture as today;
   else skip + `logger.info("lab_intake_capture_skipped",
   has_gs_uri=existing.gs_uri is not None)` (NULL gs_uri repaired by the
   hourly `gcs-reupload` job). The `attempt == 0` capture gate DIES.
5. `⏳` only when contended: `if self._operator_pool.slot().locked(): await
   self._edit(group_id, reply_id, ladder_stage("waiting"))`.
6. Operator run with the stage hook: `_run_operator(...,
   on_stage=self._make_stage_hook(group_id, reply_id))`;
   `_make_stage_hook` returns a sync callback mapping
   `{"reading": "👀", "crosscheck": "🧾"}` → fire-and-forget
   `asyncio.create_task(self._edit(...))` held in a service-level
   `self._stage_tasks: set[asyncio.Task[None]]` with
   `add_done_callback(discard)` (async-python-patterns; edits coalesce in
   the sender). Unknown stage → ignored. `_run_operator` threads it into
   `ToolContext(on_stage=...)` (T6).
7. Trail/verdict/no-trail/error branches unchanged from fix-1 (verdict edit,
   `_sync_card` (T5), `final_check` + `mark_done` — reworked by T9);
   `HeaderAnimator` start/stop lines and the `finally` `animator.stop` are
   GONE (class deleted in this task together with `_ANIM_INTERVAL` and the
   `with_dots` import — `apps/lab/features/board/intake_render.py:69-120`).

**Poller changes:** `claim_due` rows carry `status` + `next_attempt_at`;
`row.status == "processing"` → `logger.info("lab_intake_rescued",
queue_id=row.id, overdue_s=int((now - row.next_attempt_at).total_seconds()))`
(a crash rescue, distinguishable from floods). Dead-letter branch
additionally edits the reply: `if row.reply_message_id is not None: await
intake.edit_reply(cfg.group_id, row.reply_message_id,
BoardTemplates.dead_letter_line())` — the dead path is never silent toward
the lab (ERROR log unchanged).

**Migration `db/migrations/lab/006_queue_processing_claim.sql`:**

```sql
-- fix-2 §4.11б J1: attempt-0 rows are born 'processing' (deadline 900 s);
-- the claim predicate widens, so the partial index must match it.
DROP INDEX IF EXISTS call_bot.lab_intake_queue_due;
CREATE INDEX IF NOT EXISTS lab_intake_queue_due
    ON call_bot.lab_intake_queue (next_attempt_at)
    WHERE status IN ('queued', 'processing');
```

Bump `tests/libs/test_migrate_fresh_db.py:77` → `assert applied == 33` with
comment `# 19 call_bot + 3 potential + 6 lab + 5 conduit`.

**BLAST-GREP (LabIntakeService construction sites — ctor gains `files` +
`operator_pool`):** `apps/lab/providers/intake.py:82`,
`tests/apps/lab/services/conftest.py:148`,
`tests/apps/lab/services/test_intake_collected_sink.py:65`,
`tests/apps/lab/e2e/test_intake_flow.py:131` — ALL updated in this task
(`FilesRepository` is already APP-resolvable via the files provider;
conftest uses `AsyncMock(spec=FilesRepository)` with
`by_telegram_file_id.return_value = None`).

- [ ] **Step 1: failing tests** (key fixtures; full AAA in test files)

```python
# repo: THE RACE PIN (§4.11б test 1) — tests/apps/lab/repositories/
async def test_processing_row_invisible_until_deadline(repo, send_id):
    qid = await repo.enqueue(
        send_id=send_id, file_id="f1", file_kind="photo", thread_id=7,
        reply_message_id=None, category="transient",
        next_attempt_at=now_tashkent() + timedelta(seconds=900),
        status="processing",
    )
    assert await repo.claim_due(
        now=now_tashkent() + timedelta(seconds=300)) == []
    rows = await repo.claim_due(now=now_tashkent() + timedelta(seconds=901))
    assert [r.id for r in rows] == [qid] and rows[0].status == "processing"


async def test_redue_flips_processing_to_queued(repo, send_id):
    qid = await repo.enqueue(..., status="processing", ...)
    await repo.redue(qid, next_attempt_at=now_tashkent(),
                     category="transient")
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(seconds=1))
    assert row.status == "queued"


# service: download failure closure (§4.11а test 1/3-ish, unit level)
async def test_download_failure_edits_ladder_and_redues(intake_env):
    svc, repo, send_id = intake_env
    svc._bot.get_file.side_effect = TelegramNetworkError(
        method=..., message="timeout")
    ok = await svc.intake_file(send_id=send_id, file_id="f1",
                               file_kind="photo", group_id=-100,
                               thread_id=7, operator_id=5,
                               source_message_id=333)
    assert ok is False
    texts = [c.args[2] for c in svc._sender.edit_message_text.await_args_list]
    assert BoardTemplates.download_retrying() in texts
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(seconds=61))
    assert row.status == "queued"          # redued, claimable at 60 s not 900


# service: capture-probe idempotence (§4.11а test 2)
async def test_recapture_skipped_when_files_row_exists(intake_env):
    svc, repo, send_id = intake_env
    svc._files.by_telegram_file_id.return_value = _file_record(gs_uri="gs://x")
    await svc.intake_file(send_id=send_id, file_id="f1", file_kind="photo",
                          group_id=-100, thread_id=7, operator_id=5)
    svc._capture.capture.assert_not_awaited()


# service: mini-retry resolves inline (§4.11а test 4)
async def test_network_blips_resolve_without_redue(intake_env):
    svc, repo, send_id = intake_env
    good = _tg_file("path.bin")
    svc._bot.get_file.side_effect = [
        TelegramNetworkError(method=..., message="blip"),
        TelegramNetworkError(method=..., message="blip"),
        good,
    ]
    with stamina.set_testing(True, attempts=3):
        ok = await svc.intake_file(...)
    assert ok is True
    assert await repo.claim_due(
        now=now_tashkent() + timedelta(seconds=901)) == []   # row done


# service: ladder anchors the reply on the file message
async def test_ladder_reply_anchored_on_source_message(intake_env):
    ...
    rp = svc._sender.send_message.await_args.kwargs["reply_parameters"]
    assert rp.message_id == 333 and rp.allow_sending_without_reply is True


# service: stage hook edits 👀 then 🧾 (drained)
async def test_stage_hook_edits_reading_and_crosscheck(intake_env): ...


# poller: crash rescue (§4.11б test 2)
async def test_poller_rescues_overdue_processing_row(poller_env, caplog): ...
# poller: dead-letter edits the reply (§4.11а test 3)
async def test_dead_letter_edits_reply_to_resend_line(poller_env): ...
```

- [ ] **Step 2: run — expect FAIL** (`enqueue() got unexpected keyword
  'status'`; `source_message_id` unexpected; templates missing)
  `pytest tests/apps/lab/repositories/test_lab_repo_intake.py tests/apps/lab/services/test_lab_intake_service.py -n 0 -v`
- [ ] **Step 3: implement** repo → migration → templates → service → poller
  → providers/conftest ctor updates (in that order; run the repo tests after
  the migration lands — the per-worker template DB rebuilds automatically).
- [ ] **Step 4: run — expect PASS** incl. the F-C7/false-Dublikat pins:
  `pytest tests/apps/lab/ tests/libs/test_migrate_fresh_db.py -n auto -q`
- [ ] **Step 5: commit** `feat(lab-fix2): journal-first-of-all processing intake + ladder (T7)`

**DoD:** §4.11а tests 1–4 + §4.11б tests 1–3 green; F-C7/F-C4 pins
(`test_intake_regressions.py`) green UNCHANGED; drift count 33; no
`HeaderAnimator`/`JOURNAL_GRACE_S` symbol remains
(`grep -rn "HeaderAnimator\|JOURNAL_GRACE_S" apps/ tests/` → only
git history). **Risk:** biggest task — sequenced inside as repo→service→
poller with intermediate runs; rollback = revert (migration 006 is
index-only, safe to leave applied on dev).

### Task 8: §4.11б-J2 — same-file re-record is idempotent [P]

**Files:**
- Modify: `apps/lab/services/slotting.py`
- Test: `tests/apps/lab/services/test_slotting.py`

**Interfaces:** none new — behaviour of `apply_slotting` only.

- [ ] **Step 1: failing tests** (RED-PROVED at Plan: probe run
  `accepted → duplicate` today)

```python
def test_same_file_rerecord_is_accepted_not_duplicate(base_snapshot):
    snap, inp = _filled_once(base_snapshot)           # f1 fills slot amh
    snap2, verdict = apply_slotting(snap, inp, today=TODAY,
                                    operator_id=1, now=NOW)
    assert verdict is FileVerdict.ACCEPTED
    assert snap2.slots == snap.slots                  # state unchanged
    assert snap2.trail[-1].verdict is FileVerdict.ACCEPTED


def test_different_file_same_or_older_stays_duplicate(base_snapshot):
    snap, inp = _filled_once(base_snapshot)
    other = dataclasses.replace(inp, file_id="f2")    # same form_date
    _, verdict = apply_slotting(snap, other, today=TODAY,
                                operator_id=1, now=NOW)
    assert verdict is FileVerdict.DUPLICATE           # real-dup pin
```

- [ ] **Step 2: run — expect FAIL** (first test: `duplicate`)
  `pytest tests/apps/lab/services/test_slotting.py -n 0 -k rerecord -v`
- [ ] **Step 3: implement** — in the slot loop, BEFORE the `_is_newer`
  check:

```python
if slot.filled and slot.file_id == inp.file_id:
    # §4.11б J2: a re-run of the file that made this fill is idempotent —
    # count it filled, rewrite nothing («Дубликат» = a DIFFERENT file).
    filled_any = True
    continue
```

- [ ] **Step 4: run — expect PASS**
  `pytest tests/apps/lab/services/test_slotting.py -n 0 -v`
- [ ] **Step 5: commit** `fix(lab-fix2): same-file re-record idempotent, no false Dublikat (T8)`

**DoD:** both tests green; existing slotting suite untouched. Rollback:
revert.

### Task 9: H1 `final_check` surfacing + H2 `_report_collected` replay

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py`,
  `apps/lab/services/intake_queue_poller.py`,
  `apps/lab/models/snapshot.py` (`collected_reported: bool = False`),
  `apps/lab/models/enums.py` (`COLLECTED_REPORTED = "collected_reported"`)
- Test: `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/services/test_intake_collected_sink.py`,
  `tests/apps/lab/services/test_intake_poller.py`

**Interfaces (produced):**

```python
async def final_check(send_id, *, group_id, operator_id) -> str  # "" = ok

@dataclass(frozen=True, slots=True)
class RepaintOutcome:
    repainted: bool
    final_check_error: str = ""

async def repaint_from_trail(...) -> RepaintOutcome
```

**Behaviour:**
- `final_check` on `error_text`: `classified = ClaudeBannerTemplates.
  classify_error(error_text)` → `await self._throttled_error_topic(
  classified, error_text)` (ERROR via the `log_claude_error` choke point →
  error topic; the old `logger.warning("lab_final_check_error")` dies) →
  return `error_text`.
- `intake_file` after-record branch: `fc_error = ""`; when complete & not
  collected → `fc_error = await self.final_check(...)`; if `fc_error` and
  `queue_id is not None` → `redue(queue_id, next_attempt_at=now +
  retry_seconds(category), category=…)` and do NOT `mark_done`; the poller's
  later claim finds the trail → repaint → re-attempts `final_check`.
  Return `not fc_error` (a poller re-run reports unresolved → bump →
  bounded by `MAX_ATTEMPTS` dead-letter, per H1).
- Poller: `outcome = await intake.repaint_from_trail(...)`; `not
  outcome.repainted` → intake path as today; `outcome.repainted and not
  outcome.final_check_error` → `mark_done`; else → bump/dead
  (`logger.info("lab_intake_retry", outcome="final_check_failed")`).
- H2 `_report_collected`: except narrows to `(asyncpg.PostgresError,
  asyncpg.InterfaceError, ConnectionError, TimeoutError)` — bugs
  (`KeyError` in the deviations build) PROPAGATE. On sink success, persist
  the flag:

```python
def flag(snap: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
    new = snap.model_copy(update={"collected_reported": True})
    return new, [(LabEventType.COLLECTED_REPORTED, {}, None)]

await self._repo.apply_to_snapshot(send_id, flag)
```

- `mark_collected`: freshly collected → report as today; `already_collected`
  and `not snapshot.collected_reported` → re-report (the H2 replay); the
  mutate captures the snapshot for both branches.

- [ ] **Step 1: failing tests**

```python
async def test_final_check_error_redues_not_done(intake_env, caplog): ...
    # operator stub: records trail on file turn, errors on final_check turn
    # assert: queue row claimable at retry_seconds, NOT done;
    #         "lab_intake_error" at ERROR in caplog
async def test_poller_rerun_after_fc_failure_collects(poller_env): ...
    # healthy operator on re-run -> collected, header green, row done
async def test_repaint_reports_fc_error_and_poller_bumps(poller_env): ...
async def test_sink_failure_keeps_flag_false_then_replays(collected_env): ...
    # sink raises ConnectionError once -> collected_reported False;
    # second mark_collected (already_collected) -> sink called again -> True
async def test_deviations_bug_propagates_not_swallowed(collected_env): ...
    # snapshot_deviations monkeypatched to raise KeyError -> pytest.raises
```

- [ ] **Step 2: run — expect FAIL** (`RepaintOutcome` missing;
  `collected_reported` unknown field; KeyError currently swallowed)
- [ ] **Step 3: implement** (snapshot field is additive — old jsonb parses
  via the default, database.md §20).
- [ ] **Step 4: run — expect PASS**
  `pytest tests/apps/lab/services/ -n auto -q`
- [ ] **Step 5: commit** `fix(lab-fix2): H1 final_check surfacing + H2 collected-report replay (T9)`

**DoD:** design §4.15 H1/H2 tests verbatim-covered; no silently
un-collected send possible; bugs propagate. Rollback: revert.

### Task 10: [📂 Mavzu] handler + sweep repaint + transient post removal

**Files:**
- Modify: `apps/lab/features/board/handlers.py` (`on_topic` rework),
  `apps/lab/services/board_service.py` (`refresh_board_keyboard`),
  `scheduled_jobs.py` (sweep `on_deleted` repaint),
  `apps/lab/features/board/templates.py` (DELETE `topic_ready`,
  `open_topic`), `libs/templates/topic_group.py` (add `topic_opened`,
  `flood_wait`)
- Test: `tests/apps/lab/features/board/test_handlers.py`,
  `tests/apps/lab/services/test_board_service.py`,
  `tests/apps/lab/scenarios/test_lab_sweep_job.py`,
  `tests/libs/templates/test_topic_group.py` (existing — extend with the
  two new methods' UZ branches)

**Interfaces:**
- Produces: `BoardService.refresh_board_keyboard(send_id: int) -> None`
  (get send → cfg → `card_keyboard(..., jump_url=jump_link(...) if
  send.topic_thread_id else None, has_topic=...)` →
  `sender.edit_message_reply_markup`; missing `board_message_id` → WARNING
  `lab_board_card_missing_id` as elsewhere).
- `TopicGroupTemplates.topic_opened()` → `_t(ru="Топик открыт",
  uz="Mavzu ochildi")`; `TopicGroupTemplates.flood_wait(seconds: int)` →
  `_t(ru=f"Слишком часто — попробуйте через {seconds} секунд",
  uz=f"Juda tez-tez — {seconds} soniyadan keyin qayta urinib ko'ring")`.

**Handler contract** (handlers.md §12 decorator order `@router` → `@flags`
→ `@inject`):

```python
@router.callback_query(LabCardCb.filter(F.act == LabCardAction.TOPIC))
@flags.callback_answer(pre=False)
@inject
async def on_topic(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    board: FromDishka[BoardService],
) -> None:
    data = LabCardCb.unpack(_data(callback))
    assert callback.from_user is not None
    force_uz()
    try:
        await board.open_topic(data.sid, operator_id=callback.from_user.id)
    except TelegramRetryAfter as e:  # defensive: sender normally absorbs
        callback_answer.text = TopicGroupTemplates.flood_wait(e.retry_after)
        return
    await board.refresh_board_keyboard(data.sid)   # 🔵 -> 🟢 repaint
    callback_answer.text = TopicGroupTemplates.topic_opened()
```

The transient «топик готов» post, its URL-button block, and
`schedule_delete` import are DELETED (the flood source disappears —
design §4.10). A toast that outlives the ~10–15 s answer window dies with
«query is too old» inside `CallbackAnswerMiddleware` — quiet, per the §4.3
retry-branch pattern already shipped in fix-1 (accepted edge, design §4.10).

**Sweep:** in `scheduled_jobs._run_lab_topic_sweep_once`, `on_deleted`
becomes an async closure: `await repo.mark_topic_swept(sid)` then `await
board.refresh_board_keyboard(sid)` (resolve `BoardService` in the same
request scope) — a green link never points at a swept topic; log
`lab_board_keyboard_repainted` (INFO, send_id) inside
`refresh_board_keyboard`.

- [ ] **Step 1: failing tests**

```python
async def test_topic_click_opens_repaints_and_toasts(mock_env): ...
    # click 📂 (blue) -> open_topic awaited; edit_message_reply_markup on the
    # board card carries a URL button; callback_answer.text == topic_opened()
async def test_topic_click_flood_toasts_retry_seconds(mock_env): ...
    # board.open_topic raises TelegramRetryAfter(17) -> text mentions "17"
async def test_no_transient_topic_ready_post(mock_env): ...
    # sender.send_message NOT called by on_topic (grep-level: templates gone)
async def test_sweep_repaints_board_keyboard(sweep_env): ...
    # after sweep on_deleted: edit_message_reply_markup with callback (blue)
def test_topic_group_templates_uz_branch(): ...
```

- [ ] **Step 2: run — expect FAIL**
- [ ] **Step 3: implement**; delete the two templates + their test lines.
- [ ] **Step 4: run — expect PASS**
  `pytest tests/apps/lab/ tests/libs/templates/ -n auto -q`
- [ ] **Step 5: commit** `feat(lab-fix2): Mavzu green/blue button + sweep repaint (T10)`

**DoD:** first press creates + repaints 🟢 + toast; second press is a pure
URL jump (no bot involvement); sweep repaints 🟢→🔵; zero transient posts.
Rollback: revert.

### Task 11: Girl-topic titles + program icons

**Files:**
- Modify: `apps/lab/features/board/render.py` (`topic_title` new signature,
  `short_name`, `TITLE_MAX = 128`, `STATUS_GLYPH`),
  `apps/lab/repositories/lab_repo.py` (`manager_pseudonym`),
  `libs/topics/topic_service.py` (`ensure_personal_topic(...,
  icon_custom_emoji_id: str | None = None)` → threads into
  `create_forum_topic`), `apps/lab/services/board_service.py` (create wiring
  + icon), `apps/lab/services/send_service.py` (rename wiring +
  NOT_MODIFIED quiet)
- Test: `tests/apps/lab/features/board/test_render.py`,
  `tests/apps/lab/repositories/test_lab_repo_intake.py` (or a new
  `test_lab_repo_title.py`), `tests/libs/topics/test_topic_service.py`,
  `tests/apps/lab/services/test_send_service.py`,
  `tests/apps/lab/services/test_board_service.py`

**Interfaces (produced):**

```python
STATUS_GLYPH: dict[LabSendStatus, str]
# ANNOUNCED "⏳" · ARRIVED "✅" · NO_SHOW "❌" · CANCELLED "❌"
# (same dictionary family as the card states — topic list & card agree)

def short_name(full: str) -> str
# "Rahmonova Oygul Anvarovna" -> "Rahmonova O.A."  (first token = surname,
# following tokens -> initials; single token -> as-is)

def topic_title(send: LabSend, *, passport_name: str | None,
                manager: str | None) -> str
# f"{glyph} {short_name(passport_name)} ({manager})", clamped to TITLE_MAX;
# passport_name None -> format_day_month(send.created_at.date()) name part
# (clarify C10); manager None -> no parenthetical

# lab_repo.py
async def manager_pseudonym(self, send_id: int) -> str | None
# SELECT m.pseudonym FROM call_bot.lab_sends s
# JOIN call_bot.contacts c ON c.id = s.contact_id
# JOIN call_bot.managers m ON m.telegram_id = c.assigned_to WHERE s.id=$1
```

- Icons: `PROGRAM_TOPIC_ICON` (new dict in `render.py`, added here):
  `{SURROGATE: "5386609083400856174", SURROGATE_DONOR: "5386609083400856174",
  DONOR: "5377675010259297233"}` (🤰/🤰/👶 — live-probed ids; set at
  creation, never changed by status). `BoardService.open_topic` passes
  `icon_custom_emoji_id=PROGRAM_TOPIC_ICON[send.program]` +
  `name=topic_title(send, passport_name=snap.passport_name,
  manager=await repo.manager_pseudonym(send_id))`.
- Renames: `SendService.mark_came` (and NO-SHOW has no live topic — delete
  path; CANCELLED deletes too — so arrival is the only live rename) builds
  the same title; the `edit_forum_topic` call OMITS `icon_custom_emoji_id`
  (None); a `TelegramBadRequest` whose message contains `"not modified"` →
  `logger.debug("lab_topic_rename_noop")`, other members of `_EDIT_ERRORS`
  → warning as today. Log `lab_topic_renamed` (INFO, send_id, title) on
  success.
- Rebuild after sweep/no-show reassembles title+icon+pinned card from state
  (open_topic create path already does — `ensure_personal_topic` receives
  icon on every create).

- [ ] **Step 1: failing tests**

```python
@pytest.mark.parametrize(("status", "glyph"), [
    (LabSendStatus.ANNOUNCED, "⏳"), (LabSendStatus.ARRIVED, "✅"),
    (LabSendStatus.NO_SHOW, "❌"), (LabSendStatus.CANCELLED, "❌"),
])
def test_topic_title_glyph_name_manager(make_lab_send, status, glyph):
    send = make_lab_send(status=status)
    title = topic_title(send, passport_name="Rahmonova Oygul Anvarovna",
                        manager="Aynura")
    assert title == f"{glyph} Rahmonova O.A. (Aynura)"


def test_topic_title_clamps_128_and_survives_missing_parts(make_lab_send):
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    assert len(topic_title(send, passport_name="R" * 300,
                           manager=None)) <= 128
    dated = topic_title(send, passport_name=None, manager=None)
    assert dated.startswith("✅ ")            # date fallback, no "()" litter


async def test_manager_pseudonym_join(repo, seeded_send_with_contact):
    assert await repo.manager_pseudonym(seeded_send_with_contact) == "Aynura"


async def test_create_passes_program_icon(board_env): ...
    # DONOR send -> create_forum_topic icon_custom_emoji_id == 👶 id
async def test_rename_only_omits_icon_and_noop_is_quiet(send_env): ...
async def test_ensure_personal_topic_threads_icon(topic_env): ...
```

- [ ] **Step 2: run — expect FAIL** (signature/method missing)
- [ ] **Step 3: implement** (`ensure_personal_topic` param is additive —
  the 13 existing call sites in `tests/libs/topics/test_topic_service.py`
  + 2 in `board_service.py` compile unchanged).
- [ ] **Step 4: run — expect PASS**
  `pytest tests/apps/lab/ tests/libs/topics/ -n auto -q`
- [ ] **Step 5: commit** `feat(lab-fix2): girl-topic titles + program icons (T11)`

**DoD:** titles `⏳/✅/❌ Фамилия И.О. (Manager)`, NO counter, rename only on
status change; icons by program at creation. Rollback: revert.

### Task 12: 👶 replaces 🥚 everywhere + drift-lock [P]

**Files:**
- Modify: `apps/lab/features/board/render.py::program_emoji` (per-program:
  SURROGATE `"🤰"`, SURROGATE_DONOR `"🤰👶"`, DONOR `"👶"`),
  `apps/potential/features/potential_pipeline/render/list_view.py:63-64`
  (`"🤰🥚"→"🤰👶"`, `"🥚"→"👶"`),
  `apps/potential/services/report/templates/summary.py:61-62`,
  `apps/potential/services/report/templates/detail.py:30,32`,
  `apps/potential/services/report/enums.py:58-59` (comments)
- Create: `tests/test_no_egg_emoji.py` (repo-wide drift-lock)
- Test: existing render/report template tests updated (UZ branches keep
  passing with 👶)

- [ ] **Step 1: failing drift-lock**

```python
"""Owner 2026-07-06: 👶 replaces 🥚 EVERYWHERE (one visual language)."""
from pathlib import Path


def test_no_egg_emoji_in_code() -> None:
    offenders = [
        f"{p}:{n}"
        for root in ("apps", "libs")
        for p in Path(root).rglob("*.py")
        for n, line in enumerate(p.read_text().splitlines(), start=1)
        if "🥚" in line
    ]
    assert offenders == [], "\n".join(offenders)
```

- [ ] **Step 2: run — expect FAIL** (lists the 8 known sites)
  `pytest tests/test_no_egg_emoji.py -n 0 -v`
- [ ] **Step 3: implement** the replacements (incl. `program_emoji`
  per-program dict retiring the LAB1 one-glyph placeholder); update
  affected assertion strings in potential/report/lab tests
  (`grep -rn "🥚" tests/` to enumerate at Execute).
- [ ] **Step 4: run — expect PASS**
  `pytest tests/test_no_egg_emoji.py tests/apps/potential/ tests/apps/lab/ -n auto -q`
- [ ] **Step 5: commit** `feat(lab-fix2): baby emoji replaces egg everywhere (T12)`

**DoD:** zero 🥚 in `apps/`+`libs/` code; per-program lab glyphs. Note for
the hand-off (owner proposal, clarify C16): WA1/WA2 design DOCS still
specify 🥚 badges — flag, don't edit.

### Task 13: `run_once` — static placeholder in groups [P]

**Files:**
- Modify: `libs/llm/engine/claude_runner.py`
- Test: `tests/libs/llm/engine/test_claude_runner.py`

**Interfaces:** `run_once` behaviour: `chat_id < 0` → placeholder posted
once, NO `_animate` task (design §4.11а «no-dots rule extends to the Q&A
placeholder»; manager-DM animation untouched).

- [ ] **Step 1: failing test** (RED-PROVED at Plan: probe showed 2 tick
  edits in a group today)

```python
async def test_run_once_group_placeholder_is_static() -> None:
    bot, mgr = _bot_and_manager(stream_delay=3.5)   # > two anim ticks
    text, err = await run_once(bot, -1001234, mgr, "P",
                               message_thread_id=55)
    assert text == "answer" and err is None
    bot.edit_message_text.assert_not_awaited()      # zero tick edits
    bot.delete_message.assert_awaited_once()        # replaced by the answer
```

- [ ] **Step 2: run — expect FAIL** (2 edits observed)
  `pytest tests/libs/llm/engine/test_claude_runner.py -k group_placeholder -n 0 -v`
- [ ] **Step 3: implement**

```python
anim: asyncio.Task[None] | None = None
if chat_id >= 0:  # groups are negative — no tick edits on the 20/min budget
    anim = asyncio.create_task(...)
```

and guard the `finally` (`if anim is not None: ...`).
- [ ] **Step 4: run — expect PASS** + the whole runner file (DM animation
  tests `test_animation_phase1/phase2` stay green — positive chat ids).
- [ ] **Step 5: commit** `fix(lab-fix2): static Q&A placeholder in group topics (T13)`

**DoD:** group placeholders render once; DM animation untouched. Rollback:
revert.

### Task 14: H4 — queue closed sets typed

**Files:**
- Modify: `apps/lab/repositories/lab_repo.py` (export `QueueCategory`,
  `FileKind`; use in `QueueRow`/`enqueue`/`redue`),
  `apps/lab/services/intake_queue_poller.py` (`_MIME_BY_KIND:
  dict[FileKind, str]`, `retry_seconds(category: QueueCategory)`),
  `apps/lab/services/lab_intake_service.py` (`intake_file(file_kind:
  FileKind, ...)`; `_on_failure` category local),
  `apps/lab/features/board/handlers.py` (`_extract_file` return
  `tuple[str, FileKind, str]`)
- Test: mypy strict is the test (design H4: «the drift IS the type check»).

**Interfaces (produced):**

```python
type QueueCategory = Literal["transient", "credit_limit"]
type FileKind = Literal["photo", "document", "video"]
# QueueStatus already landed in T7
```

`_run_operator`'s `file_kind` stays `str` (clarify C18 — carries
`"final_check"`/`"video"` pseudo-kind prompts).

- [ ] **Step 1: apply the types** (no failing unit test — the RED state is
  mypy on a deliberate probe: annotate then run).
- [ ] **Step 2: verify**
  Run: `uv run mypy apps/lab libs/telegram --strict 2>&1 | tail -5`
  Expected: `Success: no issues found` (same scope as the fix-1 baseline).
- [ ] **Step 3: fast suite** `pytest tests/apps/lab/ -n auto -q` → green.
- [ ] **Step 4: commit** `refactor(lab-fix2): H4 queue Literals through the write path (T14)`

**DoD:** mypy proves write side matches read side; zero runtime change.

### Task 15: DROP `lab_partners.panel` + cleanup

**Files:**
- Create: `db/migrations/call_bot/021_drop_lab_partners_panel.sql`
- Modify: `apps/lab/config.py` (drop `LabConfig.panel` + mapping line),
  `apps/lab/repositories/lab_partners_repo.py` (drop `LabPartner.panel` +
  SELECT column), `tests/libs/test_migrate_fresh_db.py` (count 34)
- Test fixtures (path-grep enumerated, `\bpanel=` + SQL INSERT columns —
  16 files): `tests/apps/lab/test_config.py` (×2),
  `tests/apps/lab/e2e/test_intake_flow.py`,
  `tests/apps/lab/e2e/test_lab_dialog_e2e.py`,
  `tests/apps/lab/features/board/test_handlers.py`,
  `tests/apps/lab/features/board/test_operator_gate.py`,
  `tests/apps/lab/features/board/test_setup.py` (dict key),
  `tests/apps/lab/features/dialog/test_lab_dialog.py`,
  `tests/apps/lab/scenarios/test_lab_wiring_smoke.py` (×2),
  `tests/apps/lab/scenarios/conftest.py` (SQL INSERT),
  `tests/apps/lab/scenarios/test_lab_sweep_job.py` (SQL INSERT),
  `tests/apps/lab/providers/test_lab_providers.py` (dict key),
  `tests/apps/lab/repositories/test_lab_partners_repo.py` (SQL INSERT +
  `rows[0].panel` assert), `tests/apps/lab/services/*` (conftest ×2 +
  board/cancel/deliver/intake_poller/intake_regressions/lab_intake_service
  ×5/lab_intake_video ×3/send_service ×2/slotting_provenance/
  topic_sweep_source/slotting ×4 — the `LabConfig(panel=…)` kwarg),
  `tests/apps/potential/scenarios/test_producer_dialog_e2e.py` (SQL),
  `tests/apps/potential/services/test_identity_search.py` (SQL ×2)

**Migration:**

```sql
-- fix-2 §4.13: dead column (written only as default '', never consumed).
-- Safe single-deploy: deployed prod predates lab_partners entirely (the
-- big-bang is unshipped); dev code stops reading in this same change
-- (database.md #19 two-deploy rule not triggered — verified: the ONLY
-- readers are LabPartner/LabConfig, both dropped here).
ALTER TABLE call_bot.lab_partners DROP COLUMN IF EXISTS panel;
```

- [ ] **Step 1: failing state** — apply code changes (config + repo) FIRST;
  run `pytest tests/apps/lab/test_config.py -n 0 -v` → FAIL
  (`unexpected keyword 'panel'`) — proves fixtures really pin the column.
- [ ] **Step 2: sweep the enumerated fixtures** (delete the kwarg / SQL
  column + value / the `.panel` assert), add the migration, bump the count
  drift-lock → `assert applied == 34` with comment
  `# 20 call_bot + 3 potential + 6 lab + 5 conduit`.
- [ ] **Step 3: verify** `pytest tests/apps/lab/ tests/apps/potential/ tests/libs/test_migrate_fresh_db.py -n auto -q`
  Expected: green; plus `grep -rn "\bpanel\b" apps/lab/ | grep -v show_panel
  | grep -v panel_item | grep -v panel_block | grep -v in_panel` → zero
  code hits.
- [ ] **Step 4: commit** `feat(lab-fix2): drop dead lab_partners.panel (T15)`

**DoD:** column gone, zero readers, 16 fixture files clean, count 34.
**Risk:** dev DB already-applied migrations unaffected (append-only);
rollback = new migration re-adding the column (never edit 021).

### Task 16: E2E + regression sweep + knowledge sync + full suite

**Files:**
- Test: `tests/apps/lab/e2e/test_intake_flow.py` (extend),
  `tests/apps/lab/test_no_direct_group_io.py` (re-run — new call sites must
  ride the sender), full suite
- Modify (docs sync — knowledge-sync gate): `docs/system/apps/lab/intake.md`
  (journal-first-of-all `processing`, ladder stages, unified pinned card,
  download-failure ladder texts, dead-letter reply, J2 idempotency, H1/H2),
  `docs/system/apps/lab/logging-events.md` (add: `lab_intake_rescued`,
  `lab_intake_capture_skipped`, `lab_intake_download_failed`,
  `lab_topic_card_pinned`, `lab_topic_renamed`,
  `lab_board_keyboard_repainted`, `collected_reported` event; retire the
  header-animator note), `docs/system/apps/lab/general-board.md` (card
  shape/buttons/titles), `docs/system/apps/lab/lab-partners.md` (panel
  column removed)

- [ ] **Step 1: E2E — two parallel files live independent ladders**

```python
async def test_two_files_parallel_independent_ladders(e2e_lab) -> None:
    # operator stub gated on asyncio.Event per file: file A blocks in
    # "reading" while file B completes -> B's reply reaches its verdict
    # while A's reply still shows a ladder icon; release A -> verdict.
    ...
```

  plus one failure-path E2E: download dies at attempt 0 → reply shows
  `download_retrying()`; poller pass re-runs → verdict (design §4.11а
  test 1, end-to-end level).
- [ ] **Step 2: regression pins re-run** —
  `pytest tests/apps/lab/services/test_intake_regressions.py -n 0 -v`
  (F-C7 + false-Dublikat stay green UNCHANGED — §4.11а test 6 / §4.11б
  test 6).
- [ ] **Step 3: docs sync** (files above; UZ strings verbatim from
  `templates.py`).
- [ ] **Step 4: full verification**
  Run: `pytest tests/` (full suite) — expected: green, no xfail added.
  Run: `/lint` — expected: ruff + mypy clean.
  Run drift greps: `grep -rn "HeaderAnimator\|JOURNAL_GRACE_S\|topic_ready" apps/` → no live code hits (the `ACCEPTED_STALE` legacy-read member STAYS — its no-writer drift-lock `tests/apps/lab/test_no_stale_writer.py` already guards it);
  `pytest tests/apps/lab/test_no_direct_group_io.py tests/test_no_egg_emoji.py -n 0 -v` → green.
- [ ] **Step 5: commit** `feat(lab-fix2): e2e ladder/card + docs sync (T16)`

**DoD:** full suite green; specs match shipped behaviour; drift-locks green.

---

## Spec-coverage map

| Design requirement | Task(s) |
|---|---|
| §4.10 🟢 URL / 🔵 callback button, styles | 2, 4, 10 |
| §4.10 transient post + schedule_delete removed | 10 |
| §4.10 sweep repaints 🟢→🔵 | 10 |
| §4.10 flood toast «try in N s» + opened toast (UZ/RU in libs) | 10 |
| §4.10 keyboard extension with thread/group (`jump_url`) | 4 |
| §4.11A ladder 📥⏳👀🧾→verdict, reply ON the file, coalesced edits | 1, 6, 7 |
| §4.11A stage 2 only when semaphore contended | 7 (clarify C15) |
| §4.11A stages 3/4 via optional `ToolContext.on_stage` | 6, 7 |
| §4.11A `source_message_id` + `allow_sending_without_reply` | 1, 7 |
| §4.11B ONE renderer, photo+caption+buttons, board+pinned topic | 3, 4, 5 |
| §4.11B `panel_block` marks ✅/⬜ from snapshot | 3 |
| §4.11B [📋] toggle both places, green on collected | 4, 5 |
| §4.11B card posted AND PINNED at topic create + rebuild | 5 |
| §4.11B HeaderAnimator + `_ANIM_INTERVAL` + lab `with_dots` DELETED | 7 (delete), 16 (grep) |
| §4.11B rejected file never touches the card | 3/5 (caption from snapshot only) + pins in 16 |
| §4.11C caption budget guard + deterministic degrade | 3 |
| §4.11а journal INSERT first-of-all | 7 |
| §4.11а idempotent capture probe | 7 (clarify C8) |
| §4.11а 📥 BEFORE download | 7 |
| §4.11а download-failure + dead-letter edit the ladder reply | 7 |
| §4.11а stamina mini-retry get_file/download | 7 (ledger row 1–3) |
| §4.11а Q&A group placeholder static | 13 |
| §4.11а tests 1–6 | 7 (1–4), 13 (5), 16 (6 + e2e) |
| §4.11б J1 `processing` birth + 900 s deadline + rescue log | 7 |
| §4.11б J1 `redue` gains `status='queued'` | 7 |
| §4.11б mig lab/006 + drift count 33 | 7 |
| §4.11б J2 same-file idempotent → ACCEPTED | 8 |
| §4.11б tests 1–6 | 7 (1–3, 5), 8 (4), 16 (6) |
| §4.12 title `⏳/✅/❌ Фамилия И.О. (Manager)`, NO counter, clamp, rename hygiene | 11 |
| §4.12 topic icon by program at creation | 4 (dict), 11 (wiring) |
| §4.12 👶 replaces 🥚 everywhere + drift-lock | 12 |
| §4.13 DROP panel + config/repo/fixtures + migration | 15 |
| §4.15 H1 final_check → ERROR + redue | 9 |
| §4.15 H2 narrow except + replayable flip | 9 |
| §4.15 H3 dedup cap 512 | 1 |
| §4.15 H4 Literals | 14 (+ QueueStatus in 7) |
| Knowledge-sync gate (intake.md, logging-events.md, board/partners specs) | 16 |

No orphan requirement; no orphan task (every task row maps back above).

## Notes for the hand-off (owner — proposals; do NOT fold into Execute)

- WA1/WA2 design docs still specify 🥚 badges (`2026-07-01-whatsapp-intake-design.md:60`,
  `2026-07-02-wa2-obzvon-design.md:42-43,117-118`) — under the owner's
  «👶 everywhere» decision they would reintroduce 🥚; owner to decide
  whether those (unexecuted) designs inherit 👶.
- testing.md §1 fast-subset trio still omits `tests/apps/lab/` (carried from
  fix-1).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every §3 row-10..13+15 decision maps to a task (coverage map); terminology (`card_caption`, `GroupSender`, `redue`, `QueueRow`) matches design + existing code symbols verified by grep this session.
- [x] COMPLETENESS: PASS — coverage map has no orphans; every branch/error path named per task (download failure, dead-letter, rename no-op, caption overflow, sink infra vs bug); clarify log C1–C18 closes every fork, nothing left open.
- [x] GRANULARITY: PASS — 16 tasks, each independently testable + rejectable; the one large task (7) is internally sequenced repo→service→poller with its own run points; no placeholder text (scan: no TBD/TODO/“handle errors” — Step-3 bodies carry code or exact contracts).
- [x] DEPENDENCY: PASS — graph table topologically valid (1/2/3→4→5→7→9; 6→7; 10/11 after 4/5; 14 after 7); [P] tasks (2, 6, 8, 12, 13) touch disjoint files; migrations append-only, single-deploy justified in T15 (prod predates the table).
- [x] TESTABILITY: PASS — every task states test file, run command, expected FAIL then PASS; pins named (F-C7/F-C4 regressions, real-duplicate, DM animation).
- [x] FRESH-EXECUTOR: PASS — exact paths, signatures, SQL, icon ids, template wordings (owner UZ verbatim), decorator order, and BLAST call-site lists are all in-plan; no external context needed beyond READ-FIRST.
- [x] SAFETY: PASS — per-task revert lines; migration rollback = new forward migration; index-only lab/006 safe; no irreversible action (no deploy — master only, per hand-off).
- [x] RELOCATIONS: PASS — no file moved/renamed this phase; deletions (`HeaderAnimator`, `keyboard()`, `topic_ready/open_topic/uploading/recognizing/video_*` templates, `JOURNAL_GRACE_S`, `panel`) each carry a grep-enumerated repoint list (T4/T7/T10/T15) + final sweep greps in T16.
- [x] OBSERVABILITY: PASS — new events named per task (`lab_intake_rescued`, `lab_intake_capture_skipped`, `lab_intake_download_failed`, `lab_topic_card_pinned`, `lab_topic_renamed`, `lab_board_keyboard_repainted`, `lab_intake_retry outcome=final_check_failed`, `collected_reported`) with ids (`flow_run_id`/`lab_send_id` bound as today); registry synced in T16.
- [x] ERROR-SURFACING: PASS — H1 routes final_check to the error topic via the choke point; dead-letter stays ERROR + now edits the operator-visible reply; download failures WARN-while-retryable/ERROR-at-dead; ladder guarantees a user-facing reply on every path; sink bugs propagate (H2) instead of masquerading.
- [x] GROUND-TRUTH: PASS — External-API ledger filled for stamina (retry_context + set_testing incl. errors/testing semantics) and aiogram (send/reply/edit/forum/buttons/exceptions) against the INSTALLED packages this session; Telegram-platform facts cite the design's 2026-07-06 verification (Bot API 10.1, live probes) + a fresh live probe for the icon ids; nothing deferred to Execute.
- [x] CROSS-REFS: PASS — post-numbering grep of the finished doc: every `Task N` / `T<N>` / clarify `C<n>` / design `§4.x` pointer checked against its target (T1..T16 stable since first write; no renumbering occurred).
- [x] RED-FIXTURES: PASS — three behavioural fixtures PROVEN red by executed probes this session (J2 `accepted→duplicate`; H3 600/600 no-eviction; run_once 2 group tick-edits); all other claimed-red fixtures fail on not-yet-existing symbols/params (`card_caption`, `card_keyboard`, `enqueue(status=…)`, `on_stage`, `tshow`, `RepaintOutcome`, `collected_reported`, `manager_pseudonym`, `styled_button(url=…)`) — the trivially-red exemption class.
- [x] PATH-PIN: PASS — every cited existing path verified by ls/grep this session (source files, 16 panel-fixture files, mock-server pin route, docs/system/apps/lab/{intake,logging-events,general-board,lab-partners}.md, migration dirs); created-by markers on the 5 new files (`006_queue_processing_claim.sql`, `021_drop_lab_partners_panel.sql`, `test_card_caption.py`, `test_no_egg_emoji.py`, `test_colored_button.py`).
- [x] BLAST-GREP: PASS — changed-signature call sites enumerated by grep in-plan: `LabIntakeService(` ×4 (T7), `keyboard(send`/`caption(` lab sites (T4), `topic_title(` ×2 (T11), `ensure_personal_topic(` (additive, 15 sites listed, T11), `enqueue(` test sites (T7/T15 fixtures), retiring templates ×6 sites (T7/T10); no DI graph change beyond ctor params (no new provider file → no container-assembly edits).
