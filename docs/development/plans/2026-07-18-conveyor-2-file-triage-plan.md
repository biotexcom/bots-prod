# conveyor-2-file-triage (f8b) — implementation plan

**Goal:** ship design rows 15–23 of `2026-07-17-conveyor-2-triage-buttons-design.md` —
the type-design bundle, the `call_bot.delivered_refs` deliveries map + writers,
reply-to-file resolution, doctor bare-file capture + glance, ALWAYS-SHOW-THE-FILE
albums, the named relay header, no-button questions, and the GUESS-THE-OUTCOME-FIRST
brain pack — on top of the shipped f8a delete-at-press substrate.

**Architecture:** every change extends the shipped observer machinery:
`libs/flows/observer_proposals.py` (fate rows, press resolve, fate hook),
`libs/flows/brain_dialog.py` (the buttonless conductor engine),
`libs/flows/topic_turns.py` (per-topic queue — UNTOUCHED this phase), the two group
runners/handlers (`apps/doctor/features/dialog/`, `apps/lab/features/dialog/`),
`apps/doctor/mcp_tools_observer.py` (relay tool) and
`apps/doctor/services/{relay_executor,board_service,dialog_service}.py`.
One NEW table (`call_bot.delivered_refs`) with a repo-beside-flow module, one NEW
tiny helper module each for file markers and media albums.

**Tech stack:** Python 3.13, aiogram 3.29.1 (Bot API 10.1), asyncpg (shared Pool,
jsonb codec pre-registered in `libs/providers/infra.py::_init_connection`),
Pydantic v2 (payload models), Dishka DI, structlog, pytest -n auto.

**Executor:** the `dev-execute` skill in main context (NO subagents; NO superpowers
executor). Every brain-file task invokes `dev-ai-brain` BEFORE editing (design §4.16).

## Context briefing — read FIRST, in this order

1. `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md` —
   §2 (choices 1+3), §3 rows 15–23, §3.1 (R2 named header), §4.3 blockquote
   (OWNER REVISION delete-at-press — SHIPPED substrate), §4.7–§4.10, §4.16
   (brain-authoring rule), §5 grill items 9–11.
2. `docs/development/handoff/conveyor-2-file-triage.md` — LOCKED decisions + gotchas.
3. `.claude/rules/`: `process.md` · `logging.md` · `error-handling.md` ·
   `database.md` (§19/§20 additive jsonb) · `dependency-injection.md` (§6 manual
   libs providers, §14 narrow Protocol slices) · `handlers.md` · `testing.md`.
4. Source substrate (read the files you touch BEFORE the task):
   `libs/flows/observer_proposals.py` · `libs/flows/brain_dialog.py` ·
   `apps/doctor/features/dialog/{handlers,runner}.py` ·
   `apps/lab/features/dialog/{handlers,runner}.py` ·
   `apps/doctor/mcp_tools_observer.py` ·
   `apps/doctor/services/{relay_executor,board_service,dialog_service,delivery}.py` ·
   `apps/doctor/adapters/doctor_link.py` · `apps/lab/services/board_service.py` ·
   `libs/files/{capture,repo,model}.py` · `libs/telegram/group_sender.py`.

**Global constraints (exact values):**
- Plan cap: 14 tasks (≤16 mandated). Big-bang: NEVER merge to `main`.
- Cycle docs 100% English — ZERO Cyrillic in this plan, the hand-off, commits.
  Display strings land at Execute from the verbatims memory
  (`project_conveyor2_f7_observer_verbatims.md`) by template SYMBOL only.
- Brain bundles English-only (`test_operator_brains_are_pure_english` pins it).
- Telegram hard limits: media group 2–10 items; photos+videos may mix, documents
  must be document-only albums (verified `telegram-features/references/messages.md`
  line 234); `deleteMessages` ≤100 ids (handled by `delete_messages_chunked`);
  caption ≤1024. Group sends/edits/pins ride `GroupSender` ONLY (drift-locked).
- Migration count after this phase: 46 (`tests/libs/test_migrate_fresh_db.py:77`
  today asserts `applied == 45`).
- Test command for any green claim: `pytest tests/` (full suite, ~30s).
  Narrow runs only inside a task's edit loop.
- Commits: pathspec ALWAYS; `git add <paths>` and `git commit` in SEPARATE Bash
  calls (selfverify hook). NEVER stage the foreign dirty files:
  `docs/development/plans/2026-07-10-dry-4-research-brief.md`,
  `docs/development/process-observations.md`,
  `docs/development/skill-scoreboard.md`, untracked `docs/development/retro-reports/`.

## Norms & Safeguards — invariants that must survive every task

- **Delete-at-press (owner revision 2026-07-18, shipped `8576fadc`):** ✅/◀ delete
  the dialog screen AT the press; recording runs in background; a failure pages the
  error topic; NO press retry, NO stash. Never re-introduce stamps/edit-in-place.
- **Fail-closed press gate:** a decision row with no resolvable presser refuses +
  pages (`observer_press_refused_no_designated_presser`) — keep when touching
  `_press_gate`.
- **`_pending_or_drop` re-resolve UNDER the topic lock**; RelayExecutor resumability
  via `row.relay` + `relay.event_id`; `expire_pending_for_topic` in BOTH sweeps
  (`scheduled_jobs.py:124` + `:175`); the `_classify_reply` VERDICT fallback is
  mutation-pinned; `TurnOutcome.FAILED` keeps the batch queued.
- **G4 insert-before-post / human-first:** a fate-row failure never blocks the
  human-visible post; hook owns its errors (`observer_fate_write_failed`).
- **Logging:** every new path emits structured events, INFO for behaviour, full
  input text never truncated (`logging.md` §2/§4); new event names are registered
  in the per-app `logging-events.md` (Task 14).
- **Errors:** narrow catches only; Telegram degrade catches are transient-complete
  (`error-handling.md` §5) where the operation must survive; `raise ... from e`.
- **Typing:** `mypy --strict`-clean; closed string sets are `StrEnum`/`Literal`;
  new shapes frozen (`slots=True`) in-process, Pydantic at the jsonb boundary;
  absence is `| None`.
- **Wrong-abstraction tripwires (recorded):** do NOT merge `post_file_albums`
  (group albums) with `RelayExecutor._compose_dm` (DM caption/text-first rules
  differ); do NOT unify `intake_batch` with the conductor.

## Clarify log — every ambiguity resolved (nothing open)

| # | Ambiguity | Resolution (code-verified) |
|---|---|---|
| C1 | Design says "new `FileSource.DOCTOR`" | Already exists — `libs/models/enums.py:53`. No enum change. |
| C2 | How does the brain reference a captured bare file for the deep read? | The marker line carries the files-row id: `[file f{id}] {category}` (design mandates tool resolution "by its files-row id" — the id must be brain-visible). Capture failure degrades to `[file] unclassified`. Pinned in `test_brain_contract.py`. |
| C3 | `delivered_refs.ref` shape vs the reply line's "{slot/kind label}" | `ref` gains additive key `label` (writer-supplied human label: snapshot caption or kind); `file_no` is nullable (lab files have no case numbering). Additive to a NEW table — safe. |
| C4 | Design's 4 columns lack the thread scoping `recent_manager_senders` needs | Table gains `thread_id bigint NULL` + index. General thread stored as `None` (F-2A-1 wire truth). |
| C5 | `event_id` for `deliver_manager_message` / lab `deliver_message` writes | Callers append the journal event AFTER delivery (verified `mcp_producer_tools.py:1088/1216`) — those two writers record `event_id: null`; `sender_id` rides an additive kwarg. RelayExecutor records the real `doctor_message` event id (known at its write point). |
| C6 | Writer→kind mapping | `file`: dispatch round files + rebuild reposts + `deliver_manager_message`'s file + lab `deliver_message` files. `manager_msg`: every delivered person-message (manager question into doctor topic; doctor relay to manager DM; manager/doctor message into lab topic). `lab_answer`: reserved — first writer is f8c (General relay execution). |
| C7 | Album cleanup semantics under delete-at-press | Album msg ids live in `payload.album_msg_ids` (per row). The press-side screen delete merges `album_ids_for_topic(chat, thread)` (rows with fate NULL or `superseded`) — so a superseded draft's album dies with the screen, and rows with terminal fates drop out. Verdict-record albums are permanent and untracked. |
| C8 | `write_confirmed_fate` payload compare vs the album-id merge | `album_msg_ids` is stripped from BOTH sides of the compare — otherwise every superseded chain reads as `edited_confirmed`. Test pins it (Task 8). |
| C9 | `ObserverSeam` contents | Per design §4.7 verbatim: `on_reply_posted` + the §4.4 strip callback. The engine consumes only `on_reply_posted` + presence; the strip callback is carried as the observer bundle (the fate hook keeps receiving it via `FateHookSeams`). |
| C10 | GateCause drift-lock exact form | Union form over `get_args(GateCause.__value__)` (probe-verified on live code): every member is `rejected_stop` or a key of `_DIF_CAUSE_POPUPS` / `_FLIGHT_CAUSE_POPUPS`; plus per-gate `popup_for_cause` smoke. GREEN at birth — a lock, not a behaviour change. |
| C11 | Grill-11 WARNING "no evidence while deviations exist" | Emitted by the fate hook whenever a CONFIDENT decision confirm carries no `evidence_file_nos` (`observer_confirm_no_evidence`, WARNING). The "deviations exist" refinement is dropped — the hook has no snapshot; slight over-warning accepted (analytics only). |
| C12 | Doctor bare-file classification timing | `FileCaptureService` gains `capture_and_classify(...)` — same total-capture body, classification AWAITED (hash-dedup first, else one classifier call), no fire-and-forget double-classify. Existing `capture()` behaviour unchanged. |
| C13 | Lab General thread in f8b | Untouched: fate hook stays girl-topic-only, General file guard unchanged — all General work is f8c (rows 29–30). Reply-to-file resolution applies to lab GIRL topics only. |
| C14 | `read_case_file` schema change | `file_no` moves out of `required` (now `["prompt"]`); code validates EXACTLY ONE of `file_no` / `captured_file_id`. A captured file must belong to this case's contact — else refuse. |
| C15 | delivered_refs write failures | Never break delivery: module-level `record_delivered_ref(...)` wraps `record` with `except (asyncpg.PostgresError, asyncpg.InterfaceError)` → `logger.warning("delivered_ref_record_failed")` (the `file_classify_failed` WARNING precedent — loss is cosmetic, reply resolution falls back to the raw quote). |
| C16 | `trigger_span` typing blast radius | Zero production readers of `.trigger_span` (repo-wide grep 2026-07-18) — safe to type as `TriggerSpan | None`. |

## §2 Skill audit trail

- READ IN FULL (this session): `python-idioms` (line-level style for all new code),
  `error-handling-patterns` (narrow catches, log-or-raise, handler matrix),
  `structured-logging` (event naming, contextvars, capture_logs),
  `python-testing-strategies` (AAA, factory fixtures, AsyncMock at boundaries),
  `telegram-features` + `references/messages.md` (media-group homogeneity 2–10,
  delete limits, error matrix), `postgres-patterns` (new table types/PK/index,
  `= ANY($n)` batch get, jsonb merge), `async-python-patterns` (supervised
  fire-and-forget for the bare-file task — strong-ref set + done-callback),
  `python-layered-architecture` (repo-beside-flow placement, Protocol-with-consumer),
  `python-design-patterns` (payload models, narrow Protocols, no speculative
  abstraction).
- SKIP with proof: `redis-patterns` — f8b adds NO Redis state (the deliveries map
  is deliberately Postgres, design §2 choice 1; FSM writes ride existing
  `append_dialog_msgs`). `fastapi-patterns` — no `api/` route touched.
  `python-performance` — no hot path (albums are Telegram-I/O behind the paced
  GroupSender). `test-quality` — no complex algorithmic logic (glue/persistence;
  drift-locks + handler/repo tests carry the risk). `docker-*` — no deployment
  change. `mock-telegram-server` — consulted at Execute for handler tests; mock
  parity pre-verified: `sendMediaGroup`/`deleteMessages`/`pinChatMessage` routed
  (`tests/mock_server/server.py:166,176,191`) — no new Telegram method is
  introduced by this phase.
- `tighten-types` / `try-except`: Execute-time audit skills — run on written code.

## §3 External-API verification ledger

| Dep · surface | Proof |
|---|---|
| aiogram 3.29.1 (probe-run 2026-07-18: `aiogram.__version__` = 3.29.1, API 10.1) — `send_media_group` | Signature + rules verified against `telegram-features/references/messages.md` (2–10 items, photo+video mixable, documents homogeneous, caption on one item); ALREADY exercised in-repo: `board_service._post_album` (documents), `relay_executor._compose_dm` (kind-mixed guarded). `InputMediaPhoto/Video/Document` + `MediaUnion` imports proven at `relay_executor.py:22-27`. |
| aiogram — `delete_messages` | ≤100 ids/call; wrapped by `libs/telegram/delete_messages.py::delete_messages_chunked` (chunking + narrow suppress) — reuse, no direct calls. |
| aiogram — `get_file`/`download(destination=...)` | Exercised pattern at `producer_dialog.py:286-289` (download to scratch path) — the bare-file task copies it. Cloud download cap 20 MB — failure path degrades (Task 7 failure branch). |
| asyncpg (installed, shared Pool) | New table CRUD uses `$1` params, `= ANY($2::bigint[])` batch get, `INSERT ... ON CONFLICT (chat_id, message_id) DO UPDATE`, jsonb `||` merge (exercised at `observer_proposals.py:308/322`). jsonb codec already registered (`libs/providers/infra.py::_init_connection`). Error classes `asyncpg.PostgresError/InterfaceError` — the repo-standard narrow pair (`error-handling.md` §4). No stamina retry (Pool reconnects). |
| Pydantic v2 (installed) | `BaseModel` + `ConfigDict(frozen=True, extra="allow")`, `model_validate`, `model_dump(mode="json")` — exercised repo-wide (e.g. `LabSnapshot.model_validate` at `apps/lab/features/dialog/runner.py:266`). `ValidationError` is the loud-parse failure class. |
| stdlib `typing.get_args` on a PEP 695 alias | PROBE-RUN on live code 2026-07-18: `get_args(GateCause.__value__)` returns all 8 members. |
| Gemini classifier (`libs/vision/classifier.py`) | Consumed via the existing `FileClassifier.classify(gs_uri=, mime=, contact_id=)` — degrades to `UNCLASSIFIED`, never raises (its `errors.APIError` catch verified at `classifier.py:70`). No new surface. |

**REUSE-CATALOG:** cards read: `.claude/skills/dry/cards-libs.md` +
`.claude/skills/dry/cards-lab.md` (all shards that exist) + `docs/system/dry-registry.md`
+ `docs/system/dry-symbols/{doctor,lab,libs,potential}.md`. Reuse probe re-run
2026-07-18 (`uv run python -m tooling.dry.probe.reuse_probe "evidence album media
group builder, typed proposal payload parse, trigger span, reply-to-file resolution,
dialog screen cleanup delete collector, delivered refs map" --area apps/doctor
--area apps/lab --area libs`): no un-cataloged neighbour; nearest components are the
ones the design's Reuse verdict already names — `libs.telegram.group_sender`
(all sends), `libs.flows.observer_proposals` (extended, not duplicated),
`libs.files.capture/repo` (capture path reused), `RelayExecutor._compose_dm` +
`board_service._post_album` (album mechanics — deliberately NOT merged, DM vs
group rules differ; the shared 3-way `InputMedia` constructor IS extracted).
`delivered_refs` remains build-new (shape fixed by parent design §4.17-A5).
Card duty: the dry cards for `libs.flows.observer_proposals` (+ new
`libs.flows.delivered_refs`, `libs.telegram.media_albums`, `libs.files.markers`)
are updated IN THE SAME COMMITS as the component changes (dry skill mandate).

---

## Task graph

| # | Task | Depends on |
|---|---|---|
| 1 | Type bundle A: `TriggerSpan`, typed payloads, typed RelayExecutor, GateCause lock | — |
| 2 | `ObserverSeam` merge in `BrainTurnDeps` + G5 re-pin | — [P with 1] |
| 3 | No-button questions (engine + tests re-point) | 2 |
| 4 | `delivered_refs`: migration 010 + repo + provider + count test | — [P with 1–3] |
| 5 | `delivered_refs` writers (4 sites + rebuild) | 4 |
| 6 | Reply-to-file resolution into INPUT lines (doctor + lab) | 4, 5 |
| 7 | Doctor bare files: markers + capture task + `by_id` + tool extension | 1 (marker pins ride the same contract test file) |
| 8 | Album machinery: `media_albums` + preview album + evidence-album seam + cleanup | 1 |
| 9 | Verdict-record album + named relay header | 8 |
| 10 | Narrow repo Protocol slices + `AnyOf` provider + consumer repoints | 1–9 (slices cover the final method set) |
| 11 | Brain: file-reference rules + bare-file combined ask (`1-observer.md`) | 6, 7, 8 |
| 12 | Brain: guess-first + plain style + one-question (both group brains) | 11 |
| 13 | Probe-belt f8b slice + re-run | 1–12 |
| 14 | Knowledge-sync + logging registries + final full-suite gate | 1–13 |

---

### Task 1 — Type bundle A: `TriggerSpan`, typed payloads, typed RelayExecutor, GateCause drift-lock

**Files:**
- Modify: `libs/flows/observer_proposals.py`
- Modify: `apps/doctor/services/relay_executor.py`
- Modify: `apps/doctor/mcp_tools_observer.py`
- Modify: `apps/doctor/features/dialog/runner.py`, `apps/lab/features/dialog/runner.py`
- Test: `tests/libs/flows/test_observer_proposals.py` (extend),
  NEW `tests/apps/potential/features/potential_pipeline/templates/test_gate_cause_popup_drift.py`,
  `tests/apps/doctor/services/test_relay_executor.py` (extend)

**Interfaces produced (later tasks rely on these EXACT names):**
```python
# libs/flows/observer_proposals.py
@dataclass(frozen=True, slots=True)
class TriggerSpan:
    from_message_id: int
    to_message_id: int
    def dump(self) -> dict[str, int]: ...           # jsonb shape (same 2 keys)
    @classmethod
    def parse(cls, raw: dict[str, Any]) -> TriggerSpan | None: ...  # {} -> None

class RelayOutPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="allow")  # jsonb evolution §20
    recipient: Literal["manager", "lab"]
    text: str
    text_ru: str
    file_nos: list[int] = []
    file_ids: list[str] = []
    file_kinds: list[str] = []
    answers_ref: str | None = None
    press_class: PressClass
    body: str = ""
    album_msg_ids: list[int] = []

class DecisionPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="allow")
    body: str
    facts: dict[str, Any] = {}
    album_msg_ids: list[int] = []

class ClarifyPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="allow")
    body: str

type ObserverPayload = RelayOutPayload | DecisionPayload | ClarifyPayload

def parse_payload(kind: ObserverProposalKind, payload: dict[str, Any]) -> ObserverPayload:
    """RELAY_OUT -> RelayOutPayload; VERDICT/REPEAT_ENTRY/PROGRAM_SWITCH ->
    DecisionPayload; CLARIFY -> ClarifyPayload. Raises pydantic.ValidationError
    LOUD on an unknown recipient / wrong shape — never a silent lab-route."""
```
- `insert_raise(..., payload: ObserverPayload, trigger_span: TriggerSpan | None, ...)`
  — the repo dumps `payload.model_dump(mode="json")` and
  `trigger_span.dump() if trigger_span else {}`.
- `ProposalRow.trigger_span: TriggerSpan | None` (parsed in `_row_from`; C16: no
  production readers exist).
- `ProposalRow.payload` STAYS `dict[str, Any]` (DB truth); consumers parse via
  `parse_payload`.

**Steps:**
- [ ] 1. Failing test — typed payload round-trip + loud refusal
  (`tests/libs/flows/test_observer_proposals.py`):
```python
def test_parse_payload_relay_roundtrip() -> None:
    payload = RelayOutPayload(
        recipient="lab", text="t", text_ru="tr", press_class=PressClass.QA
    )
    parsed = parse_payload(
        ObserverProposalKind.RELAY_OUT, payload.model_dump(mode="json")
    )
    assert isinstance(parsed, RelayOutPayload)
    assert parsed.recipient == "lab"

def test_parse_payload_unknown_recipient_is_loud() -> None:
    bad = {"recipient": "girl", "text": "t", "text_ru": "t", "press_class": "qa"}
    with pytest.raises(ValidationError):
        parse_payload(ObserverProposalKind.RELAY_OUT, bad)

def test_trigger_span_roundtrip_and_empty() -> None:
    span = TriggerSpan(from_message_id=1, to_message_id=9)
    assert TriggerSpan.parse(span.dump()) == span
    assert TriggerSpan.parse({}) is None
```
- [ ] 2. Run `pytest tests/libs/flows/test_observer_proposals.py -k "parse_payload or trigger_span" -v`
  — expect FAIL (ImportError: names do not exist).
- [ ] 3. Implement in `observer_proposals.py`: the three models + `TriggerSpan` +
  `parse_payload` (dict dispatch on kind, decisions share `DecisionPayload`);
  change `insert_raise` signature; parse `trigger_span` in `_row_from`
  (`TriggerSpan.parse(rec["trigger_span"] or {})`).
- [ ] 4. Re-point the constructors: the fate hook builds
  `DecisionPayload(body=..., facts=facts)` / `ClarifyPayload(body=...)`
  (kind-dependent) instead of the raw dict; both runners build
  `TriggerSpan(from_message_id=..., to_message_id=...)`; `_run_propose_relay`
  builds `RelayOutPayload(...)` (keys identical to today's dict) and passes
  `trigger_span=None`.
- [ ] 5. Typed RelayExecutor: in `execute()`,
  `payload = parse_payload(row.kind, row.payload)`; guard
  `if not isinstance(payload, RelayOutPayload): raise ValueError(...)` (reaches
  `_execute_relay`'s except → `observer_relay_execute_failed` page — loud, no
  silent route). Replace the `payload.get(...)` reads in
  `_deliver_manager` / `_deliver_lab` / `_files` / `_m_anchor` with typed
  attribute access (`_files` zips `file_ids`/`file_kinds`, `strict=False` kept
  for legacy rows). Extend `tests/apps/doctor/services/test_relay_executor.py`
  with a bad-recipient row test asserting the raise.
- [ ] 6. GateCause drift-lock — NEW
  `tests/apps/potential/features/potential_pipeline/templates/test_gate_cause_popup_drift.py`:
```python
from typing import get_args
import pytest
from apps.potential.features.potential_pipeline.templates.main_card import (
    _DIF_CAUSE_POPUPS, _FLIGHT_CAUSE_POPUPS, popup_for_cause,
)
from apps.potential.services.program_age_block import GateCause

def test_every_gate_cause_member_has_a_popup_home() -> None:
    members = set(get_args(GateCause.__value__))
    covered = {"rejected_stop"} | set(_DIF_CAUSE_POPUPS) | set(_FLIGHT_CAUSE_POPUPS)
    assert members == covered

@pytest.mark.parametrize("cause", sorted(_DIF_CAUSE_POPUPS) + ["rejected_stop"])
def test_dif_causes_resolve(cause: str) -> None:
    assert popup_for_cause(cause, gate="dif")

@pytest.mark.parametrize("cause", sorted(_FLIGHT_CAUSE_POPUPS) + ["rejected_stop"])
def test_flight_causes_resolve(cause: str) -> None:
    assert popup_for_cause(cause, gate="flight")
```
  DECLARED GREEN AT BIRTH (a lock pinning correct current state — probe-verified;
  not a TDD red step).
- [ ] 7. Run `pytest tests/libs/flows/ tests/apps/doctor/ tests/apps/lab/ tests/apps/potential/features/potential_pipeline/templates/ -v`
  — expect PASS (fix fallout in the enumerated caller tests:
  `test_observer_proposals*.py`, `test_mcp_tools_observer.py`, `test_runner.py`,
  `test_confirm_commit.py`, `test_lab_dialog.py`, `test_lab_sweep_job.py`,
  `test_lab_dialog_e2e.py`, `test_relay_executor.py` — the full `insert_raise`
  caller list from the 2026-07-18 blast-grep).
- [ ] 8. Update the `libs.flows.observer_proposals` dry card (same commit).
- [ ] 9. `git add libs/flows/observer_proposals.py apps/doctor/services/relay_executor.py apps/doctor/mcp_tools_observer.py apps/doctor/features/dialog/runner.py apps/lab/features/dialog/runner.py tests/ .claude/skills/dry/cards-libs.md`
  then `git commit -m "feat(f8b-T1): typed proposal payloads + TriggerSpan + GateCause popup lock"`.

**DoD:** `parse_payload` refuses `recipient="girl"` with `ValidationError`;
RelayExecutor raises loud on a non-relay payload; all callers construct typed
values; GateCause lock green; full targeted suite green.
**Risk/rollback:** pure additive typing over unchanged jsonb — revert the commit.

---

### Task 2 — `ObserverSeam` merge in `BrainTurnDeps` + G5 re-pin

**Files:**
- Modify: `libs/flows/brain_dialog.py`, both runners
- Test: `tests/libs/flows/test_brain_dialog_observer.py`,
  `tests/libs/flows/test_brain_dialog_keyboard_drift.py`

**Interfaces produced:**
```python
# libs/flows/brain_dialog.py
@dataclass(frozen=True, slots=True)
class ObserverSeam:
    """The GROUP-observer bundle (design §4.7): the fate hook + the §4.4
    strip-keyboard callback, carried together so a runner wires ONE object."""
    on_reply_posted: OnReplyPosted
    strip_keyboard: Callable[[int], Awaitable[None]] | None = None
```
- `BrainTurnDeps`: fields `observer: bool` and `on_reply_posted` are REPLACED by
  `observer_seam: ObserverSeam | None = None`.
- Engine reads: `_reply_keyboard(deps, ...)` keys on `deps.observer_seam is not None`;
  `_notify_reply_posted` calls `deps.observer_seam.on_reply_posted` when set.

**Steps:**
- [ ] 1. Failing test (extend `test_brain_dialog_keyboard_drift.py`):
```python
def test_observer_seam_field_defaults_none() -> None:
    field = {f.name: f for f in fields(BrainTurnDeps)}["observer_seam"]
    assert field.default is None

def test_legacy_observer_fields_are_gone() -> None:
    names = {f.name for f in fields(BrainTurnDeps)}
    assert "observer" not in names and "on_reply_posted" not in names
```
- [ ] 2. Run `pytest tests/libs/flows/test_brain_dialog_keyboard_drift.py -v` —
  expect FAIL (KeyError `observer_seam`).
- [ ] 3. Implement: add `ObserverSeam`, swap the two `BrainTurnDeps` fields,
  re-point `_reply_keyboard` / `_notify_reply_posted`. Both runners: build
  `strip_cb = build_strip_keyboard_cb(sender, key.chat_id)` ONCE, pass it to
  `FateHookSeams(strip_keyboard=strip_cb, ...)` AND wrap
  `ObserverSeam(on_reply_posted=hook, strip_keyboard=strip_cb)` into `_deps`
  (runner `_deps` helpers change `observer=`/`on_reply_posted=` params to one
  `observer_seam: ObserverSeam | None = None`).
- [ ] 4. Re-pin the G5 drift-lock: regexes in `test_brain_dialog_keyboard_drift.py`
  change from `observer\s*=\s*True` to `observer_seam\s*=\s*ObserverSeam` (still
  allowed ONLY in the two group runners); the `_deps(observer=True, ...)` fixture
  calls in `test_brain_dialog_observer.py` become
  `_deps(observer_seam=ObserverSeam(on_reply_posted=hook))` (a no-op async hook
  where the test only needs presence).
- [ ] 5. Run `pytest tests/libs/flows/ tests/apps/doctor/features/dialog/ tests/apps/lab/features/dialog/ -v` — expect PASS.
- [ ] 6. `git add libs/flows/brain_dialog.py apps/doctor/features/dialog/runner.py apps/lab/features/dialog/runner.py tests/libs/flows/` then
  `git commit -m "feat(f8b-T2): BrainTurnDeps observer seam merge + G5 re-pin"`.

**DoD:** DM adapters compile untouched (default None); grep
`observer=True` over `apps/` returns ZERO hits; suite green.
**Risk:** mechanical field swap — the drift-lock itself guards leakage.

---

### Task 3 — No-button questions (design §4.10, row 22)

**Files:**
- Modify: `libs/flows/brain_dialog.py`
- Test: `tests/libs/flows/test_brain_dialog_observer.py` (re-point + extend)

**Behaviour:**
- `_reply_keyboard` returns `InlineKeyboardMarkup | None`: confirm →
  `_confirm_keyboard()` everywhere; non-confirm → `None` when
  `deps.observer_seam is not None`, else `_cancel_keyboard()` (DM unchanged).
  `_edit_cancel_keyboard` is DELETED (`_edit_btn` stays — `_banner_keyboard`).
- Observer non-confirm replies are NOT appended to `dialog_msg_ids`
  (questions are permanent correspondence; ✅/◀ cleanup must not delete them,
  new input must not try to strip them). In `_turn_task_body`, after
  `_send_reply`: `if deps.observer_seam is None or is_confirm:
  await append_dialog_msgs(...)`. The fate hook STILL receives `msg_ids`
  (CLARIFY fate rows keep being inserted, `confidence=unsure`).
- `_send_reply` accepts `keyboard: InlineKeyboardMarkup | None`
  (`send_llm_text` already takes `reply_markup: ... | None` —
  `libs/telegram/llm_message.py:111`).

**Steps:**
- [ ] 1. RED probe first (proves the fixture is red against live code):
  `uv run python -c "from libs.flows import brain_dialog as bd; print(bd._reply_keyboard.__doc__)"`
  then the failing tests (re-point the two existing keyboard tests):
```python
async def test_observer_non_confirm_reply_has_no_keyboard(ctx) -> None:
    deps = _deps(observer_seam=ObserverSeam(on_reply_posted=_noop_hook))
    # engine turn with a plain (non-confirm) reply ...
    kb = sent_messages[-1].reply_markup
    assert kb is None

async def test_observer_question_not_tracked_for_cleanup(ctx) -> None:
    ...  # run a non-confirm observer turn
    data = await deps.state.get_data()
    assert data.get("dialog_msg_ids", []) == []

async def test_observer_confirm_keeps_three_buttons_and_tracking(ctx) -> None:
    ...  # confirm turn: keyboard is _confirm_keyboard(), ids ARE appended
```
- [ ] 2. Run `pytest tests/libs/flows/test_brain_dialog_observer.py -v` —
  expect FAIL (today the non-confirm observer reply carries edit+cancel and IS
  appended — verified by probe in the plan self-check).
- [ ] 3. Implement the three changes; delete `_edit_cancel_keyboard`; grep
  `edit_cancel` repo-wide and fix the two test references
  (`tests/apps/lab/features/dialog/test_lab_dialog.py`,
  `tests/apps/ad_telegram/features/intake/test_flow.py` — the latter is a
  DM surface assertion, verify it still passes untouched).
- [ ] 4. Run `pytest tests/libs/flows/ tests/apps/lab/ tests/apps/doctor/ tests/apps/ad_telegram/ -v` — PASS.
- [ ] 5. `git add libs/flows/brain_dialog.py tests/` then
  `git commit -m "feat(f8b-T3): observer questions lose buttons and become permanent"`.

**DoD:** observer question = plain message, no keyboard, not in
`dialog_msg_ids`; DM non-confirm keeps cancel-only byte-identical; CLARIFY rows
still inserted.
**Risk:** DM regression — guarded by `test_dm_default_keyboard_unchanged`.

---

### Task 4 — `delivered_refs`: migration `conduit/010` + repo + provider

**Files:**
- Create: `db/migrations/conduit/010_delivered_refs.sql`
- Create: `libs/flows/delivered_refs.py`
- Create: `libs/providers/delivered_refs.py`
- Modify: `libs/providers/__init__.py` (manual list — DI §6)
- Modify: `tests/libs/test_migrate_fresh_db.py:77` (45 → 46)
- Test: NEW `tests/libs/flows/test_delivered_refs.py`

**Migration (complete):**
```sql
-- f8b deliveries map (design §4.8 + parent §4.17-A5): (chat, message) -> what
-- the bot delivered there. No FK (the delivery log outlives cases/sends).
CREATE TABLE IF NOT EXISTS call_bot.delivered_refs (
    chat_id    bigint      NOT NULL,
    message_id bigint      NOT NULL,
    thread_id  bigint,
    kind       text        NOT NULL,
    ref        jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (chat_id, message_id)
);
-- the f8c asking-manager resolution scans a thread newest-first
CREATE INDEX IF NOT EXISTS delivered_refs_thread_idx
    ON call_bot.delivered_refs (chat_id, thread_id, created_at DESC);
```

**Interfaces produced:**
```python
# libs/flows/delivered_refs.py  (repo-beside-flow; module imports libs ONLY)
class DeliveredKind(StrEnum):
    FILE = "file"
    MANAGER_MSG = "manager_msg"
    LAB_ANSWER = "lab_answer"   # reserved: first writer is f8c

@dataclass(frozen=True, slots=True)
class DeliveredRef:
    chat_id: int
    message_id: int
    thread_id: int | None
    kind: DeliveredKind
    ref: dict[str, Any]
    # ref keys by kind (documented contract, jsonb-additive per database.md §20):
    #   file:        file_no int|null, file_id str, case_id|send_id int,
    #                album_key str|null, label str|null
    #   manager_msg: sender_id int|null, event_id int|null
    #   lab_answer:  event_id int

class DeliveredRefsRepo:
    __slots__ = ("_pool",)
    async def record(self, *, chat_id: int, message_id: int,
                     thread_id: int | None, kind: DeliveredKind,
                     ref: dict[str, Any]) -> None: ...   # UPSERT, raises
    async def get_many(self, chat_id: int,
                       message_ids: Sequence[int]) -> dict[int, DeliveredRef]: ...
    async def recent_manager_senders(self, chat_id: int, thread_id: int | None,
                                     *, limit: int = 5) -> list[int]: ...

async def record_delivered_ref(repo: DeliveredRefsRepo, *, chat_id, message_id,
                               thread_id, kind, ref, **log_extra) -> None:
    """Degrading writer wrapper (C15): narrow asyncpg catch ->
    logger.warning("delivered_ref_record_failed", ...) — a lost row only costs
    the reply-resolution fallback, never the delivery."""

def reply_ref_suffix(ref: DeliveredRef) -> str | None:
    """The INPUT-line suffix for a resolved reply: kind FILE ->
    '(reply to: file {no} — {label})' (no omitted when null, label falls back
    to ref kind); other kinds -> None (caller keeps the raw quote)."""
```
- `recent_manager_senders`: `SELECT DISTINCT ON` newest-first over
  `kind='manager_msg'` rows, reading `ref->>'sender_id'` — the f8c consumer;
  built now so the table's index and shape are proven.
- `get_many`: `WHERE chat_id = $1 AND message_id = ANY($2::bigint[])`
  (postgres-patterns §5 — one round-trip per batch).

**Provider (complete):**
```python
# libs/providers/delivered_refs.py
class DeliveredRefsProvider(Provider):
    scope = Scope.APP

    @provide
    async def repo(self, pool: asyncpg.Pool) -> AsyncIterator[DeliveredRefsRepo]:
        yield DeliveredRefsRepo(pool)
```
Append `DeliveredRefsProvider()` to `get_libs_providers()` (manual — DI §6).

**Steps:**
- [ ] 1. Failing tests (`tests/libs/flows/test_delivered_refs.py`, real-DB
  pattern of `test_observer_proposals.py` — `test_pool` fixture):
  `test_record_and_get_many_roundtrip`, `test_record_upsert_overwrites`,
  `test_get_many_missing_ids_absent`, `test_recent_manager_senders_newest_first
  _distinct`, `test_reply_ref_suffix_file_with_and_without_no`,
  `test_record_delivered_ref_degrades_on_db_error` (AsyncMock repo raising
  `asyncpg.PostgresError`, assert warning + no raise, `capture_logs`).
- [ ] 2. Run `pytest tests/libs/flows/test_delivered_refs.py -v` — FAIL
  (ImportError — new module).
- [ ] 3. Write migration + module + provider + list entry; bump the fresh-DB
  count test to `applied == 46  # 22 call_bot + 3 potential + 8 lab + 10 conduit
  + 3 doctor`.
- [ ] 4. Run `pytest tests/libs/flows/test_delivered_refs.py tests/libs/test_migrate_fresh_db.py -v` — PASS.
  Container smoke: `pytest tests/ -k "container or providers" -v` (BLAST-GREP:
  `make_async_container` fixtures resolve the new provider only via
  `get_libs_providers()` — no per-test wiring expected; fix any
  `GraphMissingFactoryError` site the run surfaces).
- [ ] 5. NEW dry card for `libs.flows.delivered_refs` (+ provider) in
  `cards-libs.md` (same commit).
- [ ] 6. `git add db/migrations/conduit/010_delivered_refs.sql libs/flows/delivered_refs.py libs/providers/delivered_refs.py libs/providers/__init__.py tests/libs/ .claude/skills/dry/cards-libs.md`
  then `git commit -m "feat(f8b-T4): call_bot.delivered_refs deliveries map + repo + provider"`.

**DoD:** fresh-DB migration count 46 green; roundtrip green on the real test PG;
General thread stored as `thread_id NULL`.
**Risk:** additive table — rollback = revert (table stays, harmless).

---

### Task 5 — `delivered_refs` writers (row 16)

**Files:**
- Modify: `apps/doctor/services/board_service.py` (`record_round`,
  `_rebuild_rounds`/`_resend_file`)
- Modify: `apps/doctor/adapters/doctor_link.py` (`deliver_manager_message`)
- Modify: `apps/doctor/services/relay_executor.py` (manager-DM leg)
- Modify: `apps/lab/services/board_service.py` (`deliver_message`/`_post`)
- Modify: `libs/lab_link/__init__.py` + `apps/lab/adapters/lab_link.py`
  (`deliver` gains `sender_id`), `libs/doctor_link/__init__.py`
  (`deliver_manager_message` gains `sender_id`)
- Modify callers: `apps/potential/mcp_producer_tools.py` (pass
  `sender_id=ctx.telegram_id` at both delivery tools)
- Modify providers: `apps/doctor/providers/board.py`,
  `apps/doctor/providers/dialog.py`, `apps/lab/providers/lab.py`
  (inject `DeliveredRefsRepo` into the four services)
- Test: extend `tests/apps/doctor/services/test_board_service.py`,
  `tests/apps/doctor/adapters/test_dispatch_case.py`,
  `tests/apps/doctor/services/test_relay_executor.py`,
  `tests/apps/lab/` board-service tests.

**EXHAUSTIVE constructor-site table (hardening pass, owner-requested
2026-07-18 — grep-enumerated; this IS the complete list, Execute discovers
nothing):**

| Service gaining `DeliveredRefsRepo` | Production ctor site | Test ctor sites |
|---|---|---|
| doctor `DoctorBoardService` | `apps/doctor/providers/board.py` | `tests/apps/doctor/services/test_board_service.py` · `tests/apps/doctor/services/test_commit_verdict_surface.py` |
| `BoardDoctorDispatcher` (doctor_link adapter) | `apps/doctor/providers/dispatch.py` | `tests/apps/doctor/adapters/test_dispatch_case.py` |
| `RelayExecutor` | `apps/doctor/providers/dialog.py` | `tests/apps/doctor/services/test_relay_executor.py` |
| lab `BoardService` | `apps/lab/providers/lab.py` | `tests/apps/lab/services/test_board_service.py` · `tests/apps/lab/services/test_deliver.py` |

Indirect wiring is COVERED automatically: `tests/mock_server/e2e_harness.py`
builds its container from `get_libs_providers()` (line 233) + the app
provider packs — the T4 `DeliveredRefsProvider` flows in with zero harness
edits (verified 2026-07-18). Caller signature changes
(`sender_id=` kwargs) additionally touch: `apps/potential/mcp_producer_tools.py`
→ `tests/apps/potential/test_mcp_producer_tools.py`,
`tests/apps/doctor/test_topic_post_seam_drift.py` (source-grep drift-lock over
the deliver seams — re-read its needles after editing `doctor_link.py`).

**Writer mapping (C5/C6, exact):**
1. `record_round` — after `apply_to_snapshot`, re-read the snapshot; zip the
   LAST round's `file_refs` with `posted` (`zip(refs, posted, strict=True)` —
   same order by construction); for each pair
   `record_delivered_ref(kind=FILE, chat_id=cfg.tg_group_id,
   message_id=p.message_id, thread_id=case.topic_thread_id,
   ref={"file_no": r.file_no, "file_id": r.file_id, "case_id": case_id,
   "album_key": f"case{case_id}r{round_no}", "label": r.caption or r.kind})`.
   (`cfg` via `self._cfg_for_doctor(case)`; `case` via `self._case_repo.get`.)
2. `_resend_file` returns the posted `message_id` (was discarded); the rebuild
   loop records a FILE ref per re-posted file with the SAME shape (rebuilds
   re-write — design §4.8).
3. `deliver_manager_message(..., sender_id: int | None = None)` — records
   MANAGER_MSG for the text message (`ref={"sender_id": sender_id,
   "event_id": None}`) and a FILE ref when `file` was posted
   (`ref={"file_id": ..., "case_id": case.id, "file_no": None,
   "label": kind}`).
4. `RelayExecutor` — after the `doctor_message` event id is known: one
   MANAGER_MSG ref per DM message id (`chat_id=assigned`, `thread_id=None`,
   `ref={"sender_id": duty_row.doctor_telegram_id, "event_id": event_id}`);
   helper `_doctor_row` extracted so name AND telegram id come from one resolve.
5. Lab `deliver_message(..., sender_id: int | None = None)` — `_post` returns
   `(text_msg_id, file_msg_ids)`; records MANAGER_MSG for the text and FILE per
   file (`ref={"file_id": ..., "send_id": send_id, "file_no": None,
   "label": kind}`); General thread recorded with `thread_id=None` (C4).
   Callers pass `sender_id`: `RelayExecutor._deliver_lab` (doctor id),
   producer `deliver` tool (`ctx.telegram_id`).

**Steps:**
- [ ] 1. Failing tests, one per writer (AsyncMock `DeliveredRefsRepo` /
  spy `record_delivered_ref`), e.g.:
```python
async def test_record_round_writes_delivered_file_refs(...) -> None:
    ...  # record_round with 2 posted files
    assert delivered.record.await_count == 2
    ref = delivered.record.await_args_list[0].kwargs["ref"]
    assert ref["file_no"] == 1 and ref["album_key"] == "case7r1"
```
  plus `test_deliver_manager_message_records_manager_msg`,
  `test_relay_executor_records_dm_refs_with_event_id`,
  `test_lab_deliver_records_text_and_files`,
  `test_writer_degrades_on_db_error` (repo raises → delivery still returns).
- [ ] 2. Run targeted — FAIL (constructor TypeErrors / zero record calls).
- [ ] 3. Implement writers + provider injections + caller updates.
- [ ] 4. Run the FULL suite `pytest tests/` — PASS (hardening pass: the targeted
  subset is NOT enough here — a DI-graph change must prove the whole tree; every
  red lands in a file from the table above or it is a NEW finding to record in
  the hand-off, never a silent fix).
- [ ] 5. `git add apps/doctor/ apps/lab/ apps/potential/mcp_producer_tools.py libs/lab_link/__init__.py libs/doctor_link/__init__.py tests/`
  then `git commit -m "feat(f8b-T5): delivered_refs writers on all four delivery seams"`.

**DoD:** every bot-delivered file/person-message in doctor topics, lab topics
and manager DMs writes one ref row; a DB failure on the write never breaks the
delivery (warning only).
**Risk:** constructor blast radius — enumerated above; suite catches stragglers.

---

### Task 6 — Reply-to-file resolution into INPUT lines (row 17)

**Files:**
- Modify: `apps/doctor/services/dialog_service.py` (`compose_batch` + ctor dep)
- Modify: `apps/doctor/features/dialog/runner.py` (no change beyond T2/T5 deps —
  verify), `apps/lab/features/dialog/runner.py` (`_compose_prompt` + resolution)
- Modify: `apps/doctor/providers/dialog.py` (DoctorDialogService gains
  `DeliveredRefsRepo`)
- Test: `tests/apps/doctor/services/test_dialog_service.py`,
  `tests/apps/lab/features/dialog/test_lab_dialog.py`,
  `tests/apps/doctor/test_brain_contract.py` (pin the line shape)

**Behaviour:** for every batched line with `reply_to_message_id`, resolve
`get_many(chat_id, ids)` ONCE per batch; a hit with `kind=FILE` replaces the
quote suffix with `reply_ref_suffix(ref)` — the raw quote stays the fallback
(no ref / other kind). Both girl-topic surfaces; lab General excluded (C13 —
`_compose_prompt` resolution only runs when `send is not None`).

**Steps:**
- [ ] 1. Failing tests:
```python
async def test_compose_batch_resolves_reply_to_delivered_file(...) -> None:
    delivered.get_many.return_value = {
        555: DeliveredRef(chat_id=-1, message_id=555, thread_id=7,
                          kind=DeliveredKind.FILE,
                          ref={"file_no": 3, "label": "analysis_form"}),
    }
    prompt = await service.compose_batch(topic, entries, first_turn=False,
                                         rebuild=False, thread_id=7)
    assert "(reply to: file 3" in prompt and "analysis_form" in prompt

async def test_compose_batch_keeps_quote_when_unresolved(...) -> None:
    delivered.get_many.return_value = {}
    ...
    assert "(reply to: " in prompt  # the raw quote fallback survives
```
  Contract pin (`test_brain_contract.py`): the brain file cites the literal
  prefix `(reply to: file ` — assert the constant used by `reply_ref_suffix`
  matches the brain text token (added in Task 11).
- [ ] 2. Run — FAIL (ctor TypeError / suffix absent).
- [ ] 3. Implement: `DoctorDialogService.__init__` gains
  `delivered: DeliveredRefsRepo`; `compose_batch` collects
  `{line.reply_to_message_id}`, calls `get_many`, applies suffix. Lab runner:
  resolve the map before `_compose_prompt`; `_compose_prompt` gains
  `resolved: dict[int, DeliveredRef]` param (pure function stays pure).
- [ ] 4. Run `pytest tests/apps/doctor/ tests/apps/lab/ -v` — PASS
  (fix DoctorDialogService fixture ctors: `test_runner.py`,
  `test_confirm_commit.py`, `test_dialog_handlers.py`, `test_dialog_service.py`).
- [ ] 5. `git add apps/doctor/ apps/lab/ tests/` then
  `git commit -m "feat(f8b-T6): reply-onto-file resolves into INPUT file references"`.

**DoD:** a reply onto a bot-delivered file composes
`(reply to: file {no} — {label})`; unresolved replies keep today's quote;
one `get_many` round-trip per batch.
**Risk:** prompt-shape change — probes re-pin at Task 13.

---

### Task 7 — Doctor bare files: markers + capture + deep-read extension (row 18 code half)

**Files:**
- Create: `libs/files/markers.py`
- Modify: `libs/files/capture.py` (`capture_and_classify`), `libs/files/repo.py`
  (`by_id`)
- Modify: `apps/doctor/features/dialog/handlers.py` (`_handle_media` bare branch
  + supervised task)
- Modify: `apps/doctor/mcp_tools_observer.py` (`read_case_file` +
  `captured_file_id`)
- Test: NEW `tests/libs/files/test_markers.py`, extend
  `tests/libs/files/` capture tests, `tests/apps/doctor/features/dialog/test_dialog_handlers.py`,
  `tests/apps/doctor/test_mcp_tools_observer.py`,
  `tests/apps/doctor/test_brain_contract.py` (marker + arg pins)

**Interfaces produced:**
```python
# libs/files/markers.py
FILE_MARKER_PREFIX = "[file"

def file_marker_line(record_id: int | None, category: FileCategory) -> str:
    """Brain-facing English marker for a captured bare file (design §4.9):
    '[file f{id}] {category}'; capture failure -> '[file] unclassified'."""
```
```python
# libs/files/capture.py
async def capture_and_classify(self, *, local_path, file_id, source,
                               contact_id, created_by, mime,
                               ) -> tuple[FileRef, int, FileCategory]:
    """Total capture + AWAITED label (C12): same row+GCS body as capture()
    (shared private helper), then hash-dedup or ONE classifier call inline —
    no fire-and-forget double-classify. Returns (ref, files_row_id, category);
    classifier None / APIError / no gs_uri -> FileCategory.UNCLASSIFIED."""
```
```python
# libs/files/repo.py
async def by_id(self, file_id: int) -> FileRecord | None: ...
```
- `_handle_media` bare branch (caption empty, `_captioned_media_of` hit):
  `force_ru()`, `_retire_live_keyboards`, then a SUPERVISED fire-and-forget task
  (the `_spawn_voice_task` set + done-callback pattern — >500 ms rule):
  download to `Path(tempfile.gettempdir()) / f"doctor_file_{safe}.bin"`
  (the `producer_dialog._scratch_path` shape, unlink in `finally`) →
  `capture_and_classify(source=FileSource.DOCTOR,
  contact_id=topic.case.contact_id, created_by=msg.from_user.id, mime=...)`
  (photo → `image/jpeg`; document → `msg.document.mime_type or
  "application/octet-stream"`; video → `msg.video.mime_type or "video/mp4"`) →
  `conductor.submit(key, TopicLine(text=file_marker_line(rid, category),
  file_id=..., file_kind=..., ...))`.
  Failure branch: `logger.exception("doctor_bare_file_capture_failed", ...)`
  (→ error topic) and STILL submit
  `file_marker_line(None, FileCategory.UNCLASSIFIED)` with the file_id — the
  thread stays observed (the voice-degrade precedent).
  The final `doctor_dialog_media_ignored` branch now covers only content types
  with no file (stickers, locations, ...).
- `read_case_file`: schema `required` becomes `["prompt"]`; new optional int
  `captured_file_id`; code refuses unless EXACTLY ONE of
  `file_no`/`captured_file_id` (directive text names both); captured path:
  `FilesRepository.by_id` → refuse when missing, `record.contact_id !=
  case.contact_id`, or `telegram_file_id is None`; else
  `DocumentReaderService.read(file_id=record.telegram_file_id, ...)`.

**Structured events:** `doctor_bare_file_captured` (INFO: contact_id,
files_row_id, category, size), `doctor_bare_file_capture_failed` (ERROR),
plus the existing `file_captured`/`file_classified*` from the capture path.

**Steps:**
- [ ] 1. Failing tests: `test_file_marker_line_with_and_without_id`;
  `test_capture_and_classify_dedups_by_hash` /
  `test_capture_and_classify_classifier_none_is_unclassified`;
  handler test `test_bare_file_becomes_marker_line` (MockTelegramBot document
  update without caption → drained task → `conductor.submit` line text starts
  `"[file f"`); `test_bare_file_capture_failure_still_submits_line`;
  tool tests `test_read_case_file_by_captured_id`,
  `test_read_case_file_refuses_foreign_contact`,
  `test_read_case_file_refuses_both_args`. Contract pins:
  `FILE_MARKER_PREFIX` cited in the brain text (asserted after Task 11 — the
  pin test lands now referencing the constant, brain grep added in T11's step),
  tool arg `captured_file_id` spelled in the brain doc.
- [ ] 2. Run — FAIL (ImportError markers; TypeError capture; tool refusal absent).
- [ ] 3. Implement (refactor `capture()` body into `_capture_row(...)` shared by
  both public methods — behaviour of `capture()` byte-identical, its existing
  tests must stay green untouched).
- [ ] 4. Run `pytest tests/libs/files/ tests/apps/doctor/ -v` — PASS.
- [ ] 5. NEW dry card `libs.files.markers` + capture card update (same commit).
- [ ] 6. `git add libs/files/ apps/doctor/ tests/ .claude/skills/dry/cards-libs.md`
  then `git commit -m "feat(f8b-T7): doctor bare-file capture + glance marker + captured-file deep read"`.

**DoD:** a bare doctor photo/document/video lands as a `[file f{id}] {category}`
line through the 3 s conductor; capture failure degrades loud-but-observed;
the brain can deep-read a captured file by row id, girl-scoped.
**Risk:** >20 MB video downloads fail via cloud API → the failure branch covers
it (marker without id); no interim stub (accepted degrade, not a hole).

---

### Task 8 — Album machinery: `media_albums` + preview album + evidence-album seam + cleanup (row 20 core)

**Files:**
- Create: `libs/telegram/media_albums.py`
- Modify: `libs/flows/observer_proposals.py` (`FateHookSeams.post_evidence_album`,
  hook wiring, `record_album_msg_ids`, `album_ids_for_topic`,
  `write_confirmed_fate` compare fix, `collect_dialog_screen_ids`)
- Modify: `apps/doctor/mcp_tools_observer.py` (`_send_relay_files` → albums +
  id recording)
- Modify: `apps/doctor/features/dialog/handlers.py` (`_delete_dialog_screen`
  merges album ids), `apps/lab/features/dialog/handlers.py` (both press deletes
  merge album ids)
- Modify: `apps/doctor/features/dialog/runner.py` (build the evidence seam),
  `apps/doctor/services/dialog_service.py` (`evidence_pairs`)
- Modify: `apps/doctor/services/relay_executor.py` (import `input_media_for`
  from the new module — dedup of `_input_media`)
- Test: NEW `tests/libs/telegram/test_media_albums.py`, extend
  `tests/libs/flows/test_observer_proposals.py`,
  `tests/apps/doctor/test_mcp_tools_observer.py`,
  `tests/apps/doctor/features/dialog/test_dialog_handlers.py` +
  `test_confirm_commit.py`, `tests/apps/lab/features/dialog/test_lab_dialog.py`

**Interfaces produced:**
```python
# libs/telegram/media_albums.py
type FilePair = tuple[str, str]  # (file_id, kind) — the snapshot 3-way

def input_media_for(kind: str, file_id: str,
                    caption: str | None = None) -> MediaUnion:
    """photo/video/document 3-way (moved from relay_executor — one home)."""

def partition_for_albums(files: Sequence[FilePair]) -> list[list[FilePair]]:
    """Telegram homogeneity (messages.md:234): photos+videos group together,
    documents group separately; chunks of <=10, input order preserved inside
    each partition."""

async def post_file_albums(sender: GroupSender, chat_id: int, thread_id: int,
                           files: Sequence[FilePair]) -> list[int]:
    """Post the pairs directly under the current message: single file ->
    one kind-dispatched send; each >=2 chunk -> ONE send_media_group.
    Returns every posted message id. Raises TelegramAPIError — callers own
    the degrade (enhancement vs required)."""
```
```python
# libs/flows/observer_proposals.py
class FateHookSeams:
    decision_presser: DesignatedPresser | None = None
    strip_keyboard: Callable[[int], Awaitable[None]] | None = None
    post_evidence_album: Callable[[list[int]], Awaitable[list[int]]] | None = None
    # ^ doctor runner supplies: resolve nos -> pairs via the case snapshot,
    #   post under the just-posted proposal, return posted ids ([] on a
    #   tolerated Telegram failure — logged by the seam impl).

class ObserverProposalsRepo:
    async def record_album_msg_ids(self, pid: int, ids: list[int]) -> None: ...
        # payload = payload || {"album_msg_ids": ids}
    async def album_ids_for_topic(self, chat_id: int,
                                  thread_id: int | None) -> list[int]: ...
        # rows with payload ? 'album_msg_ids' AND (fate IS NULL OR
        # fate = 'superseded') — flattened (C7)

def collect_dialog_screen_ids(data: dict[str, Any], *, pressed_msg_id: int,
                              proposal_msg_id: int | None,
                              album_ids: Sequence[int]) -> list[int]:
    """ONE cleanup collector (grill 10): FSM dialog_msg_ids + pressed +
    proposal + every tracked album id, deduped + sorted."""
```
- Hook: after `set_msg_id`, when the raise is a CONFIDENT decision confirm:
  `nos = [n for n in facts.get("evidence_file_nos", []) if isinstance(n, int)]`;
  empty → `logger.warning("observer_confirm_no_evidence", ...)` (C11);
  non-empty + seam → `ids = await seams.post_evidence_album(nos)`;
  `ids` → `record_album_msg_ids(pid, ids)` +
  `logger.info("observer_evidence_album_posted", pid=pid, count=len(ids))`.
- Doctor runner seam impl: closes over the request scope —
  `dialog.evidence_pairs(topic, nos)` (NEW service method: read snapshot,
  map `file_no -> (file_id, kind)` from `rounds[*].file_refs`, unknown nos
  skipped with a WARNING) then `post_file_albums(...)`; catches
  `TelegramAPIError` → `logger.warning("observer_evidence_album_failed", ...)`
  → returns `[]` (the proposal stands — human-first).
- `_run_propose_relay`: replace the `_send_relay_files` per-file loop with
  `album_ids = await post_file_albums(sender, chat_id, thread_id,
  list(zip(valid.file_ids, kinds, strict=True)))`; when `pid is not None` →
  `record_album_msg_ids(pid, album_ids)`. Videos now ride natively (closes the
  documents-only preview gap).
- Press-side deletes: doctor `_run_doctor_confirm`/`_run_doctor_cancel` fetch
  `album_ids = await proposals.album_ids_for_topic(chat_id, thread_id)` before
  `_delete_dialog_screen` (which now takes `album_ids`); both lab press paths
  merge the same via `collect_dialog_screen_ids`.
- `write_confirmed_fate` compare fix (C8): compare
  `{k: v for k, v in p.items() if k != "album_msg_ids"}` on both sides;
  `edit_diff` stores the stripped shapes.

**Steps:**
- [ ] 1. Failing tests:
```python
def test_partition_mixed_kinds() -> None:
    files = [("p1", "photo"), ("v1", "video"), ("d1", "document"), ("p2", "photo")]
    parts = partition_for_albums(files)
    assert parts == [[("p1", "photo"), ("v1", "video"), ("p2", "photo")],
                     [("d1", "document")]]

def test_partition_chunks_at_ten() -> None: ...
async def test_post_single_file_uses_kind_send(...) -> None: ...
async def test_post_two_photos_is_one_media_group(...) -> None: ...
```
  plus `test_hook_posts_evidence_album_and_records_ids`,
  `test_hook_warns_on_confident_decision_without_evidence`,
  `test_write_confirmed_fate_ignores_album_ids_in_compare`,
  `test_album_ids_for_topic_includes_superseded_excludes_confirmed`,
  `test_propose_relay_posts_media_group_and_records_album`
  (asserts `send_media_group` called — RED today: the tool loops
  `send_photo`/`send_document`, `mcp_tools_observer.py:363-368`),
  `test_press_delete_includes_superseded_album` (a superseded row's album ids
  land in the delete set — the grill-10 test),
  `test_collect_dialog_screen_ids_merges_and_dedupes`.
- [ ] 2. Run — FAIL (new module ImportError; media-group assertion red).
- [ ] 3. Implement all pieces; move `_input_media` out of `relay_executor`
  (import `input_media_for` — pure move, no logic change).
- [ ] 4. Run `pytest tests/libs/ tests/apps/doctor/ tests/apps/lab/ -v` — PASS.
- [ ] 5. NEW dry card `libs.telegram.media_albums`; update the
  `observer_proposals` card (album seam + cleanup collector).
- [ ] 6. `git add libs/telegram/media_albums.py libs/flows/observer_proposals.py apps/doctor/ apps/lab/ tests/ .claude/skills/dry/cards-libs.md`
  then `git commit -m "feat(f8b-T8): evidence albums under proposals + album-aware press cleanup"`.

**DoD:** every file-grounded proposal carries its files as native albums
(video included) directly under it; album ids ride the row payload; ✅/◀
screen delete removes proposal albums including superseded drafts' albums;
fate compare unaffected by album bookkeeping.
**Risk:** Telegram album errors — seam degrades to no album (WARNING), never
blocks the raise.

---

### Task 9 — Verdict-record album + named relay header (rows 20 tail + 21)

**Files:**
- Modify: `apps/doctor/services/board_service.py` (`commit_verdict_surface`
  gains `evidence: Sequence[tuple[str, str]] = ()`)
- Modify: `apps/doctor/features/dialog/handlers.py` (`_on_success` resolves
  evidence pairs from the stashed `confirm_facts`)
- Modify: `libs/templates/observer.py`
  (`relay_preview_to_manager(name: str)`), `apps/doctor/mcp_tools_observer.py`
  (resolve the manager NAME at raise)
- Test: `tests/apps/doctor/services/test_board_service.py`,
  `tests/apps/doctor/features/dialog/test_confirm_commit.py`,
  `tests/libs/templates/test_observer_templates.py`,
  `tests/apps/doctor/test_mcp_tools_observer.py`

**Behaviour:**
- `_on_success` (verdict branch): parse `fresh.get("confirm_facts")` JSON;
  `nos` → `pairs = await dialog.evidence_pairs(topic, nos)` (Task 8 method);
  pass `evidence=pairs` into `commit_verdict_surface`. There, AFTER the pin
  step: `await post_file_albums(self._sender, cfg.tg_group_id, thread_id,
  evidence)` inside the existing `_DEGRADE_ERRORS` degrade pattern →
  `logger.error("doctor_verdict_album_failed", ...)` on failure (the record is
  already posted+pinned; the album is evidence adjacency, degrade loud). Album
  ids NOT tracked (permanent — C7).
- `relay_preview_to_manager(name)`: template takes the manager display name
  (R2 — RU/UZ verbatims from the verbatims memory land at Execute; symbol-only
  here). `_run_propose_relay` (recipient=manager): `_require_assigned_manager`
  is refactored to return the assigned manager id (or the refusal); the name
  resolves via `ManagerAuthChecker.get_by_telegram_id(assigned).pseudonym`
  inside the SAME request scope `_relay_presser` already opens; header =
  `ObserverTemplates.relay_preview_to_manager(name)`.

**Steps:**
- [ ] 1. Failing tests: `test_commit_verdict_posts_evidence_album_after_pin`
  (order: record post → pin → album; ids asserted via the recorded
  GroupSender calls), `test_commit_verdict_album_failure_degrades`
  (TelegramNetworkError from `send_media_group` → chain completes, event
  written), `test_relay_preview_header_names_manager` (RED probe: today
  `ObserverTemplates.relay_preview_to_manager()` takes NO argument —
  `libs/templates/observer.py:34`), `test_on_success_passes_evidence_pairs`.
- [ ] 2. Run — FAIL.
- [ ] 3. Implement; UZ half of the named header follows the existing `_t`
  mirror pattern (Execute copies the RU verbatim; UZ proposed at Execute per
  the verbatims memory note). Template test asserts the `{name}` substitution
  in BOTH language branches (`_lang_var.set("uz")` — templates.md §11).
- [ ] 4. Run `pytest tests/apps/doctor/ tests/libs/templates/ -v` — PASS.
- [ ] 5. `git add apps/doctor/ libs/templates/observer.py tests/` then
  `git commit -m "feat(f8b-T9): verdict record keeps its evidence album; relay preview names the manager"`.

**DoD:** a confirmed verdict's fresh pinned record is followed by its evidence
album; a manager-bound relay preview header carries the manager's pseudonym.
**Risk:** none beyond degrade paths — both tested.

---

### Task 10 — Narrow repo Protocol slices + `AnyOf` provider (row 15 tail, DI §14)

**Files:**
- Modify: `libs/flows/observer_proposals.py` (four Protocols),
  `libs/providers/observer_proposals.py` (`AnyOf`)
- Modify consumers: `apps/doctor/features/dialog/handlers.py`,
  `apps/lab/features/dialog/handlers.py`, both runners,
  `apps/doctor/services/{dialog_service,relay_executor}.py`,
  `apps/doctor/mcp_tools_observer.py`, `scheduled_jobs.py`
- Test: extend `tests/libs/flows/test_observer_proposals.py` (slice
  conformance), container smoke

**Interfaces produced (method sets are the FINAL post-T8 surface):**
```python
class ProposalRaiseSide(Protocol):      # hook, propose_relay, runners
    insert_raise; set_msg_id; mark_superseded; pending_of_kind
    record_album_msg_ids
class ProposalPressSide(Protocol):      # press handlers, RelayExecutor
    get; latest_pending; pending_by_msg_id; set_fate; bump_wrong_role
    chain_first_payload; record_relay_sent; record_relay_answered
    record_relay_event_id; album_ids_for_topic
class ProposalStateReader(Protocol):    # STATE composers (dialog_service, lab runner)
    pending_for_topic; open_relays; recent_confirmed_relays
class ProposalSweepSide(Protocol):      # scheduled_jobs sweeps
    expire_pending_for_topic
```
Provider: `AnyOf[ObserverProposalsRepo, ProposalRaiseSide, ProposalPressSide,
ProposalStateReader, ProposalSweepSide]`. Free functions widen their parameter
types (`resolve_pending_row(press: ProposalPressSide, ...)`,
`write_confirmed_fate(press: ProposalPressSide, ...)`,
`build_reply_fate_hook(proposals: ProposalRaiseSide, ...)`). Handlers inject
only their slice (`FromDishka[ProposalPressSide]`); `scheduled_jobs` resolves
`ProposalSweepSide`.

**Steps:**
- [ ] 1. Failing test — structural conformance + provider resolution:
```python
def test_repo_satisfies_every_slice() -> None:
    for proto in (ProposalRaiseSide, ProposalPressSide,
                  ProposalStateReader, ProposalSweepSide):
        missing = [m for m in _protocol_members(proto)
                   if not hasattr(ObserverProposalsRepo, m)]
        assert not missing, (proto, missing)

async def test_container_resolves_each_slice_to_the_same_repo() -> None: ...
```
- [ ] 2. Run — FAIL (ImportError).
- [ ] 3. Implement Protocols + `AnyOf` + consumer repoints; run
  `uv run mypy --strict libs/flows/observer_proposals.py apps/doctor apps/lab`
  scoped — clean.
- [ ] 4. Run `pytest tests/ -v` (FULL suite — DI graph change) — PASS.
- [ ] 5. Update the `observer_proposals` + provider dry cards (slices).
- [ ] 6. `git add libs/ apps/ scheduled_jobs.py tests/ .claude/skills/dry/cards-libs.md`
  then `git commit -m "feat(f8b-T10): narrow observer-repo Protocol slices via AnyOf"`.

**DoD:** every consumer injects its slice; one repo instance behind all keys;
full suite + scoped strict mypy green.
**Risk:** DI graph — the full-suite run is the gate.

---

### Task 11 — Brain: file-reference rules + bare-file combined ask (rows 18 brain half + 19)

**Files:**
- Modify: `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` and
  `ai/surfaces/doctor-operator/CLAUDE.md` (tool description for
  `read_case_file` + the STATE/INPUT additions)
- Test: `tests/apps/doctor/test_brain_contract.py` (extend)

**MANDATORY:** invoke `dev-ai-brain` BEFORE editing (design §4.16-3); brain text
ENGLISH-ONLY; principles, zero canned phrases; the belt re-run (Task 13) is the
eval guard — post-belt brain edits follow T13's bounded tuning protocol
(≤3 wording rounds per probe, full-belt re-run each round).

**Draft content (English — refine with `dev-ai-brain`, keep the contract tokens
byte-exact):** a new section "Files in the room" teaching:
1. An INPUT line suffix `(reply to: file N — label)` is a CODE-resolved
   reference: that file IS the one the speaker means — never re-read it with
   vision, never ask which file.
2. A no-reply contextual mention ("her PCR", "that ultrasound") resolves against
   the STATE deviation/file list; one focused question ONLY when two or more
   files genuinely fit.
3. A whole-pack request ("send her analyses to the lab") picks the needed
   SUBSET of file numbers by content — never blindly all.
4. A reply that contradicts unambiguous words (the speaker replied onto file 2
   but names the content of file 5) → raise the CORRECTED proposal immediately:
   the right file substituted, an explicit substitution line in the body, the
   file attached; ambiguous → one focused question.
5. A line `[file f<id>] <category>` is a bare file a clinic member dropped
   (code captured + labelled it). Derive the outcome FIRST (Task 12 rule):
   caption/reply/context already say where it goes and with what words →
   straight confirm proposal with the file attached; one half missing → ask
   only that half; both missing → ONE combined question (recipient AND the
   outgoing words together). Reference the file in tool calls by
   `captured_file_id=<id>`; `read_case_file` deep-reads it when the
   conversation turns on its content.
6. Decision confirms name their basis: pass the file NUMBERS in
   `evidence_file_nos` INSIDE the `[[FACTS:]]` line —
   `[[FACTS: {"kind": "verdict", "decision": ..., "evidence_file_nos": [...]}]]`
   — code attaches the files under the confirm and under the pinned record.

**Steps:**
- [ ] 1. Failing contract tests: pin `(reply to: file ` + `[file` +
  `captured_file_id` + `evidence_file_nos` appear in the brain bundle AND match
  the code constants (`reply_ref_suffix` prefix, `FILE_MARKER_PREFIX`, tool
  schema keys, FACTS key).
- [ ] 2. Run `pytest tests/apps/doctor/test_brain_contract.py -v` — FAIL.
- [ ] 3. Invoke `dev-ai-brain`; write the section; keep
  `test_operator_brains_are_pure_english` green.
- [ ] 4. Run `pytest tests/apps/doctor/ -v` — PASS.
- [ ] 5. `git add ai/surfaces/doctor-operator/ tests/` then
  `git commit -m "feat(f8b-T11): brain file-reference + bare-file combined-ask rules"`.

**DoD:** contract pins green both directions (brain names what code emits).

---

### Task 12 — Brain: GUESS-THE-OUTCOME-FIRST + plain human style + one question (row 23)

**Files:**
- Modify: `ai/surfaces/doctor-operator/.claude/rules/1-observer.md`,
  `ai/surfaces/lab-operator/CLAUDE.md`
- Test: `tests/apps/doctor/test_brain_contract.py` +
  the lab brain corpus checks (existing English-only + contract tests)

**MANDATORY:** `dev-ai-brain` before editing; English-only; principles not
phrases (corpus anchors 700671 / 710643-46 / 721539 ride the PROBES, not the
brain text).

**Draft content (both group brains, adapted per surface):**
- *Guess the outcome first.* Before asking anything, pull what is already
  there — the file's content, the girl's card, the topic history, the caption —
  and derive the complete outcome, so the human presses ONE ✅ instead of
  answering questions. Ask only for what genuinely cannot be derived.
- *At most one question.* When something is missing, ask ONE question phrased
  so a single answer lets you act; never a second question while the first
  hangs; interrogation is forbidden.
- *Plain human style.* Free text reads like a colleague's short message — no
  forced icons, no decorative prefixes; icons live only in coded outcome lines
  and existing glyphs.

**Steps:**
- [ ] 1. Failing check: extend the brain contract with a grep-style pin that the
  doctor bundle contains the one-question rule marker text and the lab bundle
  drops none of its pinned tool tokens (edit safety net).
- [ ] 2. Invoke `dev-ai-brain`; apply to both bundles; English-only test green.
- [ ] 3. Run `pytest tests/apps/doctor/ tests/apps/lab/ tests/libs/docs/ -v` — PASS.
- [ ] 4. `git add ai/ tests/` then
  `git commit -m "feat(f8b-T12): guess-first + plain style + one-question in both group brains"`.

**DoD:** both bundles carry the three principles; zero Cyrillic; contract green.

---

### Task 13 — Probe-belt f8b slice + re-run (row 32)

**Files:** `others/acceptance/conveyor-2/observer/` (gitignored belt —
PLAYBOOK.md + `probes/`), no repo-tracked code.

**New probes, each corpus-anchored (owner rule — real dialogs only):**
- `probe_replyfile` — reply-onto-file cases 1–4 on the live thread families
  (695591 · 698152-99001 · 699074-699101 · 698206/716539/717009/719352/729882)
  + case 5: the wrong-reply corrected proposal. Oracles: the INPUT line carries
  `(reply to: file N — ...)`; zero vision calls on resolved references; the
  corrected proposal names the substitution.
- `probe_file_always_shown` — a rejected-verdict confirm with
  `evidence_file_nos`: album under the proposal AND under the fresh pinned
  record; video files ride the album natively.
- `probe_bare_file` — the 700673→700674 pair family: bare file → `[file f…]`
  marker → combined ask (both halves missing) and straight confirm
  (caption complete).
- Re-point existing probes broken by f8b: any oracle expecting ✏️/◀ under a
  clarify (questions are buttonless now) and the nameless manager-relay header.
- Update PLAYBOOK.md oracles; every sweep reports per-turn wall seconds and
  names the 3 s debounce when quoting production numbers.

**Steps:**
- [ ] 1. Write the probes + re-points; TRUNCATE-per-probe scratch DB
  (`observer_probe_f7` on :5433) per the belt's standard.
- [ ] 2. Run
  `cd others/acceptance/conveyor-2/observer/probes && ENV=test uv run python run_all.py`
  — expect ALL probes PASS (previous 10 + the new ones), each report carrying
  the `--- timing ... ---` block. Paste the summary into the hand-off as
  evidence.
- [ ] 3. **BOUNDED TUNING PROTOCOL (hardening pass, owner-requested
  2026-07-18) — the brain loop may not spin open-ended.** For each failing
  probe, classify FIRST, then act:
  - (a) **oracle wrong** (the probe expects something the design does not
    mandate) → fix the ORACLE, cite the design line in the probe comment;
  - (b) **code wrong** (marker/line/album rendered off-contract) → that is a
    task bug — fix under the owning task's tests (T6–T9), NOT by brain text;
  - (c) **brain wording** (the model misses/overshoots a rule) → ONE brain
    edit via `dev-ai-brain`, re-run the FULL belt (never a single probe in
    isolation — a wording fix must not regress another probe).
  HARD CAP: at most 3 class-(c) rounds PER PROBE. A probe still red after 3
  rounds is recorded in the hand-off as an OPEN FINDING with its 3 diffs +
  reports (owner decides) — never silently weakened, never a 4th blind round.
  Every round's belt summary is kept as evidence.
- [ ] 4. No repo commit (belt is gitignored); the hand-off records the runs
  (including every tuning round and its classification).

**DoD:** belt green including the three new f8b probes — OR green-minus-open-
findings with the protocol's evidence trail; oracles never weakened to pass;
class-(c) rounds ≤3 per probe, each round a full-belt run.

---

### Task 14 — Knowledge-sync + logging registries + final gate (row 33)

**Files:**
- Modify: `docs/system/apps/doctor/observer.md` (deliveries map · reply-to-file
  lines · bare-file capture/glance/combined-ask · evidence albums + cleanup ·
  no-button questions · named relay header · typed payloads/slices),
  `docs/system/apps/doctor/verdict.md` (fresh record + evidence album),
  `docs/system/apps/doctor/core.md` (dispatch/rebuild write delivered_refs),
  `docs/system/apps/lab/general-board.md` (deliver_message writes refs;
  girl-topic reply resolution; General untouched until f8c),
  `docs/system/libs/flows/topic-turns.md` (marker-line note ONLY if TopicLine
  semantics text mentions captioned media — verify, likely no change),
  `docs/system/apps/doctor/logging-events.md` + `docs/system/apps/lab/logging-events.md`
  (new events: `delivered_ref_record_failed` · `doctor_bare_file_captured` ·
  `doctor_bare_file_capture_failed` · `observer_evidence_album_posted` ·
  `observer_evidence_album_failed` · `observer_confirm_no_evidence`).
- Verify NO touch needed: manager skill `potential-track-b` (no
  manager-visible change — the named header lives in the doctor group; the DM
  relay text shape is unchanged) — record the verification in the hand-off.

**Steps:**
- [ ] 1. Invoke `dev-system-spec`; sync each file listed above to the SHIPPED
  code (cite file:line for each claim).
- [ ] 2. Brains were synced in T11/T12 via `dev-ai-brain` — confirm no drift
  (contract suite green).
- [ ] 3. Full gate: `pytest tests/` — ALL green (the one canonical command);
  `/lint` on the touched files — zero findings; Cyrillic gate:
  `grep -P "[\x{0400}-\x{04FF}]" docs/development/plans/2026-07-18-conveyor-2-file-triage-plan.md docs/development/handoff/conveyor-2-file-triage.md`
  → empty.
- [ ] 4. `git add docs/system/` then
  `git commit -m "docs(f8b-T14): system specs + logging registries synced to file-triage"`.

**DoD:** specs match shipped behaviour with citations; registries carry every
new event; full suite green — the evidence lines go into the hand-off.

---

## Spec-coverage map (design row → task)

| Design row / item | Task(s) |
|---|---|
| 15 typed payloads · `TriggerSpan` | 1 |
| 15 narrow repo Protocols | 10 |
| 15 `BrainTurnDeps` observer-seam merge | 2 |
| 15 `GateCause`↔popup drift-lock | 1 |
| 16 deliveries map + writers | 4, 5 |
| 17 reply→file resolution | 6 (+5 for the rows it reads) |
| 18 bare-file capture + glance + conductor line | 7 |
| 18 combined-ask brain protocol | 11 (+12 guess-first frame) |
| 19 brain file-reference rules | 11 |
| 20 `evidence_file_nos` + albums + preview video | 8 (FACTS/albums/cleanup), 9 (record album) |
| 21 named relay header (R2) | 9 |
| 22 no-button questions | 3 |
| 23 guess-first + style + one-question | 12 |
| 32 probes (f8b slice) | 13 |
| 33 knowledge-sync | 14 (+11/12 brains) |
| §5 grill 9 (vocabulary drift) | 1 (typed parse) + 7/11 (contract pins) |
| §5 grill 10 (two cleanup homes) | 8 (`collect_dialog_screen_ids` + test) |
| §5 grill 11 (empty evidence) | 8 (hook WARNING) + 13 (verdict-basis probe) |

No orphan requirement; no orphan task.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design row 15–23 decision maps to a task
  (spec-coverage table); terminology matches the design (`delivered_refs`,
  `ObserverSeam`, `evidence_file_nos`, delete-at-press) and the shipped code
  (symbol names verified at source this session, file:line cited per claim).
- [x] COMPLETENESS: PASS — coverage map has no orphan row and no orphan task;
  every failure branch has an owner (C11/C15, T7 failure branch, T8/T9 degrade
  paths); Clarify log C1–C16 closes every ambiguity, nothing left open.
- [x] GRANULARITY: PASS — 14 tasks, each independently testable and
  reviewer-rejectable with its own TDD cycle + commit; no placeholder text
  (grep for TBD/TODO/"handle errors"/"appropriate" over the doc: zero hits).
- [x] DEPENDENCY: PASS — task graph is topologically valid; [P] pairs (1‖2, 4)
  touch disjoint files; T10 deliberately LAST among code tasks so the Protocol
  slices cover the final method set; migration is single-deploy additive
  (no rename/drop — no two-deploy split needed).
- [x] TESTABILITY: PASS — every task names exact test files, at least one full
  failing-test snippet, the run command and the expected FAIL/PASS.
- [x] FRESH-EXECUTOR: PASS — context briefing lists the exact read order;
  every signature/type an implementer needs is in an Interfaces block; verbatims
  referenced by symbol + memory home; no step relies on session context.
- [x] SAFETY: PASS — every task's rollback is a commit revert (all changes
  additive or behind tests); no irreversible action; belt (T13) is gitignored;
  Norms block restates the standing invariants each task must keep.
- [x] RELOCATIONS: PASS — no file is moved/renamed this phase; the one SYMBOL
  move (`_input_media` → `media_albums.input_media_for`) has its only reference
  site (`relay_executor.py`) repointed inside T8 (repo-wide grep 2026-07-18:
  no other reader).
- [x] OBSERVABILITY: PASS — every new path names its structured events
  (T5 `delivered_ref_record_failed`; T7 `doctor_bare_file_captured`/`_failed`;
  T8 `observer_evidence_album_posted`/`_failed`, `observer_confirm_no_evidence`;
  T9 `doctor_verdict_album_failed`) with levels; registries updated in T14;
  behavioural INFO stays on prod (logging.md §4/§6).
- [x] ERROR-SURFACING: PASS — prod-reachable errors page the topic via
  `logger.error`/`logger.exception` (T7 capture failure; T8/T9 album degrade at
  WARNING is deliberate cosmetic-loss policy with the capture-classifier
  precedent cited); no silent failure: the bare-file failure branch still
  submits an observed line; group surfaces stay silent BY DESIGN (f8a §4.5,
  paged on first failure — unchanged).
- [x] GROUND-TRUTH: PASS — §3 ledger filled for aiogram / asyncpg / Pydantic /
  `get_args`-on-PEP-695 / Gemini classifier, each proven against the installed
  package, a repo-exercised call site, or a live probe run (2026-07-18);
  internal facts carry file:line (e.g. `FileSource.DOCTOR` enums.py:53,
  `send_llm_text` reply_markup nullable llm_message.py:111, sweep callers
  scheduled_jobs.py:124/175, count test test_migrate_fresh_db.py:77); no
  deferral needed — no unverifiable-at-Plan facts remain.
- [x] CROSS-REFS: PASS — post-numbering grep of every `Task N` / `§N` pointer:
  all point at the intended targets (T8 methods consumed by T9/T10; T11 pins
  consumed by T6/T7; T13/T14 referenced as gates); no stale numbering.
- [x] RED-FIXTURES: PASS — probes RUN against live code 2026-07-18:
  (1) observer non-confirm keyboard currently 2-row edit+cancel → T3 fixture
  red; (2) `relay_preview_to_manager("X")` → TypeError → T9 fixture red;
  (3) GateCause union lock GREEN at birth — explicitly declared a lock, not a
  TDD red step; T8's media-group fixture red by code-read
  (`mcp_tools_observer.py:363-368` loops send_photo/send_document); new-module
  fixtures (T4/T7/T8 helpers) are ImportError-exempt; signature-change fixtures
  (T5/T6 ctor deps) are TypeError-red by construction.
- [x] PATH-PIN: PASS — scripted existence sweep over every cited path
  (2026-07-18): zero MISSING; new files are explicitly marked Create:
  (`010_delivered_refs.sql`, `delivered_refs.py` ×2, `media_albums.py`,
  `markers.py`, `test_delivered_refs.py`, `test_media_albums.py`,
  `test_markers.py`, `test_gate_cause_popup_drift.py`).
- [x] BLAST-GREP: PASS — DI/ctor blast radius enumerated from repo-wide greps
  (T1 `insert_raise` caller list; T5/T6 service-ctor fixture lists; T4 container
  smoke for the new provider; T10 full-suite gate for the AnyOf graph);
  invalidated hardcoded count named (`applied == 45` → 46, T4); the migration
  has NO cross-namespace FK (apply-order proof not required); no ban-/scope-list
  gains an entry that the plan's own spec contradicts (G5 regex re-pin T2 allows
  exactly the two group runners the design mandates).
- [x] REUSE-CATALOG: PASS — cards read (`cards-libs.md`, `cards-lab.md`) +
  `docs/system/dry-registry.md` + `docs/system/dry-symbols/{doctor,lab,libs,potential}.md`;
  reuse probe re-run for the plan-new concepts (report quoted in §3); nearest
  components named with reuse-vs-not verdicts; card updates ride the same
  commits as their component changes.
