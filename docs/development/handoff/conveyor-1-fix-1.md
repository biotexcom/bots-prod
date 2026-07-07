# Hand-off — Конвейер-1-fix-1 (intake mechanics)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-1".
**Design:** `docs/development/plans/2026-07-06-conveyor-1-fix-design.md` (the spec; §3 rows 1–9, detail §4.1–§4.9, grill §5).
**Plan:** `docs/development/plans/2026-07-06-conveyor-1-fix-1-plan.md` (READ FIRST — the executable 20-task TDD plan; self-verify gate PASS).

## Checklist
- [x] Design · commit `c96be667`
- [x] Plan · commit `9318da22`
- [x] Execute · **Batch A (Tasks 1–10) `c8d2ff4d..624226ff` + Batch B
  (Tasks 11–20) `e5922fa1..e803bf9b` DONE** · Task 20 green · suite 5395 passed,
  1 xfailed (pre-existing)
- [ ] Post-work · commit `<hash>`

## Batch B checkpoint (done through Task 20) — 2026-07-07
Ten green TDD commits (`e5922fa1` … `e803bf9b`), one per task:
11 queue-journal repo (migration `005_queue_reply_nullable.sql` DROP NOT NULL +
`enqueue(next_attempt_at)` + `set_queue_reply` + `redue`; `QueueRow.reply_message_id:
int | None`) · 12 `intake_file` archive-first + journal-first reorder (download →
capture → journal INSERT → placeholder → set_queue_reply → operator;
`_on_failure`/`_park_unexpected` `enqueue:bool`→`queue_id:int|None`) · 13
recorded-never-parked (render try/except) + no-trail `could_not_process` fallback ·
14 poller `repaint_from_trail` · 15 doc_type vocabulary (10 tokens, both eyes) +
brain drift-locks · 16 `unreadable` record outcome · 17 single 14-day freshness
(`MAX_AGE_DAYS=14`, `Freshness.STALE` deleted, `ACCEPTED_STALE` legacy-read) · 18
`passport_date_checks` in code + read_file `date_checks` · 19 `THINK_HARD_LINE` on
file turns · 20 F-C7 + false-Dublikat regression pins.
Boundary green: `pytest tests/apps/lab/ tests/apps/call_bot/ tests/libs/
tests/apps/potential/` → **5395 passed, 1 xfailed** (pre-existing). ruff check +
mypy strict clean on every changed source file. Self-audit (Execute §6) done —
see `docs/development/ledger.md`.

### Subtleties discovered in Batch B (Post-work should know)
- **Download-failure now does NOT park.** With the Change B/D reorder,
  download happens BEFORE capture+journal, so a failure DURING download
  (get_file empty path / `bot.download` raises) leaves `queue_id=None` → the
  file is NOT queued and (placeholder not yet posted) the operator sees no
  reply. Design-consistent («nothing to lose a file over» §4.1 B — nothing was
  captured to retry); logged to the error topic via `lab_intake_unexpected`.
  Two tests were rewritten to this new behaviour (`test_intake_file_parks_on_
  unexpected_error` → post-journal failure; `test_empty_file_path_parks_not_
  crashes` → `…fails_fast_not_crashes`). Flagged in Owner-proposals.
- **redue pushes rows into the future.** A journal row is INSERTed due `now+300s`
  (JOURNAL_GRACE_S) and re-dued `now+60s`/`now+3600s` on failure — so every
  `claim_due(now=now_tashkent())` assertion in intake/e2e tests moved to a
  future `now`. New pattern; Post-work's own tests must follow it.
- **`__slots__` blocks method-shadowing.** `svc.final_check = AsyncMock()` fails
  (`LabIntakeService` has `__slots__`); patch the CLASS attr instead
  (`monkeypatch.setattr(svc.__class__, "final_check", …)`).
- **Sender re-calls on 429.** `GroupSender._execute` retries the SAME
  `bot.send_message` after a `TelegramRetryAfter` (group_sender.py:438), and a
  fresh intake posts placeholder + header — so a fixed-list `side_effect`
  exhausts. Model floods with a function, assert `>= 2` calls, not `== 2`.
- **Migration count drift-lock.** Adding `lab/005` bumped
  `test_migrate_fresh_db.py` from 31 → 32; any further migration must bump it.

## Batch A checkpoint (done through Task 10) — 2026-07-07
Ten green TDD commits, one per task (`c8d2ff4d` … `624226ff`):
1 shared `SERVICE_CONTENT_TYPES` · 2 guard ignores bot/service (#6) · 3
`_call_guarded` retry (#7) · 4–6 `GroupSender` (core → pacing/retry-brake →
no-op/coalesce) · 7 `GroupApi` Protocol + APP-scope provider · 8 intake +
HeaderAnimator ride the sender · 9 board/send/dialog all ride the sender · 10
drift-lock `tests/apps/lab/test_no_direct_group_io.py`.
Boundary green: `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/
tests/apps/lab/` → **5362 passed, 1 xfailed** (pre-existing), ruff+mypy clean on
every touched file. No half-state: all lab-group I/O is flood-safe; intake
logic (journal-first reorder) is UNTOUCHED — that is Batch B.

### Subtleties discovered in Batch A (Batch B will hit the same shapes)
- **Plan test snippets vs real fixtures.** The plan's guard-test used
  `make_message`/`make_user`/`guard`/`handler` fixtures that DO NOT exist —
  `tests/libs/middleware/test_topic_group_guard.py` uses `_message()`/
  `_callback()` factories. ADAPT the plan's assertions to the module's real
  factories (read the file first). Expect the same for Batch B test files.
- **`AsyncMock(spec=Message)` auto-attrs.** `_message()` had to gain explicit
  `is_bot=False` + `content_type="text"` defaults — an unset `msg.from_user.is_bot`
  is a TRUTHY Mock and would make every existing guard test "ignored". Any new
  attribute the code reads off a spec-mock needs a default in the factory.
- **`GroupSender._submit` is PEP 695 generic + `cast`.** A naive `-> Any`
  tripped mypy `no-any-return` at every typed send site; `_submit[T](... run:
  Callable[[], Awaitable[T]]) -> T` with `return cast(T, await fut)` is the fix.
  mypy PROVED both `Bot` and `GroupSender` satisfy `GroupApi` (plan NOT-DONE
  item closed).
- **`_instant` sleeper lives in `tests/apps/lab/services/conftest.py`** and is
  imported by test_send_service / test_board_service / test_cancel_send /
  test_deliver / test_intake_collected_sink / e2e/test_intake_flow /
  test_lab_dialog. `make_intake_service` now injects
  `sender=GroupSender(bot, sleeper=_instant)` and yields+stops senders in
  teardown — Batch B's Task 12/13/14 tests inherit this.
- **Handler-test DI for the sender.** Board handler tests resolve the sender
  from the update bot via `AiogramProvider()` + a `sender(self, data:
  AiogramMiddlewareData)` provider (`data["bot"]`). The dialog test wraps a
  mock bot on `_Mocks` (APP yield-provider) and asserts on `mocks.bot` (not
  `cb.bot`). Batch B does not touch these handlers, but the pattern is here if
  needed.
- **The sender adds `caption/parse_mode/reply_markup=None` kwargs** to every
  underlying `bot.send_*`/`edit_*` call. Existing tests survived because they
  do SUBSET kwarg checks (`.await_args.kwargs["x"]`), NOT exact
  `assert_awaited_once_with(...)`. Watch for exact-match assertions in Batch B.

## WHAT this phase is
The MECHANICS half of the live-acceptance fixes — everything invisible that
makes lab intake lose nothing and never lie: central flood-aware `GroupSender`
+ archive-first + journal-first (#14, closes F-C7 file loss), the
recorded-file-never-parked invariant + poller repaint + final_check recovery
(#11/#12C, closes the false «🔁 Dublikat»), error-middleware retry catches
(#7), guard ignores bot/service messages (#6), vision doc_type vocabulary +
last-resort reply (#12A/E), the `unreadable` record outcome (#13), the single
14-day freshness threshold, passport date facts computed in code (#2), and the
think-hard line on file-carrying producer turns (#4).

## LOCKED decisions
- Every per-finding target behaviour = OWNER decision (acceptance 2026-07-06 +
  design session) — recorded per design §4 item; never re-litigate.
- `GroupSender` class in `libs/telegram/group_sender.py`; APP-scope provider in
  `apps/lab/providers/group_sender.py` (auto-discovered). Constants:
  18 actions/min shared window · 1.1 s same-message edit spacing ·
  retry_after ≥ 10 s halves drain for 60 s · drain ≤ 5 s on stop.
- `intake_file` order: download → capture → queue-journal INSERT
  (`reply_message_id=NULL`, due now+300 s) → placeholder (via sender) →
  `set_queue_reply` → operator; success → `mark_done`; engine failure → `redue`
  the SAME row (one row per file, ever); attempt>0 = poller owns the row.
- Enqueue predicate: real technical failure ONLY (`error_text` non-empty);
  NEVER after a recorded trail; clean no-trail turn → `could_not_process()`
  fallback reply + WARNING + mark_done (returns True).
- Freshness: single `MAX_AGE_DAYS = 14`; `Freshness.STALE` deleted;
  `FileVerdict.ACCEPTED_STALE` kept LEGACY-READ only (LAB dev data has it; prod
  has no lab rows); `REJECTED_OLD` text → «⛔ 2 haftadan eski»; undated forms
  stay accepted. `advisor_context.PASSPORT_FRESH_DAYS=60` is a DIFFERENT
  concept — untouched.
- Guard semantics: bot-authored + service messages silently IGNORED (return
  None, INFO log) — NOT passed to handlers. Shared `SERVICE_CONTENT_TYPES`
  frozenset in `libs/telegram/service_messages.py` = the UNION of the 12
  verified ContentType service members (plan clarify #1 — the design's «list
  ManagerAccessMiddleware already keeps» did not match the code's 3-item tuple).
- #7 stays the minimal `_call_guarded` extraction; call-level-retry rework OUT
  of scope (§4.3 records the hazards).
- `TopicService` transport = `GroupApi` Protocol (defined in
  `libs/topics/topic_service.py`, consumer side); `Bot` satisfies it
  structurally — the 13 existing test constructions stay untouched; the lab
  provider passes the sender. Param KEEPS the name `bot`.
- The lab-operator brain rule for #12B is ALREADY APPLIED (`c96be667`) —
  Task 15 drift-locks it; Execute smoke-tests it live, does not rewrite it.
- HeaderAnimator survives fix-1 but drives the SENDER (drift-lock demands it);
  its deletion is fix-2 (§4.11 #10.2a).
- Cross-vendor (Gemini) review REMOVED from the process (owner 2026-07-06) —
  no review step anywhere in this cycle.
- fix-2 (§3 rows 10–13) and `lab-access-mcp` (§4.14) are separate phases.

## SCOPE of next step
Execute runs as TWO sessions of 10 (owner 2026-07-07; plan «Execution
batches»): **this session = Batch A, Tasks 1–10 ONLY** (guard #6, middleware
#7, the whole GroupSender chain + drift-lock — self-contained, suite green at
the boundary). Batch B (Tasks 11–20: journal-first chain, [P] tasks 15–19,
regressions) is the NEXT Execute session. TDD per task: failing test → red run
→ minimal impl → green run → commit. Every command, expected output, and full
code snippet is in the plan. At the end of Batch A: update this hand-off
(checkpoint «done through Task 10» + hash), keep NEXT: Execute (Batch B),
commit, /clear. Tick the Execute checklist line only when Task 20 is green.
Migration `db/migrations/lab/005_queue_reply_nullable.sql` lands in Batch B
(Task 11).

## READ-FIRST
1. The PLAN, in full — `docs/development/plans/2026-07-06-conveyor-1-fix-1-plan.md`
   (Global Constraints + Clarify log + your current task; snippets are
   copy-ready, ≤88 cols).
2. Design §4.1–§4.9 for the WHY behind any task (live evidence + owner
   decisions).
3. `apps/lab/services/lab_intake_service.py` before Tasks 8/12/13/14 — the
   orchestrator you are reordering.
4. `tests/apps/lab/services/conftest.py::make_intake_service` before Task 8 —
   the fixture that gains `sender=GroupSender(bot, sleeper=_instant)`.
5. `.claude/rules/testing.md` §1 — run `pytest tests/apps/lab/` EXPLICITLY on
   every lab task (the canonical trio predates the lab suite — observation
   logged).

## GOTCHAS
- Sends AND edits share ONE 20-msg/min group budget (tdlib/td#3034); a no-op
  edit still burns a slot AND raises «message is not modified» — hence the
  sender's local dedup. Record the budget timestamp on EVERY non-429 outcome
  (a 400 also consumed a request).
- `TelegramRetryAfter(method, message, retry_after)` — tests construct it with
  `method=None  # type: ignore[arg-type]` (pattern: test_error_handler.py:34).
- Exceptions raised INSIDE an `except` block bypass sibling `except` clauses —
  that is the whole #7 bug (probe P2 proved it live).
- `editForumTopic`: aiogram None = omitted = icon kept; empty string STRIPS it.
  `pin_chat_message` has NO thread param (pin is by message id).
- The sender's tests use an injected FakeClock + instant sleeper — NEVER real
  sleeps (testing.md §14); pacing math: prune >60 s, wait `sent[0]+60-now`.
- The queue poller re-derives mime coarsely (`document` → `application/pdf`);
  the video branch resolves an ABSOLUTE local path — keep BOTH branches intact
  through the Task 12 reorder (`lab_intake_service.py:272-330` today).
- `_ensure_reply(reply_id=None, uploading_text=<final text>)` doubles as the
  NULL-reply recovery AND the repaint mechanism — reuse, don't duplicate.
- Existing poller tests get `intake.repaint_from_trail.return_value = False`
  added (an AsyncMock returns a truthy Mock otherwise and every test would
  «repaint»).
- `_stub_operator_records_trail` must write the trail through `svc.record(...)`
  (the real snapshot path), not by hand-editing the snapshot — the trail check
  reads `_last_trail(snapshot, file_id)`.
- LAB dev DB contains `accepted_stale` trails + live acceptance fixtures — do
  NOT purge; legacy-read is the chosen path (drift-lock: no WRITER emits it).
- The suite needs the test-PG container (`deployment/dev/compose.test.yaml`) —
  normally already up on LAB.
- Import direction: service → `intake_queue_poller` constants is SAFE (the
  poller imports the service only lazily inside functions).
- Caption/text limits count UTF-16 code units — irrelevant to fix-1 renders
  (no caption change), returns in fix-2.
- Z-gaps findings (F-Z1a, F-Z1b, F-Z8a, Z9.6) stay OUT (owner scope decision) —
  `others/acceptance/conveyor-1/solution-packet.md` awaits the owner's batch.

## NOT DONE / residual (mandatory)
- The plan's Task 4/5/6 sender snippets pin the API and the core loop verbatim
  but instruct the executor to write out the three remaining `send_*` mirrors
  and two `edit_*` mirrors «same shape» — signatures ARE pinned in the
  Interfaces block; not a placeholder, but flagged for awareness.
- mypy compatibility of `GroupApi` vs aiogram `Bot` is asserted by design
  (structural subset, optional-params rule) but NOT machine-proven at Plan —
  Task 7 carries the explicit mypy step and the permission to adjust the
  PROTOCOL (never aiogram) if it flags.
- The «Claude fallback reader prompt gets the SAME list» (§4.5A) is delivered
  via the document-reader brain CLAUDE.md canonical-types line (the fallback
  has no in-code prompt literal) — drift-lock compares brain ↔ gemini literal;
  live behaviour check remains for Execute's smoke run.
- RERUN.md scenarios C-1/C-2/C-7/C-9 live re-run (design success criteria) is
  an Execute/Post-work activity — not runnable at Plan.
- process-observations.md: 1 line appended this session (testing.md §1 trio
  predates tests/apps/lab/).

## ⚠️ Owner — proposals
- [MED] testing.md §1's canonical fast-subset command omits `tests/apps/lab/`
  (rule predates the lab suite) — observation logged 2026-07-06; proposal:
  widen the trio (rule is owner-governed; not applied).
- [MED · behaviour] **Download-failure at attempt 0 leaves the operator with no
  reply.** The archive-first/journal-first reorder (design §4.1 B/D, intended)
  moved the placeholder AFTER download+capture, so a failure during download
  (misconfigured local Bot API server → empty `file_path`; or a `bot.download`
  network blip) now posts nothing to the group and creates no queue row — it is
  logged to the error topic only (`lab_intake_unexpected`). The file still lives
  on Telegram and can be resent, and the developer is paged, but the operator
  sees silence on that specific edge. Design accepts «nothing to lose a file
  over» during download; flagging in case the owner wants a bilingual «⚠️ не
  смог загрузить, попробуйте ещё раз» reply on a NULL-anchor download failure
  (would need a placeholder post before download, re-introducing a small F-C5
  flood-surface — hence NOT done here). Owner decides.
- [LOW · process] `/code-review low` (dev-execute §6 mandatory) now routes to a
  high-effort multi-agent Workflow the same skill's own guidance forbids at
  Execute — the single-context `low` path appears unavailable via the Skill
  tool. Did the equivalent single-context pass manually. Proposal: reconcile the
  `code-review` skill's redirect with dev-execute §6 (owner-governed).

## NEXT
Post-work — invoke `dev-post-work`. Execute is COMPLETE: all 20 tasks green
(Batch A `c8d2ff4d..624226ff` + Batch B `e5922fa1..e803bf9b`), suite 5395 passed
/ 1 xfailed (pre-existing), ruff check + mypy strict clean, Execute §6 self-audit
done (`docs/development/ledger.md`). Post-work runs the full-phase quality gate on
the WHOLE phase diff `27b4e397..HEAD`: `/lint` → `/test-quality` → `/audit`
(code-quality slash commands) → `/pr-review-toolkit:review-pr` (the broad
multi-agent sweep deferred from Execute). Fix every finding. Then the Post-work
lifecycle: DELETE this hand-off + the plan + the design + the backlog row (their
work is done; `git log` is the archive), seed the fix-2 phase (§3 rows 10–13 —
Mavzu button, reply ladder + unified photo-card, topic titles/icons/👶, DROP
panel; HeaderAnimator DELETION lives there), surface the «Owner — proposals»
above, commit, /clear. NOTHING is deployed by this phase (master only) — no
`master → main` merge without the owner's explicit ask (deploy gate + no-deploy
rule).

## OUT of scope
- fix-2 (§3 rows 10–13: Mavzu button, reply ladder + unified photo-card,
  topic titles/icons/👶, DROP panel) — own phase, hand-off seeded at fix-1
  Post-work. HeaderAnimator DELETION included there.
- `lab-access-mcp` (§4.14) — own future Design WITH the owner.
- Z-gaps findings batch; F-S1 toast language; WAITING_* stranded callback;
  manager-DM dialog animation; treatment surface; `.claude/rules/*` (read-only).
