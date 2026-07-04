# Конвейер-1в · Producer (D1–D4) — implementation plan

> **For agentic workers:** execute per `dev-execute` (main context, NO subagents). Steps use
> checkbox (`- [ ]`) syntax for tracking. Design (the SPEC):
> `docs/development/plans/2026-07-04-conduit-1c-producer-design.md` — read it IN FULL first.

**Goal:** ship the buttonless brain-conducted 🧪 producer — `brain_dialog` engine + collapse in
`libs/flows/`, 4 MCP tools with code seatbelts, `SENT_TO_LAB` event, passport data model +
MRZ, `lab_partners` registry swap, `libs/lab_link` port — with the full suite green.

**Architecture:** the manager types / drops a passport photo in a DM dialog; the
`manager-operator` brain (surface `MANAGER_ANALYSES`) conducts via `ClaudeProcessManager.send
(tool_context=…)`; CODE keeps deterministic seatbelts (no-second-active-send, donor age,
DB-outcome verify after ✅) and the fold. The lab keeps working untouched until 1г; the only
potential→lab seam is the new `libs/lab_link` port.

**Tech stack:** Python 3.13, aiogram 3.29.1 (Bot API 10.1), claude-agent-sdk (installed),
asyncpg, Dishka, structlog, pytest -n auto.

## Global constraints

- Big-bang: build on `master`, NO deploy, NO push (foundation §17).
- DB additive-only; `managers.lab_id` COLUMN stays (dead) — database.md §19.
- Payloads `full_ru`/`full_uz` ONLY (handlers.md §40); `short_*` never written.
- Every trainee-facing string via `_t(ru, uz)` + a UZ-branch test (templates.md §11).
- Business dates via `business_today()`/`now_tashkent()` ONLY (timezone.md).
- `.claude/rules/*`, `CLAUDE.md`, skills = READ-ONLY (see Clarify log C11/C12 for the two
  rule-sync items that become owner-proposals at hand-off).
- Every commit mypy-green (`uv run mypy libs apps` on touched trees) + suite-green for the
  task's targeted tests; `/lint` runs at Post-work only (owner 2026-07-04).
- Test run command (testing.md §1): `uv run pytest tests/apps/call_bot/ tests/libs/
  tests/apps/potential/` (~15 s); full `uv run pytest tests/` for the final task.
- UI latency: no handler blocks >500 ms — every LLM turn goes through
  `fire_and_forget_stream` + busy FSM state (existing pattern).
- Line length ≤88 in all snippets below.

## Skill audit trail (dev-plan §2)

| Skill | read/skip | Why |
|---|---|---|
| python-idioms | READ | every line of new code (guards, walrus, EAFP, batched) |
| error-handling-patterns | READ | handler matrix, `raise from`, no log-and-raise, except* |
| structured-logging | READ | logging.md 100% behavioural capture on every new path |
| python-testing-strategies | READ | TDD per task, AsyncMock at boundaries, factory fixtures |
| python-layered-architecture | READ | new `libs/lab_link` port + `libs/flows` engine placement; Protocol-with-consumer rule |
| python-design-patterns | READ | Adapter (lab_link), Strategy-as-callbacks (collapse policy), no speculative classes |
| async-python-patterns | READ | fire-and-forget via strong-ref set (existing `fire_and_forget_stream`), aclosing, no bare create_task |
| telegram-features | READ | deleteMessages 100-cap, edit error strings, callback 64-byte budget, middleware order |
| postgres-patterns | READ | mig 018/019/lab-003 DDL, `$1` params, FK indexes, UNION query for identity search |
| redis-patterns | READ | FSM scratch in Redis (via aiogram storage — no new raw Redis keys), anchor msg-id update |
| test-quality | READ | property test for the md converter (roundtrip/pass-through property) |
| python-performance | SKIP | no hot path: producer runs are per-girl occasional; identity search = one indexed query; no loops over queries (N+1 guarded in Task 12 SQL) |
| fastapi-patterns | SKIP | no `api/` route touched (grep: no change under `apps/*/api/`, `libs/api/`) |
| docker-patterns / docker-networking-images | SKIP | no compose/deployment change (`.env` identity vars removed from Settings only — Task 9) |
| mock-telegram-server | SKIP (verified) | no NEW Bot API method: engine uses sendMessage / editMessageText / deleteMessages / editMessageReplyMarkup — all already routed in `tests/mock_server/server.py::_route_method` (verified this session); inbound photo updates already served (lab e2e) |
| tighten-types / try-except | Execute-time audit skills (per dev-plan §2) — run at Execute on new code |
| pre-mortem | SKIP | design §5 already ran the grill; mitigations baked into tasks |

## External-API verification ledger (dev-plan §3) — all proven, none from memory

- **aiogram 3.29.1 (installed, verified by import this session)**
  - [x] `Bot.delete_messages(chat_id, message_ids: list[int], request_timeout=None) -> bool`
    (signature printed from installed package); 100-id cap per call honored by the EXISTING
    `libs/telegram/delete_messages.py::delete_messages_chunked` (reused, not re-written).
  - [x] Edit/delete error classes: `TelegramBadRequest`/`TelegramNotFound`/
    `TelegramForbiddenError`/`TelegramRetryAfter` — same set the codebase already catches
    (`text_input_cli.py`, `edit_message.py`); telegram-features skill error matrix read.
  - [x] Retry: no aiogram auto-retry on user calls; engine reuses the existing
    fire-and-forget + suppress patterns; `TelegramNetworkError` propagates (handlers.md §18).
  - [x] callback_data ≤64 bytes: engine reuses EXISTING `FlowStepCb` (prefix `fls`) — no new
    CallbackData class → no budget change (mock validator enforces).
- **claude-agent-sdk (installed, verified by dataclass-field introspection this session)**
  - [x] All `ClaudeAgentOptions` fields the engine relies on exist: model/cwd/max_turns/tools/
    system_prompt/setting_sources/plugins/skills/allowed_tools/disallowed_tools/mcp_servers/
    session_store/resume/max_buffer_size. The engine adds NO new SDK surface — it calls the
    existing `ClaudeProcessManager.send(tool_context=…)` and `run_once` only.
  - [x] Errors/retry: handled INSIDE `ClaudeProcessManager.send` (idle timeout, resume retry,
    `ClaudeSDKError`) — engine consumes `StreamEvent` and `run_once`'s
    `(final_text, error_text)`; classification via `ClaudeBannerTemplates.classify_error`.
  - [x] MCP: `create_sdk_mcp_server` + `@tool` already wrapped by `libs/llm/mcp/server.py`;
    new tools only call `register_tool` (registry contract read this session).
- **json.JSONDecoder().raw_decode (stdlib, verified executable this session)**
  - [x] `raw_decode('{…} garbage') -> (obj, end)`; truncated JSON raises `JSONDecodeError`.
- **ICAO 9303 check digits (verified EXECUTABLE against the official specimens this session)**
  - [x] 7-3-1 weights, mod 10, `<`=0, A..Z=10..35 reproduces the ICAO worked examples:
    doc `L898902C<`→3, DOB `740812`→2, expiry `120415`→9.
  - [x] TD3 composite = line2[0:10]+[13:20]+[21:43] → specimen digit 0 reproduced.
  - [x] TD1 composite = line1[5:30]+line2[0:7]+[8:15]+[18:29] → specimen digit 6 reproduced.
  - Note: Uzbek ID-card MRZ layout is not publicly specified (spike 2026-07-04); mismatch is
    NON-blocking by design (⚠️ warning line only) — TD1/TD3 spans above are the contract.
- **google-genai 2.10.0** — [x] SKIP with proof: §4.12 changes ONLY our
  `parse_document_reply` (pure Python); the Gemini call shape is untouched.
- **No new third-party library** is added. MRZ check digits are ~15 lines of pure stdlib
  (design §4.7: the reference lib is GPL-3.0 — approach only, no dependency).

## Norms & safeguards

- Logging: every new flow binds `flow_run_id` (uuid4) and emits `*_started` / step events /
  `*_completed` at INFO with `manager_id`+`contact_id`; full prompts + full replies logged
  untruncated (logging.md §2, §4). Raw button/message capture stays with
  `BehaviourLogMiddleware` — handlers emit business events only.
- Errors: user-waiting paths always end in a bilingual banner + `logger.error`/`exception`
  (→ error topic); LLM errors route through `log_claude_error` (templates.md §14). No silent
  failure; log-OR-raise per layer.
- DI: new providers in their OWN files under `apps/*/providers/` (auto-discovered);
  MCP tools resolve deps by opening a FRESH request sub-container
  `async with ctx.container() as req:` (the pattern `apps/lab/features/board/__init__.py`
  already uses) — never a captured closed container (MCP1 lesson).
- Monorepo: `apps/potential` imports `libs.lab_link` ONLY — never `apps.lab` (drift-locked in
  Task 3); `libs/lab_link` imports stdlib/typing only.
- Handlers thin; `@inject` AFTER `@router`; CANCEL handlers carry `StateFilter`
  (handlers.md §34 — drift-locked); PotCard-style dispatch reads `opened_contact_id` from
  session (§35 — new dispatcher added to `test_card_no_fsm_read.py::_SCOPE`).
- Migrations: `IF NOT EXISTS`, additive; never edit an applied file; indexes on every new
  FK/WHERE column.

## Clarify log — every ambiguity closed (nothing open; Plan asks the owner NOTHING)

- **C1 `read_file` surface set.** The design lists “open `read_file` to `MANAGER_ANALYSES`”
  — the installed `libs/llm/mcp/tools/read_file.py` ALREADY contains
  `Surface.MANAGER_ANALYSES` (shipped 1a/1b). Resolution: NO code change; Task 13 adds a
  pinning test so the gate can’t silently regress.
- **C2 `format_full_text_block`.** Design §4.3 says “route the accordion body through
  `md_to_telegram_html` instead of bare escaping” — the current code ALREADY routes through
  the converter. Resolution: Task 1 only adds links + the pass-through property test; no
  render change beyond what the converter itself gains.
- **C3 `ToolContext.role` after `ManagerRole.LABORATORY` removal.** `ToolContext.role` is
  a required `ManagerRole` and `lab_intake_service.py:425` passes `LABORATORY`. Resolution
  (type-level consequence of the owner-locked removal, not a behaviour fork):
  `ToolContext.role: ManagerRole | None = None` — `None` = surface-authenticated caller
  (lab operator from the whitelist, no managers row). `_tool_visible` role branch becomes
  `ctx.role is not None and ctx.role in tool.roles`; `server.py` logs
  `role=ctx.role.value if ctx.role else None`. QA path unchanged (always passes a role).
- **C4 lab seeding.** Design says “dev: `run_seed`” — no `run_seed` exists in the repo
  (verified grep this session; only `register_redis_hook_globally` remains). Resolution:
  seeding = a documented SQL INSERT recipe in the lab system spec (Task 16) for BOTH dev
  and prod; no seed code.
- **C5 confirm sentinel (design left “fixed at Plan”).** The brain ends a confirm message
  with a line containing ONLY `[[CONFIRM]]` (last non-empty line). Engine contract:
  `split_confirm_sentinel(text) -> tuple[str, bool]` strips that line BEFORE
  `md_to_telegram_html`; detection is `line.strip() == "[[CONFIRM]]"` on the last non-empty
  line — never regex over free text. The sentinel is written into
  `ai/common/rules/dialog-output.md` (Task 15) with “output the marker EXACTLY, on its own
  final line, on every confirm”.
- **C6 engine ↔ DI boundary.** `libs/flows/brain_dialog.py` cannot import potential types.
  Resolution: the engine exposes pure async functions + `BrainDialogSG` + frozen dataclasses
  (`DialogTarget`, `CollapsePolicy`, `BrainTurnDeps`); ALL project-specific behaviour
  (entry-screen render, anchor re-render, outcome snapshot/verify, capture) enters as
  callbacks/values. The aiogram router + `@inject` live in the potential adapter
  (`producer_dialog.py`, Task 14). `ClaudeProcessManager`, `run_once`, banners, i18n,
  `send_llm_text`, `delete_messages_chunked` are libs→libs imports (allowed).
- **C7 ✅ DB-outcome seatbelt shape.** Design: “re-fetches the fold and checks the EXPECTED
  outcome”. Deterministic contract: BEFORE sending the `CONFIRMED` turn the adapter
  snapshots `OutcomeSnapshot(max_event_id, program_type, max_passport_id)` for the contact;
  AFTER the turn ends it re-reads; success ⇔ any of: a new `candidate_events` row with
  `id > max_event_id` and type in {`sent_to_lab`, `contact_link_suspected`} · `program_type`
  changed · a new `contact_passports` row. Absent → error banner + `logger.error`
  (topic) + back to `in_dialog`; `ToolSignals` drives only the toast (design F7).
- **C8 content rules for the new SG.** `BrainDialogSG.in_dialog` →
  `ContentRule(allowed={"text","photo","document"})` (new bilingual error msg);
  `BrainDialogSG.normalizing` + `BrainDialogSG.committing` → the existing `busy_rule`
  («дождитесь…»). `in_dialog` is not a `waiting_*` state so the content-filter drift-lock
  does not force it; registered explicitly in `_register_text_states` (Task 14).
- **C9 apply-passport writer.** Contact `name`/`date_of_birth` update = new
  `apply_passport(contact_id, *, name, date_of_birth)` method on the potential contacts
  writer repo (same repo family that already writes `program_type`); `contacts.age` column
  is NOT touched (design §4.7: age becomes display-derived when DOB present; the stored
  anketa age stays for passport-less contacts). UI donor gates keep reading `contact.age`
  (display heuristics); the AUTHORITATIVE donor check is the tool seatbelt on passport DOB.
- **C10 `Contact` model.** `SELECT *` + `Contact.model_validate(dict(row))` everywhere
  (verified) → adding `date_of_birth: date | None = None` to `libs/models/contact.py` is
  additive-safe. `Manager` drops `lab_id` — Pydantic default config ignores extra row keys,
  so the dead DB column is harmless.
- **C11 timezone.md sync.** `display_age` uses `business_today()` — timezone.md’s own
  MANDATORY-sync rule demands a table row, but rules are owner-governed. Resolution: do NOT
  edit the rule; surface the one-line row addition as an owner-proposal in the hand-off
  (Execute must not edit `.claude/rules/*`).
- **C12 CLAUDE.md budget note (design §4.13).** CLAUDE.md is owner-governed → the “producer
  adds Opus turns per send” budget note becomes an owner-proposal at hand-off, not a task.
- **C13 relocation blast (re-grepped this session — design under-counted).** Deleting
  `program_choice.py` + `analyses_picker.py` touches: `handlers/__init__.py` (imports +
  2 `include_router`), `submenu_handler.py`, `donor_verdict_ok.py` (docstring only),
  `track_state/analysis.py` (comment only) and tests: `test_program_choice.py`,
  `test_program_choice_always_s39.py`, `test_program_choice_s39.py`,
  `test_program_choice_s62.py` (design said ×3 — there are FOUR),
  `test_analyses_picker.py`, `templates/test_program_choice_bilingual.py`,
  `test_flow_screen_builder_track_context.py` (maps `analyses_picker.py`),
  `test_register_all_track_b.py` (expects `analyses_picker`),
  `test_callback_budget.py::test_program_choice_packed_size…`. All handled in Task 14.
- **C14 lab-registry blast (re-grepped — wider than design §4.9’s 9 test files).**
  `ManagerRole.LABORATORY` / `LabConfig` / `lab_surface_allowed` also appear in:
  `tests/libs/llm/mcp/test_registry.py`, `test_read_file_tool.py`, `test_server.py`,
  `tests/apps/lab/test_mcp_tools.py`, `tests/libs/models/test_manager.py`,
  `test_enums.py`, `tests/apps/call_bot/features/trainee/test_trainee_access_roles.py`,
  `tests/apps/lab/scenarios/conftest.py` — 17 test files total. All enumerated in
  Tasks 9/10.
- **C15 producer-tool DI scope.** Tools receive the APP container in `ToolContext`;
  REQUEST-scoped deps (repos, services, `LabDispatcher`) are resolved by opening a fresh
  request sub-container inside the tool (existing `is_allowed` pattern). No APP-scoping of
  request services.
- **C16 first-turn prompt blocks.** Labelled blocks (conductor contract):
  `ROLE`/`HISTORY`/`STATE`/`INPUT`. HISTORY = `build_advisor_context(scope=MANAGER)`
  (Task 8 teaches it `SENT_TO_LAB`); STATE gains `LABS:` lines (active `lab_partners`
  rows: id · name · address) + `TODAY: <business_today() ISO>`; INPUT = manager text or
  `[файл получен: <kind>]` marker for a captured file. Subsequent turns send INPUT only
  (SDK session memory carries the rest — same as today’s flows).
- **C17 `SENT_TO_LAB` and the manual ACTIVE flows.** `compute_analyses` treats it exactly
  like `ACTION_SCHEDULED(kind=analysis)` incl. `chain.start(ev.id)` +
  `appointment_event_id=ev.id` — the transitional 🟢/📅/❌ flows keep chaining on
  `previous_event_id` untouched (verified against `compute_analyses.py` chain mechanics).
- **C18 report funnel.** `event_query.scheduled(events, "analysis")` must count
  `SENT_TO_LAB`; `detailed_rows` opens the ANALYSES block for it (due =
  `appointment_date`, retake flag from payload). Other kinds untouched.
- **C19 engine reply keyboards.** Sentinel present → rows
  `[✅ Подтверждаю][✏️ Исправить] / [◀ Отмена]` (existing `FlowStepCb` actions).
  Sentinel absent (❓/⚠️/💬/acknowledgement) → single `[◀ Отмена]`. Typed input stays open
  in `in_dialog` (uniform-✏️ superseded ON THIS ENGINE ONLY — design §4.1); ✏️ strips
  buttons only.
- **C20 capture path for manager files.** DM photo/document → `bot.get_file` →
  `bot.download(file, destination=scratch)` (same non-video branch as
  `lab_intake_service.intake_file`) → `FileCaptureService.capture(source=FileSource.MANAGER,
  contact_id=<opened contact>, created_by=tid)` → feed brain with
  `ToolContext(file_id=<telegram file_id>)`; FSM `last_file_id` updated. Capture failure:
  `logger.exception` (topic) + bilingual banner; the turn is NOT sent (file would be
  unreadable) — the manager retries; `telegram_file_id` persists in the message.
  Nuance vs design §4.4 “park exactly like the lab path”: the DM surface has no intake
  queue to park into; a GCS-only failure does NOT raise (FileCaptureService swallows it —
  the row + telegram_file_id persist, 1d reconciliation re-uploads), so the only hard
  “capture failure” is a download/DB error → banner + manual retry preserves the
  never-lost + never-silent invariants the design’s sentence encodes.
- **C-Exec-1 (Execute 2026-07-04): the passports migration lives in the `conduit`
  namespace, NOT `call_bot/018`.** Found at Task 7 RED→GREEN: `MIGRATION_NAMESPACES`
  applies `call_bot → potential → lab → conduit` in order, and `call_bot.files` is
  created by `conduit/001_files.sql` — so on a FRESH database (per-worker test
  template; the future big-bang prod apply) a `call_bot/018` DDL with
  `file_id … REFERENCES call_bot.files(id)` fails with UndefinedTableError before
  the conduit namespace runs. The DDL itself is UNCHANGED (design §4.7 verbatim);
  only the file moves → `db/migrations/conduit/003_passports_dob.sql`. Task 9's
  `call_bot/019_lab_partners.sql` references nothing outside call_bot → stays put.

- **C-Exec-2 (Execute 2026-07-04): `producer_dialog.py` is NOT added to
  `test_card_no_fsm_read.py::_SCOPE`.** The plan's Task 14 file list said to add it,
  but that drift-lock bans EVERY `state.get_data()` line in scoped files ("no
  legitimate FSM-data reads"), while the SAME plan's adapter contract mandates
  per-flow FSM scratch (`contact_id`, `entry_msg_id`, `dialog_msg_ids`,
  `last_file_id`, `first_turn_done`) written at flow ENTRY — the sanctioned
  two-store-split pattern (handlers.md §35: flow scratch lives in FSM; only CARD
  DISPATCH files read session.opened_contact_id). The dialog is a FLOW: its entry
  receives `contact_id` from the submenu dispatch (which reads the session) and
  stashes it; adding the file to `_SCOPE` would fail on its legitimate reads. The
  CANCEL drift-lock glob addition (`producer_dialog.py` in `_flow_files()`)
  stands as planned.

## Task graph

| # | Task | Depends on | [P]? |
|---|---|---|---|
| 1 | `md_to_telegram_html` links + pass-through property test | — | [P] |
| 2 | `libs/core/mrz.py` check digits (TD3+TD1) | — | [P] |
| 3 | `libs/lab_link` port + boundary drift-lock | — | [P] |
| 4 | Vision parser hardening (`raw_decode`-first) | — | [P] |
| 5 | `libs/flows/dialog_collapse.py` | — | [P] |
| 6 | `libs/flows/brain_dialog.py` engine | 1, 5 | |
| 7 | mig `call_bot/018` + `contact_passports` repo + apply-passport + `display_age` | 2 | |
| 8 | Events: `SENT_TO_LAB` + `CONTACT_LINK_SUSPECTED` — enum, fold, advisor, report | — | [P] |
| 9 | mig `call_bot/019` `lab_partners` + DB registry (`LabConfig` move, delete `libs/core/lab_registry.py`) | — | |
| 10 | `ManagerRole.LABORATORY` removal + operator-whitelist auth + `ToolContext.role: … \| None` | 9 | |
| 11 | mig `lab/003` + `SendService.create_send` ext + `LabDispatcher` adapter + provider | 3, 9 | |
| 12 | `identity_search` service + labs reader (tool itself = Task 13) | 7, 9 | |
| 13 | Producer writer tools `send_to_lab`/`link_by_passport`/`set_switch_program` + provider | 7, 8, 11, 12 | |
| 14 | Producer feature rewrite (dispatch → dialog; delete program_choice/analyses_picker; capture; E2E) | 6, 13 | |
| 15 | Brains: conductor refine + `dialog-output.md` + `8-producer.md` + config `common` wiring + lab dedupe | 6 | |
| 16 | Knowledge-sync (specs, manager skill, logging-events) + FULL suite + hand-off inputs | all | |

Tasks 1–5 are truly independent of each other. Execute strictly in numeric order otherwise
(every commit stays mypy-green; migrations land with their first reader).

---

### Task 1: `md_to_telegram_html` — links

**Files:**
- Modify: `libs/telegram/markdown_html.py`
- Test: `tests/libs/telegram/test_markdown_html.py` (extend the existing file)

**Interfaces:**
- Produces: `md_to_telegram_html(text: str) -> str` now also converts
  `[label](https://…)` and `[label](tg://user?id=…)` to `<a href="…">label</a>`;
  every other scheme stays literal escaped text (injection guard, design §4.3).

- [ ] **Step 1 — failing tests** (append to the existing test module):

```python
import string

from hypothesis import given
from hypothesis import strategies as st


def test_https_link() -> None:
    out = md_to_telegram_html("see [сайт](https://example.com/a?b=1)")
    assert out == 'see <a href="https://example.com/a?b=1">сайт</a>'


def test_tg_user_link() -> None:
    out = md_to_telegram_html("[Anna](tg://user?id=123)")
    assert out == '<a href="tg://user?id=123">Anna</a>'


def test_rejected_scheme_stays_literal() -> None:
    out = md_to_telegram_html("[x](javascript:alert(1))")
    assert "<a" not in out and "javascript:alert(1)" in out


def test_label_is_escaped_and_md_converted() -> None:
    out = md_to_telegram_html("[<b> & **x**](https://e.com)")
    assert out == '<a href="https://e.com">&lt;b&gt; &amp; <b>x</b></a>'


def test_url_amp_escaped() -> None:
    out = md_to_telegram_html("[a](https://e.com/?a=1&b=2)")
    assert 'href="https://e.com/?a=1&amp;b=2"' in out


@given(st.text(alphabet=string.ascii_letters + string.digits + " .,!?—:;абвгд\n"))
def test_plain_text_passes_through_unchanged(text: str) -> None:
    # Property (design §4.3 self-check): md-less, html-less text is byte-identical
    # after conversion — old plain-text payloads in accordions cannot change.
    assert md_to_telegram_html(text) == text
```

- [ ] **Step 2 — run, expect FAIL** (`test_https_link` etc. — no link support yet):
  `uv run pytest tests/libs/telegram/test_markdown_html.py -q`
- [ ] **Step 3 — implementation.** Add a link pass that runs BEFORE the inline pass on the
  RAW text (so the URL is not entity-escaped inside the regex), emitting the anchor with an
  escaped href and a recursively converted label:

```python
_LINK = re.compile(r"\[([^\]\n]+?)\]\(((?:https://|tg://user\?id=)[^)\s]+)\)")


def _convert_inline(text: str) -> str:
    inline = _TOKEN.sub(_replace, _html.escape(text))
    return _HEADING.sub(r"<b>\1</b>", inline)


def md_to_telegram_html(text: str) -> str:
    parts: list[str] = []
    pos = 0
    for m in _LINK.finditer(text):
        parts.append(_convert_inline(text[pos : m.start()]))
        href = _html.escape(m.group(2), quote=True)
        parts.append(f'<a href="{href}">{_convert_inline(m.group(1))}</a>')
        pos = m.end()
    parts.append(_convert_inline(text[pos:]))
    return "".join(parts)
```

  Keep the module docstring in sync (links now supported, scheme-whitelisted).
- [ ] **Step 4 — run, expect PASS** (same command; also run
  `uv run pytest tests/apps/potential/features/potential_pipeline/render/test_full_text_block.py -q`
  — accordion renders must stay green, C2).
- [ ] **Step 5 — mypy + commit:** `uv run mypy libs/telegram/markdown_html.py` →
  `git add -A && git commit -m "feat(libs): md_to_telegram_html link support (1c §4.3)"`

**DoD:** the 6 new tests pass; property test green over 200 examples; full render-test
subtree green. **Risk/rollback:** pure function — revert the commit; no data touched.

---

### Task 2: `libs/core/mrz.py` — ICAO 9303 check digits

**Files:**
- Create: `libs/core/mrz.py`
- Test: `tests/libs/core/test_mrz.py` (NEW)

**Interfaces:**
- Produces:
  `check_digit(field: str) -> str` · `verify_td3(line2: str) -> MrzVerdict` ·
  `verify_td1(line1: str, line2: str) -> MrzVerdict` ·
  `verify_mrz(mrz: str) -> MrzVerdict | None` (dispatch by shape: 2×44 → TD3, 3×30 → TD1,
  else `None` = shape unknown, non-blocking). `MrzVerdict` = frozen dataclass
  `(doc_number_ok: bool, dob_ok: bool, expiry_ok: bool, composite_ok: bool)` with
  `@property ok -> bool` (all true). Task 13’s `link_by_passport` consumes `verify_mrz`.

- [ ] **Step 1 — failing tests** (the ICAO specimens verified this session ARE the fixtures):

```python
from libs.core.mrz import check_digit, verify_mrz, verify_td1, verify_td3


def test_check_digit_icao_examples() -> None:
    assert check_digit("L898902C<") == "3"
    assert check_digit("740812") == "2"
    assert check_digit("120415") == "9"


def test_td3_specimen_all_ok() -> None:
    v = verify_td3("L898902C36UTO7408122F1204159ZE184226B<<<<<10")
    assert v.ok and v.composite_ok


def test_td3_tampered_doc_number_fails() -> None:
    v = verify_td3("L898902C46UTO7408122F1204159ZE184226B<<<<<10")
    assert not v.doc_number_ok and not v.ok


def test_td1_specimen_all_ok() -> None:
    v = verify_td1(
        "I<UTOD231458907<<<<<<<<<<<<<<<", "7408122F1204159UTO<<<<<<<<<<<6"
    )
    assert v.ok


def test_dispatch_shapes() -> None:
    td3 = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\n" \
          "L898902C36UTO7408122F1204159ZE184226B<<<<<10"
    assert verify_mrz(td3) is not None
    assert verify_mrz("garbage") is None
```

- [ ] **Step 2 — run, expect FAIL** (module absent):
  `uv run pytest tests/libs/core/test_mrz.py -q`
- [ ] **Step 3 — implementation** (pure stdlib; spans exactly as verified in the ledger):

```python
_WEIGHTS = (7, 3, 1)


def _value(ch: str) -> int:
    if ch == "<":
        return 0
    if ch.isdigit():
        return int(ch)
    return ord(ch) - ord("A") + 10


def check_digit(field: str) -> str:
    total = sum(_value(c) * _WEIGHTS[i % 3] for i, c in enumerate(field))
    return str(total % 10)
```

  `verify_td3(line2)`: guard `len == 44`; doc=`[0:9]` vs `[9]`, dob=`[13:19]` vs `[19]`,
  expiry=`[21:27]` vs `[27]`, composite=`[0:10]+[13:20]+[21:43]` vs `[43]`.
  `verify_td1(l1, l2)`: guard `len == 30` each; doc=`l1[5:14]` vs `l1[14]`,
  dob=`l2[0:6]` vs `l2[6]`, expiry=`l2[8:14]` vs `l2[14]`,
  composite=`l1[5:30]+l2[0:7]+l2[8:15]+l2[18:29]` vs `l2[29]`.
  `verify_mrz(mrz)`: split lines, strip, dispatch by (2, 44) / (3, 30); wrong shape → `None`.
  Non-alnum/`<` characters → treat the field check as failed, never raise (EAFP guard:
  `_value` on unexpected char returns a garbage weight — pre-validate with
  `all(c.isalnum() or c == "<" for c in field)` and return a failed verdict).
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(libs): ICAO 9303 MRZ check digits (1c §4.7)"`

**DoD:** specimens verify; tampered digit detected; unknown shape returns `None` (no raise).
**Risk/rollback:** pure functions; revert commit.

---

### Task 3: `libs/lab_link` port

**Files:**
- Create: `libs/lab_link/__init__.py`
- Test: `tests/libs/lab_link/test_port_boundary.py` (NEW)

**Interfaces:**
- Produces (design §4.10 verbatim, plus the closed program set):

```python
"""libs/lab_link — the ONLY potential→lab seam (foundation §17). Imports
stdlib/typing ONLY (drift-locked)."""

from __future__ import annotations

from datetime import date
from typing import Literal, Protocol

type LabLinkProgram = Literal["surrogate", "surrogate_donor", "donor"]


class LabDispatcher(Protocol):
    async def create_send(
        self,
        *,
        contact_id: int,
        lab_id: int,
        program: LabLinkProgram,
        passport_file_id: str,
        passport_name: str,
        appointment_date: date,
        note_uz: str = "",
    ) -> int: ...
```

- [ ] **Step 1 — failing drift-lock test:**

```python
import ast
from pathlib import Path

_ALLOWED_ROOTS = {"datetime", "typing", "collections", "__future__"}


def test_lab_link_imports_stdlib_only() -> None:
    src = Path("libs/lab_link/__init__.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] in _ALLOWED_ROOTS, node.module
        elif isinstance(node, ast.Import):
            for a in node.names:
                assert a.name.split(".")[0] in _ALLOWED_ROOTS, a.name


def test_potential_never_imports_apps_lab() -> None:
    hits = [
        p
        for p in Path("apps/potential").rglob("*.py")
        if "apps.lab" in p.read_text(encoding="utf-8")
    ]
    assert hits == []
```

- [ ] **Step 2 — run, expect FAIL** (file absent → `FileNotFoundError`).
- [ ] **Step 3 — create the package** with the code above.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(libs): lab_link LabDispatcher port (1c §4.10)"`

**DoD:** both drift-locks green; port values string-identical to `LabProgram` (enum-boundary
discipline — coerced at each edge, Task 11/13). **Risk/rollback:** additive file; revert.

---

### Task 4: vision parser hardening — `raw_decode` first

**Files:**
- Modify: `libs/llm/engine/document_reader.py` (`parse_document_reply`)
- Test: `tests/libs/llm/engine/test_document_reader.py` (EXISTS — verified; the module
  that already tests `parse_document_reply`)

**Interfaces:** unchanged — `parse_document_reply(text: str) -> DocumentFacts`.

- [ ] **Step 1 — failing tests.** IMPORTANT fixture note (verified EXECUTABLE against the
  live parser this session): plain trailing prose WITHOUT braces (e.g.
  `'{…} Вот JSON.'`) ALREADY parses today — first-`{`-to-last-`}` spans exactly the
  object. The genuinely-red shapes are a `}` inside the tail (a second object / stray
  brace makes `rfind("}")` swallow the garbage). Use THESE:

```python
def test_second_object_in_tail_recovered() -> None:
    facts = parse_document_reply(
        '{"doc_type": "passport", "fields": {}} Дополнительно: {"note": "x"}'
    )
    assert facts.parse_ok and facts.doc_type == "passport"


def test_stray_closing_brace_recovered() -> None:
    facts = parse_document_reply('{"doc_type": "passport"}}')
    assert facts.parse_ok and facts.doc_type == "passport"


def test_truncated_json_still_unreadable() -> None:
    facts = parse_document_reply('{"doc_type": "passp')
    assert not facts.parse_ok and facts.doc_type == "unreadable"
```

- [ ] **Step 2 — run, expect FAIL** — the two recovery tests are RED today (both return
  `unreadable`, verified this session); the truncated test is green from the start
  (regression pin).
- [ ] **Step 3 — implementation** (design §4.12): in `parse_document_reply`, before the
  current `_extract_json_block` path:

```python
    start = text.find("{")
    if start != -1:
        try:
            data, _end = json.JSONDecoder().raw_decode(text[start:])
        except ValueError:
            data = None
        if isinstance(data, dict):
            ...  # build DocumentFacts exactly like the existing dict branch
```

  Extract the existing “dict → DocumentFacts” construction into a small
  `_facts_from_dict(data, raw)` helper so both paths share it (DRY); fall through to the
  current fence-strip + outermost-braces path, then the `unreadable` fallback.
- [ ] **Step 4 — run, expect PASS** + the whole existing document-reader test module green.
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "fix(vision): raw_decode-first reply parsing (1c §4.12, spike 5/61)"`

**DoD:** 3 new tests green (2 red→green recoveries + 1 regression pin); zero behaviour
change for already-parseable replies (existing tests untouched and green).
**Risk/rollback:** parser-only; revert commit.

---

### Task 5: `libs/flows/dialog_collapse.py`

**Files:**
- Create: `libs/flows/dialog_collapse.py`
- Test: `tests/libs/flows/test_dialog_collapse.py` (NEW)

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True, slots=True)
class CollapsePolicy:
    """The two project-owned seams (design §4.1 seam 5): how the fresh anchor is
    rendered and where its msg-id is persisted."""

    edit_into_anchor: Callable[[int], Awaitable[None]]  # edit msg_id → fresh card
    repost_anchor: Callable[[], Awaitable[int]]  # send fresh card → new msg_id
    save_anchor_msg_id: Callable[[int], Awaitable[None]]


async def collapse_dialog(
    bot: Bot,
    *,
    chat_id: int,
    dialog_msg_ids: list[int],
    last_bot_msg_id: int | None,
    policy: CollapsePolicy,
) -> None: ...
```

- Consumes: `delete_messages_chunked` (`libs/telegram/delete_messages.py`, 100-cap chunking
  + suppression already built — reuse, do NOT re-implement).

Behaviour (design §4.2): try `edit_into_anchor(last_bot_msg_id)` → `save_anchor_msg_id`
(same id); on `TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError` (or
`last_bot_msg_id is None`) → `mid = await repost_anchor()` → `save_anchor_msg_id(mid)` and
ADD the dead `last_bot_msg_id` to the delete list. Then
`delete_messages_chunked(bot, chat_id, <dialog ids minus the anchor id>)`. Log
`dialog_collapse_started` / `dialog_collapse_completed(edited|reposted, deleted=N)` at INFO;
a failed delete inside the chunker already logs (cosmetic, design §4.2).

- [ ] **Step 1 — failing tests** (AsyncMock bot + policy; no Telegram server needed):

```python
@pytest.mark.asyncio
async def test_happy_path_edits_last_and_deletes_rest() -> None:
    bot = AsyncMock()
    calls: list[tuple[str, int]] = []
    policy = CollapsePolicy(
        edit_into_anchor=AsyncMock(),
        repost_anchor=AsyncMock(return_value=999),
        save_anchor_msg_id=AsyncMock(),
    )
    await collapse_dialog(
        bot, chat_id=1, dialog_msg_ids=[10, 11, 12], last_bot_msg_id=12,
        policy=policy,
    )
    policy.edit_into_anchor.assert_awaited_once_with(12)
    policy.save_anchor_msg_id.assert_awaited_once_with(12)
    policy.repost_anchor.assert_not_awaited()
    bot.delete_messages.assert_awaited_once_with(1, [10, 11])


@pytest.mark.asyncio
async def test_dead_edit_falls_back_to_repost() -> None:
    bot = AsyncMock()
    policy = CollapsePolicy(
        edit_into_anchor=AsyncMock(
            side_effect=TelegramBadRequest(method=MagicMock(), message="dead")
        ),
        repost_anchor=AsyncMock(return_value=999),
        save_anchor_msg_id=AsyncMock(),
    )
    await collapse_dialog(
        bot, chat_id=1, dialog_msg_ids=[10, 12], last_bot_msg_id=12, policy=policy
    )
    policy.save_anchor_msg_id.assert_awaited_once_with(999)
    bot.delete_messages.assert_awaited_once_with(1, [10, 12])  # dead anchor deleted too
```

  (testing.md note: pytest-asyncio auto mode — the `@pytest.mark.asyncio` markers are
  optional; keep the file marker-free like its `tests/libs/flows/` neighbours.)
- [ ] **Step 2 — run, expect FAIL** (module absent):
  `uv run pytest tests/libs/flows/test_dialog_collapse.py -q`
- [ ] **Step 3 — implement** per the behaviour block above (≈50 lines; catch ONLY the three
  edit exception types; `TelegramNetworkError` propagates — handlers.md §18).
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(libs): dialog_collapse shared feature (1c §4.2)"`

**DoD:** both paths tested; anchor id always saved; the engine (Task 6) and the adapter
(Task 14) consume this exact signature. **Risk/rollback:** additive; revert.

---

### Task 6: `libs/flows/brain_dialog.py` — the conductor engine

**Files:**
- Create: `libs/flows/brain_dialog.py`
- Modify: `libs/templates/flows.py` (3 new bilingual strings, below)
- Test: `tests/libs/flows/test_brain_dialog.py` (NEW)

**Interfaces (the six seams, design §4.1 — consumed by Task 14’s adapter):**

```python
class BrainDialogSG(StatesGroup):
    in_dialog = State()      # typed input OPEN
    normalizing = State()    # busy window (model streaming) — content-blocked
    committing = State()     # post-✅ window — content-blocked


CONFIRM_SENTINEL = "[[CONFIRM]]"


def split_confirm_sentinel(text: str) -> tuple[str, bool]:
    """Strip the sentinel when the LAST non-empty line is exactly the marker.
    Returns (text_without_marker, is_confirm). Structural — never regex free text."""


@dataclass(frozen=True, slots=True)
class DialogTarget:            # seam 1
    chat_id: int
    thread_id: int | None = None


@dataclass(frozen=True, slots=True)
class BrainTurnDeps:
    bot: Bot
    manager: ClaudeProcessManager   # libs.llm — allowed import
    state: FSMContext
    target: DialogTarget
    dialog_key: int                 # seam 2 (manager = telegram_id)
    output_language: str | None     # seam 3 (None = prefix OUTPUT-LANGUAGE per UI lang)


async def feed_input(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    tool_context: ToolContext,      # libs.llm.mcp — allowed
    log_extra: dict[str, Any],
) -> None:
    """in_dialog → normalizing, then fire_and_forget_stream(_turn_task). The
    adapter builds `prompt` (C16 blocks) and `tool_context` (surface, file_id)."""


async def confirm_turn(
    deps: BrainTurnDeps,
    *,
    tool_context: ToolContext,
    outcome_ok: Callable[[], Awaitable[bool]],   # C7 — DB-outcome seatbelt (seam 4)
    on_success: Callable[[], Awaitable[None]],   # adapter: collapse (seam 5) + toast
    log_extra: dict[str, Any],
) -> None:
    """✅: state → committing FIRST (§33), send one `CONFIRMED` turn, then verify
    the DB outcome; absent → logger.error + banner + state back to in_dialog."""
```

Seam 6 (input feed) is the adapter feeding `feed_input` from aiogram handlers.

**Reused as-is (no copies):** `run_once` (placeholder + animation + (text, error) contract),
`fire_and_forget_stream`, `send_llm_text` (Markdown→HTML + 4096 splitting),
`ClaudeBannerTemplates.classify_error` + `log_claude_error` + `banner_or`,
`styled_button`, `FlowStepCb`/`FlowStepAction`. (`leave_claude_surface` is reused too,
but by the ADAPTER's entry handler — Task 14 — not inside this module.)

**Reply rendering rule (C19):**
- `_turn_task` gets `(final_text, error_text) = await run_once(bot, chat_id, manager,
  prompt, tool_context=tool_context)`.
- error / empty → classify → `log_claude_error` → transition `normalizing → in_dialog`
  BEFORE sending the banner (transition-before-send, same as `_normalization_task_body`);
  banner keyboard: fatal (`credit_limit`/`auth`) → `[◀ Отмена]`, else `[✏️][◀]`
  (reuse the `_FATAL_CATEGORIES` split — copy the frozenset into the engine, it is 1 line;
  do NOT import from `apps.potential`).
- success → `body, is_confirm = split_confirm_sentinel(final_text)`; transition
  `normalizing → in_dialog`; send via `send_llm_text`; keyboard on the LAST message:
  confirm → rows `[✅ Подтверждаю][✏️ Исправить] / [◀ Отмена]`; else `[◀ Отмена]`.
  Append all sent msg ids to FSM `dialog_msg_ids`.
- Stale-state guard: after `run_once`, if the current FSM state is no longer a
  `BrainDialogSG` state → log `brain_dialog_answer_discarded_stale_state` INFO and return
  (manager left via /start — same discipline as the normalizer).
- Last-resort guard: `_turn_task` wraps its body in `try/except Exception` →
  `logger.exception("brain_dialog_turn_failed")` + restore `in_dialog` + generic banner
  (`FlowPrompts.brain_could_not_process()` below) — no silent bot failure (logging.md §5).

**New bilingual strings** (in `libs/templates/flows.py::FlowPrompts`, all `_t(ru, uz)`;
UZ-branch test mandatory):
- `brain_entry_prompt()` → bold «Напиши, что сделать, или задай мне вопрос» /
  «Nima qilish kerakligini yozing yoki savol bering» (the «»-quoted bold line — the ENTRY
  header itself is rendered by the adapter, Task 14).
- `brain_could_not_process()` → «Не получилось обработать. Попробуйте ещё раз или
  отмените.» / «Qayta ishlab boʻlmadi. Yana urinib koʻring yoki bekor qiling.»
- `brain_send_file_or_text()` → content-rule reply for a disallowed type: «Отправьте текст
  или фото/скан паспорта» / «Matn yoki pasport foto/skanini yuboring».

**Logging (logging.md §4/§7):** `brain_dialog_started` (entry — emitted by the adapter),
`brain_dialog_turn` (INFO: full `prompt`, full `reply`, `is_confirm`, token-free),
`brain_dialog_confirmed`, `brain_dialog_outcome_missing` (ERROR — the C7 seatbelt),
`brain_dialog_cancelled`, `brain_dialog_completed`; all carry `flow_run_id` from
`log_extra` + contextvars’ `manager_id`/`contact_id`.

- [ ] **Step 1 — failing tests** (mock `run_once` via `unittest.mock.patch` on
  `libs.flows.brain_dialog.run_once`; `MemoryStorage` FSM; AsyncMock bot):

```python
def test_split_confirm_sentinel() -> None:
    body, ok = split_confirm_sentinel("Отправляю **Анну**\n\n[[CONFIRM]]\n")
    assert ok and body == "Отправляю **Анну**"
    body, ok = split_confirm_sentinel("вопрос ❓ без маркера")
    assert not ok and body == "вопрос ❓ без маркера"
    body, ok = split_confirm_sentinel("текст с [[CONFIRM]] внутри строки")
    assert not ok  # structural: marker must be the last non-empty LINE


async def test_confirm_reply_gets_three_buttons(engine_deps) -> None:
    with patch("libs.flows.brain_dialog.run_once",
               AsyncMock(return_value=("Готово\n[[CONFIRM]]", None))):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx,
                         log_extra={"flow_run_id": "t"})
        await drain_pending_streams()
    kb = last_send_kwargs(engine_deps.bot)["reply_markup"]
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Подтверждаю" in t for t in labels)
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state


async def test_error_reply_shows_banner_and_reopens_input(engine_deps) -> None:
    with patch("libs.flows.brain_dialog.run_once",
               AsyncMock(return_value=("", "timeout"))):
        await feed_input(...)
        await drain_pending_streams()
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state
    # banner text = classify_error("timeout").banner_or(...)


async def test_confirm_turn_outcome_missing_banners_and_reopens(engine_deps) -> None:
    with patch("libs.flows.brain_dialog.run_once",
               AsyncMock(return_value=("сделал", None))):
        await confirm_turn(engine_deps, tool_context=ctx,
                           outcome_ok=AsyncMock(return_value=False),
                           on_success=AsyncMock(), log_extra={})
    # committing was set BEFORE the turn; outcome missing → back to in_dialog + ERROR log
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state


async def test_confirm_turn_success_calls_on_success(engine_deps) -> None:
    on_success = AsyncMock()
    with patch("libs.flows.brain_dialog.run_once",
               AsyncMock(return_value=("", None))):
        await confirm_turn(engine_deps, tool_context=ctx,
                           outcome_ok=AsyncMock(return_value=True),
                           on_success=on_success, log_extra={})
    on_success.assert_awaited_once()
```

  Plus: `structlog.testing.capture_logs` asserts `brain_dialog_outcome_missing` is emitted
  at ERROR in the outcome-missing test (ERROR-SURFACING pin).
- [ ] **Step 2 — run, expect FAIL** (module absent).
- [ ] **Step 3 — implement** the module (≈250 lines) per the interface + rendering rules
  above. `confirm_turn` sequence: `state.set_state(BrainDialogSG.committing)` FIRST →
  `run_once(..., "CONFIRMED", tool_context=…)` → on transport error: classify + banner +
  back to `in_dialog` and STILL run `outcome_ok()` first (a tool may have committed before
  the stream died — if the outcome IS present, treat as success; design §4.1 “no false
  banner after a real dispatch”) → `outcome_ok()` true → `await on_success()` (adapter
  collapses + clears FSM) → else `logger.error("brain_dialog_outcome_missing", …)` +
  banner + `state.set_state(BrainDialogSG.in_dialog)`.
- [ ] **Step 4 — run, expect PASS:**
  `uv run pytest tests/libs/flows/test_brain_dialog.py tests/libs/templates/ -q`
  (the UZ-branch test for the 3 new strings extends the EXISTING
  `tests/libs/templates/test_flows.py` — the FlowPrompts test module, verified).
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(libs): brain_dialog conductor engine, 6 lab-ready seams (1c §4.1)"`

**DoD:** sentinel structural; confirm/edit/cancel keyboard rules pinned; busy window +
transition-before-send pinned; outcome seatbelt is DB-driven (callback) with the
success-despite-transport-error branch tested; all engine imports are libs-only (add an
ast-based drift-lock test mirroring Task 3 that forbids `apps.` imports in
`libs/flows/brain_dialog.py` + `dialog_collapse.py`). **Risk/rollback:** additive module —
nothing routes to it until Task 14; revert safely.

---

### Task 7: passport data model — mig `call_bot/018`, repo, apply-passport, `display_age`

**Files:**
- Create: `db/migrations/call_bot/018_passports_dob.sql` (design §4.7 DDL VERBATIM —
  copy the block from the design, incl. the 3 indexes)
- Modify: `libs/models/contact.py` (+`date_of_birth: date | None = None`)
- Create: `libs/models/age.py` — `display_age(contact) -> int | None`
- Create: `apps/potential/repositories/passport_repo.py`
- Create: `apps/potential/services/passport_service.py`
- Modify: `apps/potential/features/potential_pipeline/render/header.py:57`,
  `render/formatting.py:267-268`, `apps/call_bot/features/trainee/render_card.py:56`
  (the 3 age RENDER sites → `display_age(contact)`; webapp form + gates unchanged, C9)
- Test: `tests/libs/models/test_display_age.py`,
  `tests/apps/potential/repositories/test_passport_repo.py`,
  `tests/apps/potential/services/test_passport_service.py` (all NEW)

**Interfaces:**

```python
# libs/models/age.py
def display_age(contact: Contact, *, today: date | None = None) -> int | None:
    """Age from date_of_birth when present (Tashkent business day), else the
    stored anketa age. today override for tests (timezone.md calendar pattern)."""

# apps/potential/repositories/passport_repo.py
type PassportDocType = Literal["id_card", "booklet", "international"]
# design §4.7 closed set; the DB stores text — coerce at the repo boundary and
# FAIL LOUD on an out-of-set value (add-member-first discipline, same as C4/1b).
# The MCP tool schema (Task 13) uses the same enum list, so the brain cannot
# even pass an out-of-set value.


@dataclass(frozen=True, slots=True)
class PassportRecord:
    id: int; contact_id: int; surname: str; given_name: str
    patronymic: str | None; dob: date | None; passport_no: str
    doc_type: PassportDocType; mrz: str | None; telegram_file_id: str

class PassportRepository:
    async def insert(self, *, contact_id, surname, given_name, patronymic,
                     dob, passport_no, doc_type, mrz, telegram_file_id,
                     file_row_id: int | None, created_by: int) -> int: ...
    async def get(self, passport_id: int) -> PassportRecord | None: ...
    async def latest_for_contact(self, contact_id: int) -> PassportRecord | None: ...
    async def max_id_for_contact(self, contact_id: int) -> int: ...  # C7 snapshot

# apps/potential/services/passport_service.py
class PassportApplyService:
    async def apply(self, *, contact_id, surname, given_name, patronymic,
                    dob, passport_no, doc_type, mrz, telegram_file_id,
                    file_row_id, created_by) -> tuple[int, bool | None]:
        """INSERT passport row; UPDATE contacts SET name=«Фамилия Имя [Отчество]»,
        date_of_birth=dob; run verify_mrz(mrz) when mrz is not None.
        Returns (passport_id, mrz_ok) — mrz_ok None when no/unknown-shape MRZ."""
```

`file_row_id` = the `files` row FK resolved by `telegram_file_id` via the EXISTING
`FilesRepository.by_telegram_file_id` (`libs/files/repo.py` — verified this session; the
1a D1 read path uses it). All SQL `$1`-parameterized; both writes in ONE transaction
(`async with conn.transaction()` — short, no external I/O inside). Provider: NEW file
`apps/potential/providers/producer.py` (REQUEST scope; ONE provider file for the whole
producer family — Tasks 12/13 add to it; zero edits elsewhere — auto-discovered).

- [ ] **Step 1 — failing tests.** `display_age` (unit): DOB present → years computed with
  birthday-not-yet-passed handled (`today=date(2026, 7, 4)`, dob `2000-07-05` → 25;
  dob `2000-07-04` → 26); DOB absent → stored age; both absent → None. Repo (real test PG,
  `cleanup_pg` conftest pattern of the neighbouring repo tests): insert → get roundtrip;
  `latest_for_contact` returns the newest of two; `max_id_for_contact` on empty → 0.
  Service: apply writes both (SELECT the contact row back: name composed «S G P», dob set),
  returns `mrz_ok=None` без MRZ / `False` for a tampered TD3 line / `True` for the
  specimen; contact `age` COLUMN unchanged (pin C9).
- [ ] **Step 2 — run, expect FAIL** (`relation contact_passports does not exist` for repo
  tests BEFORE the migration file lands is wrong-red — write the migration in the same
  step as the first repo test; the per-worker template applies `db/migrations/` on build,
  so the failing state to demonstrate is `ModuleNotFoundError` on the repo import).
- [ ] **Step 3 — implement:** migration file (design DDL verbatim) → model field → helper →
  repo → service → the 3 render repoints (each render site becomes
  `display_age(contact)`; `header._age_city_line(display_age(contact), contact.city)`).
- [ ] **Step 4 — run, expect PASS:**
  `uv run pytest tests/libs/models/ tests/apps/potential/repositories/test_passport_repo.py
  tests/apps/potential/services/test_passport_service.py
  tests/apps/potential/features/potential_pipeline/render/ tests/apps/call_bot/ -q`
  (render + obzvon subtrees green — the repoint must not shift a single existing
  expectation: with `date_of_birth=None` everywhere, `display_age ≡ contact.age`).
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(potential): contact_passports + DOB + display_age (1c §4.7)"`

**DoD:** migration applies (test template rebuilds); apply-passport transactional; renders
byte-identical for DOB-less contacts; timezone: `display_age` defaults from
`business_today()` — NO naive clock (and C11 owner-proposal recorded at hand-off).
**Risk/rollback:** additive schema; code revert leaves the empty table harmless.

---

### Task 8: events — `SENT_TO_LAB` + `CONTACT_LINK_SUSPECTED`

**Files:**
- Modify: `apps/potential/models/enums.py` (2 new `EventType` members)
- Modify: `apps/potential/services/track_state/compute_analyses.py`
- Modify: `apps/potential/services/advisor_context.py` (renderer + `_KIND` neutrality)
- Modify: `apps/potential/services/report/event_query.py` (`scheduled`),
  `apps/potential/services/report/detailed_rows.py` (ANALYSES block open)
- Test: extend `tests/apps/potential/services/track_state/test_compute_analyses.py`,
  `tests/apps/potential/services/test_advisor_context.py`,
  `tests/apps/potential/services/report/…` (the modules that already pin
  `scheduled`/`detailed_rows` — grep `kind == "analysis"` under `tests/` and extend those)

**Interfaces:**
- `EventType.SENT_TO_LAB = "sent_to_lab"`, `EventType.CONTACT_LINK_SUSPECTED =
  "contact_link_suspected"` (foundation §9 names; `_row_to_event` needs NO change — enum
  membership is the gate).
- `SENT_TO_LAB` payload (design §4.6): `send_id`, `lab_id`, `program`,
  `appointment_date` (ISO), `is_retake`, `passport_id`, optional `full_ru`/`full_uz`,
  optional `note_uz`.
- `CONTACT_LINK_SUSPECTED` payload (design §4.8): `other_contact_id`,
  `matched_on: list[str]`, `confidence: "exact"|"partial"`, `confirmed: bool`,
  `passport_id`.

- [ ] **Step 1 — failing tests:**
  - fold: a `SENT_TO_LAB` event → `AnalysesState(kind=ACTIVE, appointment_date=…,
    appointment_event_id=ev.id, is_retake=…)` byte-equal to the `ACTION_SCHEDULED`
    branch; a following `ACTION_EXTENDED(previous_event_id=ev.id)` CHAINS (C17 pin);
    a following `ANALYSIS_SUBMITTED` closes; `full_ru`/`full_uz` carried.
  - advisor: history line renders `analyses sent to lab for <date> «full_ru»`;
    a `CONTACT_LINK_SUSPECTED` renders `possible same person as contact <id>`
    (generic-renderer fallback is NOT enough — the brain reads this, design §4.5).
  - report: `scheduled(events, "analysis")` True on a lone `SENT_TO_LAB`;
    `detailed_rows` opens an ANALYSES block with `due=appointment_date`.
- [ ] **Step 2 — run, expect FAIL** (enum members absent → `AttributeError`).
- [ ] **Step 3 — implement.** `compute_analyses`: add
  `elif et == EventType.SENT_TO_LAB:` mirroring the `ACTION_SCHEDULED` branch (plus
  `full_ru=str(p.get("full_ru", ""))`, `full_uz=…`). `advisor_context`: two
  `_EVENT_RENDERERS` entries:

```python
    EventType.SENT_TO_LAB: lambda ev, p: (
        f"analyses sent to lab (lab {p.get('lab_id', '?')}) "
        f"for {p.get('appointment_date', '?')}{_q(p)}"
    ),
    EventType.CONTACT_LINK_SUSPECTED: lambda ev, p: (
        f"possible same person as contact {p.get('other_contact_id', '?')} "
        f"(matched: {', '.join(p.get('matched_on', []) or ['?'])})"
    ),
```

  `event_query.scheduled`: `kind == "analysis"` also satisfied by
  `e.event_type == EventType.SENT_TO_LAB`. `detailed_rows`: a `SENT_TO_LAB` event opens the
  `ActionIcon.ANALYSES` block exactly like the `kind == "analysis"` arm (due from
  `appointment_date`, `repeat=bool(p.get("is_retake"))`).
- [ ] **Step 4 — run, expect PASS** + the whole
  `tests/apps/potential/services/` subtree green (13 `ACTION_SCHEDULED` reader files
  audited this session — per-kind folds for other kinds read kinds, not event types →
  untouched by construction; the suite proves it).
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(potential): SENT_TO_LAB + CONTACT_LINK_SUSPECTED events (1c §4.6/§4.8)"`

**DoD:** fold parity with `ACTION_SCHEDULED(kind=analysis)` pinned test-by-test; both
downstream consumers (advisor HISTORY — the brain’s own eyes; report funnel) see the new
event; renderers registered (no generic fallback). **Risk/rollback:** no writer exists yet
(Task 13) — pure reader additions; revert.

---

### Task 9: `lab_partners` — mig `call_bot/019`, DB registry, `LabConfig` move

**Files:**
- Create: `db/migrations/call_bot/019_lab_partners.sql` (design §4.9 DDL VERBATIM,
  incl. the `DELETE FROM call_bot.managers WHERE role = 'laboratory'` line)
- Modify: `apps/lab/config.py` — `LabConfig` dataclass MOVES here (fields unchanged:
  `lab_id/name/group_id/board_topic_id/panel`); `build_lab_registry(settings)` is DELETED
- Create: `apps/lab/repositories/lab_partners_repo.py`
- Modify: `apps/lab/providers/lab.py` (registry from DB), and the 8 import sites of
  `libs.core.lab_registry` → `apps.lab.config`: `features/board/handlers.py`,
  `features/board/__init__.py`, `services/{send_service,board_service,
  intake_queue_poller,topic_sweep_source}.py` (+ Task 10 finishes `lab_intake_service.py`)
- Delete: `libs/core/lab_registry.py` (Task 10 deletes its test)
- Modify: `libs/core/config.py` — remove `lab_id`, `name`, `group_id`, `board_topic_id`,
  `panel`, `operator_telegram_id` from the `LAB__` settings block (KEEP
  `bot_api_base_url` + `bot_api_work_dir` — infra, not identity); `.env.test` keys removed
  in the same commit (`.env` prod is owner-managed — recorded in the hand-off ops note)
- Test: `tests/apps/lab/repositories/test_lab_partners_repo.py` (NEW);
  update `tests/apps/lab/test_config.py` (registry-from-rows shape),
  `tests/apps/lab/providers/test_lab_providers.py` (DB-backed registry),
  and the registry FIXTURES in `tests/apps/lab/{features/board/test_handlers.py,
  services/test_send_service.py, services/test_intake_poller.py,
  services/test_topic_sweep_source.py, services/test_board_service.py,
  e2e/test_intake_flow.py}` (import path `apps.lab.config.LabConfig`; shapes unchanged)
- (The `lab_registry`-extinct drift-lock is created in Task 10 — case-insensitive, so it
  must land AFTER `Manager.lab_id` + its `LAB_REGISTRY` comment are removed there)

**Interfaces:**

```python
# apps/lab/repositories/lab_partners_repo.py
@dataclass(frozen=True, slots=True)
class LabPartner:
    id: int; name: str; address: str | None; language: str
    group_id: int; board_topic_id: int; panel: str; is_active: bool

class LabPartnersRepository:
    def __init__(self, pool: asyncpg.Pool) -> None: ...
    async def active(self) -> list[LabPartner]: ...          # ORDER BY id
    async def is_operator(self, telegram_id: int, lab_id: int) -> bool: ...
```

- `LabProvider.registry` becomes ASYNC APP-scope:

```python
    @provide(scope=Scope.APP)
    async def registry(
        self, pool: asyncpg.Pool
    ) -> AsyncIterator[dict[int, LabConfig]]:
        # yield, not return — DI rule §4: ALL APP-scoped resources use yield
        # (Gemini plan-review finding, CONFIRMED; sibling normalizer providers
        # already follow this AsyncIterator+yield shape).
        rows = await LabPartnersRepository(pool).active()
        yield {
            r.id: LabConfig(lab_id=r.id, name=r.name, group_id=r.group_id,
                            board_topic_id=r.board_topic_id, panel=r.panel)
            for r in rows
        }
```

  (Registry is a startup snapshot — adding a lab = INSERT + restart, no deploy; recorded in
  the Task 16 spec. Empty table → empty registry → lab router matches no chats, exactly
  today’s unbound behaviour.)
- Boundary note for Tasks 12/13: potential NEVER imports `apps.lab`, so the STATE `LABS:`
  block (C16) and the tool's lab resolution do NOT use this repository — they read the
  same `call_bot.lab_partners` table via the potential-owned thin reader
  `apps/potential/repositories/lab_partners_reader.py` (Task 12). The shared-schema
  pattern already exists (`managers` is read by both projects); the DDL owner is the
  call_bot migration. Two thin readers beat a boundary break; rule-of-three not reached.

- [ ] **Step 1 — failing tests:** repo (real PG): `active()` filters `is_active=false`
  rows + orders by id; `is_operator` true only for an inserted (lab_id, telegram_id) pair.
- [ ] **Step 2 — run, expect FAIL** (repo module absent).
- [ ] **Step 3 — implement** in this order: migration → repo → `LabConfig` move + import
  repoints (8 files) → provider swap → settings/.env.test trim → test fixture repoints →
  delete `libs/core/lab_registry.py` (its `lab_surface_allowed` moves to Task 10 — for THIS
  commit keep a thin `lab_surface_allowed` re-export in `apps/lab/features/board/__init__.py`
  scope by inlining the CURRENT manager-based check as a private `_legacy_allowed` so
  Task 9 stays behaviour-neutral and mypy-green; Task 10 replaces it).
- [ ] **Step 4 — run, expect PASS:** `uv run pytest tests/apps/lab/ tests/libs/ -q`.
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(lab): lab_partners table + DB registry, LabConfig moves in-project (1c §4.9)"`

**DoD:** registry rows come from the DB; `LAB__` identity env dead in Settings; whole lab
suite green; `libs/core/lab_registry.py` deleted (the extinct DRIFT-LOCK lands in
Task 10, after the last `LAB_REGISTRY` mention dies with `Manager.lab_id`).
**Risk/rollback:** migration is
additive except the `DELETE role='laboratory'` (dev/LAB-only rows — prod has none, design
§4.9); revert = restore module + provider (data loss limited to dev lab rows, reseeded by
the recipe).

---

### Task 10: retire `ManagerRole.LABORATORY` — whitelist auth + `ToolContext.role | None`

**Files:**
- Modify: `libs/models/enums.py` (delete `LABORATORY`), `libs/models/manager.py`
  (delete `lab_id` field)
- Modify: `libs/llm/mcp/registry.py` (`role: ManagerRole | None = None` + docstring),
  `libs/llm/mcp/server.py` (`_tool_visible` None-branch + log field)
- Modify: `apps/lab/features/board/__init__.py` (`is_allowed` → whitelist + owner bypass),
  `apps/lab/services/lab_intake_service.py:425` (`role=None`)
- Test updates (C14 — the FULL list): `tests/libs/models/test_enums.py` (LABORATORY
  asserts removed), `tests/libs/models/test_manager.py` (lab fixture rows drop
  `lab_id`/role), delete `tests/libs/test_lab_registry.py`, `tests/libs/llm/mcp/
  {test_registry,test_read_file_tool,test_server}.py` + `tests/apps/lab/test_mcp_tools.py`
  (`role=ManagerRole.LABORATORY` → `role=None`), `tests/apps/lab/scenarios/conftest.py`
  (`role="laboratory"` manager row → a `lab_partner_operators` INSERT),
  `tests/apps/call_bot/features/trainee/test_trainee_access_roles.py` (drop the
  laboratory-role case), `tests/apps/lab/features/board/test_handlers.py` (gate fixtures)
- Test: NEW `tests/apps/lab/features/board/test_operator_gate.py`
- Test: NEW `tests/apps/lab/test_lab_registry_extinct.py` — drift-lock (design §4.9):

```python
def test_lab_registry_extinct() -> None:
    assert not Path("libs/core/lab_registry.py").exists()
    hits = [
        p for p in Path(".").rglob("*.py")
        if "__pycache__" not in p.parts and ".venv" not in p.parts
        and "lab_registry" in p.read_text(encoding="utf-8", errors="ignore").lower()
        and p != Path("tests/apps/lab/test_lab_registry_extinct.py")
    ]
    assert hits == []
```

**Interfaces:**
- `is_allowed(chat_id, user_id)` in `board/__init__.py::_make_is_allowed` becomes:

```python
    async def is_allowed(chat_id: int, user_id: int) -> bool:
        lab_id = chat_to_lab.get(chat_id)
        if lab_id is None:
            return False
        async with container() as request_container:
            repo = await request_container.get(LabPartnersRepository)
            if await repo.is_operator(user_id, lab_id):
                return True
            checker = await request_container.get(ManagerAuthChecker)
            manager = await checker.get_by_telegram_id(user_id)
        return (
            manager is not None
            and manager.is_active
            and manager.role is ManagerRole.OWNER
        )
```

  (requires a REQUEST-scope `LabPartnersRepository` `@provide` in `LabProvider` — add it.)
- `_tool_visible` role branch: `return ctx.role is not None and ctx.role in tool.roles`.

- [ ] **Step 1 — failing tests:** `test_operator_gate.py` — whitelisted id allowed;
  non-whitelisted manager (role MANAGER) denied; active OWNER allowed; unknown id denied.
  MCP: a role-gated tool is INVISIBLE to `role=None` ctx (extend `test_server.py`).
- [ ] **Step 2 — run, expect FAIL** (enum member still exists / gate still role-based).
- [ ] **Step 3 — implement** (order: registry/server None-handling → board gate →
  intake `role=None` → enum+model deletion → test sweep). Grep-verify ZERO remaining
  `LABORATORY` references: `grep -rn "LABORATORY\|laboratory" --include="*.py" apps libs
  tests | grep -v __pycache__` → only the 019 migration SQL line remains.
- [ ] **Step 4 — run, expect PASS:**
  `uv run pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/ tests/apps/lab/ -q`.
- [ ] **Step 5 — mypy (FULL: `uv run mypy libs apps`) + commit:**
  `git commit -m "feat(lab): operator whitelist auth; ManagerRole.LABORATORY retired (1c §4.9)"`

**DoD:** two-axis MCP gate honours `role=None`; board gate = whitelist + owner bypass;
zero `LABORATORY` code references; `managers.lab_id` column untouched (dead — §19).
**Risk/rollback:** revert commit; dev operator rows reseeded via recipe.

---

### Task 11: mig `lab/003` + `SendService.create_send` extension + `LabDispatcher` adapter

**Files:**
- Create: `db/migrations/lab/003_send_contact.sql`:

```sql
ALTER TABLE call_bot.lab_sends
    ADD COLUMN IF NOT EXISTS contact_id bigint REFERENCES call_bot.contacts(id),
    ADD COLUMN IF NOT EXISTS appointment_date date,
    ADD COLUMN IF NOT EXISTS note_uz text;
CREATE INDEX IF NOT EXISTS idx_lab_sends_contact ON call_bot.lab_sends (contact_id);
```

- Modify: `apps/lab/models/send.py` (`contact_id: int | None = None`,
  `appointment_date: date | None = None`, `note_uz: str | None = None`),
  `apps/lab/repositories/lab_repo.py::create_send` (3 new nullable insert params),
  `apps/lab/services/send_service.py::create_send` (accept + persist them; the note rides
  the board caption via the render’s existing caption path — append a
  `📝 {note_uz}` line in `apps/lab/features/board/render.py::caption` when non-empty;
  `build_initial_snapshot` has NO date field — verified this session
  (`apps/lab/models/snapshot.py:72`: program + passport_name + slots only) → the
  appointment date lives on the SEND ROW ONLY and `caption` renders it from
  `send.appointment_date`; deeper snapshot use = the 1г receive half)
- Create: `apps/lab/adapters/__init__.py`, `apps/lab/adapters/lab_link.py`
- Modify: `apps/lab/providers/lab.py` — REQUEST-scope `@provide` returning the adapter AS
  `LabDispatcher`
- Test: extend `tests/apps/lab/services/test_send_service.py` (new args persisted; note in
  caption; UNCHANGED calls still work — params default), NEW
  `tests/apps/lab/adapters/test_lab_link_adapter.py`

**Interfaces:**

```python
# apps/lab/adapters/lab_link.py
class SendServiceLabDispatcher:
    """Adapter: libs.lab_link.LabDispatcher over apps.lab SendService (design §4.10).
    Coerces the port's Literal program → LabProgram at the edge (1b discipline)."""

    __slots__ = ("_send_service",)

    def __init__(self, send_service: SendService) -> None: ...

    async def create_send(self, *, contact_id, lab_id, program, passport_file_id,
                          passport_name, appointment_date, note_uz="") -> int:
        return await self._send_service.create_send(
            lab_id=lab_id, program=LabProgram(program),
            passport_file_id=passport_file_id, passport_name=passport_name,
            contact_id=contact_id, appointment_date=appointment_date,
            note_uz=note_uz,
        )
```

- [ ] **Step 1 — failing tests:** adapter satisfies the Protocol
  (`isinstance`-free structural check: `d: LabDispatcher = SendServiceLabDispatcher(...)`
  under mypy + a runtime call test with a mocked SendService); send_service persists
  `contact_id`/`appointment_date`/`note_uz` (real-PG path of the existing test file);
  caption contains `📝` line when note set, absent otherwise.
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement** migration → model/repo/service → render caption line →
  adapter → provider (`@provide def lab_dispatcher(self, send_service: SendService) ->
  LabDispatcher: return SendServiceLabDispatcher(send_service)`).
- [ ] **Step 4 — run, expect PASS:** `uv run pytest tests/apps/lab/ tests/libs/ -q`.
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(lab): lab_sends contact link + LabDispatcher adapter (1c §4.10)"`

**DoD:** additive columns; existing `create_send` callers (E2E) green without changes;
potential can now dispatch through `libs.lab_link` only. **Risk/rollback:** additive;
revert code, columns stay nullable-dead.

---

### Task 12: identity search service + labs reader (the MCP tool itself = Task 13)

**Files:**
- Create: `apps/potential/services/identity_search.py`
- Create: `apps/potential/repositories/lab_partners_reader.py` (C16/Task 9 decision —
  potential-owned thin reader: `active_labs() -> list[LabRow(id, name, address)]`)
- Test: `tests/apps/potential/services/test_identity_search.py` (real PG)

**Interfaces:**

```python
type MatchKey = Literal["passport_no", "dob", "phone"]


@dataclass(frozen=True, slots=True)
class IdentityCandidate:
    contact_id: int
    name: str | None
    dob: date | None
    in_trash: bool
    matched_on: tuple[MatchKey, ...]  # SQL emits exactly these three literals

class IdentitySearchService:
    def __init__(self, pool: asyncpg.Pool) -> None: ...

    async def search(
        self, *, passport_no: str, dob: date | None, phone: str | None,
        exclude_contact_id: int,
    ) -> list[IdentityCandidate]: ...
```

ONE round-trip (no N+1): a single SQL with three `$`-parameterized UNION arms over
(a) `contact_passports JOIN contacts` by exact `passport_no`, (b) `contacts` by exact
`date_of_birth`, (c) `contact_phones JOIN contacts` + `contacts_trash` by the normalized
phone (reuse `libs/core/phone.py:42::normalize_phone` — verified this session), aggregated with
`array_agg(DISTINCT matched_key)` per contact, excluding `exclude_contact_id`. Uses the
Task 7 indexes (`idx_contact_passports_no/_dob`) + the existing trash phone index
(mig 011). LIMIT 20 — `log()`-noted cap; more than 20 identity hits is data corruption,
not a real case.

- [ ] **Step 1 — failing tests** (real PG, factory contacts): exact-passport hit with
  `matched_on=("passport_no",)`; DOB-only hit; phone hit from TRASH flagged
  `in_trash=True`; self excluded; two keys on one contact → both in `matched_on`.
- [ ] **Step 2 — run, expect FAIL** (module absent).
- [ ] **Step 3 — implement** service + reader; providers go into the SAME
  `apps/potential/providers/producer.py` Task 7 created (REQUEST scope:
  `IdentitySearchService`, `LabPartnersReader`) — one provider file for the producer
  family, zero edits elsewhere.
- [ ] **Step 4 — run, expect PASS.**
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(potential): identity search service + labs reader (1c §4.5/§4.8)"`

**DoD:** one query, indexed, ≤20 rows, trash included, self excluded.
**Risk/rollback:** read-only service; revert.

---

### Task 13: producer MCP tools — `apps/potential/mcp_producer_tools.py`

**Files:**
- Create: `apps/potential/mcp_producer_tools.py` (4 tools; template
  `apps/lab/mcp_tools.py` — self-registering `register()` guarded by `all_tools()`)
- Modify: `apps/potential/providers/producer.py` (add
  `import apps.potential.mcp_producer_tools  # noqa: F401` — registration trigger)
- Test: `tests/apps/potential/test_mcp_producer_tools.py` (NEW),
  `tests/libs/llm/mcp/test_read_file_tool.py` (C1 pin: MANAGER_ANALYSES in the surface set)

**Interfaces (all: `roles=frozenset()`, `surfaces=frozenset({Surface.MANAGER_ANALYSES})`;
deps resolved via `async with ctx.container() as req:` — C15):**

- `search_identity(passport_no, dob?, phone?)` → runs
  `IdentitySearchService.search(exclude_contact_id=<contact from args>)`… **contact_id is
  a required arg** (the brain knows it from STATE); returns the candidate list as compact
  JSON text (design §4.5). Read-only.
- `send_to_lab(contact_id, lab_id, program, appointment_date, passport_id, note_uz?,
  full_ru?, full_uz?)` — CODE seatbelts in ORDER:
  1. fetch fold via `CardFetcher` → `card.analyses.kind is ACTIVE` → refuse
     `"refused: analyses stage already active"` (`is_error` NOT set — a normal negative
     result the brain relays; same style as `mark_collected`’s "not collected").
  2. `PassportRepository.get(passport_id)` — absent → refuse. Donor programs
     (`donor`/`surrogate_donor`): age source = passport `dob` (derived at
     `business_today()`), else `contact.age` (same fallback as `set_switch_program` —
     one `_donor_age_blocked(dob, contact_age)` helper shared by both tools); age > 31
     → refuse with the reason; BOTH unknown → refuse
     `"refused: donor age unverifiable — need passport DOB or anketa age"`.
  3. resolve the lab: active `lab_partners` row via `LabPartnersReader` — unknown/inactive
     → refuse.
  4. `LabDispatcher.create_send(contact_id=…, lab_id=…, program=…,
     passport_file_id=row.telegram_file_id, passport_name=f"{row.surname}
     {row.given_name}", appointment_date=…, note_uz=…)` → `send_id`.
  5. `EventWriter.append(SENT_TO_LAB, payload={send_id, lab_id, program,
     appointment_date, is_retake, passport_id, full_ru, full_uz, note_uz},
     created_by=ctx.telegram_id)`. `is_retake` = the fold’s analyses kind was CLOSED_* at
     step 1 (computed there, threaded down).
  Returns `"sent: send_id=<id>"`; idempotency = seatbelt 1 (design §4.5).
- `link_by_passport(contact_id, surname, given_name, patronymic?, dob?, passport_no,
  doc_type, mrz?, linked_contact_id?, confirmed_same_name?, matched_on?, confidence?)`
  — `confidence` is a BRAIN-supplied arg, schema `{"enum": ["exact", "partial"]}`
  (the brain knows which ladder rung fired: full №+ФИО+DOB auto-link = `exact`,
  screen-B confirm = `partial`; Gemini plan-review finding — it was in the payload but
  missing from the args, CONFIRMED). `ctx.file_id` REQUIRED
  (design F4: the photo ref is never a model arg) → absent → error result
  `"no passport file on this turn — ask the manager to resend the photo"`. CODE:
  `PassportApplyService.apply(...)` (Task 7 — insert + name/DOB + `verify_mrz`) → when
  `linked_contact_id` given → `EventWriter.append(CONTACT_LINK_SUSPECTED,
  payload={other_contact_id, matched_on: [...from the last search — the BRAIN passes
  `matched_on` explicitly as an arg (add `matched_on: array of str` to the schema)],
  confidence, confirmed: bool(confirmed_same_name), passport_id})`. Returns
  `"passport_id=<id>"` + `"; mrz_ok=false — show ⚠️ MRZ mismatch on the confirm"` when
  the check failed (design §4.7 non-blocking).
- `set_switch_program(contact_id, program, full_ru?, full_uz?)` — donor-age seatbelt
  (latest passport’s DOB when present, else `contact.age`), then
  `ProgramTypeSetter.set_program_type(...)` (existing service — behaviour identical to the
  old `pending_program_type` apply). Returns `"program set: <program>"`.

Input schemas: JSON-schema dicts mirroring `_RECORD_SCHEMA` style — `program` as
`{"enum": ["surrogate", "surrogate_donor", "donor"]}`, dates as ISO strings parsed with
the `_parse_date` pattern; every arg parsed defensively (`int(args["contact_id"])` inside
`try` → error result on garbage, never a crash — the server’s catch-all would mask intent).
`ToolSignals`: tools NEVER touch it — the ✅ toast is decided HANDLER-side from the
DB outcome (design F7); signals stay at their defaults.

**Logging:** each tool logs `producer_tool_<name>_started/_completed|_refused` at INFO with
`manager_id=ctx.telegram_id`, `contact_id`, args (full — logging.md §2), refusal reason.

- [ ] **Step 1 — failing tests** (pattern `tests/apps/lab/test_mcp_tools.py`: build
  `ToolContext` with a stub container; real PG for the write path via the scenario-style
  container OR mock the resolved services with `AsyncMock` — mock at the service boundary,
  the seatbelt ORDER is the unit under test):
  - `send_to_lab` refuses on ACTIVE fold (CardFetcher mock) — dispatcher NOT called;
  - donor + passport-age 32 → refused, dispatcher NOT called; donor + no DOB → refused;
  - happy path: dispatcher called with the passport row’s file id + name; event appended
    with the full payload (assert exact payload dict);
  - `link_by_passport` without `ctx.file_id` → error result, no insert;
  - `link_by_passport` happy: apply called, link event only when `linked_contact_id`;
    `mrz_ok=False` surfaces the ⚠️ hint in the returned text;
  - `set_switch_program` blocks donor at 32, sets otherwise;
  - gate: all four visible ONLY to `Surface.MANAGER_ANALYSES`
    (`build_assistant_server` with a TREATMENT ctx → not listed; manager ctx → listed);
  - C1 pin in `test_read_file_tool.py`: `Surface.MANAGER_ANALYSES` in `read_file`’s
    registered surface set.
- [ ] **Step 2 — run, expect FAIL** (module absent).
- [ ] **Step 3 — implement** (≈300 lines incl. schemas).
- [ ] **Step 4 — run, expect PASS:**
  `uv run pytest tests/apps/potential/test_mcp_producer_tools.py tests/libs/llm/mcp/ -q`
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(potential): producer MCP tools with code seatbelts (1c §4.5)"`

**DoD:** every seatbelt has a red-then-green test; tools invisible outside
MANAGER_ANALYSES; no `ToolSignals` writes; every tool logs started/completed/refused.
**Risk/rollback:** tools registered but unreachable until Task 14 wires the dialog; revert.

---

### Task 14: producer feature rewrite — dispatch, dialog adapter, deletions, E2E

**Files:**
- Create: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`
  (`on_analyses_stage` EMPTY/CLOSED branch → `enter_producer_dialog`; the
  `contact.age is None` auto-set-SURROGATE branch and the `enter_program_choice` /
  `enter_analyses_picker` branches are DELETED; anketa-completeness popup guard STAYS)
- Delete: `handlers/track_b/program_choice.py`, `handlers/track_b/analyses_picker.py`
- Modify: `handlers/__init__.py` (drop the 2 imports + 2 `include_router`; add
  `create_producer_dialog_router()`; register the C8 content rules; keep
  `NormalizerKillMiddleware` list UNCHANGED — the dialog runs on
  `NormalizerProcessManager`, already enumerated)
- Modify: `templates/analysis_templates.py` — `ProgramChoiceTemplates` loses
  `btn_surrogate/btn_surrogate_donor/btn_donor/btn_other/btn_back/screen_title` (KEEP
  `popup_donor_age_limit` + `popup_donor_rejected` — the doctor-2nd gate uses them);
  `callbacks.py` — delete `ProgramChoice` + `ProgramChoiceAction`
- Tests deleted: `test_program_choice.py`, `test_program_choice_always_s39.py`,
  `test_program_choice_s39.py`, `test_program_choice_s62.py`, `test_analyses_picker.py`,
  `templates/test_program_choice_bilingual.py` (C13)
- Tests modified: `test_flow_screen_builder_track_context.py` (drop the
  `analyses_picker.py` mapping row), `test_register_all_track_b.py`
  (`analyses_picker`/`program_choice` → `producer_dialog`), `test_callback_budget.py`
  (drop the ProgramChoice case), `test_card_no_fsm_read.py::_SCOPE` (+
  `producer_dialog.py`), `test_cancel_handlers_have_state_filter.py` — its `_flow_files()`
  discovers by GLOB (`*_flow.py`, `*cancel*`, `*reschedule*`, `*_picker.py`,
  `*_submit.py` — verified this session) and `producer_dialog.py` matches NONE: add
  `"producer_dialog.py"` to the `globs` tuple so the new CANCEL/CONFIRM handlers are
  scanned (they DO carry `StateFilter` — §34)
- Test: NEW `tests/apps/potential/features/potential_pipeline/handlers/track_b/
  test_producer_dialog.py` + E2E
  `tests/apps/potential/scenarios/test_producer_dialog_e2e.py` (the EXISTING potential
  scenarios dir — there is no `tests/apps/potential/e2e/`; module-level
  `pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]` —
  testing.md §19; NO xdist_group — per-worker DBs, §1)

**Adapter contract (`producer_dialog.py`):**

```python
async def enter_producer_dialog(
    cb: CallbackQuery, state: FSMContext, contact_id: int, *, card, bot, settings,
    session: RedisPotentialSession, manager: NormalizerProcessManager,
) -> None:
    """Entry (design §4.1): leave_claude_surface catch-all → FSM
    {contact_id, entry_msg_id, dialog_msg_ids=[entry_msg_id], last_file_id=None,
    outcome snapshot fields set at ✅ time, flow_run_id} → set in_dialog →
    edit the card message into: build_subcard_header(card) + «»-bold
    FlowPrompts.brain_entry_prompt() + [◀ Назад] (FlowStepCb CANCEL) →
    logger.info("brain_dialog_started", …)."""
```

Router handlers (all `@inject` AFTER `@parent.…`, thin — engine does the work):
- `@router.message(StateFilter(BrainDialogSG.in_dialog))` — append the manager’s
  `message_id` to FSM `dialog_msg_ids` FIRST (design §4.1), then: text → build the C16
  prompt (first turn: ROLE/HISTORY/STATE/INPUT via `build_advisor_context` + labs reader +
  `business_today()`; later turns: `INPUT:` only — flag `first_turn_done` in FSM), then
  `feed_input(...)` with `ToolContext(telegram_id, role=manager.role, bot,
  container=<APP container: `data["dishka_container"]`>,
  surface=Surface.MANAGER_ANALYSES, file_id=<FSM last_file_id>)` — the `manager: Manager`
  arrives in handler kwargs via `data["manager"]` (ManagerAccessMiddleware’s default
  `data_key="manager"`, verified this session).
  Photo/document: C20 capture first (scratch download → `FileCaptureService`), update
  `last_file_id`, INPUT = `[файл получен: photo|document]` + the caption text if any.
- `@router.callback_query(StateFilter(BrainDialogSG.in_dialog),
  FlowStepCb.filter(F.step == FlowStepAction.CONFIRM))` — snapshot the three outcome
  values into locals (C7: max `candidate_events` id via the events repo +
  `contact.program_type` + `PassportRepository.max_id_for_contact`) →
  `confirm_turn(...)` with `outcome_ok` re-reading the three, and `on_success` = an
  ASYNC CLOSURE (the engine expects `Callable[[], Awaitable[None]]` — a bare
  `CollapsePolicy` instance is a type error; Gemini plan-review finding, CONFIRMED):

```python
    async def _on_success() -> None:
        fresh = await card_fetcher.fetch_card(contact_id=…, telegram_id=…)
        await collapse_dialog(
            bot, chat_id=tid,
            dialog_msg_ids=<FSM dialog_msg_ids>,
            last_bot_msg_id=<last BOT id from FSM>,
            policy=CollapsePolicy(
                edit_into_anchor=<edit_message with build_main_card_text(fresh)
                    + build_main_card_keyboard(fresh, webapp_url=…) — the same
                    renderer pair render/repost.py uses>,
                repost_anchor=<repost_main_card_fresh(bot, session,
                    telegram_id=…, card=fresh, old_msg_id=…,
                    clutter_msg_ids=[]) — verified render/repost.py:67>,
                save_anchor_msg_id=<session.save_main_msg_id partial for tid>,
            ),
        )
        await state.clear()
```

  passed as `on_success=_on_success`; toast «✅ Отправлено в лабораторию» /
  «✅ Laboratoriyaga yuborildi» via `callback_answer.text`
  (`@flags.callback_answer(pre=False)`; bilingual in the feature templates).
- `EDIT` handler: strip buttons only (input already open).
- `CANCEL` handler (**StateFilter mandatory — §34**; register for BOTH `in_dialog` AND
  `committing`? NO — `committing` is a void window; CANCEL only on `in_dialog`):
  delete `dialog_msg_ids` **EXCLUDING `entry_msg_id`** via `delete_messages_chunked`
  (the entry anchor is the message the submenu is re-rendered ONTO — deleting it then
  editing it is a dead-msg bug; Gemini plan-review finding, CONFIRMED),
  `state.set_state(None)`, re-render the track-B submenu (CANCEL → source, design §4.1)
  on `entry_msg_id` via the existing `fire_and_forget_sub_track_b_menu_render`;
  `logger.info("brain_dialog_cancelled")`.
- Retake path: `on_analyses_stage` CLOSED_* enters the SAME dialog (the brain sees the
  closed stage in HISTORY — no code difference; `is_retake` is computed in Task 13’s
  seatbelt 1 from the fold).

- [ ] **Step 1 — failing handler tests** (MockHolder+TestProvider pattern of the
  neighbouring track_b tests): entry renders header + bold prompt + single ◀ button and
  sets `in_dialog`; text in `in_dialog` fires `feed_input` (patch the engine fn — assert
  prompt blocks: first turn contains `HISTORY:`/`STATE:`/`LABS:`/`TODAY:`/`INPUT:`, second
  turn only `INPUT:`); photo path captures BEFORE feeding (order-assert via
  `AsyncMock.mock_calls`); capture failure → banner + no feed; CONFIRM snapshots then
  calls `confirm_turn`; CANCEL deletes + re-renders submenu + `set_state(None)`;
  submenu EMPTY→dialog / ACTIVE→waiting-sub-card (existing behaviour pinned).
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — implement adapter + dispatch change + deletions + test sweep (C13 list).**
- [ ] **Step 4 — E2E (failing first, then green):** via `e2e_bot` +
  `AsyncMock(spec=NormalizerProcessManager)` (testing.md §25):
  - happy path: open card → 🧪 → type «сдаёт на суррогатство завтра» → mocked manager
    yields a canned confirm (`…\n[[CONFIRM]]`) → ✅ → the mock’s CONFIRMED-turn
    `side_effect` invokes the REAL `send_to_lab` tool function with a prepared
    args dict + the handler-built ToolContext substitute (simulating the brain’s tool
    call; real services + real PG underneath) → assert: lab board `send_photo` hit the
    mock server; `SENT_TO_LAB` row exists; the manager chat collapsed to the main card
    with `🟡 🧪`; toast text asserted.
  - failure path: mocked manager yields a confirm, ✅-turn side_effect does NOTHING →
    outcome missing → error banner shown, `brain_dialog_outcome_missing` captured, state
    back to `in_dialog`.
- [ ] **Step 5 — run the standard subset, expect PASS** (incl. every C13-modified
  drift-lock): `uv run pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/ -q`.
- [ ] **Step 6 — mypy (FULL) + commit:**
  `git commit -m "feat(potential): buttonless brain-conducted producer (1c §4.4/§4.1)"`

**DoD:** program screen + calendar GONE (grep `enter_program_choice|enter_analyses_picker`
→ zero prod hits); ACTIVE-stage flows untouched (their tests green unchanged); both E2E
paths green; behavioural capture: entry/turn/confirm/cancel events all emitted (assert via
`capture_logs` in handler tests). **Risk/rollback:** the biggest task — revert the single
commit restores the button flow wholly (deletions and rewires are one commit by design).

---

### Task 15: brains + `common` wiring

**Files:**
- Modify: `ai/common/rules/conductor.md` step 3 (design §4.11 wording — ONE MESSAGE,
  ❓/⚠️ mandatory vs 💬 optional, never sequential interrogation)
- Create: `ai/common/rules/dialog-output.md` (boundaries NOT examples — owner rule:
  confirm frame · `[[CONFIRM]]` sentinel contract (C5) · ❓/💬/⚠️ fixed markers ·
  formatting vocabulary (bold=key+headers, italic=secondary, emoji situational,
  `#хэштег`, `[link](url)` only when tappable) · `full_ru`/`full_uz` editorial rule)
- Create: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (design §4.11:
  target set program→passport→date · passport freshness ~2 months · A/B identity ladder +
  transliteration-tolerant compare · `search_identity` REQUIRED after every successful
  passport read · tool order on ✅: `link_by_passport` FIRST then `send_to_lab` (design
  §4.5) · donor wording · lab-note handling · non-passport files · tools contract)
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/4-actions.md` (producer ACTION
  context) + `6-pipeline-knowledge.md` (program paragraph: no buttons — text via dialog)
- Modify: `ai/surfaces/lab-operator/CLAUDE.md` — dedupe ONLY the wording now in
  conductor/dialog-output («unsure → ask one short question», output-discipline overlap);
  its per-file reply protocol UNTOUCHED (design §4.11 byte-careful)
- Modify: `libs/llm/engine/normalizer_surface.py::build_normalizer_config` — add
  `common: tuple[str, ...] = ()` param passed into `SurfaceConfig`;
  `apps/potential/providers/normalizer.py` (BOTH providers) — build with
  `common=(str(settings.ai_root / "common/rules/conductor.md"),
  str(settings.ai_root / "common/rules/dialog-output.md"))` and pass `common=cfg.common`
  into the manager ctor (today they DON'T pass `common` — that arg forward is the bug to
  not repeat from the 1b Opus-guard lesson);
  `apps/lab/providers/intake.py` — extend `messaging_path` wiring to a `common` tuple
  incl. conductor + dialog-output (change `build_lab_operator_config`’s param to
  `common_paths: tuple[str, ...]` — grep its ONLY caller = this provider + its tests)
- Test: extend `tests/apps/potential/providers/test_normalizer_brain.py` (or the provider
  test that resolves managers): resolved manager’s assembled system prompt CONTAINS a
  conductor.md sentence AND a dialog-output sentence (pin the attach — the 1b post-work
  lesson: guard on the RESOLVED object, not a grep); same for the lab provider test;
  brain files exist + non-empty (`_read_brain` fails loud on missing — the provider test
  covers it implicitly)

- [ ] **Step 1 — failing provider tests** (resolved prompt lacks the fragments today).
- [ ] **Step 2 — run, expect FAIL.**
- [ ] **Step 3 — write the brain files + wiring.** Brain text drafted per dev-ai-brain
  discipline (English prose, RU/UZ user-facing wording verbatim where fixed; NO worked
  examples in dialog-output — owner rule); `[[CONFIRM]]` contract stated imperatively
  (“end EVERY confirm with a line containing exactly [[CONFIRM]]”).
- [ ] **Step 4 — run, expect PASS:**
  `uv run pytest tests/apps/potential/providers/ tests/apps/lab/providers/ -q`
- [ ] **Step 5 — mypy + commit:**
  `git commit -m "feat(ai): conductor refine + dialog-output + producer rules; common attach (1c §4.11)"`

**DoD:** both manager surfaces + lab-operator load conductor+dialog-output (resolved-object
tests); treatment flows unaffected (their drift-locks green — rules are additive, scoped
by ACTION/PLACE). **Risk/rollback:** brain files are data — revert; providers guarded by
tests.

---

### Task 16: knowledge-sync + full suite

**Files:**
- Create: `docs/system/apps/potential/producer-dialog.md` (flow, screens, FSM, sentinel,
  seatbelts, events, tools, collapse, restart-safety)
- Create: `docs/system/libs/lab-link.md` (port contract + adapter + boundary drift-locks)
- Modify: `docs/system/apps/potential/surfaces.md` (read_file surfaces note (C1), common
  fragments), `docs/system/libs/vision/vision-capture.md` (raw_decode parser, MANAGER
  capture source), lab system specs under `docs/system/apps/lab/` (lab_partners registry,
  operator whitelist auth, seeding recipe: the exact INSERT statements for
  `lab_partners` + `lab_partner_operators` — C4)
- Modify: `docs/system/apps/potential/logging-events.md` (the ACTUAL registry location —
  verified this session; `docs/potential/…` does not exist) — register `brain_dialog_started/turn/
  confirmed/cancelled/completed/outcome_missing/answer_discarded_stale_state`,
  `producer_tool_*`, `sent_to_lab`, `contact_link_suspected`, `dialog_collapse_*`,
  `file_captured` (manager source note)
- Modify: manager skill `ai/surfaces/qa-assistant/potential/skills/` — the producer dialog
  (how to send to lab, what the brain asks, ❓ vs 💬, passport reuse) — bilingual per the
  skills rule (RU/UZ verbatim from templates)
- NO edit to `CLAUDE.md`/rules (C11/C12 → hand-off owner-proposals)

- [ ] **Step 1 — write the docs** (spec content mirrors the SHIPPED code, not the design —
  re-read the final signatures while writing; dev-system-spec discipline).
- [ ] **Step 2 — FULL suite:** `uv run pytest tests/ -q` → expect: all green (known
  baseline: 1 xfail). Full-repo `uv run mypy libs apps` clean.
  `git grep -n "short_ru" -- apps libs ':!*test*'` (pathspecs AFTER `--`) → no NEW
  writer (only the legacy read-fallbacks).
- [ ] **Step 3 — commit:**
  `git commit -m "docs(1c): producer-dialog + lab-link specs, logging registry, manager skill"`

**DoD:** every §4.13 sync item shipped or explicitly routed to the hand-off
(CLAUDE.md budget note, timezone.md row); full suite + full mypy green.
**Risk/rollback:** docs-only; revert.

---

## Spec-coverage map (design → tasks; no orphans either way)

| Design item | Task(s) |
|---|---|
| §3 №1 engine (entry/loop/markers/confirm buttons/6 seams) | 6, 14 |
| §3 №2 dialog-collapse | 5, 14 |
| §3 №3 md links + accordion routing (already routed — C2) | 1 |
| §3 №4 producer rewrite + capture + deletions | 14 |
| §3 №5 tools + read_file gate (already open — C1) + seatbelts | 13 (+12) |
| §3 №6 SENT_TO_LAB + fold + consumers (§4.6 incl. F6 audit) | 8 |
| §3 №7 passports + DOB + MRZ + display_age | 2, 7 |
| §3 №8 identity search + link event + ladder | 12, 13, 15 |
| §3 №9 lab_partners swap + auth + env + LABORATORY retire | 9, 10 |
| §3 №10 lab_link port + adapter + mig lab/003 | 3, 11 |
| §3 №11 brains + conductor attach + dedupe | 15 |
| §3 №12 parser hardening | 4 |
| §3 №13 knowledge-sync | 16 (+C11/C12 hand-off) |
| §4.1 ✅ DB-outcome seatbelt / §5-2, F7 | 6 (engine), 14 (snapshot), E2E failure path |
| §5-1 double dispatch | 13 (seatbelt 1 test), engine committing-state test (6) |
| §5-3 wrong auto-link | 13 (link event append-only), 15 (ladder rules) |
| §5-4 registry swap blast | 9, 10 (C14 full list) |
| §5-5 passport confirm + MRZ ⚠️ | 2, 7, 13 |
| §5-6 latency/cost | engine reuses pool/max_turns/session memory (6); C12 note |
| §5-7 collapse dead-msg fallback | 5 |
| §5-8 prompt injection | tools confirm-gated + surface-gated (13) |
| Success criteria «manager…one dialog…lab card appears» | 14 E2E happy path |

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 row maps to a task (coverage map is
  bidirectional); terminology matches code read this session (`BrainDialogSG`,
  `CollapsePolicy`, `LabDispatcher`, `FlowStepCb`); fresh-eyes pass fixed the
  provider-file split (one `providers/producer.py`), the drift-lock timing (extinct
  grep moved to Task 10, case-insensitive), and the Task 12 title/scope.
- [x] COMPLETENESS: PASS — C1–C20 close every ambiguity incl. the two the design left
  open (sentinel C5, outcome seatbelt C7); every error path has a task+test (banner
  paths, outcome-missing, capture failure, MRZ mismatch, refusals); Clarify log ends
  with NOTHING open; two design staleness findings (C1, C2) verified against code.
- [x] GRANULARITY: PASS — 16 tasks, each with its own red→green cycle and commit; the
  one large task (14) is deliberately a single reviewable rewrite unit (deletions +
  rewires revert as one commit).
- [x] DEPENDENCY: PASS — graph table topologically valid; [P] only for 1–5 and 8
  (verified pairwise independent); migrations land with their first reader; no
  rename/drop → no two-deploy split needed (`managers.lab_id` kept per database.md §19).
- [x] TESTABILITY: PASS — every task names exact test files, run command, and expected
  FAIL→PASS transitions; drift-locks pin the contracts (boundary imports, registry
  extinct, read_file gate, StateFilter on CANCEL, `_SCOPE` additions).
- [x] FRESH-EXECUTOR: PASS — exact paths/signatures throughout; the formerly deferred
  internal lookups were resolved IN-SESSION and written in (`repost_main_card_fresh`
  signature `render/repost.py:67`, `data["manager"]` key, `normalize_phone`
  `libs/core/phone.py:42`, `FilesRepository.by_telegram_file_id`, snapshot has no date
  field). Remaining Execute-greps are line-level test-fixture edits only (Task 9/10),
  each with its file list given.
- [x] SAFETY: PASS — per-task risk/rollback; the ONLY destructive step is mig 019’s
  `DELETE … role='laboratory'` (dev/LAB rows only; prod has none — design §4.9),
  flagged with its reseed recipe (C4/Task 16); big-bang = no deploy in this phase.
- [x] RELOCATIONS: PASS — deletions re-grepped repo-wide this session; C13 (producer
  screens: 6 test deletions + 4 test edits + 2 prod callers) and C14 (17 lab-registry
  test files) supersede the design’s under-counts; every hit has a task line.
- [x] OBSERVABILITY: PASS — `brain_dialog_started/turn/confirmed/cancelled/completed/
  outcome_missing`, `producer_tool_*started/completed/refused`, `dialog_collapse_*`,
  `file_captured` — all INFO with `flow_run_id` + manager/contact ids, full prompts +
  replies untruncated (logging.md §2/§4); registry synced in Task 16; raw capture stays
  with BehaviourLogMiddleware (no double-logging).
- [x] ERROR-SURFACING: PASS — every prod-reachable failure reaches the topic:
  `brain_dialog_outcome_missing` at ERROR; LLM errors via `log_claude_error` choke
  point; capture failures `logger.exception`; tool crashes via the server.py choke
  point; a bilingual banner everywhere a manager is waiting (engine last-resort guard
  mirrors `_normalization_task`).
- [x] GROUND-TRUTH: PASS — External-API ledger filled for every named dep and proven
  from the INSTALLED packages (aiogram 3.29.1 signatures, claude-agent-sdk option
  fields) or EXECUTABLE checks (json.raw_decode; MRZ 7-3-1 + TD3/TD1 composite spans
  reproduced against the ICAO 9303 specimen values); google-genai skip-with-proof; no
  fact sourced from model memory; nothing deferred to Execute without a flag.
- [x] CROSS-REFS: PASS — full `Task N` sweep run after the final numbering (verification
  pass 2): all 40+ inline pointers listed and checked against the task graph; the 11 stale
  ones found were fixed the same pass (gate added to dev-plan 2026-07-04, owner-authorized).
- [x] RED-FIXTURES: PASS — every claimed-red fixture probed EXECUTABLE against live code
  (verification pass 2): the Task 4 recovery fixtures were found already-green and replaced
  with two verified-red shapes; Task 1/2/3/5/6 reds are new-module ImportError (exempt);
  Task 7+ reds are absent-enum/absent-table states verified by construction.
- [x] PATH-PIN: PASS — retroactive (gate added by retro P2 2026-07-04 AFTER this plan): verification
  pass 2 pinned all cited paths — the 3 unpinned ones found were fixed in `cc7217ee`.
- [x] BLAST-GREP: PASS — retroactive (same retro P2): verification pass 2 enumerated the DI/registry
  blast radius wider than the design (4 `test_program_choice` + 17 lab-registry test files listed).
- [x] GEMINI-REVIEW: ran on full verbatim plan+rules — **4 confirmed / 0 refuted**, all
  four fixed inline (Task 9 `yield` per DI §4 · Task 14 `on_success` async-closure type
  fix · Task 14 CANCEL excludes the entry anchor from deletion · Task 13
  `link_by_passport` gains the `confidence` arg). Cost row `ok` in
  `docs/development/gemini-costs.csv` (2026-07-04, $0.39, verdict
  significant_concerns → addressed). History: the FIRST 3 runs failed
  `GeminiSchemaError raw=None` — root-caused to thinking eating the 16384
  `max_output_tokens` cap (finish_reason=MAX_TOKENS; the fixed seed made retries
  byte-identical re-bills, ≈$0.79, 3 `unparseable` ledger rows); fixed
  owner-authorized in `4b2065cb` (cap→65536 + attempt-aware retry + finish_reason
  logging + truncation guard), after which the review ran clean (thinking alone used
  23.5k tokens — above the old cap, confirming the root cause).

**Verification pass 2 (same day, owner-requested full re-check — found & FIXED):**
- 11 stale cross-task references left over from a provisional numbering (C1→13, C4→16,
  C5→15, C6→14, C8→14, C13→14, C14→9/10, C16→8, skill-table Task 12/Task 9, Task 5 DoD,
  Task 9 DoD drift-lock contradiction) — a full `Task N` sweep now resolves cleanly.
- Task 4 fixtures were NOT red: the live parser (executable check) already handles
  brace-less trailing prose; fixtures replaced with the two verified-red shapes (second
  object in the tail · stray `}`), truncated pin kept.
- 3 wrong paths pinned to reality: E2E home = `tests/apps/potential/scenarios/` (no
  `e2e/` dir exists), logging registry = `docs/system/apps/potential/logging-events.md`,
  UZ-string tests = `tests/libs/templates/test_flows.py`.
- The CANCEL drift-lock discovers by GLOB (read this pass) — `producer_dialog.py` matches
  none → Task 14 now instructs adding it to the `globs` tuple (hedge removed).
- Self-argumentative wording cleaned (Task 9 boundary note, Task 13 ToolSignals); one
  >88-col snippet line wrapped; `git grep` pathspec order corrected.
- External re-verification (not memory): context7 aiogram (deleteMessages skips missing
  ids, bool return; 48h delete limit irrelevant — dialog msgs are minutes old) · context7
  claude-agent-sdk (`@tool`/`create_sdk_mcp_server`/`mcp_servers`/`allowed_tools`
  `mcp__<srv>__<tool>` naming — matches `server.py` and the plan) · web: Telegram Bot API
  HTML supports `<a href="tg://user?id=…">` mentions + `<blockquote expandable>` (no
  nesting) · web: ICAO 9303 7-3-1 `L898902C<`→3 independently confirmed (313 mod 10).
- Pydantic extra-key ignore for the `Manager.lab_id` drop verified executable (C10).

## Execution notes

- Commit per task (16 commits + the hand-off commit); stage and commit in SEPARATE Bash
  calls (plan-gate hook timing).
- Any discovered fork at Execute → Clarify-log discipline: append a `C-Exec-N` entry to
  THIS file with the resolution; behaviour forks are NOT open (design closed them).
- LAB real-vision acceptance (real passport photos, msg ids 747060/758716/746827 in
  `others/harvest/data/files/`) stays a CROSS-PHASE item (hand-off), not a task here.
