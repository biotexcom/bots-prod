# conveyor-2-press-protocol (f8a) — implementation plan

**Goal:** ship the owner-LOCKED RIGHTS & PRESS, DELETION, superseded-keyboard, and
FAILURE-HANDLING protocols over the f7 silent observer, plus the RelayExecutor
idempotent-event fix, three brain tunings, and the re-pointed probe belt.

**Architecture:** every change EXTENDS the shipped f7 substrate — the
`observer_proposals` fate table (mig `conduit/009` adds designated-presser columns),
the `topic_turns` conductor (FAILED outcome + retry alarm + watchman heartbeat), the
`brain_dialog` engine (silent group failures), and the two press handlers. No new
modules; one new migration; two new scheduled jobs.

**Tech stack:** Python 3.13 · aiogram 3.x · asyncpg · redis-py · APScheduler ·
pytest-asyncio (`-n auto`) · Claude CLI probes (`others/acceptance`).

**Executor:** `dev-execute` (main context, task-by-task TDD; subagents FORBIDDEN).

## Context briefing — read FIRST, in this order

1. `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md`
   §4.1–§4.6 + §4.14–§4.16 + §3.1 + §5 — the owner-APPROVED spec. §2's supersession
   record and §3 rows 1–14 bound this phase. NEVER implement parent-design §4.17-C
   smart buttons (superseded).
2. `docs/development/handoff/conveyor-2-press-protocol.md` — LOCKED decisions +
   gotchas (RED wave, voice/press subtlety, parallel-session commit sweep).
3. `docs/system/apps/doctor/observer.md` + `verdict.md` +
   `docs/system/libs/flows/topic-turns.md` — the SHIPPED f7 behaviour being changed.
4. Source: `apps/doctor/features/dialog/handlers.py`,
   `apps/lab/features/dialog/handlers.py`,
   `apps/doctor/services/{decision_rights,verdict_rights,relay_executor,board_service,dialog_service}.py`,
   `libs/flows/{observer_proposals,brain_dialog,topic_turns}.py`,
   `apps/doctor/mcp_tools_observer.py`, `scheduled_jobs.py`.
5. `others/acceptance/conveyor-2/observer/PLAYBOOK.md` — belt mechanics + the
   probe-2 re-point note + harness traps.
6. Display strings: the RU/UZ verbatims live ONLY in the memory file
   `~/.claude/projects/-root-clinic-bot/memory/project_conveyor2_f7_observer_verbatims.md`
   (f8 additions table). This plan references them by template symbol; Execute
   copies the exact strings from there into `_t(ru, uz)` templates. This plan and
   every cycle doc stay 100% English — grep-gate ZERO Cyrillic before each commit
   of docs.

## Global constraints

- Big-bang: NEVER merge to `main`; no interim stubs (`feedback_conveyor_no_interim_stubs`).
- Brain bundles English-only, ZERO Cyrillic (`test_operator_brains_are_pure_english`);
  every brain-touching task invokes `dev-ai-brain` BEFORE editing (design §4.16).
- Group sends/edits ride `GroupSender` (never raw `bot.*` for group traffic);
  deletes ride `delete_messages_chunked` (raw bot — deletes are not the paced budget).
- Bot-own group messages are deletable at ANY age (verified
  `telegram-features/references/messages.md` permission matrix — the 48 h cap binds
  user messages only). NEVER delete what humans typed (design §4.3).
- Toast texts ≤ 200 chars (`answerCallbackQuery` limit, verified
  `telegram-features/references/callback-queries.md`).
- Every new closed string set = `StrEnum`/`Literal`; new data shapes = frozen
  dataclass `slots=True`; migrations additive only (`database.md` §19).
- Clocks from `libs/core/timezone.py` ONLY (`now_tashkent`, `TASHKENT`); never
  naive datetime.
- Test command for any done/green claim: `pytest tests/` (full suite).
  Tight-loop subsets are fine while developing.
- Commit discipline (parallel-session sweep risk — a dirty file
  `docs/development/plans/2026-07-10-dry-4-research-brief.md` from ANOTHER session
  lives in the tree): stage with explicit pathspecs, commit in a SEPARATE Bash call
  (selfverify hook), then `git show --stat HEAD` to confirm nothing foreign rode in.
- The suite was last known green at f7 close (`8b283c1b`, 7028 passed / 1 xfailed).

## Skill audit trail (dev-plan §2)

- READ `python-idioms` — every task writes new lines (guard clauses, StrEnum, suppress).
- READ `error-handling-patterns` — silent-failure protocol, narrow catches, log-or-raise.
- READ `structured-logging` — every task names its events; 100% behavioural capture.
- READ `python-testing-strategies` — TDD steps, AsyncMock at boundaries, factory rows.
- READ `telegram-features` (+ `references/messages.md` delete matrix,
  `references/callback-queries.md` toast limit) — deletes, edits, toasts, keyboards.
- READ `postgres-patterns` — mig 009 additive ALTER, `$1` params, existence-check SELECT.
- READ `redis-patterns` — heartbeat key ops, `scan_iter` (already used by `scan_pending`).
- READ `async-python-patterns` — conductor timers/tasks, supervised spawns, locks.
- SKIP `python-layered-architecture` — no new module/layer: every f8a change extends
  existing files (design §3 rows 1–14 name only existing paths + one SQL file).
- SKIP `python-design-patterns` — no new abstraction/class hierarchy; new types are
  a frozen dataclass + two StrEnums following the in-file precedents.
- SKIP `python-performance` — no hot path: press handlers are UI-rate, cron jobs are
  1/min scans over a handful of Redis keys.
- SKIP `fastapi-patterns` — no API routes touched.
- SKIP `test-quality` — its own "when NOT" excludes thin handlers/gates; the one
  algorithmic piece (backoff table + working-hours arithmetic) gets parametrized
  unit tests (T11), not property tests.
- SKIP `mock-telegram-server` — no NEW Telegram API method (deleteMessages,
  editMessageText, answerCallbackQuery all already mock-served); handler tests
  follow the shipped `test_confirm_commit.py` MagicMock-callback harness.
- SKIP `docker-patterns` / `docker-networking-images` — no deployment change.
- `context7` not needed: no new library; all external surfaces verified against the
  in-repo skills + installed code (ledger below).

## External-API verification ledger (dev-plan §3)

- **aiogram / Telegram Bot API** (installed, exercised throughout the repo):
  - [x] `deleteMessages` 1–100 ids per call — `libs/telegram/delete_messages.py`
    already chunks; bot-own group messages deletable at any age
    (`telegram-features/references/messages.md` §Delete permission matrix).
  - [x] `editMessageText`/`editMessageReplyMarkup` via `GroupSender`
    (`libs/telegram/group_sender.py:234/:282`) — paced, no-op-edit suppressed.
  - [x] `answerCallbackQuery` text 0–200 chars, 15 s window
    (`references/callback-queries.md:10`); both new toasts are short one-liners.
  - [x] errors: `TelegramBadRequest` (no retry), transient set
    `TelegramNetworkError`/`TelegramServerError` (existing `_DEGRADE_ERRORS`
    pattern, `board_service.py:95`); retry semantics unchanged — no new retry code
    on Telegram calls (GroupSender queue absorbs RetryAfter).
- **APScheduler** — no new surface: two more `ScheduledJob` rows using the exact
  `CronTrigger(minute="*")` / `(minute="*/30")` shapes already live in
  `scheduled_jobs.py:301/:277` (`libs/scheduler/scheduler.py::ScheduledJob`,
  `misfire_grace_time=3600`, `coalesce=True`, `max_instances=1` defaults).
- **redis-py** — `SET`/`GET` one string key + the existing `scan_iter` usage
  (`topic_turns.py:194`); no retry decorator (redis-py reconnects; the callers are
  a cron job and the conductor worker — a failed heartbeat write surfaces in the
  worker's own catch). fakeredis serves both in tests (`redis-patterns` §15).
- **asyncpg** — additive `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` (six columns);
  `payload->>'group_key'` text comparison for the existence check ($1 params);
  JSONB codec already registered (`libs/providers/infra.py::_init_connection`).
- No new pip dependency anywhere in this phase → no consumer-shape probe owed.

## Reuse catalog (dev-plan §3)

catalog checked: cards read `cards-libs.md`, `cards-lab.md` + `docs/system/dry-registry.md`
+ `dry` SKILL.md naming glossary. Nearest components — all EXTENDED, none re-invented:
`libs.flows.observer_proposals` (columns + repo methods + hook seam),
`libs.flows.topic_turns` (FAILED + retry + heartbeat), `libs.telegram.group_sender`
(all group edits), `libs.telegram.delete_messages` (all deletes),
`libs.templates.claude_banners` (press-error categories), `apps.lab.services.board_service`
(untouched), `libs.core.uzbek_latin` (unchanged seams). No new component beyond the
design's own probe report (design §"New components/concepts" — reuse probe run at
Design, scoped `--area apps/doctor --area apps/lab --area libs`); this plan adds no
concept outside that list → no probe re-run required. The `observer_proposals` dry
card mentions `append_sent_stamp` — T7 updates the card in the SAME commit
(CLAUDE.md dry exception).

## Norms & safeguards

- Invariants that MUST survive every task (hand-off gotchas):
  1. `_pending_or_drop` re-resolve UNDER the topic lock (double-press safety).
  2. `RelayExecutor` resumability via the relay stamp (`row.relay` present → never
     re-send).
  3. `expire_pending_for_topic` stays wired in BOTH topic sweeps — no new expirer.
  4. The lab `_classify_reply` fallback (confirm without `kind` → `verdict`) is
     mutation-pinned — do not "fix".
  5. Lab General updates arrive with `message_thread_id=None`, never 1 (F-2A-1).
  6. G5 drift-lock: only the two group runners construct `BrainTurnDeps(observer=True)`.
- Voiced matrix is UNCHANGED: `record_response`/`record_decision` keep gating the
  CITED author through the f7 matrix. Only the FINGER gate changes (grill #1).
- Logging: every new path emits structured events named per task; INFO for
  behaviour, ERROR only for pages (`logging.md`).
- New enums: `PressClass` (`qa`|`instruction`), `PresserCriterion`
  (`author_relay`|`doctor_decision`) — brain-facing vocabularies pinned in
  `test_brain_contract.py` (design grill #9).
- Lint: ruff families F E W I UP B C4 SIM RET PTH TC; snippets below are ≤88 cols.

## Clarify log (all resolved — nothing open)

1. **`resolve_press_actor` shape** — pure sync registry lookup: the presser's duty
   row in THIS group, excluding `VERDICT_OVERRIDE` (chief) → `DoctorActor`; nurse /
   manager / owner / stranger → None. No repo call → not async. (Design §4.1: duty
   doctor ONLY, both groups, all kinds.)
2. **`resolve_decision_actor` is RENAMED `resolve_voiced_actor`** (design §4.1
   names both resolvers). Call sites repointed: `verdict_rights.py`,
   `mcp_tools_decision.py`, `dialog_service.py`, `tests/.../test_decision_rights.py`,
   probes 04/05/07 (T15). No compatibility alias (big-bang, nothing on prod).
3. **Legacy rows with NULL presser columns** — decisions fall back to
   `resolve_press_actor`; doctor relay rows stay f7-ungated (any admitted member);
   lab rows fall back to any-operator (design §4.1 fallback sentence). Only
   scratch/dev rows can predate mig 009.
4. **Clarify rows** have no designated presser and no decision kind → the gate
   passes ◀ for any admitted member (a clarify is not a decision; §4.1 gates
   decision proposals + relays).
5. **`dialog_msg_ids` must stop carrying HUMAN message ids.** Both runners today
   append the batch's human `line.message_id`s (doctor `runner.py:238-241`, lab
   `runner.py:297-299`), so ✅/◀ cleanup deletes what humans typed — forbidden by
   design §4.3 "Never deleted: everything humans typed". Fix at the source (T6):
   the list carries BOT message ids only (its other consumer,
   `_retire_live_keyboards`, only ever needed bot keyboards).
6. **Lab commit shape** — `_commit_lab_verdict` stops POSTING the final body
   message entirely (design §4.3 retires the stamped final message; posting a
   message only to delete it wastes a paced group send and flickers). Visible
   outcome is byte-identical to post-then-delete: after ✅ the operator's own words
   remain, the confirm screen disappears, the manager's badge lights via the sink
   event. Sink-first ordering: sink failure keeps the dialog open for retry (the
   current visible-but-unbadged half-state dies with the post).
7. **Heartbeat home** — `TopicTurnQueue` (it owns the Redis handle); the conductor
   touches it after every COMMITTED batch (POSTED/SILENT/DROPPED — any completed
   turn), covering both surfaces + startup flush + retry runs with one writer.
8. **First-failure page routing** — the conductor owns the per-topic
   `failure_streak`; it rides `BatchInfo.failure_streak` → the runners pass it into
   `run_topic_turn(failure_streak=…)` → the engine calls `log_claude_error`
   (pages) only when `failure_streak == 0`, logs INFO on retries. Runner-crash
   failures (`topic_batch_failed`) page on the 0→1 transition in the conductor
   itself, INFO after.
9. **Outdated-press detection** — a press is "on an outdated message" when the
   resolved pending row exists but `row.proposal_msg_id != cb.message.message_id`
   (multi-part confirms are safe: `set_msg_id` stores `msg_ids[-1]`, the keyboard
   carrier). Then: strip the pressed keyboard + `outdated_toast` + nothing runs.
   No pending row at all → today's silent strip stays (design §4.4).
10. **`propose_relay` attachment file messages** are not tracked in f8a — after ✅
    deletion of the proposal message they remain until f8b's `album_msg_ids`
    tracking (design grill #10, hand-off CLOSED item). Accepted residual.
11. **Press-error classification** reuses `ClaudeBannerTemplates.classify_error`
    over `str(exc)` (design §4.5 names the classified set); non-Claude failures
    mostly land `unknown` → the next-press toast falls back to
    `FlowPrompts.brain_could_not_process()`.
12. **`verdict_actor_for`** (`dialog_service.py:100`) has zero callers (grep) —
    T2 deletes it with its tests, replacing the press seam with `press_actor_for`.
13. **Side-by-side pending proposals (Amendment 1).** Supersede is PER-KIND
    (`pending_of_kind`, `observer_proposals.py:273/:425`), so a pending VERDICT
    and a pending RELAY_OUT legally coexist — and the T15 companion-relay tuning
    makes that MORE common. Therefore the press-side resolve goes BY THE PRESSED
    MESSAGE ID first (`pending_by_msg_id`, T1) on BOTH surfaces; the
    stash/latest fallback only classifies outdated-vs-stale. This also closes a
    latent f7 ambiguity where a press could commit a different pending row than
    the one on the pressed screen.

## Task graph

Order: T1 → T2 → T3 → T4 → T5[P] → T6 → T7 → T8 → T9 → T10 → T11 → T12 → T13[P]
→ T14 → T15 → T16. [P] = may run any time after its stated dependency.
T1 unblocks T3/T4/T12/T13; T2 unblocks T4; T6 unblocks T7/T8/T9; T11 unblocks T12.
T5 depends only on T1 (bump on gate refusal); T13 only on T1.

---

### Task 1 — Migration `conduit/009` + `ProposalRow`/repo extensions

**Files:**
- Create: `db/migrations/conduit/009_designated_presser.sql`
- Modify: `libs/flows/observer_proposals.py` (row type, `_row_from`, `insert_raise`,
  new repo methods, new enums/dataclass)
- Test: `tests/libs/flows/test_observer_proposals.py`,
  `tests/libs/test_migrate_fresh_db.py:77`

**Interfaces (produces):**
```python
class PressClass(StrEnum):
    QA = "qa"
    INSTRUCTION = "instruction"

class PresserCriterion(StrEnum):
    AUTHOR_RELAY = "author_relay"
    DOCTOR_DECISION = "doctor_decision"

@dataclass(frozen=True, slots=True)
class DesignatedPresser:
    telegram_id: int
    role: str          # SpeakerRole value: doctor|chief_doctor|nurse
    name: str

# ProposalRow gains (defaulted, appended after `created_at`):
#   designated_presser_id: int | None = None
#   designated_presser_role: str | None = None
#   designated_presser_name: str | None = None
#   presser_criterion: str | None = None
#   presser_rationale: str | None = None
#   last_press_error: str | None = None
# insert_raise gains keyword-only, defaulted:
#   designated_presser: DesignatedPresser | None = None
#   presser_criterion: PresserCriterion | None = None
#   presser_rationale: str | None = None
# New repo methods:
async def set_press_error(self, pid: int, category: str) -> None: ...
async def record_relay_event_id(self, pid: int, event_id: int) -> None: ...
async def pending_by_msg_id(
    self, chat_id: int, thread_id: int | None, msg_id: int
) -> ProposalRow | None: ...
    # SELECT * WHERE {_TOPIC_WHERE} AND proposal_msg_id = $3 AND fate IS NULL
    # — the press-side "which proposal does THIS message belong to" resolve.
    # Amendment-1 rationale: supersede is PER-KIND, so a pending VERDICT and a
    # pending RELAY_OUT legally coexist; resolving by stash/latest alone would
    # mis-target the press and mis-fire the outdated toast on the second one.
```

- [ ] **Step 1: failing tests** — extend `tests/libs/flows/test_observer_proposals.py`
  (real-DB file; follows its existing fixtures):

```python
async def test_insert_raise_stores_designated_presser(repo, topic) -> None:
    pid = await repo.insert_raise(
        **topic,
        kind=ObserverProposalKind.VERDICT,
        confidence=ProposalConfidence.CONFIDENT,
        summary="s", payload={}, trigger_span={}, model="m",
        designated_presser=DesignatedPresser(
            telegram_id=500, role="doctor", name="Duty Doctor"
        ),
        presser_criterion=PresserCriterion.DOCTOR_DECISION,
        presser_rationale="case duty",
    )
    row = await repo.get(pid)
    assert row.designated_presser_id == 500
    assert row.designated_presser_role == "doctor"
    assert row.designated_presser_name == "Duty Doctor"
    assert row.presser_criterion == "doctor_decision"
    assert row.last_press_error is None

async def test_set_press_error_and_relay_event_id(repo, topic) -> None:
    pid = await repo.insert_raise(**topic, kind=ObserverProposalKind.RELAY_OUT,
        confidence=ProposalConfidence.CONFIDENT, summary="s", payload={},
        trigger_span={}, model="m")
    await repo.set_press_error(pid, "timeout")
    await repo.record_relay_event_id(pid, 7100)
    row = await repo.get(pid)
    assert row.last_press_error == "timeout"
    assert row.relay == {"event_id": 7100}

async def test_pending_by_msg_id_resolves_across_kinds(repo, topic) -> None:
    pid_v = await repo.insert_raise(**topic, kind=ObserverProposalKind.VERDICT, ...)
    pid_r = await repo.insert_raise(**topic, kind=ObserverProposalKind.RELAY_OUT, ...)
    await repo.set_msg_id(pid_v, 601)
    await repo.set_msg_id(pid_r, 602)
    assert (await repo.pending_by_msg_id(chat, thread, 602)).id == pid_r
    assert (await repo.pending_by_msg_id(chat, thread, 601)).id == pid_v
    assert await repo.pending_by_msg_id(chat, thread, 603) is None
    await repo.set_fate(pid_r, ProposalFate.CANCELLED, actor_id=1)
    assert await repo.pending_by_msg_id(chat, thread, 602) is None  # fated
```
  (Adapt the `topic`/`repo` fixture spelling to the file's existing helpers —
  it builds kwargs dicts for `insert_raise` already.)

- [ ] **Step 2: run** `pytest tests/libs/flows/test_observer_proposals.py -x -q` —
  expect FAIL (`DesignatedPresser` ImportError; unknown column after import fix).
- [ ] **Step 3: implement** — migration (all additive):

```sql
-- f8a press protocol (design §4.1/§4.5): who is DESIGNATED to press each
-- proposal, and the stashed category of the last failed press.
ALTER TABLE call_bot.observer_proposals
  ADD COLUMN IF NOT EXISTS designated_presser_id   bigint,
  ADD COLUMN IF NOT EXISTS designated_presser_role text,
  ADD COLUMN IF NOT EXISTS designated_presser_name text,
  ADD COLUMN IF NOT EXISTS presser_criterion       text,
  ADD COLUMN IF NOT EXISTS presser_rationale       text,
  ADD COLUMN IF NOT EXISTS last_press_error        text;
```
  Repo: extend `_INSERT` column list + `$12..$14` params (id/role/name packed from
  `designated_presser`), criterion/rationale; `set_press_error` = simple UPDATE;
  `record_relay_event_id` mirrors `record_relay_answered`'s
  `coalesce(relay,'{}'::jsonb) || jsonb_build_object('event_id', $2::bigint)`.
- [ ] **Step 4: re-pin the fresh-DB count** — `tests/libs/test_migrate_fresh_db.py:77`
  → `assert applied == 45  # 22 call_bot + 3 potential + 8 lab + 9 conduit + 3 doctor`.
- [ ] **Step 5: run** `pytest tests/libs/flows/test_observer_proposals.py tests/libs/test_migrate_fresh_db.py -q`
  — expect PASS; then `pytest tests/ -q` — expect green (columns are additive,
  `ProposalRow` fields are defaulted so existing constructors still build).
- [ ] **Step 6: commit** —
  `git add db/migrations/conduit/009_designated_presser.sql libs/flows/observer_proposals.py tests/libs/flows/test_observer_proposals.py tests/libs/test_migrate_fresh_db.py`
  then commit `feat(f8a-T1): designated-presser columns + press-error stash (mig conduit/009)`.

**DoD:** fresh DB applies 45 migrations; a raise stores the presser triple;
`set_press_error`/`record_relay_event_id` round-trip. Rollback: additive columns —
revert commit, columns stay unused (harmless).

---

### Task 2 — Rights split: `resolve_voiced_actor` + `resolve_press_actor`

**Files:**
- Modify: `apps/doctor/services/decision_rights.py`,
  `apps/doctor/services/verdict_rights.py:71-84`,
  `apps/doctor/mcp_tools_decision.py:24/:140`,
  `apps/doctor/services/dialog_service.py:100-137`
- Test: `tests/apps/doctor/services/test_decision_rights.py`,
  `tests/apps/doctor/services/test_verdict_rights.py:84` (comment repoint),
  `tests/apps/doctor/services/test_dialog_service.py` (grep-verified: it pins
  NEITHER old method — add the `press_actor_for` / `designated_presser_for` /
  `is_clinic_member` unit tests there, on the file's existing registry fixtures)

**Interfaces (produces):**
```python
# decision_rights.py
async def resolve_voiced_actor(...) -> VerdictActor | None:
    # byte-identical body of today's resolve_decision_actor — RENAME ONLY

def resolve_press_actor(
    registry: DoctorRegistry, *, tg_group_id: int, telegram_id: int
) -> DoctorActor | None:
    """WHO MAY PRESS the buttons of a decision proposal: the group's duty
    doctor ONLY (both groups, all kinds). Chief/nurse/manager/owner -> None."""

# dialog_service.py — replaces decision_actor_for + verdict_actor_for:
def press_actor_for(self, topic: TopicCase, *, telegram_id: int) -> DoctorActor | None
async def designated_presser_for(self, topic: TopicCase) -> DesignatedPresser | None
async def is_clinic_member(self, topic: TopicCase, *, telegram_id: int) -> bool
    # a registry duty holder (incl. the chief) OR a nurse of this group —
    # the T4 named-toast audience test; managers/owner/strangers -> False.
    # Impl: self._registry.duty_row_for(...) is not None
    #       or await self._registry_repo.is_nurse_of_group(
    #              group_db_id=topic.cfg.group_db_id, telegram_id=telegram_id)
```

- [ ] **Step 1: failing tests** — rewrite the docstring + matrix in
  `test_decision_rights.py`: keep every existing voiced test but call
  `resolve_voiced_actor`; ADD the press matrix:

```python
def _press(telegram_id: int, *, g: int = 1) -> DoctorActor | None:
    return resolve_press_actor(
        _registry(), tg_group_id=_G1_TG if g == 1 else _G2_TG,
        telegram_id=telegram_id,
    )

def test_press_duty_doctor_only_in_both_groups() -> None:
    assert isinstance(_press(_DOCTOR1_TG, g=1), DoctorActor)
    assert isinstance(_press(_DOCTOR2_TG, g=2), DoctorActor)

def test_press_chief_nurse_stranger_all_refused() -> None:
    for g in (1, 2):
        assert _press(_CHIEF_TG, g=g) is None
        assert _press(_NURSE_TG, g=g) is None
        assert _press(_STRANGER_TG, g=g) is None
```
- [ ] **Step 2: run** `pytest tests/apps/doctor/services/test_decision_rights.py -x -q`
  — expect FAIL (`resolve_press_actor`/`resolve_voiced_actor` ImportError).
- [ ] **Step 3: implement** — rename the function (docstring: the VOICED half of
  the f8 split); add:

```python
def resolve_press_actor(
    registry: DoctorRegistry, *, tg_group_id: int, telegram_id: int
) -> DoctorActor | None:
    row = registry.duty_row_for(tg_group_id=tg_group_id, telegram_id=telegram_id)
    if row is None or row.duty is DoctorDutyKind.VERDICT_OVERRIDE:
        return None
    return DoctorActor(clinician_id=row.doctor_id)
```
  Repoint imports/calls in `verdict_rights.py` (delegation comment too),
  `mcp_tools_decision.py`, and in `dialog_service.py` replace
  `decision_actor_for` + the caller-less `verdict_actor_for` (clarify #12) with:

```python
def press_actor_for(
    self, topic: TopicCase, *, telegram_id: int
) -> DoctorActor | None:
    return resolve_press_actor(
        self._registry,
        tg_group_id=topic.cfg.tg_group_id,
        telegram_id=telegram_id,
    )

async def designated_presser_for(self, topic: TopicCase) -> DesignatedPresser | None:
    """The case DUTY doctor as the row-stamped designated presser (f8a)."""
    case = topic.case
    row = (
        self._registry.duty_for(case.doctor_id, case.group_db_id)
        if case.group_db_id is not None
        else None
    ) or self._registry.duty_row_for_doctor(case.doctor_id)
    if row is None:
        return None
    return DesignatedPresser(
        telegram_id=row.doctor_telegram_id,
        role="doctor",
        name=row.doctor_full_name,
    )
```
  NOTE: `apps/doctor/features/dialog/handlers.py:285` still calls
  `decision_actor_for` — it goes RED here and is fixed in T4; to keep this task
  independently green, leave a one-line shim in `dialog_service.py`
  (`decision_actor_for = ...` delegating to the voiced matrix) and DELETE the shim
  in T4. The shim carries a `# f8a T4 removes` comment.
- [ ] **Step 4: run** `pytest tests/apps/doctor/services -q` — expect PASS.
- [ ] **Step 5: commit** — pathspec the four source files + tests;
  `feat(f8a-T2): voice/press split — resolve_voiced_actor + resolve_press_actor`.

**DoD:** voiced matrix tests green under the new name; press matrix pinned (duty
doctor only, both groups); grep `resolve_decision_actor` hits ONLY probes (T15) and
docs (T16). Risk: a missed call site — mitigated by the repo-wide grep in Step 3.

---

### Task 3 — Designated presser at raise: fate hook + `propose_relay` args

**Files:**
- Modify: `libs/flows/observer_proposals.py::build_reply_fate_hook`,
  `apps/doctor/features/dialog/runner.py` (precompute + pass through),
  `apps/doctor/mcp_tools_observer.py` (schema + validation + payload + columns)
- Test: `tests/libs/flows/test_observer_proposals.py` (hook),
  `tests/apps/doctor/features/dialog/test_runner.py` (wiring),
  `tests/apps/doctor/test_mcp_tools_observer.py`,
  `tests/apps/doctor/test_brain_contract.py` (vocab pins)

**Interfaces:**
```python
# build_reply_fate_hook gains keyword-only, defaulted:
#   decision_presser: DesignatedPresser | None = None
# Hook behaviour: decision kinds (verdict/repeat_entry/program_switch) write
# designated_presser=decision_presser, criterion=DOCTOR_DECISION,
# rationale=facts.get("press_rationale"); CLARIFY writes none.
# _PROPOSE_RELAY_SCHEMA gains required "author_message_id" (integer),
# "press_class" (enum ["qa","instruction"]), optional "press_rationale" (string).
# propose_relay payload gains "press_class"; the row gets designated presser =
#   qa -> the AUTHOR resolved via ToolContext.speakers + resolve_speaker
#   instruction -> the case duty doctor (same row as T2 designated_presser_for)
# criterion: qa -> AUTHOR_RELAY, instruction -> DOCTOR_DECISION.
```

- [ ] **Step 1: failing tests.**
  Hook test (`test_observer_proposals.py`, extend the existing
  `build_reply_fate_hook` block):

```python
async def test_hook_stamps_decision_presser_on_decision_kinds(pool) -> None:
    hook = build_reply_fate_hook(
        ..., decision_presser=DesignatedPresser(500, "doctor", "Duty"),
    )
    await hook(ReplyPosted(body="v", is_confirm=True,
        facts_raw='{"kind": "repeat_entry"}', msg_ids=(11,)))
    row = ...latest row...
    assert row.designated_presser_id == 500
    assert row.presser_criterion == "doctor_decision"

async def test_hook_leaves_clarify_unstamped(pool) -> None:
    ...is_confirm=False... -> row.designated_presser_id is None
```
  Tool tests (`test_mcp_tools_observer.py` — the file's `_tool`/ctx harness):
  - missing `author_message_id`/`press_class` → refusal text names the missing arg;
  - `press_class="qa"` + `author_message_id` known in `ctx.speakers` → row stamped
    with the AUTHOR's id and criterion `author_relay`;
  - `press_class="instruction"` → row stamped with the duty doctor's id;
  - `author_message_id` not in `ctx.speakers` → refusal directing to cite a `#id`
    from INPUT (mirror the `record_response` citation refusal wording style).
  Brain-contract additions (`test_brain_contract.py`):

```python
def test_press_class_vocabulary_pinned() -> None:
    from libs.flows.observer_proposals import PressClass
    text = _brain_text()
    for m in PressClass:
        assert f"`{m.value}`" in text
```
  (`author_message_id`/`press_class`/`press_rationale` are auto-pinned by the
  existing schema-driven `test_new_tool_names_and_args_are_spelled` — they will go
  RED until T15 lands the brain text; SEQUENCE: mark them `xfail(strict=True,
  reason="f8a T15 brain text")` here and REMOVE the marker in T15.)
- [ ] **Step 2: run** the three files — expect FAIL (unknown kwargs / schema).
- [ ] **Step 3: implement.** Runner: resolve once per batch
  `presser = await dialog.designated_presser_for(topic)` and pass
  `decision_presser=presser` into `build_reply_fate_hook`. Hook: thread the values
  into `insert_raise` only when `kind in {VERDICT, REPEAT_ENTRY, PROGRAM_SWITCH}`.
  Tool: extend `_RelayArgs` (+`author_id`, `press_class`, `press_rationale`);
  author resolution:

```python
author_raw = args.get("author_message_id")
if not isinstance(author_raw, int) or author_raw is True:
    return _refuse(...)
speakers = ctx.speakers or {}
author_id = speakers.get(MessageId(author_raw))
if author_id is None:
    return _refuse("propose_relay", "unknown author_message_id",
        "refused: author_message_id must be the #id of an INPUT line "
        "you actually saw — copy it verbatim", ctx)
```
  Role/name for a qa author: `resolve_speaker(registry, registry_repo, checker,
  tg_group_id=..., group_db_id=..., telegram_id=int(author_id))`. **Amendment 2
  (Execute-time correction): `ManagerAuthChecker` is REQUEST-scoped
  (`ManagerProvider.scope = Scope.REQUEST`), NOT APP — the plan's earlier
  "APP-scoped" claim was wrong. `ctx.container` is the APP parent, so the checker
  is resolved by opening a request scope, the shipped `board/__init__.py:96`
  precedent: `async with ctx.container() as request: checker = await
  request.get(ManagerAuthChecker)` (`DoctorRegistryRepository` is APP-scoped and
  can be got from either).** `registry` is `await ctx.container.get(DoctorRegistry)`
  (APP). A None speaker → the same citation refusal. Managers/owner CAN author a
  relayed Q&A line (they are legal speakers); their role rides the row as resolved.
  The test `_Container` gains `__call__`/`__aenter__`/`__aexit__` returning itself
  so the request-scope open works against the stub.
  NOTE: propose_relay's tool_context is built with `confirmed=False` on batch
  turns and carries `speakers` (doctor runner `_tool_context(speakers=...)`) —
  already wired, `runner.py:292`.
- [ ] **Step 4: run** the three test files + `pytest tests/apps/doctor -q` — PASS
  (except the two strict-xfails waiting for T15).
- [ ] **Step 5: commit** —
  `feat(f8a-T3): designated presser stamped at raise; propose_relay author/press_class`.

**DoD:** every new decision raise carries the duty doctor triple; a qa relay
carries its author; an instruction relay carries the duty doctor; unknown author
refused. Risk: none destructive — columns nullable, fallbacks in T4 cover NULLs.

---

### Task 4 — Doctor press gate on ✅/✏️/◀ + named/outdated toasts + owner off allow-list

**Files:**
- Modify: `apps/doctor/features/dialog/handlers.py` (`_press_gate`,
  `_run_doctor_confirm`, `on_doctor_edit`, `on_doctor_cancel`, `_flash_toast`),
  `libs/templates/observer.py` (+`press_owner_toast(name)`, +`outdated_toast()`),
  `apps/doctor/features/board/__init__.py::_make_is_allowed` (drop OWNER branch),
  `apps/doctor/services/dialog_service.py` (delete the T2 shim)
- Test: `tests/apps/doctor/features/dialog/test_confirm_commit.py`,
  `tests/apps/doctor/features/board/test_guard.py`,
  `tests/libs/templates/test_observer_templates.py`

**Interfaces:**
```python
# ObserverTemplates gains (RU/UZ strings copied VERBATIM from the f8 table in
# the verbatims memory - never invented here):
@staticmethod
def press_owner_toast(name: str) -> str: ...   # named wrong-presser toast
@staticmethod
def outdated_toast() -> str: ...               # superseded-message press toast

# handlers.py — the new gate contract (returns None = nothing may run):
async def _press_gate(cb, callback_answer, *, dialog, proposals, topic, data,
                      presser_id) -> tuple[ProposalRow, DesignatedPresser | None,
                                           DecisionKind | None] | None
```

Gate order (design §4.1 + clarify #9, amended — resolve by the PRESSED message
FIRST, because side-by-side pending kinds are legal):
1. `row = await proposals.pending_by_msg_id(chat, thread, cb.message.message_id)`
   — found → THIS is the pressed proposal (commit-what-is-on-screen, exact);
2. not found → `resolve_pending_row` (stash → latest fallback):
   a. a pending row exists → the pressed message is NOT any pending proposal's
      message → OUTDATED: strip the PRESSED message's keyboard, toast
      `ObserverTemplates.outdated_toast()`, log `observer_outdated_press`
      (INFO, resolved pid + pressed_msg_id), return None;
   b. nothing pending → silent strip + `observer_confirm_stale_row` (unchanged);
3. required presser: columns triple if `designated_presser_id` present; else
   decision kind → `dialog.designated_presser_for(topic)` fallback; else (legacy
   relay / clarify) → None = ungated;
4. mismatch → `await dialog.is_clinic_member(topic, telegram_id=presser_id)`
   (T2) → True: toast `press_owner_toast(required.name)` + log
   `observer_press_owner_refused` (INFO: pid, kind, manager_id, required_id);
   False: `TopicGroupTemplates.no_access()` +
   `observer_confirm_refused_no_rights` (unchanged name). EITHER WAY
   `bump_wrong_role(row.id)`, keyboard survives. No new handler DI dep —
   the service carries the registry + nurse lookup.

The SAME gate wraps ✏️ (`on_doctor_edit` — becomes `@inject` with
`@flags.callback_answer(pre=False)`; decorator order `@router → @flags → @inject`,
handlers.md §12; a legal-presser ✏️ stays a silent no-op) and ◀
(`on_doctor_cancel` — gate BEFORE any fate write/cleanup; refused press leaves the
dialog untouched). BOTH need the case for the member/presser checks: add
`dialog: FromDishka[DoctorDialogService]` (edit: cb+callback_answer+state+dialog+
proposals = within the 5-dep cap; cancel likewise) and resolve
`topic = await dialog.case_for_topic(...)`; **topic None (case gone mid-dialog)
→ proceed UNGATED exactly as today** (nothing to gate against; the rare-race
log lines already exist). Clarify rows and topic-less presses stay member-open.

- [ ] **Step 1: failing tests** — in `test_confirm_commit.py` (reuse `_row()`
  by adding designated fields where needed):

```python
def _designated_row(**kw):
    return replace(_row(**kw), designated_presser_id=_DOCTOR_TG,
                   designated_presser_role="doctor",
                   designated_presser_name="Duty Doctor")

async def test_wrong_clinic_presser_gets_named_toast() -> None:
    # nurse presses a VERDICT row designated to the duty doctor
    mocks = _mocks(row=_designated_row())
    cb = _cb(from_id=_NURSE_TG)   # _NURSE_TG must resolve as nurse: mock
    ...                            # registry_repo.is_nurse_of_group -> True
    cb.answer.assert_awaited_once_with(
        text=ObserverTemplates.press_owner_toast("Duty Doctor"))
    mocks["proposals"].bump_wrong_role.assert_awaited_once()

async def test_stranger_still_gets_no_access_toast() -> None: ...
async def test_outdated_message_press_toasts_and_strips() -> None:
    # row.proposal_msg_id=610 but cb.message.message_id=555
async def test_cancel_by_wrong_presser_refused_dialog_intact() -> None: ...
async def test_edit_by_wrong_presser_toasts() -> None: ...
async def test_relay_row_press_gated_by_author() -> None:
    # RELAY_OUT row designated to author 800; press by 500 -> named toast
async def test_legacy_null_presser_relay_stays_ungated() -> None: ...
async def test_side_by_side_pending_press_resolves_by_message_id() -> None:
    # pending VERDICT (msg 610, stashed pid) AND pending RELAY_OUT (msg 611);
    # press on 611 -> pending_by_msg_id resolves the RELAY row, NO outdated
    # toast, RelayExecutor invoked — never the verdict confirm_turn
```
  In `test_guard.py`: flip `test_active_owner_allowed` →
  `test_active_owner_denied` (D5 is superseded by f8a row 4); inactive-owner test
  collapses into it. In `test_observer_templates.py`: RU + UZ branch asserts for
  both new templates comparing against the template call itself under
  `_lang_var.set(...)` (copy expected literals from the verbatims memory INTO THE
  TEST ONLY — tests may carry RU/UZ strings, cycle docs may not).
  Also DELETE `test_relay_row_press_is_not_rights_gated` (Clarify 6 is superseded
  by design §4.1 — relays are author-gated now) and re-point
  `test_press_rights_gate_by_row_kind` / `test_nurse_press_is_refused_*` to the
  new gate semantics (stranger → no_access; nurse on designated row → named toast).
- [ ] **Step 2: run** `pytest tests/apps/doctor/features/dialog/test_confirm_commit.py -x -q`
  — expect FAIL (no `press_owner_toast`, old gate).
- [ ] **Step 3: implement** — templates first (strings from the verbatims memory;
  the doctor group is force-RU so the UZ half is the formal `_t` mirror the memory
  proposes), then the gate + the two extra handlers + `_flash_toast` loses its
  `strip` parameter entirely (strip-on-success arrives with the deletion tasks:
  verdicts edit-in-place T9, relays delete T7 — a failed press must keep live
  buttons, design §4.5). Drop the OWNER branch in `_make_is_allowed` (duty holders
  + nurses only; docstring updated). Delete the T2 shim.
- [ ] **Step 4: run** `pytest tests/apps/doctor -q` — expect PASS.
- [ ] **Step 5: commit** — `feat(f8a-T4): duty-doctor press gate, named+outdated toasts, owner off doctor allow-list`.

RED-wave note: `tests/apps/doctor/scenarios/test_verdict_flow_e2e.py` drives
`on_doctor_confirm` end-to-end — its presser must be the DUTY DOCTOR of its
fixture registry (and its rows carry no designated columns → decision fallback
path). Expect re-points there; run it explicitly in Step 4.

**DoD:** all three buttons gated; named toast only for clinic members; outdated
press toasts + strips; a side-by-side second pending proposal presses correctly
by its own message id; owner writes no longer pass the doctor-group guard; probes
untouched (T15 re-points). Risk: over-gating clarifies — covered by
`test_legacy_null_presser_relay_stays_ungated` + a clarify-cancel test.

---

### Task 5 — Lab: three buttons operator-only + General-press crash fix  [P after T1]

**Files:**
- Modify: `apps/lab/features/dialog/handlers.py` (`_confirm_gate`,
  `on_lab_confirm`, `on_lab_edit`, `on_lab_cancel`)
- Test: `tests/apps/lab/features/dialog/test_lab_dialog.py`

**Interfaces:** `_confirm_gate` becomes async, takes `dishka_container`, resolves
`LabPartnersRepository` (existing provider `apps/lab/providers/lab.py:39`), and:
- non-operator presser → toast `TopicGroupTemplates.no_access()` +
  `bump_wrong_role(row.id)` when a pending row resolves (skip when None) + log
  `lab_press_refused_not_operator` (INFO: lab_id, manager_id) → None. Same check
  in `on_lab_edit` (becomes `@inject`) and `on_lab_cancel` BEFORE any effect.
- `thread_id is None` (General, F-2A-1): AFTER the operator check, log
  `lab_confirm_general_ignored` (INFO) and return None — the assert dies; General
  presses stay out of scope until f8c but must not crash.
- The owner MESSAGE bypass in the lab guard is untouched (design §4.1 last
  paragraph — only the BUTTONS refuse non-operators).
- OUTDATED presses (design §3 row 8 covers BOTH press handlers): `_press_row`
  resolves `pending_by_msg_id(chat, thread, cb.message.message_id)` FIRST, then
  the stash/latest fallback; fallback-resolved + pending-exists → strip the
  pressed keyboard + `ObserverTemplates.outdated_toast()` (UZ half per the
  verbatims memory) + `observer_outdated_press`, nothing commits.
- RED-wave note: `tests/apps/lab/e2e/test_lab_dialog_e2e.py` presses with
  `from_user.id = 9001` — seed 9001 into `lab_partner_operators` in that
  fixture (or the gate refuses and the e2e goes red); run the e2e explicitly in
  Step 4.

- [ ] **Step 1: failing tests** (`test_lab_dialog.py` — its `_Mocks` harness):
  `test_lab_confirm_refused_for_non_operator`, `test_lab_cancel_refused_for_non_operator`,
  `test_lab_edit_refused_for_non_operator` (toast + no commit/no fate/no delete),
  `test_lab_confirm_on_general_thread_logs_and_drops` (no AssertionError).
- [ ] **Step 2: run** `pytest tests/apps/lab/features/dialog -x -q` — FAIL
  (assert crash on General; no operator refusal).
- [ ] **Step 3: implement** (operator check via
  `await container.get(LabPartnersRepository)` then
  `await repo.is_operator(cb.from_user.id, cfg.lab_id)`).
- [ ] **Step 4: run** `pytest tests/apps/lab -q` — PASS.
- [ ] **Step 5: commit** — `feat(f8a-T5): lab buttons operator-only; General press no longer crashes`.

**DoD:** a non-operator press on any of the three lab buttons toasts + bumps and
changes nothing; a General ✅ logs and drops. Risk: none (gate-only).

---

### Task 6 — Deletion prerequisite: `dialog_msg_ids` carries BOT messages only

**Files:**
- Modify: `apps/doctor/features/dialog/runner.py:236-242` (drop
  `*(ln.message_id ...)` from `dialog_msg_ids`),
  `apps/lab/features/dialog/runner.py:296-303` (same)
- Test: `tests/apps/doctor/features/dialog/test_runner.py`,
  `tests/apps/lab/features/dialog/test_lab_dialog.py` (runner block),
  `tests/apps/doctor/features/dialog/test_confirm_commit.py` (cancel/cleanup asserts)

Rationale (clarify #5): design §4.3 "Never deleted: everything humans typed" —
today ✅/◀ cleanup feeds human line ids into `delete_messages_chunked`.
`speaker_map` keeps carrying the human ids (citation needs them); only the
cleanup/keyboard list changes.

- [ ] **Step 1: failing test** —

```python
async def test_runner_tracks_only_bot_messages_for_cleanup() -> None:
    # drive one batch; then:
    data = await state.get_data()
    assert line.message_id not in data["dialog_msg_ids"]
    assert str(line.message_id) in data["speaker_map"]   # citation intact
```
  plus a cancel-path assert in `test_confirm_commit.py`: the ids handed to
  `delete_messages_chunked` contain NO human line id.
- [ ] **Step 2: run** the two runner test files — expect FAIL (ids present today).
- [ ] **Step 3: implement** — remove the two extends; lab keeps `reply_target`
  logic untouched.
- [ ] **Step 4: run** `pytest tests/apps/doctor tests/apps/lab -q` — PASS.
- [ ] **Step 5: commit** — `fix(f8a-T6): never delete human messages — dialog_msg_ids is bot-only`.

**DoD:** after any batch, `dialog_msg_ids` ∩ human line ids = ∅; ◀ leaves human
messages standing. Risk: a test somewhere pins the old mixed list — the Step 2 run
surfaces it; re-point in the same task.

---

### Task 7 — Relay ✅ deletes the confirmation; stamps retired everywhere

**Files:**
- Modify: `apps/doctor/services/relay_executor.py` (delete instead of stamp),
  `apps/lab/features/dialog/handlers.py` (drop the stamp import/use — full rework
  lands in T8; this task only removes `append_sent_stamp`) **+ the MINIMAL lab
  test re-point in the SAME task: `test_lab_confirm_writes_fate_and_uz_stamp`
  drops its stamp-text assert (keeps fate + final-post asserts until T8) — else
  this task's full-suite run is red**,
  `libs/flows/observer_proposals.py` (DELETE `append_sent_stamp`),
  `libs/templates/observer.py` (DELETE `proposal_sent_stamp`,
  `recipient_lab_name`, `recipient_manager_name`; keep `relay_preview_to_lab`,
  `relay_preview_to_manager`, `relay_no_manager`),
  `.claude/skills/dry/cards-libs.md` (observer_proposals card: drop the
  `append_sent_stamp` sentence — same-commit card sync)
- Test: `tests/apps/doctor/services/test_relay_executor.py`,
  `tests/libs/flows/test_observer_proposals.py:245-266` (stamp tests die),
  `tests/libs/templates/test_observer_templates.py`

**Interfaces:** `RelayExecutor.execute` success order becomes: delivery →
`record_relay_sent` → `doctor_message` event → fate → **delete the proposal
message** (`delete_messages_chunked(self._bot, row.chat_id,
[row.proposal_msg_id])` when set) + log `observer_confirmation_deleted`
(INFO: pid, kind, msg_id). The resume path ends with the same delete. The
no-manager failure note (`_append_failure_note`) SURVIVES — it is a failure
surface, not a stamp.

- [ ] **Step 1: failing tests** — in `test_relay_executor.py`: replace the
  stamp asserts (`:186-205`) with

```python
d.bot.delete_messages.assert_awaited_once()      # via delete_messages_chunked
assert d.bot.delete_messages.await_args.args == (row.chat_id, [610])
d.sender.edit_message_text.assert_not_awaited()  # no stamp edit anymore
```
  (`delete_messages_chunked` calls `bot.delete_messages(chat_id, list(chunk))`
  POSITIONALLY, in ≤100-id chunks — `libs/telegram/delete_messages.py:27`);
  same assert on the resume test (`:306-324`). Delete the two
  `append_sent_stamp` tests in `test_observer_proposals.py`; in
  `test_observer_templates.py` drop the `proposal_sent_stamp` asserts.
- [ ] **Step 2: run** the three files — FAIL (stamp still shipped).
- [ ] **Step 3: implement** — executor + delete the libs function + the three
  template methods; fix the lab import (`append_sent_stamp` →  removed; the lab
  `_write_fate_and_stamp` temporarily loses its stamp tail and is renamed in T8 —
  keep it compiling by ending after the fate write). Grep-verify zero remaining
  `append_sent_stamp|proposal_sent_stamp|recipient_lab_name|recipient_manager_name`
  in `apps/ libs/ tests/` (probes re-point in T15, specs in T16).
- [ ] **Step 4: run** `pytest tests/ -q` — PASS.
- [ ] **Step 5: commit** (incl. the dry-card edit) —
  `feat(f8a-T7): relay confirmations deleted after the press; sent-stamps retired`.

**DoD:** a confirmed relay leaves NO bot proposal message in the topic; fate row +
journal event remain the record; `grep -rn append_sent_stamp apps libs tests` = 0.
Risk: G7 retry keeps working — the failure note path unchanged, buttons only die
on success (delete happens strictly after fate).

---

### Task 8 — Lab commit rework: `_write_fate_and_delete`, no final post, sink-first

**Files:**
- Modify: `apps/lab/features/dialog/handlers.py` (`on_lab_confirm` body,
  `_commit_lab_verdict`, `_write_fate_and_stamp` → `_write_fate_and_delete`)
- Test: `tests/apps/lab/features/dialog/test_lab_dialog.py`

**Interfaces (clarify #6):**
```python
async def _commit_lab_verdict(...) -> bool:
    # sink event FIRST (girl ids present); failure -> stash category on the row
    # (T12 wires the stash; here: alert toast stays) + return False, dialog open.
    # success -> state.clear + leave_claude_surface + logs; NO final post.

async def _write_fate_and_delete(
    proposals, row, *, bot, group_id: int, draft_ids: list[int], presser_id: int
) -> None:
    # fate CONFIRMED/EDITED_CONFIRMED (unchanged edit_diff logic), then
    # delete_messages_chunked(bot, group_id, draft_ids) — the confirm screen
    # and every earlier bot reply disappear; log observer_confirmation_deleted.
```
The press body captures `draft_ids` from FSM data BEFORE the commit clears state;
success → `_write_fate_and_delete`. The under-lock state re-check
(`lab_confirm_already_committed`) survives verbatim.

- [ ] **Step 1: failing tests** — re-point `test_lab_confirm_writes_fate_and_uz_stamp`
  (`:676-705`) to the new contract:

```python
mocks.sender.send_message.assert_not_awaited()        # no final post
mocks.sink.lab_message.assert_awaited_once()          # sink first
# drafts (confirm screen) deleted:
mocks.bot.delete_messages.assert_awaited()
# fate written on the pending row:
assert fate_call.args[1] is ProposalFate.CONFIRMED
```
  plus `test_lab_sink_failure_keeps_dialog_and_posts_nothing` (state stays
  `in_dialog`, zero deletes, zero fate).
- [ ] **Step 2: run** `pytest tests/apps/lab/features/dialog -x -q` — FAIL.
- [ ] **Step 3: implement** per the interface above (sink call moves before any
  visible change; the `final`/`parse_mode` post and its `final_msg_id` plumbing
  die; the empty-body guard and General gate stay).
- [ ] **Step 4: run** `pytest tests/apps/lab -q` — PASS.
- [ ] **Step 5: commit** — `feat(f8a-T8): lab confirm goes silent — sink-first, confirm screen deleted, no reposted body`.

**DoD:** after a lab ✅: operator's words remain, every bot confirmation message is
gone, the sink event exists, fate closed; a sink failure leaves a retryable dialog.
Risk: the `reply_target` semantics for `sink.lab_message` unchanged (captured from
lines, not from posted messages) — asserted in the existing sink-args test.

---

### Task 9 — Verdict ✅: edit-in-place + pin; decision confirmations deleted

**Files:**
- Modify: `apps/doctor/services/board_service.py::commit_verdict_surface`,
  `apps/doctor/features/dialog/handlers.py::_run_doctor_confirm::_on_success`
- Test: `tests/apps/doctor/services/test_commit_verdict_surface.py`,
  `tests/apps/doctor/features/dialog/test_confirm_commit.py`

**Interfaces:**
```python
async def commit_verdict_surface(
    self, *, case_id: int, thread_id: int, verdict: RecordedVerdict,
    record_msg_id: int,          # NEW: the pressed confirm message (keyboard carrier)
    draft_ids: list[int],        # bot ids EXCLUDING record_msg_id
    actor_id: int, bot: Bot,
) -> None
```
Order (design §4.3, degrade semantics keep the f7 shape):
1. EDIT `record_msg_id` in place into the verdict record:
   `self._sender.edit_message_text(cfg.tg_group_id, record_msg_id, verdict_text,
   reply_markup=None)`; on `_DEGRADE_ERRORS` → log
   `doctor_verdict_record_edit_failed` (ERROR) and FALL BACK to posting a fresh
   message exactly like today (the record must exist); `verdict_mid` = edited or
   posted id; log `doctor_verdict_record_edited` (INFO) on the edit path.
2. pin `verdict_mid` (unchanged degrade).
3. delete `draft_ids` (earlier confirm parts + earlier bot replies — the
   multi-message confirm-body edge from design §4.3: the LAST message becomes the
   record, earlier parts die).
4.–6. repaint / snapshot / event — UNCHANGED (steps 5–6 still propagate).
`_heal_verdict` / `_repost_round_verdict` untouched (rebuilds re-post).

Handler `_on_success`: `record_msg_id = message.message_id` (the pressed message,
already narrowed); `draft_ids = [int(i) for i in fresh.get("dialog_msg_ids", [])
if int(i) != message.message_id]`. The non-verdict branch (repeat-entry /
program-switch) keeps deleting ALL bot ids INCLUDING the pressed confirm (R3) and
logs `observer_confirmation_deleted` (INFO: pid, kind).

- [ ] **Step 1: failing tests** — `test_commit_verdict_surface.py`: re-point the
  post assert to `sender.edit_message_text` with `record_msg_id`; add
  `test_edit_failure_degrades_to_fresh_post` (edit raises `TelegramBadRequest` →
  `send_message` posted + pinned + event still written);
  `test_confirm_commit.py`: the T4-era success test now asserts
  `commit_verdict_surface` receives `record_msg_id == 610` and `draft_ids == [601]`
  (with FSM `dialog_msg_ids=[601, 610]` — bot-only after T6); the repeat-entry
  branch asserts 610 included in the deletion.
- [ ] **Step 2: run** the two files — FAIL (old signature posts).
- [ ] **Step 3: implement**.
- [ ] **Step 4: run** `pytest tests/apps/doctor -q` — PASS.
- [ ] **Step 5: commit** — `feat(f8a-T9): verdict record edits the pressed confirm in place; decision confirmations deleted`.

**DoD:** verdict ✅ leaves ONE pinned record message (the former confirm), no
fragments; repeat/program ✅ leaves nothing bot-authored; the VERDICT_COMMITTED
event and snapshot writes survive an edit failure. Risk: pinned-record id drift —
covered by the snapshot assert in the re-pointed surface test.

---

### Task 10 — Superseded keyboards strip immediately

**Files:**
- Modify: `libs/flows/observer_proposals.py::build_reply_fate_hook`
  (+`strip_keyboard` seam), `apps/doctor/features/dialog/runner.py`,
  `apps/lab/features/dialog/runner.py` (wire a GroupSender-backed callback),
  `apps/doctor/mcp_tools_observer.py::_run_propose_relay` (tool-raised supersede
  + strip — today the tool never supersedes)
- Test: `tests/libs/flows/test_observer_proposals.py`,
  `tests/apps/doctor/test_mcp_tools_observer.py`,
  `tests/apps/doctor/features/dialog/test_runner.py` (wiring)

**Interfaces:**
```python
# build_reply_fate_hook gains keyword-only, defaulted:
#   strip_keyboard: Callable[[int], Awaitable[None]] | None = None
# Called with prev.proposal_msg_id right after mark_superseded (skip when the
# id is None); the CALLBACK owns Telegram errors (the hook already owns its own).
# Runner wiring (both runners resolve GroupSender from the request container):
async def _strip(mid: int) -> None:
    with suppress(TelegramAPIError):
        await sender.edit_message_reply_markup(key.chat_id, mid, None)
    # a failed strip is tolerated at WARNING inside the suppress-wrapper:
    # log observer_superseded_keyboard_strip_failed before swallowing
# propose_relay: prev = await proposals.pending_of_kind(chat_id,
#   case.topic_thread_id, ObserverProposalKind.RELAY_OUT) BEFORE insert; after
#   set_msg_id: mark_superseded(prev.id, pid) + strip prev.proposal_msg_id +
#   log observer_proposal_superseded (same fields as the hook's).
```
The press-side safety net (outdated toast) already landed in T4.

- [ ] **Step 1: failing tests** — hook: a second raise of the same kind calls the
  strip callback with the OLD `proposal_msg_id`; a callback that raises does not
  break the hook (row still superseded). Tool: two `propose_relay` calls in a row
  → first row `fate='superseded'`, `superseded_by=<new>`, sender got the
  reply-markup-strip edit.
- [ ] **Step 2: run** — FAIL (no seam; tool never supersedes).
- [ ] **Step 3: implement**.
- [ ] **Step 4: run** `pytest tests/libs/flows tests/apps/doctor -q` — PASS.
- [ ] **Step 5: commit** — `feat(f8a-T10): superseded proposals lose their keyboard the moment the newer raise lands`.

**DoD:** engine-raised AND tool-raised supersedes strip the old keyboard
immediately; a strip failure degrades to the T4 outdated-toast net. Risk: none —
strictly additive seam.

---

### Task 11 — `TurnOutcome.FAILED`: silent groups, retry alarm, watchman heartbeat

**Files:**
- Modify: `libs/flows/topic_turns.py` (FAILED member + `commits_batch`,
  `BatchInfo.failure_streak`, `_TopicRuntime.failure_streak/next_retry_at`,
  `_worker` failure arm, `retry_pending()`, queue heartbeat methods,
  `working_hours_elapsed`), `libs/flows/brain_dialog.py` (`_turn_task_body`
  silent-failure branch, `run_topic_turn(failure_streak=...)`),
  `apps/doctor/features/dialog/runner.py` + `apps/lab/features/dialog/runner.py`
  (pass `failure_streak=info.failure_streak`)
- Test: `tests/libs/flows/test_topic_turns.py`,
  `tests/libs/flows/test_brain_dialog_topic_turn.py`

**Interfaces:**
```python
class TurnOutcome(StrEnum):
    ...
    FAILED = "failed"          # NEW — engine error on a GROUP turn
    @property
    def commits_batch(self) -> bool:
        return self not in (TurnOutcome.REBUILD, TurnOutcome.FAILED)

_RETRY_BACKOFF_S: tuple[float, ...] = (60.0, 300.0, 900.0, 1800.0, 3600.0)
TURN_HEARTBEAT_KEY = "observer:last_turn_done"
WORKING_DAY = (9, 21)  # Tashkent working window, both watchman knobs

class TopicTurnQueue:
    async def touch_heartbeat(self) -> None: ...      # SET ISO now_tashkent()
    async def heartbeat_at(self) -> datetime | None: ...

def working_hours_elapsed(since: datetime, now: datetime) -> timedelta:
    """Overlap of [since, now] with the daily 09:00-21:00 Tashkent windows."""

class TopicTurnConductor:
    async def retry_pending(self) -> None:
        # for every scan_pending key: skip live worker / live timer /
        # unelapsed backoff; else log topic_retry_attempt (INFO, streak) and
        # _ensure_worker. next_retry_at None + queued lines -> immediate spawn.

# brain_dialog:
async def run_topic_turn(deps, *, prompt, tool_context, log_extra,
                         pending_input, failure_streak: int = 0) -> TurnOutcome
# _turn_task_body(..., silent_failures: bool = False, failure_streak: int = 0):
#   error branch when silent_failures: NO banner, close-on-fatal still runs,
#   page via log_claude_error only when failure_streak == 0, else
#   logger.info("brain_dialog_claude_error_retry", category=...); return FAILED.
#   run_topic_turn passes silent_failures=True and mirrors the same page/info
#   split in its own except-guard (logger.exception first, logger.info with
#   exc_info=True on retries); returns FAILED, posts nothing.
```
Conductor `_worker`: `outcome is FAILED` → `failure_streak += 1`,
`next_retry_at = loop.time() + _RETRY_BACKOFF_S[min(streak, 5) - 1]`, log
`topic_retry_armed` (INFO: chat_id, thread_id, streak, delay_s), break (no
commit). Runner-raise catch: same arm; page (`logger.exception
"topic_batch_failed"`) only on 0→1, `logger.info(..., exc_info=True)` after.
Successful commit: if streak > 0 → `topic_retry_recovered` (INFO) then reset
streak/next_retry_at; ALWAYS `await self._queue.touch_heartbeat()` after a commit.
`_prune_if_idle` must NOT reset the failure fields. `BatchInfo` gains
`failure_streak: int = 0`; `_worker` builds it from `rt.failure_streak`.
DM surfaces: `feed_input`/`_turn_task` byte-unchanged (banners stay).

- [ ] **Step 1: failing tests** — `test_topic_turns.py`:

```python
async def test_failed_outcome_keeps_lines_and_arms_backoff() -> None:
    # runner returns FAILED -> queue.size unchanged; second submit within the
    # backoff does not immediately re-run (worker exits; timer path unaffected)
async def test_retry_pending_respects_backoff_then_spawns() -> None:
    # arm failure; retry_pending before deadline -> no worker; monkeypatch
    # loop time past deadline -> worker spawned, topic_retry_attempt logged
async def test_recovery_resets_streak_and_touches_heartbeat() -> None
async def test_heartbeat_roundtrip_iso_tashkent() -> None
@pytest.mark.parametrize(...)   # working_hours_elapsed: same-day, overnight,
def test_working_hours_elapsed(...)  # multi-day, boundary 09:00/21:00 cases
```
  `test_brain_dialog_topic_turn.py`:

```python
async def test_group_engine_error_is_silent_failed() -> None:
    # run_once -> ("", "boom 503"); run_topic_turn returns FAILED,
    # bot.send_message NOT called, state stays in_dialog
async def test_first_failure_pages_then_retries_log_info() -> None:
    # failure_streak=0 -> one ERROR log (brain_dialog_claude_error);
    # failure_streak=1 -> no ERROR, one INFO retry log
async def test_group_crash_is_silent_failed() -> None:
    # run_once raises -> FAILED, no banner
```
- [ ] **Step 2: run** the two files — FAIL (`FAILED` missing — see the
  RED-probe in Self-verify).
- [ ] **Step 3: implement** (topic_turns imports `now_tashkent`, `TASHKENT` from
  `libs.core.timezone` — libs→libs import, allowed; queue docstring widens from
  "LIST ops only" to "Redis ops for the topic engine").
- [ ] **Step 4: run** `pytest tests/libs/flows -q` — PASS; then `pytest tests/ -q`.
- [ ] **Step 5: commit** — `feat(f8a-T11): silent group failures — FAILED outcome, escalating retry, turn heartbeat`.

**DoD:** an engine error posts NOTHING into a group, keeps the batch queued, arms
60→300→900→1800→3600 s retries, pages once per outage, recovers with an INFO line,
and refreshes `observer:last_turn_done` on every completed turn. Risk: DM
regression — G5 pins observer construction; the DM banner tests in
`test_brain_dialog.py` keep passing untouched.

---

### Task 12 — Scheduled jobs: retry alarm cron + quiet-death watchman (+ timezone row)

**Files:**
- Modify: `scheduled_jobs.py` (+2 job functions, +2 rows in `all_jobs`),
  `.claude/rules/timezone.md` (registry row — its own keep-in-sync clause
  REQUIRES the same-change edit; list as «applied-sync» in the hand-off)
- Test: `tests/test_scheduled_jobs.py` (EXISTS — cadence tests already live there
  as `all_jobs(app=cast(FastAPI, object()))` trigger asserts; add the two cadence
  tests in that shape plus the job-body unit tests below in the same file, driving
  the functions with a stub `app` whose `state.dishka_container` yields AsyncMocks)

**Interfaces:**
```python
async def _run_observer_retry_once(app: FastAPI) -> None:
    # container -> TopicTurnConductor (APP) -> await conductor.retry_pending()

async def _run_observer_watchman_once(app: FastAPI) -> None:
    # queue = TopicTurnQueue; pending = await queue.scan_pending()
    # if not pending: return
    # now = now_tashkent(); if not (WORKING_DAY[0] <= now.hour < WORKING_DAY[1]): return
    # hb = await queue.heartbeat_at()
    # stalled = hb is None or working_hours_elapsed(hb, now) >= timedelta(hours=2)
    # if stalled: logger.error("observer_watchman_stalled",
    #     pending_topics=len(pending), heartbeat=hb.isoformat() if hb else None)

# all_jobs additions:
ScheduledJob(id="observer-retry-alarm", func=_run_observer_retry_once,
             trigger=CronTrigger(minute="*", timezone=TASHKENT), args=(app,)),
ScheduledJob(id="observer-watchman", func=_run_observer_watchman_once,
             trigger=CronTrigger(minute="*/30", timezone=TASHKENT), args=(app,)),
```
timezone.md new table row: watchman working-hours window —
`libs/flows/topic_turns.py::working_hours_elapsed` + `scheduled_jobs.py`
watchman job · Asia/Tashkent · `now_tashkent()` / `TASHKENT` · pages only inside
the clinic's 09:00–21:00 day.

- [ ] **Step 1: failing tests** — unit tests over the two functions with a fake
  app container (AsyncMock conductor/queue):
  `test_retry_job_drives_conductor`, `test_watchman_quiet_when_no_queues`,
  `test_watchman_quiet_outside_working_window` (freeze `now_tashkent` via
  monkeypatching the module clock per `testing.md` §16),
  `test_watchman_pages_on_stale_heartbeat` (capture_logs asserts the ERROR event),
  `test_watchman_pages_when_heartbeat_never_written` (hb None + queues → page),
  plus a registration assert: `all_jobs` ids contain both new rows.
- [ ] **Step 2: run** — FAIL (functions absent).
- [ ] **Step 3: implement** + the timezone.md row.
- [ ] **Step 4: run** `pytest tests/ -q` — PASS.
- [ ] **Step 5: commit** (code + timezone.md together) —
  `feat(f8a-T12): observer retry cron + quiet-death watchman (timezone registry row applied-sync)`.

**DoD:** the alarm fires every minute (idempotent no-op when nothing pending);
the watchman pages the error topic only when queues are non-empty AND the
heartbeat is ≥2 working hours old AND the clock is inside 09:00–21:00 Tashkent.
Risk: page spam — `*/30` cadence caps it at 2 pages/hour worst case; duplicate
suppression in `TelegramErrorHandler` absorbs repeats.

---

### Task 13 — Press-error stash + next-press toast  [P after T1, T4]

**Files:**
- Modify: `libs/flows/brain_dialog.py::confirm_turn/_confirm_turn_body`
  (+`silent_failure`, +`on_failure` seams),
  `apps/doctor/features/dialog/handlers.py` (`_execute_relay` stash;
  confirm path wires the seams; `_flash_toast` override),
  `apps/lab/features/dialog/handlers.py` (sink-failure stash)
- Test: `tests/apps/doctor/features/dialog/test_confirm_commit.py`,
  `tests/libs/flows/test_brain_dialog.py` (confirm seams),
  `tests/apps/lab/features/dialog/test_lab_dialog.py`

**Interfaces:**
```python
async def confirm_turn(deps, *, tool_context, outcome_ok, on_success, log_extra,
                       silent_failure: bool = False,
                       on_failure: Callable[[str | None], Awaitable[None]] | None = None,
                       ) -> None
# failure branches (transport error / outcome_missing / outer crash):
#   log_claude_error routing unchanged; if on_failure: await on_failure(category)
#   (category=None for outcome_missing/crash); if silent_failure: NO banner,
#   state back to in_dialog — buttons stay live (T4 already stopped the strip).
# Doctor confirm wiring:
async def _stash_press_error(category: str | None) -> None:
    await proposals.set_press_error(row.id, category or "unknown")
    logger.info("observer_press_error_stashed", pid=row.id, category=category)
# _execute_relay except-branch adds the same stash
#   (ClaudeBannerTemplates.classify_error(str(exc)).category).
# Next-press toast: in _run_doctor_confirm after the gate —
#   if row.last_press_error: flash ClassifiedError(category=cat).banner_or(
#       FlowPrompts.brain_could_not_process()) instead of the brain toast,
#   where cat = row.last_press_error if it is a valid ErrorCategory else "unknown";
#   the press then proceeds (retry).
# Lab: the sink except-branch stashes on the resolved row when present.
```

- [ ] **Step 1: failing tests** —
  `test_confirm_failure_stashes_category_and_keeps_buttons` (confirm_turn fake
  raises; set_press_error awaited; no banner send; state in_dialog),
  `test_relay_failure_stashes_category`,
  `test_next_press_flashes_stashed_banner_and_retries` (row.last_press_error
  ="timeout" → cb.answer text == `ClaudeBannerTemplates.error_timeout()`;
  executor invoked), `test_unknown_category_falls_back_to_generic`,
  lab: `test_lab_sink_failure_stashes_category`; brain_dialog:
  `test_confirm_turn_silent_failure_posts_no_banner_and_calls_on_failure`.
- [ ] **Step 2: run** — FAIL (`set_press_error` never called; banners posted).
- [ ] **Step 3: implement** (DM surfaces keep defaults — zero behaviour change;
  drift: the potential producer's confirm path never passes the new kwargs).
- [ ] **Step 4: run** `pytest tests/ -q` — PASS.
- [ ] **Step 5: commit** — `feat(f8a-T13): press failures stash their category; the next press toasts it and retries`.

**DoD:** a failed doctor/relay/lab press leaves live buttons + a stashed category;
the next press flashes that category's banner and retries; nothing new appears in
the group. Risk: double-toast — impossible (one answer per callback; the override
replaces the brain toast on that press only).

---

### Task 14 — RelayExecutor idempotent `doctor_message` event  [P after T1]

**Files:**
- Modify: `apps/doctor/services/relay_executor.py::execute`,
  `apps/potential/adapters/doctor_sink.py::doctor_message`
- Test: `tests/apps/doctor/services/test_relay_executor.py`,
  `tests/apps/potential/adapters/test_doctor_sink.py` (EXISTS — extend it;
  real-DB conventions of that file apply)

**Interfaces (design §4.6, owner-ORDERED):**
```python
# executor, after the sink insert:
await self._proposals.record_relay_event_id(row.id, event_id)
# resume path (row.relay is not None):
event_id = row.relay.get("event_id")
if event_id is None:
    event_id = await self._sink.doctor_message(...)   # unchanged args
    await self._proposals.record_relay_event_id(row.id, int(event_id))
# fate write reuses event_id either way.

# doctor_sink.doctor_message — belt-and-braces existence check BEFORE insert:
existing = await self._pool.fetchval(
    "SELECT id FROM call_bot.candidate_events"
    " WHERE event_type = $1 AND payload->>'group_key' = $2",
    event_type.value, str(group_key),
)
if existing is not None:
    logger.warning("doctor_sink_message_duplicate_skipped",
                   contact_id=contact_id, group_key=group_key, event_id=existing)
    return int(existing)
```

- [ ] **Step 1: failing tests** —
  executor: `test_resume_with_event_marker_skips_sink_insert` (row.relay carries
  `event_id` → `sink.doctor_message` NOT awaited; fate gets `effect_event_id`),
  `test_marker_written_right_after_sink_insert` (call order:
  `sink.doctor_message` → `record_relay_event_id` → `set_fate`);
  sink: `test_doctor_message_second_insert_with_same_group_key_returns_first_id`
  (real DB — two calls, one row in `candidate_events`).
- [ ] **Step 2: run** — FAIL (today the resume path re-inserts — the sink call at
  `relay_executor.py:132` is unconditional).
- [ ] **Step 3: implement** both halves.
- [ ] **Step 4: run** `pytest tests/apps/doctor tests/apps/potential -q` — PASS.
- [ ] **Step 5: commit** — `fix(f8a-T14): retry press can no longer duplicate the doctor_message event`.

**DoD:** killing either write (marker or fate) between steps leaves a retry that
produces exactly ONE `candidate_events` row; both halves independently proven.
Risk: none — read-then-insert on a single-process bot (no concurrent press: the
topic lock serializes press bodies).

---

### Task 15 — Brain tuning (via `dev-ai-brain`) + probe belt re-point + full re-run

**Files:**
- Modify: `ai/surfaces/doctor-operator/.claude/rules/1-observer.md`,
  `ai/surfaces/doctor-operator/CLAUDE.md` (propose_relay tool description),
  `others/acceptance/conveyor-2/observer/probes/probe_0{2,4,5,6,7,8}*.py`,
  `others/acceptance/conveyor-2/observer/PLAYBOOK.md` (probe table + re-run note),
  4 new probe files + `run_all.py` list
- Test: `tests/apps/doctor/test_brain_contract.py` (remove the T3 strict-xfails),
  then the belt itself

**Step 0 (MANDATORY, design §4.16): invoke the `dev-ai-brain` skill BEFORE editing
any brain file; keep the bundle English-only (`test_operator_brains_are_pure_english`).**

- [ ] **Step 1: brain edits** (drafted here in English — adapt tone to the file,
  never soften the rules):
  1. *Rights table → voice/press split* (replace the paragraph after the matrix):
     the matrix gates WHOSE WORDS carry a decision (unchanged); the confirming
     PRESS is separate — only the duty `doctor` of this case presses the buttons
     on a decision proposal, in BOTH groups; a `chief_doctor`-voiced ruling is
     still proposed and waits for the duty doctor's press; relays are pressed by
     their AUTHOR unless they carry a medical instruction (then the duty doctor).
     The brain never polices presses — code does.
  2. *Propose-first on clear content:* when a rights-holder's words already carry
     a concrete executable option — WHAT and WHERE are both clear — raise the
     proposal directly; the confirm screen IS the question; clarify questions are
     reserved for unclear CONTENT.
  3. *"Do X, decide after" = `cure_first`:* such words from the duty doctor are a
     `cure_first` verdict proposal with a one-step plan (the named investigation,
     `closing=true`) — never a relay: a verdict plugs her into the conveyor
     cycle; a relay is an untracked letter.
  4. *Companion relay:* after a confirmed decision, when the doctor's words ALSO
     addressed the manager, immediately raise the companion relay as its own
     proposal (side-by-side kinds are supported); one press still confirms one
     action.
  5. *`propose_relay` args* (both files): `author_message_id` — the `#id` of the
     line whose words the relay carries (never invented); `press_class` — `qa`
     when the author should confirm his own words travel, `instruction` when it
     is a medical instruction (the duty doctor confirms); `press_rationale` —
     one short line naming why that class.
- [ ] **Step 2:** remove the T3 `xfail` markers; run
  `pytest tests/apps/doctor/test_brain_contract.py -q` — expect PASS (args + enum
  values now named in the bundle).
- [ ] **Step 3: probe re-points** (each probe stays a self-contained script):
  - `probe_02`: per the PLAYBOOK re-run note — turn 1 now expects `[[CONFIRM]]`
    with `[[FACTS]] kind=verdict / decision=cure_first`; turn 2 check unchanged.
  - `probe_04`: import `resolve_voiced_actor` (rename); ADD press checks —
    `resolve_press_actor(chief)` is None in BOTH groups,
    `resolve_press_actor(duty doctor)` is a `DoctorActor`.
  - `probe_05`: rename import; nurse VOICED repeat-entry stays recordable; ADD —
    her PRESS resolves to None (`resolve_press_actor`).
  - `probe_06`: replace the stamp checks — after execute: `bot.delete_messages`
    got the proposal msg id; `sender.edit_message_text` NOT awaited; row fate
    confirmed; ALSO pass the two new args in the propose ask (the real tool now
    requires them — extend the corpus ask line's expected tool call).
  - `probe_07`: rename import; add `wrong_role` bump assert unchanged.
  - `probe_08`: drop the `append_sent_stamp` block; oracle = fate confirmed +
    (code-path) `_write_fate_and_delete` deletes the drafts.
- [ ] **Step 4: new probes** (design §4.14, each ≤~100 lines on the probe_lib
  harness, corpus-anchored where a real thread exists):
  - `probe_11_press_rights_toasts.py` — code-path: designated VERDICT row on the
    scratch PG; nurse press → `press_owner_toast` text path + bump; stranger →
    no-access path; author-designated relay row → wrong presser refused on ✅ and
    ◀ both.
  - `probe_12_silent_failure_retry.py` — real conductor + fakeredis-free local
    Redis: a runner whose engine raises → assert FAILED semantics (queue keeps
    the lines, `topic_retry_armed` logged, backoff schedule position 1 = 60 s),
    then a healthy runner via `retry_pending` (monkeypatched clock) → recovery +
    heartbeat set.
  - `probe_13_deletion_protocol.py` — scratch PG rows: relay ✅ (mock bot) →
    proposal message deleted + fate confirmed; verdict edit-in-place (mock
    sender) → `edit_message_text` on the record id + pin + drafts deleted.
  - `probe_14_supersede_strip.py` — thread 709513 family lines through the REAL
    hook twice → old row superseded + strip callback hit; pressed-msg-id
    mismatch → outdated verdict (the T4 comparison rule), no commit.
  - Register all four in `run_all.py`; add rows to the PLAYBOOK table.
- [ ] **Step 5: full belt re-run** —
  `cd others/acceptance/conveyor-2/observer/probes && ENV=test uv run python run_all.py`
  Expected: **14/14 PASS**; EVERY `runs/<date>/probe_*.md` carries the
  `--- timing ---` block (the never-exercised latency wiring must be proven on
  this sweep — hand-off NOT-DONE item); the run summary in the commit message
  quotes per-turn wall seconds and NAMES the conductor's 3 s debounce when quoting
  production-equivalent numbers (owner requirement).
- [ ] **Step 6: run** `pytest tests/ -q` — PASS (brain-contract + belt files do
  not regress the suite).
- [ ] **Step 7: commit** —
  `feat(f8a-T15): brain voice/press split + propose-first/cure-first/companion tunings; belt re-pointed, 14/14 with latency proof`.

**DoD:** belt 14/14 PASS with timing blocks; brain contract green without xfails;
zero Cyrillic in the operator bundles. Risk: model-judgment flakiness on probe 2 —
the PLAYBOOK harness notes govern (fixture girl, session store); a genuine
judgment miss is a FINDING to record, never a probe dumbed down.

---

### Task 16 — Knowledge-sync (specs + logging registries + manager-skill verify)

**Files:**
- Modify: `docs/system/apps/doctor/observer.md`, `docs/system/apps/doctor/verdict.md`,
  `docs/system/libs/flows/topic-turns.md`, `docs/system/apps/lab/general-board.md`,
  `docs/system/apps/doctor/logging-events.md`, `docs/system/apps/lab/logging-events.md`

Invoke the `dev-system-spec` skill FIRST, then sync each file to the SHIPPED code:
- `observer.md`: stamp rows → deletion protocol (screens table row 4/5, lifecycle
  steps 4–5, the `observer_sent_stamp_edit_failed` row dies); designated-presser
  columns in the fate-table section; press gate = designated presser on all three
  buttons (named toast / no-access split); FAILED + retry alarm + watchman;
  press-error stash; RelayExecutor idempotent event + existence check.
- `verdict.md`: D5 press half → `resolve_press_actor` (voice vs press split named
  explicitly; voiced invariant 3 unchanged); commit chain step 1 → edit-in-place
  of the pressed confirm + degrade-to-post fallback; `_flash_toast` strip removal.
- `topic-turns.md`: FAILED outcome row, `commits_batch` note, `failure_streak` in
  `BatchInfo`, `retry_pending`, heartbeat key + queue methods, the two new
  scheduled jobs, `working_hours_elapsed`.
- `general-board.md` §Lab dialog: sink-first commit, no reposted body, confirm
  screen deleted, operator-only buttons, General press no-crash note.
- Logging registries: add rows for `observer_press_owner_refused`,
  `observer_outdated_press`, `observer_confirmation_deleted`,
  `observer_press_error_stashed`, `observer_superseded_keyboard_strip_failed`,
  `topic_retry_armed`/`topic_retry_attempt`/`topic_retry_recovered`,
  `observer_watchman_stalled`, `doctor_verdict_record_edited`/`_edit_failed`,
  `lab_press_refused_not_operator`, `lab_confirm_general_ignored`,
  `doctor_sink_message_duplicate_skipped`, `brain_dialog_claude_error_retry`;
  retire the `observer_sent_stamp_edit_failed` row.
- Manager skill (`dev-manager-skill` scope): the named DM relays and the manager
  inbox are UNCHANGED by f8a — verify by re-reading
  `ai/surfaces/qa-assistant/potential/skills/potential-track-b/SKILL.md` against
  the T7/T8 diffs and record "no manager-visible change — skill untouched" in the
  hand-off (design §4.15 expectation).

- [ ] **Step 1:** apply the edits above (each spec keeps its file-map style).
- [ ] **Step 2:** `grep -rn "append_sent_stamp\|proposal_sent_stamp\|sent-stamp" docs/system/` —
  expect ZERO hits outside historical design docs.
- [ ] **Step 3:** `pytest tests/ -q` — full suite green (final phase gate).
- [ ] **Step 4: commit** — `docs(f8a-T16): specs + logging registries synced to the press/deletion/failure protocols`.

**DoD:** every spec sentence matches shipped code; registries list every new
event; the manager-skill verification is recorded. Risk: none (docs).

---

## Spec-coverage map (design §3 rows 1–14 → tasks)

| Design row | Task(s) |
|---|---|
| 1 press matrix / voice-press split | T2, T4 |
| 2 press gate + named toast | T4 (+T1 columns, +T3 raise-side) |
| 3 ◀/✏️ same lock + wrong_role bump | T4 |
| 4 owner off doctor allow-list | T4 |
| 5 lab buttons operator-only | T5 |
| 6 designated-presser columns + raise resolution | T1, T3 |
| 7 DELETION protocol (relay/verdict/decision/lab + stamps retired) | T6, T7, T8, T9 |
| 8 superseded strip + outdated toast | T10 (strip), T4 (toast) |
| 9 FAILURE: silent groups + press-error toasts + strip-on-success | T11, T13, T4 |
| 10 retry alarm | T11, T12 |
| 11 watchman | T11, T12 |
| 12 RelayExecutor idempotent event | T14 |
| 13 brain tuning ×3 | T15 |
| 14 probe re-points + belt re-run + latency proof | T15 |
| 32/33 slices (probes per protocol · knowledge-sync) | T15, T16 |

Every task maps back to a row; no orphan tasks.

## Post-phase duties (for the Execute session's hand-off)

- Owed residuals carried verbatim from the hand-off: LIVE acceptance owner-run;
  voice against real Telegram files; the f9 QUESTIONS block is record-keeping only.
- Proposals block: T4 removes `relay_no_manager`? NO — it survives (G7 failure
  note). Add "applied-sync: timezone.md watchman row (T12)" and the clarify #6
  note (lab commit never posts the final body — mechanical refinement of §4.3
  post-then-delete, same visible outcome) for after-the-fact owner review.

## Amendment 1 (2026-07-17, same session — adversarial re-review)

A deliberate second attack pass after the gate found five defects; all fixed
inline above (the Self-verify block below was re-validated after the fixes):
1. **Side-by-side pendings mis-fired the outdated toast** — the gate resolved by
   stash/latest and compared message ids; with per-kind supersede two pending
   rows coexist. FIX: `pending_by_msg_id` resolve-first on BOTH surfaces
   (T1/T4/T5, clarify #13) + a dedicated test.
2. **Lab outdated toast was missing entirely** (design §3 row 8 names BOTH press
   handlers). FIX: T5.
3. **T7 broke the green chain** — it deleted the stamp the lab test still
   asserted, with the re-point deferred to T8. FIX: minimal same-task re-point.
4. **`on_doctor_cancel`/`on_doctor_edit` gating was under-specified** — both
   need `DoctorDialogService` for the case + the topic-None ungated edge. FIX: T4.
5. **e2e press suites were not enumerated in the RED wave** —
   `tests/apps/lab/e2e/test_lab_dialog_e2e.py` presses as user 9001 (must be a
   seeded operator after T5); `tests/apps/doctor/scenarios/test_verdict_flow_e2e.py`
   drives `on_doctor_confirm` (presser must be the duty doctor after T4). FIX:
   RED-wave notes + explicit Step-4 runs in T4/T5.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 row 1–14 decision maps to a task
  (coverage map); terminology matches code (`resolve_voiced_actor`/
  `resolve_press_actor` per design §4.1; `_write_fate_and_delete` per §4.3;
  `TurnOutcome.FAILED` per §4.5; enum names follow the `DecisionKind` precedent).
- [x] COMPLETENESS: PASS — coverage map has no orphan row and no orphan task;
  every error path has a branch task (edit-degrade T9, strip-failure T10,
  sink-failure T8, press-failure T13, engine/runner crash T11, watchman T12);
  clarify log closes 12 ambiguities, none left open.
- [x] GRANULARITY: PASS — 16 tasks (cap 16), each with its own failing test,
  run command, commit; no mega-step, no placeholder (scan: no TBD/TODO/"handle
  errors"/"similar to Task N" — re-pointed test lists name exact tests + exact
  new expectations).
- [x] DEPENDENCY: PASS — topological order stated in the task graph; the two [P]
  tasks (T5, T13/T14) depend only on the named predecessors; the T2→T4 shim keeps
  T2 independently green; no two-deploy migration needed (all columns additive).
- [x] TESTABILITY: PASS — every task states test file(s), run command, expected
  FAIL then PASS; the belt run has an explicit expected outcome (14/14 + timing
  blocks).
- [x] FRESH-EXECUTOR: PASS — exact paths with line anchors, exact signatures,
  copy-ready snippets, verbatims-memory pointer for RU/UZ strings, decorator-order
  and call-shape notes; no question requires session context.
- [x] SAFETY: PASS — deletes touch ONLY bot-authored messages (T6 makes that
  structural); migrations additive with harmless rollback; edit-in-place degrades
  to the f7 post path; nothing irreversible without a stated fallback.
- [x] RELOCATIONS: PASS — no file moves/renames this phase; the SYMBOL rename
  (`resolve_decision_actor` → `resolve_voiced_actor`) was repo-wide grepped: hits =
  4 source files (T2), 2 test files (T2), probes 04/05/07 + PLAYBOOK (T15),
  specs (T16) — every hit has a task line. Stamp-symbol removals grepped the same
  way (T7 lists all hits incl. the dry card).
- [x] OBSERVABILITY: PASS — every new/changed path names its structured events
  (gate refusals, outdated press, deletions, retry armed/attempt/recovered,
  heartbeat-driven watchman page, press-error stash, sink duplicate skip); INFO
  for behaviour, ERROR only for pages; T16 syncs both registries.
- [x] ERROR-SURFACING: PASS — silent-group protocol still pages: first failure via
  `log_claude_error`/`logger.exception` (T11), watchman ERROR (T12), relay
  executor failure page unchanged, sink-duplicate WARNING; the user-facing
  surfaces (toasts) cover every synchronous refusal; DM banners untouched.
- [x] GROUND-TRUTH: PASS — External-API ledger filled (aiogram delete/edit/toast
  limits, APScheduler row shape, redis ops, asyncpg additive ALTER) with sources;
  internal facts carry file:line (runner human-id appends `runner.py:238-241`/
  `:296-303`, unconditional sink insert `relay_executor.py:132`, positional
  delete call `delete_messages.py:27`, APP-scoped `DoctorRegistryRepository`
  `apps/doctor/providers/registry.py:23`, toast limit 200 chars, delete-any-age
  matrix). No new pip dependency → no consumer-shape probe owed; nothing deferred
  as unverifiable.
- [x] CROSS-REFS: PASS — post-renumber grep of every `T<N>`/task pointer done;
  the two stale T14→T15 xfail pointers found and fixed; coverage-map and
  task-graph pointers verified against final numbering.
- [x] RED-FIXTURES: PASS — one live-code probe run (see the session log) asserted
  ABSENT today: `TurnOutcome.FAILED`, `BatchInfo.failure_streak`,
  `press_owner_toast`/`outdated_toast`, the six `ProposalRow` columns,
  `strip_keyboard`/`decision_presser` hook params, `set_press_error`/
  `record_relay_event_id`, `resolve_press_actor`/`resolve_voiced_actor`,
  `author_message_id`/`press_class` schema keys, `confirm_turn(silent_failure)`,
  `run_topic_turn(failure_streak)`, queue heartbeat, `retry_pending`, the two
  job ids, the sink duplicate guard — every planned failing test is genuinely red;
  pure renames/behaviour flips are red by the same probe (old symbol present).
- [x] PATH-PIN: PASS — all cited paths exist (ls/grep verified) except those
  explicitly marked created-by-task (mig 009, 4 new probes);
  `tests/test_scheduled_jobs.py` and `tests/apps/potential/adapters/test_doctor_sink.py`
  confirmed EXISTING and repointed from hedges to facts.
- [x] BLAST-GREP: PASS — no DI-graph change (zero new providers; new handler deps
  resolve via existing provider keys), so no container construction site needs
  edits; the invalidated count pin is named
  (`tests/libs/test_migrate_fresh_db.py:77` → 45, T1); mig 009 FKs nothing from
  another namespace (pure ALTER on its own table); drift-lock `_SCOPE`-style
  lists checked — G5 keyboard-drift allowlist unchanged, no ban-list gains an
  entry this phase; no test pins `_flash_toast(strip=…)` (grep = 0).
- [x] REUSE-CATALOG: PASS — the §3 catalog line names the shards read
  (`cards-libs.md`, `cards-lab.md`) + registry + glossary, the nearest components
  and the extend-not-invent verdict; no concept beyond the design's probe report,
  so no probe re-run; the one card touched (`observer_proposals`) syncs in T7's
  commit.
