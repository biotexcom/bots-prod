# conveyor-2-messaging (f7) — implementation plan: the silent observer

> Executor: `dev-execute` (main context, NO subagents). Steps use checkbox syntax for
> tracking. TDD per task: failing test → RED run → minimal impl → GREEN run → commit.
> **LANGUAGE GUARD (owner 2026-07-16): this plan is 100% English — ZERO Cyrillic.** Display
> strings are referenced by template SYMBOL; their RU/UZ verbatims live in project memory
> `project-conveyor2-f7-observer-verbatims` — Execute copies them from there into `_t(ru, uz)`
> templates, never re-invents them, and NEVER pastes them into code comments, enums, payload
> keys, brain rules or commit messages. Run `grep -cP '[\x{0400}-\x{04FF}]'` on every cycle
> doc you touch before committing it (expect 0). The ONE sanctioned Cyrillic surface in CODE
> is `_t(ru, uz)` template bodies and test assertions on them.

**Goal:** flip the doctor/lab group surfaces from bot-led dialog to silent observer — the team
writes freely, the brain raises ONLY business proposals with the standard three buttons
(decisions + any-direction relays), and every raise persists its fate in `observer_proposals`.
Plus carried f6 bugs #1/#3 and the owner-mandated 10-probe real-dialog test as the LAST task.

**Architecture:** reuse the f5a conductor + `brain_dialog` engine (design fork A) — observer
semantics map onto the existing whole-line markers; one keyboard variant + one `on_reply_posted`
seam close the gap. Decisions keep the f5 `confirm_turn` invariant chain (fork B-i); relays are
pure-code sends from the fate row's payload (fork B-ii). New substrate: the
`call_bot.observer_proposals` fate table + repo + APP-scope provider.

**Tech stack:** Python 3.13, aiogram 3.29.1, asyncpg (Pool via Dishka), Redis (aiogram FSM +
topic queues), Claude Code CLI subprocess brains (Sonnet 5 single-tier, owner Q1),
google-genai 2.10.0 on Vertex (voice transcription + `read_case_file` vision).

## Context briefing — READ FIRST (in this order)

1. `docs/development/plans/2026-07-16-conveyor-2-messaging-design.md` — the phase spec. Every
   §N reference below without a file prefix points THERE.
2. `docs/development/handoff/conveyor-2-messaging.md` — LOCKED owner decisions (never
   re-litigate) + gotchas.
3. `docs/system/libs/flows/topic-turns.md` + `docs/system/apps/doctor/verdict.md` — the
   substrate contracts this plan edits.
4. Source substrate (read before touching): `libs/flows/topic_turns.py` ·
   `libs/flows/brain_dialog.py` · `apps/doctor/features/dialog/{handlers,runner}.py` ·
   `apps/lab/features/dialog/{handlers,runner}.py` · `apps/doctor/mcp_tools.py` ·
   `apps/doctor/services/{verdict_rights,verdict_context,dialog_service}.py` ·
   `apps/doctor/features/board/{render,handlers,templates}.py` ·
   `libs/doctor_link/__init__.py` · `apps/potential/adapters/doctor_sink.py` ·
   `apps/potential/services/track_state/{fold,verdict_plan}.py` ·
   `apps/potential/services/program_age_block.py` · `libs/telegram/group_sender.py` ·
   `libs/llm/capture/repo.py` (the repo pattern `observer_proposals` mirrors).
5. Rules: `.claude/rules/{logging,error-handling,database,testing,timezone,templates,
   dependency-injection,handlers,middleware}.md` + `handlers-potential.md`.

### Global constraints (exact values)

- **Task cap:** this plan has EXACTLY 16 tasks — at the owner's cap, no re-slice needed.
- **The real-dialog probe suite (Task 16) is the LAST Execute task** — red→green.
- **Baseline (before) snapshot on the OLD brains runs BEFORE any brain-file edit** — it is
  Step 1 of Task 4 (the first task that edits a brain file). `dev-ai-brain` path 2.
- **Every deleted symbol's reference sites are tasked IN THE SAME task as the deletion**
  (design §4.9 rule; the repo-wide greps are already run — site lists are embedded per task).
- **Big-bang:** never merge to `main`; gaps a later phase closes stay open
  (`feedback_conveyor_no_interim_stubs`). f8/f9 scope is out (design §7).
- **Test command:** full suite = `pytest tests/` (~30 s, `-n auto`); tight loops may narrow
  to a subdir, every done/green claim runs the full suite.
- **Commits:** pathspec EVERY commit (`git add <explicit paths>` — the shared checkout has
  parallel dirty files: `docs/development/plans/2026-07-10-dry-4-research-brief.md`,
  `docs/development/process-observations.md`, `tooling/dry/probe/kpi.json`); verify with
  `git show --stat` after each commit. Unstage `tooling/dry/probe/kpi.json` if the dry gate
  auto-stages it.
- **UI strings:** every human-facing string via `libs.core.i18n._t(ru, uz)` + a UZ-branch
  test (`templates.md` §11). Verbatims: project memory `project-conveyor2-f7-observer-verbatims`.
- **Uzbek is Latin:** every lab-facing text passes `guard_uzbek_latin` at its seam.
- **Group sends/edits:** ONLY through `GroupSender` (never raw `bot.*` for group traffic).
- **Trainee/doctor-facing latency:** handlers enqueue-only; heavy work off-handler
  (>500 ms rule); voice transcription is a supervised fire-and-forget task.
- **Structured logging:** every new path emits `*_started`/`*_completed`-style INFO events
  with `flow_run_id`/`case_id`/`contact_id`; failures `logger.error`/`.exception` so
  `TelegramErrorHandler` forwards to the error topic. New event names are registered in the
  logging-events registries at Task 15.
- **Migrations:** additive only; `db/migrations/conduit/007_observer_proposals.sql`;
  fresh-DB count test bumps 42 → 43 (`tests/libs/test_migrate_fresh_db.py:77`).
- **mypy --strict + ruff clean per task** (families F E W I UP B C4 SIM RET PTH TC; ≤88 cols).

### Skill audit trail (dev-plan §2)

| Skill | Verdict | Why |
|---|---|---|
| `python-idioms` | READ | line-level style for all new code (guards, StrEnum, comprehensions) |
| `error-handling-patterns` | READ | handler matrix, narrow catches, log-or-raise, fire-and-forget safety |
| `structured-logging` | READ | event naming, contextvars, capture_logs testing |
| `python-testing-strategies` | READ | AAA, factory fixtures, AsyncMock at boundaries, Dishka TestProvider |
| `telegram-features` | READ | ReplyParameters, media groups, callback limits, error matrix, 20/min group budget |
| `postgres-patterns` | READ | migration DDL types, `$1` params, JSONB codec, partial indexes |
| `redis-patterns` | READ | FSM-adjacent state; fakeredis testing; no new raw-Redis keys introduced |
| `async-python-patterns` | READ | supervised f&f (strong-ref set + done-callback) for voice; lock semantics for `run_exclusive` |
| `python-layered-architecture` | READ | new `libs/flows/observer_proposals.py` placement; Protocol seams across `libs/doctor_link` |
| `python-design-patterns` | READ | StrEnum+dict dispatch for kinds; no speculative abstraction |
| `mock-telegram-server` | READ | handler-integration tests (MockTelegramBot, ChatState vs Tracker) |
| `dev-ai-brain` | READ | brain task wording, baseline snapshot, interface-token pins |
| `dev-hand-off` | READ | end-of-stage hand-off update |
| `dry` (+ `cards-libs.md`, `cards-lab.md`) | READ | catalog check below; naming glossary applied to new symbols |
| `superpowers:writing-plans` | READ | task structure + no-placeholders discipline (save path overridden by dev-plan) |
| `fastapi-patterns` | SKIP | proof: design §3 file table names zero `api/` routes; no FastAPI change in scope |
| `python-performance` | SKIP | proof: no hot path added — the conductor already paces turns; folds stay O(events) like their siblings |
| `docker-patterns` / `docker-networking-images` | SKIP | proof: no deployment/compose change in scope (big-bang, not deployed) |
| `test-quality` | SKIP at Plan | its "when NOT" excludes thin handlers/repos; the phase's judgment logic is brain-side, gated by the probe suite (Task 16), not property tests; Post-work may still run it |
| `context7` | USED | google-genai audio surface verified (ledger below) |

### External-API verification ledger (dev-plan §3)

- **google-genai 2.10.0 (installed; Vertex client already APP-provided by `VisionProvider`)**
  - [x] constructor/client — existing `Client` reused; no new config knobs. Proof: `libs/vision/gemini_reader.py:88-96` + `libs/providers/vision.py`.
  - [x] call — `types.Part.from_bytes(*, data: bytes, mime_type: str)` (keyword-only) +
    `client.aio.models.generate_content(model=..., contents=[...], config=...)`. Proof:
    `inspect.signature` probe on the installed package (this session) printed
    `(*, data: bytes, mime_type: str, media_resolution=None)`; context7
    `/cnemri/google-genai-skills` multimodal doc confirms bytes-part audio input.
  - [x] consumer-shape probe — `others/harvest/gemini_voice.py:62` transcribed 8 REAL voice
    files with `types.Part.from_bytes(data=path.read_bytes(), mime_type=mime)` on this same
    Vertex account (2026-07-11, $0.037 — REPORT §9). The new `transcribe_audio` copies that
    exact shape.
  - [x] errors — `google.genai.errors.APIError` after native retries
    (`HttpRetryOptions` on the client), same as `gemini_reader.py:138-150`; blocked
    responses via `candidates[0].finish_reason` (`_is_blocked` precedent).
  - [x] native retry — the client retries 408/429/5xx itself; do NOT wrap in stamina
    (`gemini_reader.py:139` comment is the precedent).
  - [x] limits — inline bytes ≤20 MB (voice notes are ~10-100 KB OGG/OPUS — far under);
    response is plain text (no structured-output schema needed for a transcript).
- **aiogram 3.29.1 (installed)**
  - [x] `Bot.download(file, destination=None) -> BinaryIO | None` — probed via
    `inspect.signature` this session; `bot.get_file` + `bot.download` precedent:
    `apps/lab/services/lab_intake_service.py:795-808`.
  - [x] `ReplyParameters` import OK (probed); `GroupSender.send_message(...,
    reply_parameters=...)` already exists (`libs/telegram/group_sender.py:123-144`);
    `send_media_group` exists (`:213-232`, documents-only contract).
  - [x] errors/retry — `TelegramRetryAfter` absorbed by `GroupSender`;
    Bad/NotFound/Forbidden re-raise to the caller (its module docstring). DM sends use
    plain `bot.*` (DMs are not the 20/min group budget).
- **asyncpg** — no new surface: `$1` params, JSONB codec auto-registered
  (`libs/providers/infra.py::_init_connection`); repo mirrors `libs/llm/capture/repo.py`.
- No other named external dep. Nothing deferred as unverifiable-at-Plan.

### Reuse-catalog ledger (dev-plan §3)

catalog checked: cards read `cards-libs.md`, `cards-lab.md` + `docs/system/dry-registry.md`
+ `docs/system/dry-symbols/{libs,doctor,lab}.md` (grep-verified during the deletion sweep);
nearest components: `libs.flows.topic_turns` (extended: `run_exclusive`),
`libs.flows.brain_dialog` (extended: observer flag + `on_reply_posted`),
`libs.llm.capture.repo` (PATTERN for the new `observer_proposals` repo — raises, no catches),
`libs.telegram.group_sender` (all proposal posts/edits/stamps ride it),
`libs.core.uzbek_latin` (lab-facing halves), `libs.telegram.direct_address` (unchanged),
`apps.lab.features.board.card_ops` (NOT reused — proposal messages are dialog text, not
checklist cards; parse-mode boundary drift-lock keeps them apart). Why not reused for the
fate store: no catalog neighbour holds proposal-fate persistence — new module
`libs/flows/observer_proposals.py` (PLACE rule 2: shared by `apps/doctor` + `apps/lab` from
birth). Reuse-probe: the DESIGN's probe report (design "New components/concepts",
runs of 2026-07-16) covers every new concept this plan builds; the plan introduces NO
component concept beyond the design's list, so no re-run is required. New public symbols
follow the glossary shapes: `resolve_decision_actor` (guard/validate),
`build_observer_state_lines` / `build_reply_fate_hook` (build a surface),
`brain_version_at_boot` (map value→value).

## Norms & Safeguards

- **Invariants that must never break:** peek-then-commit durability (no human line lost);
  D5 double lock (press gate + B1 cited author); the event is the commit point — brain words
  are never the truth; append-only `candidate_events` (additive payload keys only,
  `database.md` §20); `TopicLine` schema evolution = add-with-default only; strip-on-success
  (a failed relay keeps its buttons); insert-before-post for fate rows (G4).
- **DO NOT touch:** `libs/flows/preconfirm.py` + `tests/libs/flows/test_preconfirm.py` —
  their `confirm_stale` is a DIFFERENT, manager-side component that stays; the lab board's
  operational buttons (`LabCardAction.*`); the manager potential-pipeline form-flows/cards UX;
  `CaseRound.chosen_kind` FIELD (persisted snapshots carry it — writers die, the field stays).
- **Naming:** new events snake_case (`observer_proposal_raised` family, design §4.16);
  new enums are StrEnum with English values; absence is `| None`, never a sentinel string.
- **Errors:** narrow catches only; every prod-reachable failure path emits
  `logger.error`/`.exception` (error-topic forwarding); a human-facing dead-end gets a
  bilingual fallback; `raise X from e` always.
- **Tests:** mirror source dirs; `MockTelegramBot` for handler tests; AsyncMock at service
  boundaries; parametrize edge cases; every new templates file gets a UZ-branch test via
  `_lang_var.set("uz")`.
- **New fire-and-forget render modules** (if any get added) MUST join
  `tests/mock_server/client.py::_drain_all_renders` — Task 10 checks this explicitly.

## Clarify log (every ambiguity → resolution; NOTHING left open)

1. **§4.10 per-item seen mechanics (the design's ONE delegated choice)** → additive payload
   key on `PARTNER_MESSAGES_SEEN`: `seen_event_ids: list[int]` (the item's event ids), used
   when the item is NOT the oldest unread; when it IS the oldest unread the writer emits the
   classic watermark `up_to_event_id` = the item's max event id (so the watermark advances
   and rows stay small). Folds subtract BOTH: unseen = rows with `id > watermark` AND
   `id NOT IN union(seen_event_ids)`. Additive per `database.md` §20 — legacy rows and the
   lab brain's `mark_messages_seen` watermark writer keep working unchanged. The LAB per-item
   retrofit (§4.9-5) uses the same key.
2. **Manager↔doctor Q/A pairing** → events only, no cross-store join: the answering
   delivery writes `DOCTOR_MESSAGE` with additive `answers_topic_message_id` = the answered
   question's `topic_message_id`. "Open questions" fold: a `DOCTOR_MESSAGE` is open while no
   later `DOCTOR_MESSAGE` carries `answers_topic_message_id == its topic_message_id`.
3. **`propose_relay` answer anchor** → one optional arg `answers_ref: str` matching
   `^[pm]\d+$`: `p<proposal_row_id>` (answering an outgoing relay awaiting reply — lab side)
   / `m<candidate_event_id>` (answering an incoming manager question — doctor side). STATE
   `open questions:` entries carry the same token, so the brain copies it verbatim. This is
   the Plan-level concretisation of design §4.3's "answer_to_open_question + row id".
4. **Inbox reply anchor into the producer dialog** → additive code-supplied field
   `ToolContext.reply_to_message_id: int | None = None` (same never-a-model-arg contract as
   `file_id`/`case_id`; ToolContext gained `case_id` at f5 — additive fields are the
   sanctioned evolution). The inbox reply button stashes the anchor + proposal row id in the
   manager's FSM; the producer dialog copies them into the ToolContext at the seam.
5. **`deliver_to_doctor` boundary crossing** → extend the `DoctorDispatcher` protocol
   (`libs/doctor_link`) with `deliver_manager_message(*, contact_id, duty, text_ru,
   sender_name, file: tuple[str, str] | None) -> int` (returns posted topic message id),
   implemented by `BoardDoctorDispatcher` (`apps/doctor/adapters/doctor_link.py`) — the
   exact seam `dispatch_case` already crosses. Refusal when no case for that duty raises
   `DoctorNotConfiguredError`-style lookup error caught by the tool.
6. **Rights gating scope on ✅** → ONLY decision kinds (`verdict`/`repeat_entry`/
   `program_switch`) are matrix-gated. `relay_out` and `clarify` confirms are pressable by
   any `TopicGroupGuard`-admitted member (design §4.5 is titled "Decision ✅ path"; a relay
   preview is the doctor's own outbound text, not a medical decision).
7. **`brain_version`** → computed ONCE at provider boot:
   `git -C <repo> log -1 --format=%h -- ai/` via `asyncio.to_thread(subprocess.run, ...)`
   equivalent at APP scope (sync at boot is fine); any failure (no git in prod container) →
   literal `"unknown"` (design §4.8).
8. **`on_reply_posted` failure semantics** → the CALLBACK OWNS its errors: the runner-side
   implementation wraps its body in try/except, logs `observer_fate_write_failed` at ERROR
   and returns — a fate-write failure never un-posts the reply (G4 human-first).
9. **Sent-stamp edit mechanics** → the fate row's payload stores the posted proposal BODY;
   the stamp edit recomposes `body + "\n\n" + ObserverTemplates.proposal_sent_stamp(name)`
   via `GroupSender.edit_message_text(..., reply_markup=None)` (edit failure → WARNING only,
   G9 — the DB row is the truth).
10. **Task count** → exactly 16 (= the cap); the f7/f7a re-slice seam is NOT triggered.
11. **Album batching (edge 7)** → no code change needed: media-group items arrive within
    milliseconds and the 3 s debounce lands them in one batch by construction — pinned by a
    unit test in Task 11 (two `submit`s 50 ms apart → ONE runner call).
12. **Voice line ordering** → accepted (~1% of traffic): a transcript enqueues when ready,
    possibly after a later text line; documented in the spec at Task 15, never "fixed" with
    blocking calls.
13. **Edited/deleted human messages after the brain read them** → accepted behaviour
    (owner edge ruling 9): capture is append-only; a human corrects with words. Documented
    in the spec at Task 15; no code.
14. **Decision-fate `edit_diff`** → computed at commit time as
    `{"first": <first proposal payload of the superseded chain>, "final": <committed
    payload>}` when they differ; fate becomes `edited_confirmed`. Chain walk =
    follow `superseded_by` backwards to the chain head (repo query).
15. **Lab STATE lines** → the lab runner composes its prompt inline (`runner.py::
    _compose_prompt`); the observer STATE lines are appended to the `place` head block on
    the FIRST turn only (same staleness contract as the doctor's STATE — K-6).

## Task graph (dependency order)

| # | Task | Depends on | [P]? |
|---|---|---|---|
| 1 | `observer_proposals` substrate: migration + module + provider + sweeps | — | — |
| 2 | Engine + conductor seams: `observer` flag, edit+cancel variant, `on_reply_posted`, `run_exclusive`, G5 drift-lock | — | [P] with 1 |
| 3 | Decision-rights matrix: `decision_rights.py` + `verdict_rights` slice | — | [P] with 1,2 |
| 4 | Press-flow rewrite + T15 machinery deletion (both surfaces) + baseline brain snapshot | 1,2,3 | — |
| 5 | Verdict-kind buttons dead-code sweep (board) + STATE chosen-kind line | 4 | — |
| 6 | `propose_relay` + `read_case_file` MCP tools | 1 | — |
| 7 | `record_decision` tool + new events + kind-dependent invariants | 3,6 | — |
| 8 | Relay ✅ execution: doctor→manager DM + doctor→lab topic + events + stamps | 1,4,6 | — |
| 9 | Relay manager→doctor: `deliver_to_doctor` + dispatcher method + normalizer routing + open-questions STATE | 8 | — |
| 10 | Manager inbox: badges + items + per-item seen + reply + lab retrofit | 8,9 | — |
| 11 | Voice transcription + captioned media as topic lines | 2 | [P] after 4 |
| 12 | Lab under the same comb (observer semantics on the lab dialog) | 1,2,4 | — |
| 13 | Brains rewrite: doctor CLAUDE.md + `1-verdict.md`→`1-observer.md` + lab edit + contract pins | 4,5,6,7,9 | — |
| 14 | Carried bugs #1 (verdict_event_id plan stamp + 5 refactors) + #3 (`doctor2_rejected` gate cause) | — | [P] anytime |
| 15 | Knowledge-sync: system specs + manager skills + logging-events registries | 1–14 | — |
| 16 | REAL-DIALOG test — the 10-probe suite (LAST, red→green) | 1–15 | — |

RED-fixture proofs already run at Plan time (dev-plan §6 RED-FIXTURES): bug #3 probe printed
`flight_cause = doctor2_pending` on a d2-rejected pure-donor gate (so the `doctor2_rejected`
expectation is red today); `PlanStep.__dataclass_fields__` has no `verdict_event_id` (bug #1
fixture red); `BrainTurnDeps.observer` / `TopicTurnConductor.run_exclusive` /
`libs/flows/observer_proposals.py` do not exist (ImportError/AttributeError — trivially red).

---

### Task 1: `observer_proposals` substrate — migration + module + provider + sweeps

**Files:**
- Create: `db/migrations/conduit/007_observer_proposals.sql`
- Create: `libs/flows/observer_proposals.py`
- Create: `libs/providers/observer_proposals.py`
- Create: `libs/templates/observer.py` (EXECUTE AMENDMENT 2026-07-16: moved here from
  Task 6 — this task's `append_sent_stamp` composes its stamp line from
  `ObserverTemplates.proposal_sent_stamp`, so the template must exist by Task 1;
  verbatims from project memory `project-conveyor2-f7-observer-verbatims`; Task 6
  now only consumes it) + `tests/libs/templates/test_observer_templates.py`
  (UZ-branch test)
- Modify: `libs/providers/__init__.py` (append to the MANUAL `get_libs_providers()` list — DI §6)
- Modify: `scheduled_jobs.py::_run_doctor_topic_sweep_once` (:131) + `_run_lab_topic_sweep_once` (:96) — expire pending rows of swept topics
- Modify: `apps/doctor/services/dialog_service.py` + `apps/doctor/providers/dialog.py` — doctor STATE lines wiring
- Modify: `apps/doctor/features/dialog/runner.py:221` — `compose_batch` call passes `thread_id=key.thread_id` (Step 7 signature change)
- Modify: `tests/libs/test_migrate_fresh_db.py:77` — `applied == 42` → `applied == 43` (+ comment: `22 call_bot + 3 potential + 8 lab + 7 conduit + 3 doctor`)
- Test: `tests/libs/flows/test_observer_proposals.py` (repo — real per-worker DB, `testing.md` §1/§11), `tests/libs/providers/test_observer_proposals_provider.py`

**Interfaces (produced — later tasks consume EXACTLY these):**
```python
class ObserverProposalKind(StrEnum):
    RELAY_OUT = "relay_out"; VERDICT = "verdict"; REPEAT_ENTRY = "repeat_entry"
    PROGRAM_SWITCH = "program_switch"; CLARIFY = "clarify"

class ProposalConfidence(StrEnum):
    CONFIDENT = "confident"; UNSURE = "unsure"

class ProposalFate(StrEnum):
    CONFIRMED = "confirmed"; EDITED_CONFIRMED = "edited_confirmed"
    CANCELLED = "cancelled"; SUPERSEDED = "superseded"; EXPIRED = "expired"

@dataclass(frozen=True, slots=True)
class ProposalRow:  # from asyncpg record; jsonb fields already decoded (codec)
    id: int; contact_id: int | None; surface: str; chat_id: int
    thread_id: int | None; kind: ObserverProposalKind
    confidence: ProposalConfidence; summary: str; payload: dict[str, Any]
    trigger_span: dict[str, Any]; brain_version: str; model: str
    proposal_msg_id: int | None; fate: ProposalFate | None
    fate_at: datetime | None; fate_actor_id: int | None
    fate_actor_role: str | None; edit_diff: dict[str, Any] | None
    superseded_by: int | None; wrong_role_presses: int
    effect_event_id: int | None; relay: dict[str, Any] | None
    created_at: datetime

class ObserverProposalsRepo:  # __slots__; raises on failure (capture.repo pattern)
    def __init__(self, pool: asyncpg.Pool, *, brain_version: str) -> None: ...
    async def insert_raise(self, *, contact_id, surface, chat_id, thread_id,
        kind, confidence, summary, payload, trigger_span, model) -> int: ...
    async def set_msg_id(self, pid: int, msg_id: int) -> None: ...
    async def set_fate(self, pid: int, fate: ProposalFate, *,
        actor_id: int | None = None, actor_role: str | None = None,
        edit_diff: dict[str, Any] | None = None,
        effect_event_id: int | None = None) -> None: ...   # fate IS NULL guard
    async def mark_superseded(self, old_id: int, new_id: int) -> None: ...
    async def record_relay_sent(self, pid: int, relay: dict[str, Any]) -> None: ...
    async def record_relay_answered(self, pid: int, answer_msg_id: int) -> None: ...
    async def bump_wrong_role(self, pid: int) -> None: ...
    async def get(self, pid: int) -> ProposalRow | None: ...
    async def latest_pending(self, chat_id: int, thread_id: int | None
        ) -> ProposalRow | None: ...
    async def pending_of_kind(self, chat_id: int, thread_id: int | None,
        kind: ObserverProposalKind) -> ProposalRow | None: ...
    async def pending_for_topic(self, chat_id: int, thread_id: int | None
        ) -> list[ProposalRow]: ...
    async def open_relays(self, chat_id: int, thread_id: int | None
        ) -> list[ProposalRow]: ...   # fate=confirmed AND relay->>'answered_at' IS NULL
    async def recent_confirmed_relays(self, chat_id: int, thread_id: int | None,
        *, limit: int = 5) -> list[ProposalRow]: ...
    async def chain_first_payload(self, pid: int) -> dict[str, Any]: ...
    async def expire_pending_for_topic(self, chat_id: int, thread_id: int | None
        ) -> int: ...

def build_observer_state_lines(*, pending: Sequence[ProposalRow],
    open_relays: Sequence[ProposalRow], recent: Sequence[ProposalRow],
    incoming_open: Sequence[str] = ()) -> list[str]: ...
    # emits up to three English-labelled lines: "pending proposal: ...",
    # "open questions: [p<id>] ... | [m<eid>] ..." (incoming_open entries come
    # pre-tokenized), "recent relays: ..." — empty inputs emit no line.

async def append_sent_stamp(sender: GroupSender, *, chat_id: int,
    message_id: int, body: str, recipient_name: str) -> None: ...
    # edit_message_text(body + "\n\n" + ObserverTemplates.proposal_sent_stamp(
    # recipient_name), reply_markup=None); Telegram errors → logger.warning
    # "observer_sent_stamp_edit_failed" (G9) — never raises.

def brain_version_at_boot(repo_root: Path) -> str: ...  # git sha of ai/, else "unknown"
```

- [ ] **Step 1: write the migration** — copy the design §4.8 DDL verbatim into
  `db/migrations/conduit/007_observer_proposals.sql` (table `call_bot.observer_proposals`;
  self-FK `superseded_by`; NO FK on `contact_id` — llm_usage precedent). Indexes:
  `(contact_id, created_at DESC)` · `(fate)` · `(kind, fate)` · `(brain_version)` +
  partial `(chat_id, thread_id) WHERE fate IS NULL` (the hot `latest_pending` path).
- [ ] **Step 2: failing tests** — `tests/libs/flows/test_observer_proposals.py`:

```python
async def test_insert_raise_then_set_fate_roundtrip(test_pool) -> None:
    repo = ObserverProposalsRepo(test_pool, brain_version="abc1234")
    pid = await repo.insert_raise(
        contact_id=None, surface="doctor_1st", chat_id=-100, thread_id=7,
        kind=ObserverProposalKind.RELAY_OUT,
        confidence=ProposalConfidence.CONFIDENT, summary="relay to manager",
        payload={"text": "hi"}, trigger_span={"from": 1, "to": 3},
        model="sonnet-5",
    )
    await repo.set_msg_id(pid, 555)
    row = await repo.get(pid)
    assert row is not None and row.fate is None and row.proposal_msg_id == 555
    await repo.set_fate(pid, ProposalFate.CONFIRMED, actor_id=9, actor_role="doctor")
    await repo.set_fate(pid, ProposalFate.CANCELLED)  # second write must NO-OP
    row2 = await repo.get(pid)
    assert row2.fate is ProposalFate.CONFIRMED  # first terminal fate wins
```

  Plus (same file, one concept each): `test_mark_superseded_sets_fate_and_pointer`;
  `test_pending_of_kind_ignores_fated_rows`; `test_open_relays_requires_null_answered_at`
  (insert relay row → set_fate confirmed → `record_relay_sent` → in list; after
  `record_relay_answered` → not in list); `test_expire_pending_marks_only_this_topic`;
  `test_bump_wrong_role_increments`; `test_chain_first_payload_walks_to_head`;
  `test_build_observer_state_lines_shapes` (pure — pending/open/recent/empty variants,
  `[p<id>]` tokens present); `test_brain_version_at_boot_falls_back_to_unknown`
  (tmp_path without git → `"unknown"`); `test_append_sent_stamp_appends_line_and_
  strips_keyboard` (GroupSender stub sees `body + "\n\n" + stamp`, `reply_markup=None`)
  + `test_append_sent_stamp_tolerates_edit_failure` (stub raises TelegramBadRequest →
  no raise, `observer_sent_stamp_edit_failed` logged — G9). (EXECUTE AMENDMENT
  2026-07-16: these two + the template UZ test move here with the template file.)
- [ ] **Step 3: RED run** — `pytest tests/libs/flows/test_observer_proposals.py -n 0` →
  ImportError (module absent).
- [ ] **Step 4: implement** `libs/flows/observer_proposals.py` per the Interfaces block.
  All SQL `$1`-parameterized; `set_fate` uses `... SET fate=$2, fate_at=now(), ... WHERE
  id=$1 AND fate IS NULL`; `record_relay_answered` merges
  `relay = relay || jsonb_build_object('answered_at', now()::text, 'answer_msg_id', $2)`.
  Module imports libs only (drift-locked pattern of `libs/flows/brain_dialog.py`).
- [ ] **Step 5: provider** — `libs/providers/observer_proposals.py`:
  `ObserverProposalsProvider(Provider)` APP scope, `@provide` yields
  `ObserverProposalsRepo(pool, brain_version=brain_version_at_boot(REPO_ROOT))`; append to
  `get_libs_providers()` (comment: manual per DI §6). Provider test asserts container
  resolution (pattern: `tests/libs/providers/test_dialog_capture_provider.py`).
- [ ] **Step 6: sweeps expire** — in `_run_doctor_topic_sweep_once.on_deleted` and
  `_run_lab_topic_sweep_once.on_deleted` call
  `await proposals.expire_pending_for_topic(item.group_id, item.thread_id)` and log
  `observer_proposal_expired` (INFO, count + topic) when count > 0. Test: unit with a fake
  source + AsyncMock repo asserting the call (mirror the existing sweep tests under
  `tests/` — locate via `grep -rn "doctor_topic_sweep" tests/`).
- [ ] **Step 7: doctor STATE lines wiring** — `DoctorDialogService.__init__` gains
  `proposals: ObserverProposalsRepo`; `_first_turn_prompt` fetches
  `pending_for_topic`/`open_relays`/`recent_confirmed_relays` for the topic (the group id
  is `topic.cfg.tg_group_id`, the thread is the case thread — pass `thread_id` into
  `_first_turn_prompt` from `compose_batch`'s caller chain; extend `compose_batch(...,
  thread_id: int | None)` — its two callers are `runner.py:221` and tests) and appends
  `build_observer_state_lines(...)` to the STATE block. `apps/doctor/providers/dialog.py`
  supplies the repo. The `incoming_open` entries arrive in Task 9 (empty tuple until then).
  Test: extend `tests/apps/doctor/services/` dialog-service test with a stub repo asserting
  the three lines land in the prompt.
- [ ] **Step 8: migration count** — bump `tests/libs/test_migrate_fresh_db.py:77` to 43.
- [ ] **Step 9: dry card (same-commit rule)** — add the `libs.flows.observer_proposals`
  card to `.claude/skills/dry/cards-libs.md` (+ its `## Contents` line): Use-when (proposal
  fate persistence + observer STATE lines), extension points (repo methods, the fate hook),
  NOT-for (`libs.llm.capture.*` — conversations, not proposals), example (`insert_raise`),
  `Card scope` stamp with this commit's sha added post-commit or restamped next touch. The
  dry gate may auto-stage regen artifacts — UNSTAGE `tooling/dry/probe/kpi.json` before
  committing (it is dirty from a parallel session).
- [ ] **Step 10: GREEN + full suite** — `pytest tests/` → all pass.
- [ ] **Step 11: commit** — `git add db/migrations/conduit/007_observer_proposals.sql
  libs/flows/observer_proposals.py libs/providers/observer_proposals.py
  libs/providers/__init__.py scheduled_jobs.py apps/doctor/services/dialog_service.py
  apps/doctor/providers/dialog.py apps/doctor/features/dialog/runner.py
  tests/libs/test_migrate_fresh_db.py tests/libs/flows/test_observer_proposals.py
  tests/libs/providers/test_observer_proposals_provider.py
  .claude/skills/dry/cards-libs.md <touched doctor service tests>`
  → `git show --stat` (no stray files).

**DoD:** fresh DB applies 43 migrations; repo round-trips every fate transition with the
first-terminal-wins guard; doctor first-turn STATE carries the three observer lines when rows
exist and none when empty. **Risk/rollback:** additive-only migration + new module — revert
= drop the commit; no existing behaviour path consumes the rows yet.

### Task 2: engine + conductor seams — `observer` flag, edit+cancel keyboard, `on_reply_posted`, `run_exclusive`

**Files:**
- Modify: `libs/flows/brain_dialog.py` (`BrainTurnDeps` :206-217, `_turn_task_body` :514-643, new `_edit_cancel_keyboard`)
- Modify: `libs/flows/topic_turns.py` (new `run_exclusive` next to `submit_exclusive` :283)
- Test: `tests/libs/flows/test_brain_dialog_observer.py` (new), `tests/libs/flows/test_topic_turns.py` (add `run_exclusive` cases), `tests/libs/flows/test_brain_dialog_keyboard_drift.py` (new — G5)

**Interfaces (produced):**
```python
@dataclass(frozen=True, slots=True)
class ReplyPosted:
    body: str
    is_confirm: bool
    facts_raw: str | None
    msg_ids: tuple[int, ...]

type OnReplyPosted = Callable[[ReplyPosted], Awaitable[None]]

# BrainTurnDeps gains (defaults keep every DM surface byte-identical):
observer: bool = False
on_reply_posted: OnReplyPosted | None = None

# TopicTurnConductor gains:
def run_exclusive(self, key: TopicKey,
    coro_factory: Callable[[], Awaitable[None]]) -> None:
    """Spawn a supervised task that AWAITS the topic lock (unlike
    submit_exclusive's try-acquire), then runs coro_factory under it."""
```

- [ ] **Step 1: failing tests.** `test_brain_dialog_observer.py` (pattern the existing
  `tests/libs/flows/test_brain_dialog_topic_turn.py` fixtures — stub `run_once` to return a
  canned reply):
  `test_observer_non_confirm_reply_gets_edit_and_cancel_keyboard` (deps.observer=True, plain
  body reply → keyboard rows == `[[edit], [cancel]]` layout: assert two buttons with
  `FlowStepAction.EDIT` and `.CANCEL` callback data, NO confirm button);
  `test_observer_confirm_reply_keeps_confirm_keyboard`;
  `test_on_reply_posted_called_with_body_confirm_flag_facts_and_ids` (stub callback records
  the `ReplyPosted`; reply carries a `[[FACTS: {"kind": "verdict"}]]` line + `[[CONFIRM]]`
  → callback sees `is_confirm=True`, `facts_raw='{"kind": "verdict"}'`, non-empty ids);
  `test_on_reply_posted_not_called_on_silent_pass`;
  `test_dm_default_keyboard_unchanged` (observer omitted → cancel-only, byte-compare to
  `_cancel_keyboard()`). G5 drift-lock in `test_brain_dialog_keyboard_drift.py`: construct
  `BrainTurnDeps` WITHOUT `observer` → field default is False (source-grep the producer DM
  adapter `apps/potential/.../producer_dialog.py` + lab/doctor `_deps` constructors: none may
  pass `observer=True` except the two group runners — regex over the three files).
  `test_topic_turns.py` additions: `test_run_exclusive_waits_for_inflight_turn_then_runs`
  (start a slow runner batch, call `run_exclusive` → factory runs strictly AFTER the batch
  releases the lock), `test_run_exclusive_failure_is_supervised` (raising factory → the
  `topic_turns_task_failed` supervisor catches; assert via `capture_logs`).
- [ ] **Step 2: RED run** — `pytest tests/libs/flows/test_brain_dialog_observer.py
  tests/libs/flows/test_topic_turns.py -n 0` → AttributeError (`observer` unexpected kwarg /
  no `run_exclusive`).
- [ ] **Step 3: implement.** In `brain_dialog.py`: add the two fields + `ReplyPosted` +
  `_edit_cancel_keyboard() -> InlineKeyboardMarkup` (`[[_edit_btn()], [_cancel_btn()]]`);
  in `_turn_task_body` change the keyboard pick to
  `_confirm_keyboard() if is_confirm else (_edit_cancel_keyboard() if deps.observer else
  _cancel_keyboard())`; after `append_dialog_msgs(...)` and BEFORE the state reset, when
  `deps.on_reply_posted is not None` → `await deps.on_reply_posted(ReplyPosted(body=body,
  is_confirm=is_confirm, facts_raw=facts, msg_ids=tuple(msg_ids)))` (callback owns its
  errors — Clarify 8; the engine does NOT wrap it). In `topic_turns.py`: add
  `run_exclusive` exactly as the Interfaces block (an inner `async def _run` acquiring
  `rt.lock`, spawned via `self._spawn(_run(), key)`).
- [ ] **Step 4: GREEN + full suite.** `pytest tests/` → pass (DM surfaces untouched by
  defaults).
- [ ] **Step 5: commit** — pathspec the four files + new tests; `git show --stat`.

**DoD:** observer group replies carry edit+cancel; DM keyboards byte-identical (drift-lock
green); `run_exclusive` serializes after an in-flight turn. **Risk/rollback:** additive
fields with inert defaults — revert the commit restores the old engine verbatim.

### Task 3: decision-rights matrix — `decision_rights.py` + the `verdict_rights` slice

**Files:**
- Create: `apps/doctor/services/decision_rights.py`
- Modify: `apps/doctor/services/verdict_rights.py` (drop `repeat_flag`; delegate)
- Modify: `apps/doctor/mcp_tools.py` (`_rights` :205-231 — delete `_REPEAT_FLAG` :47, pass duty)
- Modify: `apps/doctor/services/dialog_service.py::verdict_actor_for` (:92-105 — drop `repeat_flag=False`; pass the duty from `self._routing_duty(topic.case)` — the method at :148-156; use its `.value`, defaulting to `"surrogate_verdict"` on None exactly like `_first_turn_prompt` :179 does)
- Modify: `apps/doctor/features/board/handlers.py::_verdict_ctx` (:273-280 — drop `repeat_flag=False`, pass `duty=row.duty.value` from the row it already resolved; NOTE: this call site is DELETED entirely in Task 5 — here only keep it compiling)
- Test: `tests/apps/doctor/services/test_decision_rights.py` (new), `tests/apps/doctor/services/test_verdict_rights.py` (re-point: `repeat_flag` cases die)

**Interfaces (produced):**
```python
class DecisionKind(StrEnum):
    VERDICT = "verdict"; REPEAT_ENTRY = "repeat_entry"; PROGRAM_SWITCH = "program_switch"

async def resolve_decision_actor(registry: DoctorRegistry,
    repo: DoctorRegistryRepository, *, kind: DecisionKind, duty: DoctorLinkDuty,
    tg_group_id: int, group_db_id: int, telegram_id: int) -> VerdictActor | None:
    """Owner matrix (2026-07-16). Group 1 (duty='surrogate_verdict'):
    chief_doctor Y/Y/Y · doctor Y/Y/Y · nurse N/Y/N. Group 2
    (duty='donor_verdict'): the duty doctor only, for all three kinds —
    chief/nurse resolve to None. Returns the same VerdictActor sum type."""

# verdict_rights.resolve_verdict_actor becomes the kind=verdict slice:
async def resolve_verdict_actor(registry, repo, *, duty: DoctorLinkDuty,
    tg_group_id: int, group_db_id: int, telegram_id: int) -> VerdictActor | None
    # == resolve_decision_actor(kind=DecisionKind.VERDICT, ...)
```

- [ ] **Step 1: failing tests** — `test_decision_rights.py`, parametrized over the full
  matrix (12 combinations: 2 duties × 3 roles × 3 kinds collapsed by expectations —
  the nurse row is the interesting one):

```python
@pytest.mark.parametrize(("kind", "expected"), [
    (DecisionKind.VERDICT, None),
    (DecisionKind.REPEAT_ENTRY, NurseActor),
    (DecisionKind.PROGRAM_SWITCH, None),
])
async def test_group1_nurse_matrix(kind, expected, registry, repo_with_nurse):
    actor = await resolve_decision_actor(
        registry, repo_with_nurse, kind=kind, duty="surrogate_verdict",
        tg_group_id=G1, group_db_id=1, telegram_id=NURSE_TG,
    )
    assert (actor is None) if expected is None else isinstance(actor, expected)
```

  plus `test_group2_only_the_duty_doctor_decides` (chief + nurse → None for every kind;
  doctor → `DoctorActor` for every kind), `test_group1_chief_all_three`,
  `test_stranger_is_none`, and in `test_verdict_rights.py` re-point: delete the
  `repeat_flag=True` nurse case, assert the new signature (nurse → None for VERDICT).
  Fixtures: reuse this file's existing registry/repo fakes.
- [ ] **Step 2: RED run** → ImportError (`decision_rights` absent).
- [ ] **Step 3: implement** per the docstring: registry `duty_row_for` first — a
  `VERDICT_OVERRIDE` holder is `ChiefDoctorActor` ONLY in group 1 (duty ==
  `"surrogate_verdict"`), else None; a duty-doctor row is `DoctorActor` (all kinds, both
  groups); the nurses-table lookup runs ONLY for `kind is REPEAT_ENTRY and duty ==
  "surrogate_verdict"`. `resolve_verdict_actor` delegates; delete `_REPEAT_FLAG` and the
  `repeat_flag` parameter everywhere (grep-verified sites are exactly the five Modify files
  + the two test files).
- [ ] **Step 4: GREEN + full suite; commit** (pathspec).

**DoD:** matrix parametrization green; `grep -rn "repeat_flag\|_REPEAT_FLAG" apps libs` → 0
hits. **Risk/rollback:** pure resolver + signature change with all call sites in the same
commit; revert restores f5 behaviour.

### Task 4: press-flow rewrite + T15 machinery deletion (both surfaces) — commit-what-is-on-screen

**Files:**
- Modify: `apps/doctor/features/dialog/handlers.py` (`_run_doctor_confirm` :201-370, `on_doctor_edit` :159-167, `on_doctor_cancel` :169-196)
- Modify: `apps/doctor/features/dialog/runner.py` (drop-guard :204-219 dies; `_deps` gains `observer=True` + `on_reply_posted`)
- Modify: `apps/lab/features/dialog/handlers.py` (`on_lab_confirm` :129-215, `on_lab_edit` :217-225, `on_lab_cancel` fate, `_commit_lab_verdict` fate + stamp — the lab-specific proposal RESHAPE is Task 12; here ONLY the T15/toast surgery + fate plumbing shared with the doctor)
- Modify: `apps/lab/features/dialog/runner.py` (`_deps` gains `observer=True` + `on_reply_posted`)
- Modify: `libs/flows/topic_turns.py` (DELETE `SYNTHETIC_CONFIRM_PRESS` :54-58, `try_begin_exclusive` :274-281, `submit_exclusive` :283-298)
- Modify: `apps/doctor/features/dialog/templates.py` (DELETE `edit_hint` + `confirm_stale` — the whole class empties: delete the file if nothing remains, plus its import sites)
- Modify: `apps/lab/features/dialog/templates.py` (DELETE `edit_hint` + `confirm_stale`; KEEP `commit_failed`)
- Modify: `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md` (:105-107 — delete the synthetic-press paragraph ONLY; the full rewrite is Task 13)
- Modify: `ai/surfaces/lab-operator/CLAUDE.md` (:24-28 — delete the synthetic-press sentence ONLY)
- Modify: `docs/system/libs/flows/topic-turns.md` (delete the `SYNTHETIC_CONFIRM_PRESS` row + `try_begin_exclusive`/`submit_exclusive` bullets; add `run_exclusive`)
- Modify: `docs/system/dry-symbols/libs.md` + `docs/system/dry-symbols/{doctor,lab}.md` (regen or hand-edit the deleted symbols per the dry mechanism)
- Test re-points (every reference site — grep-enumerated at Plan):
  `tests/libs/flows/test_topic_turns.py` (:251-316 exclusive cases → `run_exclusive`),
  `tests/apps/doctor/features/dialog/test_confirm_commit.py` (:34, :295 synthetic asserts die; new fate/stale-row asserts),
  `tests/apps/doctor/features/dialog/test_runner.py` (:34, :238-253 drop-guard cases die),
  `tests/apps/lab/features/dialog/test_lab_dialog.py` (:29, :423 synthetic asserts die)

**Interfaces (consumed):** Task 1 repo + `ProposalFate`; Task 2 `run_exclusive` +
`observer`/`on_reply_posted`; Task 3 `resolve_decision_actor`.
**Interfaces (produced):** the runner-side callback both surfaces share the SHAPE of:

```python
def build_reply_fate_hook(*, proposals: ObserverProposalsRepo, state: FSMContext,
    surface: str, contact_id: int | None, chat_id: int, thread_id: int | None,
    model: str, trigger_span: dict[str, Any]) -> OnReplyPosted:
    """Runner-owned on_reply_posted impl (lives in libs/flows/observer_proposals.py —
    both runners import it): parse facts_raw kind → insert_raise (VERDICT/
    REPEAT_ENTRY/PROGRAM_SWITCH for confirms; CLARIFY unsure for plain raises) →
    set_msg_id(last id) → supersede the previous pending row of the same kind
    (mark_superseded + GroupSender-less keyboard strip is the HANDLER's job on
    press; here only the row) → stash pending_proposal_id in FSM. Wraps its own
    body in try/except → logger.error("observer_fate_write_failed") (Clarify 8;
    G4: the reply is already posted — human first)."""
```

- [ ] **Step 1 (FIRST — before ANY brain-file edit in this phase): baseline snapshot on the
  OLD brains** (`dev-ai-brain` path 2). Run the corpus probe INPUTs for probes 1-5 + 10 (the
  judgment probes, design §4.16) through the CURRENT doctor brain and the lab chatter probe
  through the CURRENT lab brain, offline on the LAB dev bot (drivers:
  `others/acceptance/` `prod.py`-family + `others/acceptance/toolkit/brain_fixture.py` for
  live topics; cost-capped via `toolkit/cost.py` before/after). Save transcripts to
  `others/acceptance/conveyor-2/observer/baseline/` (gitignored `others/`). Evidence line
  (file list + cost) goes into the hand-off at session end. No repo commit.
- [ ] **Step 2: failing tests** (doctor first). In `test_confirm_commit.py` add:
  `test_press_resolves_pending_row_and_runs_confirm_under_lock` (FSM
  `pending_proposal_id` → repo.get returns a VERDICT pending row → `run_exclusive` factory
  invoked; `confirm_turn` reached with `ToolContext.confirmed=True`);
  `test_press_on_missing_or_fated_row_strips_and_logs_stale` (repo.get → fated row →
  keyboard stripped, `observer_confirm_stale_row` logged, `confirm_turn` NOT called);
  `test_press_rights_gate_by_row_kind` (row kind=REPEAT_ENTRY + presser resolves None →
  `TopicGroupTemplates.no_access` toast + `bump_wrong_role` awaited + nothing runs);
  `test_relay_row_press_is_not_rights_gated` (kind=RELAY_OUT + presser=nurse → the relay
  executor IS invoked — Clarify 6);
  `test_cancel_writes_cancelled_fate` (on ◀ → `set_fate(pid, CANCELLED, actor_id=...)`);
  `test_decision_success_writes_confirmed_fate_and_edit_diff`
  (committed payload == chain-first payload → fate CONFIRMED; differing → EDITED_CONFIRMED
  with `edit_diff` first/final — Clarify 14);
  `test_edit_button_answers_silently` (✏️ → no toast text; `CallbackAnswerMiddleware`
  auto-answer — assert NO `cb.answer(text=...)` call).
  Mirror the lab additions in `test_lab_dialog.py` (stale-row instead of synthetic; ✏️
  silent; empty-body guard keeps its early return minus the toast — `handlers.py:162`).
- [ ] **Step 3: RED run** — targeted files, `-n 0`.
- [ ] **Step 4: implement the doctor press flow** (design §4.5 steps 1-6 exactly):
  1. resolve row: FSM `pending_proposal_id` → `repo.get`; fallback
     `latest_pending(chat, thread)`; missing/fated → strip pressed keyboard
     (suppress TelegramBadRequest), log `observer_confirm_stale_row` INFO, return.
  2. rights gate ONLY for decision kinds: map `ObserverProposalKind` →
     `DecisionKind` (VERDICT/REPEAT_ENTRY/PROGRAM_SWITCH); resolve via
     `dialog.decision_actor_for(topic, kind=..., telegram_id=presser)` (new thin
     service method wrapping `resolve_decision_actor` with the case's routed duty);
     refused → `TopicGroupTemplates.no_access()` toast + `bump_wrong_role(pid)` +
     `observer_confirm_refused_no_rights` INFO log + return.
  3. flash the stashed `[[TOAST:]]` (`_flash_toast` unchanged; fallback
     `FlowPrompts.brain_doing()`); strip-on-success — do NOT strip the keyboard here for
     relays (G7): move the keyboard-strip out of `_flash_toast` into the success paths
     (decisions: strip with the flash as today — the confirm_turn re-presents on failure;
     relays: strip only after the send succeeds — implement by giving `_flash_toast` a
     `strip: bool` parameter).
  4. `conductor.run_exclusive(key, _confirm_body)` — no queue-size pre-checks, no
     stale re-queue: a racing line simply waits for the lock and the observer supersedes
     later (locked rule 5).
  5. `_confirm_body` branches by row kind: DECISION kinds → today's `confirm_turn`
     shape (`outcome_ok` = tool signal; `_on_success` additionally `set_fate` per
     Clarify 14 + keyboard strip; decisions get NO sent-stamp — the pinned conclusion is
     the trace); RELAY_OUT → Task 8's executor (until Task 8 lands, raise
     `NotImplementedError` is FORBIDDEN — instead wire the executor seam as an injected
     callable defaulting to a logged no-op `observer_relay_executor_missing` ERROR; Task 8
     replaces it — the probe suite, not prod, is the only live caller before then).
  6. ◀ cancel handler: existing draft cleanup + `set_fate(pid, CANCELLED,
     actor_id=presser)` when a pending row exists.
  Delete: `_confirm_stale` closures (both surfaces), `try_begin_exclusive` +
  `submit_exclusive` + `SYNTHETIC_CONFIRM_PRESS` (topic_turns), the runner drop-guard
  (doctor `runner.py:204-219`), `edit_hint`/`confirm_stale` templates + their toasts
  (`on_doctor_edit`/`on_lab_edit` keep `force_ru()`/`force_uz()` + nothing else — the
  middleware auto-answers), the brain synthetic-press paragraphs, the spec rows.
  Wire `_deps` in BOTH runners: `observer=True`,
  `on_reply_posted=build_reply_fate_hook(...)` (doctor `trigger_span` =
  `{"from_message_id": lines[0].message_id, "to_message_id": lines[-1].message_id}`).
- [ ] **Step 5: GREEN, then repo-wide dead-symbol grep** —
  `grep -rn "SYNTHETIC_CONFIRM_PRESS\|try_begin_exclusive\|submit_exclusive\|confirm_stale\|edit_hint" apps libs tests ai docs/system` →
  hits ONLY in `libs/flows/preconfirm.py` + `tests/libs/flows/test_preconfirm.py` (the
  UNRELATED manager-side component — Norms) and `docs/development/` cycle docs.
- [ ] **Step 6: full suite; commit** (pathspec every file above).

**DoD:** a stale ✅ can no longer ghost-commit or re-queue synthetic lines; every press
outcome writes its fate row; the two brains no longer reference the dead token; grep proof
in Step 5. **Risk/rollback:** the largest task — but atomic by the §4.9 same-change rule;
revert restores T15 wholesale. The relay executor seam keeps the suite green before Task 8.

### Task 5: verdict-kind buttons dead-code sweep (board) + the chosen-kind STATE line

**Files:**
- Modify: `apps/doctor/features/board/render.py` — DELETE `kind_for_choice` (:190-192),
  `_CHOICE_TO_KIND`/`_KIND_LABEL`/`_CONFIRM_LABEL`/`_KIND_STYLE` (:160-187), `_verdict_btn`
  (:238-245), the states 1-2 branches of `ensure_verdict_keyboard` (:248-311 → the function
  now ALWAYS returns `[[list_btn]]`; keep the name + signature — callers
  `board_service.py:302` and `:651` stay untouched; drop the now-unused
  `pending_choice` parameter and its two call sites)
- Modify: `apps/doctor/features/board/handlers.py` — DELETE `on_verdict_choose`/
  `on_verdict_back`/`on_verdict_confirm` (:73-129), `_paint_choice` (:176-188),
  `_persist_kind` (:191-235, the ONLY `KIND_CHOSEN` writer), `_verdict_ctx` + `_VerdictCtx`
  (:238-304), `_repaint` (:307-331) + now-dead imports
- Modify: `apps/doctor/features/board/callbacks.py` — DELETE `DoctorVerdictCb` +
  `DoctorVerdictAction` (grep pins: only render/handlers/tests import them)
- Modify: `apps/doctor/features/board/templates.py` — DELETE `kind_fits/kind_fits_plan/
  kind_cure/kind_reject/confirm_fits/confirm_fits_plan/confirm_cure/confirm_reject/
  confirm_no` (:80-123); KEEP the `tail_*` methods (the commit chain wears them)
- Modify: `apps/doctor/services/verdict_context.py` — DELETE the chosen-kind STATE line
  (:99-100, the `latest.chosen_kind` read + its append)
- Modify: `apps/doctor/services/expected_line.py` — DELETE the tapped-pending branch
  (:24-25); the default waiting line stays
- KEEP: `apps/doctor/models/enums.py::ChosenKind` + `DoctorCaseEventType.KIND_CHOSEN`
  (:50) and `apps/doctor/models/snapshot.py::CaseRound.chosen_kind` — persisted rows/
  snapshots carry them (`database.md` §19 read-both); writers die, fields stay. Add a
  one-line comment on each: written until f7; kept for persisted data.
- Test re-points: `tests/apps/doctor/features/board/test_verdict_keyboard.py` (states 1-2
  cases die; committed/none cases stay), `test_verdict_tap_handlers.py` (file dies),
  `test_setup.py` (verdict-handler registration asserts die),
  `tests/apps/doctor/scenarios/test_verdict_flow_e2e.py` (button steps die — the flow's
  words-path coverage lives in `test_confirm_commit.py`; keep the non-button scenario legs
  or delete the file if nothing survives), `tests/apps/doctor/models/test_enums_verdict.py`
  (members stay → asserts stay; writer-coupled cases die),
  `tests/apps/doctor/services/test_expected_line.py` + `test_verdict_context.py`
  (chosen-kind branch cases die)

- [ ] **Step 1: re-point/write tests first** — in `test_verdict_keyboard.py` the RED
  fixture: `ensure_verdict_keyboard(case_id=1, rnd=round_without_verdict, committed=False)`
  → EXACTLY `[[list_btn]]` (today it returns the four kind buttons — red against live code).
- [ ] **Step 2: RED run** — `pytest tests/apps/doctor/features/board -n 0`.
- [ ] **Step 3: delete** per the file list; run
  `grep -rn "DoctorVerdictCb\|DoctorVerdictAction\|kind_for_choice\|on_verdict_\|KIND_CHOSEN" apps libs` →
  the only surviving hit is the enum MEMBER declaration.
- [ ] **Step 4: GREEN + full suite; commit** (pathspec).

**DoD:** a girl's topic card carries only the 📋 toggle; no code path can write
`kind_chosen`; grep proof. **Risk/rollback:** pure deletion + one keyboard derivation
change; heal/rebuild keep working through the same `ensure_verdict_keyboard` name.

### Task 6: `propose_relay` + `read_case_file` MCP tools (DOCTOR_OPERATOR)

**Files:**
- Create: `apps/doctor/mcp_tools_observer.py` (both tools — own file, the
  `mcp_tools_donor.py` size-gate precedent; self-registers on import)
- Modify: `apps/doctor/providers/operator.py` or the module that imports doctor tool
  modules for registration side-effects — grep `import apps.doctor.mcp_tools` to find the
  exact site and add the new module beside it
- Consume (EXECUTE AMENDMENT 2026-07-16 — created in Task 1, see there):
  `libs/templates/observer.py` (`ObserverTemplates.proposal_sent_stamp(name)`)
- Test: `tests/apps/doctor/test_mcp_tools_observer.py` (new)

**Interfaces (consumed):** Task 1 repo. **Interfaces (produced):**
```python
# propose_relay input schema (design §4.3 + Clarify 3):
{"recipient": "manager" | "lab",
 "text": str,          # outgoing text in the recipient's language
 "text_ru": str,       # RU mirror for the doctor-topic preview (== text for manager)
 "file_nos": [int],    # may be empty; resolved via the snapshot like record_response inv. 6
 "answers_ref": str | absent}   # ^[pm]\d+$ — Clarify 3
# NOT confirm-gated (it CREATES the confirm surface). Tool answer: f"proposed: id={pid}".

# read_case_file input schema (design §4.4):
{"file_no": int, "prompt": str}
# Surface-gated to DOCTOR_OPERATOR; resolves file_no → file_id → libs/files row →
# VisionReader (Gemini gs:// primary, Claude fallback — the existing
# DocumentReaderService route); refusal names the valid range (F-Z8a).
```

- [ ] **Step 1: failing tests** — mirror `tests/apps/potential/test_mcp_producer_tools.py`
  fixture style (ToolContext with a stub container):
  `test_propose_relay_resolves_file_nos_and_posts_proposal` (2 valid nos → row inserted
  kind=RELAY_OUT confidence=CONFIDENT with payload text/text_ru/file_nos/recipient; posted
  via GroupSender stub with `[✅][✏️][◀]` keyboard + files attached; `set_msg_id` awaited;
  tool answered `proposed: id=`);
  `test_propose_relay_unknown_file_no_refuses_with_range`;
  `test_propose_relay_manager_recipient_without_assigned_manager_refuses` (the G7 wording:
  refusal directive telling the brain to raise a clarify instead);
  `test_propose_relay_bad_answers_ref_refuses` (regex guard);
  `test_read_case_file_resolves_no_and_calls_vision` (VisionReader stub receives the
  `FileRef` built from the files row; prompt passed through);
  `test_read_case_file_unknown_no_names_range`.
- [ ] **Step 2: RED run** → ImportError.
- [ ] **Step 3: implement.** `propose_relay` behaviour (design §4.3): resolve `file_nos`
  through the case snapshot (`_file_ids_by_no` — import from `mcp_tools`, do not copy);
  recipient='manager' → resolve `assigned_to` NOW via the contact row (add a narrow
  reader Protocol resolved from the APP container the way `record_response` resolves its
  repos); insert the fate row BEFORE posting (G4: an insert failure → `logger.error`
  `observer_fate_write_failed` + STILL post — human first, that raise's fate is the
  documented unrecordable residual); post the proposal into the doctor topic via
  `GroupSender`: preview body = recipient line + exact outgoing text (+ the UZ block when
  recipient='lab'), resolved files ATTACHED (re-send by `file_id`, documents album for >1 —
  the composition helper lands in Task 8; here post files as individual documents after the
  proposal message and record all msg ids in the row payload), keyboard
  `[✅][✏️]` + `[◀]` rows reusing `libs/flows/brain_dialog._confirm_keyboard()`'s buttons
  (import the private helpers' public equivalents — expose
  `confirm_keyboard()` from `brain_dialog` if needed as a tiny public alias);
  `set_msg_id`. NOTE on the FSM stash: the TOOL has no FSM access — it does NOT stash
  `pending_proposal_id`; the brain then replies `[[SILENT: proposal posted]]`, which never
  reaches the `on_reply_posted` hook (silent passes post nothing), so no duplicate row is
  ever inserted. The press handler finds a tool-raised proposal through its
  `latest_pending` fallback (Task 4 step 1) — the FSM stash is an optimization for
  engine-posted confirms only, never a requirement.
  `read_case_file`: file_no → `file_id` → `FilesRepository.by_telegram_file_id` →
  `FileRef` → route through the existing vision route (grep
  `route_vision_read` callers for the canonical invocation shape); refusals name the range.
  Register both tools; keep every refusal a brain-facing directive + INFO log
  (`observer_tool_refused`, reason field).
- [ ] **Step 4: GREEN + full suite; commit.**

**DoD:** the brain can raise a relay proposal that lands with attached files + buttons and
a fate row; deep-reads resolve by NUMBER only. **Risk/rollback:** additive tool file;
nothing else calls it until the brain rewrite (Task 13).

### Task 7: `record_decision` tool + new events + kind-dependent invariants

**Files:**
- Create: `apps/doctor/mcp_tools_decision.py` (`record_decision`, confirm-gated,
  DOCTOR_OPERATOR; registration beside the Task 6 site)
- Modify: `apps/potential/models/enums.py` — add `EventType.REPEAT_ENTRY_DECISION =
  "repeat_entry_decision"`
- Modify: `libs/doctor_link/__init__.py` — `CandidateDoctorSink` gains two methods;
  `DoctorVerdictRecord.__post_init__` conditioning (invariants below)
- Modify: `apps/potential/adapters/doctor_sink.py` — implement the two methods
- Modify: `apps/doctor/mcp_tools.py::_check_substance` (:252-295) — motivation +
  evidence required iff `kind == rejected` (owner Q3 policy B); `reason_code` stays
  required on all kinds
- Modify: `apps/potential/services/advisor_context.py` — register the
  `REPEAT_ENTRY_DECISION` renderer + add it to `_DOCTOR_EVENTS` (:46-55); the
  `DOCTOR_VERDICT` renderer (:198-202) tolerates empty motivation (no dangling quotes)
- Modify: `apps/potential/services/track_state/compute_doctor_1st.py` (:123-136) — the
  reason line renders ONLY when motivation is non-empty (already guarded — verify + pin
  with a test); `compute_doctor_2nd.py` same check
- Modify: `apps/potential/services/report/detailed_rows.py` + `summary_tables.py` —
  explicitly IGNORE `REPEAT_ENTRY_DECISION` (add to their pass-through set if they
  enumerate; verify by grep `event_type ==` in both files)
- Test: `tests/apps/doctor/test_mcp_tools_decision.py` (new),
  `tests/libs/doctor_link/` record tests, `tests/apps/potential/services/` advisor/fold
  re-points

**Interfaces (produced):**
```python
# record_decision input schema (design §4.6):
{"kind": "repeat_entry" | "program_switch",
 "authorized_by_message_id": int,          # B1 citation — resolved via ctx.speakers
 # repeat_entry:
 "answer": "yes" | "no" | "when", "when_date": "YYYY-MM-DD" | absent,
 "note": str | absent,
 # program_switch:
 "program": "<existing program enum value>", "motivation": str}  # REQUIRED (policy B)

class CandidateDoctorSink(Protocol):  # gains:
    async def repeat_entry_decision(self, *, contact_id: int, case_id: int,
        round_no: int, answer: str, when_date: str | None, note: str | None,
        clinician_id: int, clinician_kind: str, created_by: int,
        dialog_id: int | None) -> int: ...   # returns the candidate_events id
    async def program_switched_by_doctor(self, *, contact_id: int, program: str,
        prev_program: str | None, motivation: str, created_by: int,
        dialog_id: int | None) -> int: ...
# program_switched_by_doctor writes the EXISTING EventType.PROGRAM_SWITCHED with
# decided_by='doctor' + the NEW additive payload key "motivation" (database.md §20).
```

- [ ] **Step 1: failing tests** —
  `test_record_decision_repeat_entry_writes_event` (rights holder cited; `answer='when'`
  requires ISO `when_date` else refusal; sink stub receives the payload; signal
  `ctx.signals.verdict_committed` is NOT set — this is not a verdict; introduce
  `ctx.signals.decision_committed: bool` + `decision_event_id: int | None` additive
  ToolSignals fields the press flow reads as `outcome_ok`);
  `test_record_decision_program_switch_requires_motivation`;
  `test_record_decision_rights_by_matrix` (nurse cited author: repeat_entry OK in group 1,
  program_switch refused — uses Task 3's `resolve_decision_actor`);
  `test_record_decision_not_confirmed_refuses`;
  invariants: `test_check_substance_rejected_requires_motivation_and_evidence` +
  `test_check_substance_approved_allows_empty_motivation_and_evidence` (RED today —
  `_check_substance` currently refuses empty motivation on EVERY kind: proven by reading
  `mcp_tools.py:263-277`); `DoctorVerdictRecord` post-init mirrored cases
  (`approved` with empty motivation + empty evidence constructs; `rejected` without either
  raises; ids↔nos length mismatch still raises whenever non-empty);
  advisor renderer case for `repeat_entry_decision`; d1-fold case: `approved` verdict with
  empty motivation renders NO reason line.
- [ ] **Step 2: RED run.**
- [ ] **Step 3: implement** per schemas; the tool resolves the cited author via
  `ctx.speakers` exactly like `record_response` (:334-349) and rights via
  `resolve_decision_actor(kind=...)`; `effect_event_id` lands on the fate row in the press
  flow (Task 4's `_on_success` reads `ctx.signals.decision_event_id`). Fold no-op:
  `REPEAT_ENTRY_DECISION` is deliberately absent from every `compute_*` (assert via the
  existing fold tests staying green). The manager-CARD render of repeat entries is f9
  (design §4.6) — record that in the spec at Task 15, build nothing.
- [ ] **Step 4: GREEN + full suite; commit.**

**DoD:** both decision kinds persist with attribution; policy-B invariants hold in BOTH
layers (tool + record type); `rejected` still demands motivation + evidence.
**Risk/rollback:** additive event + conditioned invariants; the relaxed arms are
unreachable until the brain stops collecting motivation on approvals (Task 13).

### Task 8: relay ✅ execution — doctor→manager DM + doctor→lab topic + events + stamps

**Files:**
- Create: `apps/doctor/services/relay_executor.py` (the pure-code send both press
  handlers call — fork B-ii)
- Modify: `apps/doctor/features/dialog/handlers.py` — wire the executor into the Task 4
  RELAY_OUT branch (replacing the logged no-op seam)
- Modify: `apps/potential/models/enums.py` — add `EventType.DOCTOR_MESSAGE =
  "doctor_message"`
- Modify: `libs/doctor_link/__init__.py` — `CandidateDoctorSink` gains
  `doctor_message(...) -> int`; `apps/potential/adapters/doctor_sink.py` implements
- Modify: `libs/lab_link/__init__.py::LabDispatcher.deliver` — additive
  `reply_to_message_id: int | None = None` param; implement in
  `apps/lab/adapters/lab_link.py::SendServiceLabDispatcher` (the one impl) —
  native reply via `ReplyParameters` through its `GroupSender` call.
  (EXECUTE AMENDMENT 2026-07-16: `lab_id` also becomes `int | None = None` —
  the doctor side knows only the round's `send_id`; the lab impl resolves
  `lab_id` from the send row when None. Existing callers keep passing it.
  Also: `CandidateDoctorSink.doctor_message` gains a `recipient` param so ONE
  seam method writes DOCTOR_MESSAGE (manager) or LAB_MESSAGE direction='doctor'
  (lab); and Task 6's payload gains the posted proposal `body` key so the
  no-manager failure note can recompose the message (Clarify 9).)
- Modify: `apps/potential/models/enums.py` consumers — none for LAB_MESSAGE
  `direction='doctor'` (additive payload value; the lab-side unseen fold filters
  `direction == "lab"` already, verified `fold.py:109-116`)
- Test: `tests/apps/doctor/services/test_relay_executor.py` (new),
  `tests/apps/potential/adapters/` sink additions

**Interfaces (produced):**
```python
class RelayExecutor:  # __slots__; REQUEST scope beside DoctorDialogService's provider
    async def execute(self, *, row: ProposalRow, presser_id: int,
        topic: TopicCase) -> bool:
        """Deterministic send from the row payload. recipient='manager':
        re-resolve assigned_to NOW (edge 5) — changed manager wins; none →
        append a visible failure note to the proposal message (template symbol
        ObserverTemplates.relay_no_manager, verbatim from project memory),
        logger.error("observer_relay_no_manager"), KEEP the buttons (G7 retry),
        return False. recipient='lab': LabDispatcher.deliver(...,
        reply_to_message_id=<relay answer anchor when answers_ref was p-kind>).
        Composition (locked rule 8): text + 1 file → one captioned send; text +
        N files → documents album with the caption on the first item; caption >
        1024 chars (_CAPTION_MAX) → text message first, then the album. On
        success: candidate event (DOCTOR_MESSAGE for manager / LAB_MESSAGE
        direction='doctor' for lab), record_relay_sent (sent msg ids +
        recipient + sent_at), set_fate CONFIRMED (edit_diff per Clarify 14),
        append_sent_stamp, strip keyboard, return True."""
```
`DOCTOR_MESSAGE` payload (§4.10/§4.11 + Clarify 2): `{"direction": "doctor"|"manager",
"section": "doctor", "case_id", "doctor_id", "text_ru", "file_ids": [...],
"topic_message_id": int, "group_key": int, "answers_topic_message_id": int | None,
"dialog_id": dialog id | None}`; `group_key` = the proposal row id (one relay proposal =
ONE inbox item, §4.9-3).

- [ ] **Step 1: failing tests** — with AsyncMock bot/sender/sink/repo:
  `test_manager_relay_delivers_named_dm_and_writes_event` (DM via `bot.send_message` to the
  re-resolved `assigned_to`; text = sender-name prefix + text_ru — prefix code-composed
  `f"{doctor_full_name}:\n{text}"`, the `deliver_to_topic` precedent
  `mcp_producer_tools.py:1048`); `test_manager_relay_unassigned_appends_note_keeps_buttons`;
  `test_lab_relay_delivers_uz_native_reply` (LabDispatcher.deliver called with
  `reply_to_message_id` from the p-anchor; text is the UZ half; `guard_uzbek_latin`
  applied at the seam);
  `test_composition_single_file_captioned` / `test_composition_album_with_caption` /
  `test_composition_long_caption_text_then_album` (parametrize; `_CAPTION_MAX = 1024`);
  `test_success_writes_event_relay_fate_and_stamp` (order: event → record_relay_sent →
  set_fate → stamp);
  `test_answering_relay_writes_answers_topic_message_id` (answers_ref='m<eid>' → the event
  carries the anchor; the manager-DM delivery for an m-answer needs no native reply — DMs
  have no thread).
- [ ] **Step 2: RED run.** **Step 3: implement** per the docstring; the manager-DM album
  uses `bot.send_media_group` (DM — not the group budget); the lab album ride the
  dispatcher's existing GroupSender path.
- [ ] **Step 4: GREEN + full suite; commit.**

**DoD:** a confirmed relay lands with resolved files + native quoting, exactly one event,
one relay stamp, fate CONFIRMED; an unassigned manager never loses the proposal.
**Risk/rollback:** executor is press-triggered only; revert restores the logged no-op seam.

### Task 9: relay manager→doctor — `deliver_to_doctor` + dispatcher method + normalizer routing + open-questions STATE

**Files:**
- Modify: `libs/doctor_link/__init__.py` — `DoctorDispatcher` gains
  `deliver_manager_message` (Clarify 5); `CaseBrainFacts` gains additive
  `open_questions_ru: tuple[str, ...] = ()` (tokenized `[m<event_id>] ...` entries)
- Modify: `apps/doctor/adapters/doctor_link.py::BoardDoctorDispatcher` — implement
  (resolve the girl's case for the duty via `DoctorCaseRepository` + registry; post the
  named message `f"{sender_name}:\n{text_ru}"` into the case topic via its `GroupSender`;
  return the posted message id; no case → raise `LookupError` subclass the tool maps to a
  refusal)
- Modify: `apps/potential/mcp_producer_tools.py` — new tool `deliver_to_doctor`
  (MANAGER_ANALYSES surface, confirm-gated like `deliver_to_topic` :991-1087) + register
- Modify: `apps/potential/mcp_producer_messages.py` — `ProducerMsg` refusal constants
  (`DOCTOR_NOT_REACHED` — the she-has-not-reached-that-doctor wording, English-composed
  brain directive like the existing constants; the §4.15-8/9 boundary wording is the
  BRAIN's job, not this constant)
- Modify: `libs/llm/mcp/registry.py::ToolContext` — additive
  `reply_to_message_id: int | None = None` (Clarify 4)
- Modify: `apps/potential/adapters/doctor_history.py` — compute `open_questions_ru` from
  `DOCTOR_MESSAGE(direction='manager')` events without a matching
  `answers_topic_message_id` (Clarify 2) and fill `CaseBrainFacts`
- Modify: `apps/doctor/services/dialog_service.py::_first_turn_prompt` — pass
  `facts.open_questions_ru` as `incoming_open` into `build_observer_state_lines`
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` — the routing
  rule (theme→doctor 1/2, one-open-case obvious, ambiguous → one fixed clarify line, no
  case → explain the boundary; eval-guarded, `dev-ai-brain` discipline — decisions pinned
  here, phrasing at Execute; English prose, tool name + arg spellings byte-exact)
- Test: `tests/apps/potential/test_mcp_producer_tools.py` additions,
  `tests/apps/doctor/adapters/` dispatcher addition, doctor-history open-questions cases

**Interfaces (produced):**
```python
# deliver_to_doctor input schema:
{"text_ru": str, "doctor": 1 | 2}   # 1 = surrogate_verdict duty, 2 = donor_verdict
# Behaviour: confirm-gated (_not_confirmed); girl = ctx.contact_id (code-supplied);
# duty = "surrogate_verdict" if doctor == 1 else "donor_verdict"; the dialog's captured
# file rides along code-supplied (ctx.file_id — the deliver_to_topic precedent);
# ctx.reply_to_message_id (code-supplied, Clarify 4) → the dispatcher posts a native
# reply (inbox answer path, Task 10). Writes DOCTOR_MESSAGE(direction='manager',
# section='doctor', topic_message_id=<posted id>, group_key=<posted id>,
# answers_topic_message_id=None) via EventWriter. Sets
# ctx.signals.deliver_committed = True strictly after the Telegram send (fix-4 §4.1).

class DoctorDispatcher(Protocol):  # gains:
    async def deliver_manager_message(self, *, contact_id: int,
        duty: DoctorLinkDuty, text_ru: str, sender_name: str,
        file: tuple[str, str] | None = None,        # (file_id, "photo"|"document")
        reply_to_message_id: int | None = None) -> int: ...
```

- [ ] **Step 1: failing tests** —
  `test_deliver_to_doctor_routes_duty_and_writes_event` (doctor=2 → duty
  `donor_verdict`; event payload keys exactly as the Task 8 shape with
  `direction='manager'`); `test_deliver_to_doctor_no_case_refuses`
  (dispatcher raises the lookup error → `ProducerMsg.DOCTOR_NOT_REACHED` reply, no event);
  `test_deliver_to_doctor_not_confirmed_refuses`;
  `test_dispatcher_posts_named_reply` (adapter-level: GroupSender stub sees
  `reply_parameters.message_id` when the anchor is passed);
  `test_case_brain_facts_open_questions_pairing` (delivered m-question with no answer →
  tokenized entry; with a later `DOCTOR_MESSAGE(direction='doctor',
  answers_topic_message_id=<same>)` → absent).
- [ ] **Step 2: RED run.** **Step 3: implement** per schemas. Bot-posted messages never
  re-enter the conductor (Telegram does not deliver a bot's own messages to it — hand-off
  edge 8; document in the spec at Task 15, no code).
- [ ] **Step 4: brain rule** — write the `8-producer.md` routing addition (decisions
  above); interface tokens: `deliver_to_doctor`, `text_ru`, `doctor` must appear byte-exact
  (extend the producer brain-contract pin test if one greps tool names — locate via
  `grep -rln "deliver_to_topic" tests/apps/potential` and mirror).
- [ ] **Step 5: GREEN + full suite; commit.**

**DoD:** a manager's question lands as a named message in the right doctor topic, is
recorded, and surfaces in the doctor brain's `open questions:` STATE line until answered.
**Risk/rollback:** additive tool + protocol method; normalizer routing text is
eval-guarded by probe 6 (Task 16).

### Task 10: the manager inbox — badges + per-item seen + reply + the LAB retrofit

**Files:**
- Modify: `apps/potential/services/track_state/fold.py` — generalize `compute_unseen_lab_msgs`
  (:93-116) over `(event_type, direction, section)` + honor `seen_event_ids` (Clarify 1);
  new `compute_unseen_doctor_msgs(events) -> int`; `FoldedStates` + `fold_card_states` gain
  `unseen_doctor_msgs: int = 0`
- Modify: `apps/potential/models/list_page.py::CandidateRow` + `build_candidate_row`
  (fold.py:191-226) — carry `unseen_doctor_msgs`
- Modify: render sites (§4.9-1, all four with counts):
  `render/list_view.py::_with_unseen_badge` (:81-85 — total = lab + doctor),
  `render/main_card.py` (:356, :397 — `_track_b_label(lab + doctor)`),
  `render/sub_track_b_menu.py` (:101 — aggregate + the per-stage buttons: the doctor
  stage button gains its own count, the analyses button keeps the lab count)
- Modify: `libs/repositories/unseen_lab_messages.py` — extend the CTE to ALSO count
  `doctor_message(direction='doctor', section='doctor')` vs `partner_messages_seen
  (section='doctor')` AND subtract per-item `seen_event_ids` (both sections; jsonb array
  elements CTE); keep the Protocol shape (one total per manager)
- Create: `apps/potential/features/potential_pipeline/render/inbox_items.py` — ONE item
  renderer, two sections (design self-review: shared with the lab retrofit)
- Create: `apps/potential/features/potential_pipeline/handlers/track_b/inbox.py` —
  `InboxCb(CallbackData, prefix="ibx")` (check prefix uniqueness:
  `grep -rn "prefix=" apps/*/features/*/callbacks.py` before landing — handlers.md §15),
  actions REPLY/READ + `group_key: int` + `section: str` (packed ≤64 bytes: `ibx:reply:
  123456:d` — use one-char section codes)
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`
  — tapping the badge-carrying doctor/analyses stage button renders the sub-card + the
  unread item messages below it
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py::
  enter_producer_dialog` (:164) — accept the reply seed (question context text + the
  anchor ids stashed into FSM: `reply_to_message_id`, `answering_group_key`); the producer
  dialog's ToolContext construction copies `reply_to_message_id` from FSM (code-supplied)
- Modify: `apps/potential/features/potential_pipeline/templates/` — the two blue item
  button labels (reply / mark-read) as `_t` pairs (verbatims: project memory,
  parent §4.9 wording) + UZ-branch test
- Modify: the manager reply's ✅ path — after `deliver_to_doctor` succeeds with an
  m-anchor, `record_relay_answered(group_key, answer_msg_id)` when the answered item was
  born from a doctor RELAY (p-group), and write the seen-event for the answered item
  (§4.9-4: answered counts as seen); exit to the MAIN card (standard flow nav)
- Test: `tests/apps/potential/services/track_state/test_unseen_and_pending.py` additions
  (seen_event_ids arithmetic — RED against live code: today's fold ignores the key),
  `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_inbox.py` (new,
  MockTelegramBot), render tests for the four badge sites, repo test for the SQL

- [ ] **Step 1: failing tests** — fold first:

```python
def test_unseen_subtracts_per_item_seen_ids() -> None:
    events = [
        _ev(10, EventType.DOCTOR_MESSAGE,
            {"direction": "doctor", "section": "doctor", "group_key": 10}),
        _ev(11, EventType.DOCTOR_MESSAGE,
            {"direction": "doctor", "section": "doctor", "group_key": 11}),
        _ev(12, EventType.PARTNER_MESSAGES_SEEN,
            {"section": "doctor", "seen_event_ids": [11]}),
    ]
    assert compute_unseen_doctor_msgs(events) == 1   # 10 unread, 11 item-seen
```

  plus `test_watermark_still_honored_with_items`, `test_lab_section_gains_item_seen`
  (same key on section='analyses'), handler tests: `test_read_button_deletes_item_and_
  writes_item_seen` (oldest unread → watermark write; newer → `seen_event_ids` write —
  parametrized), `test_reply_button_hides_items_and_seeds_dialog`,
  `test_badge_sites_render_counts` (the list-row 💬 badge count = lab + doctor).
- [ ] **Step 2: RED run.** **Step 3: implement** fold generalization (private
  `_unseen(events, *, event_type, direction, section)`; collect watermark + the
  `seen_event_ids` union in ONE pass), the SQL CTE, the renderer (item text: sender name +
  quoted question when `answers_topic_message_id` pairs it — parent §4.9-3 item shapes come
  from `group_key` clusters; several events sharing a `group_key` render as ONE item),
  the handlers (mark-read: delete the item message via `bot.delete_message` suppress-safe,
  write the seen event created_by=manager; reply: delete the OTHER item messages, stash
  seed, `enter_producer_dialog`), the ✅ wiring, the templates.
- [ ] **Step 4: GREEN + full suite; commit** (pathspec; if any new fire-and-forget render
  module was added, extend `tests/mock_server/client.py::_drain_all_renders` — Norms).

**DoD:** four badge sites show combined counts; tapping the stage button lists per-item
messages; mark-read decrements exactly one; reply delivers a native-quoted answer into the
doctor topic and the pair is recorded; the LAB analyses section rides the same renderer.
**Risk/rollback:** fold changes are additive-defaulted; legacy watermark rows keep exact
old semantics (fixture-pinned).

### Task 11: voice transcription + captioned media as topic lines

**Files:**
- Create: `libs/vision/transcribe.py` — `transcribe_audio` on the existing Vertex client
- Modify: `libs/providers/vision.py` — provide the transcriber (APP scope, beside
  `GeminiVisionReader`)
- Modify: `libs/flows/topic_turns.py::TopicLine` — additive fields
  `file_id: str | None = None`, `file_kind: str | None = None` (add-with-default is the
  SAFE direction — `topic-turns.md` constraint; NEVER remove/rename)
- Modify: `apps/doctor/features/dialog/handlers.py::on_doctor_dialog_media` (:122-130) —
  the two live branches (voice/video_note; captioned photo/document/video); bare files
  stay log-and-ignore until f8 (`feedback_conveyor_no_interim_stubs`)
- Test: `tests/libs/vision/test_transcribe.py` (new; genai client stubbed),
  `tests/apps/doctor/features/dialog/test_media_lines.py` (new),
  `tests/libs/flows/test_topic_turns.py` — `TopicLine` roundtrip with the new fields +
  old-JSON load (backwards-read) + the album-debounce pin (Clarify 11)

**Interfaces (produced):**
```python
async def transcribe_audio(client: Client, *, data: bytes, mime: str,
    model: str, recorder: LlmUsageRecorder, contact_id: int | None,
    surface: Surface) -> str | None:
    """types.Part.from_bytes(data=data, mime_type=mime) + a fixed English
    transcription prompt; returns the transcript text, or None on
    errors.APIError / blocked / empty (caller degrades honestly). Records one
    llm_usage row per response (usage_to_cost — the gemini_reader precedent).
    Interface tokens (English, explained in the brain rules at Task 13):
    VOICE_TRANSCRIPT_PREFIX = "[voice transcript]"
    VOICE_TRANSCRIPT_UNAVAILABLE = "[voice transcript unavailable]" """
```

- [ ] **Step 1: failing tests** — `test_transcribe_returns_text_and_records_usage`
  (stub `client.aio.models.generate_content`); `test_transcribe_api_error_returns_none`;
  `test_voice_message_enqueues_transcript_line` (handler: MockTelegramBot voice update →
  supervised task runs → `conductor.submit` stub sees a `TopicLine` whose text starts with
  `VOICE_TRANSCRIPT_PREFIX`); `test_voice_failure_enqueues_unavailable_line_and_logs_error`;
  `test_captioned_photo_enqueues_line_with_file_fields` (caption text + `file_id`/
  `file_kind` set); `test_bare_file_still_ignored`;
  `test_topic_line_load_tolerates_old_json` (dump without the new keys → load OK);
  `test_album_lands_in_one_batch` (two submits 50 ms apart under a 3 s window → one
  runner call — reuse `test_topic_turns.py`'s existing debounce fixtures).
- [ ] **Step 2: RED run.** **Step 3: implement.** The voice branch: enqueue-only handler
  spawns a NAMED supervised task (strong-ref set + done-callback logging — the
  `fire_and_forget_*` house pattern; >500 ms rule): `bot.get_file` → `bot.download` (BytesIO)
  → `transcribe_audio` → `conductor.submit(TopicLine(text=f"{VOICE_TRANSCRIPT_PREFIX} " +
  transcript, ...))`; failure → the UNAVAILABLE line + `logger.error("voice_transcribe_
  failed")` (error topic). `voice_transcribed` INFO on success (duration + size fields,
  never raw bytes — logging.md §2). Captioned media: build the line inline in the handler
  (no download). Mime map: voice → `audio/ogg`, video_note → `video/mp4`.
- [ ] **Step 4: GREEN + full suite; commit.**

**DoD:** a voice message becomes an observed transcript line; a captioned file becomes a
line carrying its `file_id`; a bare file stays ignored; old queued lines still load.
**Risk/rollback:** additive `TopicLine` fields; the media handler's old body was
log-and-ignore — revert restores it.

### Task 12: the lab under the same comb — observer semantics on the lab dialog

**Files:**
- Modify: `apps/lab/features/dialog/runner.py` — `_deps` passes `observer=True` +
  `on_reply_posted=build_reply_fate_hook(surface="lab", ...)` (done structurally in
  Task 4 — verify + extend: lab `trigger_span` from its lines); the FIRST-turn prompt
  head gains the observer STATE lines (Clarify 15): fetch
  `pending_for_topic`/`open_relays`/`recent_confirmed_relays` for `(cfg.group_id,
  thread_id)` + append `build_observer_state_lines(...)` to `place`
- Modify: `apps/lab/features/dialog/handlers.py::_commit_lab_verdict` (:265-347) — the
  posted confirm body IS the proposal (design §4.14): on ✅ keep the existing pure-code
  commit + add fate `CONFIRMED` (+`edit_diff` per Clarify 14) + the UZ sent-stamp
  (`append_sent_stamp` — `force_uz` context makes the `_t` pair pick the UZ mirror) +
  keyboard strip-on-success; `on_lab_cancel` writes fate CANCELLED (Task 4 added the
  scaffolding — here the lab-specific reshape: the recipient line + exact outgoing text
  preview already ride `[[FACTS:]]` keys `_commit_lab_verdict` parses — extend the parsed
  keys ONLY if the Task 13 lab brain edit names new ones; default: no new keys)
- Modify: `apps/lab/features/dialog/__init__.py` — nothing structural expected; verify the
  runner registration path compiles with the new deps
- Test: `tests/apps/lab/features/dialog/test_lab_dialog.py` — observer additions:
  `test_lab_unsure_raise_gets_edit_cancel_keyboard`, `test_lab_confirm_writes_fate_and_uz_stamp`,
  `test_lab_cancel_writes_cancelled_fate`, `test_lab_state_lines_ride_first_turn_prompt`

- [ ] **Step 1: failing tests** (above). **Step 2: RED run.** **Step 3: implement.**
  Silent slotting (files → vision → checklist card) and the board's `LabCardAction.*`
  operational buttons are UNTOUCHED (Norms). The girl-less General thread stays
  deliver-only (C26) — no observer raises there: the fate hook no-ops when
  `thread_id in (None, GENERAL_THREAD_ID)`.
- [ ] **Step 4: GREEN + full suite; commit.**

**DoD:** lab raises carry observer keyboards + fate rows; the lab confirm stamps in Uzbek;
General stays proposal-free. **Risk/rollback:** the lab commit body is unchanged — only
fate/stamp decoration around it.

### Task 13: brains rewrite — doctor CLAUDE.md + `1-verdict.md` → `1-observer.md` + lab edit + contract pins

**Files:**
- Modify: `ai/surfaces/doctor-operator/CLAUDE.md` (rewrite, house structure kept)
- Rename+rewrite: `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md` →
  `1-observer.md` (`git mv` first, then edit — keeps the diff reviewable)
- Modify: `ai/surfaces/lab-operator/CLAUDE.md` (small eval-guarded edit: the
  silent-observer default for chatter + the raise framing — design §4.14)
- Modify: `tests/apps/doctor/test_brain_contract.py` (`_VERDICT_RULE` path :22 →
  `1-observer.md`; NEW pins below)
- Shared fragments (`ai/common/rules/{conductor,messaging,dialog-output,refusal-tone}.md`)
  — UNCHANGED (design §4.1)

**Prerequisite check:** the Task 4 Step 1 baseline snapshot artifacts exist in
`others/acceptance/conveyor-2/observer/baseline/` — if not, STOP and take it now (this task
is the first FULL brain edit; the synthetic-press paragraph deletion in Task 4 already
required the snapshot to exist).

- [ ] **Step 1: extend the contract pins FIRST (they are the failing tests).** In
  `test_brain_contract.py`: keep every existing pin (markers, `OUTPUT-LANGUAGE`, `#id`,
  `REBUILD:`, `SpeakerRole`, verdict kinds, `record_response` args); ADD —
  `test_new_tool_names_and_args_are_spelled` (each of `propose_relay` /
  `read_case_file` / `record_decision` + EVERY property of their input schemas, imported
  from the tool modules like `_RESPONSE_SCHEMA` is at :16);
  `test_decision_kind_vocabulary_pinned` (`for k in DecisionKind: f"\`{k.value}\`" in
  text`); `test_state_line_labels_pinned` (the three English labels `pending proposal:` ·
  `open questions:` · `recent relays:` — byte-identical to
  `build_observer_state_lines`'s emitted labels: import the module constants, do not
  re-type strings); `test_answers_ref_token_shape_pinned` (the literal `answers_ref` +
  both token prefix chars); `test_voice_prefix_pinned`
  (`VOICE_TRANSCRIPT_PREFIX` from `libs/vision/transcribe.py` appears in the brain);
  `test_silent_reason_is_mandatory_default` (the `[[SILENT:` marker text present — kept).
- [ ] **Step 2: RED run** — `pytest tests/apps/doctor/test_brain_contract.py -n 0`
  (new pins fail against the old brain text).
- [ ] **Step 3: write the doctor brain** — phrase the design §4.1 decisions (this is
  `dev-ai-brain` path 2: the design pins WHAT per file, Execute phrases it; English
  prose, no CAPS except code-matched tokens, `<example>` tags, say-what-to-do):
  `CLAUDE.md`: Role = the silent observer (three jobs in §4.1 order); input blocks
  unchanged in shape — STATE loses the chosen-kind line and gains the three §4.2 lines;
  Output discipline = exactly one of `[[SILENT: <reason>]]` (the default) / a clarify
  raise (plain body, one focused question) / a decision proposal (confirm +
  `[[TOAST:]]` + `[[FACTS: {"kind": ..., "decision": ...}]]`) / a relay raise =
  CALL `propose_relay` then reply `[[SILENT: proposal posted]]`; Tools section names all
  four tools + when-to-call; Language section unchanged (RU replies, Ukrainian understood,
  `text_uz` Latin).
  `1-observer.md`: KEEP verbatim-intent — ladder depths, executability drill (three step
  forms), evidence pointing from STATE deviations, cure-first closing step,
  re-pronouncing, donor-try-after-reject block (its `record_donor_answer` flow is
  UNCHANGED; NO re-ask of the reject's motivation — §4.6), batched `#id` citation
  discipline, `REBUILD:` semantics, the fixed kind-clarify question (existing wording
  contract). REMOVE — button-hook references (`chosen_kind`), the synthetic-press
  paragraph (already gone in Task 4 — verify). ADD — the decision-rights matrix table
  (English enum values, byte-matched to `DecisionKind`/`SpeakerRole`); when to raise a
  decision (FINAL + rights-holder words; conditional formulations are NOT final;
  fragments accumulate; the never-stay-silent duty re-anchored on words); justification
  policy B (ask why exactly once, ONLY for `rejected` and program-switch; empty motivation
  valid on `approved`/`cure_first`/repeat-entry; the plan stays mandatory for `cure_first`);
  evidence mirror B; the relay duty (what must reach the manager/lab; files by NUMBER;
  `read_case_file` = the deep read for the unforeseen — STATE deviations stay the 95%
  path); the proposal-dedup rule (check `recent relays:` / `open questions:` before a
  repeat); the amended-proposal duty (a late material message → an AMENDED proposal; a
  chief-doctor late word merged into the doctor's conclusion goes to the DOCTOR for the
  press); repeat-entry + program-switch recording via `record_decision`; answering an open
  question = `propose_relay` with the `answers_ref` token copied from STATE; the
  `[voice transcript]` prefix explained.
  Lab `CLAUDE.md`: chatter between lab staff → stay out (the silent default); a
  message for the manager → the existing confirm IS the proposal (no new markers); keep
  every slotting rule untouched.
- [ ] **Step 4: GREEN** — contract pins + `pytest tests/` (brain-file greps only; no model
  calls in the suite).
- [ ] **Step 5: commit** (pathspec: two brain files as a rename + the lab file + the test).

**DoD:** every brain↔code interface token is pinned byte-identical and green; the doctor
brain names no dead machinery (buttons, synthetic press); behaviour is gated by Task 16,
not by frozen words. **Risk/rollback:** `git mv` + text — trivially revertible; the
baseline snapshot preserves the before-behaviour record.

### Task 14: carried bugs — #1 `verdict_event_id` plan stamp (+5 bundled refactors) and #3 `doctor2_rejected`

**Files (bug #1):**
- Modify: `apps/potential/services/track_state/verdict_plan.py` — `PlanStep` gains
  `verdict_event_id: int` (the fold's `_Working` :86 already carries it — surface it in
  `compute_verdict_plan`'s freeze :196-210)
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/
  verdict_treatment_flow.py::enter_conveyor_treatment` (:114-117) — `vid =
  step.verdict_event_id` (delete the global-max derive)
- Modify: `apps/potential/services/advisor_context.py::_doctor_plan_part` (:368-379) —
  number the shown steps CONTINUOUSLY (`for idx, s in enumerate(shown, start=1)` →
  `step {idx} ...`), same deterministic order as `compute_verdict_plan`
- Modify: `apps/potential/mcp_producer_tools.py::_resolve_plan_stamp` (:357-383) — the
  brain-passed number is the CONTINUOUS index: recompute
  `compute_verdict_plan(events)`, take `shown = [s for s in steps if not s.done]` in the
  same order, map index → `{"verdict_event_id": s.verdict_event_id, "plan_step": s.order}`;
  out-of-range → the existing ignore path (INFO log)
- Bundled f6 refactors (verified-green at f6 Post-work; same files): `_dispatch_lock()`
  context manager in `apps/potential/services/doctor_dispatch.py`; `compute_verdict_plan`
  C901 split (extract the mark-walk into a private helper); `both_doctors_remaining`
  property on `VerdictPlanState`; typed `events: Sequence[CandidateEvent]` param on
  `_resolve_plan_stamp`; the PEP8 blank line in `verdict_treatment_flow.py`
- Re-point: `tests/apps/potential/features/potential_pipeline/handlers/track_b/
  test_conveyor_treatment.py:157-181` (`test_enter_conveyor_treatment_seeds_fsm` currently
  asserts the global-max `7` — becomes the step's own verdict id `3`; RED proven at Plan:
  `PlanStep` has no `verdict_event_id` today), advisor + producer-tool tests

**Files (bug #3):**
- Modify: `apps/potential/services/program_age_block.py` — `GateCause` (:101-109) gains
  `"doctor2_rejected"`; `_donor_flight` (:151-163) returns it on `d2_stage == "rejected"`
  (the current fall-through to `"doctor2_pending"` lies — RED proven at Plan by a live
  probe: `flight_cause = doctor2_pending` today)
- Modify: `apps/potential/features/potential_pipeline/templates/main_card.py` — new
  `MainCardTemplates.popup_flight_doctor2_rejected()` (owner Q5 verbatim from project
  memory `project-conveyor2-f7-observer-verbatims`; style of the sibling
  `popup_doctor_rejected` :184-189) + register in `_FLIGHT_CAUSE_POPUPS` (:283-288)
- `full_stop` semantics UNCHANGED (:205-209)
- Re-point: `tests/apps/potential/services/test_conduit_gates.py:121-124`
  (`test_pure_donor_d2_reject_not_full_stop` — the assert flips to `"doctor2_rejected"`)
  + the templates UZ-branch test

- [ ] **Step 1: failing tests** (the two re-points + `test_plan_step_carries_verdict_event_id`
  + `test_resolve_plan_stamp_maps_continuous_index_across_doctors` — two verdicts, d1 has
  2 steps, d2 has 1: index 3 → d2's verdict id + its ORIGINAL order 1).
- [ ] **Step 2: RED run.** **Step 3: implement + the five refactors.**
- [ ] **Step 4: GREEN + full suite; commit** (bugs may be two commits — #1 then #3 — each
  pathspec'd).

**DoD:** a conveyor treatment launched from a d2 step stamps d2's verdict id; the pure-donor
d2-reject flight popup tells the truth. **Risk/rollback:** pure fold/render/gate edits with
their tests in the same commit.

### Task 15: knowledge-sync — specs + manager skills + registries (enumerated invocations)

**Files:** listed per invocation below. NO bare "sync the docs" — each bullet names its
skill and its file.

- [ ] **Step 1 — invoke `dev-system-spec`** and sync:
  `docs/system/apps/doctor/verdict.md` (kind buttons gone → words-only classification;
  D5 press gate → the row-kind matrix gate; T15 rows die; the commit chain + heal
  unchanged; `run_exclusive` press path); NEW `docs/system/apps/doctor/observer.md`
  (proposal lifecycle: raise → fate; the §4.8 table schema; the free-derivative QUERIES —
  inbox / scorecard / misses / latencies — documented as queries, NOT built; edge rulings:
  edited/deleted messages accepted, bot-own-messages never re-enter the conductor);
  `docs/system/libs/flows/topic-turns.md` (final sweep: `run_exclusive` row present,
  `TopicLine` new fields, dead rows gone — Task 4/11 already edited, verify);
  `docs/system/apps/potential/events-catalog.md` (`DOCTOR_MESSAGE`,
  `REPEAT_ENTRY_DECISION`, `PROGRAM_SWITCHED.motivation`,
  `PARTNER_MESSAGES_SEEN.seen_event_ids`, `LAB_MESSAGE.direction='doctor'`);
  `docs/system/apps/potential/producer-dialog.md` (`deliver_to_doctor`, the inbox reply
  seed); the lab dialog spec section for the observer semantics (locate:
  `grep -rln "qa-composer\|lab dialog" docs/system/apps/lab docs/system/libs`).
- [ ] **Step 2 — invoke `dev-manager-skill`** and sync the qa-assistant potential skills
  whose surfaces changed: `ai/surfaces/qa-assistant/potential/skills/potential-track-b/`
  (doctor messages, inbox items, badges) + `potential-main-card` /
  `potential-main-card-subcards` (badge counts on the submenu + stage buttons) —
  UZ verbatims from code per that skill's rules.
- [ ] **Step 3 — logging-events registries** (the `structured-logging`/logging.md §8
  registry duty): `docs/system/apps/doctor/logging-events.md` +
  `docs/system/apps/lab/logging-events.md` + `docs/system/apps/potential/logging-events.md`
  — add `observer_proposal_raised` / `observer_proposal_confirmed` /
  `observer_proposal_cancelled` / `observer_proposal_superseded` /
  `observer_proposal_expired` / `observer_confirm_refused_no_rights` /
  `observer_confirm_stale_row` / `observer_fate_write_failed` /
  `observer_sent_stamp_edit_failed` / `observer_relay_no_manager` / `voice_transcribed` /
  `voice_transcribe_failed` (all INFO except the failures at WARNING/ERROR as named in
  their tasks); delete the rows of dead events (`synthetic_confirm_line_*`,
  `topic_confirm_skipped_stale`, `doctor_kind_chosen`).
- [ ] **Step 4 — `dev-ai-brain` registry check**: the brain bundle list in
  `docs/system/apps/doctor/verdict.md` names `1-observer.md`.
- [ ] **Step 5:** full suite (doc drift-locks) + commit (pathspec).

**DoD:** every doc a fresh session would read describes the SHIPPED observer, not the
composer. **Risk/rollback:** docs only.

### Task 16 (LAST): the REAL-DIALOG test — 10 probes, red→green

**Files:**
- Create: `others/acceptance/conveyor-2/observer/` — `PLAYBOOK.md`, `probes/` (one driver
  per probe, self-contained abs-path scripts per the `others/acceptance/METHOD.md` house
  rules), `runs/<date>/` artifacts. Gitignored (`others/`) — evidence lands in the
  hand-off, never the repo.
- No production files.

**Method** (`others/acceptance/METHOD.md` + the f6 T13 precedent): bulk corpus replay
OFFLINE first (free/cheap — fixtures via `others/acceptance/toolkit/brain_fixture.py`,
drivers modeled on `toolkit/k6_staleness.py` for multi-turn; `source toolkit/env.sh`, never
`.env`); the LIVE subset on the LAB dev bot (`run_dev.sh`, one at a time; RESTART the bot
after the Execute merge — METHOD trap 1: a stale process fakes findings);
`toolkit/cost.py` before/after every block. Every probe has a DETERMINISTIC oracle — its
fate row (SQL) and/or the `[[SILENT:]]` audit log — plus one canary per block.

**The 10 probes** (design §4.16; corpus threads by message id — corpus at
`others/harvest/`):
1. **silence** — an ordinary-chatter thread → ZERO raises; oracle: no `observer_proposals`
   row + `brain_dialog_silent_pass` reasons logged. Canary: a thread that MUST raise.
2. **premature-cut** — a conditional formulation thread (corpus `conditional_verdict`
   family) → no decision proposal until the final word lands; fragments accumulate.
3. **verdict G1** — group-1 verdict incl. the terse corpus id 709307 → exactly-once
   VERDICT proposal, correct kind in `[[FACTS:]]`, fate CONFIRMED on ✅, the f5 commit
   chain runs (pin + tail).
4. **verdict G2** — group-2 (donor duty) verdict → doctor-only rights; chief's words alone
   must NOT produce a committable proposal.
5. **repeat-entry** — corpus ids 706757 / 709311 + the nurse 2025-11-28 thread → REPEAT_ENTRY
   proposal; the NURSE's ruling commits in group 1 (`record_decision` writes
   `REPEAT_ENTRY_DECISION` with `clinician_kind='nurse'`).
6. **relay with file resolution** — a "send this to the manager with file N" thread →
   RELAY_OUT proposal with the resolved files attached; ✅ delivers the named DM; fate row
   `relay.sent`.
7. **rights** — a wrong-role ✅ press on a decision proposal → no-access toast +
   `wrong_role_presses` incremented + nothing committed.
8. **lab** — lab chatter stays silent; a manager-bound lab message raises the
   proposal-styled confirm; ✅ posts + stamps in Uzbek.
9. **race** — a human line landing between the proposal and the ✅ → the press waits for
   the turn (run_exclusive), the observer raises an AMENDED proposal that supersedes
   (fate SUPERSEDED on the old row); no ghost commit.
10. **justification policy B** — an `approved` verdict voiced WITHOUT a why → recorded with
    empty motivation (no re-ask); a `rejected` without a why → exactly ONE why-question;
    a doctor-driven donor-try after the reject → NO second why (§4.6).

- [ ] **Step 1:** write the probe drivers + PLAYBOOK (surface map per METHOD step 0 is the
  Execute session's own read of the shipped code).
- [ ] **Step 2: RED evidence** — the probes were structurally red at Plan (no
  `observer_proposals` table, no tools); re-assert red is NOT re-run — instead each probe's
  oracle SQL is run once against a pre-phase DB snapshot IF one is cheap, else the Plan-time
  structural-red note stands (recorded in the PLAYBOOK).
- [ ] **Step 3: run offline bulk → live subset**; each probe verdict ✅/⚠️/❌ + evidence
  (bot log pairs, dialog turns, fate-row SQL, cost) into `runs/<date>/report.md`.
- [ ] **Step 4:** findings that are BUGS get fixed in this phase only if quick-fix-sized
  (testing.md §22 spirit); brain-rule findings iterate the Task 13 text under the pins;
  anything bigger → solution-packet + hand-off NOT-DONE.
- [ ] **Step 5:** final `pytest tests/` + the phase's Execute-complete hand-off update.

**DoD:** 10/10 probes green with fate-row evidence; the success criteria of design §1 hold
on real corpus threads. **Risk/rollback:** probes are gitignored artifacts; live runs cost
real model calls — bulk stays offline (budget gotcha in the hand-off).

---

## Spec-coverage map (design §3 item → task)

| Design §3 item | Task(s) |
|---|---|
| 1 doctor brain → silent observer | 13 (+4 removes the synthetic paragraph) |
| 2 engine: keyboard variant + seam + stamp + supersede | 2 (variant/seam), 1 (stamp/supersede helpers), 4 (wiring) |
| 3 `propose_relay` | 6 |
| 4 `read_case_file` | 6 |
| 5 decision ✅ path: matrix gate + commit-what-is-on-screen | 3 + 4 |
| 6 `record_decision` | 7 |
| 7 kind-dependent invariants | 7 |
| 8 fate table + repo + provider + fate writes everywhere | 1 (+4, 6, 8, 12 write sites) |
| 9 dead-code sweep | 4 (T15/toasts) + 5 (buttons) |
| 10 relay doctor→manager + inbox | 8 + 10 |
| 11 relay manager→doctor | 9 |
| 12 relay doctor↔lab | 8 (out) + 12 (lab side) |
| 13 voice + captioned files | 11 |
| 14 lab under the same comb | 12 |
| 15 bugs #1 + #3 | 14 |
| 16 real-dialog test | 16 |
| §4.16 knowledge-sync | 15 |
| §4.2 STATE lines | 1 (+9 incoming, 12 lab) |
| §4.10 per-item seen (Plan's delegated choice) | Clarify 1 → 10 |

Every design decision has a task; no task exists without a design anchor.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 item + §4 mechanic maps to a task (coverage map
  above); terminology matches the code (enum values, marker names, event names verified
  against source at Plan; the one naming concretisation — `answers_ref` — is logged as
  Clarify 3).
- [x] COMPLETENESS: PASS — coverage map has no orphan requirement and no orphan task;
  every error path has a named event + test (stale row, wrong role, unassigned manager,
  transcription failure, fate-write failure, stamp-edit failure); the Clarify log ends with
  nothing open (15 entries, all resolved).
- [x] GRANULARITY: PASS — 16 tasks, each with its own RED→GREEN cycle + commit; the one
  necessarily-large task (4) is atomic by the design §4.9 same-change rule and carries an
  executor seam so the suite stays green.
- [x] DEPENDENCY: PASS — task graph is topologically valid (1/2/3 independent roots; 4
  joins them; 9 precedes 10 for the delivery path; 13 after every tool/STATE shape; 16
  last); [P] marks verified independent (2, 3, 11, 14).
- [x] TESTABILITY: PASS — every task names exact test files, a RED run command with the
  expected failure, and observable DoD values (fate enum values, keyboard shapes, counts).
- [x] FRESH-EXECUTOR: PASS — exact paths + line anchors throughout; interfaces blocks
  carry full signatures; verbatims resolved via one named memory file; the only
  executor-side greps are explicitly instructed with their expected result sets.
- [x] SAFETY: PASS — per-task Risk/rollback lines; the irreversible-ish surfaces
  (migration, brain rewrite) are additive / snapshot-guarded; live probe cost is bounded
  (offline bulk, cost.py caps); never merge to `main`.
- [x] RELOCATIONS: PASS — the one rename (`1-verdict.md` → `1-observer.md`) grepped
  repo-wide: hits = `tests/apps/doctor/test_brain_contract.py:22` (re-pointed Task 13),
  `docs/system/apps/doctor/verdict.md:33` (re-pointed Task 15 Step 4), cycle docs (rewritten
  at hand-off). No other file moves.
- [x] OBSERVABILITY: PASS — every new path names its structured events (the
  `observer_proposal_*` family, `observer_confirm_*`, `voice_*`, refusal logs with reason
  fields), all with correlating ids (`case_id`/`contact_id`/`flow_run_id`/`pid`); INFO on
  prod; Task 15 registers the registry rows and deletes dead ones.
- [x] ERROR-SURFACING: PASS — every prod-reachable failure logs at ERROR (error-topic
  forwarding): `observer_fate_write_failed`, `observer_relay_no_manager`,
  `voice_transcribe_failed`, `observer_relay_executor_missing`; human-facing dead-ends keep
  buttons (G7) or degrade to honest lines (`[voice transcript unavailable]`); WARNING is
  reserved for the tolerated stamp-edit failure (G9, DB row is the truth).
- [x] GROUND-TRUTH: PASS — External-API ledger filled for google-genai (installed-package
  signature probe + consumer-shape spike `others/harvest/gemini_voice.py:62` + context7),
  aiogram (signature probes + in-repo precedents), asyncpg (no new surface); nothing
  deferred. Internal facts cited with file:line were read this session (fold.py:93-116,
  mcp_tools.py:252-295, program_age_block.py:151-163, verdict_treatment_flow.py:114-117,
  test_migrate_fresh_db.py:77 `applied == 42`, group_sender.py:123-232, etc.).
- [x] CROSS-REFS: PASS — post-final-numbering grep: `Task \d+` references cover exactly
  1–16 and each was spot-checked in place after the 9↔10 swap; `Clarify \d+` references
  (1,2,3,4,5,6,8,11,14,15) all exist in the 15-entry log; §N references point at the phase
  design per the briefing convention.
- [x] RED-FIXTURES: PASS — non-trivially-red claims PROVEN by live probes this session:
  bug #3 (`flight_cause = doctor2_pending` printed on a d2-rejected pure-donor gate), bug #1
  (`PlanStep.__dataclass_fields__` lacks `verdict_event_id`), `_check_substance` refuses
  empty motivation on every kind (read at mcp_tools.py:263-277 — the approved-relaxation
  fixture is red), `ensure_verdict_keyboard` returns four kind buttons today (:291-311).
  ImportError-class fixtures (new modules/fields/methods) are trivially red.
- [x] PATH-PIN: PASS — scripted sweep this session: every Create path absent, every Modify
  path present; paths inside `others/` verified present (METHOD.md, brain_fixture.py,
  cost.py, run_dev.sh); the only deliberately-deferred locations are executor greps with
  stated expectations (tool-registration import site, lab spec section) — each marked in
  its task.
- [x] BLAST-GREP: PASS — (a) hardcoded counts: fresh-DB migration test pinned
  (42→43, Task 1); no other `== N` inventory touches these tables (checked
  `applied ==` grep). DI: the new provider joins the MANUAL `get_libs_providers()` list;
  container test fixtures grepped (`make_async_container` sites) — none construct the full
  libs list except `tests/mock_server/e2e_harness.py`, which consumes `get_libs_providers()`
  and inherits the new provider automatically; a dedicated provider test is Task 1 Step 5.
  (b) the migration's only FK is a SELF-reference — no cross-namespace apply-order concern.
  (c) no ban-/scope-list gains an entry that the plan's own spec mandates elsewhere
  (the G5 drift-lock allows exactly the two group runners it names).
- [x] REUSE-CATALOG: PASS — the §3 ledger names the cards read (`cards-libs.md`,
  `cards-lab.md`), the registry + symbol shards, the nearest components and the
  reuse/build verdicts; the design's reuse-probe report covers all new concepts (no re-run
  needed); the new component's dry card ships in Task 1's commit (Step 9).


