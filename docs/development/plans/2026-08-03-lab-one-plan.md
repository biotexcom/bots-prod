# lab-one — PLAN

Executes `docs/development/plans/2026-08-03-lab-one-design.md` (READ IT FIRST, in
full — this plan never restates a decision, it builds one). Three merged parts by
the owner's order (2026-08-03): **PART A** girl-topic life · **PART B** fast quiet
intake · **PART C** identity hardening. Part-C evidence seed:
`docs/development/plans/2026-08-01-identity-findings-seed.md`.

Sequence is A → B → C → brains/knowledge, with a checkpoint commit after each
part. Zero-context executor: every task names exact files, the failing test, the
run command and the expected output.

---

## 1. Context briefing

**Stack.** Python 3.13 · aiogram 3.29.1 (webhook, single uvicorn worker) ·
asyncpg 0.31 over Postgres (schema `call_bot`, namespaced migrations) · Redis
(FSM + caches) · Dishka DI (APP/REQUEST) · structlog · pytest-asyncio `auto` mode
with xdist. LLM surfaces are Claude Code CLI subprocesses (`ClaudeProcessManager`),
vision is google-genai 2.10.0 on Vertex.

**Architecture of the surface being rebuilt.** `apps/lab/` is a layered project:
`features/board` (card + intake seam) · `features/dialog` (the conversational
operator) · `services/` (`lab_intake_service` orchestration, `slotting` pure
authority, `board_service`/`send_service` topic+card lifecycle, `topic_sweep_source`
the sweep adapter) · `repositories/lab_repo` (asyncpg) · `providers/` (DI). The
potential side reaches the lab ONLY through `libs/lab_link` (stdlib-only port,
drift-locked). Cross-project imports are forbidden.

**Read FIRST, before writing any code:**
1. `docs/development/plans/2026-08-03-lab-one-design.md` — §3 table maps 1:1 onto
   §4; §5 G1–G10 carry the risk fates this plan respects.
2. `docs/system/apps/lab/intake.md` + `docs/system/apps/lab/general-board.md` —
   the CURRENT behaviour truth (both are rewritten by Task 27).
3. `.claude/rules/`: `handlers.md`, `middleware.md`, `error-handling.md`,
   `logging.md`, `testing.md`, `database.md`, `timezone.md`,
   `dependency-injection.md`, `templates.md`, `architecture.md`.
4. `apps/lab/services/lab_intake_service.py` + `apps/lab/services/slotting.py` —
   `apply_slotting` and its tests are the UNTOUCHED authority.
5. `apps/lab/features/dialog/runner.py` — the conversational seam.
6. `docs/development/conveyor-5-brain-case-bank.md` C33–C40.

**Global constraints (exact values).**
- Deletion timer: quiet **5 h**, hygiene ceiling **48 h**, sweep cadence **15 min**
  (`CronTrigger(minute="*/15", timezone=TASHKENT)` — unchanged).
- Open-round idle rule stays **12 h** (`topic_sweep_source._IDLE_HOURS`).
- Dialog turn budget **6** (`apps/lab/providers/dialog.py`, was 5).
- Freshness `MAX_AGE_DAYS = 14` — untouched.
- Prefetch read concurrency: **10** (new lab semaphore); the Gemini reader's own
  `GEMINI_VISION_SEMAPHORE` stays **2** and is NOT widened (see Clarify C7).
- Cloud-session file-size refusal threshold **19 MB**; lab cloud-branch download
  timeout **180 s** (aiogram default is 30 s — verified, §3 ledger).
- Caption budget, panel counts, `MAX_ATTEMPTS=5`, `PROCESSING_DEADLINE_S=900`,
  `QUIET_WINDOW_S=3.0` — all untouched.
- Migration number: **026** in namespace `call_bot` (see Clarify C6 — the
  backlog's "021 is taken" note is stale; the namespace now runs to 025).
- All lab-facing strings are hard-UZ via `force_uz()`; every new user-facing
  string is `_t(ru, uz)` with a UZ-branch test (`templates.md` §11).

**Out of scope** (do not touch): doctor-side topics/guard/`first_turn_done`
(`engine-turn-policy` backlog row) · selfheal repair 262 · C39/C40 brain-TEXT
cures (bank vehicle) · identity-layer person table · manager/doctor vision routes'
Claude fallback · ANY deploy (big-bang stands; `master` only).

### 1a. Skill audit trail (§2)

| Skill | read / skip | why |
|---|---|---|
| `python-idioms` | READ | every line of new code — guard clauses, EAFP, no mutable defaults, `str.join`, `enumerate`, `contextlib.suppress`. |
| `error-handling-patterns` | READ | every new path has an error story; the handler matrix drives Task 8/16/17/21/24 catches; `raise … from e`; log-OR-raise. |
| `structured-logging` | READ | `logging.md` mandates 100 % behavioural capture; every new path emits `*_started`/`*_completed` with `flow_run_id`. |
| `python-testing-strategies` | READ | TDD per task; `@pytest_asyncio.fixture`, mock-at-boundary, no sleeps, parametrized edges. |
| `postgres-patterns` | READ | Task 24's migration (data fix → NOT VALID CHECK → VALIDATE), functional-index interaction, `$1` params only. |
| `telegram-features` | READ (SKILL + its `~/.claude/skills/telegram-features/references/messages.md`) | `setMessageReaction` shape, the emoji ALLOW-LIST (Clarify C1), `ReactionTypeEmoji`, reaction updates opt-in. |
| `async-python-patterns` | READ | Task 14's bounded semaphore + supervised tasks; `asyncio.shield` in `claim`; never bare `create_task`; `CancelledError` re-raise. |
| `mock-telegram-server` | READ | read for T18's then-planned `setMessageReaction` parity; the owner dropped the reaction (C15), so NO mock work is owed this phase — kept in the trail because the read happened and its rule (mock parity in the SAME phase) still binds any future Telegram method. |
| `python-layered-architecture` | READ | placement of the new pure module `apps/lab/services/slot_matcher.py` (service layer, no I/O) and the `MatchVerdict` boundary type. |
| `python-design-patterns` | READ | the matcher is a pure strategy over a rulebook; no speculative abstraction — one module, no class hierarchy. |
| `test-quality` | READ | the matcher IS complex business logic → property tests + the zero-false-accept corpus gate (Task 15). |
| `dry` (SKILL + ALL 11 `cards-*.md`) | READ | catalog check — see §3 ledger. |
| `redis-patterns` | SKIP | no new Redis data structure: the phase adds no key, no TTL, no pub/sub. `arm_delete_timer` is deliberately NOT used (design D1); the only Redis touches are the existing FSM/`RedisSessionStore` through their shipped wrappers. |
| `fastapi-patterns` | SKIP | no `api/` route is added or changed (grep: the phase's file list contains no `libs/api/**` or `apps/*/api/**`). |
| `python-performance` | SKIP | no hot path: the sweep is ≤3 indexed reads per closed-round candidate on a 15-min tick; the matcher runs once per file. Budget stated per task instead. |
| `docker-patterns` / `docker-networking-images` | SKIP | Task 21 changes NO compose service — prod already ships `telegram-bot-api` (`deployment/prod/compose.yaml:123-188,270`) and dev already ships `deployment/dev/compose.dev.yaml`; the work is a rule/doc + a boot log. |
| `tighten-types`, `try-except` | N/A at Plan | Execute-time audit skills — run on the code written (see `dev-execute`). |

No skill or rule read this session was stale or contradictory except the two
recorded in §7 (suggested improvements).

---

## 2. Norms & Safeguards

- **Naming** (dry §3 glossary): `match_perception` (build a verdict),
  `deletable_at_for` / `exchange_closed_for` (map value→value),
  `ensure_*` for guards. No abbreviations in public symbols.
- **Types (shift-left).** Every closed string set is a `StrEnum`, never `str`:
  `EscalationReason`, `DocType`, `LabTransportMode`. New in-process shapes are
  frozen `@dataclass(slots=True)`; I/O boundaries stay Pydantic. Interfaces are
  `Protocol`. Absence is `| None`, never a sentinel string. Constant collections
  are `frozenset`/`tuple`. `mypy --strict` clean, no `Any` in new signatures.
- **Errors.** New exception: `LabChannelClosedError(LookupError)` beside
  `LabNotLoadedError` in `libs/lab_link`. Narrow catches only. Every
  prod-reachable failure emits `logger.error`/`logger.exception` so
  `TelegramErrorHandler` forwards it. Degrade-never-fail catches around outbound
  Telegram include the transient-complete set
  (`TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError, TelegramServerError`).
- **Logging.** Every new flow logs `*_started` / `*_completed` (paired — the
  park-wide guard `tests/test_rule_guards_drift.py::test_flow_log_events_are_paired_started_completed`
  enforces it) at INFO with `flow_run_id` + `send_id`. New events join
  `docs/system/apps/lab/logging-events.md` AND
  `tests/apps/lab/test_logging_events.py`.
- **Ratchets (must not grow).** `tooling/dry/size-baseline.json`:
  `noqa` C901=34 · PLR0912=8 · PLR0913=55 · PLR0915=22 — no NEW suppression; an
  over-cap signature is fixed by param bundling (the shipped `_FileCtx` pattern),
  never a `# noqa`. `container.get` per-file pins
  (`tests/test_rule_guards_drift.py`): `apps/lab/features/board/handlers.py: 2`,
  `apps/lab/features/dialog/handlers.py: 9` — must stay exactly these.
- **Invariants that must never break.** `apply_slotting`'s gate order and its
  `_ACCEPT_VERDICTS` / F2-59 belt / УЗИ gate / foreign-duplicate first-gate stay
  byte-identical. `compute_primaries` remains the ONE accepted-analysis boundary
  (`tests/apps/potential/drift_locks/test_one_boundary.py`). Every lab group
  send/edit rides `GroupSender` (`tests/apps/lab/test_no_direct_group_io.py`).
  Every lab card caption edit rides `card_ops`
  (`tests/apps/lab/features/board/test_card_parse_mode_boundary.py`).
- **Commits.** One commit per task, green before commit. Message shape:
  `feat(lab-one): T<N> <what>` / `fix(lab-one): …` / `docs(lab-one): …`.
- **Test command.** `uv run pytest tests/` is the ONE canonical command for any
  done/green claim (`testing.md` §1). A narrower `-k`/subdir run is fine only
  inside a tight edit loop.

---

## 3. External-API + reuse ledgers

### 3a. External-API verification ledger (every line proven THIS session)

| Dep | Surface proven | Evidence |
|---|---|---|
| aiogram 3.29.1 | `Bot.set_message_reaction(chat_id, message_id, reaction: list[ReactionTypeUnion] | None = None, is_big: bool | None = None, request_timeout=None) -> bool`; wire method `setMessageReaction`; `ReactionTypeEmoji(type="emoji", emoji: str)` | `uv run python -c "import inspect; from aiogram import Bot; print(inspect.signature(Bot.set_message_reaction))"` + `SetMessageReaction.model_fields` |
| aiogram 3.29.1 | **Emoji ALLOW-LIST is closed and does NOT contain ✅** | `inspect.getsource(ReactionTypeEmoji)` docstring — 73 members, ❤ 👍 👎 🔥 … 😡; ✅ absent → Clarify **C1** |
| aiogram 3.29.1 | `Bot.download(file, destination, timeout: int = 30, …)` and `Bot.download_file(file_path, …, timeout: int = 30, …)`; the timeout applies ONLY to the cloud `session.stream_content` branch — `if self.session.api.is_local:` reads from disk via `aiofiles` with NO timeout and NO HTTP fallback | `.venv/…/aiogram/client/bot.py:413-500`; session `DEFAULT_TIMEOUT=60.0` is a SEPARATE constant (`client/session/base.py:45`) |
| aiogram 3.29.1 | errors: `TelegramBadRequest`/`Forbidden`/`NotFound`/`NetworkError`/`ServerError`/`RetryAfter` — the shipped degrade sets are already correct | in-repo `_RECREATE_DEGRADE`, `_TOPIC_OPEN_ERRORS` |
| aiogram 3.29.1 | session-level retry covers idempotent api methods only; `download` is NOT an api method → keeps its own stamina wrap | `libs/telegram/transient_retry.py` card + `libs/telegram/download.py` |
| google-genai 2.10.0 | `GenerateContentConfig.response_schema: dict | type | types.Schema | GenericAlias | UnionType | None`; `response_mime_type: str | None`; `response_json_schema`; `temperature`; `seed`; `thinking_config` | `types.GenerateContentConfig.model_fields` dump |
| google-genai 2.10.0 | `types.Schema` supports `enum`, `any_of`, `items`, `properties`, `required`, `property_ordering`, `nullable` → the design's enum-constrained `doc_type` is expressible | `types.Schema.model_fields` dump |
| google-genai 2.10.0 | native retry: `HttpOptions(retry_options=HttpRetryOptions(attempts, initial_delay, max_delay, exp_base, jitter, http_status_codes))`. The shipped client pins `attempts=3, http_status_codes=[408,429,500,502,503,504]` → **429 IS covered**; do NOT stack stamina on it | `libs/llm/gemini/client.py:29-33`, registry row `tests/test_rule_guards_drift.py:262` |
| google-genai 2.10.0 | GLOBAL endpoint: already in use — `Settings.gemini_location` defaults to `"global"` | `libs/core/config.py:110` → design §4.20(c) needs **no new knob** |
| claude-agent-sdk 0.2.95 | `PostToolUseHookInput` carries `hook_event_name`, `tool_name`, `tool_input: dict`, **`tool_response: Any`**, `tool_use_id` → design §4.21's assumption is TRUE at the type level | `.venv/…/claude_agent_sdk/types.py:317-325` |
| claude-agent-sdk 0.2.95 | `StopHookInput` gives `last_assistant_message` + `stop_hook_active`; block via `{"decision": "block", "reason": …}` | shipped `libs/llm/hooks/claim_guard.py` (green in prod) |
| stamina 25.2.0 / asyncpg 0.31 / pydantic 2.12.5 | versions pinned; no new surface used | `importlib.metadata.version` |
| Telegram local Bot API | prod already runs it with the shared volume + uid match | `deployment/prod/compose.yaml:123-188,270`; dev `deployment/dev/compose.dev.yaml` |

Deferred-to-Execute (flagged, never silent): **none for library surfaces.** Two
RUNTIME behaviours are probed by Tasks 1–2 before anything is built on them.

### 3b. Reuse / catalog ledger (REUSE-CATALOG gate)

Catalog checked: cards read — `SKILL.md`, `cards-lab.md`, `cards-doctor.md`,
`cards-potential.md`, `cards-libs.md`, `cards-libs-llm.md`, `cards-libs-models.md`,
`cards-libs-repositories.md`, `cards-libs-flows.md`, `cards-libs-flows-confirm.md`,
`cards-libs-telegram.md`, `cards-libs-vision.md` (all 11 shards + the skill).
Symbol shards grepped: `docs/system/dry-symbols/lab.md`, `libs.md`, `potential.md`
for `slot`, `matcher`, `reaction`, `prefetch`, `deletable`, `coverage`.
Design probe report: design §"New components/concepts" (probe run 2026-08-03) —
this plan introduces no concept the design's probe did not cover, so no re-run.

**Reused (extended, not re-invented):**
- `libs.vision.prefetch` — the card's named extension point «a second prefetching
  surface starts its own `start(...)` call site» → Task 14.
- `libs.vision.prompt` — «a new per-type perception branch is a new constant
  beside these» → Task 13 adds `LAB_PERCEPTION_PROMPT`.
- `apps.lab.services.slotting` — `apply_slotting` consumed UNCHANGED by the new
  matcher's output (`SlottingInput`).
- `libs.flows.observer_proposals` (`ProposalStateReader`) + `libs.flows.delivered_refs`
  — the unanswered-exchange predicate reads existing rows (Task 4/5).
- `libs.files.markers.file_marker_line` — the exception fork rides the SAME
  marker («new captured-file surfaces reuse the SAME marker»).
- `libs.llm.hooks.claim_guard` — the identity coverage check is one more
  guard-family check (Task 23); the lab relay-duty check reuses its
  one-retry-then-loud contract (Task 10).
- `libs.telegram.group_sender` — untouched this phase (C15 dropped the reaction);
  every lab group send/edit keeps riding it (`test_no_direct_group_io.py`).
- `apps.potential.services.track_state.primaries.compute_primaries` — the ONE
  boundary, read (never counted again) by Task 12.
- `apps.lab.features.board.card_ops` / `card_dates` — every card repaint.
- `libs.core.uzbek_latin.latinize_uzbek` — the matcher's name normalization uses
  the PURE half (no logging), per the card's «`latinize_uzbek` (pure, no logging)
  for a non-seam caller».

**Built new (no catalog neighbour — the design's probe found none):**
- `apps/lab/services/slot_matcher.py` (pure, the `slotting.py` twin).
- the closed-round deletability predicate inside `topic_sweep_source.py`.
- `CandidateLabSink.lab_channel_closed` (a new port method on the shipped seam).

**NOT merged (wrong-abstraction tripwires respected):** the burst collector
(`apps.lab.features.board.intake_batch`) stays separate from
`libs.flows.topic_turns` (recorded verdict); `lab_intake_service._download` keeps
its own body and reuses only `libs.telegram.download`'s CONSTANTS (recorded
verdict — absorbing it breaks video intake).

---

## 4. Clarify log — every ambiguity, resolved

Nothing is left open.

**C1 — the ✅ receipt emoji is NOT settable (design D8 / §4.15).**
*Finding:* Telegram's `ReactionTypeEmoji` allow-list is closed and contains no ✅
(U+2705). Evidence: aiogram 3.29.1's auto-generated docstring, which mirrors the
Bot API verbatim — 73 members, ❤ 👍 👎 🔥 🥰 👏 😁 🤔 … 😡; ✅ absent.
`set_message_reaction(reaction=[ReactionTypeEmoji(emoji="✅")])` therefore returns
`Bad Request: REACTION_INVALID`. A custom-emoji ✅ needs a `custom_emoji_id` from
a premium pack explicitly allowed by chat admins — not available here.
*Resolution:* **SUPERSEDED by C15 — the receipt is dropped entirely.** Kept here
because the FACT (Telegram's allow-list is closed and has no ✅) outlives the
decision: any future «put a tick on the file» idea hits the same wall, and the
allow-list is the reason. Verified independently three ways on 2026-08-03: the
official Bot API wording quoted via search, the aiogram docs page, and the
installed aiogram 3.29.1 source — all 73 members identical, ✅ absent.

**C2 — `[[FACTS:]]` are NOT delivered on a SILENT turn (design §4.14 / G5).**
*Finding (probe, run this session):* with
`'[[FACTS: {...}]]\n[[SILENT: summary only]]'`,
`split_silent_line` returns `body='[[FACTS: …]]'` (non-empty) → `_resolve_silent_pass`
takes the `brain_dialog_silent_line_ignored` WARNING branch and returns the FACTS
line → `parse_reply_markers` strips it, leaving `body='[[SILENT: …]]'` →
`scrub_marker_fragments` empties it → the marker-only fallback
`FlowPrompts.confirm_question()` **is POSTED into the girl's topic**
(`libs/flows/brain_dialog.py:651-657, 669, 687-692`). With a BARE `[[SILENT:]]`
the engine returns `TurnOutcome.SILENT` at line 656 and `parse_reply_markers`
(line 669) never runs — the facts are dropped. **There is no shape in which the
current engine delivers FACTS on a silent turn without posting.**
*Resolution:* the summary turn does NOT go through `run_topic_turn`. Task 17 runs
it as a DIRECT one-shot on `LabDialogProcessManager` (the same session key =
the same operator, memory hot — D5 satisfied), reads the stream, parses
`[[FACTS:]]` in lab code and calls `mark_collected`. Nothing can post, because
there is no posting path — a structural guarantee instead of a contractual one.
Zero surgery on the shared engine (which doctor + manager surfaces also use).
Task 1 codifies the engine's ACTUAL behaviour as a pinned unit test so a future
session cannot re-derive the false assumption.

**C3 — the runner cannot see the parsed reply (design D3 / §4.6).**
*Finding:* `run_topic_turn(...) -> TurnOutcome` (`libs/flows/brain_dialog.py:747-755`)
— an enum, not the reply. The only parsed-reply channel is
`ObserverSeam.on_reply_posted(ReplyPosted(body, is_confirm, facts_raw, msg_ids))`,
fired at line 733 **after** the post — too late for the design's «ONE redo,
nothing posted in between», and it carries no `[[REPLY:#id]]` anchor.
*Resolution:* the DECISION (mechanical relay-duty check, one-retry-then-loud)
stands; the SEAM moves to the place that already has both halves in-turn — the
lab's existing `ClaimGuard` Stop hook. D3's objection («no channel for per-turn
context») is answered by a `ContextVar` the runner sets immediately before the
turn, carrying the open-question fact the runner already reads. Task 10 opens
with a probe proving the ContextVar reaches the hook; the probe's RED branch has
a named, already-specified fallback (loud-pass only, no redo) so Execute never
improvises.

**C4 — `contact_phones` is NOT digits-only today (design §4.22).**
*Finding:* migration `014_contact_phones_unique.sql`'s own header states
«Storage stays MIXED-format ("+998…" from the form, "998…" from ad-intake), so
dedup and the unique index both key on `regexp_replace(phone,'\D','','g')`». The
form/webapp writer stores the RAW typed string: `normalize_phones`
(`apps/call_bot/services/contact_form_service.py:196-248`) validates and moves
the ⭐ but never rewrites `p.phone`; `_phone_to_dict` (line 284-291) passes
`phone.phone` through to the RPC; the Mini App composes `dial + digits`
(`webapp/src/i18n.js:147` `dial: "+998"`, mock `webapp/src/mock.js:20`
`phone: "+998901234567"`). So a bare `CHECK (phone ~ '^[0-9]+$')` would turn the
next manager card-save into a hard INSERT failure — exactly the trap 014(c)'s
comment warns about.
*Resolution:* Task 24 ships the wall in THREE ordered statements inside one
migration: (a) `CREATE OR REPLACE call_bot.replace_contact_phones` normalizing
`phone` to digits in the SOLE writer (and `move_to_trash`'s trash INSERT likewise),
(b) the data-fix `UPDATE`, (c) `ADD CONSTRAINT … NOT VALID` + `VALIDATE`. (a)
MUST land with (b)+(c) or the CHECK breaks a live flow. The existing digit-keyed
UNIQUE index `uq_contact_phones_contact_digits` makes (b) collision-safe by
construction: the key is ALREADY the digits, so collapsing `+998X`→`998X` cannot
create a new duplicate.

**C5 — `FileCategory` and vision `doc_type` are two different vocabularies.**
The glance label (`libs/models/enums.py:78-92` — 8 members, no `selfie`, no
`document`) drives `_ANALYSIS_ARM`; the eye's `doc_type` is the canonical
10-token set (`analysis_form|conclusion|ultrasound_video|passport|selfie|receipt|screenshot|document|other|unreadable`,
drift-locked in `tests/libs/vision/test_doc_type_vocabulary.py`). The matcher
routes on **doc_type**, typed as a new `DocType` StrEnum mirroring that set —
never on `FileCategory`, never a bare `str`.

**C6 — migration number.** The backlog/hand-off gotcha «021 is TAKEN by an
undeployed one» is STALE: `db/migrations/call_bot/` now runs 001…025 (24 files,
018 never existed). The free number is **026**. Do not reuse the 018 gap — the
runner applies in filename order on a fresh DB. Fresh-DB count test
`tests/libs/test_migrate_fresh_db.py:77` asserts `applied == 55`
(24 call_bot + 6 potential + 11 lab + 11 conduit + 3 doctor) → becomes **56**.

**C7 — read concurrency: two semaphores, deliberately.** The lab prefetch cap
(new, 10) bounds how many lab reads are IN FLIGHT; `GEMINI_VISION_SEMAPHORE`
(2, module-level in `libs/vision/gemini_reader.py`) bounds concurrent HTTP calls
across ALL surfaces and is shared with the classifier. Widening the inner one
would change manager/doctor behaviour — out of scope. A 30-file pack therefore
drains at 2 concurrent HTTP reads; the lab cap exists to bound queued task
objects and to make the belt explicit (design §4.20a). Recorded so nobody
"optimizes" by widening the shared one.

**C8 — `BoardTemplates.could_not_process` may die entirely.** The 29-site grep in
the design counts DIFFERENT symbols (`FlowPrompts.brain_could_not_process` in
`libs/templates/flows.py`, the potential producer dialog, `text_input_cli`).
`BoardTemplates.could_not_process` (`apps/lab/features/board/templates.py`) has
exactly 3 consumers, all lab: the service, `test_intake_render.py`,
`test_templates.py`, `test_lab_intake_service.py`. It dies with Task 16.

**C9 — the file-length allowlist may go stale.** `apps/lab/services/lab_intake_service.py`
(1657 lines) is the ONLY entry in `tooling/dry/size-baseline.json:file_length_allowlist`.
Task 16's deletions (`_run_operator`, `_build_prompt`, `final_check` ≈ 190 lines)
plus Task 17's replacement may bring it under the 1000-line cap, which makes
`tests/tooling/dry/test_size_ratchets.py::test_allowlist_entries_still_violate`
go RED (shrink-only hygiene). Task 16 ends with the explicit check + `check.sh --shrink`.

**C10 — `perception_prompt_for` signature change is backwards-safe.**
`tests/libs/vision/test_perception_contract.py:47-50` calls it with ONE positional
arg. Task 13 adds `surface` as a keyword parameter WITH a default, so that test
stays green untouched; the new lab constant JOINS
`test_doc_type_vocabulary.py::test_perception_prompts_stay_inside_the_canonical_vocabulary`'s
walked tuple (today it walks only IMAGE + VIDEO — a new prompt would be unguarded).

**C11 — `_report_accepted` already fires the primaries boundary.** The matcher
path calls the UNCHANGED `record()`, so `analysis_accepted` keeps flowing to the
sink and `compute_primaries` keeps working. Task 12's wall reads that same fold.

**C12 — the 48 h ceiling fires on `closed_at`, the 5 h clock on activity.** Both
are computed per tick; a message at t+47 h resets the 5 h clock but NOT the
ceiling, so the topic still dies at t+48 h. That is the design's stated intent
(hygiene ceiling), recorded here because the two clocks read different columns.

**C13 — `lab_channel_closed` fires on BOTH deletion paths.** Design §4.3 is
explicit; the plan does not gate it on which clock won.

**C15 — the arrival receipt is DROPPED entirely (owner 2026-08-03, supersedes D8
and the receipt half of §4.15).** After C1 surfaced that ✅ is unsettable, the
owner reviewed what the receipt actually buys and ruled: «оставляем без реакции,
только реплай если что-то не так — дубликат и так далее — и удалить все старые
положительные шаблоны реплаев». Reasons on record, so nobody reopens it:
(a) the receipt only covers the few seconds between the drop and the card tick,
and after this phase that window is seconds;
(b) through `GroupSender` it costs a share of the group's ~20-actions/minute
budget (the sender drains 18, sends and edits SHARED —
`libs/telegram/group_sender.py:4-10,48`), so a 30-file pack would spend ~1.7
minutes of budget and the receipt would land AFTER the tick it was meant to
precede — self-defeating;
(c) bypassing the sender is possible (the `test_no_direct_group_io.py` regex
covers only send/edit/pin/topic) but Telegram publishes no per-method reaction
limit — only «20 messages per minute in a group» plus dynamic 429s — so it would
be an unmeasured bet.
*Consequence:* T18 becomes a DELETION task. No reaction anywhere, and the two
POSITIVE reply templates die with it — an accepted file produces nothing at all.
The four visible outcomes the lab can still see are: silence + a card tick
(happy path) · one code status line for a certain rejection · one brain reply for
an exception · one dead-letter line after 5 failed attempts.

**C14 — no new DI keys for the matcher.** `slot_matcher` is a pure module
imported by `lab_intake_service`; no provider, no container edit → the BLAST-GREP
container-graph item is N/A for it. The only DI touches are Task 14 (inject the
already-provided `VisionPrefetchService` into `LabIntakeService`) and Task 16
(delete the intake `ClaudeProcessManager` construction from
`apps/lab/providers/intake.py`), both inside existing provider files.

---

## 5. Task graph

Order is by dependency. `[P]` = independent of its neighbours, may be reordered.

```
PART A   T1 T2 (probes, first)
         T3 → T4 → T5 → T6 → T7 → T8
         T9 [P]   T10   T11 [P]   T12 [P]
         ── CHECKPOINT A ──
PART B   T13 → T14
         T15 → T16 → T17
         T18 [P]  T19  T20  T21 [P]  T22 [P]
         ── CHECKPOINT B ──
PART C   T23 [P]  T24 [P]
         ── CHECKPOINT C ──
BRAINS   T25   T26 [P]
KNOW     T27 → T28 → T29
```

---

## 6. Tasks

Every task: **Files** · **Interfaces** · **TDD steps** · **DoD** · **Risk/rollback**.
Commit command is always
`git add -A && git commit -m "<message>"` after a green run.

---

### T1 — Pin the engine's actual SILENT/FACTS behaviour (probe → regression lock)

Closes the design's first named unverified assumption (§4.14 / G5). The probe was
already run this session and came back RED for the design's shape (Clarify C2);
this task turns that finding into a permanent lock so no future session re-derives
it.

**Files:** `tests/libs/flows/test_brain_markers_silent_contract.py` (NEW).

**Interfaces:** consumes `libs.flows.brain_markers.split_silent_line`,
`parse_reply_markers`. Produces nothing (test-only).

**TDD steps:**
1. Write the test in full:

```python
"""The engine's SILENT contract, pinned (lab-one Clarify C2).

A `[[FACTS:]]` line does NOT survive a silent turn: with a bare
`[[SILENT:]]` the engine returns before `parse_reply_markers` ever runs, and
with FACTS+SILENT the facts line reads as a BODY, so the turn posts. Any
flow that needs facts without posting must NOT ride `run_topic_turn`.
"""

from __future__ import annotations

from libs.flows.brain_markers import parse_reply_markers, split_silent_line

_FACTS = (
    '[[FACTS: {"kind": "collected_summary", "composed_ru": "R", '
    '"composed_uz": "U"}]]'
)


def test_a_bare_silent_reply_has_an_empty_body() -> None:
    body, reason = split_silent_line("[[SILENT: nothing to say]]")
    assert body == ""
    assert reason == "nothing to say"


def test_facts_plus_silent_leaves_a_NON_empty_body() -> None:
    # The non-empty body is what makes the engine treat the turn as a POST.
    body, reason = split_silent_line(f"{_FACTS}\n[[SILENT: summary only]]")
    assert body.strip() == _FACTS
    assert reason == "summary only"


def test_facts_are_readable_only_by_parsing_the_raw_text() -> None:
    parsed = parse_reply_markers(f"{_FACTS}\n[[SILENT: summary only]]")
    assert parsed.facts is not None
    assert '"collected_summary"' in parsed.facts
    # …and the leftover body is the SILENT marker itself, which the display
    # path scrubs to empty — the reason a marker-only reply falls back to a
    # posted question instead of staying silent.
    assert parsed.body.strip() == "[[SILENT: summary only]]"
```

2. Run: `uv run pytest tests/libs/flows/test_brain_markers_silent_contract.py -q`
   → **expect PASS immediately** (this pins EXISTING behaviour; it is not a
   red-then-green fixture — see the RED-FIXTURES note in the Self-verify block).
3. Commit: `test(lab-one): T1 pin the engine SILENT/FACTS contract (Clarify C2)`.

**DoD:** 3 tests green. Running `uv run pytest tests/libs/flows/ -q` prints
`3 passed` for this file. The docstring names Clarify C2 so the next reader finds
the reasoning.

**Risk/rollback:** none (test-only). Rollback = delete the file.

---

### T2 — Probe: does PostToolUse deliver the tool RESULT at runtime?

The SDK TYPE carries `tool_response: Any`
(`.venv/…/claude_agent_sdk/types.py:317-325`) — Task 23 depends on the CLI
actually SENDING it. Verify before building.

**Files:** `others/probe_post_tool_use_payload.py` (throwaway, gitignored —
`CLAUDE.md` throwaway rule).

**Interfaces:** none exported.

**TDD steps:**
1. Write a probe that constructs a `ClaudeProcessManager` against a scratch brain
   dir with ONE trivial in-process MCP tool that returns a known string, wires a
   `PostToolUse` `HookMatcher` recording `input_data.get("tool_response")` into a
   module list, runs one turn that must call the tool, and prints the captured
   payload keys plus the recorded response.
2. Run: `uv run python others/probe_post_tool_use_payload.py`.
3. **Expected output (GREEN branch):** a line
   `tool_response present: True keys=[…]` containing the tool's returned text.
4. **RED branch (the field is absent or empty):** record the result verbatim in
   the hand-off and build Task 23 on its stated fallback — the check moves to the
   engine's outcome seam, reading the tool's RESULT from `ToolSignals` instead
   (design §4.21 names this fallback explicitly: «if not, the same check runs at
   the engine's outcome seam with identical semantics»).
5. No commit (the probe file lives in gitignored `others/`); the RESULT is
   recorded in the Task 23 body and in the hand-off.

**DoD:** the probe printed one of the two branches and Task 23's implementation
branch is chosen in writing before Task 23 starts.

**Risk/rollback:** the probe spawns one real Claude CLI turn — a few seconds of
the shared rate limit (`claude-budget.md`). Acceptable: it is one turn and it
prevents building a guard on an unproven channel.

---

### T3 — The message clock: five `touch_activity` sites + drift-lock

Design §4.1 «Timer resets». Today `last_activity_at` is touched only by
`open_topic` (and implicitly by `apply_to_snapshot` / `_transition`), so a
message-driven timer would be wrong on arrival.

**Files:**
- `apps/lab/features/dialog/handlers.py` (`on_lab_dialog_text`, after the
  accept-check, before `conductor.submit`)
- `apps/lab/services/lab_intake_service.py` (`journal_drop`)
- `apps/lab/services/board_service.py` (`deliver_message`, after `_post`)
- `apps/lab/features/dialog/handlers.py` (`_commit_lab_verdict`, on the ✅ commit)
- `apps/lab/providers/confirm_deps.py` (`LabConfirmDeps` gains `repo: LabRepository`
  — the handler is AT its 5-dep cap, so the repo rides the existing bundle key;
  this keeps the `container.get` ratchet for that file at exactly 9)
- `apps/lab/services/board_service.py` (`open_topic` — SHIPPED, unchanged)
- `tests/apps/lab/test_activity_touch_points.py` (NEW drift-lock)
- `tests/apps/lab/providers/test_lab_providers.py` (the bundle gains a key)

**Interfaces:** consumes the shipped `LabRepository.touch_activity(send_id)`
(`apps/lab/repositories/lab_repo.py:191-194`). Produces nothing new.

**TDD steps:**
1. Write the drift-lock FIRST — a source-grep (per `testing.md` §27: source-grep,
   never aiogram introspection):

```python
"""lab-one §4.1: the deletion timer is the MESSAGE clock, so every ingress
touches `last_activity_at`. A new ingress that forgets it silently shortens a
live girl's channel — this lock enumerates the sites."""

from __future__ import annotations

from pathlib import Path

_SITES: tuple[tuple[str, str], ...] = (
    ("apps/lab/services/board_service.py", "open_topic"),
    ("apps/lab/services/board_service.py", "deliver_message"),
    ("apps/lab/services/lab_intake_service.py", "journal_drop"),
    ("apps/lab/features/dialog/handlers.py", "on_lab_dialog_text"),
    ("apps/lab/features/dialog/handlers.py", "_commit_lab_verdict"),
)


def _body(path: str, func: str) -> str:
    text = Path(path).read_text(encoding="utf-8")
    start = text.index(f"def {func}(")
    nxt = text.find("\nasync def ", start + 1), text.find("\n    async def ", start + 1)
    end = min((i for i in (*nxt, len(text)) if i > 0), default=len(text))
    return text[start:end]


def test_every_ingress_touches_the_activity_clock() -> None:
    missing = [
        f"{path}::{func}"
        for path, func in _SITES
        if "touch_activity" not in _body(path, func)
    ]
    assert missing == [], (
        "lab-one §4.1: these ingress sites no longer touch last_activity_at — "
        "the 5h deletion clock would run while the room is alive: " + str(missing)
    )
```

2. Run: `uv run pytest tests/apps/lab/test_activity_touch_points.py -q`
   → **expect FAIL**, listing the four sites that do not yet call it
   (`board_service.py::deliver_message`, `lab_intake_service.py::journal_drop`,
   `dialog/handlers.py::on_lab_dialog_text`, `dialog/handlers.py::_commit_lab_verdict`).
3. Implement: one `await repo.touch_activity(send_id)` per site. In
   `on_lab_dialog_text` the repo is already injected (`repo: FromDishka[LabRepository]`)
   and the send is already fetched — reuse it, do NOT add a second query
   (change `if await repo.by_thread(thread_id) is None: return` to bind the send
   and touch it). In `_commit_lab_verdict` add `repo` to the existing
   `LabConfirmDeps` bundle (the arg cap is already bundled there — do NOT add a
   6th `FromDishka` to the handler).
4. Run again → **expect PASS**.
5. Run `uv run pytest tests/apps/lab/ -q` → expect no regression.
6. Commit: `feat(lab-one): T3 last_activity_at is the message clock (§4.1)`.

**DoD:** the drift-lock passes; a live `on_lab_dialog_text` bumps the row
(assert in an existing dialog handler test that `touch_activity` was awaited).
`apps/lab/features/dialog/handlers.py`'s `container.get` count is unchanged (2/9
ratchet respected — `LabConfirmDeps` is a `FromDishka` key, not a `container.get`).

**Risk/rollback:** an extra 1-statement UPDATE per ingress (sub-millisecond).
Rollback: revert the commit — the sweep then reverts to the shipped 12 h rule for
open rounds and never fires for closed ones (Task 5 is not yet in).

---

### T4 — Three additive read methods for the predicate

Design §4.1 needs three facts the repos do not expose yet.

**Files:**
- `apps/lab/repositories/lab_repo.py` — `closing_event_at(send_id) -> datetime | None`
- `libs/flows/delivered_refs.py` — `DeliveredRefsRepo.latest_manager_msg_at(chat_id, thread_id) -> datetime | None`
- `libs/flows/observer_proposals.py` — `ObserverProposalsRepo.latest_confirmed_relay_at(chat_id, thread_id) -> datetime | None`
- `libs/flows/observer_protocols.py` — add the new reader to `ProposalStateReader`
- `tests/apps/lab/repositories/test_lab_repo.py`, `tests/libs/flows/test_delivered_refs.py`,
  `tests/libs/flows/test_observer_proposals.py` (extend each)

**Interfaces:**
```python
# apps/lab/repositories/lab_repo.py
async def closing_event_at(self, send_id: int) -> datetime | None:
    """The NEWEST closing event's created_at — COLLECTED / CANCELLED / NO_SHOW —
    or None while the round is open. The lab-one §4.1 `closed_at`; the
    `card_dates_for` pattern (one indexed lab_events lookup)."""

# libs/flows/delivered_refs.py
async def latest_manager_msg_at(self, chat_id: int, thread_id: int | None) -> datetime | None:
    """The newest MANAGER_MSG delivery into this thread — the «manager is
    waiting on the lab» half of the unanswered-exchange predicate."""

# libs/flows/observer_proposals.py
async def latest_confirmed_relay_at(self, chat_id: int, thread_id: int | None) -> datetime | None:
    """The newest CONFIRMED/EDITED_CONFIRMED relay fate of this thread."""
```

**TDD steps:**
1. Write repo tests against the real test DB (`testing.md` §11): seed a send with
   `no_show` + `cancelled` events at known instants and assert `closing_event_at`
   returns the NEWEST; assert `None` for an open round. Seed two `delivered_refs`
   rows and two proposal fates likewise.
2. Run the three test files → **expect FAIL** with `AttributeError: 'LabRepository'
   object has no attribute 'closing_event_at'` (and the two siblings).
3. Implement. SQL shapes — `$n` params only, no interpolation of values:
   - `closing_event_at`: `SELECT created_at FROM call_bot.lab_events WHERE send_id=$1 AND event_type IN ('collected','cancelled','no_show') ORDER BY id DESC LIMIT 1` (rides the shipped `(send_id, created_at)` index).
   - `latest_manager_msg_at`: reuse `recent_manager_senders`'s TWO thread-WHERE
     variants verbatim (the planner cannot probe the thread index past `chat_id`
     for `IS NOT DISTINCT FROM` — EXPLAIN-proven, documented at
     `libs/flows/delivered_refs.py:117-121`). `SELECT created_at … WHERE chat_id=$1 AND {thread_where} AND kind=$2 ORDER BY created_at DESC, message_id DESC LIMIT 1`.
   - `latest_confirmed_relay_at`: `… WHERE {_TOPIC_WHERE} AND relay IS NOT NULL AND fate IN ($3,$4) ORDER BY id DESC LIMIT 1` returning `fate_at`.
4. Add `latest_confirmed_relay_at` to the `ProposalStateReader` Protocol; the
   structural-conformance test in `tests/libs/flows/` already asserts the repo
   satisfies every slice — it stays green because the repo implements it.
5. Run → **expect PASS**. Then `uv run pytest tests/libs/flows/ tests/apps/lab/repositories/ -q`.
6. Commit: `feat(lab-one): T4 additive readers for the deletion predicate (§4.1)`.

**DoD:** three methods, each with a happy + an empty-case test. No new index is
needed (each rides a shipped one — state that in the docstring).

**Risk/rollback:** additive reads only; revert the commit.

---

### T5 — The closed-round deletability predicate

Design §4.1. `LabOverdueTopicSource.overdue` grows a second arm; the OPEN-round
12 h rule stays byte-identical.

**Files:** `apps/lab/services/topic_sweep_source.py`,
`apps/lab/repositories/lab_repo.py` (`overdue_topics` — see the AMENDED note
below), `apps/lab/providers/lab.py` (the two new deps),
`tests/apps/lab/services/test_topic_sweep_source.py`,
`tests/apps/lab/repositories/test_lab_repo.py` (the widened query).

**Interfaces:**
```python
CLOSED_QUIET_HOURS: Final[int] = 5
CLOSED_CEILING_HOURS: Final[int] = 48
_IDLE_HOURS: Final[int] = 12          # UNCHANGED — open rounds

class LabOverdueTopicSource:
    def __init__(
        self,
        repo: LabRepository,
        registry: dict[int, LabConfig],
        *,
        delivered: DeliveredRefsRepo,
        proposals: ProposalStateReader,
    ) -> None: ...

    async def overdue(self, now: datetime) -> list[OverdueTopic]: ...
```

**Behaviour (exact):** for every row with `topic_thread_id IS NOT NULL`:
- `closed_at = await repo.closing_event_at(row.id)`.
- `closed_at is None` (OPEN round) → deletable iff `now - last_activity_at >= 12 h`
  — the shipped rule, unchanged.
- else (CLOSED round) → deletable iff
  `now - closed_at >= 48 h`
  **OR** (`now - max(closed_at, last_activity_at) >= 5 h` **AND** `exchange_closed`),
  where `exchange_closed` is:
  `not await proposals.open_relays(group_id, thread_id)`  **AND**
  `not (manager_at is not None and (relay_at is None or manager_at > relay_at))`
  with `manager_at = await delivered.latest_manager_msg_at(...)`,
  `relay_at = await proposals.latest_confirmed_relay_at(...)`.
- A lab not in the registry is skipped (shipped behaviour).

`overdue_topics(...)` must now return rows for BOTH clocks and keep the per-row
decision in Python — one query, no N+1 on the row scan (the ≤3 extra reads are
per CANDIDATE, a bounded set, per design §6).

**AMENDED AT EXECUTE (2026-08-03) — the single-cutoff version was WRONG twice.**
The plan said «widen the cutoff to the LOOSEST (`now - 5 h`)» and named only
`topic_sweep_source.py`. Both halves fail against the shipped query
(`lab_repo.py:255-273`):

1. **The 48 h ceiling could never fire.** The query filters on
   `last_activity_at <= cutoff` alone, so a round closed 49 h ago whose topic
   got a message 1 h ago is NOT returned — and C12 states the opposite intent
   in as many words («a message at t+47 h resets the 5 h clock but NOT the
   ceiling, so the topic still dies at t+48 h»). A chatty closed topic would
   have lived forever.
2. **No-show rounds could never be swept.** The query carries
   `AND status <> 'no_show'`, which was correct only because `mark_no_show`
   DELETED the topic on the spot. T6 removes that deletion, so from T6 onward a
   no-show topic lingers with no sweeper — the exclusion must go with it.

So T5 ALSO edits `apps/lab/repositories/lab_repo.py`: `overdue_topics` takes
TWO cutoffs and drops the status filter —

```python
async def overdue_topics(
    self, quiet_cutoff: datetime, ceiling_cutoff: datetime
) -> list[OverdueTopicRow]: ...
```
```sql
SELECT id, lab_id, topic_thread_id
FROM call_bot.lab_sends s
WHERE topic_thread_id IS NOT NULL
  AND (
    s.last_activity_at <= $1
    OR EXISTS (
      SELECT 1 FROM call_bot.lab_events e
      WHERE e.send_id = s.id
        AND e.event_type IN ('collected', 'cancelled', 'no_show')
        AND e.created_at <= $2
    )
  )
ORDER BY id
```
It stays ONE query returning a superset of candidates; the arms below decide.
The doctor's own `overdue_topics` (`apps/doctor/repositories/case_repo.py:248`)
is a DIFFERENT method on a different class — untouched.

Third consequence, same root: **`OverdueTopicRow` gains `last_activity_at`.**
Today the 12 h open-round test IS the SQL cutoff, so the row never had to carry
the column. Now the query returns a superset (quiet cutoff 5 h), so the open
arm must re-test 12 h in Python and needs the value. Additive field, one extra
column in the SELECT.

`overdue()` emits EVERY registry-known candidate with `is_deletable` computed,
rather than filtering the list: the field exists for exactly this and
`TopicService.sweep` already skips a `False` item (`topic_service.py:317-318`).

**TDD steps:**
1. Write the table-driven test with a fake repo + fake readers and a frozen `now`
   (`frozen_now` per `testing.md` §16 — patch `libs.core.timezone`, never the
   naive clock). Cases, one assert each:
   `open_idle_11h_not_deletable` · `open_idle_13h_deletable` ·
   `closed_quiet_4h_not_deletable` · `closed_quiet_6h_exchange_closed_deletable` ·
   `closed_quiet_6h_open_relay_holds` ·
   `closed_quiet_6h_manager_msg_newer_than_relay_holds` ·
   `closed_49h_deletes_despite_open_relay` ·
   `closed_activity_resets_the_5h_clock` ·
   `lab_missing_from_registry_skipped`.
2. Run: `uv run pytest tests/apps/lab/services/test_topic_sweep_source.py -q`
   → **expect FAIL** (`TypeError: __init__() got an unexpected keyword argument
   'delivered'`).
3. Implement; wire the two new deps in `apps/lab/providers/lab.py` where
   `LabOverdueTopicSource` is provided (both are already APP-scope-resolvable —
   `DeliveredRefsProvider`, `ObserverProposalsProvider` are in
   `get_libs_providers()`).
4. Run → **expect PASS** (`9 passed`). Then
   `uv run pytest tests/apps/lab/ tests/libs/flows/ -q`.
5. Commit: `feat(lab-one): T5 closed-round 5h/48h deletion predicate (§4.1)`.

**DoD:** all 9 cases green; the open-round arm is provably untouched (the
`open_idle_*` cases are copied verbatim from the shipped test file).

**Risk/rollback (G1):** a predicate bug either wedges topics open (backstopped by
the 48 h ceiling) or deletes a live one (backstopped by Task 6's pre-delete
re-read). Rollback = revert; the sweep returns to the 12 h blanket rule.

---

### T6 — Closing events stop deleting; the tail's title vocabulary

Design §4.1 (the delete blocks die) + §4.2 (closed glyphs) + the race belt.

**Files:** `apps/lab/services/send_service.py` (`mark_no_show`, `cancel_send`),
`apps/lab/features/board/render.py` (`status_glyph`, `topic_title`),
`scheduled_jobs.py` (`_run_lab_topic_sweep_once` — the pre-delete re-read),
`tests/apps/lab/services/test_send_service.py`,
`tests/apps/lab/services/test_cancel_send.py`,
`tests/apps/lab/features/board/test_render.py`.

**Interfaces:**
```python
class ClosedGlyph(StrEnum):          # NEW, apps/lab/features/board/render.py
    RESCHEDULED = "📅"
    CANCELLED = "❌"
    NO_SHOW = "🔴"
    COLLECTED = "🟢"

def status_glyph(
    status: LabSendStatus, *, collected: bool, cancel_reason: str | None = None
) -> str: ...
```
`topic_title(...)` gains the same optional `cancel_reason` keyword and forwards it.

**Behaviour:** `mark_no_show` and `cancel_send` DELETE their `topic_service.delete_topic`
/ `forget_thread` / `mark_topic_swept` blocks and instead call `_rename_topic`
with the closing glyph. Board-card handling per reason is UNCHANGED (reschedule
still deletes the board card; a reasoned close keeps its tombstone; no-show keeps
its card) — only the TOPIC gains the tail.

The sweep's race belt: in `_run_lab_topic_sweep_once`'s `on_deleted` is too late —
the belt goes in `LabOverdueTopicSource.overdue`'s CLOSED arm as a second read of
`last_activity_at` immediately before yielding the item is NOT enough either
(the sweep deletes later). Put it where the delete happens: `TopicService.sweep`
already isolates per item, so add the re-read in the lab's own
`is_deletable` computation AND a final guard inside `on_deleted`'s caller —
concretely, `LabOverdueTopicSource` exposes
`async def still_deletable(self, item: OverdueTopic, now: datetime) -> bool`
and `scheduled_jobs._run_lab_topic_sweep_once` calls it inside `on_deleted`'s
sibling — **no**: `on_deleted` runs AFTER the delete. The correct, simple belt is:
`TopicService.sweep` re-checks nothing, so the lab re-reads inside `overdue`
immediately before returning the list AND the window is one sweep iteration
(sub-second). Record that residual explicitly: worst case a file landing inside
the same sub-second window loses its channel; its bytes survive (journal-first)
and the poller dead-letters loudly (G2). Do NOT add a `TopicService` parameter for
this — it would put a lab-specific branch into the shared engine.

**TDD steps:**
1. Test `mark_no_show` no longer calls `delete_topic` (assert the mock was NOT
   awaited) and DOES call `edit_forum_topic` with a title starting 🔴.
2. Test `cancel_send(reason="rescheduled")` renames to 📅 and still deletes the
   BOARD card; `reason="closed_by_manager"` renames to ❌ and keeps the tombstone.
3. Test `status_glyph` totality: parametrize every `LabSendStatus` × reason and
   assert `assert_never` coverage still holds (the existing render test's
   exhaustiveness assertion is extended, not replaced).
4. Run → **expect FAIL** (the delete assertions fail: `delete_topic` IS awaited).
5. Implement.
6. Run `uv run pytest tests/apps/lab/ -q` → expect PASS.
7. Commit: `feat(lab-one): T6 closing events keep the topic; closed glyphs (§4.1/§4.2)`.

**DoD:** no `delete_topic` call survives in `send_service.py` (grep proves it);
the four closed glyphs render; the open-round ⏳/🔵/🟢 set is byte-identical.

**Risk/rollback:** a closed topic now lingers up to 48 h — that IS the feature.
Rollback = revert; instant deletion returns.

---

### T7 — Deletion kills the whole channel

Design §4.3. Extends the sweep's `on_deleted` for CLOSED rounds only.

**Files:** `scheduled_jobs.py` (`_run_lab_topic_sweep_once::on_deleted`),
`apps/lab/features/board/card_ops.py` (a markup-only strip helper if absent),
`libs/lab_link/__init__.py` (`CandidateLabSink.lab_channel_closed`),
`apps/potential/adapters/lab_sink.py` (the adapter half),
`tests/apps/lab/services/test_topic_sweep_source.py` (or a new
`tests/apps/lab/test_topic_tail_sweep.py` — NEW, created by this task),
`tests/apps/potential/adapters/test_lab_sink.py`.

**Interfaces:**
```python
# libs/lab_link/__init__.py — CandidateLabSink gains (stdlib-only, port-safe):
async def lab_channel_closed(self, *, contact_id: int, send_id: int) -> None: ...
```
Adapter behaviour: strip the thread message's [Ответить]/[Прочитано] keyboard
(markup-only edit via the stored thread msg id) and kill the round's link tokens
(`LinkTokenService.kill_conversation`). The thread HISTORY on the card STAYS.

**Behaviour in `on_deleted`, closed rounds only (open rounds keep today's
Mavzu 🟢→🔵 repaint):**
1. board buttons die — `collected` cards get their keyboard STRIPPED
   (`edit_card_caption_raw(..., kb=None)` per the `card_ops` card's documented
   tombstone path); `no_show`/`cancelled` cards are already keyboardless (F2-40);
   NO 🔵 recreate is ever painted for a closed round.
2. `leave_claude_surface(send_id, (LabDialogProcessManager,), operator_id=0,
   capture_outcome=DialogOutcome.CANCELLED)` + clear the topic FSM state.
3. `await sink.lab_channel_closed(contact_id=…, send_id=…)`, wrapped in the
   `_report_milestone` contract (best-effort + loud).

**TDD steps:**
1. Test: a CLOSED-round deletion strips the collected card's markup, closes the
   Claude surface, and calls the sink once; an OPEN-round deletion does the
   shipped Mavzu repaint and calls NEITHER.
2. Test the potential adapter: `lab_channel_closed` edits the stored thread
   message's markup to `None` and calls `kill_conversation`; a `TelegramBadRequest`
   degrades (logged, not raised).
3. Run → **expect FAIL** (`AttributeError: … has no attribute 'lab_channel_closed'`).
4. Implement. `libs/lab_link` must stay stdlib-only — the drift-lock
   `tests/libs/doctor_link/test_port_boundary.py`'s lab twin asserts it; the new
   method takes primitives only.
5. Run `uv run pytest tests/apps/lab/ tests/apps/potential/adapters/ tests/libs/ -q`.
6. Commit: `feat(lab-one): T7 deletion kills board buttons, session and reply affordance (§4.3)`.

**DoD:** three effects proven per closed deletion; open-round path byte-identical;
the port stays stdlib-only.

**Risk/rollback:** a sink failure must never abort the sweep — it is inside
`_report_milestone`. Rollback = revert.

---

### T8 — No resurrection

Design §4.4.

**Files:** `libs/lab_link/__init__.py` (`LabChannelClosedError`),
`apps/lab/services/board_service.py` (the F-Z4a branch, lines 143-162),
`apps/potential/mcp_producer_messages.py` (`ProducerMsg.LAB_CHANNEL_CLOSED`),
`apps/potential/mcp_producer_tools.py` (`_deliver_into_lab_topic` preflight),
`tests/apps/lab/services/test_board_service.py`,
`tests/apps/lab/services/test_deliver.py`,
`tests/apps/potential/test_mcp_producer_ask_lab.py` (the `ask_lab` half),
`tests/apps/potential/test_mcp_producer_tools.py` (the `deliver_to_topic` half).

**Interfaces:**
```python
class LabChannelClosedError(LookupError):
    """Her round is CLOSED and its topic has been swept — a delivery must not
    rebuild it (lab-one §4.4). A NEW dispatch opens a fresh channel."""

LAB_CHANNEL_CLOSED = (
    "refused: her lab round is closed and its channel is gone — a new dispatch "
    "opens a fresh one; tell the manager in her words (sense: оформите "
    "направление снова)"
)
```
The refusal string is MACHINE-facing English carrying a Russian SENSE hint; the
brain composes the manager-facing wording. Never turn it into a `_t()` template.

**Behaviour:** in `deliver_message`'s `except TelegramBadRequest` / `is_thread_gone`
branch — read the send, `await repo.closing_event_at(send_id)`; not None → raise
`LabChannelClosedError`; else rebuild exactly as today (F2-32 open-round lazy
rebuild survives). Producer side: `_deliver_into_lab_topic` gains a preflight —
resolve the send and refuse with `ProducerMsg.LAB_CHANNEL_CLOSED` BEFORE any side
effect (the `_reschedule_preflight` slot), so `deliver_to_topic` and `ask_lab`
both refuse. `create_send` is untouched — a new dispatch opens a fresh topic.

**TDD steps:**
1. Test: `deliver_message` into a thread-gone CLOSED round raises
   `LabChannelClosedError` and never calls `open_topic` a second time; into a
   thread-gone OPEN round it rebuilds and redelivers ONCE (the shipped test,
   repointed to the open-round case).
2. Test: `_run_deliver_to_topic` / `_run_ask_lab` on a closed round return the
   refusal text and write NO event.
3. Run → **expect FAIL** (the closed round currently rebuilds).
4. Implement.
5. Run `uv run pytest tests/apps/lab/ tests/apps/potential/ -q`.
6. Commit: `feat(lab-one): T8 a closed lab channel is never resurrected (§4.4)`.

**DoD:** the shipped rebuild tests are repointed (not deleted) to the open-round
case; a new closed-round refusal test exists on both sides.

**Risk/rollback:** if the preflight is too eager a manager loses a legitimate
delivery — mitigated because the gate reads the SAME closing-event fact the sweep
uses. Rollback = revert.

---

### T9 [P] — Pre-arrival guard removed

Design §4.5.

**Files:** `apps/lab/features/board/handlers.py` (`on_premature_file`),
`apps/lab/features/board/templates.py` (`not_arrived_yet` DIES),
`tests/apps/lab/features/board/test_templates.py` (its case dies),
`tests/apps/lab/features/board/test_handlers.py`.

**Behaviour:** the `send is None or send.status is not ARRIVED` branch loses its
`ARRIVED` half. `send is None` still returns (plain group chatter). A file before
arrival now takes the SAME capture path and, because slotting needs ARRIVED,
routes to the conversational operator as an exception marker (the seam Task 16
builds — until then it takes the analysis arm, which is the shipped behaviour for
an ARRIVED send; sequence T9 AFTER T16 if you prefer a single-step landing, or
keep it here and accept that between T9 and T16 a pre-arrival file runs the
operator. **Chosen: run T9 AFTER T16** — see the graph note below).

> **Graph correction:** T9 depends on T16's `_fork_exception`. Execute T9
> immediately after T16, inside PART B's commit sequence, and mark PART A's
> checkpoint as covering T3–T8 + T10–T12 only.

**TDD steps:**
1. Test: a photo dropped into an `announced` girl's topic reaches
   `submit_file` (assert it was awaited) and posts NO `not_arrived_yet` reply.
2. Test: `BoardTemplates.not_arrived_yet` no longer exists
   (`assert not hasattr(BoardTemplates, "not_arrived_yet")`).
3. Run → **expect FAIL**.
4. Implement; delete the template method and its test case.
5. `grep -rn "not_arrived_yet" apps libs tests` → must print nothing.
6. Commit: `feat(lab-one): T9 files are accepted before arrival (§4.5)`.

**DoD:** grep-empty symbol; the pre-arrival file reaches capture + the exception
brain.

**Risk/rollback:** revert restores the 🔴 refusal.

---

### T10 — Relay-duty check + turn budget 6

Design §4.6 / D3, re-seated per Clarify C3.

**Files:** `apps/lab/providers/dialog.py` (the guard + `max_turns=6`),
`libs/llm/hooks/claim_guard.py` (a new check in the family),
`apps/lab/features/dialog/runner.py` (sets the per-turn ContextVar),
`tests/apps/lab/providers/test_dialog_guard.py` (NEW),
`tests/libs/llm/hooks/test_claim_guard.py` (extend).

**Step 0 — probe (BEFORE implementing).** Write
`others/probe_hook_contextvar.py`: set a `ContextVar` in the caller, run one
`ClaudeProcessManager` turn with a Stop hook that reads it, print whether the
value arrived. Run `uv run python others/probe_hook_contextvar.py`.
- **GREEN** (value arrives) → implement branch A below.
- **RED** → implement branch B below. Record which branch ran, in the code
  comment and the hand-off.

**Step 0 RESULT (run at Execute 2026-08-03): GREEN → branch A.** The Stop hook
read back the exact value the caller set (`stop hook saw: OPEN-QUESTION-7788`).
Branch B is NOT built.

**Branch A (preferred).**
```python
# libs/llm/hooks/claim_guard.py
@dataclass(frozen=True, slots=True, kw_only=True)
class RelayDutyCheck:
    """A question is OPEN and this reply answers it — the answer must ride a
    relay card, anchored, of kind relay_out→manager (lab-one §4.6)."""

    open_question_var: ContextVar[OpenQuestion | None]
    silent_retry_reason: str
    anchor_retry_reason: str
    kind_retry_reason: str
    alert_event: str
```
Three mechanical rules, evaluated only when the ContextVar carries an open
question AND the reply plausibly answers it (its `[[SELF:]]` `rests_on` names the
delivered message id):
1. silent pass / plain post with empty `travels_out` → block with
   `silent_retry_reason` («the question #<id> is open and this input answers it —
   raise the relay card»);
2. a confirm without a `[[REPLY:#id]]` anchor to the answering line → block with
   `anchor_retry_reason`;
3. `[[FACTS:]]` `kind` is not `relay_out` → recipient `manager` → block with
   `kind_retry_reason`.
One block per turn (`stop_hook_active` caps it — the shipped mechanism); a repeat
passes LOUDLY with `logger.error("lab_relay_duty_unbacked", …)` → error topic.

**Branch B (fallback).** The same three rules run in
`build_lab_batch_runner` AFTER the turn, reading the FSM's `confirm_facts` /
`confirm_body` and the `TurnOutcome`; a violation does NOT redo (the draft is
already posted) and only pages `logger.error("lab_relay_duty_unbacked", …)`.
State in the code comment that the redo half is unavailable at this seam and why.

**Turn budget:** `max_turns=5` → `6` in `apps/lab/providers/dialog.py`, with the
D9 rationale in the comment (compose ≤2 + 2 belt redos + margin 2).

**TDD steps:**
1. Unit-test the three rules against synthetic final texts + a set ContextVar:
   `open_question_silent_pass_blocks` · `open_question_confirm_without_anchor_blocks` ·
   `open_question_wrong_kind_blocks` · `open_question_correct_relay_passes` ·
   `no_open_question_never_blocks` · `second_violation_passes_loudly`
   (assert `caplog`/`capture_logs` carries `lab_relay_duty_unbacked` at ERROR).
2. Test `max_turns == 6` on the built manager.
3. Run → **expect FAIL** (`ImportError: cannot import name 'RelayDutyCheck'`).
4. Implement.
5. Run `uv run pytest tests/libs/llm/ tests/apps/lab/ -q`.
6. Commit: `feat(lab-one): T10 relay-duty check + turn budget 6 (§4.6/D9)`.

**DoD (G6):** the trigger is narrow (open question AND the reply references it);
the worst case is one wasted redo, never a blocked room; the WORDING half is
explicitly NOT mechanized (it becomes Task 26's judge grades).

**Risk/rollback:** a false-firing guard costs one redo turn per batch. Rollback =
revert; the lab keeps its shipped self-report belt alone.

---

### T11 [P] — General-thread conduct

Design §4.7.

**Files:** `libs/middleware/feature/topic_group_guard.py` (`_delete_with_hint`),
`libs/templates/topic_group.py` (`no_writing_here` replaces `write_in_girl_topic`),
`tests/libs/middleware/test_topic_group_guard.py`,
`tests/libs/templates/test_topic_group.py`.

**Interfaces:**
```python
@staticmethod
def no_writing_here() -> str:
    return _t(ru="🔴 Здесь писать запрещено", uz="🔴 Bu yerda yozish taqiqlanadi")
```
(UZ verbatim confirmed at Execute against the lab's own register; the RU half is
the owner's wording.)

**Behaviour:** the human's message is NO LONGER deleted instantly. The hint posts
FIRST, then BOTH ids ride ONE `schedule_delete(bot, chat, [msg.message_id,
reply.message_id])` at the default 3 s — the DM content-filter pattern, unified
transient rule (`middleware.md` §11). The guard still returns before any handler,
so a General file never reaches paid intake during its 3 s of life.

**Language:** the hint already rides `_t()` under `LangMiddleware`'s per-writer
contextvar, yet the owner OBSERVED a wrong language live. Add BOTH belts:
(a) a unit test driving the guard with an `uz` writer and a `ru` writer and
asserting each sees its own language; (b) a LIVE acceptance step in the hand-off
(needs a real group session — cannot be closed by code).

**TDD steps:**
1. Test: the hint is posted BEFORE the delete (assert call order on the mock) and
   both ids are passed to ONE `schedule_delete`.
2. Test: `write_in_girl_topic` is gone; `no_writing_here` returns the RU string
   under `_lang_var="ru"` and the UZ string under `_lang_var="uz"`.
3. Run → **expect FAIL**.
4. Implement; repoint the guard, delete the old symbol, repoint its tests.
5. `grep -rn "write_in_girl_topic" apps libs tests docs` → only the design/ledger
   history may mention it; no code reference survives.
6. Commit: `feat(lab-one): T11 General-thread manners — hint first, both die together (§4.7)`.

**DoD:** order + shared 3 s proven; both language branches asserted; the live
check is written into the hand-off as residual.

**Risk/rollback:** a message now lives 3 s in General. The guard's early return
still blocks handlers, so nothing paid runs. Rollback = revert.

---

### T12 [P] — Reschedule / close walled from the first accepted analysis

Design §4.8.

**Files:** `apps/potential/mcp_producer_tools.py` (`_reschedule_preflight`,
`_run_close_send`), `apps/potential/mcp_producer_messages.py`,
`tests/apps/potential/test_mcp_producer_tools.py` (both tools live here —
extend it; do not create a sibling file).

**Interfaces:**
```python
RESCHEDULE_AFTER_PRIMARIES = (
    "refused: her first analysis of this cycle is already accepted — the round "
    "completes normally; a reschedule is not available now. Tell the manager in "
    "her words."
)
CLOSE_AFTER_PRIMARIES = (
    "refused: her first analysis of this cycle is already accepted — the round "
    "completes normally; closing it is not available now. Tell the manager in "
    "her words."
)
```

**Behaviour:** both tools gain `if compute_primaries(card.events).started: return
_refuse(...)` in the PRE-FLIGHT — before `cancel_send`'s side effects, i.e. in
`_reschedule_preflight` for reschedule and immediately after the pending-verdict
seatbelt for close. The check CALLS the fold; it never counts accepted analyses
itself (`test_one_boundary.py` reds any module that so much as names
`ANALYSIS_ACCEPTED`). Before the boundary the shipped rules are untouched:
reschedule and cancel stay allowed after arrival (the owner's «пришла, но сдача
сорвалась» escape) with C34's raised reason bar + `important=true`.

**TDD steps:**
1. Test: with one `ANALYSIS_ACCEPTED` event on the card, `_run_reschedule_send`
   returns `RESCHEDULE_AFTER_PRIMARIES`, writes NO event and never calls
   `dispatcher.cancel_send`; same for `_run_close_send` with `CLOSE_AFTER_PRIMARIES`.
2. Test: with NO accepted analysis but status ARRIVED, both still succeed
   (the escape survives).
3. Run → **expect FAIL** (both currently proceed).
4. Implement.
5. Run `uv run pytest tests/apps/potential/ -q` → expect PASS, and
   `uv run pytest tests/apps/potential/drift_locks/test_one_boundary.py -q`
   → expect PASS (the fold is called, not copied).
6. Commit: `feat(lab-one): T12 reschedule/close walled from the first accepted analysis (§4.8)`.

**DoD:** four tests (two refusals, two escapes); the one-boundary drift-lock green.

**Risk/rollback:** revert restores the pre-wall behaviour.

---

### ── CHECKPOINT A ── (after T3–T8, T10–T12)

Run `uv run pytest tests/` → expect the full suite green (baseline 8766 passing
as of 2026-08-03; the count grows with the new tests). Run `/lint`. Commit
`chore(lab-one): checkpoint A — topic lifecycle green`.

---

### T13 — Lab perception contract + typed response schema

Design §4.11 (the lab contract) + §4.23 (doc_type stability).

**Files:** `libs/vision/prompt.py` (`LAB_PERCEPTION_PROMPT`, `DocType`,
`perception_prompt_for(mime, *, surface=...)`, the typed schemas),
`libs/vision/gemini_reader.py` (accept an optional `response_schema` per read),
`libs/vision/reader.py` (the port gains the optional kwarg),
`libs/vision/claude_reader.py` (accept-and-ignore, so the Protocol stays
satisfied), `tests/libs/vision/test_perception_contract.py`,
`tests/libs/vision/test_doc_type_vocabulary.py`,
`tests/libs/vision/test_gemini_reader.py`.

**Interfaces:**
```python
class DocType(StrEnum):
    """The canonical vision vocabulary — ONE home (Clarify C5)."""
    ANALYSIS_FORM = "analysis_form"
    CONCLUSION = "conclusion"
    ULTRASOUND_VIDEO = "ultrasound_video"
    PASSPORT = "passport"
    SELFIE = "selfie"
    RECEIPT = "receipt"
    SCREENSHOT = "screenshot"
    DOCUMENT = "document"
    OTHER = "other"
    UNREADABLE = "unreadable"

def perception_prompt_for(mime: str, *, surface: Surface | None = None) -> str: ...
def perception_schema_for(mime: str, *, surface: Surface | None = None) -> types.Schema: ...
```

`LAB_PERCEPTION_PROMPT` is transcription-first like the manager contract, plus the
lab-shaped typed fields the matcher consumes: `doc_type` · `patient_name` ·
`form_date` · `analyses[]` (per analysis: name-as-printed, rows
`{name, value, unit, reference, flag-as-printed}`) · `conclusion_text` /
`recommendation_text` · `names_pathology` (enum — the ONE reading-level judgment
delegated to the eye) · `blood_group` (canonical enum or absent) ·
`afc_counts_present` (bool) · `visible_text` for non-documents.

`doc_type_detail` labels get one-line definitions in the passport branch:
`booklet` = the paper booklet including international passports; `id_card` = the
plastic card. The ambiguous `international` label COLLAPSES into `booklet` at the
vocabulary level (a writer-side narrowing — no reader ever keyed on it, G4).

Residual `doc_type` instability is ACCEPTED consciously (design D7): no consumer
keys on it today; the identity search keys on passport №. This paragraph IS the
record that closes seed finding #6.

**TDD steps:**
1. Extend `test_doc_type_vocabulary.py::test_perception_prompts_stay_inside_the_canonical_vocabulary`
   to walk `LAB_PERCEPTION_PROMPT` too (add it to the tuple) — **this is the
   guard that today would leave a new prompt unchecked** (Clarify C10).
2. Add: `test_the_lab_prompt_names_every_matcher_field` — every field the matcher
   reads appears by name in the prompt; `test_the_lab_schema_constrains_doc_type_to_the_enum`
   — `perception_schema_for(..., surface=Surface.LAB_OPERATOR)` has
   `properties["doc_type"].enum == [m.value for m in DocType]`;
   `test_the_selector_keeps_its_one_positional_arg` — `perception_prompt_for("image/jpeg")`
   still resolves (backwards-safe).
3. Run → **expect FAIL** (`ImportError: cannot import name 'LAB_PERCEPTION_PROMPT'`).
4. Implement. In `gemini_reader.read`, pass `response_schema=` into
   `GenerateContentConfig` when the caller supplies one; keep
   `response_mime_type="application/json"` and `temperature=0` (the 2.5-class
   model — the Gemini-3.x «keep defaults» advice is RECORDED for the model-bump
   day, not acted on now).
5. Run `uv run pytest tests/libs/vision/ -q` → expect PASS.
6. Commit: `feat(lab-one): T13 lab perception contract + enum-constrained schema (§4.11/§4.23)`.

**DoD (G4):** `PASSPORT_FIELDS` and its three-consumer drift-lock stay
byte-identical; the new prompt is inside the canonical vocabulary; the schema
mirrors the existing JSON contract (no shape change).

**Risk/rollback:** a schema the model rejects would fail every read — mitigated
because the schema mirrors the shipped JSON shape and the reader's
`_is_blocked`/`APIError` paths already degrade to `unreadable`. Rollback = revert.

---

### T14 — Lab is the second prefetch surface + the concurrency belt

Design §4.11 + §4.20.

**Files:** `apps/lab/services/lab_intake_service.py` (`_capture_or_classify`
fires `prefetcher.start(...)`), `apps/lab/providers/intake.py` (inject
`VisionPrefetchService`), `libs/vision/prefetch.py` (the lab semaphore + a
`surface`/`prompt` seam), `tests/apps/lab/services/test_lab_intake_service.py`,
`tests/libs/vision/test_prefetch.py`.

**Interfaces:**
```python
# libs/vision/prefetch.py
LAB_PREFETCH_CONCURRENCY: Final[int] = 10

def start(
    self,
    *,
    file_id: str,
    mime: str,
    telegram_id: int,
    contact_id: int | None,
    surface: Surface = Surface.MANAGER_ANALYSES,
) -> None: ...
```
`_read` picks `perception_prompt_for(mime, surface=surface)` and passes
`surface=` through to `reader.read`, so the lab read runs the lab contract and
its `llm_usage` row is attributed to `Surface.LAB_OPERATOR`. The lab arm acquires
the module-level `asyncio.Semaphore(LAB_PREFETCH_CONCURRENCY)` around its read
(the manager arm does not — its reads are one-at-a-time by construction).

**TDD steps:**
1. Test: `_capture_or_classify` calls `prefetcher.start` exactly once per NEW
   capture with `surface=Surface.LAB_OPERATOR`, and NOT for a reused files row.
2. Test: 30 concurrent `start()` calls never exceed 10 in-flight reads (a fake
   reader counting concurrent entries; assert `max_seen <= 10`).
3. Test: a crashed prefetch logs `vision_prefetch_crashed` at ERROR and
   `claim()` returns None (shipped behaviour — assert it survives the change).
4. Run → **expect FAIL** (`TypeError: start() got an unexpected keyword argument
   'surface'`).
5. Implement; wire `prefetcher` into `LabIntakeProvider.intake_service` (the key
   is already provided APP-scope by `VisionProvider.vision_prefetch` and
   `VisionProvider` is already in `get_libs_providers()` — no registration line
   is added; state that in the provider comment, per DI §6's trap).
6. Run `uv run pytest tests/libs/vision/ tests/apps/lab/ -q`.
7. Commit: `feat(lab-one): T14 lab prefetch surface + bounded read concurrency (§4.11/§4.20)`.

**DoD (G7):** the belt is ours (semaphore + the SDK's pinned 429 retry + the
global endpoint already in use — §3 ledger); a read that exhausts retries crashes
the prefetch task → pages → claim falls back to a live read → that failing too
parks the file on the existing queue. Nothing lost, nothing hangs.

**Risk/rollback:** revert removes the prefetch; intake falls back to the claim-time
live read (the card's shipped contract) — slower, never wrong.

---

### T15 — `slot_matcher.py`: CODE slotting

Design §4.12. The single highest-risk task (G3) — it replaces a model's judgment
with rules.

**Files:** `apps/lab/services/slot_matcher.py` (NEW, pure — no I/O),
`apps/lab/features/board/panels.py` (`PanelItem.aliases`),
`tests/apps/lab/services/test_slot_matcher.py` (NEW),
`tests/apps/lab/features/board/test_panel_special_slots_drift.py` (extend),
`tests/apps/lab/services/test_slot_matcher_corpus.py` (NEW, the acceptance gate).

**Interfaces:**
```python
class EscalationReason(StrEnum):
    UNREADABLE = "unreadable"
    UNKNOWN_WHOSE = "unknown_whose"
    DISPUTED_MATCH = "disputed_match"
    NON_ANALYSIS = "non_analysis"


@dataclass(frozen=True, slots=True)
class Escalation:
    reason: EscalationReason
    detail: str                      # the machine reason the marker line carries


type MatchVerdict = SlottingInput | Escalation


def match_perception(
    facts: DocumentFacts, snapshot: LabSnapshot, file_kind: FileKind
) -> MatchVerdict: ...
```

**Rules (exact, in order):**
1. **doc_type routing.** `DocType.UNREADABLE` → `Escalation(UNREADABLE)`.
   Non-analysis vocabulary (`SELFIE`, `RECEIPT`, `SCREENSHOT`, `DOCUMENT`,
   `OTHER`, `PASSPORT`) → `Escalation(NON_ANALYSIS)`. `ULTRASOUND_VIDEO` →
   the `uzi_video` slot with `is_ultrasound=True` mechanically. A VIDEO typed
   anything else → `is_ultrasound=False` (the existing code gate then rejects —
   a certain rejection, D10).
2. **Name match.** Normalize both names: casefold, strip punctuation,
   transliterate Cyrillic→Latin via `libs.core.uzbek_latin.latinize_uzbek` (the
   PURE half — the card's documented non-seam entry point), split to token sets.
   Every passport token matched with per-token edit distance ≤ `MAX_TOKEN_EDITS`
   → match; zero or one token matched → `Escalation(UNKNOWN_WHOSE)`; in between →
   `Escalation(DISPUTED_MATCH)`. Thresholds are module constants:
   `MAX_TOKEN_EDITS: Final[int] = 1`, `MIN_MATCHED_TOKENS: Final[int] = 2`.
3. **Slot match.** `PanelItem` gains `aliases: tuple[str, ...]` (normalized
   RU/UZ/EN form spellings). An analysis name matches by normalized
   exact-or-substring against the alias set of HER panel only. All matched →
   the decisions list (a file may fill several slots); matched-nothing but
   clearly an analysis → `in_panel=False` (certain rejection — the shipped
   «not in her list» line); one analysis name hitting TWO slots →
   `Escalation(DISPUTED_MATCH)`.
4. **Everything age/dedup/foreign stays where it is.** The matcher's output feeds
   the UNCHANGED `record()` → `apply_slotting` rulebook. The byte-identical
   re-send shortcut (§4c) and the foreign-duplicate guard run BEFORE the matcher
   exactly as they run before the operator today.
5. `seen_description` is CODE-built from perception facts (patient name + form
   title class) — a FACT summary, never brain voice; the Latin guard applies at
   `record()` as today.

**TDD steps:**
1. Unit tests, one concept each (≥ 20): the doc_type routing table (parametrized
   over every `DocType`), name-match accept / unknown-whose / disputed, the
   Cyrillic→Latin path («Мажидова Муслима» vs «Majidova Muslima» → match),
   alias exact + substring, multi-slot fill, two-slot ambiguity → disputed,
   video typing, `in_panel=False` for an unknown analysis.
2. Property test (`test-quality`): for ANY perception facts, `match_perception`
   returns either a `SlottingInput` whose every `panel_item` EXISTS in the
   snapshot, or an `Escalation` — it never invents a slot id.
3. Drift-lock: every `PanelItem` of every program has ≥1 alias.
4. Run → **expect FAIL** (`ModuleNotFoundError: apps.lab.services.slot_matcher`).
5. Implement the module and seed `aliases` for every panel item from the
   labeled corpus (задача №24: 4352 real messages — the alias dictionary is
   BUILT here, it does not exist yet).
6. **Acceptance gate — AMENDED AT EXECUTE (2026-08-03), the corpus is not what
   the plan assumed.** The №24 corpus (`others/harvest/data/`, 4332 labeled
   rows) labels MESSAGES by DISCOURSE category — `other`, `own_question`,
   `verdict`, `prescription`… — plus a media inventory of raw files. It carries
   NO per-file ground truth: no doc_type, no panel slot, no «this form belongs
   to that girl». So «run the matcher over the labeled corpus and compare slot
   decisions» has nothing to compare against and CANNOT be computed. Building
   that ground truth means reading thousands of medical images and hand-
   labelling them — a phase of its own, not a task step.

   What the corpus DOES carry is real names as managers typed them, which is
   exactly the axis of the one unacceptable error. The gate that shipped
   measures THAT, adversarially:
   - every WRONG pairing of 60 real corpus names (girl A's form offered to girl
     B's panel) → **measured false accepts: 0 of 3532**;
   - her OWN form still lands → **60/60 (100%)**, so the gate is not passing by
     escalating everything;
   - the escalation mix on wrong pairings: 3484 `unknown_whose` + 48
     `disputed_match`;
   - the **indistinguishable band** — names within one edit per token, which
     the matcher treats as ONE person BY DESIGN — is **8 pairs (0.23%)** and is
     pinned to stay under 1%.

   The band is a stated RESIDUAL, not a hidden failure: in this corpus every
   such pair is one girl typed twice («Ендирбаева Фарида» / «Ендербаева
   Фарида», 34 seconds apart in the same manager's messages; «Элчибаева Роза» /
   «Элчибоева Руза», likewise). Two genuinely different girls whose names are
   that close WOULD be conflated — the accepted price of absorbing
   transliteration slips. Owner decision if that price is wrong: drop
   `MAX_TOKEN_EDITS` to 0 and pay in escalations instead.

   Thresholds shipped UNCHANGED at `MAX_TOKEN_EDITS=1` / `MIN_MATCHED_TOKENS=2`
   — the measurement gave no reason to tighten them.

   The corpus lives in gitignored `others/`, so the module SKIPS where it is
   absent (the pg-test precedent) and runs for real on the LAB box. Run:
   `uv run pytest tests/apps/lab/services/test_slot_matcher_corpus.py -q`.
7. Commit: `feat(lab-one): T15 code slotting — pure perception→slot matcher (§4.12)`.

**DoD (G3):** zero false accepts on the corpus; conservative rules only
(dictionary exact/substring for SLOTS — fuzzy is confined to NAME matching with a
strict threshold); the disputed-match escalation is the pressure valve.

**Risk/rollback:** the whole intake accuracy rests here. Rollback = revert T15+T16
together (the operator path returns). The corpus gate is the go/no-go: if a zero
false-accept rate is unreachable with the stated thresholds, TIGHTEN them (more
escalations) rather than shipping a false accept — record the final numbers in
the hand-off.

**AMENDED at Execute (found at T27's spec sync, 2026-08-03) — two shipped seatbelts
the first matcher dropped on the floor.** The perception contract (T13, per design
§4.11) carries `blood_group` and `afc_counts_present` precisely so CODE can consume
them; `match_perception` as first written read neither, and `_match_and_record`
called `record()` without `blood_type=`. Both are SILENT losses of behaviour that
was live before this phase:
- **ф3 §4.5 donor AFC seatbelt.** `SlotDecision.afc_present` defaults `True`, so
  `apply_slotting`'s `MISSING_FOLLICLE_COUNT` gate could never fire again: a donor
  pelvic УЗИ form with no follicle count would close the slot as if complete.
- **ф3 blood-group hook.** `_report_blood` fires only when `record()` is given a
  `blood_type`. With no caller passing one, `contacts.blood_type` stopped being
  verified from the lab at all, and the `blood_type_verified` audit event stopped
  being written.
Neither showed up as a red test — the existing seatbelt tests call `record()`
directly, below the matcher, so they stayed green while the road to them was cut.
That is the lesson worth keeping: **a test that enters below the seam cannot see the
seam disappear.** The repair (T15b, same phase) wires both fields through
`match_perception` and adds the two MISSING tests at the matcher level.

---

### T16 — Exceptions-only conversational Claude

Design §4.13. The retirement task.

**Files:** `apps/lab/services/lab_intake_service.py`
(`_fork_non_analysis` → `_fork_exception`; step 5 replaced by the matcher;
`_run_operator`, `_build_prompt` DELETED), `apps/lab/providers/intake.py`
(the intake `ClaudeProcessManager` construction DELETED),
`apps/lab/mcp_tools.py` (the LAB_OPERATOR tool REGISTRATION dropped; `record()`
and `mark_collected()` service methods STAY as code write-paths),
`apps/lab/features/board/templates.py` (`could_not_process` dies — Clarify C8),
`tests/apps/lab/services/test_lab_intake_service.py`,
`tests/apps/lab/services/test_intake_prompt.py` (dies — it tests `_build_prompt`),
`tests/apps/lab/e2e/test_intake_flow.py`, `tests/apps/lab/test_mcp_tools.py`,
`tests/apps/lab/test_lab_surfaces_carry_no_program.py`.

**Behaviour:** step 5 of `intake_file` becomes:
```
facts   = await prefetcher.claim(file_id) or <live read>
verdict = match_perception(facts, snapshot, file_kind)
if isinstance(verdict, Escalation): → _fork_exception(...)  # marker + brain
else:                                 → await self.record(...)  # zero Claude
```
`_fork_exception` generalizes the shipped glance fork: marker line
`[file f<id>] <category>` (the SAME `file_marker_line` — the card's rule) + a
machine reason suffix + the perception one-liner, submitted to the topic
conductor. The ONE conversational operator answers by principle, including the
(7a) flow («это не анализ — <description>, передать менеджеру?» → «да» rides the
existing lab→manager relay, «нет» → nowhere).

`LabOperatorPool` remains for the DIALOG manager only; the intake path never
touches a Claude pool again.

**TDD steps:**
1. Test: a clean match records with ZERO manager calls — assert the mocked
   `ClaudeProcessManager.send` was never awaited (this is the phase's headline
   guarantee).
2. Test: each `EscalationReason` submits a marker line to the conductor and
   marks the queue row done.
3. Test: `_run_operator` / `_build_prompt` no longer exist
   (`assert not hasattr(LabIntakeService, "_run_operator")`).
4. Test: `record_analysis` / `mark_collected` are NOT in `all_tools()` for
   `Surface.LAB_OPERATOR`, while `LabIntakeService.record` / `.mark_collected`
   still work (their drift-locks around `_ACCEPT_VERDICTS`, the F2-59 belt and
   the УЗИ gate must keep passing UNTOUCHED — run them explicitly).
5. Run → **expect FAIL**.
6. Implement; delete `test_intake_prompt.py`; repoint the other four test files
   to the matcher path.
7. **Ratchet check (Clarify C9):**
   `uv run pytest tests/tooling/dry/test_size_ratchets.py -q`. If
   `test_allowlist_entries_still_violate` goes RED, the file healed below 1000
   lines → run `tooling/dry/check.sh --shrink` and commit the updated
   `size-baseline.json` in the SAME commit.
8. Run `uv run pytest tests/apps/lab/ -q`.
9. Commit: `feat(lab-one): T16 exceptions-only conversational Claude; intake operator retired (§4.13)`.

**DoD:** zero Claude turns on a clean file, proven by a call-count assertion;
`_run_operator`/`_build_prompt`/`could_not_process` grep-empty; the slotting
drift-locks untouched and green.

**Risk/rollback (G10):** queue rows written by the OLD code (attempt>0,
operator-era) replay through the NEW pipeline — `intake_file`'s signature
survives and the poller's repaint-from-trail path is untouched; no DB shape
changes in the intake queue. Rollback = revert T15+T16 together.

**→ Execute T9 here** (it depends on `_fork_exception`).

---

### T17 — `complete_collection` replaces `final_check`

Design §4.14, re-seated per Clarify C2.

**Files:** `apps/lab/services/lab_intake_service.py` (`final_check` →
`complete_collection`), `apps/lab/services/intake_queue_poller.py` (the call
sites repoint 1:1), `tests/apps/lab/services/test_lab_intake_service.py`,
`tests/apps/lab/services/test_intake_poller.py`,
`tests/apps/lab/services/test_intake_collected_sink.py`,
`tests/apps/lab/services/conftest.py`.

**Interfaces:**
```python
async def complete_collection(
    self, send_id: int, *, group_id: int, operator_id: int
) -> str | None:
    """Close the round when the panel is full. Deviations or findings exist →
    mark_collected directly (the accordion carries the data; F2-59 demands no
    summary). ALL-NORMAL → ONE system turn on the topic operator that returns
    the two texts via [[FACTS:]], then mark_collected. Returns None on success
    or the engine error text (H1 — the caller re-dues)."""
```

**The summary turn (Clarify C2 — NOT `run_topic_turn`):** call
`LabDialogProcessManager.send(operator_id, prompt, remember=True,
tool_context=None)` directly, drain the stream collecting the final text and any
`error` event, then `parse_reply_markers(final_text).facts` → JSON →
`{"kind": "collected_summary", "composed_ru": …, "composed_uz": …}` →
`mark_collected(send_id, operator_id=…, composed_ru=…, composed_uz=…)`.
Nothing posts, because this path has no posting call at all. The prompt is a
system line: «compose the collected summary for <name>: every result is normal».

F2-59's belt is UNTOUCHED — a missing summary still refuses the flip with
`composed_summary_required`, and the refusal re-dues the queue row.

**Failure semantics (H1, verbatim):** a failed/errored summary turn re-dues the
completion on the queue row (bounded by `MAX_ATTEMPTS`), loud via the existing
`_throttled_error_topic`; the card honestly shows 🟡 N/M meanwhile.
**Idempotence:** `complete_collection` no-ops on `snapshot.collected`, and only
one completion attempt rides per queue row (the shipped `final_check` wiring,
renamed).

**TDD steps:**
1. Test: a panel WITH deviations calls `mark_collected` with NO manager call.
2. Test: an ALL-NORMAL panel runs exactly ONE manager turn, posts NOTHING
   (assert the `GroupSender` was never asked to send), and passes the two texts
   into `mark_collected`.
3. Test: a manager turn returning no `[[FACTS:]]` → returns the error text, the
   row is re-dued, `collected` stays False.
4. Test: `complete_collection` on an already-collected snapshot is a no-op.
5. Test: `final_check` no longer exists; the poller calls `complete_collection`.
6. Run → **expect FAIL**.
7. Implement.
8. Run `uv run pytest tests/apps/lab/ -q`.
9. Commit: `feat(lab-one): T17 collected closes by code; composed summary via one system turn (§4.14)`.

**DoD (G5):** the ONE engine assumption is gone — replaced by a direct call whose
"posts nothing" is structural. `final_check` grep-empty (35 sites → 0).

**Risk/rollback:** revert restores `final_check`.

---

### T18 [P] — Quiet success: silence on a good file, a reply only when something is wrong

Design §4.15, **as revised by the owner 2026-08-03 (Clarify C15 — supersedes D8)**:
**NO reaction at all.** A file that lands correctly produces NOTHING in the topic;
the slot card is the whole confirmation. A reply appears ONLY when something is
wrong. Every positive reply template is DELETED.

**Files:**
- `apps/lab/services/lab_intake_service.py` — the NEW seam `_post_trail_outcome`;
  its three callers rewired (`:863` `_finalize_recorded`, `:967`
  `repaint_from_trail`, `:1042` `_reuse_known_file`); the two existing
  `lab_intake_outcome_posted` log calls (`:871`, `:973`) MOVE INTO the seam — do
  not leave them at the call sites, or an accepted file would log «posted» while
  nothing was posted.
- `apps/lab/features/board/templates.py` — `SILENT_VERDICTS` added,
  `_STATUS_LINES` loses its two positive entries.
- **`apps/lab/features/board/intake_render.py` — NOT CHANGED.** `file_reply`
  keeps its signature and its body: the seam checks the verdict BEFORE calling
  it, so it is never asked for a line that no longer exists. (An earlier draft of
  this task said «`file_reply`'s accepted arm dies» — there is no such arm; the
  function simply looks the verdict up.)
- `tests/apps/lab/services/test_lab_intake_service.py` — the seam's own tests.
- `tests/apps/lab/features/board/test_intake_render.py` — **four tests use
  `FileVerdict.ACCEPTED` as an arbitrary sample verdict**
  (`test_file_reply_two_lines_uz`, `test_file_reply_without_name_is_unchanged`,
  `test_file_reply_escapes_html_specials_in_seen_description`,
  `test_file_reply_escapes_duplicate_of_name`'s sibling). They will fail with
  `KeyError` once the entry is deleted — repoint each to a POSTABLE verdict
  (`REJECTED_OLD`), do NOT touch `file_reply` itself.
- `tests/apps/lab/features/board/test_templates.py` — the totality lock narrows.

**Interfaces — the rule gets exactly ONE home (owner 2026-08-03: «чтобы с одного
места»). Do NOT copy the condition into the call sites.**
```python
# apps/lab/features/board/templates.py — beside _STATUS_LINES, the file that
# already owns every per-verdict text decision.
# owner 2026-08-03: a file that lands correctly says NOTHING — the slot card is
# the confirmation. These verdicts have no line and are never rendered;
# `status_line` is total over the POSTABLE verdicts only.
SILENT_VERDICTS: Final[frozenset[FileVerdict]] = frozenset(
    {FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE}
)

# apps/lab/services/lab_intake_service.py — the ONE seam that decides whether a
# file's outcome is spoken at all, and posts it when it is. Every path that used
# to build `file_reply(...)` and post it calls THIS instead.
async def _post_trail_outcome(
    self,
    trail: FileTrail,
    *,
    group_id: int,
    thread_id: int,
    source_message_id: int | None,
) -> int | None:
    """Post a file's single outcome reply, or stay silent. Returns the posted
    message id, or None when the verdict is silent (nothing was said).

    The silence rule lives HERE and nowhere else: three call paths used to
    build the reply themselves, so a rule written at the call sites would be
    the same defect in three copies (owner 2026-08-03)."""
```

**Behaviour:**
- **No reaction anywhere.** `GroupSender` gains nothing; no
  `set_message_reaction`; no mock-server work; no emoji constant. (The receipt
  idea and why it died are recorded in Clarify C15 — do not reintroduce it.)
- **ONE seam decides and posts.** `_post_trail_outcome` checks
  `trail.verdict in SILENT_VERDICTS` FIRST (so `file_reply` is never called for
  a verdict that has no line), logs `lab_intake_outcome_silent` and returns
  `None`; otherwise it builds `file_reply(...)`, posts it, logs
  `lab_intake_outcome_posted` and returns the id. **All THREE existing paths are
  rewired to it** — `_finalize_recorded` (`lab_intake_service.py:863`),
  `repaint_from_trail` (`:967`) and `_reuse_known_file` (`:1042`). The third is
  included ON PURPOSE even though its verdict is already converted to
  `DUPLICATE` before rendering: routing it through the same seam is what makes
  «one place» true rather than «two places and an exception».
- **Each caller only honours a `None`** — no caller re-tests the verdict:
  `_finalize_recorded` skips `set_queue_reply` when the id is `None`;
  `repaint_from_trail` returns `posted_message_id=None`;
  `_reuse_known_file` skips `set_queue_reply` likewise. The card sync, the
  queue bookkeeping and the completeness check are unchanged on every path.
- **`RepaintOutcome.posted_message_id` gains a SECOND meaning — deliberately, and
  it needs no new branch.** Today `None` means «the outcome was already posted
  earlier, nothing to persist»; from now on it ALSO means «this verdict is
  silent». Both lead the poller to the same correct action — skip
  `set_queue_reply` — so the field stays a plain `int | None` and the poller is
  untouched. Stated here so the executor does not invent a third state to tell
  the two apart; the WHY is recoverable from the `lab_intake_outcome_silent`
  event, which is exactly what that event is for.
- **The two positive templates are DELETED** from `_STATUS_LINES`:
  `ACCEPTED` («🟢 Принято» / «🟢 Qabul qilindi») and the legacy-read
  `ACCEPTED_STALE`. After the seam above nothing can reach them.
- Certain REJECTIONS keep their one status reply (D10); exceptions answer
  through the brain (§4.13); the dead-letter line stays (T19) — it does not ride
  this seam (it is a poller notice, not a trail outcome, and `post_notice`
  remains its own entry point).
- NO batch summary message — the slot card IS the batch surface.

**TDD steps:**
1. Unit-test the SEAM directly (this is where the rule lives, so this is where
   it is pinned): `_post_trail_outcome` returns `None` and sends nothing for
   `ACCEPTED` and for `ACCEPTED_STALE`; returns an id and sends once for
   `REJECTED_OLD`, `DUPLICATE`, `NOT_IN_PANEL`, `REJECTED_DUPLICATE_FOREIGN`
   (parametrized over the whole postable set).
2. Test: an ACCEPTED file posts NO reply on the LIVE path (`_finalize_recorded`)
   while the card IS repainted, the queue row IS marked done and the
   completeness check still runs.
3. Test: `repaint_from_trail` on an ACCEPTED trail entry posts nothing either —
   the poller path; without it a crash-recovery repaint would resurrect the
   deleted line.
4. Test: a byte-identical re-send still posts 🔁 (proves the third path was
   rewired to the seam without changing its behaviour).
5. **Source drift-lock — the rule may not be copied back out.** A grep test
   asserting that `SILENT_VERDICTS` appears in exactly ONE production file
   (`apps/lab/features/board/templates.py`, its definition) and that
   `lab_intake_service.py` never names `FileVerdict.ACCEPTED` in a posting
   branch — the next author must extend the seam, not re-test the verdict at a
   call site.
6. Test: `BoardTemplates.status_line(FileVerdict.ACCEPTED)` raises `KeyError` —
   the two entries are absent from `_STATUS_LINES`.
6b. Repoint the four `test_intake_render.py` tests that use `ACCEPTED` as a
   sample verdict to `REJECTED_OLD` (see Files). They are testing escaping and
   line composition, not the verdict — the sample is incidental, so the repoint
   is a one-word change per test and `file_reply` stays untouched.
7. **Narrow the totality drift-lock:**
   `tests/apps/lab/features/board/test_templates.py:112`
   (`@pytest.mark.parametrize("verdict", list(FileVerdict))` →
   `test_every_status_line_is_bold_in_both_languages`) walks EVERY member today
   and will go red. Change the parametrize source to
   `[v for v in FileVerdict if v not in SILENT_VERDICTS]` and add one test
   asserting the silent set is exactly those two — the contract becomes «every
   verdict that can be POSTED has a bold line», which is stronger than a hole.
8. Run → **expect FAIL** on steps 1/2/3/6 (today an accepted file posts «🟢 Принято»
   and the seam does not exist: `AttributeError: … has no attribute
   '_post_trail_outcome'`).
9. Implement — the seam FIRST, then rewire the three callers, then delete the
   templates.
10. Run `uv run pytest tests/apps/lab/ -q`, then `uv run pytest tests/ -q`.
11. Commit: `feat(lab-one): T18 one seam decides whether a file speaks; positive templates deleted (§4.15, owner 2026-08-03)`.

**DoD:** the silence rule exists in exactly ONE place and the drift-lock proves
it; all three former posting paths go through `_post_trail_outcome`; an accepted
file produces ZERO messages on both the live and the poller-repaint path; the two
positive templates are grep-empty (`grep -rn "Принято\|Qabul qilindi" apps/lab`
returns nothing); the narrowed totality lock is green and names the silent set.

**Risk/rollback:** the lab worker now sees nothing at all for several seconds
after dropping a file (the design's own accepted residual — the card is the
answer). Rollback = revert; the «🟢 Принято» reply returns.

---

### T19 — One visible outcome per file

Design §4.16.

**Files:** `apps/lab/services/lab_intake_service.py` (`_on_download_failure`'s
notice dies), `apps/lab/features/board/templates.py` (`download_retrying`,
`queued_line` die), `apps/lab/services/intake_queue_poller.py` (the dead-letter
line stays), the four test files that name them.

**Behaviour:** `download_retrying()` notice → DIES (silent re-due; the poller's
dead-letter line remains the single terminal notice). `queued_line()` references
(4 sites) → already dead on the happy path, removed. The dead-letter line and the
certain-rejection replies are the only non-brain in-topic texts left. The lab
sees: silence + a card tick, OR one rejection line, OR one brain exception reply
— at most ONE visible outcome per file, and none at all on the happy path.

**TDD steps:**
1. Test: a download failure at attempt 0 posts NOTHING and re-dues the row.
2. Test: `BoardTemplates.download_retrying` / `.queued_line` no longer exist.
3. Test: the dead-letter path still posts its one notice.
4. Run → **expect FAIL**; implement; run `uv run pytest tests/apps/lab/ -q`.
5. Commit: `feat(lab-one): T19 exactly one visible outcome per file (§4.16)`.

**DoD:** two symbols grep-empty; the dead-letter notice survives.

**Risk/rollback:** revert restores the notices.

---

### T20 — Any input form = one path

Design §4.17. Mostly verification; gaps found are closed in-phase.

**Files:** `apps/lab/features/board/handlers.py` (`_extract_file` — mime-driven
`file_kind` normalization), `apps/lab/services/lab_intake_service.py` (the
transport branch keys on the normalized kind),
`tests/apps/lab/e2e/test_capture_coverage_matrix.py` (NEW).

**Behaviour:** (a) an E2E matrix test — compressed photo · photo-as-document ·
video · video-as-document · PDF · album · mixed pack — asserting every form
reaches capture + prefetch + matcher through ONE path; (b) mime-driven
`file_kind` normalization at the seam: a VIDEO sent as a DOCUMENT must take the
video transport branch (the local-server on-disk path), where today it would ride
`bot.download` as a document.

**TDD steps:**
1. Write the matrix as a parametrized E2E over the `e2e_bot` fixture
   (`testing.md` §18-21: module-level `pytestmark`, drain all render queues).
2. Run → **expect FAIL** on the video-as-document row (it takes the byte path).
3. Implement: in `_extract_file`, when `message.document.mime_type` starts with
   `video/`, return kind `"video"`. Keep the returned mime unchanged.
4. Run → **expect PASS** on all 7 rows.
5. Commit: `feat(lab-one): T20 one capture path for every input form (§4.17)`.

**DoD:** 7 matrix rows green; any additional gap the matrix surfaced is closed in
this same task and named in the commit body.

**Risk/rollback:** revert restores the document branch for video-as-document.

---

### T21 [P] — Big-video delivery

Design §4.18.

**Files:** `apps/lab/services/lab_intake_service.py` (size pre-flight + explicit
timeout), `libs/telegram/download.py` (`DOWNLOAD_TIMEOUT_LONG_S`),
`apps/lab/features/board/templates.py` (the refusal line), `main.py` or
`apps/lab/features/board/__init__.py::setup` (the `lab_transport_mode` boot log),
`.claude/rules/dev-setup.md` (local server becomes the STANDARD lab dev setup),
`docs/system/apps/lab/intake.md` §9c/§Dev-parity (Task 27),
`tests/apps/lab/services/test_lab_intake_video.py`.

**Interfaces:**
```python
# libs/telegram/download.py
DOWNLOAD_TIMEOUT_LONG_S: Final[int] = 180   # the lab's cloud-branch reads

# apps/lab/features/board/templates.py
@staticmethod
def file_too_large_for_cloud() -> str:
    return _t(
        ru="⚠️ Файл слишком большой для этого режима — пришлите файл поменьше",
        uz="⚠️ Fayl bu rejim uchun juda katta — kichikroq fayl yuboring",
    )


class LabTransportMode(StrEnum):
    LOCAL = "local"
    CLOUD = "cloud"
```

**Behaviour:**
- **Pre-flight size gate:** on a CLOUD session (`settings.lab.bot_api_base_url`
  empty), a file with `file_size > 19 MB` is refused IMMEDIATELY with one honest
  in-topic line (a certain rejection, code voice) instead of a 28 s hang and a
  park loop. `file_size is None` → attempt as today.
- **Timeout raised:** the remaining cloud-branch `bot.download` calls in the lab
  intake pass an explicit `timeout=DOWNLOAD_TIMEOUT_LONG_S`. (Verified: the
  aiogram default is 30 s and applies only to the cloud branch — §3 ledger.)
- **Boot log:** `logger.info("lab_transport_mode", mode=…)` ONCE at startup, so
  the 2026-08-01 failure state (silently cloud in dev, with big files) is visible
  instead of forbidden (G9 — no hard boot fail).
- **Dev parity becomes the standard lab dev setup** (absorbs the deferred LAB2c
  tail): `dev-setup.md`'s «Local Bot API server (dev — **optional**)» section
  becomes REQUIRED-for-lab-work, keeping the `TG_BOT_API_DIR` ==
  `LAB__BOT_API_WORK_DIR` warning (a mismatch raises `FileNotFoundError` — there
  is NO HTTP fallback in local mode, §3 ledger).
- Prod already ships the local server (`deployment/prod/compose.yaml:123-188,270`)
  — a deploy-checklist line asserts the volume + uid preconditions; nothing in
  compose changes.

**Rules-door contract for `dev-setup.md`:** this is a `.claude/rules/*` edit — it
ships through the door contract (`selfheal.md`): harden marker, a green guard the
promise line cites, its OWN commit, a selfheal journal row, AND a FRESH
zero-context wording-reader subagent dispatched as the last step before the
commit («что двусмысленно?»); its findings are fixed by this session, never by
the reader. The `doors` breaker does NOT gate this — it binds the repair machine,
never a cycle stage's own approved deliverable (`selfheal.md` §Circuit breaker →
SCOPE).

**TDD steps:**
1. Test: with an empty `bot_api_base_url` and `file_size = 25 MB`, `intake_file`
   posts the refusal line, marks the row done, and never calls `bot.download`.
2. Test: with a local base url, the same file proceeds.
3. Test: the cloud-branch download is called with `timeout=180`.
4. Test: the boot log emits `lab_transport_mode` exactly once with the right mode.
5. Run → **expect FAIL**; implement; run `uv run pytest tests/apps/lab/ -q`.
6. Commit the CODE. Then commit the `dev-setup.md` edit SEPARATELY (own commit,
   per the door contract) after the wording reader returns.

**DoD (G9):** no hard boot fail; the honest refusal + the boot log make the
degraded state visible; two commits (code, rule).

**Risk/rollback:** revert either commit independently.

---

### T22 [P] — Lab read route is Gemini-only

Design §4.19 (the owner's word).

**Files:** `libs/vision/route.py` (the lab arm), `libs/providers/vision.py` (the
lab wiring line), `libs/llm/engine/document_reader.py` (the fallback call for the
lab surface), `tests/libs/vision/test_route.py`,
`tests/apps/lab/services/test_lab_intake_video.py`.

**Behaviour:** an `unreadable` Gemini read on the LAB surface returns unreadable →
`Escalation(UNREADABLE)` (§4.12) — the operator asks for a clearer photo; no
second paid eye. `claude_reader.py` and its tests STAY (manager/doctor routes keep
the fallback). The montage/ffmpeg path stays untouched (it lives inside the Claude
reader, other surfaces).

**TDD steps:**
1. Test: `DocumentReaderService.read(..., surface=Surface.LAB_OPERATOR)` with a
   Gemini `unreadable` result does NOT call the Claude reader and returns the
   unreadable fact.
2. Test: the same on `Surface.MANAGER_ANALYSES` DOES call the Claude reader
   (the fallback survives elsewhere).
3. Run → **expect FAIL**; implement; run `uv run pytest tests/libs/vision/ tests/apps/lab/ -q`.
4. Commit: `feat(lab-one): T22 lab eye is Gemini-only (§4.19)`.

**DoD:** two tests pin both sides of the split; `claude_reader.py` untouched.

**Risk/rollback:** revert restores the lab fallback.

---

### ── CHECKPOINT B ── (after T13–T22 + T9)

`uv run pytest tests/` green · `/lint` clean. Commit
`chore(lab-one): checkpoint B — intake rebuilt`.

---

### T23 [P] — Identity candidate coverage guard

Design §4.21. Implementation branch chosen by Task 2's probe.

**T2 probe RESULT (run at Execute 2026-08-03): GREEN → branch A.** The CLI DOES
deliver `tool_response` on PostToolUse. Payload keys, verbatim: `cwd`,
`duration_ms`, `hook_event_name`, `permission_mode`, `session_id`, `tool_input`,
`tool_name`, `tool_response`, `tool_use_id`, `transcript_path`. **Shape gotcha:**
for an in-process MCP tool the value is the tool's CONTENT BLOCK LIST, e.g.
`[{"type": "text", "text": "candidates: …"}]` — not the dict the tool function
returned. So the check must walk the blocks and read `text`, never
`tool_response["content"]` or a bare `str()`. The `ToolSignals` fallback is NOT
used.

**Files:** `libs/llm/hooks/claim_guard.py` (`CandidateCoverageCheck`),
`apps/potential/providers/normalizer.py` — `NormalizerProvider.normalizer_process_manager`
builds the `NormalizerProcessManager` the producer dialog drives
(`…/handlers/track_b/producer_dialog.py:392,843` inject exactly that key); it
carries NO `hooks=` today and gains one. **`TreatmentNormalizerProvider` is NOT
touched** — a different surface with no identity tools. Precedent for the wiring
shape: `apps/doctor/providers/operator.py:229` (`hooks=doctor_claim_guard().hooks()`),
`tests/libs/llm/hooks/test_claim_guard.py`,
`tests/apps/potential/providers/test_producer_guard.py` (NEW — the
`tests/apps/potential/providers/` package already exists).

**Interfaces:**
```python
@dataclass(frozen=True, slots=True, kw_only=True)
class CandidateCoverageCheck:
    """search_identity returned N candidates — every one must be COVERED by the
    end of the turn: linked, pending-asked, or refuted (lab-one §4.21, C39)."""

    search_tool: str = "search_identity"
    covering_tools: frozenset[str] = frozenset(
        {"link_by_passport", "record_identity_answer"}
    )
    retry_reason: str
    alert_event: str = "identity_candidate_dropped"
```

**Behaviour:** PostToolUse records `search_identity`'s RESULT (the candidate
`contact_id`s, read from `tool_response`) and every identity-event write this
turn (`link_by_passport`'s `linked_contact_id`, `record_identity_answer`'s
`other_contact_id`). At Stop, every returned candidate must be covered. Uncovered
→ block ONCE («search returned N candidates; #<ids> left without a word or an
identity event — present them or record the answer»); a repeat passes LOUDLY with
`logger.error("identity_candidate_dropped", …)` → error topic. This is exactly
the C39 failure (candidate 4 vanished with no event) made impossible to repeat
silently. Brain-TEXT cures for C39/C40 stay bank territory (out of scope).

If Task 2 came back RED, the same check runs at the engine's outcome seam reading
the tool result from `ToolSignals`, with identical semantics (design §4.21's
named fallback).

**TDD steps:**
1. Test: two candidates returned, one linked → block once with both ids named.
2. Test: two candidates, one linked + one refuted → pass.
3. Test: block already fired (`stop_hook_active`) → pass loudly, assert
   `identity_candidate_dropped` at ERROR.
4. Test: `search_identity` returning `no matches` never blocks.
5. Test: the producer manager is built with `hooks` containing PostToolUse+Stop.
6. Run → **expect FAIL**; implement; run `uv run pytest tests/libs/llm/ tests/apps/potential/ -q`.
7. Commit: `feat(lab-one): T23 identity candidate coverage guard (§4.21, C39)`.

**DoD:** the C39 scenario is reproducible as a unit test and now blocks.

**Risk/rollback:** a false block costs one retry turn on the producer. Rollback =
revert (the producer returns to no hooks).

---

### T24 [P] — The canonical-digits wall

Design §4.22, sequenced per Clarify C4.

**Files:** `db/migrations/call_bot/026_phone_digits_check.sql` (NEW),
`others/acceptance/` seed (the owner's sandbox — his word 2026-08-03 authorizes
this edit), `tests/libs/test_migrate_fresh_db.py:77` (55 → 56),
`tests/apps/call_bot/repositories/test_contact_phone_repo.py` (the RPC now
normalizes), `tests/…/test_phone_digits_wall.py` (NEW).

**Migration 026, four statements in the runner's one transaction, IN THIS ORDER:**
```sql
-- (a) the SOLE writer normalizes first — without this, (c) turns the next
--     manager card-save into a hard failure (lab-one Clarify C4: the Mini App
--     composes dial+digits, and 014's own header records MIXED-format storage).
CREATE OR REPLACE FUNCTION call_bot.replace_contact_phones(...)  -- digits on insert
-- (b) move_to_trash's trash INSERT normalizes likewise
CREATE OR REPLACE FUNCTION call_bot.move_to_trash(...)
-- (c) data fix
UPDATE call_bot.contact_phones SET phone = regexp_replace(phone,'\D','','g')
 WHERE phone ~ '\D';
UPDATE call_bot.contact_phones_trash SET phone = regexp_replace(phone,'\D','','g')
 WHERE phone ~ '\D';
-- (d) the wall
ALTER TABLE call_bot.contact_phones
  ADD CONSTRAINT contact_phones_digits_only CHECK (phone ~ '^[0-9]+$') NOT VALID;
ALTER TABLE call_bot.contact_phones VALIDATE CONSTRAINT contact_phones_digits_only;
-- …and the same pair on contact_phones_trash.
```
The existing digit-keyed UNIQUE index `uq_contact_phones_contact_digits` makes
(c) collision-safe by construction (the key is already the digits). Do NOT drop
`idx_contact_phones_digits` / `idx_contact_phones_trash_digits` (025) — they
become identity expressions but are deployed and independently revertible.

**Seed fix:** `others/acceptance/` writes `contact_phones.phone` as canonical
digits (`normalize_phone` form, no «+») + a seed-side assert. An «E.164 with +»
storage flip was weighed and REJECTED with the owner: Unitalk dial-out takes the
stored digits as-is (`apps/call_bot/services/call_service.py:182` strips «+»
defensively) and WhatsApp `wa_id` is digits-without-plus by Meta convention. If a
FUTURE external API demands E.164, the «+» is added at THAT API's boundary only.

**TDD steps:**
1. Test (real DB): insert `+998901234567` through the RPC → the stored row reads
   `998901234567`; the CHECK holds.
2. Test: a direct INSERT of `+998…` raises `asyncpg.CheckViolationError`.
3. Test: `move_to_trash` on a contact with a `+`-phone stores digits in trash.
4. Test: the identity phone arm finds a girl seeded through the RPC with a `+`.
5. Bump `tests/libs/test_migrate_fresh_db.py:77` to `applied == 56` and update
   the breakdown comment to `25 call_bot + …`.
6. Run → **expect FAIL** before the migration; implement; run
   `uv run pytest tests/ -q`.
7. Commit: `feat(lab-one): T24 canonical-digits wall on contact_phones (§4.22)`.

**DoD (G8):** the migration self-heals (data UPDATE before the constraint,
NOT VALID + VALIDATE). Rollback story: the constraint drop is one statement.

**PROD PRE-AUDIT — RUN 2026-08-03 at Execute, and it is the reason this task
needed one.** Against `bots-prod-postgres-1`:

| measure | prod | dev (`bots_dev`) |
|---|---|---|
| `contact_phones` rows | 6960 | 4 |
| of those NOT digits-only | **6885 (99%)** | 0 |
| `contact_phones_trash` not digits-only | **12480** | 0 |
| rows whose digits are EMPTY | 0 | 0 |
| digit-keyed UNIQUE index present | yes | yes |
| pairs that WOULD collide on collapse | **0** | 0 |

Sample of what is actually stored: `+998504558242`, `+998900380033`,
`+998977101285` — the `+` form, everywhere.

So the migration rewrites ≈19 365 rows on the first prod deploy. That is safe by
construction and now MEASURED, not assumed: the collapse cannot create a
duplicate (the UNIQUE index already keys on the digits — verified 0 colliding
pairs live), and no row collapses to an empty string. Dev proved nothing here —
it holds 4 rows, all already clean — which is exactly the gap the plan's
pre-audit clause existed to close.

**Risk/rollback:** the highest-blast-radius task in the phase (it touches the
obzvon write path). It is a TWO-deploy-safe change by construction: readers are
unaffected (`database.md` §19) and the writer normalizes before the wall exists.
Rollback = `ALTER TABLE … DROP CONSTRAINT` in a follow-up migration.

---

### ── CHECKPOINT C ── (after T23, T24)

`uv run pytest tests/` green · `/lint` clean · `/db-audit` clean. Commit
`chore(lab-one): checkpoint C — identity hardened`.

---

### T25 — Lab-operator brain rewrite

Design §4.10. Brain text — `ai/**` is the owner's button for now, so this task
DRAFTS and applies through `harden-skill`'s `brain-template.md`.

**Files:** `ai/surfaces/lab-operator/CLAUDE.md`,
`tests/apps/lab/test_lab_operator_brain_drift.py`.

**Steps:**
1. Read `harden-skill`'s `brain-template.md` IN FULL and run its self-review gate.
2. Rewrite the brain to exactly TWO duties (owner):
   - **Replies on file exceptions** — unreadable · unknown-whose · disputed match
     · non-analysis (§4.13). Per offending file, by principle, one human line; the
     perception summary and the mechanical reason ride the marker line; **C38's
     law stays VERBATIM** (a tool error is infrastructure, never an observation).
   - **Manager↔lab correspondence, BOTH ways** — the shipped confirm/relay
     machinery; prime principle «fewest messages to the result»; clear answer →
     a straight relay card naming the question and quoting the answer,
     `[[REPLY:#id]]`-anchored, ONE blue confirm; unclear → ONE precise question
     naming WHAT is unclear; always the brain's own words. The lab may write to
     the manager FIRST. Button lifecycle unchanged.
   - A narrow THIRD task: «when the code asks for the collected summary, answer
     with the two texts in `[[FACTS:]]`, nothing else».
3. **DELETE** the whole «Working a result form» job — read-file / record-analysis
   / mark_collected instructions, the panel-matching rules, freshness, the
   per-file reply vocabulary, the «mark her arrived first» branch, the
   general-questions slotting rules. The brain KEEPS STATE (panel N/M, arrival,
   names) as reading context. Program privacy (T2b), Uzbek-Latin, self-report,
   conductor and messaging rules are inherited unchanged.
4. Update `test_lab_operator_brain_drift.py` to pin the new contract (the two
   duties present; the retired instructions absent).
5. Run `uv run pytest tests/apps/lab/test_lab_operator_brain_drift.py -q` → PASS.
6. Commit: `docs(lab-one): T25 lab-operator brain — conversation duties only (§4.10)`.

**DoD:** the drift-lock pins both duties and the deletions; the brain names no
tool it no longer has.

**Risk/rollback:** revert restores the old brain (which would instruct tools that
no longer exist — so T25 must not be skipped once T16 lands).

---

### T26 [P] — Producer endings + new bank cases

Design §4.9.

**Files:** `ai/surfaces/potential-normalizer/…` (the closing-formulation rule),
`docs/development/conveyor-5-brain-case-bank.md` (C41+).

**Steps:**
1. Strengthen the closing-formulation rule to: «option endings («как поступим?»)
   speak the MANAGER's words — never system vocabulary, storage mechanics, or
   plumbing entities» (C33/C37 family; C37's judge grade «naming
   transport/plumbing entities = red» already exists — the rule text now matches
   it). Principles only, no examples baked in (the owner's school).
2. Author the NEW bank cases. **Numbers are assigned at Execute against the
   bank's then-current tail** — as of 2026-08-03 the tail is C40, so they land as
   C41–C43 unless a parallel session moved it (re-check with
   `grep -n "^## C[0-9]" docs/development/conveyor-5-brain-case-bank.md | tail -3`):
   (a) **lab relay duty** — an open question answered → a relay card naming the
   question and quoting the answer; judge grades per §4.6's wording half, with
   the naked «Tasdiqlaysizmi?» + empty `travels_out` (live 2026-08-01) as the
   hold-out;
   (b) **name-the-facts on lab confirm cards**;
   (c) **plumbing-free producer endings**, with the C33 second sighting as the
   hold-out.
3. Cases are RECORDED here and APPLIED by the bank's own vehicle (Конвейер-5 /
   the next brain-repair pass) — except where T25's brain rewrite already carries
   the principle natively. Never apply a bank case ad hoc.
4. Commit: `docs(lab-one): T26 producer ending rule + bank cases C41+ (§4.9)`.

**DoD:** three cases with evidence + judge grades; the rule edit ships through the
brain door (propose-only today — surface it in the session report if the owner's
button is required).

---

### T27 — Knowledge sync

Design §4.24. MANDATORY — this phase changes feature behaviour.

**Files:** `docs/system/apps/lab/intake.md`, `docs/system/apps/lab/general-board.md`,
`docs/system/apps/lab/logging-events.md`,
`ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md` (its technical twin),
`.claude/skills/dry/cards-lab.md` + `cards-libs-vision.md` (card updates ship in
the SAME commit as the component change they document — dry §1).

**Steps — the template invocations are ENUMERATED (a bare «sync the docs» step is
a placeholder, proven fix-3 `3bce22c0`):**
1. `harden-skill` → `spec-template.md`: rewrite `docs/system/apps/lab/intake.md`
   (§§1–5, 8–9 change shape) and `general-board.md` (topic-lifecycle § and
   dialog §). Read the template IN FULL and run its self-review gate.
2. `harden-skill` → `user-template.md`: sync
   `ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md` to the shipped
   behaviour.
3. `harden-skill` → `brain-template.md`: already run at T25 for
   `ai/surfaces/lab-operator/CLAUDE.md` — record the cross-reference, do not
   re-run.
4. `logging-events.md` + `tests/apps/lab/test_logging_events.py`: register every
   new event —
   `lab_topic_tail_deleted` · `lab_channel_closed` · `lab_relay_duty_retry` ·
   `lab_relay_duty_unbacked` (ERROR) · `lab_slot_matched` · `lab_slot_escalated` ·
   `lab_intake_outcome_silent` (T18 — the seam said nothing; the trail still
   records which file and why) ·
   `lab_collect_summary_requested` / `lab_collect_summary_completed` ·
   `lab_transport_mode` ·
   `identity_candidate_dropped` (ERROR) · `vision_prefetch_*` (shipped — the lab
   surface joins).
5. Update the two dry cards: `cards-lab.md` gains a `apps.lab.services.slot_matcher`
   card; `cards-libs-vision.md`'s prefetch card records the lab as the second
   surface. Re-stamp both `Card scope:` lines with the new sha.
6. Run `uv run pytest tests/apps/lab/test_logging_events.py tests/tooling/dry/ -q`.
7. Commit: `docs(lab-one): T27 specs, logging registry and dry cards synced (§4.24)`.

**DoD:** no spec sentence describes retired behaviour (grep the retired symbols
across `docs/system/` — `final_check`, `_run_operator`, `not_arrived_yet`,
`write_in_girl_topic`, `download_retrying` must appear only as deletion markers);
every new event is in both the registry and the enumeration drift-lock; the
`*_started`/`*_completed` pairing guard is green.

---

### T28 — E2E scenarios

Design §4.24.

**Files:** `tests/apps/lab/e2e/test_topic_tail_lifecycle.py` (NEW),
`tests/apps/lab/e2e/test_clean_batch.py` (NEW),
`tests/apps/lab/e2e/test_capture_coverage_matrix.py` (from T20).

**Scenarios:**
1. **Closed-round tail lifecycle:** close → message → timer reset → 5 h delete →
   dead-channel refusal. Assert both directions of the predicate (G1) and that
   the producer's `deliver_to_topic` then refuses with `LAB_CHANNEL_CLOSED`.
2. **Clean batch:** N files land, ZERO Claude calls (assert the mocked
   `LabDialogProcessManager.send` / intake manager call count is 0), one receipt
   ZERO messages posted for the accepted files, the card reaches N/M.
3. The §4.17 matrix (already written at T20).

Module-level `pytestmark = [pytest.mark.asyncio(loop_scope="session"),
pytest.mark.timeout(30)]`, NO `xdist_group` (per-worker DBs make it unnecessary).
Every user action drains the fire-and-forget render queues (`testing.md` §21) —
if a NEW `fire_and_forget_*_render` module was added, register it in
`_drain_all_renders` (there is no auto-discovery).

**TDD steps:** write each scenario, run, expect PASS (the behaviour landed in
T3–T24). A red scenario means a task above is incomplete — fix THERE, not here.
Commit: `test(lab-one): T28 tail-lifecycle, clean-batch and capture-matrix E2E`.

**DoD:** three scenarios green in the full suite.

---

### T29 — Final gate

1. `uv run pytest tests/` → full suite green; record the count.
2. `/lint` → ruff + mypy clean on every changed file.
3. `/audit`, `/db-audit`, `/perf` → fix every finding (pre-deploy gate,
   `process.md`).
4. `/mock-sync` → no gap.
5. `tooling/dry/check.sh` → gates green; if `--shrink` moved the baseline, commit it.
6. Commit: `chore(lab-one): T29 final gate — full suite, lint and audits green`.

---

## 7. Spec-coverage map

| Design item | Task(s) |
|---|---|
| 1 unified 5h/48h timer | T3, T4, T5, T6 |
| 2 closed-topic title icons | T6 |
| 3 deletion kills the channel | T7 |
| 4 no resurrection | T8 |
| 5 pre-arrival guard removed | T9 |
| 6 relay-duty check + budget 6 | T2, T10 |
| 7 General-thread conduct | T11 |
| 8 first-accepted wall | T12 |
| 9 producer endings + bank cases | T26 |
| 10 lab-operator brain rewrite | T25 |
| 11 lab prefetch + perception contract | T13, T14 |
| 12 code slotting | T15 |
| 13 exceptions-only Claude | T16 |
| 14 collected closes by code | T1, T17 |
| 15 quiet success (no accepted replies, no batch summary; the receipt reaction is DROPPED — owner 2026-08-03, C15) | T18 |
| 16 one visible outcome per file | T19 |
| 17 any input form = one path | T20 |
| 18 big-video delivery | T21 |
| 19 lab route Gemini-only | T22 |
| 20 read concurrency belts | T14 (+ §3 ledger: 429 retry and global endpoint already shipped) |
| 21 identity coverage guard | T2, T23 |
| 22 canonical-digits wall | T24 |
| 23 doc_type enum schema | T13 |
| 24 knowledge sync + tests | T27, T28, T29 |

No orphan requirement; no orphan task (T1 and T2 are the design's own named
verification duties, G5 and §4.21).

## 7a. Suggested rule / skill improvements (PROPOSE only — never applied here)

1. **`docs/development/backlog.md` / the hand-off gotcha «021 is taken»** is stale
   (Clarify C6) — the namespace runs to 025. Worth a one-line correction so the
   next migration author does not re-derive it.
2. **`libs/llm/gemini/client.py`'s module docstring** says «Imported ONLY by the
   MCP server + tests — never by main.py / a Dishka provider», but
   `libs/providers/vision.py:70` imports `build_gemini_client`. A stale LIE by
   the selfheal ruler's definition — one-line docstring fix, out of this phase's
   scope.

---

## Self-verify (gate — Plan)

- [x] **CONSISTENCY: PASS** — every design decision D1–D10 and every §3 row maps
  to a task in §7; terminology matches the design and the code (`SlottingInput`,
  `apply_slotting`, `ProposalStateReader`, `CandidateLabSink`, `compute_primaries`).
  Three design details were found WRONG against live code and are re-seated in the
  Clarify log with evidence (C1 emoji allow-list, C2 FACTS-on-SILENT, C3 the
  runner's return type) — the DECISIONS survive, the seams changed.
- [x] **COMPLETENESS: PASS** — the coverage map has no orphan in either
  direction; every branch has a task and a test (open vs closed round; each
  `EscalationReason`; each closing reason; cloud vs local transport; both
  language branches of the guard hint; deviations vs all-normal collection).
- [x] **GRANULARITY: PASS** — 29 tasks, each independently testable and
  reviewer-rejectable; no task spans two parts; no placeholder («TBD», «handle
  errors», «etc.») survives — grep of the finished doc returns none.
- [x] **DEPENDENCY: PASS** — topological order stated in §5 with an explicit
  correction (T9 moves after T16, recorded in both places); every `[P]` verified
  independent (T9/T11/T12 touch disjoint files; T18/T21/T22 likewise; T23/T24
  touch different projects). The migration is single-deploy-safe by construction
  (writer normalizes before the wall; readers unaffected — `database.md` §19).
- [x] **TESTABILITY: PASS** — every task states its test file, the exact run
  command (`uv run pytest <path> -q`) and the expected output, including the
  expected FAILURE text on the red step.
- [x] **FRESH-EXECUTOR: PASS** — exact paths, signatures, constants and SQL are
  in the plan; every non-obvious decision carries its Clarify id.
- [x] **SAFETY: PASS** — each risky task has a rollback line. Irreversible /
  human-checkpoint items are flagged: T24's prod pre-audit SELECT before any
  deploy; T21's rules-door commit (marker + guard + own commit + journal + a
  fresh zero-context wording reader); T15's corpus gate is a go/no-go.
- [x] **RELOCATIONS: N/A** — the phase moves and renames no file. Symbol
  RETIREMENTS were path-grepped instead and every hit has a repoint step:
  `final_check` (6 files), `_run_operator`/`_build_prompt` (5),
  `BoardTemplates.could_not_process` (4 lab-only — Clarify C8),
  `not_arrived_yet` (3), `write_in_girl_topic` (7 incl. docs),
  `queued_line` (4), `download_retrying` (6).
- [x] **OBSERVABILITY: PASS** — 11 new structured events named in T27, each
  INFO-on-prod, `*_started`/`*_completed` paired, carrying `flow_run_id` +
  `send_id`; the two ERROR events (`lab_relay_duty_unbacked`,
  `identity_candidate_dropped`) reach the error topic; the park-wide pairing
  guard and the per-project enumeration lock both cover them.
- [x] **ERROR-SURFACING: PASS** — every prod-reachable failure path names its
  `logger.error`/`logger.exception`: sink failures (`_report_milestone`), the
  summary turn (H1 re-due + `_throttled_error_topic`), the size refusal (a
  bilingual in-topic line so the lab is never left silent — `logging.md` §5),
  the two guard alert events.
- [x] **GROUND-TRUTH: PASS** — the §3a ledger has a proven, cited line for every
  named dep, covering constructor + call + errors + native retry + schema limits,
  not the happy path alone; all facts were read from the INSTALLED packages this
  session. Internal facts a task's correctness depends on carry file:line
  (`brain_dialog.py:651-657/669/733/747-755`, `bot.py:413-500`,
  `claim_guard.py`, `014_contact_phones_unique.sql`, `config.py:110`,
  `test_migrate_fresh_db.py:77`, `delivered_refs.py:117-121`,
  `contact_form_service.py:196-291`, `webapp/src/i18n.js:147`). No deferral was
  needed; none is silently assumed.
- [x] **CROSS-REFS: PASS** — after the final numbering, every internal pointer
  was re-checked: Clarify C1–C15 are each cited from the task that consumes them
  (C1 SUPERSEDED by C15→T18, C2→T1/T17, C3→T10, C4→T24, C5→T13/T15, C6→T24,
  C7→T14, C8→T16, C9→T16, C10→T13, C11→T12, C12/C13→T5/T7, C14→T14/T16); after
  the owner's 2026-08-03 reversal the whole doc was re-grepped for `reaction`
  and every surviving mention now either records the superseded fact or states
  the deletion — no task still builds one; every `T<N>` reference
  in §5, §6 and §7 points at the intended task; the T9 ordering correction is
  stated in BOTH §5's graph note and T9's own body.
- [x] **RED-FIXTURES: PASS** — every fixture claimed to fail was proven against
  live code THIS session: C2's shape was executed
  (`split_silent_line`/`parse_reply_markers` probe — output in Clarify C2);
  C4's premise was disproven by reading the shipped writer and the deployed
  migration; C1 by the installed aiogram docstring; C3 by the function's
  signature; C6/C9 by the file listing and the baseline JSON. T1 is explicitly
  marked **PASS-on-first-run** (it pins existing behaviour, not a red fixture) so
  the executor is not taught a false lesson. T15/T16/T5/T13's «expect FAIL» are
  new-module `ImportError`/`AttributeError`/`TypeError` cases — trivially red and
  exempt.
- [x] **PATH-PIN: PASS** — every cited path was verified to exist
  (`ls`/grep this session) or is explicitly marked NEW: `slot_matcher.py` (T15),
  `026_phone_digits_check.sql` (T24), `test_brain_markers_silent_contract.py` (T1),
  `test_activity_touch_points.py` (T3), `test_capture_coverage_matrix.py` (T20),
  `test_topic_tail_lifecycle.py` / `test_clean_batch.py` (T28),
  `test_slot_matcher*.py` (T15), `test_producer_guard.py` (T23),
  `others/probe_*.py` (T2, T10 — gitignored).
- [x] **BLAST-GREP: PASS** — (a) hardcoded counts: `tests/libs/test_migrate_fresh_db.py:77`
  `applied == 55 → 56` named in T24. (b) apply order: migration 026 lives in
  `call_bot`, FKs nothing across namespaces — no cross-namespace order proof
  needed. (c) ban/scope lists: no drift-lock `_SCOPE` tuple both bans and
  mandates the same file. (d) ratchets: no new `# noqa` anywhere (the
  `_FileCtx` bundling pattern is used instead); no new `container.get` — the
  per-file pins 2/9 stay; the file-length allowlist may HEAL and T16 handles it
  (C9). (e) boundary guards per touched package, each with its update step:
  `tests/apps/lab/test_no_direct_group_io.py` (unchanged — T18 adds no transport call),
  `tests/apps/lab/features/board/test_card_parse_mode_boundary.py` (T7's
  markup-only strip rides `card_ops`),
  `tests/apps/potential/drift_locks/test_one_boundary.py` (T12 CALLS the fold),
  `tests/libs/vision/test_doc_type_vocabulary.py` + `test_perception_contract.py`
  (T13 extends the walked tuple, keeps the positional arg),
  `tests/apps/lab/features/board/test_panel_special_slots_drift.py` (T15's
  aliases), `tests/apps/lab/test_logging_events.py` +
  `tests/test_rule_guards_drift.py` pairing guard (T27),
  `tests/apps/lab/test_lab_operator_brain_drift.py` (T25),
  `tests/libs/middleware/test_content_filter_drift.py` (unaffected — no new
  `waiting_*` state), `tests/tooling/dry/test_dry_skill.py` (T27's card edits
  keep the shard shape and the 250-line cap).
- [x] **REUSE-CATALOG: PASS** — §3b names the 11 `cards-*.md` shards read, the
  symbol-shard greps, the nine reused components with the card clause that
  authorizes each extension, the three genuinely-new components, and the two
  recorded wrong-abstraction verdicts this plan deliberately does NOT violate.
