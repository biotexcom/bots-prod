# conveyor-2-fix-3 — implementation plan

**Goal:** ship the twenty 2026-07-30 live-acceptance fixes (items a–t): MRZ validation at read
time, the staged-code ✅ confirm, the two-way instant mirror, list↔card accordion + date parity,
the type-aware file sender, the lab-board progress-bar redesign, General-topic lockdown, and the
brain-text amendments (C32–C35 family).

**Architecture:** design `docs/development/plans/2026-07-30-conveyor-2-fix-3-design.md` is the
spec — every §4 change carries its file:line anatomy; this plan sequences it into tasks with
tests. Executor: `dev-execute` in the MAIN checkout (no subagents, no superpowers executor).
Execute may split at the CHECKPOINT after Task 9 (hand-off LOCKED decision: one phase, two
Execute sessions allowed).

**Tech stack:** existing only — aiogram 3.x via `GroupSender`/`Bot`, asyncpg via existing repos,
Redis via aiogram FSM + `RedisPotentialSession`, stdlib MRZ math. NO new library.

## Read FIRST (executor, in this order)
1. The design doc — in FULL. Sections §4.1–§4.20 are the authority for each task below.
2. `docs/development/handoff/conveyor-2-fix-3.md` — LOCKED decisions + gotchas.
3. Rules: `handlers.md` + `handlers-potential.md` + `middleware.md` + `error-handling.md` +
   `logging.md` + `timezone.md` + `database.md` + `testing.md` + `dependency-injection.md`.
4. The case bank §C32–§C35 (`docs/development/conveyor-5-brain-case-bank.md:853-1014`) — the
   fixture verbatims and judge oracles.

## Global constraints
- Every press answers < 500 ms (`architecture.md`); heavy work goes to supervised background.
- Big-bang: nothing is deployed — drop migrations need no two-deploy window (`database.md` §19
  precondition satisfied; still additive-first WITHIN the suite: migration lands in the same
  task as the code that stops reading the column).
- Commits are per-task checkpoint commits (pre-authorized). Full `pytest tests/` green before
  every commit claim; the enumerated-subset habit is banned (`testing.md` §1).
- User-facing strings via `_t(ru, uz)` + a UZ-branch test (`templates.md` §11). The lab board
  renders hard-UZ; the RU half is the spec table's pair.
- STRICT ENGLISH in all code/comments/docs; RU/UZ only inside `_t(...)` and brain-rule
  verbatims the design already fixes.
- Brain deltas are applied VERBATIM from design §4.1/4.6/4.7/4.11/4.14/4.15/4.19 — re-shown to
  the owner in chat BEFORE Task 19 applies them (fix-6 precedent). Never re-draft.
- No new `# noqa` of a ratcheted family (`tests/tooling/dry/test_size_ratchets.py`); no
  `container.get` in business code (`tests/test_rule_guards_drift.py`).
- New-code logging: paired `*_started`/`*_completed` events, `flow_run_id`/ids bound, INFO on
  prod (`logging.md` §4/§13 — the pairing guard is repo-wide).

## §2 Skill audit trail (read / skip, with proof)
- READ IN FULL: `python-idioms` (line-level style for all new code) · `error-handling-patterns`
  (press executor, mirror degrade policy, background tasks) · `structured-logging` (new event
  families: staged press, mirror fan-out) · `python-testing-strategies` (TDD shape; project
  `asyncio_mode=auto` — no markers) · `telegram-features` (send-method dispatch, forum topics,
  429/error matrix for the sender + instant-topic split) · `async-python-patterns` (supervised
  fire-and-forget for delivery-class press tools + mirror pushes; strong-ref set +
  done-callback) · `postgres-patterns` (two drop migrations, lab_events derives, `$1` params) ·
  `python-layered-architecture` (placement of `mirror.py` service + `file_send.py` libs module;
  Protocol extension of `lab_link`) · `python-design-patterns` (dict-dispatch for the press
  precedence map + send-kind table; no class where a function does) · `mock-telegram-server`
  (E2E press tests, forum-topic assertions, ChatState vs Tracker) · `test-quality` (property
  test kept on the caption budget; parity drift-tests) · `superpowers:writing-plans` (task
  structure of THIS document; save-path + executor overridden per dev-plan §5).
- READ IN PART with proof: `redis-patterns` (§CRITICAL–HIGH). Proof of sufficiency: the phase
  adds NO new Redis key or structure — staged actions ride aiogram FSM `state.update_data`
  (existing RedisStorage), the mirror reads the EXISTING `RedisPotentialSession.
  get_handler_state` (`redis_potential_session.py:92`); project `error-handling.md` §4
  deliberately overrides the skill's stamina-on-redis rule for local Redis.
- SKIPPED with proof: `fastapi-patterns` (no file under `*/api/` is touched — design §3 table
  has no api path) · `docker-patterns`/`docker-networking-images` (no deployment/compose change;
  the 4.18 prod sweep is a deploy-notes item, not compose) · `python-performance` (no hot path:
  mirror volume is single-girl button presses, design §4.8 "Ordering/races"; press path is
  DB-milliseconds by design) · webapp/js/ios skills (no `webapp/` file touched) ·
  `tighten-types`/`try-except` (Execute-time audit skills per dev-plan §2).

## §3 Reuse — catalog check (REUSE-CATALOG ledger)
- Cards read (ALL shards): `cards-doctor.md` · `cards-lab.md` · `cards-libs-flows-confirm.md` ·
  `cards-libs-flows.md` · `cards-libs-llm.md` · `cards-libs.md` · `cards-libs-telegram.md` ·
  `cards-potential.md`; plus `docs/system/dry-registry.md` and the symbol shards for the
  touched packages: `dry-symbols/potential.md` · `lab.md` · `doctor.md` · `libs.md`.
- Probe: the DESIGN's probe report (design §New components, run 2026-07-30) covers every new
  component this plan builds (`file_send`, staged press, mirror, MRZ extension). Plan introduces
  NO component beyond the design's set → no re-run needed.
- Nearest components + verdicts: `libs.telegram.media_albums.input_media_for` — COMPOSED by
  `file_send` (never a 4th kind table); `libs.telegram.dm_files` — stays separate (recorded
  wrong-abstraction tripwire; DM caption rules differ), its `_send_one` is untouched;
  `libs.flows.group_confirm`/`press_toast` — reused as-is on the press path
  (`flash_press_toast` stays the ONE ✅ acknowledgment; ast-grep rule
  `use-flash-press-toast.yml` binds); `observer_proposals` press-executes-code — the PATTERN
  followed, the table NOT reused (DM dialogs need no DB fate row — design §2 option C rejected);
  `apps.lab.features.board.card_ops` — every lab caption edit stays routed through it (ast-grep
  `use-card-ops-edit-card-caption`); `libs.topics.topic_service` — `ensure_personal_topic` /
  `bootstrap_board` reused, only the caller split changes; `libs.core.mrz` +
  `libs.core.passport_dates` — extended, not re-built. Genuinely new (no catalog neighbour,
  probe-confirmed): `libs/telegram/file_send.py` and `apps/potential/services/mirror.py`.
- Dry-backlog fold: backlog `### dry` row "FilePair/PostedFile/FileRefEntry consolidation"
  (backlog.md:110) folds into Task 1 exactly as the row prescribes — `FilePair` stays the wire
  shape (`libs.models.enums.FileKind` Literal), no doctor-side rename in this phase (the row's
  named-type merge is the send-dispatch unification, which Task 1 IS).

## §3 External-API verification ledger
No new library/SDK/external tool is introduced; every named dep below is an ALREADY-WIRED
surface, verified against the installed code (not memory):
- aiogram send/edit surface — via `GroupSender` (`libs/telegram/group_sender.py:126-329`:
  `send_message/photo/document/video/media_group`, `edit_message_caption:273`,
  `edit_message_reply_markup:297`, `pin_chat_message:316`, `create_forum_topic:329`,
  `edit_forum_topic:348`) and raw `Bot` for DM. Constructor/call/kwargs verified at those lines;
  errors per `telegram-features` matrix (already encoded in the repo's catch sets:
  `send_service.py:63-72`, `card_ops.py:39`); retry = session-level
  `TelegramTransientRetryMiddleware` (idempotent methods only, SEND excluded —
  `libs/telegram/transient_retry.py`, card `cards-libs-telegram.md`) — no new hand-rolled retry.
- Telegram photo-upload constraints for the 4.4 photo-look arm: handled EAFP — the existing
  `_reupload_document_as_photo` (`mcp_producer_tools.py:640-675`) already catches
  `TelegramBadRequest`/`TelegramNetworkError` and degrades; Task 1 keeps that exact contract
  (limit VALUES are not load-bearing — any refusal degrades to `send_document`).
  UNVERIFIABLE-AT-PLAN: none.
- asyncpg — existing Pool + `$1` params only; new queries in Task 4/6/11 follow
  `lab_repo.closed_at:195`'s exact shape. JSONB codec already registered
  (`libs/providers/infra._init_connection`).
- MRZ math — `libs/core/mrz.py` (stdlib); RE-PROVEN executable at Plan 2026-07-30:
  `verify_td3('AC19315751UZB9210273F2905244271092054009784')` (43 ch) → all-False;
  `verify_td3('AC19315751UZB9210273F29052244271092054009784')` (44 ch) → all-True; the 43-char
  line does NOT match `passport_dates._MRZ_TD3_LINE2` (`^[A-Z0-9<]{44}$`) — hence Task 5's
  looser candidate scan.
- Claude vision — via existing `DocumentReaderService.read(*, telegram_id, prompt, file_id,
  surface)` (`document_reader.py:177`); Task 5 calls it a second time with an amended prompt —
  same signature, no new SDK surface.
- mock server — `sendPhoto/sendDocument/sendVideo/createForumTopic/pinChatMessage` all in the
  supported set (mock-telegram-server skill §Supported); NO new production `bot.<method>` is
  introduced by this phase (Task 21 re-checks; `/mock-sync` only if that check finds one).

## Norms & safeguards
- Naming: `build_*`/`render_*` for surfaces, `<x>_for_<y>` for maps, `ensure_*`/`verify_*` for
  guards (dry glossary). New public symbols in this plan: `resolve_kind`, `send_file`,
  `send_as_photo_or_document`, `mrz_checks_for_fields`, `_stage_or_refuse`, `execute_staged`,
  `MirrorService.on_event`, `rebuild_send_program`, `came_at`, `collected_at`,
  `retake_labels_for_send`, `progress_bar`.
- Types: closed sets are `Literal`/`StrEnum` (`FileKind` reused from `libs.models.enums`;
  staged-tool names a `frozenset[str]` constant); new data shapes frozen dataclass
  `slots=True`; absence is `| None`, never a sentinel string.
- Errors: press-time refusals are USER-facing toasts + `logger.info`; background failures are
  `logger.exception` → error topic ONLY (design 4.5 — no user banner); degrade catches are
  transient-complete (`error-handling.md` §5); never `except Exception` outside the
  per-item/batch boundaries that already carry it.
- Invariants that must not break: `_edit_message` narrowness (handlers.md §18) · every lab group
  send/edit rides `GroupSender` (`tests/apps/lab/test_no_direct_group_io.py`) · lab caption
  edits ride `card_ops` (ast-grep) · `libs/lab_link` imports stdlib only
  (`tests/libs/lab_link/` port drift-lock — verify name at Execute via
  `grep -rln port_boundary tests/libs/`) · `[[FACTS:]]` importance flag survives on the
  producer surface (Reason Quality §3b) · group (doctor/lab) confirm press mechanics untouched
  (design §7) · `record_identity_answer` stays press-free.
- Observability: every new path logs start/complete pairs — named per task; `mirror_push_*`
  family at INFO with `contact_id`; `producer_press_*` family with `flow_run_id`+`contact_id`.

## Clarify log (ALL closed — the executor asks nothing)
1. `confirm_turn` scope — STAYS in `libs/flows/brain_dialog.py` (the doctor press path calls it:
   `apps/doctor/features/dialog/handlers.py:53,617`, `silent_failure=True`). Task 4 deletes only
   the PRODUCER consumers (`_run_confirm_behind_the_card`, `fire_and_forget_confirm`,
   `drain_pending_confirms`, the `confirm_turn` import in `producer_dialog.py`). Engine tests
   `tests/libs/flows/test_brain_dialog*.py` for `confirm_turn` STAY (doctor's engine).
2. Mirror choke point — `candidate_events` has THREE write paths:
   `CandidateEventsRepository.append` (via `EventWriter`), `EventCandidateLabSink._append`
   (raw SQL, `apps/potential/adapters/lab_sink.py`), `EventCandidateDoctorSink` (raw SQL,
   `apps/potential/adapters/doctor_sink.py`). Task 8 hooks ALL three; the design's "decorating
   EventWriter" wording covers the intent (every successful append fires the mirror).
3. `skip_push` — a `ContextVar[int | None]` (`_mirror_skip_manager`) in `mirror.py`; the press
   handler sets it to the presser's tid around `execute_staged`; the mirror skips the DM push
   for that manager only. LAB fan-out still fires for own-press events (a reschedule must
   repaint the board).
4. MRZ candidate-line scan — `passport_dates._MRZ_TD3_LINE2` is 44-exact, so the C32 43-char
   misread would be invisible to it (Plan probe). Task 5 adds a LOOSER candidate matcher
   (`^[A-Z0-9<]{25,50}$` over splitlines of every field value; prefer the LAST line of a
   2-line block) and classifies shape from the matched line's length.
5. `tests/test_brain_rules_drift.py:33` pins the 3-key `[[FACTS:]]` contract line that Task 19's
   §4.6 brain delta deletes — the drift-lock is re-pinned IN THE SAME task to the new promise
   («What you staged is exactly what ✅ will commit» + program/lab/weekday wording kept).
6. Staged-actions storage — FSM `state.update_data(staged_actions=[{"tool": str, "args": dict},
   …])`; a NEW staging turn overwrites the whole list (the `confirm_toast` stale-overwrite
   precedent, `brain_dialog.py:758`); `enter_producer_dialog`'s `state.set_data` (fresh scratch)
   kills stale lists (grill §5.2).
7. Sync/background split at press (CODE-pinned): SYNC = `link_by_passport`, `send_to_lab`,
   `reschedule_send`, `close_send`, `set_switch_program`; BACKGROUND (one supervised task after
   the redraw) = `ask_lab`, `deliver_to_topic`, `ask_doctor`, `deliver_to_doctor`. Precedence
   map (execution order): `link_by_passport`=0, `set_switch_program`=1, `send_to_lab`=2,
   `reschedule_send`=2, `close_send`=2, delivery class=3 (stable sort keeps brain order within
   a rank).
8. `send_as_photo_or_document` byte source — seam: the caller passes `mime: str | None` and an
   async `fetch_bytes: Callable[[], Awaitable[bytes | None]]`; the LAB caller builds it from
   `FilesRepository.by_telegram_file_id` + `BlobStore.download` (GCS first) with
   `bot.download` fallback; `libs/telegram/file_send.py` itself stays storage-agnostic.
9. `ProducerConfirmDeps` shrinks to `card_fetcher` + `session` + `settings` (the press no
   longer touches the model, outcome service, or the crash net). The dataclass + provider stay
   (stability; `tests/apps/potential/providers/test_providers.py` re-shapes).
10. `LabDispatcher.deliver` narrowing (4.19): `send_id: int` becomes REQUIRED. Callers:
    `mcp_producer_tools._deliver_into_lab_topic` (reworked in Task 18 — refuses
    `NOT_DISPATCHED_YET` when the girl has no send) and
    `apps/doctor/services/relay_executor.py:293-315` (a doctor→lab relay for a case with NO
    rounds passed `send_id=None` → General; Task 18 makes it return False = kept-pending + a
    `relay_lab_no_send` ERROR page, mirroring its existing no-manager refusal shape).
11. Dates (owner in-session, LOCKED): COLLECTED = collection-finished day (COLLECTED lab_event
    day) · CANCELLED = cancel day (`closed_at`, today's behaviour) · NO_SHOW = missed
    `appointment_date` with `closed_at` fallback (nullable column) · ARRIVED = came day
    (CAME lab_event day). No migration — derives from `lab_events`.
12. The (c) donor toast + (t) General hint + (r) UZ template pairs — AUTHORED in this plan
    (hand-off residual): exact strings in Tasks 7, 12, 18.
13. Migration count ratchet `tests/libs/test_migrate_fresh_db.py:77` (`applied == 49`): Task 4
    (potential/005) bumps to 50 and the comment to `5 potential`; Task 6 (lab/011) bumps to 51
    and `11 lab`. Namespace order unchanged (`db/migrate.py`); neither migration FKs a foreign
    namespace → no apply-order proof needed.
14. Mirror renderer reuse — the DM fan-out calls the EXISTING renderers
    (`fire_and_forget_card_render`, `fire_and_forget_sub_track_b_menu_render`,
    `fire_and_forget_list_render`, `render_sub_treatment` family by `current_screen`); all are
    already in `tests/mock_server/client.py::_drain_potential_renders` — the mirror introduces
    NO new fire-and-forget module, so no drain-list edit (testing.md §21). The mirror's own
    push task set (`_MIRROR_TASKS`) gets its own `drain_pending_mirror_pushes()` added to
    `_drain_all_renders` (Task 8).
15. Design §3 row 4 lists `topic_service._send_one` as a reroute — it is ALREADY a clean
    kind-dispatch over `GroupApi` (`topic_service.py:339-360`, `FileRef.kind` 3-way) with no
    photo-look need; rerouting would change no behaviour. It STAYS; Task 1's guard-test
    allowlist pins it as legitimate (the design's "re-point only where byte-identical" clause).
16. Board `_status_line`/`header_caption`/`header_state` (`intake_render.py:66-105`) are
    REPLACED by the Task 12 three-zone layout for the COLLAPSED card; the expanded checklist
    blocks (`checklist_blocks`) are untouched (design 4.17).

## Task graph (dependency order)
- Session A: T1 → T2 → T3 → T4 → T5[P] → T6 → T7[P] → T8 → T9 — CHECKPOINT (hand-off update).
- Session B: T10 → T11 → T12 → T13[P] → T14[P] → T15[P] → T16 → T17[P] → T18 → T19 → T20 → T21.
- [P] = independent of its neighbours (may be reordered inside its session, not across the
  checkpoint). T3 needs T2; T4 needs T3; T10 needs T9 (port file); T12 needs T11 (dates);
  T16 needs T1 (photo-look sender); T19 needs T2/T3/T6/T18 shipped (brain describes them).

---

### Task 1 — `libs/telegram/file_send.py`: the ONE type-aware file sender (design 4.4)

**Files:**
- Create: `libs/telegram/file_send.py`
- Create: `tests/libs/telegram/test_file_send.py`
- Create: `tests/libs/telegram/test_file_send_guard.py` (repo-wide grep guard)
- Modify: `apps/lab/features/board/card_ops.py` (`post_card_photo` → photo-look arm)
- Modify: `apps/lab/services/board_service.py:187-196` (`_post` → `send_file`, gains video arm)
- Modify: `apps/potential/mcp_producer_tools.py:640-675` (`_reupload_document_as_photo` body
  moves; the passport-save call site keeps a thin wrapper calling the new helper)
- Modify: `apps/lab/services/send_service.py` + `apps/lab/features/board/handlers.py` (pass the
  photo-look deps where `post_card_photo` is called)
- Test (re-shape): `tests/apps/lab/services/test_send_service.py` (board post with a
  document-typed passport id no longer raises)

**Interfaces (produces):**
```python
# libs/telegram/file_send.py — imports: libs.models.enums.FileKind, GroupApi-shaped transport
_DOC_ID_PREFIXES: Final = ("BQAC",)  # Telegram document file_id family (last-resort heuristic)

def resolve_kind(file_id: str, *, stored_kind: str | None, mime: str | None) -> FileKind: ...
    # precedence: stored_kind (files row / capture content_type) → mime prefix
    # ("image/"→photo, "video/"→video, else document) → id-prefix heuristic → "document"

async def send_file(api: GroupApi, chat_id: int, file_id: str, kind: FileKind, *,
                    thread_id: int | None, caption: str | None = None,
                    parse_mode: str | None = None,
                    reply_markup: InlineKeyboardMarkup | None = None,
                    reply_parameters: ReplyParameters | None = None) -> Message: ...
    # 3-way dispatch photo→send_photo · video→send_video · document→send_document.
    # GroupApi send_video has no reply_markup (topic_service.py:97) — send_file passes
    # reply_markup/reply_parameters only to the kinds whose GroupApi signature takes them;
    # a video with a keyboard raises ValueError (caller bug, never silent drop).

async def send_as_photo_or_document(api: GroupApi, chat_id: int, file_id: str, *,
                    thread_id: int | None, mime: str | None,
                    fetch_bytes: Callable[[], Awaitable[bytes | None]],
                    caption: str | None = None, parse_mode: str | None = None,
                    reply_markup: InlineKeyboardMarkup | None = None) -> Message: ...
    # the «photo look» arm: kind photo → send_photo directly; document+image mime →
    # fetch_bytes() → send_photo(BufferedInputFile(bytes, "photo.jpg")); non-image mime,
    # fetch failure, or TelegramBadRequest on the photo send → send_document fallback with
    # the SAME caption+keyboard + logger.warning("file_send_photo_look_degraded", ...).
```

**Steps:**
- [ ] 1. Failing unit tests (write in full, run, expect FAIL `ModuleNotFoundError`):

```python
# tests/libs/telegram/test_file_send.py (core cases; parametrize the rest)
from libs.telegram.file_send import resolve_kind

def test_stored_kind_wins_over_mime_and_prefix() -> None:
    assert resolve_kind("BQAC-doc-id", stored_kind="photo", mime="video/mp4") == "photo"

def test_mime_decides_when_no_stored_kind() -> None:
    assert resolve_kind("XX", stored_kind=None, mime="image/jpeg") == "photo"
    assert resolve_kind("XX", stored_kind=None, mime="video/mp4") == "video"
    assert resolve_kind("XX", stored_kind=None, mime="application/pdf") == "document"

def test_id_prefix_is_last_resort() -> None:
    assert resolve_kind("BQACAgIAAxk", stored_kind=None, mime=None) == "document"
    assert resolve_kind("AgACAgIAAxk", stored_kind=None, mime=None) == "photo"
```
  Async tests with an `AsyncMock(spec_set=GroupApi)` transport: `send_file` dispatches to the
  right method per kind (3 tests, assert `send_photo/send_video/send_document.assert_awaited
  _once_with(...)` incl. thread_id/caption pass-through); `send_as_photo_or_document` document+
  `image/jpeg` → `fetch_bytes` awaited + `send_photo` with `BufferedInputFile`; photo-send
  `TelegramBadRequest` → falls to `send_document` same caption+keyboard; `mime="application/
  pdf"` → straight `send_document`, `fetch_bytes` NOT called; video+keyboard → `ValueError`.
  Run: `pytest tests/libs/telegram/test_file_send.py -q` → FAIL (module missing).
- [ ] 2. Implement `libs/telegram/file_send.py` per the interface block (compose
  `media_albums`' kind semantics — do NOT import its `input_media_for` for single sends; the
  3-way here dispatches METHODS, the album table dispatches InputMedia — one concept each).
  Logging: `file_send_dispatched` (kind, chat_id) at DEBUG; `file_send_photo_look_degraded`
  (reason) at WARNING. Run step-1 tests → PASS.
- [ ] 3. Failing guard test (write, run, expect FAIL on the current lab crash site):

```python
# tests/libs/telegram/test_file_send_guard.py — source-grep (testing.md §27 style):
# walk apps/**/*.py + libs/**/*.py (iter_repo_files); flag every `send_photo(` /
# `send_document(` / `send_video(` call whose file argument is a VARIABLE holding a stored /
# relayed file id (heuristic: the arg is not a BufferedInputFile/FSInputFile constructor and
# the module is not in the allowlist). Allowlist (pin exact): libs/telegram/file_send.py,
# libs/telegram/media_albums.py, libs/telegram/dm_files.py, libs/topics/topic_service.py,
# libs/flows/group_confirm.py, apps/lab/features/board/card_ops.py (post_card_photo now
# photo-look), fresh-upload sites (BufferedInputFile/FSInputFile in the same call).
```
  Expected first run: FAIL listing `apps/lab/services/board_service.py::_post` (and any other
  un-rerouted site the grep finds — enumerate ALL hits in the task log before step 4).
- [ ] 4. Reroute consumers: `board_service._post` file loop → `await send_file(self._sender,
  cfg.group_id, file_id, kind, thread_id=thread_id)` (gains the video arm);
  `card_ops.post_card_photo` → `send_as_photo_or_document(sender, group_id, photo, thread_id=
  thread_id, mime=mime, fetch_bytes=fetch_bytes, caption=..., parse_mode="HTML",
  reply_markup=...)` — `post_card_photo` gains `mime: str | None` + `fetch_bytes` params; its
  callers (`board_service.post_topic_anchor`, `send_service.ensure_send_surface`) build them
  via `FilesRepository.by_telegram_file_id(send.passport_file_id)` (row → mime; bytes via
  `BlobStore.download` to a spooled buffer when `gs_uri` set, else `bot.get_file+download`) —
  wire `FilesRepository`+`BlobStore`+`Bot` into `BoardService`/`SendService` constructors
  through their providers (`apps/lab/providers/*` — enumerate construction sites:
  `tests/apps/lab/providers/test_lab_providers.py`, `tests/apps/lab/scenarios/conftest.py`,
  `tests/mock_server/e2e_harness.py`, plus every direct `BoardService(`/`SendService(`
  construction the grep `grep -rn "BoardService(\|SendService(" --include="*.py" apps tests`
  returns — each site gets the new kwargs).
  `_reupload_document_as_photo` in `mcp_producer_tools.py` becomes a thin call into
  `send_as_photo_or_document`-shared bytes→photo helper (extract `upload_bytes_as_photo(bot,
  chat_id, data) -> str | None` in `file_send.py`; the DM flash-delete stays at the call site).
- [ ] 5. Re-shape `tests/apps/lab/services/test_send_service.py`: the board post with a
  document-kind passport id asserts ONE `send_document`-backed photo-look degrade (no raise).
  Run: `pytest tests/libs/telegram/ tests/apps/lab/ -q` → PASS; then full `pytest tests/` →
  PASS. Commit: `fix3(T1): type-aware file sender — libs/telegram/file_send.py + reroutes`.

**DoD:** the guard test is green with a pinned allowlist; a document-typed passport id posted
to the board sends as a photo (re-upload) or degrades to `send_document` — never
`TelegramBadRequest: can't use file of type Document as Photo`.
**Risk/rollback:** consumer reroute regressions → the task's per-surface tests; revert = drop
the module + restore call sites (one commit).

**Execute amendments (2026-07-30, session A — reality differed from the interface block):**
- A1 **Transport port.** `send_file`/`send_as_photo_or_document` type their transport as a NEW
  narrow `FileSendApi` Protocol declared IN `file_send.py`, not `topic_service.GroupApi`:
  `GroupApi.send_video`/`send_document` declare no `reply_markup` (`topic_service.py:97,107`),
  which the photo-look DEGRADE requires (it must keep the card's caption AND keyboard).
  Consequence: the planned `ValueError` on video+keyboard is DROPPED — a video may legally
  carry a keyboard and both real transports (`GroupSender:199`, aiogram `Bot`) accept one; its
  test becomes «video keeps its keyboard». `thread_id` is `int` (every consumer is a
  thread-addressed group send; DM file sends keep `libs/telegram/dm_files.py`).
- A2 `upload_bytes_as_photo` owns the flash-message DELETE (it created that message; leaving it
  on the manager's screen is never wanted) and returns the new photo file_id. The call site
  keeps its non-image-mime gate + its own logging.
- A3 The photo-look byte source is TELEGRAM (`bot.get_file` + `bot.download`), not GCS-first:
  identical outcome for a passport, no `google.*` import inside `apps/lab`, and it is exactly
  the mechanism `_reupload_document_as_photo` already runs in production. `BlobStore` is NOT
  wired into the lab services (Clarify 8's seam is unchanged — `file_send` stays
  storage-agnostic; only the closure's implementation is simpler).
- A4 The photo-look deps ride ONE injected `PassportPhotoSource` (`apps/lab/services/
  passport_photo_source.py` — files repo + bot) instead of three ctor kwargs per service.
  `post_card_photo` takes `photo_source` as a REQUIRED keyword (explicit at every call site, so
  it cannot be forgotten); the SERVICES hold it as an optional ctor kwarg (default `None` →
  no re-upload, the kind is still resolved → still no crash), so the ~14 test construction
  sites enumerated by the plan's blast-grep stay untouched.
- A5 A THIRD `post_card_photo` call site exists — `apps/lab/services/lab_intake_service.py:1537`
  (`_recreate_card`); the plan named only board_service + send_service.
- A6 Guard-test hit list (step 3's enumeration) + dispositions. REROUTED to `file_send`:
  `apps/lab/services/board_service.py::_post` · `apps/lab/features/dialog/handlers.py:486`
  (2-way, silently lacked video) · `apps/doctor/adapters/doctor_link.py:370` (same) ·
  `apps/doctor/services/board_service.py::_send_by_kind` · both card_ops (lab WITH a photo
  source, doctor WITHOUT — the doctor card resolves by id prefix, which already turns its
  identical latent crash into a document post). ALLOWLIST (libs only, each a legitimate home):
  `file_send.py` · `group_sender.py` (the transport itself) · `media_albums.py` ·
  `dm_files.py` · `topic_service.py` (Clarify 15) · `group_confirm.py` ·
  `brain_dialog.py::_send_photo` (RESIDUAL: its `[[PHOTO:]]` id is whitelisted from in-dialog
  captures, and its DM branch has no thread id, so the group-shaped `send_file` does not fit —
  carried to the hand-off). Fresh-upload sites (`BufferedInputFile`/`FSInputFile` in the same
  call) are exempt STRUCTURALLY by the AST walk, never by module allowlist.

### Task 2 — staged tool calls: `_stage_or_refuse` + stage points (design 4.6 tool half)

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py` (`_not_confirmed:282` → `_stage_or_refuse`;
  stage points in `_run_send_to_lab:459`, `_run_link_by_passport:678`,
  `_run_set_switch_program:795`, `_run_reschedule_send:932`, `_run_close_send:1060`,
  `_run_deliver_to_doctor:1267`, `_run_ask_doctor:1457`, `_run_ask_lab:1698`,
  `_run_deliver_to_topic:1800`)
- Modify: `libs/llm/mcp/registry.py` (`ToolContext` gains `staging: StagingStore | None = None`
  — a narrow Protocol with `async def append(self, tool: str, args: dict) -> None`; the
  producer adapter injects an FSM-backed impl; group surfaces leave it None)
- Modify: `apps/potential/mcp_producer_messages.py` (new `STAGED` result text +
  `NOT_CONFIRMED` retained for undeclared tools)
- Test: `tests/apps/potential/test_mcp_producer_tools.py` (+ `test_mcp_producer_ask_lab.py`,
  `test_mcp_producer_ask_doctor.py`)

**Interfaces (produces):**
```python
STAGEABLE_TOOLS: Final[frozenset[str]] = frozenset({
    "link_by_passport", "send_to_lab", "reschedule_send", "close_send",
    "set_switch_program", "ask_lab", "deliver_to_topic", "ask_doctor", "deliver_to_doctor",
})

async def _stage_or_refuse(ctx: ToolContext, tool: str, args: dict[str, Any],
                           ) -> ToolResult | None:
    """On a confirmed turn → None (tool proceeds to its side effect).
    Unconfirmed + tool in STAGEABLE_TOOLS + ctx.staging is not None → append
    {"tool": tool, "args": args} via ctx.staging and return _text(ProducerMsg.staged(tool)).
    Unconfirmed otherwise → the old hard refusal (_error(NOT_CONFIRMED)) — opt-in safety
    (grill §5.11)."""
```
- Each tool's STAGE POINT sits AFTER its full validation ladder and BEFORE the first side
  effect. Exact seams: `send_to_lab` — after the `labs.active_labs()` seatbelt
  (`:525-528`), before `dispatcher.create_send`; `link_by_passport` — after arg/dob validation
  and the `files.by_telegram_file_id` read, before `_reupload_document_as_photo`/`apply`;
  `set_switch_program` — after `_program_gate` + reason check, before `set_program_type`;
  `reschedule_send` — after `_reschedule_preflight`, before `cancel_send`; `close_send` —
  after `pending_doctor_verdict` + state checks, before `cancel_send`/append; `ask_doctor` —
  after `_parse_ask_args` + `_program_gate`, before `question_package`/`ask_question`;
  `ask_lab`/`deliver_to_topic` — after arg parsing + the per-performer belt / target resolve,
  before `_deliver_into_lab_topic`; `deliver_to_doctor` — after arg validation, before
  `deliver_manager_message`. Mechanically: replace the head `_not_confirmed` guard with the
  args-parsing + read-only-validation prefix running UNCONDITIONALLY, then
  `if (staged := await _stage_or_refuse(ctx, "<tool>", args)) is not None: return staged`.
- `record_identity_answer` + `search_identity` + `read_file`: UNTOUCHED (press-free by C15).

**Steps:**
- [ ] 1. Failing tests (RED baseline = today's `NOT_CONFIRMED` refusal; run first, expect FAIL
  on the new assertion):

```python
async def test_unconfirmed_send_to_lab_stages_instead_of_refusing(tool_ctx, staging_store):
    # tool_ctx: confirmed=False, staging=staging_store (list-backed fake), valid args,
    # card fixture with no active send + fresh passport + active lab
    result = await run_tool("send_to_lab", VALID_SEND_ARGS, tool_ctx)
    assert "staged" in result["content"][0]["text"]
    assert staging_store.items == [{"tool": "send_to_lab", "args": VALID_SEND_ARGS}]
    holder.lab_dispatcher.create_send.assert_not_awaited()   # no side effect on compose

async def test_unconfirmed_send_to_lab_with_active_send_refuses_before_staging(...):
    # ACTIVE analyses stage → the validation ladder refuses; nothing staged
    assert staging_store.items == []
```
  Parametrize the stage-point suite over all 9 tools (valid args → staged + zero side-effect
  mock calls; a failing gate → refusal + nothing staged). Plus:
  `test_unconfirmed_tool_without_staging_store_keeps_hard_refusal` (ctx.staging=None →
  `NOT_CONFIRMED`) and `test_confirmed_turn_still_commits` (confirmed=True → side effect runs,
  nothing staged — press-time re-run path).
- [ ] 2. Implement `StagingStore` Protocol + `_stage_or_refuse` + the 9 stage points +
  `ProducerMsg.staged(tool)` (English tool-result text: `f"staged: {tool} — will commit on ✅"`).
  Log `producer_tool_staged` (tool, contact_id, manager_id) at INFO.
- [ ] 3. Run `pytest tests/apps/potential/test_mcp_producer_tools.py tests/apps/potential/
  test_mcp_producer_ask_lab.py tests/apps/potential/test_mcp_producer_ask_doctor.py -q` →
  PASS; full suite; commit `fix3(T2): staged tool calls — validate+stage on compose`.

**DoD:** an unconfirmed declared tool stages after its whole ladder; an undeclared tool keeps
the hard refusal; a confirmed run is byte-identical to today.
**Risk:** a stage point placed before a gate would stage garbage — the per-tool refusal tests
pin each gate ABOVE the stage point.

### Task 3 — ✅ press is CODE (design 4.6 press half)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
  (`on_confirm:509` rewritten; FSM staging impl `FsmStagingStore` added; `on_dialog_input`
  passes `staging=` into ToolContext)
- Modify: `apps/potential/providers/confirm_deps.py` (fields per Clarify 9)
- Modify: `libs/templates/flows.py` (+2 bilingual strings: `press_session_stale`,
  `press_state_drifted`) — **SUPERSEDED by the Execute amendment at the end of this task:
  both strings are DELETED, the press says NOTHING to the manager and pages the error topic.
  Every mention of these two toasts below is dead text, kept only as the trail of the decision.**
- Test: `tests/apps/potential/features/potential_pipeline/handlers/track_b/
  test_producer_dialog.py` + `tests/apps/potential/scenarios/test_producer_dialog_e2e.py`

**New `on_confirm` shape (complete control flow — the executor writes exactly this):**
1. Read FSM: `staged_actions`, `confirm_toast`, `last_input_text`.
2. Weekday seatbelt AGAINST THE STAGED DATE: `iso_date = next((a["args"].get(
   "appointment_date") or a["args"].get("new_date") for a in staged if a["tool"] in
   ("send_to_lab", "reschedule_send")), "")`; on `weekday_mismatch(...)` → keep today's
   SEATBELT branch (feed_input with `SEATBELT:` directive, buttons stripped) — the ONLY
   remaining model path, unchanged mechanics (`producer_dialog.py:539-596` today).
3. Empty `staged_actions` → `answer_once(cb, callback_answer,
   FlowPrompts.press_session_stale())` + `_collapse_to_card()` + `state.clear()` + return
   (defensive: engine restart between confirm and press — never silent).
4. `flash_press_toast` + strip pressed keyboard (verbatim today's `:601-610`).
5. SYNC EXECUTION: sort staged by the Clarify-7 precedence map; for each sync-class action,
   open ONE request container per action (`ctx.container()` pattern is INSIDE the tools —
   the press builds a `ToolContext` with `confirmed=True`, `staging=None`, same
   code-supplied fields as today's `:616-634`) and `await _TOOL_RUNNERS[tool](args, ctx)`
   where `_TOOL_RUNNERS` is an explicit dict {name: _run_*} imported from
   `mcp_producer_tools` (never registry lookup by string at press time — deterministic).
   A `refused:`/`error:` result → `press_state_drifted` toast (bilingual, via
   `cb.answer`-safe `answer_once` fallback since the toast already fired: use
   `bot.send_message`? NO — design: toast + collapse. The refusal lands as a SECOND
   `callback_answer` being impossible, so: `logger.error("producer_press_refused", tool=…,
   reply=…)` + collapse shows the real state + a plain `send_message` with
   `press_state_drifted` text that `schedule_delete`s after 5s) — continue executing NOTHING
   further of the same rank-or-later sync actions EXCEPT: earlier already-committed actions
   stand (non-transactional BY DESIGN, grill §5.1; re-entry stages the remainder).
6. Mirror skip: `set_mirror_skip(tid)` contextvar around step 5+7 scheduling (Task 8 wires
   the actual var; T3 leaves a `contextlib.nullcontext()` placeholder constant that Task 8
   replaces — named `_press_mirror_guard`).
7. BACKGROUND delivery class: one supervised task (`asyncio.create_task`, strong-ref set
   `_press_delivery_tasks` + done-callback logging `press_delivery_crashed` via
   `logger.error(exc_info=…)`) executing the delivery-class actions in order with
   `confirmed=True` contexts; failures page ONLY (design 4.5). Drain helper
   `drain_pending_press_deliveries()` exported; ADD to `tests/mock_server/client.py::
   _drain_potential_renders` (testing.md §21).
8. `await _redraw_now(_collapse_to_card, log_extra)` (KEEP `_collapse_to_card` + `_redraw_now`
   exactly as today `:650-705,263-286`) → `await state.clear()` →
   `logger.info("producer_press_completed", tools=[...], **log_extra)`.
   `on_dialog_input` change: `ToolContext(..., staging=FsmStagingStore(state))` where
   `FsmStagingStore.append` does read-modify-write of `staged_actions` (content-blocked
   `normalizing` state serializes it — no race; note in docstring).

**Steps:**
- [ ] 1. Failing handler tests (run → FAIL against today's model-turn path):

```python
async def test_press_executes_staged_sync_actions_with_no_model_turn(dp, holder):
    # FSM: staged_actions=[link_by_passport, send_to_lab] (valid args fixtures),
    # confirm_toast set; process manager mock is DEAD (send raises AssertionError if called)
    await bot.click_button_by_text("✅ ...")   # FlowStepAction.CONFIRM callback
    holder.process_manager.send.assert_not_called()          # no model in the path
    # order pin: link ran before send (mock call_order via holder side-effect list)
    assert holder.calls == ["link_by_passport", "send_to_lab"]

async def test_press_with_empty_staged_shows_stale_toast_and_collapses(dp, holder): ...
    # staged_actions absent → callback answered with press_session_stale text (Tracker:
    # get_callback_answers()[-1]), card redrawn (edit on entry msg), state cleared

async def test_press_refusal_surfaces_and_card_shows_real_state(dp, holder): ...
    # send_to_lab runner returns "refused: ..." → producer_press_refused logged,
    # transient press_state_drifted message sent + schedule_delete'd, collapse ran

async def test_delivery_class_runs_in_background_after_redraw(dp, holder): ...
    # staged=[ask_lab] → click; BEFORE drain: dispatcher.deliver not awaited;
    # after drain_pending_press_deliveries(): awaited once
```
  E2E re-anchor (`test_producer_dialog_e2e.py`): the happy path stubs the manager to emit a
  confirm WITH tool-staging turns; ✅ commits with the stub's process killed.
- [ ] 2. Implement per the shape above; UZ branches for the two new `FlowPrompts` strings +
  UZ-branch test in `tests/libs/templates/` (existing flows-template test file).
- [ ] 3. Full suite → PASS. Commit `fix3(T3): ✅ press executes staged actions in code`.

**DoD:** the E2E dead-model test passes; press → committed rows + full-card redraw in one
edit; no `confirm_turn`/`run_once("CONFIRMED")` call remains in `producer_dialog.py`.

**Execute amendment (owner 2026-07-30, AFTER the session-A checkpoint):** both press-time
user-facing strings are DELETED — `press_session_stale` and `press_state_drifted` are gone from
`libs/templates/flows.py`, and neither branch says anything to the manager. Empty staged →
`logger.error("producer_press_nothing_staged")`; a press-time refusal keeps its existing
`logger.error("producer_press_refused")`. Both reach the error topic (ERROR+ is the handler's
level, `telegram_error_handler.py:18`); the manager's only signal is the fresh card. Owner's
reasoning, verbatim: «менеджер не исправит ничего… мне надо в еррор топик слать чтобы я починил».
The design's §4.6 paragraphs were amended in the same commit so the spec cannot outlive the
decision.
**Risk:** double-press → `ThrottleMiddleware` (1s TTL) + empty-staged stale toast on the
second press (state cleared) — pinned by a re-press test.

### Task 4 — the deletion dividend (design 4.5 + 4.6 retired list)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
  (delete `_facts_match:116`, `_facts_dict:252`, `_confirm_tasks/_on_confirm_task_done/
  fire_and_forget_confirm/drain_pending_confirms:249-310`, `_run_confirm_behind_the_card:312`,
  the `confirm_turn` import, `outcome_box`/`outcome_ok`/`_on_success` remnants)
- Delete: `apps/potential/services/producer_outcome.py` ·
  `apps/potential/repositories/unfinished_confirms_repo.py` ·
  `apps/potential/services/stale_confirms.py` ·
  `apps/potential/providers/unfinished_confirms.py`
- Modify: `apps/potential/providers/producer.py` (drop the `producer_outcome` provide + its
  imports), `apps/potential/providers/confirm_deps.py` (Clarify 9),
  `main.py:39,265` (drop `page_stale_confirms` import + call),
  `tests/mock_server/client.py` (drop `drain_pending_confirms` import/call:54,142),
  `apps/potential/features/potential_pipeline/templates/analysis_templates.py:167-181`
  (delete `outcome_mismatch_banner`)
- Create: `db/migrations/potential/005_drop_unfinished_confirms.sql` —
  `DROP TABLE call_bot.unfinished_confirms;`
- Modify: `tests/libs/test_migrate_fresh_db.py:77` → `assert applied == 50` (comment:
  `# 22 call_bot + 5 potential + 10 lab + 10 conduit + 3 doctor`)
- Delete tests: `tests/apps/potential/repositories/test_unfinished_confirms_repo.py`,
  `tests/apps/potential/services/test_stale_confirms.py`,
  `tests/apps/potential/services/test_producer_outcome.py`
- Re-shape: `tests/apps/potential/features/potential_pipeline/handlers/track_b/
  test_producer_dialog.py` (drop facts-mismatch/banner/net cases; keep collapse + seatbelt),
  `tests/apps/potential/providers/test_providers.py` (graph without the deleted keys)

**Steps:**
- [ ] 1. RED: `grep -rn "outcome_mismatch_banner\|ProducerOutcomeService\|unfinished_confirms\|
  drain_pending_confirms\|_facts_match" apps libs main.py tests --include="*.py" | grep -v
  __pycache__` — enumerate every hit in the task log (baseline list is in this plan's
  blast-grep: producer_dialog.py, analysis_templates.py, confirm_deps.py, producer.py,
  unfinished_confirms.py provider, main.py, mock client, 3 test files + providers test).
- [ ] 2. Apply the deletions + migration + count bump. `_ALLOWED` note: `brain_dialog.py`'s
  `confirm_turn` and its tests are NOT in scope (Clarify 1).
- [ ] 3. Re-run the step-1 grep → ONLY design/plan docs remain. Run
  `pytest tests/libs/test_migrate_fresh_db.py tests/apps/potential -q` → PASS; full suite →
  PASS. Commit `fix3(T4): retire the confirm model-turn machinery + unfinished_confirms`.

**DoD:** grep-clean; fresh-DB migration count 50; no producer-side model turn survives.
**Risk:** an over-deletion touching the doctor press path — guarded by
`tests/apps/doctor/features/dialog/test_confirm_commit.py` staying green.

### Task 5 — MRZ validation at read time + auto re-read (design 4.1 code half) [P]

**Files:**
- Modify: `libs/core/passport_dates.py` (generalize the line scan: new
  `mrz_candidate_line(fields: dict[str, str]) -> str | None` returning the RAW best candidate
  line — matcher `^[A-Z0-9<]{25,50}$` per Clarify 4, preferring a line whose length == 44,
  else the longest match; `_from_mrz` re-uses it)
- Modify: `libs/llm/mcp/tools/read_file.py` (the `doc_type == "passport"` branch `:61-66`)
- Create: `tests/libs/core/test_mrz_checks.py` + extend
  `tests/libs/llm/mcp/tools/` read_file tests (locate exact file via
  `grep -rln "read_file" tests/libs/llm | head`; if none, create
  `tests/libs/llm/mcp/tools/test_read_file_mrz.py`)

**Interfaces (produces):**
```python
# read_file.py additions
def _mrz_checks(fields: dict[str, str]) -> dict[str, object]:
    """{"present": False} when no candidate line; else {"present": True,
    "shape_ok": len(line) == 44, "doc_number_ok": v.doc_number_ok, "dob_ok": v.dob_ok,
    "expiry_ok": v.expiry_ok, "composite_ok": v.composite_ok, "all_ok": shape_ok and v.ok}
    where v = verify_td3(line) for a 44-char line, else the all-False verdict."""
_REREAD_PROMPT_SUFFIX = ("\nThe MRZ line failed its check digits on: {failing}. Re-read the "
                         "MRZ strip character by character; line 2 must be exactly 44 chars.")
```
- `_run` flow: first read → `checks = _mrz_checks(facts.fields)`; if
  `checks["present"] and not checks["all_ok"]` → ONE extra `service.read` with the suffix
  naming the failing members; re-read validates (`all_ok`) → its facts + checks replace the
  first; else the FIRST read ships with its red `mrz_checks`. Cap = 1 (C32: a clearer photo
  does not cure a systematic misread). `payload["mrz_checks"] = checks` always on passports.
  Log `read_file_mrz_reread` (failing fields) at INFO.

**Steps:**
- [ ] 1. Failing tests (C32 verbatim fixtures — the Plan probe proved the red/green pair):

```python
_MISREAD = "AC19315751UZB9210273F2905244271092054009784"   # 43 ch — C32 eye output
_TRUE    = "AC19315751UZB9210273F29052244271092054009784"  # 44 ch — ground truth

def test_c32_misread_line_reports_shape_failure() -> None:
    checks = _mrz_checks({"mrz": _MISREAD})
    assert checks == {"present": True, "shape_ok": False, "doc_number_ok": False,
                      "dob_ok": False, "expiry_ok": False, "composite_ok": False,
                      "all_ok": False}

def test_c32_true_line_all_green() -> None:
    assert _mrz_checks({"mrz": _TRUE})["all_ok"] is True

def test_no_mrz_is_a_fact_not_a_failure() -> None:
    assert _mrz_checks({"surname": "SARTBAEVA"}) == {"present": False}
```
  Service-level with a stubbed `DocumentReaderService` (AsyncMock): red first read + green
  re-read → payload carries the RE-READ facts and green checks, `read.await_count == 2`;
  red + red → FIRST read's payload + red checks, count == 2 (cap); green first → count == 1.
  Run → FAIL (`_mrz_checks` undefined).
- [ ] 2. Implement; run → PASS. `link_by_passport`'s save-time `mrz_ok` stays untouched
  (defense in depth, design). Full suite; commit
  `fix3(T5): mrz_checks at read time + one auto re-read (C32)`.

**DoD:** the C32 misread produces `shape_ok=false` in the tool payload and triggers exactly
one re-read; hold-out photos stay in the polygon bank (no new golden-photo test here).
**Risk:** false-red on TD1 cards — `present`+red only demotes to re-photo via the BRAIN rule
(Task 19); code never blocks a save.

### Task 6 — lab note removed end-to-end (design 4.2 code half)

**Files (the 2026-07-30 grep set, re-verify with `grep -rln note_uz --include='*.py' apps libs
db tests` at execution):**
- Modify: `apps/potential/mcp_producer_tools.py` (`_SEND_SCHEMA.note_uz:98-101`, arg read
  `:529`, `create_send(note_uz=…):539`, payload key `:570`, reschedule `note_uz="":1001,1023`)
- Modify: `apps/lab/models/send.py:29` (drop field) · `apps/lab/services/send_service.py`
  (params `:119,140` + `create_send` signature) · `apps/lab/repositories/lab_repo.py:81-106`
  (column out of INSERT) · `apps/lab/adapters/lab_link.py:41,50` ·
  `libs/lab_link/__init__.py:89` (port param) ·
  `apps/lab/features/board/intake_render.py:187-188` (📝 caption line)
- Create: `db/migrations/lab/011_drop_note_uz.sql` —
  `ALTER TABLE call_bot.lab_sends DROP COLUMN note_uz;`
- Modify: `tests/libs/test_migrate_fresh_db.py:77` → `assert applied == 51` (comment `11 lab`)
- Re-shape (NOT blanket-delete — hand-off gotcha): the 9 test files
  `tests/apps/lab/adapters/test_lab_link_adapter.py` · `tests/apps/lab/conftest.py` ·
  `tests/apps/lab/features/board/test_caption_budget_property.py` (KEEP the property, drop the
  note dimension) · `test_card_caption.py` · `test_intake_render.py` · `test_render.py` ·
  `tests/apps/lab/services/test_send_service.py` ·
  `tests/apps/potential/scenarios/test_s13_full_text_integration.py` ·
  `tests/apps/potential/test_mcp_producer_tools.py`

**Steps:**
- [ ] 1. RED: run `grep -rn "note_uz" apps libs db --include="*.py" --include="*.sql" | grep -v
  __pycache__ | wc -l` — record the count; the DoD is 0 (docs/brain handled in T19/T20).
- [ ] 2. Apply removals + migration + count bump; re-shape the 9 test files (each keeps its
  non-note assertions; the caption-budget property re-measures WITHOUT a note line).
- [ ] 3. Grep → 0 production hits; full suite → PASS. Commit
  `fix3(T6): lab note deleted end-to-end + lab/011 drop migration`.

**DoD:** zero `note_uz` in apps/libs/db; migrations count 51; board caption never renders 📝.

### Task 7 — donor-blocked «2-й врач» gate (design 4.3) [P]

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`
  (`on_doctor_2nd_stage:316` — add `@flags.callback_answer(pre=False)` + `callback_answer:
  CallbackAnswer` param, and the gate BEFORE `enter_producer_dialog`)
- Modify: `apps/potential/features/potential_pipeline/templates/track_b_menu.py` (+2 methods)
- Test: extend the submenu handler test file (locate:
  `grep -rln on_doctor_2nd tests/ | head`; create
  `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_submenu_gate.py`
  if none)

**Authored strings (Clarify 12; RU = the manager's language, UZ pair mandatory):**
```python
@staticmethod
def popup_donor_blocked_age() -> str:
    return _t(ru="Ей больше 31 — донорская программа закрыта",
              uz="U 31 yoshdan katta — donorlik dasturi yopiq")

@staticmethod
def popup_donor_blocked_doctor() -> str:
    return _t(ru="Второй врач отклонил её как донора — программа закрыта",
              uz="Ikkinchi shifokor uni donor sifatida rad etdi — dastur yopiq")
```
Gate (the `:295` treatment-popup arm pattern — toast, never modal, `middleware.md` §5):
```python
block = card.age_block
if block is not None and block.donor_blocked:
    callback_answer.text = (TrackBMenuTemplates.popup_donor_blocked_doctor()
                            if block.donor_blocked_by == "doctor"
                            else TrackBMenuTemplates.popup_donor_blocked_age())
    logger.info("submenu_doctor_2nd_blocked", telegram_id=telegram_id,
                contact_id=contact_id, blocked_by=block.donor_blocked_by)
    return
```
**Steps:**
- [ ] 1. Failing tests: age-33 card fixture (`age_block.donor_blocked=True, donor_blocked_by=
  "age"`) → click 🥼🥼 → callback answered with the age text, `enter_producer_dialog` NOT
  entered (holder.process_manager untouched, no FSM state change); `donor_blocked_by="doctor"`
  variant → doctor text; unblocked card → dialog entered (regression pin). UZ-branch test via
  `_lang_var.set("uz")` in the templates test file. Run → FAIL (dialog currently entered).
- [ ] 2. Implement; full suite; commit `fix3(T7): donor-blocked 2nd-doctor gate + toast`.

**DoD:** a donor-blocked card's red button toasts and never enters the dialog.

### Task 8 — the two-way mirror, manager half + wiring (design 4.8 item h)

**Files:**
- Create: `apps/potential/services/mirror.py` (`MirrorService`, `_MIRROR_TASKS` set,
  `drain_pending_mirror_pushes()`, `set_mirror_skip` ContextVar helpers)
- Create: `apps/potential/providers/mirror.py` (REQUEST-scope `MirrorService` — auto-discovered)
- Modify: `apps/potential/providers/candidate_events.py` (the repo `@provide` wraps: build
  `CandidateEventsRepository(pool)` then return `MirrorEventWriter(repo, mirror)` under the
  SAME `AnyOf[...]` keys — `MirrorEventWriter` implements the full repo surface by delegation,
  firing `mirror.on_event` after a successful `append`/`append_many`; `append_on_conn`
  fires too — the conn commit is the caller's, so the push reads fresh state post-commit
  ONLY because pushes are fire-and-forget AFTER the event insert returns; document this)
- Modify: `apps/potential/adapters/lab_sink.py` + `apps/potential/providers/lab_sink.py`
  (sink gains `mirror: MirrorService | None = None`; `_append` fires `on_event` after insert)
- Modify: `apps/potential/adapters/doctor_sink.py` + its provider (same hook — manager-screen
  push for doctor verdicts/thread messages; doctor GROUP surfaces untouched per owner)
- Modify: `producer_dialog.py` — replace the T3 `_press_mirror_guard` placeholder with
  `set_mirror_skip(tid)`
- Modify: `tests/mock_server/client.py::_drain_potential_renders` (+
  `drain_pending_mirror_pushes`)
- Test: `tests/apps/potential/services/test_mirror.py` +
  `tests/apps/potential/providers/test_providers.py` (graph) + an E2E push test in
  `tests/apps/potential/scenarios/`

**Interfaces (produces):**
```python
class MirrorService:
    __slots__ = ("_bot", "_card_fetcher", "_list_service", "_session", "_settings")
    async def on_event(self, contact_id: int, event_type: str,
                       payload: dict[str, Any]) -> None:
        """Post-commit hook — NEVER raises (a mirror failure must not fail the write):
        outer try/except Exception → logger.exception("mirror_push_failed"). Resolves
        contacts.assigned_to (via card fetch below — no extra query: fetch_card carries the
        contact), reads RedisPotentialSession.get_handler_state(manager_tid); screen routing:
        opened_contact_id == contact_id and current_screen in ("card", None) →
        fire_and_forget_card_render onto main_msg_id; current_screen == "track_b_menu" →
        fire_and_forget_sub_track_b_menu_render; current_screen == "list" →
        re-fetch page via ListPageFetcher + fire_and_forget_list_render; closed/offline or
        skip-var == manager tid → logger.debug("mirror_push_skipped", reason=…)."""
```
- `assigned_to` source: `CardFetcher.fetch_card(contact_id, telegram_id=assigned_to)` needs
  the manager id FIRST — add ONE cheap query `SELECT assigned_to FROM call_bot.contacts WHERE
  id=$1` on the mirror (pool-backed, `$1` param), THEN the session read, THEN the render path
  fetches the card (existing renderers need `PotentialCardData` — the mirror fetches via the
  injected `CardFetcher` only when a screen is actually open).
- Screen names: verify against `RedisPotentialSession.set_current_screen` writers at Execute
  (`grep -rn "set_current_screen" apps/potential` — the analyses_menu_back handler writes
  "card"; enumerate all values and route each; unknown value → treat as "card").
- Logging: `mirror_push_started` / `mirror_push_completed` (contact_id, event_type, screen)
  INFO; `mirror_push_skipped` DEBUG; `mirror_push_failed` exception.

**Steps:**
- [ ] 1. Failing unit tests: on_event with an open card session (fake session returning
  `main_msg_id=5, opened_contact_id=cid, current_screen="card"`) → card render fired onto
  msg 5; closed screen → skipped + debug log; `set_mirror_skip(tid)` active → skipped for that
  manager; a raising renderer → `mirror_push_failed` logged, NO raise to the caller. Wrap
  test: `MirrorEventWriter.append` returns the repo's id AND fires on_event once with the
  payload; repo raising → no mirror call, exception propagates. Sink test: `lab_came` insert
  → on_event fired (`event_type="lab_came"`).
- [ ] 2. Implement service + wrap + sink hooks + providers; E2E: lab presses «Пришла»
  (mark_came via sink) while the manager's card is open in `MockTelegramBot` → the card
  message is edited within the drain (assert `came` line text). Container graph test green
  (blast: `tests/mock_server/e2e_harness.py` + providers tests resolve the new keys via
  auto-discovery — no manual edits expected; if `GraphMissingFactoryError` appears in ANY of
  the `make_async_container` sites enumerated in this plan's blast-grep, add the provider to
  that site's explicit list).
- [ ] 3. Full suite; commit `fix3(T8): two-way mirror — manager-screen instant repaint`.

**DoD:** the E2E foreign-event repaint passes; the press path's own event does not double-edit
(skip contextvar test); no write path can fail because of a mirror failure.

**Execute amendments (2026-07-30, session A):**
- A1 **Screen routing narrowed to the MAIN CARD.** The plan's screen names
  (`card`/`track_b_menu`/`list`) do not exist; the live values written by
  `set_current_screen` are `{main, card, submenu}`. `submenu` is written by BOTH
  track-A and track-B sub-cards, so a repaint there could replace the sub-card the
  manager is reading with the OTHER track's screen — it is skipped with a debug line
  (her next open reads fresh DB). The list screen writes no value at all, so it is
  covered by the same skip. Item (h)'s live complaint — «карточка не
  перерисовывается» — is fully closed; extending to the sub-card needs a per-track
  screen value first (carried to the hand-off).
- A2 **MirrorProvider depends on the CONTAINER alone**, and resolves each push's deps
  (pool · bot · session · CardFetcher · settings) inside a request scope opened in the
  provider — the composition root, where `container.get` is sanctioned (DI §5/§6, and
  the `container.get` drift-guard excludes `/providers/`). The first shape injected an
  APP-scope card fetcher into the provider and broke the graph of a dozen partial test
  containers that assemble the sinks; this shape drops into any container in one line.
- A3 **Dishka binds ONE factory per type** (proven by a run probe): a protocol already
  bound at REQUEST through the repo's `AnyOf` CANNOT also be bound at APP — the REQUEST
  binding wins and the APP lookup fails at graph build. That is why `contact.py` splits
  `ContactByIdReader` (APP) from `ContactByIdAnyReader` (REQUEST); DI rule 11's «same
  Protocol at two scopes» holds only for DIFFERENT keys. A2 avoids the question entirely.
- A4 `MirrorEventWriter` is a SUBCLASS of `CandidateEventsRepository`, not a delegating
  wrapper: the provider's `AnyOf` includes the CONCRETE repository, so the single object
  handed out must really be one.
- A5 The 10 partial test containers that assemble `LabSinkProvider`/`DoctorSinkProvider`/
  `CandidateEventsProvider` gained `MirrorProvider()` (the plan's own instruction for a
  `GraphMissingFactoryError`).

### Task 9 — mirror, lab half (design 4.8 item o)

**Files:**
- Modify: `libs/lab_link/__init__.py` — `LabDispatcher` gains:
  `async def repaint_board(self, send_id: int) -> None` (card caption+keyboard re-render from
  state — reuses `_edit_board_card`) and
  `async def repaint_identity(self, send_id: int) -> None` (board header name + topic title —
  passport/name fix + reassign pseudonym; resolves manager/pseudonym fresh)
- Modify: `apps/lab/adapters/lab_link.py` + `apps/lab/services/board_service.py` /
  `send_service.py` (implement both — `repaint_identity` = `_edit_board_card` +
  `edit_forum_topic` rename via the `mark_came` rename pattern `send_service.py:222-246`)
- Modify: `apps/potential/services/mirror.py` — the event→lab map:
  `CONTACT_REASSIGNED` → `repaint_identity`; passport-apply name fix → `repaint_identity`
  (trigger: `PassportApplyService.apply` gains an optional post-commit
  `on_identity_changed` callback wired by ITS provider to the mirror — Plan pins the site:
  `apps/potential/services/passport_service.py::apply`, called with the girl's ACTIVE send id
  when one exists via `SELECT id FROM call_bot.lab_sends WHERE contact_id=$1 AND status IN
  ('announced','arrived') ORDER BY id DESC LIMIT 1`); reschedule/visit-cancel/PROGRAM_SWITCHED
  arms: reschedule + cancel ALREADY rebuild via `cancel_send`+`create_send` (design: stays —
  they ride the same hook only for the guarantee note; no code), `PROGRAM_SWITCHED` before
  came on an announced send → Task 10's `rebuild_send_program`.
- Test: `tests/apps/potential/services/test_mirror_lab.py` + lab-side repaint tests in
  `tests/apps/lab/services/`

**Steps:**
- [ ] 1. Failing tests: `CONTACT_REASSIGNED` event → `repaint_identity` awaited with the
  girl's active send id; no active send → no lab call + debug log; lab-side
  `repaint_identity` renames topic + edits caption through `card_ops` (mock GroupSender
  asserts ONE `edit_message_caption` + ONE `edit_forum_topic`); repaint failures degrade loud
  (`_report_milestone` pattern — `logger.exception`, never raise).
- [ ] 2. Implement; full suite; commit `fix3(T9): mirror lab half — identity/board repaints`.
- [ ] 3. CHECKPOINT: update the hand-off (Execute session A done through T9) per
  `dev-hand-off`; commit.

**DoD:** a transfer or name fix repaints the board caption + topic title without a restart;
doctor surfaces untouched (grep `apps/doctor` diff — must be EMPTY in T8/T9).

### Task 10 — program switch only before «Пришла» (design 4.14)

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py::_run_set_switch_program:795` (the fold gate:
  after `_program_gate`, `card.analyses.kind is ACTIVE and card.analyses.came_on is not None`
  → `_refuse(..., reply=ProducerMsg.switch_after_came(card.analyses.came_on))`; new message:
  `refused: she already came to the lab on {date} — finish or cancel the visit first`)
- Modify: `libs/lab_link/__init__.py` — `LabDispatcher.rebuild_send_program(send_id: int,
  program: LabLinkProgram) -> None`
- Modify: `apps/lab/adapters/lab_link.py` + lab side: `SendService.rebuild_send_program` —
  UPDATE `lab_sends.program` + snapshot rebuild (`panel_items(program)`: keep a filled slot
  when its `panel_item` id exists in the new panel, drop orphans, add new empty slots —
  implement as pure `merge_snapshot_for_program(snapshot, program) -> LabSnapshot` in
  `apps/lab/models/snapshot.py`) + board card re-render + topic icon/title
  (`PROGRAM_TOPIC_ICON[program]` via `edit_forum_topic`)
- Modify: `apps/potential/services/mirror.py` — `PROGRAM_SWITCHED` + announced send (status
  ANNOUNCED, no came) → `rebuild_send_program`
- Test: switch-gate tests in `tests/apps/potential/test_mcp_producer_tools.py`; slot-merge
  rule unit test (`tests/apps/lab/models/`); the doctor-question pin:

```python
def test_program_switch_leaves_question_state_untouched() -> None:
    events = [...open ask to doctor_1st..., program_switched_event]
    before = compute_question_state(events[:-1]).for_performer(QuestionPerformer.DOCTOR_1ST)
    after = compute_question_state(events).for_performer(QuestionPerformer.DOCTOR_1ST)
    assert after == before          # «вопрос врачу не снимается!»
    # and the NEW program's performer is immediately askable:
    assert compute_question_state(events).for_performer(
        QuestionPerformer.DOCTOR_2ND).kind is not QuestionStateKind.OPEN
```
**Steps:** failing tests first (gate: came fixture → refused, create/set NOT called; announced
fixture → rebuild awaited; slot-merge: donor→combined keeps filled shared slots, drops
orphans); implement; full suite; commit `fix3(T10): switch gated after came + announced rebuild`.
**DoD:** after-came switch refuses mechanically; an announced send's board/topic/panel follow
the new program instantly.

### Task 11 — date parity on all three surfaces (design 4.10)

**Files:**
- Modify: `apps/lab/repositories/lab_repo.py` — beside `closed_at:195`:
  `async def came_at(self, send_id: int) -> datetime | None` and
  `async def collected_at(self, send_id: int) -> datetime | None` (same query shape,
  `event_type = 'came'` / `'collected'` — verify the exact `LabEventType` values at Execute in
  `apps/lab/models/enums.py:27` and use `.value`)
- Modify: `apps/lab/features/board/intake_render.py::_header_name_and_date:108` — arms:
  ARRIVED → `came_on` day; NO_SHOW → `send.appointment_date or closed_at-day` (nullable
  fallback — hand-off gotcha); CANCELLED → `closed_at` (unchanged); signature gains
  `came_on: date | None` (callers resolve via `came_at` → Tashkent day)
- Modify: callers `card_ops.post_card_photo`/`edit_card_caption` + `board_service` /
  `send_service` pass-throughs (thread the two dates like `closed_at` is threaded today)
- Modify: `.claude/rules/timezone.md` — table rows for the came/collected derives (keep-in-sync
  mandate; rules-gate applies: own commit is THIS task's commit, wording-reader dispatch at
  the end of the task per `selfheal.md` door contract)
- Test: per-state date assertions in `tests/apps/lab/features/board/test_intake_render.py`
  incl. the evening-press pin: `appointment_date=2026-07-30`, no-show pressed `2026-07-31` →
  header shows `30 …` on the board AND `track_b_analyses_line` shows the same date
  (`state.appointment_date` arm `:99-102` already does — assert both in one test module)

**Steps:** failing board-arm tests (current NO_SHOW arm prints closed_at — RED proven by code
read `intake_render.py:123-126`); implement; run; `timezone.md` rows + zero-context wording
reader (subagent, `[sonnet]`, asks only «что двусмысленно?» about the two new rows — fix
findings, never let the reader edit); full suite; commit
`fix3(T11): date parity — came/collected derives + board arms`.
**DoD:** the (j) table holds on both renders; timezone.md matches the code in the same commit.

**Execute amendments (2026-07-30, session B — reality differed from the file list):**
- B1 **The COLLECTED day is NOT a new query.** `LabSnapshot.collected_at` is written by
  `record_collected` in the same step as the COLLECTED lab_event
  (`lab_intake_service.py:400`, `now_tashkent()`), and the renderer already holds the
  snapshot — a second source for one fact could only ever disagree with it. So only
  `LabRepository.came_at` is added (neither the send row nor the snapshot carries a came
  date); the collected arm reads `snapshot.collected_at`. A snapshot collected before that
  field existed carries `None` and falls down the same ladder (came day → appointment date →
  created day).
- B2 **The header's date inputs ride ONE frozen `CardDates(closed_at, came_on)`**
  (`apps/lab/features/board/card_dates.py` + `card_dates_for(repo, send)`), replacing the
  `closed_at` parameter rather than adding a second one beside it. FIVE render sites need the
  same status→which-date rule (`send_service._edit_board_card` + `ensure_send_surface`,
  `board_service.toggle_list`/`toggle_topic_card`/`post_topic_anchor`,
  `lab_intake_service._sync_card`/`_recreate_card`), so the rule-of-three extraction gives
  item (j) exactly one home; `board_service._closed_date` folds into it.

### Task 12 — lab board progress-bar layout (design 4.17, depends T11)

**Files:**
- Modify: `apps/lab/features/board/intake_render.py` (`_status_line` + `_header_name_and_date`
  composition → the 3-zone collapsed layout; new pure `progress_bar(filled: int, total: int)
  -> str` — 8 cells, `round(filled / total * 8)` green squares, `total == 0` → "" defensive)
- Modify: `apps/lab/features/board/templates.py` (+RU/UZ pairs; middle-dot `card_line`
  DROPPED from the collapsed header path — greens keep it only where still used by per-file
  replies; verify residual users via `grep -n "card_line" apps/lab`)
- Test: `tests/apps/lab/features/board/test_intake_render.py` +
  `test_caption_budget_property.py` re-measure

**Authored template pairs (RU halves = the owner's approved mockups, backlog row (r)):**
```python
def waiting_line(date_str: str) -> str:  return _t(ru=f"Ждём {date_str}", uz=f"{date_str} kutyapmiz")
def came_line(date_str: str) -> str:     return _t(ru=f"Пришла {date_str}", uz=f"{date_str} keldi")
def collected_line(date_str: str) -> str: return _t(ru=f"Всё собрано {date_str}", uz=f"Hammasi yig'ildi {date_str}")
def no_show_line(date_str: str) -> str:  return _t(ru=f"❌ Не пришла {date_str}", uz=f"❌ Kelmadi {date_str}")
def cancelled_line(date_str: str) -> str: return _t(ru=f"❌ Отменено {date_str}", uz=f"❌ Bekor qilindi {date_str}")
def bar_counter(filled: int, total: int) -> str: return _t(ru=f"{filled} из {total}", uz=f"{filled} / {total}")
```
Zones (collapsed caption): `(1) {program_emoji} {short_name}` (bold header stays via
`bold_card_header` with the date REMOVED from the header — the date rides the status line
per the hard style rule) · `(2)` ANNOUNCED → `waiting_line`; ARRIVED pre-first-result →
`⬜×8  0 из N` + `came_line` beneath; filling → `🟩…⬜  k из N` + `came_line`; COLLECTED →
full bar + `collected_line`; NO_SHOW/CANCELLED → the ❌ line, NO bar · `(3) {manager}`.
No parentheses around dates; no ` · ` separators in this zone.
**Steps:** failing render tests asserting the six exact mockup strings (RU via
`_lang_var.set("ru")`, UZ branch too — note the board runs force_uz in prod; tests pin both
halves); bar edge cases (`0/34` empty, `12/34` → 3 green of 8, `34/34` full, `total=0` no
bar); budget property re-run (bar ≈ 16 UTF-16 units — assert worst case ≤ `CAPTION_BUDGET`);
implement; full suite; commit `fix3(T12): lab board 3-zone progress-bar layout`.
**DoD:** collapsed captions match the mockups; expanded checklist blocks byte-unchanged.

**Execute amendments (2026-07-30, session B):**
- C1 **One filled slot always lights ONE cell.** The plan's bare
  `round(filled / total * 8)` renders 1/35 as an EMPTY bar — indistinguishable from «nothing
  yet», while the design says the bar is «EMPTY until the first result». `progress_bar` keeps
  the rounding but floors a non-zero fill at one green cell.
- C2 **The retired layout is DELETED, not left dead.** Clarify 16 said `_status_line` /
  `header_caption` / `header_state` are REPLACED; with the 3-zone card shipped, they and their
  only remaining callees (`render.base_caption`, `BoardTemplates.waiting` /
  `arrived_waiting_results` / `checking_header` / `collecting_header` / `collected_header`)
  had no prod caller left, so they are removed with their tests (selfheal ruler §4 DEAD).
  `card_line`, `collected_short`, `not_came`, `cancelled_by_manager`, `not_arrived_yet` stay —
  buttons, the degrade path and the per-file replies still use them.
- C3 **The cancelled tombstone renders the SAME card.** `_tombstone_board_card` composed its
  own middle-dot body (`🤰 · ❌ Bekor qilindi · 25 iyun`) — the one board card that would have
  survived item (r) in the old style, and a cancelled card IS one of the mockup's five states.
  It now calls `card_caption` with the status re-stamped CANCELLED (the caller fetched the row
  before `mark_cancelled` landed) and keeps its keyboard strip.
- C4 Test note for the next session: the ⬜ glyph is now shared by the progress bar and the
  checklist, so «is the panel expanded?» is asserted via `_has_checklist` (a line STARTING
  with «⬜ » / «✅ »), never the bare glyph.

### Task 13 — list↔card accordion parity (design 4.9) [P]

**Files:**
- Modify: `apps/potential/features/potential_pipeline/render/formatting.py`
  (`format_candidate_state_lines:227` returns the idle line's expandable through the
  `CandidateListView`/`ListExpandable` channel — new shape: idle/sleeping rows build
  `CandidateListView(main_line=idle_line, expandables=[ListExpandable(icon="", full_ru=…,
  full_uz=…)])` instead of pre-rendered `state_lines`; `build_idle_line` (`idle_line.py:53`)
  returns the winner's RAW `full_ru/full_uz` instead of the pre-formatted block — change its
  return to `tuple[str, str, str]` (line, full_ru, full_uz) and repoint its OTHER callers —
  blast-grep `grep -rn "build_idle_line" apps tests`)
- Modify: `templates/list.py::row:108` — the `state_lines` branch dies; idle rows ride the
  SAME `view` branch (`:138-152`)
- Modify: `render/formatting.py::plan_hint_for_row:118` — «Сдаёт:» sources
  `retake_labels` (new `AnalysesState.retake_labels: tuple[str, ...] = ()` populated at fold
  time in `compute_analyses` SENT_TO_LAB arm from… the SLOT displays are LAB-side; the
  potential side carries no panel — so the labels come from the send payload: extend the
  `SENT_TO_LAB` payload with `retake_labels` written by `_run_send_to_lab` when `is_retake`
  … STOP: the design says "derived at fold/card-data assembly from `lab_sends.snapshot` slot
  displays". `lab_sends` is same-DB (`call_bot.lab_sends`) but cross-project imports are
  forbidden — plain SQL into the table is the `lab_repo.foreign_slotted_contact` precedent
  (`lab_repo.py:289` comment: "plain SQL … no cross-project import"). Implement:
  `TraineeCardService.fetch_card` (card-data assembly, `apps/potential/services/
  card_service.py`) reads `SELECT snapshot FROM call_bot.lab_sends WHERE id=$1` for an ACTIVE
  retake send and derives `retake_labels` = display labels of UNFILLED slots — set on
  `AnalysesState` via `dataclasses.replace`; the LIST fold (`build_candidate_row`) skips the
  query (list shows no «Сдаёт:» when labels empty → garnish naturally absent on the list
  UNLESS the card fetch provided it — the DUP bug dies because the garnish never echoes
  `full_ru`).)
- Create: `tests/apps/potential/render/test_list_card_parity.py` — the drift-test walking
  every track-B state constructor (ACTIVE±came, CLOSED_SUCCESS±deviations, CLOSED_NEGATIVE
  lab_no_show/reasoned, idle winners) asserting the list row's expandable set == the card
  line's `full_*`
**Steps:** failing parity test first (RED on today's idle branch — live LOSS proof); rewire;
«Сдаёт:» unit: labels present → bold line with NAMES only; `full_ru` never echoed (DUP pin);
nothing to name → no line; full suite; commit `fix3(T13): list↔card accordion parity`.
**DoD:** parity drift-test green over every constructor; the 🔴 no-show list row carries the
card's fact accordion.

**Execute amendments (2026-07-30, session B — the file list did not survive the code):**
- D1 **The channel switch is unnecessary; the SOURCE was the defect.** `templates/list.py`'s
  `state_lines` branch already passes a `<blockquote expandable>` through untouched
  (`list.py:158`), and `format_full_text_block` emits byte-identically to the `view` branch —
  so an idle row was never missing the CHANNEL. It was missing the TEXT: `build_idle_line`
  read `AnalysesState.full_ru`, which the lab's bare-fact auto-close leaves EMPTY, while the
  card's own builder supplies `ReceiveTemplates.lab_no_show_fact()`. Fixed where the divergence
  is: the four track-B candidates now take their accordion from the CARD builders
  (`_card_full`), the list composing nothing of its own (F2-24's rule, extended to idle). The
  other five constructors in the new drift-lock were already in agreement.
- D2 **`format_candidate_state_lines` has NO production caller** (tests only) — the plan's
  «returns the idle line's expandable through the CandidateListView channel» describes a
  function nothing renders. It keeps working through the same fixed `build_idle_line`; whether
  it should exist at all is a Post-work question, not a render change.
- D3 **`retake_labels` CANNOT be derived — the «Сдаёт:» garnish is deleted instead.** The
  design sources it from «the send's snapshot slot displays», but a retake send is created with
  the FULL program panel (`create_send` → `build_initial_snapshot`), every slot empty and
  nameless; `is_retake` means only «a previous stage closed». So the snapshot cannot say WHICH
  analyses she is re-taking — the only text that ever could was `AnalysesState.full_ru`, i.e.
  the accordion the garnish duplicated (the live DUP this item is about). `plan_hint_for_row`
  therefore drops the line entirely (the design's own «nothing to name → no line»), and NO
  speculative `retake_labels` field is added. Naming the analyses again needs the SEND itself to
  carry only what she re-takes — i.e. partial re-take, which is Конвейер-4's scope («Другое —
  пересдача / внешний консультант», `2026-07-02-conduit-0-foundation-design.md:70`, and §305
  «Исполнение пересдачи — Конвейер-1/4»). Owner 2026-07-30: «это конвеер 4 посмотри» — so this
  is routed, not open.

### Task 14 — program_switched joins the visible accordion (design 4.12) [P]

**Files:** `apps/potential/services/track_state/compute_analyses.py` (+`PROGRAM_SWITCHED` arm:
on `state.kind is ACTIVE` → `replace(state, full_ru=p["full_ru"], full_uz=p["full_uz"],
reason_important=True)` — kind/dates/send anchoring untouched; skip when full_* empty) ·
`docs/system/apps/potential/events-catalog.md` row 117 re-word («fold effect: visible-reason
overwrite only (fix-3 §4.12)») · test in `tests/apps/potential/services/track_state/`.
**Steps:** failing fold test (live event-20 fixture: switch reason «Хочет быть донором — нужны
деньги.» after a SENT_TO_LAB → `full_ru` == the switch reason, `appointment_date` unchanged);
implement; full suite; commit `fix3(T14): program_switched visible-reason overwrite`.

### Task 15 — full-card single-edit invariant guard (design 4.13) [P]

**Files:** Create `tests/apps/potential/render/test_single_edit_invariant.py` — source-grep
(`testing.md` §27): every instant-render call site (`_collapse_to_card`'s
`edit_message_text` in `producer_dialog.py`, `mirror.py`'s render dispatch targets,
`render_sub_track_b_menu`, `render_main_card`) passes BOTH `text` and `reply_markup` in ONE
edit call — regex over the source files; «text now, buttons later» (an `edit_message_text`
without reply_markup followed by `edit_message_reply_markup` in the same function) is red.
**Steps:** write → confirm GREEN against T3/T8 output (this guard CONFIRMS construction — if
red, fix the render site, not the test); commit `fix3(T15): single-edit invariant drift-lock`.

### Task 16 — instant topic creation (design 4.16, depends T1)

**Files:**
- Modify: `apps/lab/services/board_service.py::open_topic:210` — split:
  `open_topic` = ensure_personal_topic → `set_topic_thread` → `touch` path (fast); the
  anchor block (`post_topic_anchor` + pin + `set_header_message_id`) moves to a SUPERVISED
  background task (`fire_lab_surface`-style: new `fire_topic_anchor(board, send_id)` in
  `lab_send_watchman.py` with its own strong-ref set + drain, transients at WARNING)
- Modify: `apps/lab/services/lab_send_watchman.py` — the sweep gains predicate 2:
  `topic_thread_id IS NOT NULL AND (snapshot->>'header_message_id') IS NULL` → re-attempt
  anchor (new `LabRepository.pending_anchor_sends(cutoff)` mirroring
  `pending_surface_sends:235`); stuck past 10 min pages once (reuse `_page_row`)
- Modify: `board_service.deliver_message:112-136` — deliver posts immediately after
  create; the native `reply_to` anchor quote is DROPPED when `header_message_id` is not yet
  set (the rebuilt-topic branch `:136` precedent — same degrade)
- Test: extend `tests/apps/lab/services/test_send_service_resume.py` family + a press test in
  `tests/apps/lab/features/board/test_handlers.py`: the 📂 press answers (toast) and repaints
  the keyboard to 🟢 BEFORE the anchor lands (anchor mock delayed); anchor failure → sweep
  re-attempts; idempotency (anchor never double-posts — `header_message_id` guard).
**Steps:** failing press-latency test (mock `post_card_photo` raising → press STILL returns
toast + green button; today it raises through — RED proven by `open_topic`'s inline await
`:245`); implement; full suite; commit `fix3(T16): instant topic press — anchor goes behind`.
**DoD:** press path = createForumTopic + persist + toast + keyboard only; anchor/pin ride the
watchman with retries; failures page only.

### Task 17 — board instruction message deleted (design 4.18) [P]

**Files:** `apps/lab/features/board/templates.py:75-90` (delete `board_header`) ·
`apps/lab/features/board/__init__.py:81-91` (bootstrap keeps ONLY `topics.bootstrap_board`
rename; docstring re-word) · `apps/doctor/features/board/templates.py:54-57` +
`apps/doctor/features/board/__init__.py:69-79` (same) · `libs/topics/topic_service.py:165-188`
(`bootstrap_board` docstring loses the header-re-post comment) · one-time sweep script
`others/fix3-instruction-sweep.py` (dev run now; PROD half = a deploy-notes line in the
hand-off — hand-off gotcha) · re-shape `tests/apps/lab/features/board/test_setup.py` +
doctor guard/setup tests (grep `board_header` in tests).
**Steps:** RED grep `grep -rn "board_header" apps tests`; delete + re-shape; run the dev sweep
(unpin+delete the pinned instruction message in the dev lab+doctor groups — script scans
`getChat.pinned_message` + deletes; best-effort, grill §5.7); full suite; commit
`fix3(T17): instruction message deleted, bootstrap = silent rename only`.

### Task 18 — General is board-only (design 4.19)

**Files:**
- Modify: `libs/middleware/feature/topic_group_guard.py:148-167` — the board-thread arm
  becomes: EVERY human message (text or media, allowed or not) → `_delete_with_hint(msg,
  TopicGroupTemplates.write_in_girl_topic())` + `logger.info("general_message_deleted", …)`;
  `board_files_pass` field + ctor param DIE (`:50,59,66`); the hint reply must ALSO
  schedule-delete the USER message — `_delete_with_hint` already deletes it immediately,
  keep that (the «both gone after 3 s» owner line is satisfied by instant user-delete + 3s
  hint delete via `schedule_delete`, the unified transient rule)
- Modify: `libs/templates/topic_group.py` (+`write_in_girl_topic()`:
  `_t(ru="Пишите в топик девушки", uz="Faqat qizning mavzusida yozing — u yerga yozing")`)
- Modify: `apps/lab/features/board/__init__.py:52-57` (drop `board_files_pass=True`)
- Bot-side delivery death: `apps/potential/mcp_producer_tools.py` — `_DELIVER_SCHEMA.general/
  lab_id:221-242`, `_ASK_LAB_SCHEMA.general/lab_id:1599-1610`, `_parse_lab_ask_args` general/
  lab_id, `_run_ask_lab` general branch (`:1716-1726` contact gate unconditional now),
  `_run_deliver_to_topic:1813-1825` general branch; `_deliver_into_lab_topic` — `send_id:
  int | None` → refuse `NOT_DISPATCHED_YET` when `send_id is None` (owner: refuse until
  dispatched); `_latest_send_target` unchanged
- Modify: `libs/lab_link/__init__.py::LabDispatcher.deliver` — `send_id: int` (required);
  `apps/lab/adapters/lab_link.py` + `board_service.deliver_message:106-110` (the
  `send_id is None` General arm dies; `lab_id` param stays optional-resolved)
- Modify: `apps/doctor/services/relay_executor.py:293-315` — `send_id is None` → return False
  (kept pending) + `logger.error("relay_lab_no_send", pid=…)` (Clarify 10)
- General file intake death: `apps/lab/features/board/handlers.py::on_premature_file:216-…`
  (General arm dies — guard already deletes; keep a defensive early return) ·
  `apps/lab/services/lab_intake_service.py::intake_general_file:1053` deleted
- General dialog arm death: `apps/lab/features/dialog/handlers.py` — `on_lab_dialog_text`
  ignores General (`thread_id is None or == GENERAL_THREAD_ID` → return); `_run_general_relay:
  360`, `_general_relay_body:437`, `_resolve_relay_target:317`, `_ManagerTarget/_DoctorTarget/
  _RelayPress:83-107`, `_confirm_gate`'s General branch (`:576-585` → logged drop) DELETED;
  `runner.py` general arm (`:343-345`) → `logger.error("topic_batch_dropped_general", …)` +
  DROPPED (defensive dead-code page); dialog key `-lab_id` comment updated
- Re-shape tests: `tests/apps/lab/features/dialog/test_general_relay.py` (re-shape/delete —
  keep any girl-topic relay coverage), `test_lab_dialog.py` general cases,
  `tests/libs/middleware/test_topic_group_guard.py` (new arm: operator text on General is
  deleted+hinted; media same; non-board threads unchanged),
  `tests/apps/lab/features/board/test_handlers.py` + `test_lab_intake_service.py` general
  file cases, `tests/apps/potential/test_mcp_producer_ask_lab.py` general cases → refusal
  cases, `tests/apps/lab/test_lab_operator_brain_drift.py` (general vocabulary pins — re-pin
  to the Task 19 brain text; coordinate: code-side pins only here, brain pins move in T19)
**Steps:** RED greps (`general\b` in the named files; `board_files_pass`;
`intake_general_file`) with counts recorded; implement top-down (guard → tools → port →
handlers); failing-first for the guard arm + the `NOT_DISPATCHED_YET` refusal + the
relay-executor kept-pending case; full suite; commit
`fix3(T18): General is board-only — guard arm + delivery/general-dialog retirement`.
**DoD:** no code path can post a human-visible message into General except board cards;
`deliver` type-requires a send; reachability grep proves the deleted arm had no survivors.

### Task 19 — brain-text batch (designs 4.1/4.2/4.6/4.7/4.11/4.14/4.15/4.19)

**GATE: re-show every verbatim delta to the owner in chat and get his go BEFORE editing
(fix-6 precedent, hand-off LOCKED). The texts are IN THE DESIGN — copy verbatim, never
re-draft.**

**Files:**
- `ai/common/rules/passport-authenticity.md` — §4.1 bullet replacement + addition.
- `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` — §4.6 «On ✅» replacement;
  «The confirm — one human sentence» drops the 3-key FACTS requirement; §4.2 «The lab note»
  section deleted + target-set item-3 tail; §4.11 after-came paragraph into «An active send»;
  §4.14 «A program transition» addition; §4.15 no-show paragraph; §4.19 the two
  «general: true» passages deleted + destination vocabulary («в тему девушки»).
- `ai/common/rules/dialog-output.md` — §4.6 confirm-frame amendment + `[[FACTS:]]` paragraph
  gain; §4.15 fact-sheet accordion principle line.
- `ai/surfaces/potential-normalizer/.claude/rules/5-reason-quality.md` — §4.7 background marks
  on §2/§3b.
- `ai/surfaces/potential-normalizer/CLAUDE.md` — §4.7 rule 8 «Voice with the manager».
- §4.7 sweep duty: grep EVERY ask-site rationale in this brain for quotable WHY-clauses
  (C33 second sighting) — findings applied as background-parenthesis moves, listed in the
  commit message.
- Re-pin `tests/test_brain_rules_drift.py::test_producer_confirm_rule_names_the_three_facts`
  (Clarify 5): keep the program/lab/weekday asserts; replace the FACTS-3-key assert with
  `assert "What you staged is exactly what ✅ will commit" in src`; also re-run
  `tests/apps/lab/test_lab_operator_brain_drift.py` + `tests/apps/potential/providers/
  test_normalizer_brain.py` and re-pin any general-vocabulary asserts to the new text.
**Steps:** owner re-show (chat, RU summary per delta + the English verbatim) → apply → drift
tests re-pinned → full suite → commit `fix3(T19): brain deltas C32–C35 + staged-confirm rules`.
**DoD:** brains match the design verbatims byte-for-byte; every brain drift-lock green.

### Task 20 — knowledge sync + estate bookkeeping

**Files (sync via the harden-skill templates — READ each template in full + run its
self-review gate; this is the process.md knowledge-sync gate, NOT from memory):**
- `spec-template.md` pass over: `docs/system/apps/potential/events-catalog.md` (sent_to_lab
  minus note_uz; program_switched fold note — T14 did the row, re-verify),
  `docs/system/apps/potential/producer-dialog.md` (staged confirm — press is code, sync/
  background split, stale toast), `docs/system/libs/lab-link.md` (deliver narrowing +
  rebuild_send_program/repaint ports), `docs/system/apps/lab/general-board.md` (board-only
  General, instruction message gone, progress-bar card, instant topic),
  `docs/system/apps/lab/intake.md` (no General file path),
  `docs/system/apps/potential/lab-receive.md` (mirror pushes) — plus
  `docs/system/apps/potential/logging-events.md` + `docs/system/apps/lab/logging-events.md`
  registries for the new events (`producer_press_*`, `mirror_push_*`, `producer_tool_staged`,
  `file_send_*`, `general_message_deleted`, `relay_lab_no_send`, `read_file_mrz_reread`).
- `user-template.md` pass over the manager/lab behaviour skills IF their described behaviour
  changed (check `ai/surfaces/qa-assistant/*/skills/` for producer/lab surfaces — grep
  «записк», «general», «подтвер» — update what lies).
- dry cards: `cards-libs-telegram.md` += `libs.telegram.file_send` card (same commit as the
  component — standing exception 3); `cards-lab.md` board_service card notes the anchor
  split; `cards-libs-flows.md` observer card unchanged. Symbol shards regenerate at
  Post-work (do NOT hand-edit).
- Backlog: mark the dry `FilePair` row (backlog.md:110) as folded into this phase (delete the
  row — its prescription shipped in T1).
**Steps:** each doc edited against the SHIPPED code (open the file, fix every stale line);
template self-review gates run; commit `fix3(T20): knowledge sync + registries + dry cards`.

### Task 21 — final gate

- [ ] `pytest tests/` — full suite green (paste the tail: `N passed` — evidence).
- [ ] `/lint` (ruff + mypy on changed files) — zero findings.
- [ ] Mock-parity check: `grep -rn "bot\.[a-z_]*(" <changed files>` — confirm NO Telegram
  method outside the mock's supported set was introduced (expected: none; else add the mock
  route + feature test + `/mock-sync` per `testing.md` Mock parity).
- [ ] Grep gates: Cyrillic outside `_t`/brain verbatims in changed files; `note_uz`;
  `outcome_mismatch_banner`; `board_files_pass`; `unfinished_confirms` — all zero.
- [ ] Hand-off update (`dev-hand-off`): Execute done, `NEXT: Post-work`, deploy note (prod
  half of the T17 instruction sweep), residuals honest.
- [ ] Commit `fix3(T21): execute complete — full suite green`.

## Spec-coverage map (design § → task)
- 4.1 (a) MRZ → T5 (code) + T19 (brain) | 4.2 (b) note → T6 + T19 | 4.3 (c) donor gate → T7
- 4.4 (d) sender → T1 | 4.5 (e) banner death → T3/T4 | 4.6 (f) staged confirm → T2+T3+T4+T19
- 4.7 (g) voice → T19 | 4.8 (h+o) mirror → T8+T9 | 4.9 (i) parity → T13
- 4.10 (j) dates → T11 | 4.11 (k) after-came → T19 | 4.12 (l) switch reason → T14
- 4.13 (m) single edit → T15 (guard; construction in T3/T8) | 4.14 (n) switch gate → T10+T19
- 4.15 (p) no-show gate → T19 | 4.16 (q) instant topic → T16 | 4.17 (r) board layout → T12
- 4.18 (s) instruction → T17 | 4.19 (t) General → T18+T19 | 4.20 docs/logging/tests → T20+T21
  (logging woven into every task; E2E re-anchor in T3).
No orphan requirement; no orphan task (T15 serves 4.13; T21 serves the phase bar).

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every design §4.x lands in the coverage map; terminology follows the
  code (`staged_actions`, `FileKind`, `came_on`) and the design's names; the §2 A-option
  mechanics (opt-in staging, staged-date seatbelt, code-pinned precedence) are Tasks 2–3
  verbatim.
- [x] COMPLETENESS: PASS — all 20 items mapped; error paths per task (press refusal, mirror
  failure, photo-look degrade, anchor retry, sink-failure isolation); the three
  candidate_events write paths covered (Clarify 2); doctor press path preserved (Clarify 1);
  relay `send_id=None` caller handled (Clarify 10); nothing left open in the Clarify log.
- [x] GRANULARITY: PASS — 21 tasks, each with its own failing-first test cycle and commit; no
  task mixes unrelated rejects (banner death rides the machinery it belongs to in T4).
- [x] DEPENDENCY: PASS — order T1→T21 with [P] marks; T3 after T2; T4 after T3; T10 after T9;
  T12 after T11; T16 after T1; brain batch after the code it describes; drop migrations are
  single-deploy by the big-bang precondition (database.md §19 satisfied — stated, not skipped).
- [x] TESTABILITY: PASS — every task names exact test files, run commands and expected
  FAIL/PASS; E2E dead-model, parity drift, single-edit drift, guard grep tests all specified
  with their red condition.
- [x] FRESH-EXECUTOR: PASS — file:line anatomy inlined per task; authored RU/UZ strings given;
  control flow of the new on_confirm written out; no «similar to» references without content.
- [x] SAFETY: PASS — per-task commits are the rollback unit; irreversible items (2 DROP
  migrations, dev instruction sweep) flagged inside their tasks; prod sweep deferred to
  deploy notes; owner gate before brain edits (T19).
- [x] RELOCATIONS: N/A — no file is moved or renamed this phase (deletions are enumerated by
  blast-grep, `_reupload_document_as_photo` body-move repoints its only caller in-file).
- [x] OBSERVABILITY: PASS — new paired events per task (`producer_press_*`, `mirror_push_*`,
  `producer_tool_staged`, `file_send_*`, `general_message_deleted`, `read_file_mrz_reread`,
  `relay_lab_no_send`), registries updated in T20; contact_id/flow_run_id bound on every
  producer/mirror event.
- [x] ERROR-SURFACING: PASS — background failures page via supervised tasks + done-callbacks
  (T3 step 7, T8 on_event catch, T16 watchman `_page_row`); user-waiting paths get bilingual
  toasts/messages (T3 stale/drifted, T7 popups, T18 hint); design 4.5 owner ruling (no user
  banner on background death) explicitly encoded.
- [x] GROUND-TRUTH: PASS — no new external dep; the ledger cites file:line for every wired
  surface; MRZ probe RUN at Plan (43-ch all-False / 44-ch all-True / regex mismatch);
  internal facts carry file:line throughout (e.g. `on_confirm:509`, `_not_confirmed:282`,
  `deliver:1683`, `relay_executor:293`, `intake_render:108`, `drift:33`); zero
  unverifiable-at-Plan deferrals.
- [x] CROSS-REFS: PASS — final numbering T1–T21 grepped over this doc: every `Task N`/`T N`
  pointer targets the intended task (checked after the last renumber; Clarify items reference
  tasks by final numbers).
- [x] RED-FIXTURES: PASS — C32 pair proven by a RUN probe; the remaining claimed-reds are
  either new-symbol failures (module/attr missing — exempt class) or pinned to a cited
  current-code line that contradicts the fixture (NO_SHOW arm `intake_render.py:123-126`,
  idle-branch drop `list.py:153-165`, unconfirmed hard-refusal `_not_confirmed:282`, inline
  anchor await `board_service.py:245` — each named in its task as the red condition).
- [x] PATH-PIN: PASS — every cited path verified to exist this session (wc/ls/grep above) or
  explicitly marked Create; the four test files to be created are marked Create; two
  locate-at-execute cases (read_file test home, submenu-gate test home) carry their exact
  locate command instead of a guessed path.
- [x] BLAST-GREP: PASS — DI: new providers are auto-discovered app-domain files; every
  `make_async_container` site enumerated (54 files) with the T8 instruction on
  GraphMissingFactoryError; counts: fresh-DB `applied == 49 → 50 → 51`
  (`test_migrate_fresh_db.py:77`, staged across T4/T6); ratchets: no new noqa planned, no
  `container.get` in business code (press deps ride `ProducerConfirmDeps`); boundary guards
  enumerated: `test_no_direct_group_io`, card_ops/flash-toast ast-grep rules, lab_link port
  drift-lock, `test_brain_rules_drift.py:33` re-pin (T19), caption-budget property (T6/T12),
  content-filter drift-lock (no new `waiting_*` state — staged confirm reuses BrainDialogSG,
  hand-off gotcha confirmed), pairing guard `test_flow_log_events_are_paired` (all new events
  paired), drain-list additions (T3 deliveries, T8 mirror; T4 removes the confirm drain).
- [x] REUSE-CATALOG: PASS — the §3 ledger names all 8 card shards + registry + 4 symbol
  shards read; nearest components and reuse/not-reuse verdicts stated; probe = the design's
  2026-07-30 run, coverage confirmed; the FilePair dry-backlog row folds into T1.

### Task 19 — Execute amendments (2026-07-30, session C)

- E1 **Two design verbatims carried Cyrillic that a GREEN guard forbids.** The brains are
  English-only (`tests/apps/doctor/test_brain_contract.py::test_operator_brains_are_pure_english`,
  memory `feedback_brains_english_only_enums`), so §4.15's «не пришла: <reason> — перезаписана»
  ships as «did not come: <reason> — re-booked» (still an IN MEANING example, the brain still
  writes the manager's language), §4.19's «в тему девушки» as «the girl's own topic at the lab»,
  and §4.7's «words like "принято"» as «bare acknowledgement words of the "noted / accepted"
  kind». The MEANING is verbatim; the alphabet obeys the guard. Nothing else was re-drafted.
- E2 **Two drift-locks re-pinned in the same task** (Clarify 5 + the T18 fallout):
  `test_brain_rules_drift.py::test_producer_confirm_rule_names_the_three_facts` now pins the
  STAGED promise («What you staged is exactly what ✅ will commit») in the retired 3-key
  `[[FACTS:]]` contract's place; `test_normalizer_brain.py`'s question-argument list drops
  `lab_id`, which left the tool schema with the General destination (§4.19).
