# conveyor-1-fix-3 — Implementation Plan

> **For the executor:** dev cycle Execute stage (`dev-execute` skill) — main context,
> task-by-task TDD, one commit per green task. Subagents FORBIDDEN. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the 7 owner-approved acceptance decisions (glossary policy, code-supplied
phones in identity search, identity-answer memory, self-resolving passport on send,
ONE `program_age_block` rule for every surface, dead-topic redeliver, unread enumeration).

**Architecture:** Deterministic writes move behind code paths / tool gates; the age/program
policy collapses into one pure function (`compute_program_age_block`) consumed by card mode,
button styling, handlers, MCP gates and the advisor STATE; the lab deliver path self-heals a
swept topic via the existing `prior` rebuild.

**Tech stack:** Python 3.13, aiogram 3.29.1 (Bot API 10.1), asyncpg, Dishka, structlog,
pytest-asyncio (+xdist), real-PG test containers. No new dependencies.

**Design:** `docs/development/plans/2026-07-08-conveyor-1-fix-3-design.md` — read it FIRST.
Rules to read: `.claude/rules/handlers.md`, `templates.md`, `logging.md`, `error-handling.md`,
`timezone.md`, `database.md` §20, `testing.md`. Brain edits follow `dev-ai-brain`
(boundaries, not examples).

## Global constraints

- Ages: `DONOR_AGE_MAX_INCLUSIVE = 31`, `SURROGATE_AGE_MAX_INCLUSIVE = 40` (existing,
  `apps/potential/common/constants.py`). Passport freshness: `PASSPORT_FRESH_DAYS = 60`
  (moves to the same file, Task 8).
- Every trainee/manager-facing string via `_t(ru, uz)` + a UZ-branch test.
- Every new/changed code path emits structlog events (INFO), names registered in
  `docs/system/apps/potential/logging-events.md` / `docs/system/apps/lab/logging-events.md`.
- New event types ride `candidate_events.event_type` free-form text — NO migration
  (database.md §20: adding JSONB keys/new types is safe).
- Popups are toasts (`callback_answer.text`), never modal alerts (middleware.md §5).
- Tool refusals are NORMAL text results (`is_error` unset) via the `_refuse` choke point;
  `error:` results use `_error`.
- Test run (fast): `pytest tests/apps/potential/ tests/apps/lab/ tests/libs/` — final gate
  runs full `pytest tests/` (cross-cutting: enums + fold touched).
- Line length ≤ 88 cols; mypy strict-clean; ruff families F E W I UP B C4 SIM RET PTH TC.
- Time: only `business_today()` / `now_tashkent()` / `TASHKENT` from `libs/core/timezone.py`
  (tests included — no naive clock, timezone.md §4).

## §2 Skill audit trail

- READ `python-idioms` — line-level idioms for all new code (guard clauses, frozenset,
  comprehensions).
- READ `error-handling-patterns` — narrow catches (`TelegramBadRequest` only in Task 16),
  log-or-raise, no bare except; review[5]-style loud-but-non-fatal event append.
- READ `structured-logging` — event naming, kwargs not f-strings, `capture_logs` gotchas.
- READ `python-testing-strategies` — AAA, factory fixtures, mock at service boundary,
  parametrize boundaries.
- READ `python-layered-architecture` — new module placement
  (`apps/potential/services/program_age_block.py`, single-project, behind a clean
  function interface for a later `libs/` move).
- READ `python-design-patterns` — "start with a function" (pure fn + frozen value record,
  mirrors `fold.py`); enum+flags over class hierarchy.
- READ `telegram-features` — colored buttons (`style=` param, aiogram 3.25+ — installed
  3.29.1), `THREAD_NOT_FOUND`/`message thread not found` BadRequest strings, toast limits.
- READ `postgres-patterns` — `= ANY($n::text[])` batch arm (§5), `$` params only, EXISTS
  subqueries.
- READ `test-quality` — parametrized boundary matrix for `compute_program_age_block`
  (40/41 × source, 31/32, donor_rejected, program matrix).
- SKIP `async-python-patterns` — no new tasks/TaskGroup/cancellation; Task 16 is
  sequential awaits inside an existing async method.
- SKIP `redis-patterns` — only reuses existing one-line `forget_thread` (Redis DEL).
- SKIP `fastapi-patterns` — no `api/` routes touched.
- SKIP `python-performance` — pure O(events) folds, no hot path added.
- SKIP `docker-patterns`/`docker-networking-images` — no deployment change.
- SKIP `mock-telegram-server` — no NEW Telegram API method or update type
  (send_message/create_forum_topic/editMessageText already mocked); new tests are unit +
  direct handler invocation per existing conventions (handlers.md §28 pattern).
- `context7` not pulled — no new library; every external fact proven against the INSTALLED
  package or a live probe (ledger below).

## §3 External-API verification ledger

| Dep | Fact | Proof (source) |
|---|---|---|
| aiogram 3.29.1 | `TelegramBadRequest.message: str` carries the server string; `Bad Request: message thread not found` matches `_is_thread_gone` | live probe 2026-07-08: constructed `TelegramBadRequest(method=SendMessage(...), message="Bad Request: message thread not found")` → `.message` present, `_is_thread_gone(e) is True` |
| aiogram 3.29.1 | `InlineKeyboardButton(style="danger")` supported (colored buttons, 9.4+) | installed version 3.29.1 / API 10.1 (probe) ≥ 3.25 floor (`telegram-features` version table); already used repo-wide via `libs/telegram/colored_button.py::styled_button` |
| aiogram retry/errors | thread-gone is a 400 `TelegramBadRequest` — NOT retryable; 429s absorbed by `GroupSender` (existing) | `telegram-features` error matrix + existing `_THREAD_GONE` tuple pinned by live capture F-Z4a |
| asyncpg (installed) | `= ANY($3::text[])` array param; `ANY` over an empty array matches nothing (no NULL guard needed); `EXISTS` correlated subqueries | `postgres-patterns` §5 + existing repo pattern (`database.md` §7); exercised by real-PG tests in Task 3/6 |
| structlog 25.x | kwargs events; `capture_logs()` disables processors | `structured-logging` skill (read) |
| stamina | no new retry needed (asyncpg pool + redis-py reconnect; Telegram via GroupSender) | `error-handling.md` §4 categories — all I/O in this phase is asyncpg/Redis/Telegram |

No line deferred to Execute.

## Norms & safeguards

- Naming: log events snake_case verbs, `producer_tool_<name>_{started,completed,refused}`.
- Tool seatbelt order preserved: `_not_confirmed` (where gated) → `_no_contact` → arg
  parse → container work.
- `record_identity_answer` and `mark_messages_seen` are the ONLY non-confirm-gated
  producer tools (both are "the manager's message IS the fact" acknowledgements).
- Invariant: refuted identity pairs are never re-shown (§D-4.12); the HISTORY line keeps
  the fact visible; deliberate re-link stays possible via `link_by_passport`.
- Invariant: tool age gates keep CURRENT severity (D2) — passport-first-else-anketa > 40
  refuses; the two-tier softening is card-render-only.
- Invariant: `reschedule_send` stays age-ONLY (documented exception — never route it
  through `_program_gate`).
- Invariant: ONE rebuild attempt per deliver call (no retry loop).
- Migrations: none (free-form event_type + JSONB payload keys).

## Clarify log (all closed — nothing open)

1. **`card.phones` element type** — design wrote `phones=[p for p in card.phones]`;
   `PotentialCardData.phones` is `list[ContactPhone]` (Pydantic). Resolution: pass
   `[p.phone for p in card.phones]` (Task 4).
2. **`PassportRecord.created_at is None`** (hand-built test rows only; read path always
   fills it) — staleness check treats `created_at=None` as NOT stale (mirrors advisor
   `_passport_part`, which renders no freshness verdict for it). (Task 8)
3. **`producer_outcome.py` C15 arm** — design missed it: `IDENTITY_CHECK_PENDING` is a
   confirm-outcome arm ONLY because `record_identity_pending` was confirm-gated. The new
   tool is NOT gated, so the arm would fake outcomes (exactly the documented
   PARTNER_MESSAGES_SEEN rationale). Resolution: remove `EventType.IDENTITY_CHECK_PENDING`
   from the `linked` arm; do NOT add `IDENTITY_REFUTED`. (Task 5)
4. **Brain drift-lock needle** — `tests/apps/potential/providers/test_normalizer_brain.py::
   test_producer_rules_carry_1d_contracts` pins `"record_identity_pending"` in
   `8-producer.md`; needle switches to `"record_identity_answer"`. (Task 5)
5. **🥼🥼 popup for `donor_blocked_by="doctor"`** — design E says the style missed the
   doctor case and popups unify under ⚠️; showing the AGE text for a doctor rejection would
   lie. Resolution: per-cause popup — age → existing `popup_donor_age_limit()`, doctor →
   NEW `popup_donor_rejected_2nd()` («⚠️ Врач запретил — донорство закрыто»), matching the
   §4.5F refusal voice. (Task 13)
6. **PROGRAM_SWITCHED written only when the column actually changed** — `set_program_type`
   returns `updated: bool`; append the event only on `True` (a same-value call is a no-op,
   not a switch; first set `prev_program=None` IS a change). The implicit `send_to_lab`
   branch appends with `decided_by="manager"` and the send's `full_ru`/`full_uz` as the
   dispatch context; its append is loud-but-non-fatal (send row already committed —
   review[5] rationale). (Task 14)
7. **DIF program popup needs the program** — `ProgramAgeBlock` stays as designed (flags
   only); the handler picks the popup via
   `compute_effective_program(card.contact.program_type, card.events)`
   (`apps/potential/services/track_state/effective_program.py`). (Task 12)
8. **`fold_card_states` signature** — the `age: int | None` kwarg is REPLACED by
   `block: ProgramAgeBlock | None` (age fed only `compute_card_mode`). Callers audited
   (BLAST-GREP): `card_service.py` (updated), `filter_counts_service.py` +
   `build_candidate_row` + `test_fold.py` (3-arg, unaffected),
   `test_card_mode.py` (repointed Task 10), `test_track_b_full_cycle.py:300` (3-arg,
   unaffected). No Dishka graph change.
9. **Warning line placement** — main card body only (design B: "the card renders NORMAL
   with a warning line under the header"); the track-B submenu is unchanged.
10. **Advisor doctor-cause wording** — `donor_blocked_by="doctor"` STATE line renders
    `donor programs closed (2nd doctor rejected)` (design lists only the age example;
    the doctor cause must not print a fake age).

## Task graph

| # | Task | Depends on |
|---|---|---|
| 1 | [P] Brain: glossary per-term Expand? policy (item 1) | — |
| 2 | [P] Brain: enumerate every unread message (item 7) | — |
| 3 | Identity search — phones array + matched_phone (item 2, service) | — |
| 4 | search_identity tool — code-supplied phones (item 2, tool+brain) | 3 |
| 5 | record_identity_answer tool + IDENTITY_REFUTED event (item 3a) | — |
| 6 | Suppression re-key + pending flag in search SQL (item 3b) | 5 |
| 7 | Fold clears pending on refuted + advisor renderer (item 3c) | 5 |
| 8 | send_to_lab resolves the passport itself (item 4) | — |
| 9 | `program_age_block` pure function (item 5A) | — |
| 10 | Two-tier card mode + anketa warning line (item 5B) | 9 |
| 11 | AGE_STOP keyboard pair + popup rewrite (item 5C) | 10 |
| 12 | 💉 ДИФ red by program + dispatch guard (item 5D) | 10 |
| 13 | 🥼🥼 rewire onto the block (item 5E) | 10 |
| 14 | MCP gates as consumers + switch tool + PROGRAM_SWITCHED (item 5F) | 9 |
| 15 | Advisor STATE block line + brain §Program & age blocks (item 5G) | 10, 14 |
| 16 | Deliver into a dead topic → rebuild + redeliver (item 6) | — |
| 17 | Knowledge sync — system specs + registries + manager skill | 1–16 |
| 18 | Final gate — full suite + lint | 17 |

Tasks 1–2 are [P] (brain-text only, disjoint files/sections). Everything else runs in
order (Tasks 4, 5, 8, 14 share `mcp_producer_tools.py`; 10–13 share render files).

---

### Task 1: Brain — glossary per-term Expand? policy (item 1)

**Files:**
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/2-glossary.md`

No code, no tests (brain-only; acceptance = live Z9.6 re-run at Post-work).

- [ ] **Step 1:** Rewrite the preamble + add the **Expand?** column:

```markdown
# Medical Glossary

Terms the managers use in their notes. The English-meaning column is for YOUR
understanding only. In output, expand a term ONLY when its row says so —
familiar abbreviations stay exactly as the manager wrote them; never guess a
different meaning.

| Term | Expand? | English meaning | Russian expansion | Uzbek expansion |
|---|---|---|---|---|
| ДИФ, диф, DIF | yes — always expand | Diferelin injection | Диферелин, инъекция | Diferelin, in'ektsiya |
| Коки, коки, КОК, kok | no — keep the abbreviation | combined oral contraceptives | комбинированные оральные контрацептивы | kombinirlangan oral kontratseptivlar |
| ИМТ | no — keep | body mass index (BMI) | индекс массы тела | tana massa indeksi |
| ТТГ | no — keep | thyroid-stimulating hormone (TSH) | тиреотропный гормон | tireotrop gormon |
| ХГЧ | no — keep | human chorionic gonadotropin (hCG) | хорионический гонадотропин | xorionik gonadotropin |
| ЭКО | no — keep | in vitro fertilization (IVF) | экстракорпоральное оплодотворение | ekstrakorporal urug'lantirish |
| сурмама | naming: dialog-output.md Voice | surrogate mother | суррогатная мать | surrogat ona |
| донор | naming: dialog-output.md Voice | egg donor | донор яйцеклеток | tuxumhujayra donori |
| реципиентка | naming: dialog-output.md Voice | recipient woman | женщина-реципиент | qabul qiluvchi ayol |
```

- [ ] **Step 2:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 1 — glossary per-term Expand? policy"`

**DoD:** table carries the Expand? column; preamble no longer says «always use the
correct expansion». **Rollback:** revert the file.

### Task 2: Brain — enumerate every unread message (item 7)

**Files:**
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (§Unread lab messages)

- [ ] **Step 1:** Replace the section body with:

```markdown
## Unread lab messages — first duty
When STATE shows unread lab messages, START by relaying EVERY unread message
to the manager — each one, translated to her language, on its own line; never
a summary, never a selection. Only after ALL of them are shown call
`mark_messages_seen` — the badge clears only through that call. Do this
before conducting whatever she came to do.
```

- [ ] **Step 2:** Run the drift-lock: `pytest tests/apps/potential/providers/test_normalizer_brain.py -q` → PASS (needles `mark_messages_seen` etc. still present).
- [ ] **Step 3:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 2 — producer relays every unread message before mark_messages_seen"`

**DoD:** section demands per-message enumeration. **Rollback:** revert.

### Task 3: Identity search — phones array + matched_phone (item 2, service half)

**Files:**
- Modify: `apps/potential/services/identity_search.py`
- Test: `tests/apps/potential/services/test_identity_search.py`

**Interfaces — produces:**
`IdentitySearchService.search(*, passport_no: str, dob: date | None, phones: Sequence[str], exclude_contact_id: int) -> list[IdentityCandidate]`
(the `phone: str | None` param is GONE). `IdentityCandidate.matched_phone` now names the
ACTUAL stored number that hit (from SQL), not the input echo.

- [ ] **Step 1: Failing tests** (append to `test_identity_search.py`; harness = real PG,
  `_contact`/`_add_phone` helpers exist in the file):

```python
async def test_phone_arm_matches_any_of_the_girls_numbers(pg_pool) -> None:
    girl = await _contact(pg_pool, name="Новая")
    other = await _contact(pg_pool, name="Старая")
    await _add_phone(pg_pool, other, "998901112233")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="ZZ0000000",
        dob=None,
        phones=["+998 90 000-00-00", "+998901112233"],
        exclude_contact_id=girl,
    )
    assert [c.contact_id for c in found] == [other]
    assert found[0].matched_on == ("phone",)
    # the ACTUAL number that hit, not the first input
    assert found[0].matched_phone == "998901112233"


async def test_empty_phones_disables_the_phone_arm(pg_pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_phone(pg_pool, other, "998901112233")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="ZZ0000000", dob=None, phones=[], exclude_contact_id=girl
    )
    assert found == []
```

- [ ] **Step 2:** Run: `pytest tests/apps/potential/services/test_identity_search.py -q`
  → FAIL (`TypeError: search() got an unexpected keyword argument 'phones'`) — signature
  change, trivially red.
- [ ] **Step 3: Implementation.**
  - Signature: `phones: Sequence[str]` (import `from collections.abc import Sequence`)
    replaces `phone`.
  - Normalize + dedupe preserving order:
    `normalized = [n for n in dict.fromkeys(normalize_phone(p) for p in phones if p) if n]`
  - SQL `$3` becomes `text[]`; both phone arms switch to
    `WHERE ph.phone = ANY($3::text[])` (live) / `pht.phone = ANY($3::text[])` (trash) —
    drop the `$3::text IS NOT NULL` guards (ANY over an empty array matches nothing).
  - `matches` CTE gains a `matched_phone` column: live arm `ph.phone`, trash arm
    `pht.phone`, all other arms `NULL::text`; `agg` adds
    `max(matched_phone) AS matched_phone`; the outer SELECT carries it.
  - `IdentityCandidate` construction: `matched_phone=r["matched_phone"]` (drop the
    `normalized if "phone" in matched` echo).
  - `fetch` call passes `normalized` (a list binds to `text[]`).
  - Logging: field `phone` → `phones=normalized`.
- [ ] **Step 4:** Run the same file → PASS; also existing tests in it now updated: change
  every `phone="..."` call in the file to `phones=["..."]` / `phones=[]` (mechanical).
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 3 — identity search takes the girl's phone LIST, reports the matched number"`

**DoD:** phone-only hit via the 2nd number returns `matched_phone` = the stored number;
empty list → no phone matches; `identity_search_completed` logs `phones` (list).
**Risk/rollback:** SQL-only + signature; callers fixed in Task 4 — suite is red between
Task 3 and 4 ONLY for the tool tests, so run Task 3's file, not the full suite, then
proceed immediately to Task 4.

### Task 4: search_identity tool — code supplies the phones (item 2, tool + brain)

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py` (`_SEARCH_SCHEMA`, `_run_search_identity`,
  tool description)
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (§Identity)
- Test: `tests/apps/potential/test_mcp_producer_tools.py`

**Interfaces — consumes:** Task 3's `search(..., phones=...)`.

- [ ] **Step 1: Failing tests** (in `test_mcp_producer_tools.py`; `_card()` factory gains
  `card.phones = []` as default — add there; MagicMock is not iterable):

```python
async def test_search_identity_passes_card_phones(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.phones = [MagicMock(phone="+998901112233"), MagicMock(phone="+998900000000")]
    mocks.fetcher.fetch_card.return_value = card
    await tools["search_identity"].run({"passport_no": "AB1"}, _ctx(container))
    kwargs = mocks.identity.search.await_args.kwargs
    assert kwargs["phones"] == ["+998901112233", "+998900000000"]
    assert "phone" not in kwargs


def test_search_schema_has_no_phone(tools: dict[str, Any]) -> None:
    schema = tools["search_identity"].input_schema
    assert "phone" not in schema["properties"]
```

- [ ] **Step 2:** Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q -k "search"`
  → FAIL (schema still has `phone`; `search` called with `phone=` kwarg → also fixes the
  Task-3 breakage of the old kwarg).
- [ ] **Step 3: Implementation.**
  - `_SEARCH_SCHEMA`: delete the `phone` property (required stays `["passport_no"]`).
  - `_run_search_identity`: inside `async with ctx.container() as req:` resolve
    `fetcher = await req.get(CardFetcher)`, fetch the card
    (`contact_id=contact_id, telegram_id=ctx.telegram_id`), then
    `found = await service.search(passport_no=passport_no, dob=dob,
    phones=[p.phone for p in card.phones], exclude_contact_id=contact_id)`.
  - Tool description: "…same passport №, date of birth or phone (incl. the archive) —
    her phone numbers are supplied by the code…".
  - Update the existing search tests that stubbed `phone` args (mechanical), keep
    `test_search_whitelists_photo_ids` green (set `card.phones = []` in `_card`).
- [ ] **Step 4:** Brain `8-producer.md` §Identity first line becomes:
  «Call `search_identity` (passport №, DOB — her phone numbers are added by the code,
  you never pass them) BEFORE the confirm. The ladder: …» (rest unchanged).
- [ ] **Step 5:** Run: `pytest tests/apps/potential/test_mcp_producer_tools.py tests/apps/potential/providers/test_normalizer_brain.py -q` → PASS.
- [ ] **Step 6:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 4 — search_identity: phone leaves the schema, code supplies the card's numbers"`

**DoD:** schema drift-lock green; the tool threads ALL card phones; brain no longer asks
the model to pass a phone. **Rollback:** revert both files (Task 3 must revert with it).

### Task 5: `record_identity_answer` tool + `IDENTITY_REFUTED` event (item 3a)

**Files:**
- Modify: `apps/potential/models/enums.py` (EventType)
- Modify: `apps/potential/mcp_producer_tools.py`
- Modify: `apps/potential/mcp_producer_messages.py`
- Modify: `apps/potential/services/producer_outcome.py`
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`
  (§Identity confrontation)
- Test: `tests/apps/potential/test_mcp_producer_tools.py`,
  `tests/apps/potential/services/test_producer_outcome.py`,
  `tests/apps/potential/providers/test_normalizer_brain.py`

**Interfaces — produces:** `EventType.IDENTITY_REFUTED = "identity_refuted"` (payload
`{other_contact_id: int, matched_on: list[str]}`); tool `record_identity_answer`
(schema `{other_contact_id: int (req), answer: "refuted"|"pending" (req), matched_on: [str]}`,
NOT confirm-gated). `record_identity_pending` is REMOVED (registration + run fn + schema).

- [ ] **Step 1: Failing tests** (replace the three `test_record_identity_pending_*` tests):

```python
async def test_record_identity_answer_refuted_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["record_identity_answer"].run(
        {"other_contact_id": 55, "answer": "refuted", "matched_on": ["passport_no"]},
        _ctx(container, confirmed=False),  # NOT confirm-gated
    )
    assert "recorded" in out["content"][0]["text"]
    kwargs = mocks.events.append.await_args.kwargs
    assert kwargs["event_type"] == EventType.IDENTITY_REFUTED
    assert kwargs["payload"] == {"other_contact_id": 55, "matched_on": ["passport_no"]}


async def test_record_identity_answer_pending_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    await tools["record_identity_answer"].run(
        {"other_contact_id": 55, "answer": "pending"}, _ctx(container, confirmed=False)
    )
    kwargs = mocks.events.append.await_args.kwargs
    assert kwargs["event_type"] == EventType.IDENTITY_CHECK_PENDING
    assert kwargs["payload"] == {"other_contact_id": 55, "matched_on": []}


async def test_record_identity_answer_bad_answer_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["record_identity_answer"].run(
        {"other_contact_id": 55, "answer": "maybe"}, _ctx(container)
    )
    assert out.get("is_error") is True
    mocks.events.append.assert_not_awaited()
```

- [ ] **Step 2:** Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q -k identity_answer`
  → FAIL (`KeyError: 'record_identity_answer'`).
- [ ] **Step 3: Implementation.**
  - `enums.py` after `IDENTITY_CHECK_PENDING`:
    `IDENTITY_REFUTED = "identity_refuted"` with comment
    `# fix-3 §4.3: the manager's «нет, другая» answer — suppression key for identity_search.`
  - `mcp_producer_messages.py`: rename section; add
    `IDENTITY_ANSWER_INVALID = 'error: answer must be "refuted" or "pending"'`;
    `IDENTITY_REFUTED_RECORDED = "identity answer recorded — not the same person"`;
    keep `IDENTITY_RECORDED` (pending) + `IDENTITY_IDS_INT`.
  - `mcp_producer_tools.py`: `_PENDING_SCHEMA` → `_ANSWER_SCHEMA` (add
    `"answer": {"enum": ["refuted", "pending"]}`; required
    `["other_contact_id", "answer"]`). `_run_record_identity_pending` →
    `_run_record_identity_answer`: NO `_not_confirmed` (docstring: the manager's answer
    in the dialog IS the fact — the confirm gate is what lost it live, Z1.4; cf.
    `mark_messages_seen`); `_no_contact` stays; parse `answer`, refuse
    `IDENTITY_ANSWER_INVALID` when out of set; event type by answer; logging
    `producer_tool_record_identity_answer_{started,completed}` with `answer=` field;
    result text `IDENTITY_REFUTED_RECORDED` / `IDENTITY_RECORDED`.
  - Registration: name `record_identity_answer`, description: "The manager answered the
    same-girl confrontation: `refuted` = «нет, другая» (recorded immediately — the pair
    is never re-asked), `pending` = «подожди/уточню» (the card shows ⚠️ жду ответа).
    Call the MOMENT she answers — no confirm needed."
  - `producer_outcome.py`: remove `EventType.IDENTITY_CHECK_PENDING` from the `linked`
    tuple; comment becomes
    `# C15 (1d): close_send confirms. identity answers are NOT confirm-gated`
    `# (fix-3) — like PARTNER_MESSAGES_SEEN they must not fake an outcome.`
  - Update `tests/apps/potential/services/test_producer_outcome.py`: the case asserting
    an `IDENTITY_CHECK_PENDING` event yields `ok=True` flips to `ok=False` (adjust the
    existing test in place).
  - Tool-name lists: `test_mcp_producer_tools.py:1118` region and
    `test_normalizer_brain.py:134` — `record_identity_pending` → `record_identity_answer`.
- [ ] **Step 4:** Brain `8-producer.md` §Identity confrontation — replace the wrap-up
  sentence with:

```markdown
A "yes" → link (`confirmed_same_name=true`). «нет, это другая» → call
`record_identity_answer(answer="refuted")` IMMEDIATELY — before anything else —
then proceed as a separate girl; the pair is remembered and never re-asked.
«подожди / уточню» → `record_identity_answer(answer="pending")` — the card
shows the ⚠️ waiting line until an answer; a later "yes" is still
`link_by_passport(confirmed_same_name=true)`. A search result flagged
`pending: true` → ONE short reminder line («вопрос по личности с картой №N всё
ещё открыт»), never a full re-confrontation. Never leave the question hanging
silently.
```

- [ ] **Step 5:** Run: `pytest tests/apps/potential/test_mcp_producer_tools.py tests/apps/potential/services/test_producer_outcome.py tests/apps/potential/providers/test_normalizer_brain.py -q` → PASS.
- [ ] **Step 6:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 5 — record_identity_answer (not confirm-gated) + identity_refuted event"`

**DoD:** both answers write their events with no confirm; old tool gone from the
registry; outcome arms no longer count pending events. **Rollback:** revert the five
files together.

### Task 6: Suppression re-key + pending flag in the search SQL (item 3b)

**Files:**
- Modify: `apps/potential/services/identity_search.py`
- Test: `tests/apps/potential/services/test_identity_search.py`

**Interfaces — produces:** `IdentityCandidate.pending: bool = False` (rides the tool's
JSON payload via `asdict`).

- [ ] **Step 1: Failing tests** (real PG; helper writes events directly):

```python
async def _event(
    pool: asyncpg.Pool, cid: int, etype: str, payload: dict[str, object]
) -> None:
    await pool.execute(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, $2, $3, 1)
        """,
        cid, etype, payload,
    )


async def test_refuted_pair_is_suppressed(pg_pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1234567")
    await _event(pg_pool, girl, "identity_refuted", {"other_contact_id": other})
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1234567", dob=None, phones=[], exclude_contact_id=girl
    )
    assert found == []


async def test_old_link_suspected_false_no_longer_suppresses(pg_pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1234567")
    await _event(
        pg_pool, girl, "contact_link_suspected",
        {"other_contact_id": other, "confirmed": False},
    )
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1234567", dob=None, phones=[], exclude_contact_id=girl
    )
    assert [c.contact_id for c in found] == [other]  # dead key no longer hides her


async def test_pending_pair_returned_flagged(pg_pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1234567")
    await _event(pg_pool, girl, "identity_check_pending", {"other_contact_id": other})
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1234567", dob=None, phones=[], exclude_contact_id=girl
    )
    assert found[0].pending is True


async def test_pending_cleared_by_newer_resolution(pg_pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1234567")
    await _event(pg_pool, girl, "identity_check_pending", {"other_contact_id": other})
    await _event(
        pg_pool, girl, "contact_link_suspected",
        {"other_contact_id": other, "confirmed": True},
    )
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1234567", dob=None, phones=[], exclude_contact_id=girl
    )
    assert found[0].pending is False
```

- [ ] **Step 2:** Run: `pytest tests/apps/potential/services/test_identity_search.py -q -k "refuted or pending or suspected"`
  → FAIL (old suppression key: `test_old_link_suspected_false_no_longer_suppresses` red —
  the pair is currently hidden; `pending` attr missing on the others).
- [ ] **Step 3: Implementation** (`identity_search.py`):
  - `refuted` EXISTS clause: `e.event_type = 'identity_refuted'` and DROP the
    `payload->>'confirmed' = 'false'` predicate (same both-directions pair check).
  - New `pending` output column:

```sql
       EXISTS (
           SELECT 1 FROM call_bot.candidate_events pe
           WHERE pe.event_type = 'identity_check_pending'
             AND (
               (pe.contact_id = $4
                AND (pe.payload->>'other_contact_id')::bigint = a.contact_id)
               OR (pe.contact_id = a.contact_id
                   AND (pe.payload->>'other_contact_id')::bigint = $4)
             )
             AND pe.id > COALESCE((
               SELECT max(re.id) FROM call_bot.candidate_events re
               WHERE re.event_type IN ('contact_link_suspected', 'identity_refuted')
                 AND (
                   (re.contact_id = $4
                    AND (re.payload->>'other_contact_id')::bigint = a.contact_id)
                   OR (re.contact_id = a.contact_id
                       AND (re.payload->>'other_contact_id')::bigint = $4)
                 )
             ), 0)
       ) AS pending
```

  - `IdentityCandidate`: add `pending: bool = False` (with comment
    `# fix-3 §4.3: an unanswered «та же девушка?» — the brain reminds, never re-confronts`);
    construction `pending=r["pending"]`.
  - `suppressed_refuted` counting unchanged (it now counts something real).
- [ ] **Step 4:** Run the file → PASS. Then
  `pytest tests/apps/potential/test_mcp_producer_tools.py -q -k search` → PASS
  (`asdict` picks `pending` up automatically).
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 6 — suppression re-keyed to identity_refuted; pending pairs returned flagged"`

**DoD:** the four tests above green; the unreachable `contact_link_suspected{confirmed:false}`
key is gone. **Rollback:** revert the file (Task 5's event writer keeps working — nothing
reads the SQL except the service).

### Task 7: Fold clears pending on refuted + advisor renderer (item 3c)

**Files:**
- Modify: `apps/potential/services/track_state/fold.py` (`compute_pending_identity`)
- Modify: `apps/potential/services/advisor_context.py` (`_EVENT_RENDERERS`)
- Test: `tests/apps/potential/services/track_state/test_fold.py`,
  `tests/apps/potential/services/test_advisor_context.py`

- [ ] **Step 1: Failing tests.** In `test_fold.py` — use the file's `_ev(eid, etype,
  payload)` factory (line 13) and import `compute_pending_identity`:

```python
def test_pending_identity_cleared_by_identity_refuted() -> None:
    events = [
        _ev(1, EventType.IDENTITY_CHECK_PENDING, {"other_contact_id": 55}),
        _ev(2, EventType.IDENTITY_REFUTED, {"other_contact_id": 55}),
    ]
    assert compute_pending_identity(events) is None


def test_pending_identity_survives_refuted_for_other_pair() -> None:
    events = [
        _ev(1, EventType.IDENTITY_CHECK_PENDING, {"other_contact_id": 55}),
        _ev(2, EventType.IDENTITY_REFUTED, {"other_contact_id": 99}),
    ]
    assert compute_pending_identity(events) is not None
```

  In `test_advisor_context.py` — use the file's `_contact()` / `_event()` / `_card()` /
  `_builder_for()` helpers (lines 35–92); copy the shape of
  `test_contact_link_suspected_renders_named` (line 573):

```python
async def test_identity_refuted_renders() -> None:
    events = [_event(EventType.IDENTITY_REFUTED, {"other_contact_id": 55})]
    builder = _builder_for(_card(_contact(), events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=7)
    assert "identity answered: NOT the same person as contact 55" in out
```

  (Adapt the `_event`/`_builder_for` call signatures to the file's exact helpers —
  copy-modify the line-573 test.)
- [ ] **Step 2:** Run both files with `-k refuted` → FAIL (pending survives; renderer
  falls to the generic line `identity refuted`).
- [ ] **Step 3: Implementation.**
  - `fold.py::compute_pending_identity`: the clearing `elif` accepts BOTH types:

```python
        elif (
            ev.event_type
            in (EventType.CONTACT_LINK_SUSPECTED, EventType.IDENTITY_REFUTED)
            and pending is not None
            and ev.id > pending[0]
            and ev.payload.get("other_contact_id") == pending[1].other_contact_id
        ):
            pending = None
```

    (docstring: «…answered by a NEWER `CONTACT_LINK_SUSPECTED` or `IDENTITY_REFUTED` for
    the same pair»).
  - `advisor_context.py` `_EVENT_RENDERERS` entry:

```python
    EventType.IDENTITY_REFUTED: lambda ev, p: (
        f"identity answered: NOT the same person as contact "
        f"{p.get('other_contact_id', '?')}"
    ),
```

- [ ] **Step 4:** Run: `pytest tests/apps/potential/services/track_state/test_fold.py tests/apps/potential/services/test_advisor_context.py -q` → PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 7 — identity_refuted clears the pending card line + renders in HISTORY"`

**DoD:** refuted answer removes the ⚠️ line; HISTORY shows the answer. **Rollback:** revert.

### Task 8: `send_to_lab` resolves the passport itself (item 4)

**Files:**
- Modify: `apps/potential/common/constants.py` (add `PASSPORT_FRESH_DAYS`)
- Modify: `apps/potential/services/advisor_context.py` (import the constant)
- Modify: `apps/potential/mcp_producer_tools.py` (`_SEND_SCHEMA`, `_run_send_to_lab`)
- Modify: `apps/potential/mcp_producer_messages.py`
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (§On ✅)
- Test: `tests/apps/potential/test_mcp_producer_tools.py`

**Interfaces — produces:** `PASSPORT_FRESH_DAYS: Final[int] = 60` in
`apps/potential/common/constants.py` (advisor re-imports it; the module-level definition
in `advisor_context.py` is DELETED).

- [ ] **Step 1: Failing tests.** In `test_mcp_producer_tools.py`: remove `"passport_id"`
  from `_send_args`; adjust `mocks` fixture — send path now uses
  `passports.latest_for_contact` (already stubbed). New/changed tests:

```python
async def test_send_to_lab_resolves_latest_passport(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "sent" in out["content"][0]["text"]
    mocks.passports.latest_for_contact.assert_awaited_once_with(101)
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["passport_id"] == 44  # the RESOLVED row id


async def test_send_to_lab_refuses_without_passport(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.passports.latest_for_contact.return_value = None
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "no passport on file" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


async def test_send_to_lab_refuses_stale_passport(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    import dataclasses
    from datetime import timedelta

    from libs.core.timezone import now_tashkent

    row = _passport_row(dob=date(2000, 1, 2))
    stale = dataclasses.replace(row, created_at=now_tashkent() - timedelta(days=61))
    mocks.passports.latest_for_contact.return_value = stale
    out = await tools["send_to_lab"].run(_send_args(), _ctx(container))
    assert "older than 2 months" in out["content"][0]["text"]
    mocks.dispatcher.create_send.assert_not_awaited()


def test_send_schema_has_no_passport_id(tools: dict[str, Any]) -> None:
    schema = tools["send_to_lab"].input_schema
    assert "passport_id" not in schema["properties"]
    assert "passport_id" not in schema["required"]
```

  (`PassportRecord` is a slotted frozen dataclass — `dataclasses.replace` builds the
  stale copy.)
- [ ] **Step 2:** Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q -k "send_to_lab"`
  → FAIL (`SEND_BAD_ARGS` — args no longer carry `passport_id`; schema still lists it).
- [ ] **Step 3: Implementation.**
  - `constants.py`:

```python
# fix-3 §4.4: the producer rule's "fresh ≈ 2 months" window — CODE does the
# date math (models are unreliable at temporal arithmetic).
PASSPORT_FRESH_DAYS: Final[int] = 60
```

  - `advisor_context.py`: delete the local `PASSPORT_FRESH_DAYS = 60` block, add
    `from apps.potential.common.constants import PASSPORT_FRESH_DAYS`.
  - `_SEND_SCHEMA`: drop the `passport_id` property + its `required` entry.
  - `_run_send_to_lab`: drop `passport_id` from arg parsing; replace the
    `passports.get(passport_id)` + ownership block with:

```python
        # fix-3 §4.4: the tool resolves her LATEST passport itself — the model
        # never carries internal ids (fix #1 pattern; F-Z8a: a guessed id made
        # reuse-sends impossible).
        passports = await req.get(PassportRepository)
        row = await passports.latest_for_contact(contact_id)
        if row is None:
            return _refuse(
                ctx, "send_to_lab", contact_id, ProducerMsg.SEND_NO_PASSPORT
            )
        read_date = (
            row.created_at.astimezone(TASHKENT).date()
            if row.created_at is not None
            else None
        )
        if (
            read_date is not None
            and (business_today() - read_date).days > PASSPORT_FRESH_DAYS
        ):
            return _refuse(
                ctx,
                "send_to_lab",
                contact_id,
                ProducerMsg.send_passport_stale(read_date),
            )
```

    Imports: `TASHKENT` joins the existing `business_today` import from
    `libs.core.timezone`; `PASSPORT_FRESH_DAYS` from `apps.potential.common.constants`.
    Payload keeps `"passport_id": row.id`; `producer_tool_send_to_lab_completed` gains
    `passport_id=row.id`.
  - `mcp_producer_messages.py`:

```python
    SEND_NO_PASSPORT = "no passport on file — ask for a passport photo"

    @staticmethod
    def send_passport_stale(read_date: object) -> str:
        return (
            f"passport read on {read_date} is older than 2 months — "
            "ask for a fresh photo"
        )
```

  - `reschedule_send` untouched (payload `passport_id` + `passports.get` ownership
    re-check stay). `test_send_to_lab_refuses_foreign_passport` is deleted (the arg is
    gone; `latest_for_contact` is contact-scoped by construction — note this in the
    commit body).
- [ ] **Step 4:** Brain `8-producer.md` §On ✅ step 2 becomes:

```markdown
2. `send_to_lab` SECOND — it finds her saved passport itself (there is no id
   to pass); it refuses when the passport is missing or stale — relay that
   plainly (ask for a passport photo). `link_by_passport` stays FIRST so the
   just-read passport IS the latest row when the send resolves.
```

- [ ] **Step 5:** Run: `pytest tests/apps/potential/test_mcp_producer_tools.py tests/apps/potential/services/test_advisor_context.py tests/apps/potential/providers/test_normalizer_brain.py -q` → PASS.
- [ ] **Step 6:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 8 — send_to_lab resolves the latest passport itself (+60-day staleness belt)"`

**DoD:** reuse-send with a saved passport succeeds with no model-supplied id; missing /
61-day-old passport refuse with the exact texts; schema drift-lock green.
**Risk:** grill #1 (wrong passport after ignored link refusal) — accepted at Design;
the completed log's `passport_id` is the audit trail. **Rollback:** revert the five files.

### Task 9: `program_age_block` — the ONE rule (item 5A)

**Files:**
- Create: `apps/potential/services/program_age_block.py`
- Test: `tests/apps/potential/services/test_program_age_block.py` (new)

**Interfaces — produces (consumed by Tasks 10–15):**

```python
class AgeSource(StrEnum):
    PASSPORT = "passport"
    ANKETA = "anketa"

@dataclass(frozen=True, slots=True)
class ProgramAgeBlock:
    age: int | None
    source: AgeSource | None
    full_stop: bool
    soft_age_warning: bool
    donor_blocked: bool
    donor_blocked_by: Literal["age", "doctor"] | None
    dif_blocked_by_program: bool

def compute_program_age_block(
    *,
    dob: date | None,
    anketa_age: int | None,
    effective_program: str | None,
    donor_rejected: bool,
    today: date | None = None,
) -> ProgramAgeBlock: ...
```

- [ ] **Step 1: Failing tests** (`tests/apps/potential/services/test_program_age_block.py`):

```python
"""compute_program_age_block — the ONE age/program rule (fix-3 §4.5A)."""

from __future__ import annotations

from datetime import date

import pytest

from apps.potential.services.program_age_block import (
    AgeSource,
    compute_program_age_block,
)

TODAY = date(2026, 7, 8)


def _block(**over):
    args = {
        "dob": None,
        "anketa_age": None,
        "effective_program": None,
        "donor_rejected": False,
        "today": TODAY,
    }
    args.update(over)
    return compute_program_age_block(**args)


@pytest.mark.parametrize(
    ("dob", "full_stop"),
    [
        (date(1986, 7, 8), False),   # exactly 40 — allowed (inclusive max)
        (date(1985, 7, 8), True),    # 41
    ],
)
def test_passport_40_41_boundary(dob: date, full_stop: bool) -> None:
    b = _block(dob=dob)
    assert b.full_stop is full_stop
    assert b.soft_age_warning is False
    assert b.source is AgeSource.PASSPORT


@pytest.mark.parametrize(("age", "soft"), [(40, False), (41, True)])
def test_anketa_only_is_soft(age: int, soft: bool) -> None:
    b = _block(anketa_age=age)
    assert b.full_stop is False
    assert b.soft_age_warning is soft
    assert b.source is AgeSource.ANKETA


def test_passport_wins_over_anketa() -> None:
    b = _block(dob=date(1990, 1, 1), anketa_age=46)
    assert b.source is AgeSource.PASSPORT
    assert b.full_stop is False and b.soft_age_warning is False


@pytest.mark.parametrize(("age", "blocked"), [(31, False), (32, True)])
def test_donor_31_32_boundary(age: int, blocked: bool) -> None:
    b = _block(anketa_age=age)
    assert b.donor_blocked is blocked
    assert b.donor_blocked_by == ("age" if blocked else None)


def test_doctor_rejection_blocks_donor_at_any_age() -> None:
    b = _block(anketa_age=25, donor_rejected=True)
    assert b.donor_blocked is True and b.donor_blocked_by == "doctor"


def test_doctor_beats_age_as_the_cause() -> None:
    assert _block(anketa_age=34, donor_rejected=True).donor_blocked_by == "doctor"


def test_unknown_age_does_not_block_donor() -> None:
    b = _block()
    assert b.age is None and b.donor_blocked is False


@pytest.mark.parametrize(
    ("program", "blocked"),
    [("donor", True), ("surrogate_donor", True), ("surrogate", False), (None, False)],
)
def test_dif_blocked_by_program(program: str | None, blocked: bool) -> None:
    assert _block(effective_program=program).dif_blocked_by_program is blocked
```

- [ ] **Step 2:** Run: `pytest tests/apps/potential/services/test_program_age_block.py -q`
  → FAIL (`ModuleNotFoundError`) — new module, trivially red.
- [ ] **Step 3: Implementation** (`apps/potential/services/program_age_block.py`):

```python
"""compute_program_age_block — ONE home for every age/program block (fix-3 §4.5).

Owner architecture (разбор 07-08): one rule — many consumers. Card mode,
button styling, handler guards, the MCP tool gates and the advisor STATE all
derive from THIS pure function on every render/call; nobody paints buttons by
command. Flags only — each consumer keeps its own wording."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Literal

from apps.potential.common.constants import (
    DONOR_AGE_MAX_INCLUSIVE,
    SURROGATE_AGE_MAX_INCLUSIVE,
)
from libs.core.timezone import business_today
from libs.models.age import age_from_dob

# The effective programs whose DIF is not injected HERE (donor ДИФ is never
# injected; сурмама+донор gets it later in Kyiv) — fix-3 §4.5D.
_DIF_BLOCKED_PROGRAMS: frozenset[str] = frozenset({"donor", "surrogate_donor"})


class AgeSource(StrEnum):
    PASSPORT = "passport"
    ANKETA = "anketa"


@dataclass(frozen=True, slots=True)
class ProgramAgeBlock:
    age: int | None
    source: AgeSource | None  # which age we are looking at
    full_stop: bool  # PASSPORT age > 40 → hard stop (AGE_STOP)
    soft_age_warning: bool  # ANKETA-only age > 40 (no passport DOB)
    donor_blocked: bool  # donor programs closed
    donor_blocked_by: Literal["age", "doctor"] | None
    dif_blocked_by_program: bool  # effective program ∈ {donor, surrogate_donor}


def compute_program_age_block(
    *,
    dob: date | None,
    anketa_age: int | None,
    effective_program: str | None,
    donor_rejected: bool,
    today: date | None = None,
) -> ProgramAgeBlock:
    t = today if today is not None else business_today()
    age: int | None
    source: AgeSource | None
    if dob is not None:
        age, source = age_from_dob(dob, today=t), AgeSource.PASSPORT
    elif anketa_age is not None:
        age, source = anketa_age, AgeSource.ANKETA
    else:
        age, source = None, None
    over_max = age is not None and age > SURROGATE_AGE_MAX_INCLUSIVE
    donor_blocked_by: Literal["age", "doctor"] | None
    if donor_rejected:
        donor_blocked_by = "doctor"
    elif age is not None and age > DONOR_AGE_MAX_INCLUSIVE:
        donor_blocked_by = "age"
    else:
        donor_blocked_by = None
    return ProgramAgeBlock(
        age=age,
        source=source,
        full_stop=source is AgeSource.PASSPORT and over_max,
        soft_age_warning=source is AgeSource.ANKETA and over_max,
        donor_blocked=donor_blocked_by is not None,
        donor_blocked_by=donor_blocked_by,
        dif_blocked_by_program=effective_program in _DIF_BLOCKED_PROGRAMS,
    )
```

- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 9 — program_age_block: one pure rule for age/program blocks"`

**DoD:** full boundary matrix green; module has zero I/O. **Rollback:** delete both files.

### Task 10: Two-tier card mode + anketa warning line (item 5B)

**Files:**
- Modify: `apps/potential/services/track_state/card_mode.py`
- Modify: `apps/potential/services/track_state/fold.py`
- Modify: `apps/potential/services/card_service.py`
- Modify: `apps/potential/models/card_data.py`
- Modify: `apps/potential/features/potential_pipeline/render/main_card.py`
  (`build_main_card_text`)
- Modify: `apps/potential/features/potential_pipeline/templates/main_card.py`
- Test: `tests/apps/potential/services/track_state/test_card_mode.py`,
  `tests/apps/potential/features/potential_pipeline/test_templates_main_card.py`,
  `tests/apps/potential/features/potential_pipeline/test_main_card_render.py`

**Interfaces:**
- Consumes Task 9's `ProgramAgeBlock` / `compute_program_age_block`.
- Produces: `compute_card_mode(events, tracks, final, *, block: ProgramAgeBlock | None = None)`
  (the `age` kwarg is REMOVED); `fold_card_states(events, *, now, block=None)` (the `age`
  kwarg is REMOVED); `PotentialCardData.age_block: ProgramAgeBlock | None = None`;
  `MainCardTemplates.line_anketa_age_unconfirmed(age: int) -> str`.

- [ ] **Step 1: Failing tests.** In `test_card_mode.py` — repoint the three `age=` tests
  and add the two-tier pair (import the helper):

```python
from apps.potential.services.program_age_block import compute_program_age_block

def _blk(**over):
    args = {"dob": None, "anketa_age": None, "effective_program": None,
            "donor_rejected": False, "today": date(2026, 7, 8)}
    args.update(over)
    return compute_program_age_block(**args)

def test_passport_over_40_is_age_stop() -> None:
    blk = _blk(dob=date(1980, 1, 1))
    assert compute_card_mode([], EMPTY_TRACKS, None, block=blk) == CardMode.AGE_STOP

def test_anketa_only_over_40_is_normal() -> None:
    blk = _blk(anketa_age=46)
    assert compute_card_mode([], EMPTY_TRACKS, None, block=blk) == CardMode.NORMAL

def test_no_block_is_normal() -> None:
    assert compute_card_mode([], EMPTY_TRACKS, None, block=None) == CardMode.NORMAL

def test_rejected_beats_age_stop() -> None:
    events = [_ev(EventType.CONTACT_REJECTED)]  # reuse the file's factory
    blk = _blk(dob=date(1980, 1, 1))
    assert compute_card_mode(events, EMPTY_TRACKS, None, block=blk) == CardMode.REJECTED
```

  (Delete the old `age=42/None/40` tests — their semantics move to the block tests.)
  In `test_templates_main_card.py` add the UZ-branch test (the file's autouse `_lang`
  fixture resets the lang var — match its neighbours' style):

```python
def test_line_anketa_age_unconfirmed_bilingual() -> None:
    _lang_var.set("ru")
    assert "паспортом" in MainCardTemplates.line_anketa_age_unconfirmed(43)
    _lang_var.set("uz")
    assert "pasport" in MainCardTemplates.line_anketa_age_unconfirmed(43)
```

  In `test_main_card_render.py` (the file's `_mk_card` factory, line 42):

```python
def test_soft_age_warning_line_rendered() -> None:
    card = dataclasses.replace(_mk_card(), age_block=_blk(anketa_age=43))
    text = build_main_card_text(card)
    assert "подтвердите возраст паспортом" in text
```

  (`PotentialCardData` is a frozen dataclass — `dataclasses.replace` works; `_blk` is the
  small local helper from the `test_card_mode.py` snippet above, duplicated file-locally.)
- [ ] **Step 2:** Run the three files → FAIL (`block` kwarg unknown; template missing;
  no warning line). PROBE (already run at Plan): `compute_card_mode([], tracks, None,
  age=46)` returns AGE_STOP today — the anketa-only-NORMAL behaviour is genuinely new.
- [ ] **Step 3: Implementation.**
  - `card_mode.py`: signature `*, block: ProgramAgeBlock | None = None` (drop `age`);
    the AGE_STOP branch becomes `if block is not None and block.full_stop:`; import
    `ProgramAgeBlock` under `TYPE_CHECKING`; drop the now-unused
    `SURROGATE_AGE_MAX_INCLUSIVE` import; update the docstring (two-tier: passport-only).
  - `fold.py`: `fold_card_states(events, *, now, block: ProgramAgeBlock | None = None)`;
    pass `block=block` to `compute_card_mode`; docstring: «`block` (fix-3 §4.5B): supplied
    only by the card service — the list path has no DOB, so AGE_STOP stays card-only.»
  - `card_service.py`: compute the block before the fold:

```python
        events = events_task.result()
        block = compute_program_age_block(
            dob=contact.date_of_birth,
            anketa_age=contact.age,
            effective_program=compute_effective_program(
                contact.program_type, events
            ),
            donor_rejected=is_donor_rejected(events),
            today=now,
        )
        f = fold_card_states(events, now=now, block=block)
```

    Imports: `compute_program_age_block` from `apps.potential.services.program_age_block`;
    `compute_effective_program`, `is_donor_rejected` from
    `apps.potential.services.track_state.effective_program`; DROP the now-unused
    `display_age` import. Pass `age_block=block` into `PotentialCardData(...)`.
  - `card_data.py`: field `age_block: ProgramAgeBlock | None = None` (comment:
    `# fix-3 §4.5: the ONE age/program rule, computed per fetch — renders/handlers`
    `# derive colors + guards from it on EVERY render`).
  - `templates/main_card.py` (`MainCardTemplates`):

```python
    @staticmethod
    def line_anketa_age_unconfirmed(age: int) -> str:
        # fix-3 §4.5B: anketa-only >40 — the card stays alive, 🧪 open.
        return _t(
            ru=f"⚠️ По анкете ей {age} — подтвердите возраст паспортом",
            uz=f"⚠️ Anketa bo'yicha u {age} yoshda — yoshini pasport bilan "
            "tasdiqlang",
        )
```

  - `render/main_card.py::build_main_card_text`: between header and body:

```python
def build_main_card_text(card: PotentialCardData) -> str:
    program_type = compute_effective_program(card.contact, card.events)
    header = build_main_card_header(card, program_type=program_type)
    body = _build_card_body(card)
    blk = card.age_block
    if blk is not None and blk.soft_age_warning and blk.age is not None:
        warning = MainCardTemplates.line_anketa_age_unconfirmed(blk.age)
        return f"{header}\n{warning}\n\n{body}"
    return f"{header}\n\n{body}"
```

- [ ] **Step 4:** Run:
  `pytest tests/apps/potential/services/ tests/apps/potential/features/ tests/apps/potential/scenarios/ -q`
  → PASS (repoint any other test that called `fold_card_states(..., age=...)` /
  `compute_card_mode(..., age=...)` — BLAST-GREP found only `test_card_mode.py`; a fresh
  `grep -rn "age=" tests/ --include="*.py" | grep -E "card_mode|fold_card_states"` in this
  step confirms zero leftovers).
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 10 — two-tier AGE_STOP (passport-only) + anketa warning line"`

**DoD:** passport-46 card → AGE_STOP; anketa-46 card → NORMAL + ⚠️ line; list path
unchanged (block=None). **Risk:** behaviour change is the owner's explicit intent
(design D2 keeps the tool gates at current severity — no dispatch hole).
**Rollback:** revert the six files.

### Task 11: AGE_STOP keyboard pair + popup rewrite (item 5C)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/render/main_card.py`
  (`build_main_card_keyboard` AGE_STOP branch)
- Modify: `apps/potential/features/potential_pipeline/templates/main_card.py`
  (`popup_age_stop`)
- Test: `tests/apps/potential/features/potential_pipeline/render/test_main_card_archive_color.py`
  (new cases), `tests/apps/potential/features/potential_pipeline/test_templates_main_card.py`

- [ ] **Step 1: Failing tests** (in `test_main_card_archive_color.py` — reuse its
  `_card(...)` factory and `_find_button(kb, text)` helper, lines 50/76; build the card
  with `mode=CardMode.AGE_STOP`, no active tracks):

```python
def test_age_stop_return_red_archive_blue() -> None:
    # fix-3 §4.5C: AGE_STOP builds its OWN pair — return=danger ALWAYS,
    # archive=primary ALWAYS (regardless of active tracks).
    card = _card(mode=CardMode.AGE_STOP)
    kb = build_main_card_keyboard(card)
    assert _find_button(kb, MainCardTemplates.btn_return_to_queue()).style == "danger"
    archive_btn = _find_button(kb, MainCardTemplates.btn_archive())
    assert getattr(archive_btn, "style", None) in (None, "primary")


def test_popup_age_stop_texts() -> None:
    ru = MainCardTemplates.popup_age_stop(46)
    assert ru.startswith("🔴")
    assert "до 40" in ru
    _lang_var.set("uz")
    try:
        assert "40" in MainCardTemplates.popup_age_stop(46)
    finally:
        _lang_var.set("ru")
```

  (PROBE at Plan: today an AGE_STOP card with no active tracks renders BOTH buttons
  primary via `_archive_callback_buttons` — the first test is genuinely red.)
- [ ] **Step 2:** Run the two files with `-k "age_stop"` → FAIL.
- [ ] **Step 3: Implementation.**
  - `build_main_card_keyboard`: move the `return_btn, archive_btn = _archive_callback_buttons(card)`
    call BELOW the AGE_STOP branch; the AGE_STOP branch builds its own pair:

```python
    if mode == CardMode.AGE_STOP:
        # fix-3 §4.5C (owner spec): return=danger ALWAYS, archive=primary
        # ALWAYS — Архив is the one intended exit for a >40 girl.
        return_stop = styled_button(
            MainCardTemplates.btn_return_to_queue(),
            PotCard(action=CardAction.RETURN_TO_QUEUE).pack(),
            style="danger",
        )
        archive_stop = _btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE)
        rows_stop: list[list[InlineKeyboardButton]] = [
            ...  # unchanged red track rows
            _row(return_stop, archive_stop),
            ...  # unchanged back/transfer row
        ]
```

  - `popup_age_stop`:

```python
    @staticmethod
    def popup_age_stop(age: int) -> str:
        # fix-3 §4.5C (owner text, 🔴 first). Stays a toast (middleware.md §5).
        return _t(
            ru=(
                f"🔴 По паспорту ей {age} — программы доступны до 40. "
                "Проверьте данные через ✏️ или отправьте в архив."
            ),
            uz=(
                f"🔴 Pasport bo'yicha u {age} yoshda — dasturlar 40 "
                "yoshgacha. Ma'lumotlarni ✏️ orqali tekshiring yoki "
                "arxivga yuboring."
            ),
        )
```

- [ ] **Step 4:** Run:
  `pytest tests/apps/potential/features/potential_pipeline/ -q` → PASS (fix any test
  pinning the OLD popup text — `grep -rn "программы недоступны" tests/` and repoint).
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 11 — AGE_STOP keyboard pair + rewritten 🔴 popup"`

**DoD:** AGE_STOP: В обзвон red, В архив blue; popup = owner text in both languages.
**Rollback:** revert both files.

### Task 12: 💉 ДИФ red BY PROGRAM + dispatch guard (item 5D)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/render/main_card.py` (`style_dif`)
- Modify: `apps/potential/features/potential_pipeline/handlers/card.py` (DIF branch)
- Modify: `apps/potential/features/potential_pipeline/templates/main_card.py` (2 popups)
- Test: `tests/apps/potential/features/potential_pipeline/render/test_main_card_dif_program.py`
  (new), `tests/apps/potential/features/potential_pipeline/test_templates_main_card.py`,
  `tests/apps/potential/features/potential_pipeline/handlers/test_dif_program_guard.py` (new)

**Interfaces — produces:** `dif_program_popup(card: PotentialCardData) -> str | None`
(module-level helper in `handlers/card.py`, directly testable per handlers.md §28).

- [ ] **Step 1: Failing tests.** Both new files copy the `_contact()` + `_card(...)`
  factory pattern from
  `tests/apps/potential/features/potential_pipeline/render/test_main_card_archive_color.py`
  (lines 39–75) — a file-local
  `_card(*, age_block=None, dif_phase=None, program_type=None)` building
  `PotentialCardData` with `contact.program_type` set and
  `track_d=DifTrackState(dif_phase=dif_phase)`; `_blk(**over)` wraps
  `compute_program_age_block` as in Task 10. (`test_main_card_dif_program.py`):

```python
def test_dif_red_for_donor_program() -> None:
    card = _card(age_block=_blk(effective_program="donor"), program_type="donor")
    kb = build_main_card_keyboard(card)
    assert _find_button(kb, MainCardTemplates.btn_dif()).style == "danger"


def test_active_dif_keeps_success() -> None:
    card = _card(
        age_block=_blk(effective_program="donor"),
        program_type="donor",
        dif_phase="rescheduled",
    )
    kb = build_main_card_keyboard(card)
    assert _find_button(kb, MainCardTemplates.btn_dif()).style == "success"
```

  (`test_dif_program_guard.py`):

```python
from apps.potential.features.potential_pipeline.handlers.card import (
    dif_program_popup,
)


def test_donor_program_pops() -> None:
    card = _card(age_block=_blk(effective_program="donor"), program_type="donor")
    assert "Донорам ДИФ не колют" in dif_program_popup(card)


def test_surrogate_donor_pops_kyiv() -> None:
    card = _card(
        age_block=_blk(effective_program="surrogate_donor"),
        program_type="surrogate_donor",
    )
    assert "Киеве" in dif_program_popup(card)


def test_active_dif_stays_reachable() -> None:
    card = _card(
        age_block=_blk(effective_program="donor"),
        program_type="donor",
        dif_phase="rescheduled",
    )
    assert dif_program_popup(card) is None


def test_no_block_no_popup() -> None:
    assert dif_program_popup(_card()) is None
```

  In `test_templates_main_card.py` (UZ-branch duty, templates.md §11):

```python
def test_popup_dif_blocked_bilingual() -> None:
    _lang_var.set("ru")
    assert "ДИФ" in MainCardTemplates.popup_dif_blocked_donor()
    assert "Киеве" in MainCardTemplates.popup_dif_blocked_surrogate_donor()
    _lang_var.set("uz")
    assert "DIF" in MainCardTemplates.popup_dif_blocked_donor()
    assert "Kiyev" in MainCardTemplates.popup_dif_blocked_surrogate_donor()
```

- [ ] **Step 2:** Run → FAIL (no helper; DIF button not red). (Check is NEW — today the
  dispatcher and render ignore the program entirely: verified in Task-file reads,
  `_action_btn_style` has no program input.)
- [ ] **Step 3: Implementation.**
  - Templates:

```python
    @staticmethod
    def popup_dif_blocked_donor() -> str:
        return _t(
            ru="⚠️ Донорам ДИФ не колют — программа «донор»",
            uz="⚠️ Donorlarga DIF qilinmaydi — dastur «donor»",
        )

    @staticmethod
    def popup_dif_blocked_surrogate_donor() -> str:
        return _t(
            ru="⚠️ ДИФ при «сурмама и донор» колют позже в Киеве — здесь не назначаем",
            uz="⚠️ «Surma'ma + donor» dasturida DIF keyinroq Kiyevda qilinadi — "
            "bu yerda belgilamaymiz",
        )
```

  - `render/main_card.py`:

```python
    dif_active = card.track_d.dif_phase == "rescheduled"
    style_dif = _action_btn_style(card, is_active=dif_active)
    if (
        card.age_block is not None
        and card.age_block.dif_blocked_by_program
        and not dif_active
    ):
        # fix-3 §4.5D: red BY PROGRAM; an in-flight DIF keeps its success so
        # the manager can still manage it (mirrors the dispatch-guard
        # exemption).
        style_dif = "danger"
```

  - `handlers/card.py` — module-level helper + guard in the DIF branch:

```python
def dif_program_popup(card: PotentialCardData) -> str | None:
    """fix-3 §4.5D: guard ONLY the schedule-a-NEW-DIF path — an already-active
    DIF sub-card stays reachable (cancel/complete of a DIF scheduled before a
    program switch must remain possible)."""
    if card.age_block is None or not card.age_block.dif_blocked_by_program:
        return None
    if card.track_d.dif_phase == "rescheduled":
        return None
    program = compute_effective_program(card.contact.program_type, card.events)
    if program == "donor":
        return MainCardTemplates.popup_dif_blocked_donor()
    return MainCardTemplates.popup_dif_blocked_surrogate_donor()
```

    (import `compute_effective_program` from
    `apps.potential.services.track_state.effective_program`). In
    `handle_pot_card_action`, at the top of `if action == CardAction.DIF:`:

```python
        if action == CardAction.DIF:
            popup = dif_program_popup(card)
            if popup is not None:
                logger.info(
                    "dif_blocked_by_program",
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                )
                callback_answer.text = popup
                return
            ...  # existing handle_dif_entry dispatch
```

- [ ] **Step 4:** Run:
  `pytest tests/apps/potential/features/potential_pipeline/ -q` → PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 12 — DIF red by program + ⚠️ dispatch guard (new check)"`

**DoD:** donor-program card shows 💉 red; click explains per program; active DIF
unaffected; `dif_blocked_by_program` event logged. **Rollback:** revert three files.

### Task 13: 🥼🥼 donor threshold — rewire onto the block (item 5E)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py`
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`
- Modify: `apps/potential/features/potential_pipeline/templates/analysis_templates.py`
  (`ProgramChoiceTemplates.popup_donor_rejected_2nd`, new)
- Test: `tests/apps/potential/features/potential_pipeline/render/test_track_b_submenu_colors.py`
  + the submenu handler test dir

- [ ] **Step 1: Failing tests.** `test_track_b_submenu_colors.py` tests
  `_doctor_2nd_btn_style` DIRECTLY (lines 55–63) — its parametrized age cases
  (`age: int | None`) repoint to the new `(kind, block)` signature via the Task-10 `_blk`
  helper, plus the new doctor cause:

```python
def test_doctor_2nd_red_when_donor_rejected() -> None:
    # the style previously missed the doctor-rejection cause (age-only)
    blk = _blk(anketa_age=25, donor_rejected=True)
    assert _doctor_2nd_btn_style(TrackBStageKind.EMPTY, blk) == "danger"


def test_doctor_2nd_blue_when_no_block() -> None:
    assert _doctor_2nd_btn_style(TrackBStageKind.EMPTY, None) == "primary"


def test_popup_donor_rejected_2nd_bilingual() -> None:
    _lang_var.set("ru")
    assert "Врач запретил" in ProgramChoiceTemplates.popup_donor_rejected_2nd()
    _lang_var.set("uz")
    assert "Shifokor" in ProgramChoiceTemplates.popup_donor_rejected_2nd()
```

- [ ] **Step 2:** Run → FAIL (style reads only age today — `_doctor_2nd_btn_style(kind,
  contact_age)`; template missing).
- [ ] **Step 3: Implementation.**
  - `sub_track_b_menu.py`: `_doctor_2nd_btn_style(kind, block)`:

```python
def _doctor_2nd_btn_style(
    kind: TrackBStageKind, block: ProgramAgeBlock | None
) -> ButtonStyle:
    if block is not None and block.donor_blocked:
        return "danger"
    return _stage_btn_style(kind)
```

    Call site: `_doctor_2nd_btn_style(card.doctor_2nd.kind, card.age_block)`; drop the
    `DONOR_AGE_MAX_INCLUSIVE` + `display_age` imports if now unused.
  - `analysis_templates.py`:

```python
    @staticmethod
    def popup_donor_rejected_2nd() -> str:
        # fix-3 §4.5E/F refusal voice: the 2nd doctor's rejection is final.
        return _t(
            ru="⚠️ Врач запретил — донорство закрыто",
            uz="⚠️ Shifokor taqiqladi — donorlik yopiq",
        )
```

  - `submenu_handler.py::on_doctor_2nd_stage`: replace the `shown_age` guard with:

```python
        block = card.age_block
        if block is not None and block.donor_blocked:
            from apps.potential.features.potential_pipeline.templates.analysis_templates import (  # noqa: E501
                ProgramChoiceTemplates,
            )

            callback_answer.text = (
                ProgramChoiceTemplates.popup_donor_age_limit()
                if block.donor_blocked_by == "age"
                else ProgramChoiceTemplates.popup_donor_rejected_2nd()
            )
            logger.info(
                "doctor_2nd_donor_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
                age=block.age,
                blocked_by=block.donor_blocked_by,
            )
            return
```

    (Event renamed `doctor_2nd_donor_age_blocked` → `doctor_2nd_donor_blocked` with a
    `blocked_by` field — registry sync in Task 17. `display_age` import drops if unused.)
- [ ] **Step 4:** Run: `pytest tests/apps/potential/features/potential_pipeline/ -q` → PASS
  (repoint any existing test pinning `doctor_2nd_donor_age_blocked` or the old style
  signature — `grep -rn "doctor_2nd_donor_age_blocked\|_doctor_2nd_btn_style" tests/`).
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 13 — 🥼🥼 gate rides program_age_block (adds the doctor-rejected cause)"`

**DoD:** 31/32 behaviour identical; doctor-rejected girl now shows red + honest popup.
**Rollback:** revert three files.

### Task 14: MCP gates as consumers + extensible switch tool + PROGRAM_SWITCHED (item 5F)

**Files:**
- Modify: `apps/potential/models/enums.py` (EventType.PROGRAM_SWITCHED)
- Modify: `apps/potential/mcp_producer_tools.py` (`_age_blocked`, `_donor_age_blocked`,
  `_program_gate`, `_PROGRAM_SCHEMA`, `_run_set_switch_program`, `_run_send_to_lab`
  review[10] branch)
- Modify: `apps/potential/mcp_producer_messages.py`
- Modify: `apps/potential/services/advisor_context.py` (PROGRAM_SWITCHED renderer)
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (switch reason)
- Test: `tests/apps/potential/test_mcp_producer_tools.py`,
  `tests/apps/potential/services/test_advisor_context.py`

**Interfaces — produces:** `EventType.PROGRAM_SWITCHED = "program_switched"` payload
`{program, prev_program, decided_by, full_ru, full_uz}`.

- [ ] **Step 1: Failing tests:**

```python
async def test_switch_writes_program_switched_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card
    await tools["set_switch_program"].run(
        {"program": "surrogate_donor", "full_ru": "решила", "full_uz": "qaror"},
        _ctx(container),
    )
    kwargs = mocks.events.append.await_args.kwargs
    assert kwargs["event_type"] == EventType.PROGRAM_SWITCHED
    assert kwargs["payload"] == {
        "program": "surrogate_donor",
        "prev_program": "surrogate",
        "decided_by": "manager",
        "full_ru": "решила",
        "full_uz": "qaror",
    }


async def test_switch_change_requires_reason(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card
    out = await tools["set_switch_program"].run(
        {"program": "surrogate_donor"}, _ctx(container)
    )
    assert out.get("is_error") is True
    mocks.setter.set_program_type.assert_not_awaited()


async def test_first_set_needs_no_reason_and_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    await tools["set_switch_program"].run({"program": "surrogate"}, _ctx(container))
    payload = mocks.events.append.await_args.kwargs["payload"]
    assert payload["prev_program"] is None


async def test_noop_switch_writes_no_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    mocks.setter.set_program_type.return_value = False  # column already matched
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = "surrogate"
    mocks.fetcher.fetch_card.return_value = card
    await tools["set_switch_program"].run({"program": "surrogate"}, _ctx(container))
    mocks.events.append.assert_not_awaited()


async def test_send_to_lab_implicit_switch_writes_event(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    card = _card(kind=TrackBStageKind.EMPTY)
    card.contact.program_type = None
    mocks.fetcher.fetch_card.return_value = card
    await tools["send_to_lab"].run(_send_args(), _ctx(container))
    switched = [
        c
        for c in mocks.events.append.await_args_list
        if c.kwargs["event_type"] == EventType.PROGRAM_SWITCHED
    ]
    assert len(switched) == 1
    assert switched[0].kwargs["payload"]["decided_by"] == "manager"


async def test_switch_invalid_decided_by_refuses(
    tools: dict[str, Any], container: AsyncContainer, mocks: _Mocks
) -> None:
    out = await tools["set_switch_program"].run(
        {"program": "surrogate", "decided_by": "alien"}, _ctx(container)
    )
    assert out.get("is_error") is True
```

  Plus regression PINS: run the existing age/donor refusal tests UNCHANGED — they are the
  proof the wrappers keep today's texts/severity (`test_send_to_lab_donor_age_over_limit_refused`,
  `test_send_to_lab_donor_age_unverifiable_refused`, `test_send_to_lab_donor_rejected_gate`,
  `test_set_switch_program_donor_anketa_age_boundary`, `test_send_to_lab_refuses_over_40_any_program`,
  `test_send_to_lab_anketa_age_over_40_refuses`, `test_reschedule_refuses_over_40`,
  `test_send_to_lab_donor_age_boundary_by_dob`).
- [ ] **Step 2:** Run `-k "switch or program_switched"` → FAIL (no event append; reason not
  required; `decided_by` unknown).
- [ ] **Step 3: Implementation.**
  - `enums.py`: `PROGRAM_SWITCHED = "program_switched"` (comment
    `# fix-3 §4.5F (5a): who switched the program and why — history, not fold input;`
    `# the program COLUMN stays authoritative`).
  - Gate wrappers (same signatures, bodies over the one rule):

```python
def _age_blocked(dob: date | None, contact_age: int | None) -> str | None:
    """D2: tool severity UNCHANGED — passport-first-else-anketa > 40 refuses
    (the card's two-tier softening is render-only)."""
    b = compute_program_age_block(
        dob=dob, anketa_age=contact_age, effective_program=None,
        donor_rejected=False,
    )
    if b.full_stop or b.soft_age_warning:
        return ProducerMsg.surrogate_age_blocked(b.age)
    return None


def _donor_age_blocked(dob: date | None, contact_age: int | None) -> str | None:
    b = compute_program_age_block(
        dob=dob, anketa_age=contact_age, effective_program=None,
        donor_rejected=False,
    )
    if b.age is None:
        return ProducerMsg.DONOR_AGE_UNVERIFIABLE
    if b.donor_blocked_by == "age":
        return ProducerMsg.donor_age_exceeds(b.age, DONOR_AGE_MAX_INCLUSIVE)
    return None
```

    (`_program_gate` body/order unchanged — it already composes these two +
    `_donor_rejected_blocked`; import `compute_program_age_block`.)
  - `_PROGRAM_SCHEMA`: add
    `"decided_by": {"enum": ["manager", "doctor"], "description": "who decided; omit = manager (the doctor brain of Конвейер-2 sends doctor)"}`;
    `full_ru`/`full_uz` descriptions become "the switch REASON — required when the program
    actually changes".
  - `_run_set_switch_program`: after program validation:

```python
    decided_by = str(args.get("decided_by") or "manager")
    if decided_by not in ("manager", "doctor"):
        return _error(ProducerMsg.DECIDED_BY_INVALID)
    full_ru = str(args.get("full_ru", "") or "")
    full_uz = str(args.get("full_uz", "") or "")
```

    Inside the container block, after the gate passes:

```python
        prev_program = card.contact.program_type
        if (
            prev_program is not None
            and prev_program != program
            and (not full_ru.strip() or not full_uz.strip())
        ):
            # §D-4.6 discipline: a program CHANGE is always reasoned, both
            # languages; the first set needs none.
            return _error(ProducerMsg.SWITCH_REASON_REQUIRED)
        setter = await req.get(ProgramTypeSetter)
        updated = await setter.set_program_type(
            contact_id=contact_id, telegram_id=ctx.telegram_id,
            program_type=program,
        )
        if updated:
            events = await req.get(EventWriter)
            await events.append(
                contact_id=contact_id,
                event_type=EventType.PROGRAM_SWITCHED,
                payload={
                    "program": program,
                    "prev_program": prev_program,
                    "decided_by": decided_by,
                    "full_ru": full_ru,
                    "full_uz": full_uz,
                },
                created_by=ctx.telegram_id,
            )
```

    `producer_tool_set_switch_program_completed` gains
    `decided_by=decided_by, prev_program=prev_program, updated=updated`.
  - `_run_send_to_lab` review[10] branch:

```python
        if card.contact.program_type != program:
            setter = await req.get(ProgramTypeSetter)
            updated = await setter.set_program_type(
                contact_id=contact_id, telegram_id=ctx.telegram_id,
                program_type=program,
            )
            if updated:
                try:
                    await events.append(
                        contact_id=contact_id,
                        event_type=EventType.PROGRAM_SWITCHED,
                        payload={
                            "program": program,
                            "prev_program": card.contact.program_type,
                            "decided_by": "manager",
                            "full_ru": str(args.get("full_ru", "") or ""),
                            "full_uz": str(args.get("full_uz", "") or ""),
                        },
                        created_by=ctx.telegram_id,
                    )
                except Exception:
                    # The send row + SENT_TO_LAB are committed — a history
                    # event must not invite a duplicating retry (review [5]).
                    logger.exception(
                        "producer_tool_program_switched_write_failed",
                        manager_id=ctx.telegram_id,
                        contact_id=contact_id,
                        send_id=send_id,
                    )
```

    (`events` is already resolved above in this scope — reuse it.)
  - `mcp_producer_messages.py`:

```python
    SWITCH_REASON_REQUIRED = (
        "error: a program CHANGE needs the reason in both languages "
        "(full_ru + full_uz)"
    )
    DECIDED_BY_INVALID = 'error: decided_by must be "manager" or "doctor"'
```

  - `advisor_context.py` renderer:

```python
    EventType.PROGRAM_SWITCHED: lambda ev, p: (
        f"program switched: {p.get('prev_program') or 'not set'} → "
        f"{p.get('program', '?')} (decided by {p.get('decided_by', 'manager')})"
        f"{_q(p)}"
    ),
```

  - Brain `8-producer.md` §The target set, item 1 — append: «Switching an ALREADY-set
    program needs the manager's reason — pass it as `full_ru`/`full_uz`; the tool refuses
    a change without it. Ask WHY when she switches, plainly.»
  - `apply_donor_ok_program` NOT touched.
- [ ] **Step 4:** Run: `pytest tests/apps/potential/test_mcp_producer_tools.py tests/apps/potential/services/test_advisor_context.py tests/apps/potential/providers/test_normalizer_brain.py -q` → PASS
  (all regression pins untouched and green).
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 14 — MCP gates ride program_age_block; set_switch_program + program_switched event"`

**DoD:** identical refusal texts (pins green); switch writes the reasoned event; noop
writes none; implicit send-switch audited. **Rollback:** revert the six files.

### Task 15: Advisor STATE block line + brain early-refusal rule (item 5G)

**Files:**
- Modify: `apps/potential/services/advisor_context.py` (`_render_current_state`)
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`
  (new §Program & age blocks)
- Test: `tests/apps/potential/services/test_advisor_context.py`

- [ ] **Step 1: Failing tests** (adapt to the file's builder fixture; contact with
  `date_of_birth`/`age`/`program_type` as each case needs):

```python
async def test_state_carries_donor_age_block(...) -> None:
    # contact: anketa age 34, no dob, program surrogate
    assert "age/program blocks: donor programs closed (age 34 > 31)" in out

async def test_state_carries_full_stop(...) -> None:
    # contact: passport dob → age 46
    assert "all programs closed (passport age 46 > 40)" in out

async def test_state_carries_soft_warning_and_dif(...) -> None:
    # anketa 43, program donor
    assert "anketa age 43 unconfirmed — needs a passport" in out
    assert "DIF: blocked by program (donor)" in out

async def test_state_block_line_absent_when_clean(...) -> None:
    assert "age/program blocks" not in out
```

- [ ] **Step 2:** Run `-k "block"` → FAIL (no such line today).
- [ ] **Step 3: Implementation** — `advisor_context.py`; the builder already fetches the
  card (which carries `age_block` since Task 10):

```python
def _blocks_part(card: PotentialCardData) -> str | None:
    """fix-3 §4.5G: the computed blocks, MANAGER scope only — the brain
    refuses blocked asks BEFORE any confirm from this line."""
    b = card.age_block
    if b is None:
        return None
    parts: list[str] = []
    if b.full_stop:
        parts.append(f"all programs closed (passport age {b.age} > 40)")
    elif b.soft_age_warning:
        parts.append(f"anketa age {b.age} unconfirmed — needs a passport")
    if b.donor_blocked:
        cause = (
            f"age {b.age} > 31"
            if b.donor_blocked_by == "age"
            else "2nd doctor rejected"
        )
        parts.append(f"donor programs closed ({cause})")
    if b.dif_blocked_by_program:
        program = compute_effective_program(
            card.contact.program_type, card.events
        )
        parts.append(f"DIF: blocked by program ({program})")
    if not parts:
        return None
    return "age/program blocks: " + "; ".join(parts)
```

  (import `compute_effective_program` from
  `apps.potential.services.track_state.effective_program`.) In
  `_render_current_state`, after the passport part:

```python
    blocks = _blocks_part(card)
    if blocks:
        parts.append(blocks)
```

  Brain — new section after §Donor programs:

```markdown
## Program & age blocks — refuse EARLY
STATE carries the computed blocks (`age/program blocks: …`). When the manager
asks for something a block forbids — send as donor, switch to donor, a DIF
promise — refuse IN WORDS IMMEDIATELY, before any confirm screen, and say the
unblock path (paint the same fact the card paints: confirm the age with a
passport, donor closed by age/doctor, DIF by program). When the donor block
says the 2nd doctor rejected her, relay «врач запретил — донорство закрыто».
The tools enforce the same rule on ✅ — never rely on that instead of
answering early.
```

- [ ] **Step 4:** Run: `pytest tests/apps/potential/services/test_advisor_context.py tests/apps/potential/providers/test_normalizer_brain.py -q` → PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 15 — advisor STATE carries the block line; brain refuses before the confirm"`

**DoD:** the four STATE cases render; the brain rule instructs layer-2 early refusal
(closes Z8.2). **Rollback:** revert both files.

### Task 16: Deliver into a dead topic → rebuild + redeliver (item 6)

**Files:**
- Modify: `libs/topics/topic_service.py` (export `is_thread_gone`)
- Modify: `apps/lab/services/board_service.py` (`deliver_message`)
- Test: `tests/apps/lab/services/test_deliver.py`, `tests/libs/topics/test_topic_service.py`

**Interfaces — produces:** `libs.topics.topic_service.is_thread_gone(exc: TelegramAPIError) -> bool`
(public; the private `_is_thread_gone` name is REPLACED — both internal call sites
updated).

- [ ] **Step 1: Failing tests** (`test_deliver.py`; harness `_service` exists):

```python
def _thread_gone() -> TelegramBadRequest:
    return TelegramBadRequest(
        method=SendMessage(chat_id=1, text="x"),
        message="Bad Request: message thread not found",
    )


async def test_deliver_thread_gone_rebuilds_and_redelivers() -> None:
    topics = AsyncMock(spec=TopicService)
    svc, bot = _service(registry=_cfg(), topics=topics)
    bot.send_message.side_effect = [_thread_gone(), MagicMock(message_id=905)]
    repo = svc._repo  # AsyncMock from the harness
    with patch.object(
        BoardService, "open_topic", AsyncMock(side_effect=[16, 77])
    ) as opener:
        msg_id = await svc.deliver_message(
            lab_id=LAB_ID, send_id=5, text_uz="Savol?", files=[]
        )
    assert msg_id == 905
    repo.mark_topic_swept.assert_awaited_once_with(5)
    topics.forget_thread.assert_awaited_once_with(
        group_id=GROUP_ID, key="send:5"
    )
    assert opener.await_count == 2  # original + rebuild
    assert bot.send_message.await_args.kwargs["message_thread_id"] == 77


async def test_deliver_double_thread_gone_raises() -> None:
    svc, bot = _service(registry=_cfg())
    bot.send_message.side_effect = [_thread_gone(), _thread_gone()]
    with (
        patch.object(BoardService, "open_topic", AsyncMock(side_effect=[16, 77])),
        pytest.raises(TelegramBadRequest),
    ):
        await svc.deliver_message(
            lab_id=LAB_ID, send_id=5, text_uz="Savol?", files=[]
        )


async def test_deliver_general_thread_gone_propagates() -> None:
    # thread 1 (General) cannot be deleted — no rebuild path for send_id=None.
    svc, bot = _service(registry=_cfg())
    bot.send_message.side_effect = _thread_gone()
    with pytest.raises(TelegramBadRequest):
        await svc.deliver_message(
            lab_id=LAB_ID, send_id=None, text_uz="Umumiy", files=[]
        )
```

  (PROBE at Plan, live python: today `deliver_message` has no catch — a raised
  thread-gone propagates and `mark_topic_swept` is never awaited → test 1 genuinely red.)
  In `test_topic_service.py`: rename-usage test —

```python
def test_is_thread_gone_is_public() -> None:
    from libs.topics.topic_service import is_thread_gone
    assert is_thread_gone(_thread_gone()) is True
```

- [ ] **Step 2:** Run: `pytest tests/apps/lab/services/test_deliver.py tests/libs/topics/test_topic_service.py -q`
  → FAIL (ImportError on `is_thread_gone`; first send raises out of `deliver_message`).
- [ ] **Step 3: Implementation.**
  - `topic_service.py`: rename `_is_thread_gone` → `is_thread_gone` (docstring: shared
    thread-gone matcher — TopicService internals + the lab deliver rebuild path); update
    the two internal call sites (`delete_topic`, line ~242).
  - `board_service.py::deliver_message`: extract the posting loop and wrap:

```python
    async def deliver_message(
        self, *, lab_id, send_id, text_uz, files,
    ) -> int:
        logger.info("lab_deliver_started", lab_id=lab_id, send_id=send_id)
        cfg = self._registry[lab_id]
        if send_id is None:
            # item 15: girl-less questions land in the General thread (1) —
            # it cannot be deleted, so no rebuild path here.
            msg_id = await self._post(cfg, GENERAL_THREAD_ID, text_uz, files)
            logger.info(...)
            return msg_id
        thread_id = await self.open_topic(send_id, operator_id=0)
        try:
            msg_id = await self._post(cfg, thread_id, text_uz, files)
        except TelegramBadRequest as exc:
            if not is_thread_gone(exc):
                raise
            # fix-3 §4.6 (F-Z4a): the 12h sweep / a hand-delete left a stale
            # thread id — align DB truth, drop the Redis cache, rebuild 1:1
            # via the existing `prior` branch, redeliver ONCE. A second
            # thread-gone propagates to the mcp_tool_crashed choke point.
            logger.warning(
                "lab_deliver_thread_gone",
                lab_id=lab_id, send_id=send_id, thread_id=thread_id,
            )
            await self._repo.mark_topic_swept(send_id)
            await self._topics.forget_thread(
                group_id=cfg.group_id, key=f"send:{send_id}"
            )
            thread_id = await self.open_topic(send_id, operator_id=0)
            msg_id = await self._post(cfg, thread_id, text_uz, files)
        logger.info(
            "lab_deliver_completed",
            lab_id=lab_id, send_id=send_id, message_id=msg_id,
        )
        return msg_id

    async def _post(
        self, cfg: LabConfig, thread_id: int, text_uz: str,
        files: list[tuple[str, str]],
    ) -> int:
        for file_id, kind in files:
            if kind == "photo":
                await self._sender.send_photo(
                    cfg.group_id, file_id, message_thread_id=thread_id
                )
            else:
                await self._sender.send_document(
                    cfg.group_id, file_id, message_thread_id=thread_id
                )
        msg = await self._sender.send_message(
            cfg.group_id, message_thread_id=thread_id,
            text=text_uz, parse_mode=None,
        )
        return int(msg.message_id)
```

    Imports: `from aiogram.exceptions import TelegramBadRequest`;
    `is_thread_gone` joins the existing `libs.topics.topic_service` import.
- [ ] **Step 4:** Run: `pytest tests/apps/lab/ tests/libs/topics/ -q` → PASS.
- [ ] **Step 5:** Commit: `git commit -m "feat(conveyor-1-fix-3): Task 16 — deliver into a dead topic rebuilds it and redelivers once"`

**DoD:** thread-gone → swept + cache-forgotten + rebuilt + redelivered + one WARNING;
double-gone raises; General path untouched. **Risk:** grill #6 — bounded at one rebuild.
**Rollback:** revert both files.

### Task 17: Knowledge sync — system specs, registries, manager skill

**Files (modify):**
- `docs/system/apps/potential/producer-dialog.md` — `search_identity` (no `phone`, code
  supplies phones, `pending` flag on candidates), `record_identity_answer` (replaces
  `record_identity_pending`; NOT confirm-gated), `send_to_lab` (no `passport_id`;
  resolves latest; no-passport/stale refusals), `set_switch_program`
  (`decided_by` + reason-on-change + `program_switched`).
- `docs/system/apps/potential/events-catalog.md` — rows for `identity_refuted`
  (payload `{other_contact_id, matched_on}`; suppression key; clears the pending line) and
  `program_switched` (payload `{program, prev_program, decided_by, full_ru, full_uz}`;
  history-only, column stays authoritative); `identity_check_pending` row: resolution now
  also by `identity_refuted`.
- `docs/system/apps/potential/logging-events.md` — `identity_search_completed` `phone` →
  `phones`; `producer_tool_record_identity_pending_*` → `producer_tool_record_identity_answer_*`
  (+`answer`); `producer_tool_send_to_lab_completed` +`passport_id`;
  `producer_tool_set_switch_program_completed` +`decided_by`/`prev_program`/`updated`;
  `dif_blocked_by_program` (new); `doctor_2nd_donor_age_blocked` → `doctor_2nd_donor_blocked`
  (+`blocked_by`); `producer_tool_program_switched_write_failed` (new, ERROR).
- `docs/system/apps/lab/logging-events.md` — `lab_deliver_thread_gone` (WARNING; rebuild
  path).
- `docs/system/apps/potential/card-modes.md` — AGE_STOP two-tier (passport-only), anketa
  warning line, AGE_STOP keyboard pair (return red / archive blue), new popup text.
- `docs/system/apps/potential/main-card.md` — ⚠️ anketa line, 💉 red-by-program +
  per-program popups.
- `docs/system/apps/potential/track-b.md` — 🥼🥼 style/popup now from `program_age_block`
  (adds the doctor-rejected cause).
- `docs/system/apps/potential/lab-receive.md` — `record_identity_pending` mention →
  `record_identity_answer`; pending cleared by refuted.
- Manager skill: `ai/surfaces/qa-assistant/potential/skills/` — locate with
  `grep -rln "недоступны\|AGE_STOP\|ДИФ" ai/surfaces/qa-assistant/potential/skills/` and
  sync ONLY behaviour the manager sees (new 🔴/⚠️ popup texts verbatim from the templates,
  the anketa warning line, DIF-by-program block, passport auto-reuse on send). Follow
  `dev-manager-skill`.

- [ ] **Step 1:** Apply every sync above (each doc quotes the SHIPPED code/templates —
  copy strings from the committed files, not from this plan).
- [ ] **Step 2:** `grep -rn "record_identity_pending" docs/ ai/ --include="*.md"` → only
  the design/plan files under `docs/development/` may still match (they are ephemeral);
  zero matches in `docs/system/` + `ai/`.
- [ ] **Step 3:** Commit: `git commit -m "docs(conveyor-1-fix-3): Task 17 — specs + registries + manager skill synced to shipped behaviour"`

**DoD:** registries list every new/renamed event; no stale tool names in living docs.
**Rollback:** revert the docs commit.

### Task 18: Final gate

- [ ] **Step 1:** Full suite: `pytest tests/` → ALL PASS (cross-cutting: enums + fold +
  libs/topics touched).
- [ ] **Step 2:** `/lint` (ruff + mypy) on every file changed this phase → clean; fix and
  amend into a `fix(conveyor-1-fix-3): lint` commit if needed.
- [ ] **Step 3:** UZ-branch check: every NEW template has its UZ test
  (`line_anketa_age_unconfirmed`, `popup_age_stop`, `popup_dif_blocked_donor`,
  `popup_dif_blocked_surrogate_donor`, `popup_donor_rejected_2nd`) —
  `grep -rn "popup_dif_blocked\|line_anketa_age\|popup_donor_rejected_2nd\|popup_age_stop" tests/` shows each.
- [ ] **Step 4:** Update the phase hand-off (invoke `dev-hand-off`): NEXT: Post-work; note
  the acceptance re-runs owed at Post-work (Z1.2, Z1.4, Z1.5, F-Z8a, F-Z4a, Z4.5, Z9.6,
  Z8.2, Z7.1/Z7.2 — live LAB, `others/acceptance/README.md` entry point).

## Spec-coverage map

| Design requirement | Task(s) |
|---|---|
| §4.1 glossary per-term policy | 1 |
| §4.2 phones code-supplied + matched_phone + logging + brain | 3, 4 |
| §4.3.1 record_identity_answer tool (not gated) + IDENTITY_REFUTED | 5 |
| §4.3.2 suppression re-key | 6 |
| §4.3.3 pending flag + brain reminder rule | 6 (flag), 5 (brain) |
| §4.3.4 fold clears pending on refuted | 7 |
| §4.3.5 advisor renderer (refuted) | 7 |
| §4.3.6 brain confrontation rules | 5 |
| §4.4 send resolves passport + staleness + constants move + brain | 8 |
| §4.5A the function | 9 |
| §4.5B two-tier mode + warning line | 10 |
| §4.5C AGE_STOP keyboard + popup | 11 |
| §4.5D DIF by program (style + guard + popups) | 12 |
| §4.5E 🥼🥼 rewire | 13 |
| §4.5F MCP wrappers + switch schema + program_switched + renderer | 14 |
| §4.5G advisor STATE line + early-refusal brain rule | 15 |
| §4.6 dead-topic redeliver | 16 |
| §4.7 unread enumeration | 2 |
| Registry/spec sync (named in §4.2/§4.5F + knowledge-sync gate) | 17 |
| Suite green / lint | 18 |
| producer_outcome C15 consistency (plan-found gap) | 5 |
| brain drift-lock needle (plan-found gap) | 5 |

No orphan requirement; no orphan task.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision (D1–D5, §4.1–§4.7) maps to a task in the
  spec-coverage map; helper/type names (`ProgramAgeBlock`, `age_block`,
  `compute_program_age_block`, `is_thread_gone`, `record_identity_answer`) are used
  identically across Tasks 9–16; terminology matches the design + existing code
  (verified against the read sources).
- [x] COMPLETENESS: PASS — coverage map has no orphans; two design GAPS found at Plan are
  closed as tasks (producer_outcome C15 arm + brain drift-lock needle, Clarify 3/4);
  every refusal/error branch has a named test (no-passport, stale, bad answer, bad
  decided_by, reason-required, double thread-gone, general-thread propagate).
- [x] GRANULARITY: PASS — 18 tasks, each with its own red→green cycle + commit; no task
  mixes unrelated deliverables; brain-only tasks isolated (1, 2).
- [x] DEPENDENCY: PASS — task graph is topologically valid (9→10→{11,12,13,15}, 9→14,
  5→{6,7}, 3→4); [P] only on the two disjoint brain-text tasks; no migrations, so no
  two-deploy split needed.
- [x] TESTABILITY: PASS — every task names exact test files, run commands and expected
  FAIL/PASS; regression pins named explicitly in Task 14.
- [x] FRESH-EXECUTOR: PASS — exact paths, exact helper names verified against the test
  files (`_ev` line 13, `_find_button` line 76, `_mk_card` line 42, `_builder_for`
  line 92, `EMPTY_TRACKS`), complete code blocks, no TBD/etc.
- [x] SAFETY: PASS — every risky task carries a rollback line; no irreversible action
  (no deploy, no migration, no data rewrite); Task 3→4 red-window called out.
- [x] RELOCATIONS: PASS — `PASSPORT_FRESH_DAYS` (only advisor_context.py, Task 8);
  `_is_thread_gone` → `is_thread_gone` (2 internal call sites, Task 16, zero external);
  `age=` kwarg removal (card_service.py + fold.py + test_card_mode.py, all Task 10);
  `record_identity_pending` repo-wide grep hits all enumerated (tool/tests/brain/
  producer_outcome comment/docs — Tasks 5 + 17).
- [x] OBSERVABILITY: PASS — every new/changed path names its events:
  `identity_search_completed(phones)`, `producer_tool_record_identity_answer_*(answer)`,
  `producer_tool_send_to_lab_completed(+passport_id)`,
  `producer_tool_set_switch_program_completed(+decided_by/prev_program/updated)`,
  `dif_blocked_by_program`, `doctor_2nd_donor_blocked(blocked_by)`,
  `lab_deliver_thread_gone`, `producer_tool_program_switched_write_failed`; registries
  synced in Task 17.
- [x] ERROR-SURFACING: PASS — no new silent path: thread-gone second failure propagates
  to the existing `mcp_tool_crashed` choke point (error topic); the loud-but-non-fatal
  PROGRAM_SWITCHED append uses `logger.exception` (→ error topic); tool refusals are
  manager-visible texts by design; no user left waiting silently (popups/toasts on every
  blocked click).
- [x] GROUND-TRUTH: PASS — External-API ledger filled; aiogram thread-gone string +
  `.message` attr + `_is_thread_gone` match proven by LIVE probe on the installed
  package (3.29.1); colored-button `style=` proven by installed version ≥ floor + repo
  usage; asyncpg `ANY($::text[])` semantics per postgres-patterns + exercised by real-PG
  tests; no fact deferred to Execute.
- [x] CROSS-REFS: PASS — after final numbering, every `Task N` / `§4.x` pointer in the
  doc was grep-audited (Task 1–18 all resolve; §-refs point at the design's §4.1–§4.7 /
  §D-4.x anchors, which exist in the design doc).
- [x] RED-FIXTURES: PASS — probes RUN 2026-07-08 against live code: (F) anketa-46 →
  AGE_STOP today; (D) AGE_STOP return/archive both primary today; (B) deliver_message
  propagates thread-gone, `mark_topic_swept` never awaited; (G) `_SEARCH_SQL` still keys
  suppression to `contact_link_suspected`, no `pending` column; (H) `_run_set_switch_program`
  has no EventWriter, `PROGRAM_SWITCHED` absent from EventType. Plus live
  `_is_thread_gone(TelegramBadRequest(...))` → True. New-module/new-name fixtures
  (Tasks 5, 9) are ImportError/KeyError-exempt.
- [x] PATH-PIN: PASS — every cited path swept with an existence check; the only
  non-existing paths are explicitly marked `Create:`/`(new)`
  (`program_age_block.py`, `test_program_age_block.py`, `test_main_card_dif_program.py`,
  `test_dif_program_guard.py`).
- [x] BLAST-GREP: PASS — no DI/container graph change (no new provider; `CardFetcher`
  already resolves in the tool sub-container; `TestProvider`/`_Deps` untouched);
  signature-change blast enumerated under RELOCATIONS.
