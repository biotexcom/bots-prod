# obzvon-add-dedup — plan

Zero-context TDD task list for the design
`docs/development/plans/2026-07-30-obzvon-add-dedup-design.md`.
The design's §4.1–§4.17 are the SPEC; this plan turns them into ordered, individually
testable tasks. Nothing here re-opens a LOCKED decision or a §2 design call.

---

## 1. Context briefing

### Stack + architecture
Modular monolith, one uvicorn process. aiogram 3.x bot + FastAPI webapp API, layered
Handler → Service → Repository, wired by Dishka (APP scope: `Settings`, `asyncpg.Pool`,
`Bot`, `Redis`; REQUEST scope: repos + services). Postgres via raw asyncpg (`$1` params,
no ORM); Redis for every per-user state. Projects: `apps/call_bot` (обзвон),
`apps/potential` (Потенциальные), `libs/` (shared). Cross-project imports are FORBIDDEN.

### Read FIRST (in this order), before touching code
1. `docs/development/handoff/obzvon-add-dedup.md` — the owner's LOCKED decisions, the
   SCREEN mockups, and the **`## PORT TO main` protocol** (this phase ships to production
   ahead of the big-bang merge; that section is the delivery contract, read it every stage).
2. `docs/development/plans/2026-07-30-obzvon-add-dedup-design.md` — the spec.
3. Rules that bind this phase: `.claude/rules/handlers.md` (+ `handlers-obzvon.md`,
   `handlers-potential.md`) · `database.md` · `testing.md` · `logging.md` ·
   `error-handling.md` · `templates.md` · `timezone.md` · `dependency-injection.md` ·
   `middleware.md` §5 · `architecture.md`.

### Global constraints (exact values — do not re-derive)
| Constraint | Value | Source |
|---|---|---|
| Phone cap | **10** per contact (was 5) | LOCKED §7/§20 |
| Cap sites | DB trigger · `normalize_phones` · BOTH request schemas · `phone-manager.js` · the webapp `too_many_phones` TEXT | design §4.2 + this plan T4 |
| Phone identity | `regexp_replace(phone,'\D','','g')` (mig 014's digit key) | design §4.3 |
| Advisory-lock namespace | new `PHONE_GUARD_LOCK_NS` in `libs/core/constants.py`, two-int form, keys taken in SORTED order | design §4.7a |
| Global lock order | ad-assignment lock FIRST, then digit locks sorted | design §4.7a / §4.8 |
| Message budget | history block trimmed at **4000** chars (Telegram cap 4096) | design §4.5 |
| Ruff | line-length 88 · `max-args = 8` (PLR0913) · C901 10 · PLR0912 12 · PLR0915 50 | `pyproject.toml:70-103` |
| `# noqa` ratchet | SHRINK-ONLY. Baseline `C901=34 · PLR0912=8 · PLR0913=55 · PLR0915=22`. **A single NEW `# noqa` of any of those four codes turns `tests/tooling/dry/test_size_ratchets.py::test_noqa_counts_do_not_grow` RED.** | `tooling/dry/size-baseline.json` |
| File-length cap | 1000 lines (allowlist has 3 entries, none of them ours) | `tooling/dry/size_ratchet.py:29` |
| Full-suite command | `uv run pytest tests/` (`pytest` is not on PATH; this IS testing.md §1's `pytest tests/`, run through the project venv) | testing.md §1 |
| Webapp test command | `node --test webapp/tests/` | `.claude/skills/webapp-test` |

### Skill audit trail (dev-plan §2)
**Read in full:**
- `python-idioms` — every line of new Python (guard clauses, truthiness, `frozenset`,
  `StrEnum`, comprehensions, `batched`).
- `error-handling-patterns` — `ManualAddRefused` is a `UserError`; narrow catches; the
  handler matrix decides who logs; `raise … from e` everywhere.
- `structured-logging` — every new path emits structured events; kwargs never f-strings;
  `logger.exception` for caught infra errors.
- `python-testing-strategies` — TDD per task; `AsyncMock(spec=…)` at the service boundary;
  `@pytest_asyncio.fixture`; no sleeps; auto asyncio mode (NO `@pytest.mark.asyncio`
  decorators — the project runs `asyncio_mode = "auto"`).
- `postgres-patterns` — advisory locks (§19), `FOR UPDATE` (§18 neighbourhood), expression
  indexes (§16/§17), `= ANY($1::text[])` batch lookup (§5), short transactions (§6),
  specific asyncpg exceptions (§13), migration hygiene.
- `redis-patterns` — `TimeoutError` is NOT a `ConnectionError` (catch both + `OSError`);
  SCAN not KEYS (the promoted `batch_cleanup` already obeys); hash field for `lang`.
- `async-python-patterns` — the take-and-replace background task: strong-ref set +
  `add_done_callback`, named task, never bare `create_task`.
- `python-layered-architecture` — the create/adopt use case becomes its OWN service
  (T15); Protocols live with the consumer; handlers stay thin.
- `python-design-patterns` — `AddScreenKind` StrEnum + first-match-wins branch table over
  a class hierarchy; frozen dataclasses for decisions/rows.
- `telegram-features` — `<blockquote expandable>` + `parse_mode="HTML"`; `MESSAGE_TOO_LONG`
  is a BUG-class error (hence the 4000-char trim); `message is not modified` at DEBUG;
  `show_alert=False` toasts.
- `fastapi-patterns` — 409 + string error CODE in `detail` (never prose); domain exception
  → `HTTPException … from None`; endpoint stays thin.
- `test-quality` — the merge/⭐/cap logic in T15 is real business logic: parametrized edge
  cases, property-shaped invariants (exactly one ⭐, ≤10 phones, `has_uz_phone` from the
  KEPT set).
- `mock-telegram-server` — the E2E scenarios (T19) and the `_drain_all_renders` duty (T14).
- `vanilla-js-modern` — the webapp edits (`const`/`let`, no `var`, `??` over `||`).
- `dry` — SKILL.md + **every** `cards-*.md` shard read in full (doctor · lab · potential ·
  libs · libs-telegram · libs-flows · libs-flows-confirm · libs-llm) + `docs/system/dry-registry.md`.

**Skipped, with proof:**
- `python-performance` — no data-structure choice and no hot loop enters scope; every
  performance concern here is SQL-index-shaped and covered by `postgres-patterns` (the two
  new expression indexes, mig 025).
- `docker-patterns` / `docker-networking-images` — the phase touches no Dockerfile, no
  compose file, no deployment config (`git grep -l docker` over the change set: empty).
- `mobile-form-ux` — no new input element, no `inputmode`/`autocomplete`/Constraint-API
  change; the webapp edits add ONE row to three existing data tables
  (`COUNTRY_CODES`, `PHONE_LENGTHS`, `FORMAT_MASKS`) and change two integer literals.
- `js-performance` — no DOM-heavy code is added (no new render loop, no new listener).
- `webapp-architecture` — no new JS module, no new screen, no routing change.
- `webapp-styles` / `ios-telegram-style` — no CSS; `ge.svg` is a data asset authored in the
  same circle-masked 512×512 shape as the seven existing flags.
- `telegram-webapp` — no `Telegram.WebApp.*` SDK call is added or changed.
- `tighten-types` / `try-except` — Execute-time AUDIT skills (`dev-execute` runs them on
  the code written), not plan-reading skills.

### Out of scope (do NOT drift into it)
Everything the design §7 and the hand-off `## OUT of scope` list: the transfer flow out of
another manager's Потенциальные · the GLOBAL unique phone index · making a Georgian number
dialable · amending `.claude/rules/process.md` · prefilling the create form from the
existing card · `apps/lab`, `apps/doctor`, `ai/**` beyond the one manager skill in T20.
**Also out:** creating `docs/call_bot/logging-events.md` (logging.md §8 demands one per
project and `call_bot` has none — the hand-off queued that estate gap for the Saturday
selfheal run; this phase adds its events without a registry and re-surfaces the gap).

---

## 2. Norms & Safeguards

**Naming** (dry §3 glossary): `find_*`/`get_*` for repo reads · `build_*`/`render_*` for
surfaces · `ensure_*` for guards · `<x>_for_<y>` for maps. New public symbols:
`find_live_cards_by_digits(_on_conn)` · `find_trashed_by_digits_on_conn` ·
`get_phone_history` · `lock_phone_digits` · `format_day_month_year` ·
`render_history_block` · `ensure_no_terminal_since_last_entry`.

**Typing** — `mypy --strict` first time, no `Any`, no bare generics:
- closed string sets → `StrEnum` (`AddScreenKind`, `PipelineTrashReason`,
  `ManualAddRefusalCode`, `HistoryEntryKind`) — a bare `str` for a closed set is a DEFECT;
- constant collections → `frozenset` (`HISTORY_TRASH_REASONS`, `ADOPTABLE_STATUSES`);
- new in-process data shapes → `@dataclass(frozen=True, slots=True)`
  (`LiveCardByDigits`, `HistoryEntry`, `AddScreenDecision`, `CreateOutcome`, `MergedPhones`);
- interfaces → `Protocol` in the CONSUMER's `protocols.py`;
- absence → `| None`, never a sentinel string;
- `Final` on module constants (`MAX_PHONES: Final = 10`, `PHONE_GUARD_LOCK_NS: Final`).

**Arg-cap discipline (BLOCKING).** `max-args = 8` and the noqa ratchet is shrink-only, so
**no new function may need `# noqa: PLR0913`**. Concretely:
- `ContactFormService.__init__` sits at EXACTLY 8 keyword deps today — one more dep turns
  it red. T15 therefore SPLITS the create/adopt use case into its own service and REMOVES
  three deps from `ContactFormService` (see T15 C-4).
- `ContactRepository.adopt_on_conn` as one fat call would take 13 args — it is split into
  `update_fields_on_conn(conn, contact_id, fields)` + `mark_adopted_on_conn(conn,
  contact_id, telegram_id)` (design §4.7d's write, two ≤4-arg methods, the file's existing
  `*_on_conn` twin pattern).

**Complexity discipline.** The adopt transaction must NOT push `create_contact` past C901
(10 branches) / PLR0915 (50 statements). The pure decision helpers live in a separate
module `apps/call_bot/services/adopt.py` (`merge_phones`, `pick_primary`, `merged_fields`)
and the service composes them.

**Logging** (logging.md §4/§7/§13) — every new path emits INFO-level structured events with
`telegram_id` + `contact_id` where they exist:
`add_contact_screen_decided` · `manual_add_started`/`manual_add_completed` (PAIR — the
pairing guard `tests/test_rule_guards_drift.py::test_flow_log_events_are_paired_started_completed`
rejects an unpaired `*_started`) · `manual_add_adopted` · `manual_add_refused` ·
`manual_add_phone_conflict` (ERROR → topic) · `manual_add_trash_resurfaced` ·
`manual_add_phones_trimmed` · `form_edit_phone_conflict` (ERROR → topic) ·
`take_replace_started`/`take_replace_completed` (PAIR) · `take_replace_failed` (ERROR) ·
`finalization_repeat_refused` · `return_post_commit_failed` / `archive_post_commit_failed`
(ERROR). Existing event names are NOT renamed (they are analytics keys, logging.md §8).

**Errors** (error-handling.md §2/§6): `ManualAddRefused(UserError)` with a `StrEnum` code —
caught at the endpoint, mapped 1:1 to HTTP 409 + a `detail` CODE; `two_cards` additionally
`logger.error` so the error topic sees it. Bugs are never caught. Every `raise X from e`.
Post-commit failures are logged, never raised at the user.

**Invariants that must never break**
1. No phone (by DIGITS) lives on more than one LIVE contact — after any flow, including
   two concurrent saves of the same number.
2. Exactly one `is_primary` phone per contact; ⭐ sits on an Uzbek number whenever the
   merged set contains one.
3. `has_uz_phone` is computed from the FINAL (merged, trimmed) phone set.
4. An adopted card never loses an existing phone; the surplus over 10 is dropped SILENTLY.
5. A TRASHED number never resurrects its trash row — it gets a NEW card beside it.
6. The screen is UX; the SAVE is the guard — every refusal branch is re-evaluated
   in-transaction.
7. The previous holder is told NOTHING.
8. Cross-manager renders set `_lang_var` from the TARGET manager's stored language.

**Security** — every query parameterized (`$1`); the only dynamic SQL is the existing
`_ALLOWED_COLUMNS` whitelist path; no secrets logged. PII (name/phone) IS logged in full
per logging.md §2, but never inside an exception MESSAGE (error-handling.md §6).

**Migrations** — additive files only; never edit an applied one; each new file is
byte-identical on both branches; each migration task bumps
`tests/libs/test_migrate_fresh_db.py:77` by exactly +1 (51 → 52 → 53 → 54).

---

## 3. Clarify log — every ambiguity, resolved

| # | Question the design left open | Resolution (this plan) |
|---|---|---|
| C-1 | Does a callback-flow "already returned" popup template EXIST? (design §4.12, SCOPE bullet 1) | **NO.** `apps/potential/features/potential_pipeline/templates/callback_flow.py` has only `popup_no_ready_reason`, `popup_blocked_by_rejected`, `popup_save_failed_retry` (read in full, 124 lines). The archive side has `ArchiveFlowTemplates.popup_already_archived` («⚠️ Уже в архиве» / «⚠️ Allaqachon arxivda», `archive_flow.py:151`) but it is referenced ONLY by its own bilingual test — the archive HANDLER uses `MainCardTemplates.popup_save_failed_retry`. → T18 authors the NEW pair the design pre-approved: «⚠️ Уже вернулась в обзвон» / «⚠️ Allaqachon qo'ng'iroqqa qaytgan», in `CallbackFlowTemplates`, mirroring the archive precedent's placement. |
| C-2 | The exact custom-reason `reason_code` for Job B's return event (design §4.13) | **`"manager_custom"`** — `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py:523` (`_show_confirmation(..., reason_code="manager_custom", ...)` on the LLM-confirm path). The ready-reason path uses `"negative_event"` (same file, line 472). Job B writes `manager_custom` — the manager's own words are what the archive carried. NO new persisted vocabulary. |
| C-3 | `batch_cleanup` promotion — the full reference-site list (design §4.9, SCOPE bullet 3) | Repo-wide `grep -rn "batch_cleanup\|remove_contact_from_all_batches"` → **production:** `apps/potential/services/batch_cleanup.py` (the module), `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py:814`; **symbols index:** `docs/system/dry-symbols/potential.md:860` (regenerated, not hand-edited); **tests:** enumerated by the T13 grep step, which is the task's first action and whose output is pasted into the commit body. No other importer exists today. |
| C-4 | Where does the take-and-replace fire from — endpoint or service? (design §4.7 step 3 says endpoint) | **The service.** `POST /api/webapp/contact` already injects SIX `FromDishka` deps against handlers.md §2's cap of five; a seventh deepens an existing violation, and handlers.md §1 forbids orchestration in a handler. `ManualAddService` knows `previous_holder`, so it fires take-and-replace itself (exactly as the existing `create_contact` already fires `fire_and_forget_recompute` post-commit). Ordering is PRESERVED: the service performs the synchronous self-adopt batch strip and returns BEFORE the endpoint calls `_close_add_contact_block`. The endpoint is unchanged except for reading `.contact_id` off the returned `CreateOutcome`. |
| C-5 | Should change 12's aligned failure arms share one helper? (design §4.12, SCOPE bullet 6 — allowed, not required) | **No extraction.** The two arms differ in three of their five statements (different popup, different re-render function — `fire_and_forget_card_render` vs the return flow's card path, different log event). Extracting would need per-consumer params inside the shared code = the Sandi Metz wrong-abstraction tripwire (dry §2). The pre-existing archive↔return twin family stays recorded OLD debt; this change adds no NEW divergence. |
| C-6 | `_drain_all_renders` extension for the new fire-and-forget module (SCOPE bullet 4) | The drift-lock `tests/test_rule_guards_drift.py::test_fire_and_forget_render_modules_are_drained` greps `apps/**` for a **module-level** `^def fire_and_forget_\w+` and requires the module's STEM to appear in `tests/mock_server/client.py`. → T14 defines module-level `fire_and_forget_take_replace(...)` + `drain_pending_take_replace()` in `apps/call_bot/services/take_replace_service.py` (the `gate_recompute.py` / `render_batch.py` precedent) and imports the drain into `_drain_all_renders`, so the stem `take_replace_service` is present. |
| C-7 | Which new components get a `dry` card? | The two `libs/` reuse surfaces: `libs.repositories.phone_guard` (the lock-order rule MUST be findable) and `libs.repositories.batch_cleanup` (promoted, 2nd project). `cards-libs.md` is at 243 lines against a 250-line house cap, so they go in a NEW shard `cards-libs-repositories.md` (dry SKILL §4 split-by-package rule) linked from SKILL.md §4. **No card** for `libs/models/trash_reasons.py` (a two-member enum, no mechanism, no extension point) nor for the app-local single-consumer services (`add_contact_screen`, `manual_add_service`, `take_replace_service`, `templates/history.py`) — the catalog documents reusable MECHANISMS, and a card for a one-consumer app service would be noise. |
| C-8 | Migration numbering | `024_phone_limit_10.sql` and `025_phone_digit_lookup.sql` (call_bot: 001–017 + 019–023 taken, 018 is a reserved historical gap — do NOT fill it) and `potential/006_drop_one_per_life_locks.sql` (potential: 001–005 taken). Verified against `ls db/migrations/{call_bot,potential}/` 2026-07-31. |
| C-9 | Is the three-writer guard test alive today? | **NO — it is vacuous on master.** `tests/apps/call_bot/repositories/test_phone_write_path_drift.py:17` sweeps `_ROOTS = ("call_bot", "potential", "libs")` against `parents[4]` = the repo root; on master those first two directories DO NOT EXIST (the `apps/` move), so `rglob` yields nothing and only `libs` is actually scanned. Proven: `repo/call_bot exists=False files=0 · repo/potential exists=False files=0 · repo/libs exists=True files=178`. `origin/main`'s copy is correct FOR MAIN's layout (`parents[3]`, un-prefixed roots). → **T1** repairs it on master; the fix is explicitly **NOT PORTED** (main's copy is already right and a ported hunk would be a no-op that fails `git apply`). |
| C-10 | Does the ported patch need rewrite-map rows beyond the design's list? | **Yes, one:** `libs.core.ad_sources → libs.common.ad_sources` (measured in `contact_repo.py:12`). Also a known context hazard in the SAME file: master carries `# noqa: PLR0913` on `create_contact_on_conn` (line 507) which `main` does not — so T15's new methods are APPENDED at the END of `contact_repo.py`, keeping that line out of every hunk's context. |
| C-11 | Which `contacts.status` values are ADOPTABLE? | The design's inversion (G3): refuse everything potential-side + in-program, adopt only обзвон-family states. `ADOPTABLE_STATUSES: Final[frozenset[str]] = frozenset({"new","assigned","called","blocked","archived"})` — plus `hot`/`warm` when the row is NOT potential-active (no `pipeline_added_at` or no `assigned_to`). The refusal branches run FIRST, and the T11/T15 matrices enumerate every value of the 001 CHECK constraint (`new/assigned/called/warm/hot/blocked/archived/in_program`) so a future NEW status fails the drift test instead of being silently adopted. |

Nothing is left open.

---

## 4. Task graph

```
T1  drift-lock repair ───────────────────────────────────┐
T2+T3 GE python + webapp (ONE commit — country drift-lock) ── T4 cap 5→10 ─┤
T5  format_day_month_year [P]                            │
T6  trash_reasons enum [P]                               │
T7  digit-key infra (mig 025) ◄── T1                     │
T8  history query ◄── T6, T7                             │
T9  history renderer ◄── T5, T8                          │
T10 session lang [P]                                     │
T11 screen service ◄── T7, T9                            │
T12 phone_guard locks [P]                                │
T13 batch_cleanup promotion (pure move) [P]              │
T14 take-and-replace ◄── T10, T13                        │
T15 the save is the guard ◄── T4, T7, T12, T14           │
T16 edit path + ad intake + INVARIANT test ◄── T15       │
T17 lock drop + finalization guard [P after T1]          │
T18 return-flow parity ◄── T17                           │
T19 E2E ◄── T11, T15, T16, T18                           │
T20 knowledge sync ◄── all                               │
─────────────────────────────────────────────────────────┘
T21 [OWNER-GATED, after Post-work]  port commit to `main`
T22 [OWNER-GATED, after the port deploys]  prod data jobs A → B
```

`[P]` = truly independent, may run in any order relative to its siblings.
Every task ends with its OWN commit (Execute checkpoint, pre-authorized).

---

## 5. Tasks

### T1 — Repair the vacuous three-writer drift-lock (prep, MASTER-ONLY)

**Why first:** the guard that is supposed to prove "no production Python writes
`contact_phones` directly" has been dead for `apps/call_bot` and `apps/potential` since the
`apps/` move (C-9). Every later task in this phase leans on it.

**Files**
- `tests/apps/call_bot/repositories/test_phone_write_path_drift.py`

**Interface** — none (test-only).

**TDD steps**
1. Add the RED test to the same file:
   ```python
   def test_sweep_actually_covers_the_app_roots() -> None:
       swept = {str(p) for p in _python_sources()}
       for marker in (
           "apps/call_bot/repositories/contact_phone_repo.py",
           "apps/potential/services/archive_service.py",
           "libs/ad_intake/repo.py",
       ):
           assert any(s.endswith(marker) for s in swept), (
               f"drift-lock sweeps nothing under {marker} — _ROOTS is stale"
           )
   ```
2. Run `uv run pytest tests/apps/call_bot/repositories/test_phone_write_path_drift.py -q`
   → **expect FAIL**: `AssertionError: drift-lock sweeps nothing under
   apps/call_bot/repositories/contact_phone_repo.py — _ROOTS is stale`.
3. Fix: `_ROOTS = ("apps/call_bot", "apps/potential", "libs")`.
4. Re-run → **expect 2 passed**.
5. Commit: `git commit -m "test(obzvon-add-dedup): T1 revive the dead phone-write drift-lock"`

**Definition of Done** — `_python_sources()` returns ≥ 300 files including at least one
under each of `apps/call_bot`, `apps/potential`, `libs`; both tests green.

**Risk / rollback** — the revived sweep may find a pre-existing direct INSERT in
`apps/call_bot` or `apps/potential`. If it does: that is a REAL finding — fix the offending
writer to go through `replace_contact_phones` in this same task and say so in the commit
body. Rollback = revert the one-line `_ROOTS` change.

**PORT:** ❌ NOT PORTED — `origin/main`'s copy is already correct for main's layout
(`parents[3]`, un-prefixed roots). Listed in T21's not-ported list.

---

### T2 — Georgia (+995): the Python whitelist

**AMENDED at Execute (2026-07-31): T2 and T3 land in ONE commit.**
`tests/libs/core/test_country_source_drift.py` asserts that BOTH webapp tables
(`COUNTRY_CODES` in `i18n.js`, `PHONE_LENGTHS` in `phone-validation.js`) equal the Python
`SUPPORTED_COUNTRIES` set — so adding `GE` on the Python side alone turns that drift-lock
RED and a T2-only commit could not be green. The BLAST-GREP gate missed it (it enumerated
`test_country_source_drift.py`'s siblings, not this file). The two tasks stay separately
described below; they are implemented and committed together, and `test_supported_countries_is_the_seven`
(`test_phone.py:144`) is renamed with the count in the same commit.

**Files**
- `libs/core/phone.py`
- `tests/libs/core/test_phone.py` (exists — verified 2026-07-31)
- `tests/apps/call_bot/features/trainee/handlers/test_add_contact_phone_validation.py`

**Interface**
```python
SUPPORTED_COUNTRIES: frozenset[str] = frozenset(
    {"UZ", "KZ", "UA", "MD", "RU", "TR", "KG", "GE"},
)
SUPPORTED_COUNTRY_FLAGS = "🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬 🇬🇪"
```
`ParsedPhone.__post_init__`'s assert covers the new member automatically — no change.

**TDD steps**
1. Add to the phone test module:
   ```python
   def test_georgian_mobile_is_supported() -> None:
       result = parse_phone_for_form("+995 571 07 85 22")
       assert isinstance(result, ParsedPhone)
       assert result.iso == "GE"
       assert result.national == "571078522"
       assert result.e164 == "+995571078522"

   def test_georgian_landline_is_supported() -> None:
       result = parse_phone_for_form("+995 322 12 34 56")
       assert isinstance(result, ParsedPhone)
       assert result.iso == "GE"
       assert result.national == "322123456"
   ```
2. Run `uv run pytest tests/libs/core/test_phone.py -q` → **expect FAIL**
   (`assert PhoneFormError.UNSUPPORTED_COUNTRY … isinstance … ParsedPhone`).
   *RED PROVEN at Plan time:* `parse_phone_for_form('+995 571 07 85 22')` returns
   `PhoneFormError.UNSUPPORTED_COUNTRY` on today's code; with GE whitelisted it returns
   `ParsedPhone(iso='GE', national='571078522', e164='+995571078522')`
   (`phonenumbers` 9.0.25, project venv, 2026-07-31).
3. Add `"GE"` + ` 🇬🇪` → re-run → **expect PASS**.
4. Extend the handler test: the flag-run message now lists 8 flags; a GE number reaches the
   «✅ Номер свободен» branch instead of `phone_rejected_unsupported_country`.
5. `uv run pytest tests/libs/core/ tests/apps/call_bot/features/trainee/handlers/ -q` → green.
6. Commit: `feat(obzvon-add-dedup): T2 Georgia (+995) accepted by the manual flow`

**DoD** — `parse_phone_for_form("+995571078522").iso == "GE"`; both GE shapes (mobile
`571…`, fixed line `322…`) parse to 9 national digits; the unsupported-country message
lists exactly 8 flags.

**Risk / rollback** — a GE-only card has `has_uz_phone=false` and never enters обзвон
rotation. That is EXISTING, deliberate behaviour for every foreign number (hand-off gotcha)
— do not "fix" it. Rollback: remove the two literals.

---

### T3 — Georgia (+995): the webapp

**Committed together with T2** — see the amendment note there.

**Files**
- `webapp/src/i18n.js` (`COUNTRY_CODES` — append the GE row, order matches the Python flag run)
- `webapp/src/phone-validation.js` (`PHONE_LENGTHS.GE = 9`)
- `webapp/src/utils/phone.js` (`FORMAT_MASKS.GE = [3, 3, 3]`)
- `webapp/assets/flags/ge.svg` (NEW)
- `webapp/tests/phone-validation.test.js`, `webapp/tests/phone-utils.test.js`,
  `webapp/tests/i18n.test.js`

**Interface**
```javascript
{ code: "GE", dial: "+995", flag: "🇬🇪", name: { ru: "Грузия", uz: "Gruziya" } }
```

**TDD steps**
1. Edit `webapp/tests/phone-validation.test.js:41-44` — the list becomes
   `["UZ","KZ","UA","MD","RU","TR","KG","GE"]` and the `it(...)` title becomes
   `"PHONE_LENGTHS has all 8 countries"`.
2. Add to `webapp/tests/phone-utils.test.js`:
   ```javascript
   it("formats GE number", () => {
     assert.equal(formatPhone("+995571078522", "GE"), "+995 571 078-522");
   });
   it("applies GE mask", () => {
     assert.equal(applyPhoneMask("571078522", "GE"), "571 078-522");
   });
   it("returns GE placeholder", () => {
     assert.equal(getPhonePlaceholder("GE"), "XXX XXX-XXX");
   });
   ```
3. Add to `webapp/tests/i18n.test.js` a case asserting `COUNTRY_CODES` contains a `GE` row
   with `dial === "+995"` and both `name.ru` / `name.uz` non-empty.
4. Run `node --test webapp/tests/` → **expect FAIL** (`PHONE_LENGTHS.GE` undefined;
   `formatPhone` falls back to the `[2,3,2,2]` Uzbek grouping).
5. Add the three table rows. Author `webapp/assets/flags/ge.svg` — 512×512, circular mask
   in the same shape as the seven existing files (read `webapp/assets/flags/kg.svg` first
   and copy its `<svg>` envelope): white field, red St George cross, four small Bolnur
   crosses in the quarters.
6. Re-run `node --test webapp/tests/` → **expect all pass**.
7. `uv run --with biome true` is NOT how the linter runs — use `/webapp-lint` (the project
   skill) and fix every finding.
8. Commit: `feat(obzvon-add-dedup): T3 Georgia in the Mini App form`

**DoD** — the country picker lists Грузия/Gruziya with `+995` and renders
`assets/flags/ge.svg`; a 9-digit GE number validates; the mask prints `+995 571 078-522`;
`node --test webapp/tests/` fully green; `/webapp-lint` clean.

**Risk / rollback** — the flag asset is the only non-trivial artifact; if the SVG renders
wrong, the picker shows a broken image (cosmetic). Rollback: delete the four additions.

---

### T4 — Phone cap 5 → 10 (five sites, one migration)

**Files**
- `db/migrations/call_bot/024_phone_limit_10.sql` (NEW)
- `apps/call_bot/services/contact_form_service.py` (`MAX_PHONES: Final = 10`)
- `apps/call_bot/api/routes/webapp/schemas.py` (`max_length=10` on `ContactCreateRequest`;
  add the SAME constraint to `FormUpdateRequest.phones`, which has none today)
- `webapp/src/phone-manager.js` (`canAdd()` `< 10`, `add()` guard `>= 10`)
- `webapp/src/i18n.js` (`ERRORS.too_many_phones` → «Не более 10 номеров» /
  «10 tadan ko'p bo'lmasin») ← **found at Plan: the design's four sites missed the user-facing text**
- `tests/apps/call_bot/api/webapp/test_schemas.py`, `tests/apps/call_bot/services/test_contact_form_service.py`,
  `tests/apps/call_bot/repositories/test_migration_014.py`-style new
  `tests/apps/call_bot/repositories/test_migration_024.py`,
  `webapp/tests/phone-manager.test.js`, `tests/libs/test_migrate_fresh_db.py`

**Interface**
```sql
-- db/migrations/call_bot/024_phone_limit_10.sql
-- Phone cap 5 -> 10 (obzvon-add-dedup LOCKED §7). CREATE OR REPLACE wins over the
-- 001 definition; never edit an applied migration. Byte-identical on master and main.
SET search_path = call_bot, public;

CREATE OR REPLACE FUNCTION call_bot.check_phone_limit()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF (SELECT count(*) FROM call_bot.contact_phones
        WHERE contact_id = NEW.contact_id) >= 10 THEN
        RAISE EXCEPTION 'Maximum 10 phones per contact';
    END IF;
    RETURN NEW;
END;
$$;
```
The trigger itself is NOT re-created — `001` already binds it to this function name.

**TDD steps**
1. New `tests/apps/call_bot/repositories/test_migration_024.py` (mirror
   `test_migration_014.py`'s fixture style): insert 10 phones on one contact → OK; the 11th
   → `asyncpg.RaiseError` matching `Maximum 10 phones per contact`.
2. `uv run pytest tests/apps/call_bot/repositories/test_migration_024.py -q` → **expect FAIL**.
   *RED PROVEN at Plan time* against the migrated template DB: the 6th insert raises
   `ERROR: Maximum 5 phones per contact (PL/pgSQL function check_phone_limit() line 4)`.
3. Add the migration file → re-run → **expect PASS**.
4. `test_schemas.py`: a `ContactCreateRequest` with 10 phones validates; 11 raises.
   **RED PROVEN:** 10 phones are rejected today (`ValidationError` on `phones`).
5. `test_contact_form_service.py`: `normalize_phones` accepts 10, raises
   `too_many_phones` at 11. **RED PROVEN:** 6 phones raise `too_many_phones` today.
6. `webapp/tests/phone-manager.test.js`: rewrite the three 5-based cases to 10
   (lines 58, 71, 76, 80-84).
7. Bump `tests/libs/test_migrate_fresh_db.py:77` → `assert applied == 52` and extend the
   trailing comment with `# (obzvon-add-dedup: +call_bot/024 phone cap 10)`.
8. `uv run pytest tests/ -q` and `node --test webapp/tests/` → both green.
9. Commit: `feat(obzvon-add-dedup): T4 phone cap 5 -> 10 across all five sites`

**DoD** — 10 phones save through both endpoints and the DB trigger; the 11th is refused at
every layer with the bilingual «Не более 10 номеров»; fresh-DB migration count = 52.

**Risk / rollback** — a raised cap can never break existing data. Rollback = a NEW migration
restoring `>= 5` (never an edit of 024).

---

### T5 — `format_day_month_year` [P]

**Files** — `libs/core/date_format.py`, `tests/libs/core/test_date_format.py`

**Interface**
```python
def format_day_month_year(d: date) -> str:
    """Day + month name + YEAR, always (LOCKED §12): «28 июля 2026» / «28 iyul 2026».

    Unlike `format_day_month` the year is unconditional — the history block's dates
    are the eye's anchor and must never be ambiguous. No «г.», no trailing dot.
    Month name follows the reader's language (`_lang_var`).
    """
```
`format_day_month`'s conditional-year contract is UNTOUCHED (it has live consumers).

**TDD steps**
1. Test both branches: RU `date(2026, 7, 28)` → `"28 июля 2026"`; with
   `_lang_var.set("uz")` → `"28 iyul 2026"`; and a date in the CURRENT year still carries
   the year (the difference from `format_day_month`).
2. `uv run pytest tests/libs/core/test_date_format.py -q` → **expect FAIL** (`ImportError:
   cannot import name 'format_day_month_year'` — new symbol, trivially red).
3. Implement (reuses the existing `_MONTH_RU` / `_MONTH_UZ` tables; no second month table
   is authored anywhere).
4. Re-run → **expect PASS**.
5. Commit: `feat(obzvon-add-dedup): T5 always-year bilingual date form`

**DoD** — the two mockup strings render byte-for-byte; `format_day_month`'s existing tests
still pass unchanged.

**PORT note** — `libs/core/date_format.py` does NOT exist on `main`; it lands there as
`libs/common/date_format.py` with `libs.core.i18n → libs.i18n` and
`libs.core.timezone → libs.common.timezone` rewrites (both verified present on
`origin/main`). T21 owns that.

---

### T6 — `PipelineTrashReason` + the archive literal [P]

**Files**
- `libs/models/trash_reasons.py` (NEW — a new FILE always applies at port time; an
  insertion into the branch-diverged `libs/models/enums.py` would not, design G7)
- `apps/potential/services/archive_service.py:120` (literal → enum value, MASTER-ONLY)
- `tests/libs/models/test_trash_reasons.py` (NEW)

**Interface**
```python
"""Trash reasons written by the PIPELINE side (LOCKED §21).

`apps.call_bot.models.enums.TrashReason` is what a TRAINEE presses in обзвон and stays
untouched (five values; `dead_number` still maps in the trash-block renderer). This enum
is what the SYSTEM writes when a girl leaves Потенциальные. The two are combined only
where a check needs both — today `HISTORY_TRASH_REASONS` in the call_bot history module.
`duplicate` is deliberately NOT declared: production job A deletes all 12 rows carrying
it and no writer will ever emit it again.
"""

class PipelineTrashReason(StrEnum):
    ARCHIVED_BY_MANAGER = "archived_by_manager"
```

**TDD steps**
1. Test: `PipelineTrashReason.ARCHIVED_BY_MANAGER == "archived_by_manager"` and that
   `archive_service` writes exactly that string (source-grep assertion so the persisted
   value can never drift):
   ```python
   def test_archive_service_writes_the_enum_value() -> None:
       src = Path("apps/potential/services/archive_service.py").read_text()
       assert "PipelineTrashReason.ARCHIVED_BY_MANAGER" in src
       assert 'reason="archived_by_manager"' not in src
   ```
2. Run → **expect FAIL** (module missing → `ImportError`).
3. Create the module; switch `archive_service.py:120`
   `reason="archived_by_manager"` → `reason=PipelineTrashReason.ARCHIVED_BY_MANAGER.value`.
4. `uv run pytest tests/libs/models/ tests/apps/potential/services/ -q` → green.
5. Commit: `feat(obzvon-add-dedup): T6 declare the pipeline trash reason`

**DoD** — the persisted string is byte-identical to today's 9 production rows; `TrashReason`
is unchanged; no cross-project import in either direction.

**PORT** — `libs/models/trash_reasons.py` ports as-is (`libs/models/` exists on `main`).
The `archive_service.py` edit is `apps/potential` → **NOT PORTED**.

---

### T7 — Digit-key lookup infrastructure (migration 025 + the reshape)

**Files**
- `db/migrations/call_bot/025_phone_digit_lookup.sql` (NEW)
- `apps/call_bot/repositories/contact_phone_repo.py`
- `apps/call_bot/models/live_card.py` (NEW — the frozen row)
- `apps/call_bot/repositories/protocols.py`
- `apps/call_bot/providers/contact_phone.py`
- `libs/ad_intake/repo.py`
- `tests/apps/call_bot/repositories/test_contact_phone_repo.py`,
  `tests/apps/call_bot/providers/test_providers.py`,
  `tests/libs/ad_intake/` (the repo tests), `tests/libs/test_migrate_fresh_db.py`,
  new `tests/apps/call_bot/repositories/test_migration_025.py`

**Interfaces**
```python
@dataclass(frozen=True, slots=True)
class LiveCardByDigits:
    """One LIVE contact that owns one of the queried digit keys."""
    digits_key: str
    contact_id: int
    status: str
    assigned_to: int | None
    pseudonym: str | None      # LEFT JOIN — None for an OWNERLESS card
    pipeline_added_at: datetime | None

# ContactPhoneRepository
async def find_live_cards_by_digits(
    self, digits: Sequence[str]
) -> list[LiveCardByDigits]: ...
async def find_live_cards_by_digits_on_conn(
    self, conn: asyncpg.Connection, digits: Sequence[str]
) -> list[LiveCardByDigits]: ...
async def find_trashed_by_digits_on_conn(
    self, conn: asyncpg.Connection, digits: Sequence[str]
) -> int | None: ...
async def get_by_contact_id_on_conn(
    self, conn: asyncpg.Connection, contact_id: int
) -> list[ContactPhone]: ...
```
Predicate (identical in all three): `regexp_replace(cp.phone,'\D','','g') = ANY($1::text[])`,
`LEFT JOIN call_bot.managers` (NOT inner — the exact bug being cured),
`ORDER BY c.id DESC` (newest card first).

**Deleted in this task:** `get_existing_phones` (dead — zero production callers) and the
`ContactPhoneChecker` Protocol. `find_owner_by_phone` stays alive until T11 (the handler
still calls it).

**New Protocols** (in `apps/call_bot/repositories/protocols.py`, DI §14 narrow slices —
every one resolves to the SAME `ContactPhoneRepository` via `AnyOf`):
- `LiveCardByDigitsReader` — `find_live_cards_by_digits`
- `PhoneGuardGateway` — `find_live_cards_by_digits_on_conn`,
  `find_trashed_by_digits_on_conn`, `get_by_contact_id_on_conn`, `replace_phones_on_conn`

```sql
-- db/migrations/call_bot/025_phone_digit_lookup.sql
-- Backing indexes for the digit-keyed phone lookups (obzvon-add-dedup change 3).
-- NON-unique on purpose: the GLOBAL unique index is a separate, independently
-- revertible change (owner 2026-07-30). Byte-identical on master and main.
SET search_path = call_bot, public;

CREATE INDEX IF NOT EXISTS idx_contact_phones_digits
    ON call_bot.contact_phones ((regexp_replace(phone, '\D', '', 'g')));

CREATE INDEX IF NOT EXISTS idx_contact_phones_trash_digits
    ON call_bot.contact_phones_trash ((regexp_replace(phone, '\D', '', 'g')));
```

**TDD steps**
1. `test_migration_025.py`: both index names exist in `pg_indexes` for schema `call_bot`.
   Run → **expect FAIL** (`assert 'idx_contact_phones_digits' in names`). *RED PROVEN:* the
   template DB today lists only the four `idx_unique_contact_*` and mig-014's
   `uq_contact_phones_contact_digits`.
2. `test_contact_phone_repo.py` — DELETE `class TestGetExistingPhones` and the
   `test_implements_checker` case; ADD `class TestFindLiveCardsByDigits` covering, against
   the real test Postgres:
   - a `+`-prefixed stored row is found by its bare-digit key (mixed-format regression);
   - an **OWNERLESS** card (`assigned_to IS NULL`) IS returned with `pseudonym is None`
     (the 2850-card class the old INNER JOIN made invisible);
   - two digit keys in one call return both rows in ONE query (no N+1);
   - a TRASHED number is NOT returned by the live reader, and IS returned by
     `find_trashed_by_digits_on_conn`;
   - empty input → `[]` with no query issued.
   Run → **expect FAIL** (`AttributeError: … has no attribute
   'find_live_cards_by_digits'`).
3. Implement the repo methods + the migration + the model; delete the dead reader.
4. `libs/ad_intake/repo.py`: switch `find_live_contact_by_phone_on_conn` and
   `find_trashed_contact_by_phone_on_conn` to the digit predicate
   (`regexp_replace(cp.phone,'\D','','g') = $1`). Signatures UNCHANGED — every caller
   already passes `normalize_phone(...)` output (digits, no `+`). Add an ad-intake repo test
   proving a `+998…` stored row is now found by the digit-only argument (**that is the real
   mouth-№3 hole: its predicate is a single `cp.phone = $1` with no `+` variant at all**).
5. `providers/contact_phone.py`: the `AnyOf[...]` list loses `ContactPhoneChecker` and gains
   `LiveCardByDigitsReader` + `PhoneGuardGateway`. Update
   `tests/apps/call_bot/providers/test_providers.py:135-139` accordingly.
6. Bump `test_migrate_fresh_db.py` → `assert applied == 53`.
7. `uv run pytest tests/ -q` → green.
8. Commit: `feat(obzvon-add-dedup): T7 digit-keyed phone lookups + backing indexes`

**DoD** — one query resolves N digit keys to their live cards including ownerless ones;
`get_existing_phones` and `ContactPhoneChecker` are gone from the tree
(`grep -rn "get_existing_phones\|ContactPhoneChecker" apps libs tests` → empty); ad-intake
finds `+`-prefixed rows; fresh-DB count = 53.

**Risk / rollback** — an expression index build on `contact_phones` (~7.5k rows) is
instantaneous. Rollback: a NEW migration dropping the two indexes; the code change reverts
as one commit.

---

### T8 — The phone-keyed history query

**Files**
- `apps/call_bot/models/history_entry.py` (NEW)
- `apps/call_bot/repositories/contact_phone_repo.py` (`get_phone_history`)
- `apps/call_bot/repositories/protocols.py` (`PhoneHistoryReader`)
- `apps/call_bot/providers/contact_phone.py` (`AnyOf` += `PhoneHistoryReader`)
- `tests/apps/call_bot/repositories/test_phone_history.py` (NEW)

**Interface**
```python
class HistoryEntryKind(StrEnum):
    DISPOSITION = "disposition"           # 👎 Не интересно / 👨 Мужчина
    ARCHIVE_CRITERIA = "archive_criteria" # 👴 / ✂️ / 👶
    ARCHIVE_TEXT = "archive_text"
    ARCHIVE_BARE = "archive_bare"         # defensive: archive row, no event

@dataclass(frozen=True, slots=True)
class HistoryEntry:
    happened_at: datetime          # the trash row's trashed_at (tz-aware, UTC)
    kind: HistoryEntryKind
    disposition: str | None        # the raw enum value, for DispositionTemplates
    criteria: tuple[str, ...]      # matched criterion codes, empty otherwise
    full_ru: str
    full_uz: str

# ContactPhoneRepository
async def get_phone_history(self, digits: Sequence[str]) -> list[HistoryEntry]: ...
```

**What the query returns — and NOTHING else** (LOCKED §11):
`contacts_trash` rows whose phones (via `contact_phones_trash`, digit-keyed) match, AND
whose `trash_reason` is in
`HISTORY_TRASH_REASONS = frozenset({"rejected", "wrong_gender", PipelineTrashReason.ARCHIVED_BY_MANAGER.value})`
— each joined by `LEFT JOIN LATERAL` to its newest `contact_archived` event on the
preserved contact number (the `get_archive_history_by_contact` shape, same file, is the
model to copy). `ORDER BY ct.trashed_at ASC, ct.trash_id ASC` (oldest first).
Returns-to-queue and every not-reached disposition never enter the query at all.

Kind resolution: `wrong_gender`/`rejected` → `DISPOSITION` (with `disposition` set to the
trash reason value, which IS the disposition name); `archived_by_manager` with a non-empty
`criteria_matched` → `ARCHIVE_CRITERIA`; with non-empty `full_ru`/`full_uz` →
`ARCHIVE_TEXT`; with neither → `ARCHIVE_BARE`.

**TDD steps**
1. New test module against the real test Postgres. Seed, per case, a trashed contact + its
   trash phones + (where relevant) a `contact_archived` event:
   - a `rejected` trash row → one `DISPOSITION` entry;
   - a `wrong_gender` trash row → one `DISPOSITION` entry;
   - an `archived_by_manager` row with `criteria_matched: ["age"]` → `ARCHIVE_CRITERIA`
     with `criteria == ("age",)`;
   - an `archived_by_manager` row with `full_ru`/`full_uz` text → `ARCHIVE_TEXT`;
   - an `archived_by_manager` row with NO event → `ARCHIVE_BARE`;
   - a `contact_returned_to_queue` event and a `no_answer` trash row → **absent** from the
     result (the owner's exclusion list);
   - three rows → returned OLDEST FIRST;
   - a `+`-prefixed trash phone matched by its bare digit key.
2. Run → **expect FAIL** (`AttributeError: … 'get_phone_history'`).
3. Implement; wire `PhoneHistoryReader` into the provider's `AnyOf`.
4. `uv run pytest tests/apps/call_bot/repositories/ -q` → green.
5. Commit: `feat(obzvon-add-dedup): T8 phone-keyed history query`

**DoD** — the eight cases above pass; the query issues ONE round-trip; the exclusion list is
enforced in SQL (not in Python), so a return-to-queue can never reach the screen.

**Risk / rollback** — a girl with many trash rows makes the list long; the RENDERER (T9)
owns the 4000-char trim, not the query. Rollback: one commit.

---

### T9 — The history renderer (ONE accordion, fully bilingual)

**Files**
- `apps/call_bot/features/trainee/templates/history.py` (NEW)
- `apps/call_bot/features/trainee/templates/__init__.py` (re-export)
- `tests/apps/call_bot/templates/test_history_templates.py` (NEW)

**Interface**
```python
HISTORY_MAX_CHARS: Final = 4000   # headroom under Telegram's 4096

class HistoryTemplates:
    @staticmethod
    def header() -> str: ...                       # «♻️ История» / «♻️ Tarix»
    @staticmethod
    def archive_prefix() -> str: ...               # «🗑 Архив» / «🗑 Arxiv»
    @staticmethod
    def criterion(code: str) -> str: ...           # age/cesarean/no_children

def render_history_block(entries: Sequence[HistoryEntry]) -> str:
    """Header line + ONE <blockquote expandable> holding every entry.

    Oldest first, a blank line between entries, dates bold via
    `format_day_month_year` on the Tashkent day. Drops OLDEST entries and
    prepends a literal `…` line inside the block when the assembled HTML would
    exceed HISTORY_MAX_CHARS. The caller MUST send with parse_mode="HTML".
    """
```

**Bilingual pairs to author** (LOCKED §13; the Uzbek matches the existing archive-flow
vocabulary `Yosh` / `Kesarcha` / `Bolalar yo'q` — same words, not a second dialect):

| key | RU | UZ |
|---|---|---|
| `header` | ♻️ История | ♻️ Tarix |
| `archive_prefix` | 🗑 Архив | 🗑 Arxiv |
| `criterion("age_out_of_range")` | 🗑 Архив: возраст | 🗑 Arxiv: yosh |
| `criterion("cesarean_too_many")` | 🗑 Архив: кесаревы | 🗑 Arxiv: kesarcha |
| `criterion("no_children")` | 🗑 Архив: нет детей | 🗑 Arxiv: bolalar yo'q |

**AMENDED at Execute (2026-07-31):** the first two keys were `age` / `cesarean` in the plan;
the codes actually persisted by `archive_flow._criteria_list` (line 343) are
`age_out_of_range` / `cesarean_too_many` / `no_children`. The renderer keys on the REAL codes
and degrades an unknown one to the bare «🗑 Архив» rather than printing a raw code.

**Reused, never retyped:** the two disposition labels come from
`DispositionTemplates.selected_text("rejected") / ("wrong_gender")` («👎 Не интересно» /
«👎 Qiziq emas», «👨 Мужчина» / «👨 Erkak»). The reason TEXT comes from the event's own
`full_ru`/`full_uz`, picked by `_lang_var` with a cross-language fallback (the
`format_full_text_block` pick logic re-stated in three lines — that module is
`apps/potential`-side and NOT importable from call_bot; the duplication is deliberate and
recorded here).

**Mandatory converter:** every stored reason crosses
`libs.telegram.markdown_html.md_to_telegram_html(text)` — **the DEFAULT single-argument
form only**, because `origin/main`'s copy of that module is
`def md_to_telegram_html(text: str) -> str` with NO `quote` kwarg (verified on
`origin/main`). Never hand-escape, never hand-build a tag (LOCKED §11).

**TDD steps**
1. Test module, RU branch first — assemble the owner's collapsed mockup byte-for-byte from
   the real production entry (contact 24067, 2026-07-28):
   ```
   ♻️ История
   <blockquote expandable><b>19 июня 2026</b> — 👎 Не интересно

   <b>28 июля 2026</b> — 🗑 Архив: у пациентки очень выраженный …</blockquote>
   ```
   Assert: exactly ONE `<blockquote expandable>` in the output; the header sits OUTSIDE it;
   a blank line separates entries; dates are `<b>`-wrapped.
2. UZ branch with `_lang_var.set("uz")`: header `♻️ Tarix`, month `iyun`/`iyul`,
   disposition `👎 Qiziq emas`, reason from `full_uz` — **no Russian character survives**
   (assert with a Cyrillic regex over the rendered block, since a half-Russian block is a
   defect, not a rough edge).
3. `**bold**` inside a reason renders as `<b>` (the converter is doing the work); a stray
   `<` in a reason comes out escaped and the block still parses.
4. Cross-language fallback: `full_uz == ""` under `uz` falls back to `full_ru`.
5. Criteria entries render one line each; `ARCHIVE_BARE` renders «🗑 Архив» alone.
6. Trim: 200 synthetic long entries → output ≤ 4000 chars, starts with the header, the
   block's first line is `…`, and the NEWEST entry survives.
7. Run → **expect FAIL** (module missing → `ImportError`).
8. Implement; re-export from `templates/__init__.py`.
9. `uv run pytest tests/apps/call_bot/templates/ tests/test_rule_guards_drift.py -q` → green.
   The bilingual drift-lock
   (`test_bilingual_templates_modules_have_uz_branch_test`) requires a test that both sets
   `_lang_var.set("uz")` AND names `HistoryTemplates` — step 2 satisfies it.
10. Commit: `feat(obzvon-add-dedup): T9 the one-accordion history block, RU + UZ`

**DoD** — the RU and UZ mockups in the hand-off `## SCREEN` section render byte-for-byte in
shape; the UZ-branch drift-lock is green; nothing is hand-escaped.

**Risk / rollback** — an over-long history could still exceed 4096 if a SINGLE entry is
enormous; the trim keeps at least the newest entry, which may then be truncated by
Telegram. Accepted (design G5 mitigation) — production's largest reason is ~330 chars.

---

### T10 — Session language field [P]

**Files**
- `apps/call_bot/repositories/redis_session.py`
- `apps/call_bot/features/trainee/handlers/start.py`
- `docs/system/apps/call/redis-keys.md` (the session-hash table gains the row — the doc
  edit ships HERE, not deferred to T20, because it documents this exact field)
- `tests/apps/call_bot/repositories/test_redis_session.py`, the /start handler tests

**Interface**
```python
_LANG_FIELD: Final[str] = "lang"

async def save_lang(self, telegram_id: int, lang: str) -> None: ...
async def get_lang(self, telegram_id: int) -> str:
    """`ru` | `uz`; defaults to `ru` for a session that predates this field."""
```

**TDD steps**
1. `test_redis_session.py`: round-trip `uz`; an absent field returns `"ru"`; an unexpected
   stored value collapses to `"ru"`.
2. Handler test: `/start` writes the caller's `current_lang()` into the session hash.
3. Run → **expect FAIL** (`AttributeError: … 'save_lang'`).
4. Implement; in `handle_cmd_start`, right beside the existing
   `save_current_contact_id(..., None)` / `save_adding_contact(..., False)` pair, add
   `await trainee_session.save_lang(telegram_id, current_lang())`
   (`current_lang` from `libs.core.i18n` — `LangMiddleware` has already set `_lang_var`
   for this update).
5. `uv run pytest tests/apps/call_bot/repositories/test_redis_session.py tests/apps/call_bot/features/trainee/handlers/ -q` → green.
6. Commit: `feat(obzvon-add-dedup): T10 store the trainee's UI language on the session`

**DoD** — `call:session:{tid}.lang` is written on every `/start`; readers default to `ru`;
the redis-keys spec row exists.

**Risk / rollback** — a holder who has not `/start`-ed since deploy gets ONE Russian-rendered
list repaint (design G11, consciously accepted; self-heals on his next `/start`).

---

### T11 — The post-phone screen decides by LIVE state

**Files**
- `apps/call_bot/services/add_contact_screen.py` (NEW)
- `apps/call_bot/providers/add_contact_screen.py` (NEW — auto-discovered, zero edits elsewhere)
- `apps/call_bot/features/trainee/templates/batch_list.py` (two NEW pairs)
- `apps/call_bot/features/trainee/handlers/add_contact.py` (slims to parse → decide → render)
- `apps/call_bot/repositories/contact_phone_repo.py` (DELETE `find_owner_by_phone`)
- `tests/apps/call_bot/services/test_add_contact_screen.py` (NEW),
  `tests/apps/call_bot/features/trainee/handlers/test_add_contact_phone_validation.py`,
  `tests/apps/call_bot/templates/…` (the batch_list UZ test)

**Interfaces**
```python
class AddScreenKind(StrEnum):
    CALL_IN_PROGRESS = "call_in_progress"
    OWN_POTENTIAL    = "own_potential"
    OTHER_POTENTIAL  = "other_potential"
    IN_PROGRAM       = "in_program"
    HISTORY          = "history"
    FREE             = "free"

@dataclass(frozen=True, slots=True)
class AddScreenDecision:
    kind: AddScreenKind
    text: str
    allow_create: bool

class AddContactScreenService:
    __slots__ = ("_call_state", "_history", "_live_cards")
    async def decide(
        self, adder_tid: int, parsed: ParsedPhone
    ) -> AddScreenDecision: ...
```
Deps (3, REQUEST scope): `LiveCardByDigitsReader`, `PhoneHistoryReader`, `RedisCallState`.

**Evaluation order — FIRST MATCH WINS** (LOCKED §2 + the owner's 2026-07-31 `in_program`
ruling):
1. `find_live_cards_by_digits([digits])` → newest card, or none → jump to 6.
2. **call in progress on THIS girl**: the card has `assigned_to` AND
   `RedisCallState.get_state(assigned_to, contact_id)` has `started_at` set,
   `result is None`, `before_call_error is None` → `CALL_IN_PROGRESS`,
   `allow_create=False`. (The per-CONTACT blob is the source. **Never**
   `call:calling:{tid}` — that key is per-MANAGER and cannot say WHICH girl.)
3. **potential-active** (`status in ("hot","warm") and pipeline_added_at is not None and
   assigned_to is not None` — the `contact_potential_repo` list predicate):
   owner == adder → `OWN_POTENTIAL` (existing `phone_own()`); else → `OTHER_POTENTIAL`
   (existing `phone_taken(pseudonym)`). Both `allow_create=False`.
4. `status == "in_program"` → `IN_PROGRAM`, NEW pair, `allow_create=False`.
5. `get_phone_history([digits])` non-empty → `HISTORY`, `allow_create=True`.
6. otherwise → `FREE`, existing `phone_free()`, `allow_create=True`. **The screen says
   NOTHING about the other manager** (owner ruling, verbatim in the hand-off).

**New template pairs** in `BatchListTemplates`:
```python
@staticmethod
def phone_call_in_progress(manager_name: str) -> str:
    return _t(
        ru=f"📞 Ей сейчас звонит {manager_name} — попробуй через пару минут",
        uz=(
            f"📞 Unga hozir {manager_name} qo'ng'iroq qilyapti"
            f" — bir necha daqiqadan keyin urinib ko'ring"
        ),
    )

@staticmethod
def phone_in_program() -> str:
    return _t(ru="✅ Она уже в программе", uz="✅ U allaqachon dasturda")
```

**Handler** — `on_phone_input` becomes: parse → (error branches unchanged) → delete the
user's message → `decision = await screen.decide(tid, parsed)` → `state.clear()` →
`edit_message` with `decision.text` and the keyboard `[◀ Отмена]` or
`[◀ Отмена] [➕ Создать анкету]` per `decision.allow_create`. The create-button URL is
UNCHANGED (`?phone={parsed.national}&country={parsed.iso}`). Logs
`add_contact_screen_decided` at INFO with `kind`, `contact_id`, `telegram_id`.
DI deps stay at 4 (`phone_repo` is replaced by `screen`) — under handlers.md §2's cap.

**TDD steps**
1. `test_add_contact_screen.py` — unit, `AsyncMock(spec=…)` per dep. Branch matrix,
   one test per row (one concept per test):
   - no live card, no history → `FREE`;
   - ownerless live card, no history → `FREE` (**the 2850-card class the INNER JOIN hid**);
   - live card in somebody's обзвон list, called, disposition set, no history → `FREE`
     (and assert the text does NOT contain any manager name);
   - card with `started_at` set / `result is None` → `CALL_IN_PROGRESS` with the holder's
     pseudonym in the text;
   - card with `started_at` set BUT `result` present → NOT call-in-progress;
   - card with `before_call_error` set → NOT call-in-progress;
   - `hot` + `pipeline_added_at` + owner == adder → `OWN_POTENTIAL`;
   - `hot` + `pipeline_added_at` + owner != adder → `OTHER_POTENTIAL(pseudonym)`;
   - `hot` + `pipeline_added_at IS NULL` → falls through (NOT potential-active);
   - `in_program` → `IN_PROGRAM`;
   - history non-empty → `HISTORY` with `allow_create=True`;
   - **ordering**: a card that is BOTH call-in-progress AND has history → `CALL_IN_PROGRESS`;
   - **status completeness drift-lock**: parametrize over every value of the 001 CHECK
     constraint (`new/assigned/called/warm/hot/blocked/archived/in_program`) and assert each
     resolves to a named kind — a NEW status added later fails HERE instead of being
     silently adopted (design G3).
2. Run → **expect FAIL** (module missing → `ImportError`).
3. Implement the service + provider + templates; slim the handler; DELETE
   `find_owner_by_phone` from the repo.
4. Handler test: a GE number and a mixed-format (`+995…` stored vs `995…` typed) number
   both reach the right branch through `MockTelegramBot`.
5. Add the UZ-branch assertions for the two new `BatchListTemplates` pairs.
6. `grep -rn "find_owner_by_phone" apps libs tests` → **empty**.
7. `uv run pytest tests/ -q` → green.
8. Commit: `feat(obzvon-add-dedup): T11 the screen branches on the girl's live state`

**DoD** — every branch renders its ruled text bilingually; the ownerless case answers
«✅ Номер свободен» and offers the create button; `find_owner_by_phone` no longer exists.

**Risk / rollback** — a wrong branch is a UX regression, not data loss (the SAVE is the real
guard, T15). Rollback: one commit; the handler's old path is a single revert.

---

### T12 — `phone_guard`: per-number advisory locks [P]

**Files**
- `libs/core/constants.py` (`PHONE_GUARD_LOCK_NS`)
- `libs/repositories/phone_guard.py` (NEW)
- `tests/libs/repositories/test_phone_guard.py` (NEW)

**Interface**
```python
"""Per-number transaction-scoped advisory locks — the save-side phone guard.

GLOBAL LOCK ORDER (pin — a deadlock is the only way to get this wrong): a site that
combines locks takes the ad-assignment lock FIRST (`AD_ASSIGN_ADVISORY_LOCK_KEY`), then
the digit locks in SORTED order. Sorted acquisition inside one site makes two concurrent
savers with overlapping numbers deadlock-free. `hashtext` collisions cost only a false
serialization — harmless at this volume.
"""

PHONE_GUARD_LOCK_NS: Final[int] = 778_866_002   # beside AD_ASSIGN_ADVISORY_LOCK_KEY

async def lock_phone_digits(
    conn: asyncpg.Connection, digits: Sequence[str]
) -> None:
    """Take `pg_advisory_xact_lock(NS, hashtext(d))` for each digit key, sorted."""
    for key in sorted(set(digits)):
        await conn.execute(
            "SELECT pg_advisory_xact_lock($1, hashtext($2))",
            PHONE_GUARD_LOCK_NS,
            key,
        )
```

**GROUND TRUTH (probed against the live test Postgres, 2026-07-31):**
`SELECT pg_typeof(hashtext('998901234567')), hashtext('998901234567')` → `integer | 2008756369`;
`BEGIN; SELECT pg_advisory_xact_lock(778866002, hashtext('998901234567')); ROLLBACK;` → OK.
The two-int form and `hashtext`'s integer return are verified, not recalled.

**TDD steps**
1. `test_phone_guard.py` against the real test Postgres:
   - **serialization**: txn A takes the lock on `"998900000001"` and holds it; txn B (a
     SECOND pooled connection) tries the same key inside `asyncio.timeout(0.5)` →
     `TimeoutError`; after A commits, B acquires immediately. (No `sleep` — the timeout IS
     the condition, per testing.md §14.)
   - **disjoint keys never block**: A holds `…001`, B takes `…002` with no wait.
   - **sorted acquisition**: assert the executed key ORDER by spying on a wrapper conn —
     or, simpler and equivalent, assert `lock_phone_digits` issues one statement per
     DISTINCT key in ascending order (`AsyncMock(spec=asyncpg.Connection)`,
     `execute.await_args_list`).
   - **empty input** issues no statement.
2. Run → **expect FAIL** (module missing → `ImportError`).
3. Implement.
4. `uv run pytest tests/libs/repositories/test_phone_guard.py -q` → green.
5. Commit: `feat(obzvon-add-dedup): T12 per-number advisory phone locks`

**DoD** — two concurrent transactions writing the SAME number serialize; different numbers
do not; the lock-order rule is in the module docstring where the next author will find it.

**Risk / rollback** — a lock held across an external call would stall the pool; the guard is
used ONLY inside the save transaction, which makes no external calls (postgres-patterns §6).
Rollback: one commit.

---

### T13 — Promote `batch_cleanup` to `libs/` (PURE MOVE) [P]

**Why:** `apps/call_bot` becomes its 2nd consuming project → PLACE rule 2 makes `libs/` the
only legal home (cross-project imports are forbidden).

**Files**
- `apps/potential/services/batch_cleanup.py` → `libs/repositories/batch_cleanup.py`
- every importer (enumerated by the grep in step 1)
- `.claude/skills/dry/cards-libs-repositories.md` (NEW shard — see T20; the CARD ships with
  the move per dry SKILL §1, so author it HERE and link it from SKILL.md §4 in the same commit)

**TDD steps**
1. **Relocation path-grep FIRST** (dev-plan §3 — undercounted repoints are the top cause of
   a red Execute). Run and paste the output into the commit body:
   ```
   grep -rn "batch_cleanup\|remove_contact_from_all_batches" \
     --include=*.py --include=*.md --include=*.yml --include=*.yaml \
     --include=.gitignore --include=.dockerignore . | grep -v __pycache__
   ```
   Known at Plan time: the module itself · `return_flow.py:814` ·
   `docs/system/dry-symbols/potential.md:860` (a GENERATED index — regenerate, never
   hand-edit) · the potential test(s) that import it. EVERY hit gets a repoint line.
2. `git mv` the file; repoint every import to `libs.repositories.batch_cleanup`; update the
   module docstring's two path references (`call_bot/repositories/redis_session.py` stays
   correct as prose).
3. Prove it is a pure move: run `/prove-pure-move` and paste its verdict into the commit body.
4. `uv run pytest tests/ -q` → green (identical count to before the move).
5. Regenerate the symbol index if the project has a generator step for it
   (`tooling/dry/check.sh` reports drift; follow its instruction — do not hand-edit).
6. Commit: `refactor(obzvon-add-dedup): T13 promote batch_cleanup to libs (PLACE rule 2)`

**DoD** — `grep -rn "apps.potential.services.batch_cleanup" .` → empty; `/prove-pure-move`
green; suite green with an unchanged test count.

**Risk / rollback** — a missed importer is an `ImportError` at collection, caught by step 4.
Rollback: `git revert`.

**PORT** — `libs/repositories/` exists on `main`; the new file ports as-is. The
`return_flow.py` repoint is `apps/potential` → NOT PORTED (main's return_flow keeps its own
import; the moved module simply gains a second home there — see T21's note).

---

### T14 — Take-and-replace (silent)

**Files**
- `apps/call_bot/services/take_replace_service.py` (NEW — service + the module-level
  fire-and-forget wrapper + its drain, per C-6)
- `apps/call_bot/providers/take_replace.py` (NEW)
- `tests/mock_server/client.py` (`_drain_all_renders` += the new drain)
- `tests/apps/call_bot/services/test_take_replace_service.py` (NEW)

**Interface**
```python
class TakeReplaceService:
    __slots__ = ("_batch", "_bot", "_call_state", "_redis", "_session", "_settings")

    async def run(self, previous_holder: int, contact_id: int) -> None: ...
    async def strip_now(self, holder: int, contact_id: int) -> None:
        """The SYNCHRONOUS half — used for a self-adopt so the adopting
        manager's own list re-render cannot race the strip."""

_pending: set[asyncio.Task[None]] = set()

def fire_and_forget_take_replace(
    service: TakeReplaceService, previous_holder: int, contact_id: int
) -> None: ...
async def drain_pending_take_replace() -> None: ...
```

**Task body, in order** (design §4.9):
1. `remove_contact_from_all_batches(redis, contact_id)` — the promoted helper (T13). ALL
   sessions are swept, so stale copies of her id die too.
2. If the holder's `get_current_contact_id == contact_id` → `save_current_contact_id(None)`
   (otherwise behaviour capture keeps stamping her id onto his events — hand-off gotcha).
3. Top-up: if the holder's batch is shorter than `BATCH_SIZE`, `assign_batch(holder, 1,
   after_id=holder_cursor)` with the wrap-to-0 retry (the `resume_batch` pattern,
   `batch_service.py:207-210`); append the picked card and `save_batch` with the advanced
   cursor. `assign_batch` never returns fresh ad leads (mig 016 gate b), so
   `batch_ad_fresh` is untouched. Nothing picked → the list stays one shorter; **never an
   error toward the adopting manager** (LOCKED §4).
4. Repaint, guarded — ONLY when ALL THREE hold: holder's `active_tab == "obzvon"` AND
   `get_adding_contact(holder)` is False AND (after step 2) `current_contact_id is None`.
   Otherwise the Redis fix alone is correct and his next interaction repaints; repainting
   mid-flow would destroy his prompt (design G6). The render sets
   `_lang_var.set(await session.get_lang(holder))` — the
   `webhook_card_renderer.py:115` precedent for rendering on behalf of ANOTHER manager.
5. `take_replace_started` / `take_replace_completed` at INFO with `manager_id`,
   `contact_id`, `replaced`/`exhausted` counts.

Failure supervision: `fire_and_forget_take_replace` keeps a strong-ref set and a
`add_done_callback` that `logger.error("take_replace_failed", …)` — design §18: ANY failure
after the committed adopt pages the error topic. The girl's DB state is already correct and
the holder's screen self-heals on his next tap.

**The previous holder is TOLD NOTHING** — no toast, no message (LOCKED §3).

**TDD steps**
1. Unit tests with `AsyncMock(spec=…)` deps + `fakeredis`:
   - strip: the id leaves the holder's Redis batch;
   - `current_contact_id` cleared when it pointed at her; left alone when it pointed
     elsewhere;
   - top-up appends exactly ONE card and advances the cursor;
   - wrap-around: `assign_batch(after_id=cursor)` empty → retried with `after_id=0`;
   - exhausted: both calls empty → list one shorter, NO exception, `exhausted=1` logged;
   - repaint guard ×3: `active_tab != "obzvon"` / `adding_contact` set /
     `current_contact_id` still set → NO render call;
   - holder language: session `lang == "uz"` → the render runs with `_lang_var == "uz"`;
     absent field → `"ru"`;
   - `strip_now` is awaited (not backgrounded) and completes before `run` returns;
   - a failing step inside the background task fires `take_replace_failed` at ERROR.
2. Run → **expect FAIL** (module missing → `ImportError`).
3. Implement service + provider + the fire-and-forget wrapper.
4. Add to `tests/mock_server/client.py::_drain_all_renders`:
   `from apps.call_bot.services.take_replace_service import drain_pending_take_replace`
   and `await drain_pending_take_replace()`.
5. `uv run pytest tests/apps/call_bot/services/test_take_replace_service.py tests/test_rule_guards_drift.py -q`
   → green (`test_fire_and_forget_render_modules_are_drained` must stay green — it greps for
   the module STEM `take_replace_service` inside `client.py`).
6. Commit: `feat(obzvon-add-dedup): T14 silent take-and-replace with a dealt replacement`

**DoD** — a taken girl leaves the previous holder's list, his open card of her closes to the
list, one fresh card is dealt when the batch has one, he is told nothing, and every failure
after the commit reaches the error topic.

**Risk / rollback** — the repaint runs for a DIFFERENT manager; the three guards are what
keep it from destroying his in-flight prompt. Rollback: one commit (the adopt keeps working;
only the holder's screen goes stale until his next tap).

---

### T15 — The save becomes the guard: adopt-vs-insert in ONE transaction

**This is the phase's load-bearing task.** The screen (T11) is UX; this is the guard.

**Files**
- `apps/call_bot/services/manual_add_service.py` (NEW — the create/adopt use case)
- `apps/call_bot/services/adopt.py` (NEW — pure helpers, keeps the service under the caps)
- `apps/call_bot/services/contact_form_service.py` (create path REMOVED; three deps dropped)
- `apps/call_bot/repositories/contact_repo.py` (`get_for_update_on_conn`,
  `update_fields_on_conn`, `mark_adopted_on_conn` — **appended at the END of the file**, C-10)
- `apps/call_bot/repositories/protocols.py` (`ContactAdopter`)
- `apps/call_bot/errors.py` (`ManualAddRefused`, `ManualAddRefusalCode`)
- `apps/call_bot/providers/manual_add.py` (NEW), `apps/call_bot/providers/contact_form.py`
- `apps/call_bot/api/routes/webapp/contact.py` (409 mapping)
- `webapp/src/i18n.js` (four refusal texts), `webapp/src/mount-form.js` (the 409 branch)
- tests: `tests/apps/call_bot/services/test_manual_add_service.py` (NEW),
  `tests/apps/call_bot/services/test_adopt_helpers.py` (NEW),
  `tests/apps/call_bot/api/webapp/test_contact.py`,
  `tests/apps/call_bot/services/test_contact_form_service.py`,
  `tests/apps/call_bot/services/test_contact_form_pipeline_integration.py`,
  `tests/apps/call_bot/providers/test_providers.py`,
  `tests/apps/call_bot/services/test_protocols.py`, `webapp/tests/…`

**Interfaces**
```python
class ManualAddRefusalCode(StrEnum):
    TWO_CARDS        = "two_cards"
    TAKEN            = "taken"
    CALL_IN_PROGRESS = "call_in_progress"
    IN_PROGRAM       = "in_program"

class ManualAddRefused(UserError):
    def __init__(
        self, code: ManualAddRefusalCode, *, manager_name: str | None = None
    ) -> None:
        self.code = code
        self.manager_name = manager_name
        super().__init__(f"manual add refused: {code.value}")   # PII-free

@dataclass(frozen=True, slots=True)
class CreateOutcome:
    contact_id: int
    adopted: bool
    previous_holder: int | None

class ManualAddService:                       # implements services.protocols.ContactCreator
    __slots__ = (
        "_call_state", "_contacts", "_gate", "_phones",
        "_pipeline_entry", "_pool", "_take_replace",
    )
    async def create_contact(self, *, telegram_id: int, name: str, ..., phones) -> CreateOutcome: ...
```
Seven constructor deps — under `max-args = 8`, **no `# noqa: PLR0913`**.

Pure helpers in `adopt.py` (all sync, all unit-tested in isolation):
```python
def merged_fields(form: Mapping[str, object], existing: Contact) -> dict[str, object]:
    """Form value when it is not None, else KEEP the existing one."""

def merge_phones(
    existing: Sequence[ContactPhone], entered: Sequence[PhoneUpdate], *, cap: int
) -> MergedPhones:
    """Existing rows first (flags kept), then entered numbers not already present
    BY DIGIT KEY in form order, trimmed to `cap`. Exactly one ⭐ survives:
    the manager's marked number if it survived the trim, else the first Uzbek
    number, else the first existing primary. Then the ⭐-on-Uzbek invariant over
    the MERGED set. `dropped` counts the silently discarded surplus."""

@dataclass(frozen=True, slots=True)
class MergedPhones:
    rows: list[PhoneRow]
    has_uz_phone: bool     # computed from the KEPT set, AFTER the trim
    dropped: int
```

**The transaction** (design §4.7, in order):
1. `normalize_phones(phones)` — cap 10, fail-fast BEFORE the transaction (unchanged shape).
2. `async with pool.acquire() as conn, conn.transaction():`
   a. `lock_phone_digits(conn, digit_keys)` — sorted (T12).
   b. `find_live_cards_by_digits_on_conn(conn, digit_keys)` → distinct contact ids.
   c. **≥2 distinct ids** → `raise ManualAddRefused(TWO_CARDS)` — automatic merging of two
      people is forbidden, it destroys data.
   d. **exactly 1 id** → `get_for_update_on_conn` (`SELECT … FOR UPDATE`), then
      RE-EVALUATE every refusal branch IN-TRANSACTION (the screen is UX; this is the guard —
      race-proof by re-checking):
      - call in progress → `ManualAddRefused(CALL_IN_PROGRESS)`;
      - `status == "in_program"` → `ManualAddRefused(IN_PROGRAM)` (without this the save
        would adopt her back to `hot` and silently pull her OUT of the program — the live
        24241 case);
      - potential-active with ANOTHER owner → `ManualAddRefused(TAKEN, manager_name=…)`;
      - potential-active with the ADDER as owner → plain field update + phone merge, NO
        pipeline event, NO status flip (this also makes a webapp double-submit idempotent);
      - otherwise **ADOPT**:
        * `previous_holder := row.assigned_to` (may equal the adder — a self-adopt strips
          his own list too);
        * fields: `merged_fields(...)` → `update_fields_on_conn`; then
          `mark_adopted_on_conn` writes the fixed set `status='hot'`,
          `assigned_to=<adder>`, `assigned_at=now()`, `disposition='manually_added'`,
          `disposition_at=now()`, `disposition_by=<adder>`, `noanswer_streak=0`,
          `last_call_status=NULL`, `available_from=NULL`;
        * phones: `merge_phones(existing, entered, cap=10)` → `replace_phones_on_conn`
          (the mig-014 RPC digit-dedups again as a belt); `dropped > 0` →
          `logger.info("manual_add_phones_trimmed", dropped=…)`, **no refusal, no message**
          (LOCKED §20);
        * `has_uz_phone` from `MergedPhones.has_uz_phone` (the KEPT set — a girl who keeps
          an Uzbek number and is adopted with a Georgian one must NOT lose обзвон
          eligibility);
        * `PipelineRecorder.record_on_conn(disposition="manually_added", source="webapp")`
          — the same event+marker pair as the create path.
   e. **0 ids** → `find_trashed_by_digits_on_conn` → hit:
      `logger.info("manual_add_trash_resurfaced", trashed_contact_id=…)` and FALL THROUGH
      to the existing plain-INSERT path (a trashed number gets a NEW card; the trash row is
      never restored — LOCKED §10, the `ad_lead_trash_resurfaced` precedent at
      `libs/ad_intake/service.py:148-153`); no hit → plain INSERT.
3. Post-commit, in this order: `fire_and_forget_recompute(gate, telegram_id)` (existing —
   the adopt path enters the roster and must re-lock the gate exactly like create) → if
   `previous_holder == telegram_id`: `await take_replace.strip_now(...)` SYNCHRONOUSLY, then
   background the top-up; elif `previous_holder is not None`:
   `fire_and_forget_take_replace(...)`.

**Endpoint** (`contact.py`) — add ONE `except` arm and read `.contact_id`:
```python
except ManualAddRefused as e:
    if e.code is ManualAddRefusalCode.TWO_CARDS:
        logger.error(
            "manual_add_phone_conflict", user_id=user.id, contact_ids=e.contact_ids
        )
    raise HTTPException(status_code=409, detail=e.code.value) from None
```
(`detail` is a CODE, never prose — fastapi-patterns Pattern 4.) `TWO_CARDS` carries the two
ids so the error topic shows them (LOCKED §8).

**Webapp** — `i18n.js` gains a `SAVE_REFUSALS` map keyed by the four codes:

| code | RU | UZ |
|---|---|---|
| `two_cards` | ⚠️ Номера ведут на две разные анкеты. Передал разработчику — он разберётся | ⚠️ Raqamlar ikki xil anketaga olib boradi. Dasturchiga yubordim — u hal qiladi |
| `taken` | ⚠️ Закреплён за другим менеджером | ⚠️ Boshqa menejerga biriktirilgan |
| `call_in_progress` | 📞 Ей сейчас звонят — попробуй через пару минут | 📞 Unga hozir qo'ng'iroq qilishyapti — bir necha daqiqadan keyin urinib ko'ring |
| `in_program` | ✅ Она уже в программе | ✅ U allaqachon dasturda |

`mount-form.js` gains, beside the existing 422 branch:
```javascript
if (err instanceof ApiError && err.status === 409) {
  message = SAVE_REFUSALS[err.detail]?.[lang] ?? message;
}
```
(The bot-screen wordings are reused verbatim where they exist; `taken`/`call_in_progress`
drop the manager name because the save has no place to render one.)

**TDD steps**
1. `test_adopt_helpers.py` — pure, fast, exhaustive (this is where `test-quality`'s advice
   lands):
   - `merged_fields`: a None form field KEEPS the existing value; a present one overwrites;
     an existing None + form None stays None;
   - `merge_phones`: existing kept in order → entered appended → duplicate BY DIGIT KEY
     (`+998…` vs `998…`) is NOT appended twice;
   - ⭐ precedence, three cases: manager's ⭐ survived the trim → it wins; it was trimmed →
     first Uzbek wins; no Uzbek at all → the first existing primary wins;
   - exactly one `is_primary` in EVERY case (parametrized invariant);
   - cap: 8 existing + 5 entered → 10 rows, `dropped == 3`, existing all present;
   - `has_uz_phone`: existing UZ + entered GE → **True**; existing GE only + entered GE →
     False.
2. `test_manual_add_service.py` — integration against the real test Postgres (the
   transaction and `FOR UPDATE` are the point; mocks would prove nothing):
   - plain INSERT when nothing matches (the existing behaviour, unchanged);
   - adopt an OWNERLESS card → same contact id, `status='hot'`, `assigned_to=<adder>`,
     `disposition='manually_added'`, an `added_to_pipeline` event + `pipeline_added_at`;
   - adopt a card held by ANOTHER manager (обзвон family) → adopted, `previous_holder` is
     that manager;
   - adopt merges phones and keeps the existing ones (assert the DB rows);
   - **two entered numbers on two different cards → `ManualAddRefused(TWO_CARDS)` and
     NOTHING is written** (assert the contact count is unchanged);
   - in-txn re-evaluation, one test each: `in_program` → refused; potential-active other
     owner → refused; call-in-progress → refused;
   - adder's OWN potential-active card → fields updated, phones merged, **no second
     `added_to_pipeline` event** (double-submit idempotence);
   - trashed number → a NEW contact id, the trash row untouched,
     `manual_add_trash_resurfaced` logged;
   - **concurrency**: two `asyncio.gather`-ed saves of the SAME number against two pooled
     connections → exactly ONE live contact holds it afterwards; the loser either adopts or
     refuses, never twins.
3. Run each → **expect FAIL** (module missing → `ImportError`; then, once the module
   exists, each behavioural assertion in turn).
4. Implement: helpers → repo methods (APPENDED at the end of `contact_repo.py`) →
   Protocol → service → providers → endpoint → webapp.
5. Update the existing tests the split touches: `test_contact_form_service.py` and
   `test_contact_form_pipeline_integration.py` lose their create cases (they move to
   `test_manual_add_service.py`); `test_providers.py` and `test_protocols.py` learn the new
   provider key.
6. `uv run pytest tests/ -q` and `node --test webapp/tests/` → green.
7. Commit: `feat(obzvon-add-dedup): T15 the save adopts instead of duplicating`

**DoD** — every one of the 12 behaviours above is proven by a test; the concurrency case is
green; `ContactFormService.__init__` is at 5 deps and `ManualAddService.__init__` at 7 —
**zero new `# noqa`** (verify with
`uv run pytest tests/tooling/dry/test_size_ratchets.py -q`).

**Risk / rollback** — this task changes what the create endpoint DOES. The blast radius is
one endpoint and one service; every refusal is a 409 the webapp names. Rollback: revert the
commit — the endpoint returns to the old always-INSERT behaviour and the twins come back.
**Irreversible-action flag:** none — the adopt is an UPDATE of an existing row inside a
transaction; nothing is deleted anywhere in this task.

---

### T16 — The edit path guarded + ad intake locked + THE invariant test

**Files**
- `apps/call_bot/services/contact_form_service.py` (`update_form`)
- `apps/call_bot/api/routes/webapp/form.py` (409 mapping)
- `libs/ad_intake/service.py` (the digit lock, in the pinned order)
- `tests/apps/call_bot/services/test_phone_guard_invariant.py` (NEW — **the** guard test)
- `tests/apps/call_bot/api/webapp/test_form.py`, `tests/libs/ad_intake/…`

**`update_form` change** (design §4.8):
after the access check + `normalize_phones`, the field update AND `replace_phones` move into
ONE transaction (today they are two separate pool calls — a latent atomicity gap this closes)
that first takes `lock_phone_digits(conn, digit_keys)` (sorted) and runs
`find_live_cards_by_digits_on_conn` **EXCLUDING this contact_id**; any hit →
`ManualAddRefused(TWO_CARDS)` + `logger.error("form_edit_phone_conflict",
contact_ids=[this, other])` → 409 → the SAME §8 message.
**REPLACE semantics are KEPT** — the form is prefilled with the current numbers and the
manager may be deleting a wrong one on purpose. Do NOT unify with the adopt-merge
(hand-off gotcha; merging here would make deletion impossible).

**Ad intake** — `libs/ad_intake/service.py::submit` adds
`await lock_phone_digits(conn, [phone])` IMMEDIATELY AFTER
`lock_ad_assignment_on_conn(conn)` (the pinned global order), making its check-then-act
dedup race-safe against a concurrent manual add of the same number.

**THE invariant test** — `test_phone_guard_invariant.py`, against the real test Postgres:
```python
async def test_no_digit_key_lives_on_two_live_contacts(...) -> None:
    """Drive ALL THREE writers through a scenario matrix and assert the invariant."""
```
- writer 1 — `ManualAddService.create_contact` (both the INSERT and the ADOPT arms);
- writer 2 — `ContactFormService.update_form` (a legal edit, and the refused one);
- writer 3 — `IntakeService.submit` (ad intake);
- after each scenario, the invariant query must return zero rows:
  ```sql
  SELECT regexp_replace(phone,'\D','','g') AS d, count(DISTINCT contact_id) AS n
  FROM call_bot.contact_phones GROUP BY 1 HAVING count(DISTINCT contact_id) > 1
  ```
- plus a CONCURRENCY case: manual add and ad intake submitting the same number
  simultaneously → one live card, no twin.

**TDD steps**
1. Write `test_phone_guard_invariant.py` FIRST and run it → **expect FAIL** on the
   `update_form` scenario (a manager typing another live card's number succeeds today —
   `contact_form_service.py:158` validates format and ownership of the CARD, nothing else)
   and on the concurrency case.
2. Implement the `update_form` transaction + guard, the endpoint 409 arm, the ad-intake lock.
3. Re-run → **expect PASS** on every scenario.
4. `test_form.py`: 409 + `detail == "two_cards"`; a legal edit that DELETES a number still
   succeeds (REPLACE semantics kept); the field write and the phone write are atomic (force
   a failure in the phone write and assert the fields did not change).
5. `uv run pytest tests/ -q` → green.
6. Commit: `feat(obzvon-add-dedup): T16 close the edit + intake mouths; invariant proven`

**DoD** — the invariant test drives all three writers and is green; a manager can no longer
type another live card's number into his own form; ad intake takes both locks in the pinned
order.

**Risk / rollback** — `update_form` moving to one transaction changes its failure mode from
"fields saved, phones not" to "nothing saved" — that is the FIX, not a regression.
Rollback: one commit.

---

### T17 — Drop the four one-per-life locks + the domain check [P after T1]

**Files**
- `db/migrations/potential/006_drop_one_per_life_locks.sql` (NEW — **ports**, it is `db/**`)
- `apps/potential/services/finalization_guard.py` (NEW — MASTER-ONLY)
- `apps/potential/services/callback_service.py`, `archive_service.py`, `finale_service.py`
- `apps/potential/repositories/candidate_events_repo.py` (docstring correction)
- `tests/apps/potential/services/test_finalization_guard.py` (NEW), the three service tests,
  `tests/libs/test_migrate_fresh_db.py`, a new
  `tests/apps/potential/repositories/test_migration_006_locks_dropped.py`

**Interfaces**
```sql
-- db/migrations/potential/006_drop_one_per_life_locks.sql
-- The four «one decision per girl's life» unique indexes are DROPPED (owner
-- 2026-07-30). Reality contradicts them: a girl enters Потенциальные, falls
-- through, returns to обзвон, is called again and enters again. Their real job —
-- refusing a stale-button double-tap — moves into the service layer as a domain
-- check ("has this terminal event already happened AFTER the girl's LAST
-- added_to_pipeline?"), which a unique index cannot express.
DROP INDEX IF EXISTS call_bot.idx_unique_contact_joined_program;
DROP INDEX IF EXISTS call_bot.idx_unique_contact_archived;
DROP INDEX IF EXISTS call_bot.idx_unique_contact_not_joined_program;
DROP INDEX IF EXISTS call_bot.idx_unique_contact_returned_to_queue;
```

```python
class FinalizationRepeatError(PotentialError): ...

def ensure_no_terminal_since_last_entry(
    events: Sequence[CandidateEvent], *, event_type: EventType, contact_id: int
) -> None:
    """Refuse a terminal event that already happened AFTER the girl's LAST
    `added_to_pipeline`. No `added_to_pipeline` at all ⇒ ANY prior row counts.
    That distinguishes a stale-button double-tap (refused) from a legitimate
    second lap through Потенциальные (allowed) — the owner's §15 rule."""
```

**Consumers — all three index-dependents** (dropping the locks without re-guarding ALL of
them would let a finale double-tap double-write, not only a return):
- `ReturnToQueueService.return_to_queue`: the event fetch MOVES INSIDE the transaction,
  after a `SELECT … FOR UPDATE` on the contact row (closes the check-then-act window the
  index used to close — design G4); a guard failure maps to the existing
  `CallbackAlreadyReturned`.
- `ArchiveService.archive_contact`: gains an `EventReader` fetch inside its txn (its
  `move_to_trash` already row-locks); maps to `ArchiveWriteError("contact already archived")`.
- `FinaleService`: the same check for BOTH `contact_joined_program` and
  `contact_not_joined_program`; maps to its existing precondition error.

The three `asyncpg.UniqueViolationError` catches STAY (belt for OTHER unique indexes;
unreachable for the four dropped ones). `add_to_pipeline_on_conn`'s docstring claim
(«a partial UNIQUE index guarantees at most ONE such event per contact») is CORRECTED in the
same commit — a decision-reversal sweep, `candidate_events_repo.py:165-168`.

**TDD steps**
1. `test_finalization_guard.py` — pure unit:
   - Zamira's shape (entered · returned · entered · returned) → the SECOND return is
     ALLOWED;
   - a stale double-tap (entered · returned · returned) → `FinalizationRepeatError`;
   - no `added_to_pipeline` at all + a prior terminal row → refused;
   - a terminal row of a DIFFERENT `event_type` → allowed.
2. `test_migration_006_locks_dropped.py`: none of the four index names is in `pg_indexes`
   after migrations. Run → **expect FAIL**. *RED PROVEN at Plan time:* the migrated template
   DB lists all four (`idx_unique_contact_archived`, `_joined_program`,
   `_not_joined_program`, `_returned_to_queue`), and a second
   `contact_returned_to_queue` INSERT raises
   `duplicate key value violates unique constraint "idx_unique_contact_returned_to_queue"`.
3. Add the migration; add the guard module; wire the three services + their error mapping.
4. Service tests: a second legitimate lap now COMMITS; a double-tap raises the right
   per-service error; `finalization_repeat_refused` logged at INFO.
5. Bump `test_migrate_fresh_db.py` → `assert applied == 54`.
6. `uv run pytest tests/ -q` → green.
7. Commit: `feat(obzvon-add-dedup): T17 drop the one-per-life locks, guard in the service`

**DoD** — the four indexes are gone; a girl's second lap through Потенциальные commits; a
stale double-tap is still refused by all three services.

**Risk / rollback** — **accepted, owner-visible (design G8):** production runs the OLD
potential code and loses the index protection at the 006 deploy, with no domain check until
the big-bang. The residual exposure is a same-manager double-tap, absorbed by prod's
`ThrottleMiddleware` (1s key hold) + `events_isolation` (serialized second press).
Rollback: a NEW migration recreating the four indexes (never an edit of 006) — but note
that recreating them would then FAIL if job B or a real second lap has already written a
duplicate, which is exactly why the drop is ordered BEFORE the data jobs.

---

### T18 — Return-flow failure parity (§16–§18) — MASTER-ONLY

**Files**
- `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py`
- `apps/potential/features/potential_pipeline/handlers/archive/archive_flow.py`
- `apps/potential/features/potential_pipeline/templates/callback_flow.py` (the NEW pair, C-1)
- `tests/apps/potential/features/potential_pipeline/handlers/…` (both flows),
  `tests/apps/potential/features/potential_pipeline/templates/test_callback_flow_templates_bilingual.py`

**Changes** (design §4.12):
1. `_return_and_render`'s `CallbackAlreadyReturned` branch STOPS falling through to the
   success path (today it logs INFO and then runs the whole success tail — the toast, the
   screen deletion, the batch strip and the list re-post — so the screen LIES about a girl
   who never moved). It now: answers a refusal toast with `show_alert=False`, keeps every
   screen, re-renders the card, and returns.
2. The `CallbackQueueWriteError` branch gains archive-parity: toast + card re-fetch +
   `fire_and_forget_card_render` (today it returns without repainting).
3. `show_alert=True → False` on BOTH failure toasts —
   `return_flow.py:801` and `archive_flow.py:905` (LOCKED §17; also what
   `.claude/rules/middleware.md` §5 already mandates for a denied callback).
4. §18: the post-commit tail of BOTH helpers (`delete_messages` → batch cleanup → list
   re-fetch → `repost_list_fresh` → anchor) is wrapped in `try/except` →
   `logger.exception("return_post_commit_failed" / "archive_post_commit_failed")` → error
   topic. The DB write is committed; the manager sees a ghost only until his next list open.
   Narrow the catch to the transient/infra set (`TelegramAPIError`, `RedisError`,
   `asyncpg.PostgresError`) — bugs must still propagate.
5. NEW `CallbackFlowTemplates.popup_already_returned()`:
   `_t(ru="⚠️ Уже вернулась в обзвон", uz="⚠️ Allaqachon qo'ng'iroqqa qaytgan")`.

**TDD steps**
1. Handler tests, one per behaviour:
   - `CallbackAlreadyReturned` → the confirmation screens SURVIVE, the card is re-rendered,
     the list is NOT re-posted, the toast is the new pair with `show_alert=False`;
   - `CallbackQueueWriteError` → toast + card re-render (assert
     `fire_and_forget_card_render` was called);
   - both failure toasts assert `show_alert=False` via the tracker
     (`bot.get_callback_answers()[-1].data.get("show_alert")`);
   - a post-commit `RedisError` → `return_post_commit_failed` at ERROR and the handler
     still returns cleanly; same for archive.
2. Add the UZ-branch case for `popup_already_returned` to the callback-flow bilingual test.
3. Run → **expect FAIL** on every one (today the already-returned branch falls through and
   both toasts are modal).
4. Implement.
5. `uv run pytest tests/apps/potential/ -q` → green.
6. Commit: `fix(obzvon-add-dedup): T18 the return flow tells the truth when it fails`

**DoD** — on any failure the return keeps the card on screen, re-renders it, does NOT
navigate to the list, does NOT delete the confirmation screens, and pages the error topic;
both failure toasts are self-dismissing.

**PORT** — ❌ **NOT PORTED** (`apps/potential`, master-only until the big-bang).

---

### T19 — E2E scenarios (mock server)

**Files** — `tests/apps/call_bot/scenarios/test_add_dedup_e2e.py` (NEW)

**Scenarios** (each `pytestmark = [pytest.mark.asyncio(loop_scope="session"),
pytest.mark.timeout(30)]` at module level, testing.md §19; NO `xdist_group`):
1. **happy path** — `/start` → ➕ Добавить анкету → a free number → «✅ Номер свободен» with
   both buttons → the create endpoint → a new contact + the list re-rendered.
2. **adopt from a holder** — girl sits in manager B's обзвон batch; manager A adds her → the
   screen says «✅ Номер свободен» (nothing about B) → save adopts → A owns her, B's Redis
   batch no longer contains her, B's list is one card longer or equal (a replacement dealt),
   B received NO message.
3. **history screen** — a girl with one `rejected` trash row and one archive-with-text →
   the block renders inside one accordion with both entries, oldest first.
4. **Georgian number end-to-end** — `+995 571 07 85 22` passes the screen and the save
   (Aynura's live case).
5. **two cards refusal** — two entered numbers on two different live cards → 409, the error
   log fired, no contact created.

**TDD steps**
1. Write the scenarios → run → **expect FAIL** (the current tree dead-ends on scenario 2
   and refuses scenario 4).
2. They should pass once T11 + T15 + T16 are in; fix whatever they surface.
3. `uv run pytest tests/apps/call_bot/scenarios/ -q` → green, then `uv run pytest tests/ -q`.
4. Commit: `test(obzvon-add-dedup): T19 end-to-end scenarios for the new add flow`

**DoD** — five scenarios green through the real dispatcher, real middleware, real services,
real Postgres and fakeredis; only the external boundaries are mocked (testing.md §18).

---

### T20 — Knowledge sync (the MANDATORY gate)

Each artifact below names the harden-skill template that governs it. Read the template IN
FULL and run its self-review gate before writing — a bare "sync the docs" step is a
placeholder (proven fix-3 `3bce22c0`).

| Artifact | Template | What changes |
|---|---|---|
| `docs/system/apps/call/add-contact.md` | `.claude/skills/harden-skill/spec-template.md` | The «Ownership» section is REWRITTEN: the six branches + `in_program`, the decision service, the save-side guard, the history block. The `find_owner_by_phone` row (line 13) and its flow step (line 35, 39) are replaced by `AddContactScreenService.decide`. |
| `docs/system/apps/call/contact-phones.md` | `spec-template.md` | Cap 10; the two digit expression indexes; adopt-merge semantics vs edit-REPLACE semantics; the GE row; the three guarded writers. |
| `docs/system/apps/call/redis-keys.md` | `spec-template.md` | (already carries the `lang` row from T10 — verify, do not duplicate) |
| `ai/surfaces/qa-assistant/call/skills/call-add-contact/SKILL.md` | `.claude/skills/harden-skill/user-template.md` | The manager-facing behaviour: what each screen says and what happens on save. ZERO technical tokens (drift-locked). |
| `.claude/skills/dry/cards-libs-repositories.md` (NEW) | dry SKILL §1 card format | Cards for `libs.repositories.phone_guard` and `libs.repositories.batch_cleanup` (the `batch_cleanup` card ships in T13's commit; this task adds `phone_guard`'s and completes the shard). |
| `.claude/skills/dry/SKILL.md` §4 | dry SKILL §4 | One link line for the new shard. |

**Gates to satisfy**
- The new shard opens with an H1 + a `## Contents` list naming each card key in backticks,
  is ≤250 lines, and is linked from SKILL.md §4 — drift-locked by
  `tests/tooling/dry/test_dry_skill.py` and the house cap
  `tests/test_skill_size_drift.py::test_skill_and_command_files_within_house_cap`.
- Each card carries its `**Card scope:** paths … · verified <short-sha>` line
  (`tooling/dry/cards_freshness.py`).
- The spec files stay English-only except full RU«…»/UZ«…» verbatim pairs (spec-template
  hard rule 2).

**TDD steps**
1. `uv run pytest tests/tooling/dry/ tests/test_skill_size_drift.py -q` BEFORE the edit —
   record the baseline.
2. Write each artifact; re-run the same command → green.
3. `uv run pytest tests/ -q` → green.
4. Commit: `docs(obzvon-add-dedup): T20 sync specs, the manager skill and the dry cards`

**DoD** — every changed behaviour has a documenting artifact; no spec claims a symbol that
does not exist (`grep`-verified); the dry shard locks are green.

---

### T21 — [OWNER-GATED · AFTER Post-work] The port commit to `main`

**Do not run this during Execute.** It runs after Post-work is green on `master`, and every
push waits for the owner's explicit word. The protocol is the hand-off's `## PORT TO main`
section — read it there, it is the source and is deliberately not paraphrased. This task
records only the additions this plan discovered.

**Rewrite map — the design's list PLUS the row found at Plan:**

| on `master` | on `main` |
|---|---|
| `apps/call_bot/**` | `call_bot/**` |
| module `apps.call_bot.*` | `call_bot.*` |
| module `apps.potential.*` | `potential.*` |
| `libs/core/phone.py`, module `libs.core.phone` | `libs/common/phone.py`, `libs.common.phone` |
| module `libs.core.config` | `libs.config` |
| module `libs.core.i18n` | `libs.i18n` |
| module `libs.core.timezone` | `libs.common.timezone` |
| module `libs.core.constants` | `libs.common.constants` |
| module `libs.core.discovery` | `libs.common.discovery` |
| **module `libs.core.ad_sources`** | **`libs.common.ad_sources`** ← found at Plan (`contact_repo.py:12`) |
| module `libs.telegram.schedule_delete` | `libs.common.schedule_delete` |
| `libs/core/date_format.py`, module `libs.core.date_format` | `libs/common/date_format.py`, `libs.common.date_format` |
| `webapp/**`, `db/**` | identical — no rewrite |

**Ports as-is** (paths verified present on `origin/main` 2026-07-31):
`libs/repositories/phone_guard.py` · `libs/repositories/batch_cleanup.py` ·
`libs/models/trash_reasons.py`.

**NOT ported** — anything from these goes in the diff = a leak, STOP:
- T18 entirely + T17's SERVICE half + T13's `return_flow.py` repoint + T6's
  `archive_service.py` edit (all `apps/potential`);
- **T1's drift-lock repair** — `origin/main`'s copy is already correct for its layout
  (`parents[3]`, un-prefixed roots); a ported hunk would be a no-op that fails `git apply`;
- `ai/**` (T20's manager skill) and `docs/**`;
- everything conveyor: `apps/lab`, `apps/doctor`, `ai/**`.

**Context hazards measured at Plan (2026-07-31)** — every touched call_bot file differs
from `main` by import-rename lines ONLY, with two exceptions:
- `contact_repo.py:507` carries `# noqa: PLR0913` on master and not on main → T15's new
  methods are APPENDED at the END of the file so that line never enters a hunk's context;
- `redis_session.py` is byte-identical (T10's additions apply cleanly).
`main`'s `md_to_telegram_html(text)` has NO `quote` kwarg — T9 uses the default form only,
so the older module serves as-is (verified on `origin/main`).

**Test rewrites the port owes** (design §4.15) — the new/changed tests are rewritten into
`main`'s old layout; the old-layout twins that already exist there and must stay green:
`tests/call_bot/api/webapp/test_schemas.py` ·
`features/trainee/handlers/test_add_contact_phone_validation.py` ·
`test_add_contact_block.py` · `repositories/test_contact_phone_repo.py` ·
`services/test_contact_form_service.py` · `repositories/test_phone_write_path_drift.py` ·
`test_create_contact_has_uz_phone.py`.
Baseline to beat: the hand-off's measured **`5058 passed, 1 xfailed, 3 failed`** on the
pristine production tip (the 3 are pre-existing and unrelated — do NOT "fix" them).

**Gates, in order, all four proofs pasted to the owner VERBATIM:** `git apply --check` clean
· `git log origin/main..HEAD --oneline` = exactly one line · `git diff origin/main..HEAD
--stat` = only intended files · `git merge-base --is-ancestor origin/main HEAD` true ·
`git merge-base --is-ancestor master HEAD` **false**. Then, and only then, the owner's word
before `git push origin HEAD:main`.

---

### T22 — [OWNER-GATED · AFTER the port deploys] Production data jobs A → B

No repo code. The step lists and the evidence live in the hand-off
`## PRODUCTION DATA OPERATIONS` — they are NOT copied here. **Order is pinned:**
port deploy (with migrations 006 + 024 + 025) → **Job A** (12 duplicate twins: re-point 17
events, delete the 12 trash rows) → **Job B** (the three girls back out of the archive).
Every command is shown to the owner before it runs, and every write is rehearsed inside
`BEGIN … ROLLBACK` first (the seed session's own lesson — the rehearsal caught the unique
index that would have failed job A halfway).

Design addenda this plan pins:
- Job B re-inserts with `INSERT … OVERRIDING SYSTEM VALUE` to preserve the contact id (the
  identity sequence is already past those ids — they were minted by this table);
- restored rows get `status='hot'`, `assigned_to=NULL`, `assigned_at=NULL`,
  `available_from=NULL`, `noanswer_streak=0` → immediately `assign_batch`-eligible;
- the written return event carries the ARCHIVE's own reason text as `full_ru`/`full_uz`
  (owner: «текст причины уже в архиве») with `reason_code = "manager_custom"` —
  **C-2, read from `return_flow.py:523`; no new persisted vocabulary is invented.**

---

## 6. Spec-coverage map

| Design change | Task(s) |
|---|---|
| 1 — Georgia (+995), five places | T2 (python) · T3 (webapp + flag asset) |
| 2 — phone cap 5 → 10 | T4 (+ the webapp TEXT, found at Plan) |
| 3 — digit-key lookup infrastructure | T7 |
| 4 — the screen decides by LIVE state | T11 |
| 5 — the history block | T8 (query) · T9 (renderer) |
| 6 — `format_day_month_year` | T5 |
| 7 — the save becomes the guard | T12 (locks) · T15 (adopt-vs-insert) |
| 8 — edit path guarded + ad intake | T16 |
| 9 — take-and-replace | T13 (promotion) · T14 (service) |
| 10 — session language | T10 |
| 11 — lock drop + domain check | T17 |
| 12 — return-flow failure parity | T18 |
| 13 — production data jobs | T22 |
| 14 — trash-reason enums | T6 |
| 15 — tests | T19 + the per-task suites (every task ships its own) |
| 16 — docs + skills sync | T20 |
| 17 — delivery | T21 |
| — (found at Plan) the vacuous three-writer drift-lock | T1 |

No orphan requirement; no orphan task.

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design change 1–17 maps to a task in §6 and every task maps
  back; terminology matches the design and the code (`find_live_cards_by_digits`,
  `AddScreenKind`, `ManualAddRefused`, `HISTORY_TRASH_REASONS`); the two deliberate
  deviations from the design's shape are recorded with reasons in the Clarify log (C-4
  take-replace firing site, C-5 no shared failure helper).
- [x] COMPLETENESS: PASS — coverage map has no orphans; every screen branch, every refusal
  code, every merge edge (⭐ precedence ×3, cap trim, `has_uz_phone` from the kept set),
  every failure path (two-cards, trash resurface, batch exhausted, post-commit abort,
  repaint guards ×3, 4096 overflow) has a task and a named test; the Clarify log ends with
  nothing open.
- [x] GRANULARITY: PASS — 22 tasks, each independently testable and reviewer-rejectable,
  each with its own commit; the largest (T15) is decomposed into pure helpers + repo methods
  + service + endpoint + webapp, each with its own test file; no placeholder text anywhere.
- [x] DEPENDENCY: PASS — the §4 graph is topologically valid (T7 before T8/T11/T15; T6
  before T8; T5 before T9; T13 before T14; T12+T14 before T15; T15 before T16; T17 before
  T18; all before T19/T20). `[P]` marks only genuinely independent tasks — T2/T3/T4 are
  deliberately NOT `[P]` because all three touch `webapp/src/i18n.js`. The three migrations
  land WITH their consumers, and each bumps the fresh-DB count by exactly +1 (52 → 53 → 54).
- [x] TESTABILITY: PASS — every task names its test file, its run command
  (`uv run pytest <path> -q`, `node --test webapp/tests/`) and the expected output; every
  test pins a requirement, not an implementation detail.
- [x] FRESH-EXECUTOR: PASS — exact paths, exact signatures, exact SQL, exact bilingual
  strings in tables, exact line numbers for the sites being edited; the port protocol is
  referenced at its source rather than paraphrased (as that file itself demands).
- [x] SAFETY: PASS — every task has a rollback line. The two irreversible actions (T21 push,
  T22 production data) are OWNER-GATED and explicitly excluded from Execute; T17 carries the
  accepted-risk note (prod loses the four indexes until the big-bang) and the reason its
  rollback is order-sensitive; T15 states that nothing is deleted anywhere in it.
- [x] RELOCATIONS: PASS — one file moves (T13 `batch_cleanup`). Its path-grep is the task's
  FIRST step with the exact command written out, its known hits enumerated (module ·
  `return_flow.py:814` · `docs/system/dry-symbols/potential.md:860` (generated — regenerate,
  never hand-edit) · the importing tests), and `/prove-pure-move` is a required step whose
  verdict goes in the commit body.
- [x] OBSERVABILITY: PASS — §2 enumerates 14 new structured events with their levels and
  correlating ids; both new flows emit a `*_started`/`*_completed` PAIR
  (`manual_add_*`, `take_replace_*`) so `test_flow_log_events_are_paired_started_completed`
  stays green; every decision branch logs its `kind`/`code`; behavioural capture is
  inherited from `BehaviourLogMiddleware` (no raw button/message logging in handlers).
- [x] ERROR-SURFACING: PASS — `manual_add_phone_conflict` and `form_edit_phone_conflict` are
  `logger.error` (→ `TelegramErrorHandler` → error topic) carrying both contact ids;
  `take_replace_failed`, `return_post_commit_failed`, `archive_post_commit_failed` are
  `logger.exception` at ERROR; every user-facing refusal has a bilingual RU/UZ text (bot
  screen or webapp toast) so no path leaves a person in silence (logging.md §5).
- [x] GROUND-TRUTH: PASS — external/volatile facts PROVEN at Plan, not recalled:
  `phonenumbers` **9.0.25** (project venv) — GE mobile `+995571078522` and fixed line
  `+995322123456` both parse to 9 national digits, region `GE`, `is_valid_number` True, and
  `parse_phone_for_form` returns `UNSUPPORTED_COUNTRY` today (RED) / `ParsedPhone` with GE
  whitelisted (GREEN); PostgreSQL — `pg_typeof(hashtext('998901234567')) = integer`,
  `hashtext(...) = 2008756369`, and `pg_advisory_xact_lock(int, int)` accepted inside a
  transaction (probed on the live test container, `postgres:17`); Node **v22.22.1** for
  `node --test`. Internal facts each carry a file:line citation: `return_flow.py:523`
  (`manager_custom`), `callback_flow.py` has no already-returned popup (C-1),
  `archive_flow.py:151` (`popup_already_archived` exists but is test-only),
  `contact_phone_repo.py:128/148`, `contact_form_service.py:158/233`, `schemas.py:129`,
  `001_init.sql:167-184`, `potential/001_init.sql:37-52`, `batch_service.py:207-210`,
  `webhook_card_renderer.py:115`, `ad_intake/service.py:148-153`,
  `size-baseline.json` noqa counts, `pyproject.toml:103` (`max-args = 8`),
  `test_migrate_fresh_db.py:77` (`applied == 51`). Nothing is deferred as
  "unverifiable-at-Plan".
- [x] CROSS-REFS: PASS — grepped the finished document for every `T<N>`, `C-<N>`, `§<N>` and
  design-section pointer after the final numbering; T1–T22 all exist and are referenced only
  where intended; C-1…C-11 are all defined and each is cited from the task that consumes it
  (C-1→T18, C-2→T22, C-3→T13, C-4→T15, C-5→T18, C-6→T14, C-7→T20, C-8→T4/T7/T17,
  C-9→T1, C-10→T15/T21, C-11→T11/T15).
- [x] RED-FIXTURES: PASS — every non-trivial "will fail" claim was RUN against the live tree
  at Plan time: 10 phones rejected by `ContactCreateRequest` today; `normalize_phones` raises
  `too_many_phones` at 6; the DB trigger raises `Maximum 5 phones per contact` on the 6th
  insert; a second `contact_returned_to_queue` INSERT raises
  `duplicate key … idx_unique_contact_returned_to_queue`; the four `idx_unique_contact_*`
  indexes are present; `parse_phone_for_form('+995 571 07 85 22')` → `UNSUPPORTED_COUNTRY`;
  the T1 drift-lock sweeps zero files under `apps/call_bot` and `apps/potential`
  (`exists=False files=0` for both). The remaining "expect FAIL" steps are new-module
  `ImportError` / new-method `AttributeError` cases, which the gate exempts as trivially red
  and which are labelled as such in the task text.
- [x] PATH-PIN: PASS — every cited path was verified to exist
  (`libs/repositories/` and `libs/models/` on BOTH master and `origin/main`;
  `webapp/assets/flags/` with its seven files; `tests/apps/call_bot/{services,repositories,
  api/webapp,scenarios,templates,providers,features/trainee/handlers}/`; `webapp/tests/`;
  `docs/system/apps/call/*`; `ai/surfaces/qa-assistant/call/skills/call-add-contact/SKILL.md`;
  `.claude/skills/harden-skill/{spec,user}-template.md`; `tests/libs/core/test_phone.py`;
  `tests/libs/core/test_date_format.py`; `tests/libs/{models,repositories,ad_intake}/`;
  `tests/apps/potential/{repositories,services}/`; `webapp/assets/flags/kg.svg` as the SVG
  envelope to copy) or is explicitly marked `(NEW)` with the task that creates it. Nothing
  is left unpinned.
- [x] BLAST-GREP: PASS —
  (a) **counts/inventories:** `tests/libs/test_migrate_fresh_db.py:77` (`applied == 51`) is
  bumped by T4/T7/T17 to 52/53/54; `webapp/tests/phone-validation.test.js:41` ("all 7
  countries") is rewritten by T3; `webapp/tests/phone-manager.test.js` 5-based cases by T4.
  (b) **cross-namespace migration order:** none of 024/025/006 adds a FK across namespaces
  (024 replaces a function, 025 adds two indexes on `call_bot` tables, 006 drops four
  indexes on `call_bot.candidate_events` from the potential namespace — the same table
  potential/001 already indexes, so the pinned namespace order in `db/migrate.py` is
  unchanged and no apply-order proof is owed beyond the fresh-DB test each task runs).
  (c) **ban-/scope-lists:** `test_render_lang_override_drift.py::_SCOPE` bans reading
  `call_state.lang` in four render files and allowlists only `webhook_card_renderer.py`;
  T14's cross-manager render reads the SESSION's `lang` field, **not** `call_state.lang`, so
  the guard is satisfied without touching the allowlist — and this plan does NOT mandate
  anything that file bans.
  (d) **shrink-only ratchets:** the noqa ratchet is the binding constraint of the phase — §2
  makes "no new `# noqa` of C901/PLR0912/PLR0913/PLR0915" a norm, T15 resolves the
  `ContactFormService` 8-arg ceiling by a use-case SPLIT (not a suppression) and the 13-arg
  `adopt_on_conn` by param-bundling into two ≤4-arg methods, and T15's DoD runs
  `tests/tooling/dry/test_size_ratchets.py` explicitly. No `container.get(` is added
  anywhere, so `test_no_container_get_in_business_code` is untouched.
  (e) **boundary guards:** `test_fire_and_forget_render_modules_are_drained` (T14 C-6 —
  module-level `fire_and_forget_take_replace` + the drain import so the stem appears in
  `tests/mock_server/client.py`); `test_bilingual_templates_modules_have_uz_branch_test`
  (T9's new `templates/history.py` gets its UZ-branch test naming `HistoryTemplates`);
  `test_flow_log_events_are_paired_started_completed` (both new flows emit PAIRS, no new
  allowlist entry); `test_no_naive_clock_outside_timezone_module` (T5/T9 date rendering goes
  through `libs/core/date_format.py` + `business_today`, no inline `ZoneInfo`, no
  `date.today()`); `test_phone_write_path_drift` (T1 revives it, T15/T16 keep every write on
  `replace_contact_phones`); `test_no_telegram_types_in_services` (no `Message`/
  `CallbackQuery`/`User` enters any new service — T14 takes `previous_holder: int` and
  `contact_id: int`); `test_providers.py` + `test_protocols.py` (T7 and T15 update the DI
  keys they change). Container construction sites enumerated: `main.py` and
  `tests/mock_server/e2e_harness.py` are the only two that build the FULL call_bot graph and
  both rely on `get_all_providers()` auto-discovery, so the three new provider files
  (`add_contact_screen.py`, `take_replace.py`, `manual_add.py`) need zero edits there;
  `tests/apps/call_bot/providers/test_providers.py` is the one site that asserts specific
  keys and is updated by T7 and T15.
- [x] REUSE-CATALOG: PASS — catalog checked: cards read IN FULL —
  `cards-doctor.md`, `cards-lab.md`, `cards-potential.md`, `cards-libs.md`,
  `cards-libs-telegram.md`, `cards-libs-flows.md`, `cards-libs-flows-confirm.md`,
  `cards-libs-llm.md` (+ `dry/SKILL.md` and `docs/system/dry-registry.md`); symbol shards
  GREPPED (`docs/system/dry-symbols/{call_bot,libs,potential}.md`) for
  `digits · advisory · lock_ · adopt · phone · history · format_day_month · batch_cleanup ·
  trash_reason`. Nearest existing components: `libs.ad_intake.repo::find_live_contact_by_phone_on_conn`
  / `find_trashed_contact_by_phone_on_conn` (the correct lookup SHAPE — **extended in place**
  with the digit predicate rather than re-implemented, T7);
  `AD_ASSIGN_ADVISORY_LOCK_KEY` + `lock_ad_assignment_on_conn` (the advisory-lock precedent
  the new `phone_guard` follows and orders itself against, T12);
  `libs/core/date_format.py::format_day_month` (**extended**, T5);
  `libs.telegram.markdown_html::md_to_telegram_html` (**composed**, T9);
  `DispositionTemplates.selected_text` (**reused**, T9);
  `ContactPhoneRepository::get_archive_history_by_contact` (the trash-join + LATERAL SHAPE
  the new history query copies, T8);
  `apps.potential.services.batch_cleanup` (**promoted**, not copied, T13);
  the dead `get_existing_phones` (**reshaped** into the digit reader instead of a fourth
  phone reader being born, T7). Genuinely new, with no catalog neighbour (the design's probe
  and this plan's re-run both found none): the screen decision service, the phone-keyed
  history renderer, the take-and-replace task, the per-number phone lock. Probe re-run at
  Plan (`uv run python -m tooling.dry.probe.reuse_probe "digit-keyed phone lookup advisory
  lock adopt existing card take and replace batch top-up phone history block"`) — no symbol
  covers adopt / take-replace / phone-keyed history; the only in-area duplicate family it
  flags is `webapp/schemas.py:98-105` vs `122-129`, which T4 edits as the SAME two-model
  pattern (family of 2, no third instance, extraction floor not crossed).
