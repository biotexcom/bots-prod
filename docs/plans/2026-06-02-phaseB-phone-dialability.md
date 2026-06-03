# Phase B — Phones & Dialability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Run in a FRESH session after `/clear`. Per CLAUDE.md the whole cycle is mandatory; the FINAL task (spec sync) is non-negotiable.

**Goal:** Accept phones without a leading `+`, auto-split a typed number into (country + local) for the webapp form, and make only a contact with ≥1 Uzbek number dialable (foreign-only contacts never enter обзвон), via a derived `has_uz_phone` column.

**Architecture:** One pure libs helper (`parse_phone_for_form` + `has_uz_number` + the 7-country whitelist in `libs/common/phone.py`) is the single source of phone parsing for bot, server, and the country-drift test. Business orchestration (the ⭐-on-Uzbek invariant + `has_uz_phone` computation) lives in the service layer (`normalize_phones`, replacing `_validate_phones`). A migration adds the column, backfills it, and gates BOTH batch-assign SQL functions. The webapp form opens with country pre-selected and no longer blocks a foreign primary; the server fixes ⭐ on save.

**Tech Stack:** Python 3.13, asyncpg, Dishka, aiogram 3.x, FastAPI, phonenumbers, structlog, pytest-asyncio (+ hypothesis), vanilla JS webapp.

---

## Read before executing — skill audit trail

Skills READ in main context during planning (subagents forbidden — they summarize):
- **postgres-patterns** — phase adds a column + backfill + edits two `assign_*` SQL functions; confirmed `$1` params, partial-index reasoning, boolean-column-not-indexed decision, mixed phone-storage backfill regex.
- **python-layered-architecture** — decided WHERE the new code lives: pure per-number parsing → `libs/common/phone.py`; business rules (star placement, dialability) → service `normalize_phones`; "Business rules in Service, format validation at boundary" table drove the split. Also why ad_telegram cannot import call_bot's service (monorepo boundary) → shared primitive `has_uz_number` goes to libs.
- **fastapi-patterns** — PUT/POST route already maps `PhoneValidationError.message` → 422 `detail` code; new `unsupported_country` code follows the "detail is a code, frontend resolves" rule; no route logic added.
- **structured-logging** — new business events (`phone_rejected_*`, `phones_normalized`, `dial_blocked_no_uz_phone`) emitted at INFO with snake_case names + consistent keys; PII phone logged in full per project logging.md §2 (deliberate exception); behavioural capture (button/message/popup) is inherited from `BehaviourLogMiddleware`, NOT re-logged.
- **python-testing-strategies** — TDD step shape, `AsyncMock(spec=...)` at the repo boundary, real-Postgres migration test pattern (`xdist_group("call_bot_db")`), factory fixtures.
- **test-quality** — hypothesis properties for `parse_phone_for_form` (idempotence of "supported in → supported out", never-raises) extend the existing `tests/libs/common/test_phone.py` style.

Skills SKIPPED with proof:
- **async-python-patterns** — no new task lifecycle / concurrency / cancellation; reuses existing `fire_and_forget_render`.
- **error-handling-patterns** — no new exception hierarchy; reuses `PhoneValidationError` (one new string code) + the existing UserError reply→return pattern; follows project `error-handling.md`.
- **python-design-patterns** — no new class hierarchy/abstraction; one pure function + one service function + a frozen result dataclass.
- **python-idioms** — small, idiomatic edits; no anti-pattern cluster.
- **python-performance** — table is ~1.4k rows; `normalize_phones` parses ≤5 phones; no hot loop.
- **telegram-features** — the dial-guard popup reuses the EXACT existing card pattern (`@flags.callback_answer(pre=False)` + `callback_answer.text`, see `card.py::on_call`); no new Bot API surface, no mock-server change.
- **fastapi `references/validation-patterns.md`, redis-patterns, docker-*** — no Pydantic request-schema change (phones already typed), no Redis/Docker change.
- **telegram-features mock-sync** — no new `bot.<method>` call or new registered update type; mock parity unaffected.

Files read in full for this plan: `libs/common/phone.py`, `call_bot/services/contact_form_service.py`, `call_bot/features/trainee/handlers/add_contact.py` + `card.py`, `call_bot/features/trainee/templates/{batch_list,contact_card}.py`, `libs/models/{contact,contact_phone}.py`, `call_bot/repositories/{contact_repo,contact_phone_repo}.py`, `call_bot/api/routes/webapp/{form,contact}.py`, `ad_telegram/{services/intake_service,repositories/ad_intake_repo}.py`, `potential/.../render/formatting.py`, `db/migrations/call_bot/{001_init,006_callback_recycle,010_assign_priority_batch}.sql`, `webapp/{app.js,src/phone-validation.js,src/i18n.js,src/utils/phone.js,src/ui/screens/phone-edit.js}`.

---

## Spec re-review — "what outcome did we miss?" (resolved at plan)

1. **TWO batch-assign functions, not one.** The design named only `assign_batch` (mig 006). Live code ALSO calls `assign_priority_batch` (mig 010, fresh ad leads, step 1 of the two-step build). The `has_uz_phone = true` filter goes in BOTH or a foreign ad/WhatsApp lead would still surface. → Task 5 edits both.
2. **Mixed phone storage.** `replace_contact_phones` stores `phone` verbatim. Form path keeps the `+` (`assemblePhone` → `+998…`); ad-intake strips it (`normalize_phone` → `998…`). Backfill regex must tolerate both: `^\+?998[0-9]{9}$`. → Task 5.
3. **Bare local UZ number ambiguity.** `901234567` with `+` prepended parses as `+90…` (Turkey). The обзвон flow is UZ-centric, so `parse_phone_for_form` tries `parse_uz_phone` FIRST. → Task 1.
4. **`+7` = RU or KZ.** `region_code_for_number` picks one by range; both are supported; the manager can switch the country in the form. Documented in the system spec. → Task 13.
5. **Server had NO country whitelist.** `_validate_phones` only checked `is_valid_number` — a German number was accepted as a non-primary. Variant A (whitelist) is now enforced server-side in `normalize_phones`. → Task 7.
6. **`unsupported_country` is a NEW outcome on both surfaces** — bot message (Task 3) AND webapp 422 code (Task 8).
7. **`has_uz_phone` must persist on create AND update AND ad-intake** (3 write points) — Tasks 6, 7, 11.
8. **Foreign-only manually-added woman** stays in Потенциальные (status `hot`) but is not dialable, and her ⭐ is hidden on the potential card (no Uzbek number) — Tasks 7, 10.
9. **No new index** for `has_uz_phone`: low-selectivity boolean on a ~1.4k-row table; Postgres won't use a standalone boolean index, and `assign_*` already scans a complex predicate. Deliberate skip (documented in system spec).

---

## File structure

| File | Action | Responsibility |
|---|---|---|
| `libs/common/phone.py` | modify | Add `SUPPORTED_COUNTRIES`, `SUPPORTED_COUNTRY_FLAGS`, `PhoneFormError`, `ParsedPhone`, `parse_phone_for_form`, `has_uz_number` |
| `call_bot/features/trainee/templates/batch_list.py` | modify | Drop 4 dead phone messages; add `phone_invalid`, `phone_unsupported_country` |
| `call_bot/features/trainee/handlers/add_contact.py` | modify | Replace `_validate_phone`; route via `parse_phone_for_form`; pass `phone`+`country` to webapp; log rejections |
| `libs/models/contact.py` | modify | Add `has_uz_phone: bool = False` |
| `db/migrations/call_bot/013_has_uz_phone.sql` | create | Column + backfill + gate `assign_batch` + `assign_priority_batch` |
| `call_bot/repositories/contact_repo.py` | modify | `_ALLOWED_COLUMNS += has_uz_phone`; `create_contact_on_conn` writes the column |
| `call_bot/services/contact_form_service.py` | modify | `normalize_phones` replaces `_validate_phones`; persist `has_uz_phone` in create + update; emit `phones_normalized` |
| `webapp/src/i18n.js` | modify | Add `unsupported_country` PHONE_ERRORS code |
| `call_bot/features/trainee/templates/contact_card.py` | modify | Add `dial_not_uz` popup |
| `call_bot/features/trainee/handlers/card.py` | modify | `on_call` dial guard |
| `potential/features/potential_pipeline/render/formatting.py` | modify | Gate ⭐ on `contact.has_uz_phone` |
| `ad_telegram/repositories/ad_intake_repo.py` | modify | `create_ad_contact_on_conn` writes `has_uz_phone` |
| `ad_telegram/services/intake_service.py` | modify | Compute `has_uz_phone` via `has_uz_number` |
| `webapp/app.js` | modify | Read `country` param; assemble full phone for create-prefill |
| `webapp/src/ui/screens/phone-edit.js` | modify | Remove the two `primary_must_be_uz` blocks |
| Tests | create/modify | Per task |
| Specs (`docs/call/**`, `docs/ad_telegram/**`, `docs/webapp/**`, `docs/logging-events.md`) | modify/create | FINAL task |

**Canonical NEW strings (authoritative source for the spec RU/UZ tables):**
- bot `phone_invalid` — RU `⚠️ Неверный номер` / UZ `⚠️ Noto'g'ri raqam`
- bot `phone_unsupported_country` — RU `⚠️ Этот код страны не поддерживается.\nДоступны: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬` / UZ `⚠️ Bu davlat kodi qo'llab-quvvatlanmaydi.\nMavjud: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬`
- card `dial_not_uz` — RU `⚠️ Звонить можно только на узбекский номер` / UZ `⚠️ Faqat o'zbek raqamiga qo'ng'iroq qilish mumkin`
- webapp `unsupported_country` — RU `Этот код страны не поддерживается` / UZ `Bu davlat kodi qo'llab-quvvatlanmaydi`

---

### Task 1: libs phone helpers — the single parsing source

**Files:**
- Modify: `libs/common/phone.py`
- Test: `tests/libs/common/test_phone.py` (extend)

- [ ] **Step 1: Write the failing tests** — append to `tests/libs/common/test_phone.py`:

```python
from libs.common.phone import (
    PhoneFormError,
    ParsedPhone,
    SUPPORTED_COUNTRIES,
    has_uz_number,
    parse_phone_for_form,
)


@pytest.mark.parametrize(
    ("raw", "iso", "national", "e164"),
    [
        ("+998901234567", "UZ", "901234567", "+998901234567"),
        ("998901234567", "UZ", "901234567", "+998901234567"),   # Bug 1: no '+'
        ("901234567", "UZ", "901234567", "+998901234567"),       # bare UZ local
        ("998 90-123-45-67", "UZ", "901234567", "+998901234567"),
        ("+79161234567", "RU", "9161234567", "+79161234567"),
        ("77011234567", "KZ", "7011234567", "+77011234567"),     # KZ via +7 range
        ("+380931234567", "UA", "931234567", "+380931234567"),
    ],
)
def test_parse_phone_for_form_supported(raw, iso, national, e164):
    result = parse_phone_for_form(raw)
    assert result == ParsedPhone(iso=iso, national=national, e164=e164)


def test_parse_phone_for_form_unsupported_country():
    # +49 = Germany, a valid number but not one of the 7.
    assert parse_phone_for_form("+4915123456789") is PhoneFormError.UNSUPPORTED_COUNTRY


@pytest.mark.parametrize("raw", ["", "garbage", "+999999999999", "12345", "   "])
def test_parse_phone_for_form_invalid(raw):
    assert parse_phone_for_form(raw) is PhoneFormError.INVALID


def test_has_uz_number():
    assert has_uz_number(["+998901234567", "+79161234567"]) is True
    assert has_uz_number(["+79161234567", "+380931234567"]) is False
    assert has_uz_number([]) is False


def test_supported_countries_is_the_seven():
    assert SUPPORTED_COUNTRIES == frozenset({"UZ", "KZ", "UA", "MD", "RU", "TR", "KG"})


@given(st.text(alphabet="+0123456789 -()", max_size=25))
def test_parse_phone_for_form_never_raises(raw):
    result = parse_phone_for_form(raw)
    assert isinstance(result, ParsedPhone) or result in (
        PhoneFormError.INVALID,
        PhoneFormError.UNSUPPORTED_COUNTRY,
    )
```

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/libs/common/test_phone.py -q`
Expected: FAIL — `ImportError: cannot import name 'parse_phone_for_form'`.

- [ ] **Step 3: Implement** — append to `libs/common/phone.py` (top imports already have `phonenumbers`, `NumberParseException`):

```python
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

SUPPORTED_COUNTRIES: frozenset[str] = frozenset(
    {"UZ", "KZ", "UA", "MD", "RU", "TR", "KG"},
)
# Language-neutral flag run reused verbatim in the bot's unsupported-country
# message and the manager spec. Order matches webapp COUNTRY_CODES.
SUPPORTED_COUNTRY_FLAGS = "🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬"


class PhoneFormError(Enum):
    """Why a typed number was refused — maps to a distinct bilingual message."""

    INVALID = "invalid"
    UNSUPPORTED_COUNTRY = "unsupported_country"


@dataclass(frozen=True, slots=True)
class ParsedPhone:
    """A valid number in one of the 7 supported countries, split for the form."""

    iso: str  # ISO-3166 alpha-2, one of SUPPORTED_COUNTRIES
    national: str  # local digits without the country code (form's digits field)
    e164: str  # +998901234567


def parse_phone_for_form(raw: str) -> ParsedPhone | PhoneFormError:
    """Parse a manager-typed phone into (country, local digits).

    Accepts input with or without the leading ``+`` (Bug 1) and with spaces /
    dashes. A bare Uzbek mobile (no country code, e.g. ``901234567``) is read
    as UZ FIRST, because the обзвон flow is Uzbekistan-centric and prepending
    ``+`` would otherwise make ``+90…`` (Turkey) hijack a 9-digit local number.
    Returns ``ParsedPhone`` for a supported country, ``UNSUPPORTED_COUNTRY`` for
    a valid number outside the 7, ``INVALID`` for anything unparseable. Pure —
    no templates; the caller maps the error to its own bilingual surface.
    """
    uz = parse_uz_phone(raw)
    if uz is not None:
        return ParsedPhone(iso="UZ", national=uz.removeprefix("+998"), e164=uz)

    candidate = raw.strip()
    if not candidate.startswith("+"):
        candidate = "+" + candidate.lstrip("+")
    try:
        parsed = phonenumbers.parse(candidate, None)
    except NumberParseException:
        return PhoneFormError.INVALID
    if not phonenumbers.is_valid_number(parsed):
        return PhoneFormError.INVALID
    iso = phonenumbers.region_code_for_number(parsed)
    if iso is None or iso not in SUPPORTED_COUNTRIES:
        return PhoneFormError.UNSUPPORTED_COUNTRY
    return ParsedPhone(
        iso=iso,
        national=phonenumbers.national_significant_number(parsed),
        e164=phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
    )


def has_uz_number(phones: Iterable[str]) -> bool:
    """True if any phone in the list is a dialable Uzbek mobile."""
    return any(parse_uz_phone(p) is not None for p in phones)
```

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/libs/common/test_phone.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/common/phone.py tests/libs/common/test_phone.py
git commit -m "feat(phone): add parse_phone_for_form + has_uz_number + 7-country whitelist"
```

---

### Task 2: country-source drift-lock (JS ↔ Python)

The "single source" requirement: JS cannot import Python, so a test asserts the webapp's two country lists equal `SUPPORTED_COUNTRIES`.

**Files:**
- Test: `tests/libs/common/test_country_source_drift.py` (create)

- [ ] **Step 1: Write the failing test**

```python
"""Drift-lock: webapp country lists must equal Python SUPPORTED_COUNTRIES.

JS cannot import Python, so the 7-country set is duplicated in
webapp/src/i18n.js (COUNTRY_CODES) and webapp/src/phone-validation.js
(PHONE_LENGTHS). This test fails if either diverges from the single Python
source, so the bot, server and form can never disagree on what is dialable.
"""

from __future__ import annotations

import re
from pathlib import Path

from libs.common.phone import SUPPORTED_COUNTRIES

_ROOT = Path(__file__).resolve().parents[3]


def _slice(text: str, marker: str) -> str:
    start = text.index(marker)
    return text[start : text.index("];", start)]


def test_i18n_country_codes_match() -> None:
    js = (_ROOT / "webapp/src/i18n.js").read_text(encoding="utf-8")
    codes = set(re.findall(r'code:\s*"([A-Z]{2})"', _slice(js, "COUNTRY_CODES")))
    assert codes == set(SUPPORTED_COUNTRIES)


def test_phone_lengths_keys_match() -> None:
    js = (_ROOT / "webapp/src/phone-validation.js").read_text(encoding="utf-8")
    keys = set(re.findall(r"^\s*([A-Z]{2}):\s*\d+", _slice(js, "PHONE_LENGTHS"), re.M))
    assert keys == set(SUPPORTED_COUNTRIES)
```

- [ ] **Step 2: Run — expect pass immediately** (JS already lists the 7; this locks them)

Run: `pytest tests/libs/common/test_country_source_drift.py -q`
Expected: PASS. If it FAILS, the regex slice is wrong — adjust `_slice`/regex until green against the current JS, do NOT change the JS.

- [ ] **Step 3: Commit**

```bash
git add tests/libs/common/test_country_source_drift.py
git commit -m "test(phone): drift-lock webapp country lists against SUPPORTED_COUNTRIES"
```

---

### Task 3: bot add-contact — accept no-`+`, split country, two reject messages (Bug 1 + Bug 2)

**Files:**
- Modify: `call_bot/features/trainee/templates/batch_list.py`
- Modify: `call_bot/features/trainee/handlers/add_contact.py`
- Test: `tests/call_bot/features/trainee/handlers/test_add_contact_phone_validation.py` (rewrite)

- [ ] **Step 1: Rewrite the failing test** — replace the whole body of `test_add_contact_phone_validation.py`:

```python
"""Phase B: bot phone parsing (Bug 1 no-'+', Bug 2 country split, 2 messages)."""

from __future__ import annotations

import pytest

from call_bot.features.trainee.handlers.add_contact import classify_phone
from libs.common.phone import ParsedPhone, PhoneFormError
from libs.i18n import _lang_var


def test_accepts_uz_without_plus() -> None:
    assert classify_phone("998901234567") == ParsedPhone(
        iso="UZ", national="901234567", e164="+998901234567"
    )


def test_accepts_bare_uz_local() -> None:
    assert classify_phone("901234567").iso == "UZ"


def test_accepts_supported_foreign() -> None:
    assert classify_phone("+79161234567").iso == "RU"


def test_invalid_number() -> None:
    assert classify_phone("garbage") is PhoneFormError.INVALID


def test_unsupported_country() -> None:
    assert classify_phone("+4915123456789") is PhoneFormError.UNSUPPORTED_COUNTRY


@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_reject_messages_bilingual(lang: str) -> None:
    from call_bot.features.trainee.templates import BatchListTemplates

    token = _lang_var.set(lang)
    try:
        assert BatchListTemplates.phone_invalid()
        msg = BatchListTemplates.phone_unsupported_country()
        assert "🇺🇿" in msg and "🇰🇬" in msg
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/call_bot/features/trainee/handlers/test_add_contact_phone_validation.py -q`
Expected: FAIL — `cannot import name 'classify_phone'` / `phone_invalid` missing.

- [ ] **Step 3a: Edit templates** — in `batch_list.py` DELETE `phone_no_plus`, `phone_not_digits`, `phone_wrong_length`, `phone_invalid_country` (lines 79–98) and ADD:

```python
    @staticmethod
    def phone_invalid() -> str:
        return _t(ru="⚠️ Неверный номер", uz="⚠️ Noto'g'ri raqam")

    @staticmethod
    def phone_unsupported_country() -> str:
        from libs.common.phone import SUPPORTED_COUNTRY_FLAGS

        return _t(
            ru=f"⚠️ Этот код страны не поддерживается.\nДоступны: {SUPPORTED_COUNTRY_FLAGS}",
            uz=(
                f"⚠️ Bu davlat kodi qo'llab-quvvatlanmaydi.\n"
                f"Mavjud: {SUPPORTED_COUNTRY_FLAGS}"
            ),
        )
```

- [ ] **Step 3b: Edit handler** — in `add_contact.py` REPLACE `_validate_phone` (lines 46–61) with:

```python
def classify_phone(raw: str) -> ParsedPhone | PhoneFormError:
    """Thin wrapper so handler tests can assert parsing without templates."""
    return parse_phone_for_form(raw)
```

Update imports at the top: remove `import phonenumbers`; add
`from libs.common.phone import ParsedPhone, PhoneFormError, parse_phone_for_form`.
Then REPLACE the validation block in `on_phone_input` (the `error = _validate_phone(raw)` … `phone = raw.lstrip(...)` region, lines 164–170) with:

```python
        parsed = classify_phone(raw)
        if isinstance(parsed, PhoneFormError):
            if parsed is PhoneFormError.UNSUPPORTED_COUNTRY:
                reply = await msg.answer(BatchListTemplates.phone_unsupported_country())
                logger.info(
                    "phone_rejected_unsupported_country", telegram_id=tid, entered=raw
                )
            else:
                reply = await msg.answer(BatchListTemplates.phone_invalid())
                logger.info("phone_rejected_invalid", telegram_id=tid, entered=raw)
            schedule_delete(bot, tid, [msg.message_id, reply.message_id])
            return

        phone = parsed.e164.lstrip("+")  # digit-only owner-lookup form
```

Finally update the webapp URL build (the `create_btn` `web_app` line, ~198) to pass the split parts:

```python
            web_app=WebAppInfo(
                url=(
                    f"{settings.call.webapp_url}/?phone={parsed.national}"
                    f"&country={parsed.iso}"
                ),
            ),
```

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/call_bot/features/trainee/handlers/test_add_contact_phone_validation.py tests/call_bot/features/trainee/handlers/test_add_contact_block.py -q`
Expected: PASS. (If `test_add_contact_block.py` referenced the removed `phone={phone}` URL shape, update its assertion to the new `phone=…&country=…` shape — do NOT revert the handler.)

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/templates/batch_list.py call_bot/features/trainee/handlers/add_contact.py tests/call_bot/features/trainee/handlers/test_add_contact_phone_validation.py
git commit -m "feat(add-contact): accept phone without + and split country (Bug 1 + Bug 2)"
```

---

### Task 4: `Contact` model gains `has_uz_phone`

**Files:**
- Modify: `libs/models/contact.py`
- Test: `tests/libs/models/test_contact_has_uz_phone.py` (create)

- [ ] **Step 1: Write the failing test**

```python
from datetime import datetime

from libs.models.contact import Contact


def _row(**extra: object) -> dict[str, object]:
    base = {"id": 1, "created_at": datetime.now(), "updated_at": datetime.now()}
    return base | extra


def test_has_uz_phone_defaults_false() -> None:
    assert Contact.model_validate(_row()).has_uz_phone is False


def test_has_uz_phone_reads_from_row() -> None:
    assert Contact.model_validate(_row(has_uz_phone=True)).has_uz_phone is True
```

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/libs/models/test_contact_has_uz_phone.py -q`
Expected: FAIL — `AttributeError: 'Contact' object has no attribute 'has_uz_phone'`.

- [ ] **Step 3: Implement** — in `libs/models/contact.py` add after `noanswer_streak`:

```python
    has_uz_phone: bool = False
```

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/libs/models/test_contact_has_uz_phone.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/models/contact.py tests/libs/models/test_contact_has_uz_phone.py
git commit -m "feat(model): add Contact.has_uz_phone (default false, backwards-read safe)"
```

---

### Task 5: migration 013 — column + backfill + gate BOTH assign functions

**Files:**
- Create: `db/migrations/call_bot/013_has_uz_phone.sql`
- Test: `tests/call_bot/repositories/test_migration_013.py` (create)

- [ ] **Step 1: Write the failing test**

```python
"""Verify Phase B migration 013: has_uz_phone column, backfill, assign gating."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _mk(pool: asyncpg.Pool, *, status: str = "new") -> int:
    return await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('t', $1) RETURNING id",
        status,
    )


async def _phone(pool: asyncpg.Pool, cid: int, phone: str) -> None:
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary)"
        " VALUES ($1, $2, true)",
        cid,
        phone,
    )


class TestMigration013:
    async def test_column_exists_not_null_default_false(
        self, test_pool: asyncpg.Pool
    ) -> None:
        col = await test_pool.fetchrow(
            """SELECT is_nullable, column_default FROM information_schema.columns
               WHERE table_schema='call_bot' AND table_name='contacts'
                 AND column_name='has_uz_phone'"""
        )
        assert col is not None
        assert col["is_nullable"] == "NO"
        assert "false" in (col["column_default"] or "")

    async def test_backfill_tolerates_both_storage_formats(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        with_plus = await _mk(test_pool)
        await _phone(test_pool, with_plus, "+998901234567")
        no_plus = await _mk(test_pool)
        await _phone(test_pool, no_plus, "998901234568")
        foreign = await _mk(test_pool)
        await _phone(test_pool, foreign, "79161234567")
        # Re-run the backfill UPDATE shape on these rows.
        await test_pool.execute(
            """UPDATE call_bot.contacts c SET has_uz_phone = EXISTS (
                   SELECT 1 FROM call_bot.contact_phones cp
                   WHERE cp.contact_id = c.id AND cp.phone ~ '^\\+?998[0-9]{9}$')
               WHERE c.id = ANY($1::bigint[])""",
            [with_plus, no_plus, foreign],
        )
        rows = await test_pool.fetch(
            "SELECT id, has_uz_phone FROM call_bot.contacts WHERE id = ANY($1::bigint[])",
            [with_plus, no_plus, foreign],
        )
        got = {r["id"]: r["has_uz_phone"] for r in rows}
        assert got[with_plus] is True
        assert got[no_plus] is True
        assert got[foreign] is False

    async def test_assign_batch_excludes_no_uz(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        cid = await _mk(test_pool)  # new, has_uz_phone defaults false
        await _phone(test_pool, cid, "79161234567")
        rows = await test_pool.fetch(
            "SELECT * FROM call_bot.assign_batch($1, 50, 0)", 555_001
        )
        assert all(r["id"] != cid for r in rows)

    async def test_assign_batch_includes_uz(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        cid = await _mk(test_pool)
        await _phone(test_pool, cid, "+998901234567")
        await test_pool.execute(
            "UPDATE call_bot.contacts SET has_uz_phone = true WHERE id = $1", cid
        )
        rows = await test_pool.fetch(
            "SELECT * FROM call_bot.assign_batch($1, 50, 0)", 555_002
        )
        assert any(r["id"] == cid for r in rows)
```

(If the repo's clean-DB autouse fixture has a different name than `_with_clean_db`, match the one used by sibling tests in `tests/call_bot/repositories/conftest.py`.)

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/call_bot/repositories/test_migration_013.py -q`
Expected: FAIL — column `has_uz_phone` does not exist.

- [ ] **Step 3: Implement migration** — create `db/migrations/call_bot/013_has_uz_phone.sql`:

```sql
-- 013_has_uz_phone.sql
-- Phase B (dialability): a contact is dialable ONLY if it has >=1 Uzbek mobile.
-- has_uz_phone is a DERIVED boolean the app recomputes on every phone write.
-- This migration adds the column, backfills it, and gates BOTH batch-assign
-- functions so a foreign-only contact never enters the обзвон batch.
-- Backwards-read safe: new column, old code ignores it.

ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS has_uz_phone boolean NOT NULL DEFAULT false;

-- Backfill. Phones are stored WITH or WITHOUT a leading '+' (form keeps '+',
-- ad-intake strips it), so tolerate both: optional '+', 998, then 9 digits.
UPDATE call_bot.contacts c
SET has_uz_phone = EXISTS (
    SELECT 1 FROM call_bot.contact_phones cp
    WHERE cp.contact_id = c.id
      AND cp.phone ~ '^\+?998[0-9]{9}$'
);

-- Gate assign_batch (recycle path) — add `c0.has_uz_phone = true`.
CREATE OR REPLACE FUNCTION call_bot.assign_batch(
    p_telegram_id bigint,
    p_count integer,
    p_after_id bigint DEFAULT 0
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE id > p_after_id
        AND has_uz_phone = true
        AND (
            status = 'new'
            OR (disposition IN ('no_answer', 'busy', 'phone_off', 'unavailable')
                AND disposition_at < now() - interval '3 days')
            OR (disposition IN ('not_talked', 'no_audio')
                AND disposition_at < now() - interval '1 day')
            OR (status = 'blocked'
                AND disposition_at < now() - interval '30 days')
            OR (status IN ('hot', 'warm')
                AND assigned_to IS NULL
                AND (available_from IS NULL OR available_from <= CURRENT_DATE))
        )
        AND NOT EXISTS (
            SELECT 1 FROM call_bot.candidate_events
            WHERE contact_id = call_bot.contacts.id
              AND event_type IN (
                  'contact_archived',
                  'contact_joined_program',
                  'contact_not_joined_program'
              )
        )
        ORDER BY (CASE WHEN status = 'new' THEN 0 ELSE 1 END), id
        LIMIT p_count
        FOR UPDATE SKIP LOCKED
    )
    UPDATE call_bot.contacts c
    SET status = 'assigned',
        assigned_to = p_telegram_id,
        assigned_at = now(),
        disposition = NULL,
        disposition_at = NULL,
        disposition_by = NULL,
        noanswer_streak = 0,
        last_call_status = NULL,
        available_from = NULL
    FROM locked
    WHERE c.id = locked.id
    RETURNING c.*;
END;
$$;

-- Gate assign_priority_batch (fresh ad-lead path) — add `has_uz_phone = true`.
CREATE OR REPLACE FUNCTION call_bot.assign_priority_batch(
    p_telegram_id bigint,
    p_count integer,
    p_sources text[]
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE source = ANY(p_sources)
          AND ad_first_called_at IS NULL
          AND assigned_to IS NULL
          AND has_uz_phone = true
          AND (
              status = 'new'
              OR (disposition IN ('no_answer', 'busy', 'phone_off', 'unavailable')
                  AND disposition_at < now() - interval '3 days')
              OR (disposition IN ('not_talked', 'no_audio')
                  AND disposition_at < now() - interval '1 day')
              OR (status = 'blocked'
                  AND disposition_at < now() - interval '30 days')
              OR (status IN ('hot', 'warm')
                  AND (available_from IS NULL OR available_from <= CURRENT_DATE))
          )
          AND NOT EXISTS (
              SELECT 1 FROM call_bot.candidate_events
              WHERE contact_id = call_bot.contacts.id
                AND event_type IN (
                    'contact_archived',
                    'contact_joined_program',
                    'contact_not_joined_program'
                )
          )
        ORDER BY id DESC
        LIMIT p_count
        FOR UPDATE SKIP LOCKED
    ),
    updated AS (
        UPDATE call_bot.contacts c
        SET status = 'assigned',
            assigned_to = p_telegram_id,
            assigned_at = now(),
            disposition = NULL,
            disposition_at = NULL,
            disposition_by = NULL,
            noanswer_streak = 0,
            last_call_status = NULL,
            available_from = NULL
        FROM locked
        WHERE c.id = locked.id
        RETURNING c.*
    )
    SELECT * FROM updated ORDER BY id DESC;
END;
$$;
```

- [ ] **Step 4: Run — expect pass** (migration runner applies 013 on fixture entry)

Run: `pytest tests/call_bot/repositories/test_migration_013.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add db/migrations/call_bot/013_has_uz_phone.sql tests/call_bot/repositories/test_migration_013.py
git commit -m "feat(db): migration 013 has_uz_phone column + backfill + gate both assign fns"
```

---

### Task 6: repository writes `has_uz_phone` on create + allows it on update

**Files:**
- Modify: `call_bot/repositories/contact_repo.py`
- Test: `tests/call_bot/repositories/test_create_contact_has_uz_phone.py` (create)

- [ ] **Step 1: Write the failing test**

```python
from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from call_bot.repositories.contact_repo import ContactRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def test_create_contact_on_conn_persists_has_uz_phone(
    test_pool: asyncpg.Pool, _with_clean_db: None
) -> None:
    repo = ContactRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await repo.create_contact_on_conn(
            conn, name="t", telegram_id=42, has_uz_phone=True
        )
    val = await test_pool.fetchval(
        "SELECT has_uz_phone FROM call_bot.contacts WHERE id = $1", cid
    )
    assert val is True


def test_has_uz_phone_is_an_allowed_update_column() -> None:
    assert "has_uz_phone" in ContactRepository._ALLOWED_COLUMNS
```

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/call_bot/repositories/test_create_contact_has_uz_phone.py -q`
Expected: FAIL — `create_contact_on_conn() got an unexpected keyword argument 'has_uz_phone'`.

- [ ] **Step 3: Implement** — in `contact_repo.py`:
  (a) Add `"has_uz_phone",` to the `_ALLOWED_COLUMNS` frozenset.
  (b) Add `has_uz_phone: bool = False,` to `create_contact_on_conn`'s keyword-only params, and update the INSERT to include the column:

```python
        contact_id: int = await conn.fetchval(
            """INSERT INTO call_bot.contacts
               (name, city, age, height, weight, children_count,
                cesarean_count, blood_type, status, assigned_to,
                assigned_at, disposition, disposition_at, disposition_by,
                has_uz_phone)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8,
                       'hot', $9, now(), 'manually_added', now(), $9, $10)
               RETURNING id""",
            name,
            city,
            age,
            height,
            weight,
            children_count,
            cesarean_count,
            blood_type,
            telegram_id,
            has_uz_phone,
        )
```

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/call_bot/repositories/test_create_contact_has_uz_phone.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/contact_repo.py tests/call_bot/repositories/test_create_contact_has_uz_phone.py
git commit -m "feat(repo): persist has_uz_phone on create + allow it on field update"
```

---

### Task 7: `normalize_phones` — star-on-Uzbek + dialability (replaces `_validate_phones`)

**Files:**
- Modify: `call_bot/services/contact_form_service.py`
- Modify: `tests/call_bot/services/test_contact_form_service.py` (extend)

- [ ] **Step 1: Write the failing tests** — append:

```python
from dataclasses import replace as _dc_replace

import pytest

from call_bot.errors import PhoneValidationError
from call_bot.services.contact_form_service import PhoneUpdate, normalize_phones


def _ph(phone: str, *, primary: bool) -> PhoneUpdate:
    return PhoneUpdate(
        phone=phone,
        country_code="UZ",
        is_primary=primary,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


def test_single_uz_is_dialable_star_stays() -> None:
    out, has_uz = normalize_phones([_ph("+998901234567", primary=True)])
    assert has_uz is True
    assert out[0].is_primary is True


def test_star_moves_to_uz_when_primary_is_foreign() -> None:
    phones = [_ph("+79161234567", primary=True), _ph("+998901234567", primary=False)]
    out, has_uz = normalize_phones(phones)
    assert has_uz is True
    assert out[0].is_primary is False
    assert out[1].is_primary is True


def test_foreign_only_keeps_star_and_not_dialable() -> None:
    phones = [_ph("+79161234567", primary=True), _ph("+380931234567", primary=False)]
    out, has_uz = normalize_phones(phones)
    assert has_uz is False
    assert out[0].is_primary is True  # unchanged — never dialed anyway


def test_star_among_several_uz_is_respected() -> None:
    phones = [_ph("+998901234567", primary=False), _ph("+998331234567", primary=True)]
    out, has_uz = normalize_phones(phones)
    assert out[1].is_primary is True  # manager's UZ choice kept


def test_rejects_unsupported_country() -> None:
    with pytest.raises(PhoneValidationError) as e:
        normalize_phones([_ph("+4915123456789", primary=True)])
    assert e.value.message == "unsupported_country"


def test_rejects_more_than_five() -> None:
    with pytest.raises(PhoneValidationError):
        normalize_phones([_ph("+998901234567", primary=i == 0) for i in range(6)])
```

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/call_bot/services/test_contact_form_service.py -q`
Expected: FAIL — `cannot import name 'normalize_phones'`.

- [ ] **Step 3: Implement** — in `contact_form_service.py`:
  (a) imports: replace `from libs.common.phone import parse_uz_phone` with
  `from dataclasses import replace`
  `from libs.common.phone import ParsedPhone, PhoneFormError, parse_phone_for_form, parse_uz_phone`
  (also keep the existing top-level `import phonenumbers` only if still used elsewhere — after this task it is NOT; remove it).
  (b) REPLACE the whole `_validate_phones` function with `normalize_phones`:

```python
def normalize_phones(phones: list[PhoneUpdate]) -> tuple[list[PhoneUpdate], bool]:
    """Validate phones, enforce the ⭐-on-Uzbek invariant, compute has_uz_phone.

    Replaces _validate_phones. Per-number parsing lives in libs.common.phone;
    the business rules (Variant-A 7-country whitelist, star placement,
    dialability) live here in the service. Returns (corrected_phones,
    has_uz_phone). Raises PhoneValidationError with a code the webapp maps to a
    bilingual message: too_many_phones / exactly_one_primary / invalid_phone /
    unsupported_country.
    """
    if len(phones) > 5:
        raise PhoneValidationError("too_many_phones")
    if sum(1 for p in phones if p.is_primary) != 1:
        raise PhoneValidationError("exactly_one_primary")

    parsed: list[ParsedPhone] = []
    for p in phones:
        result = parse_phone_for_form(p.phone)
        if result is PhoneFormError.UNSUPPORTED_COUNTRY:
            raise PhoneValidationError("unsupported_country")
        if result is PhoneFormError.INVALID:
            raise PhoneValidationError("invalid_phone")
        parsed.append(result)

    uz_indices = [i for i, r in enumerate(parsed) if r.iso == "UZ"]
    has_uz = bool(uz_indices)
    star_moved = False
    if has_uz:
        current = next(i for i, p in enumerate(phones) if p.is_primary)
        if current not in uz_indices:
            target = uz_indices[0]
            phones = [
                replace(p, is_primary=(i == target)) for i, p in enumerate(phones)
            ]
            star_moved = True

    logger.info(
        "phones_normalized",
        count=len(phones),
        has_uz_phone=has_uz,
        star_moved_to_uz=star_moved,
    )
    return phones, has_uz
```

  (c) In `update_form`, REPLACE `_validate_phones(phones)` and the phone-write region with:

```python
        # Validate + enforce ⭐-on-Uzbek + compute dialability
        corrected_phones, has_uz_phone = normalize_phones(phones)

        fields: dict[str, object] = {
            "name": name.title() if name else name,
            "city": city.value if city else None,
            "age": age,
            "height": height,
            "weight": weight,
            "children_count": children_count,
            "cesarean_count": cesarean_count,
            "blood_type": blood_type.value if blood_type else None,
            "has_uz_phone": has_uz_phone,
        }

        await self._field_updater.update_fields(contact_id, fields)
        logger.info("form_fields_updated", contact_id=contact_id)

        phone_dicts = [_phone_to_dict(p) for p in corrected_phones]
        await self._phone_writer.replace_phones(contact_id, phone_dicts)
        logger.info(
            "form_phones_replaced", contact_id=contact_id, count=len(corrected_phones)
        )
```

  (d) In `create_contact`, REPLACE the `_validate_phones(phones)` + `phone_dicts` lines and pass `has_uz_phone` to the creator:

```python
        corrected_phones, has_uz_phone = normalize_phones(phones)
        phone_dicts = [_phone_to_dict(p) for p in corrected_phones]

        async with self._pool.acquire() as conn, conn.transaction():
            contact_id = await self._contact_creator.create_contact_on_conn(
                conn,
                name=name.title() if name else name,
                telegram_id=telegram_id,
                city=city.value if city else None,
                age=age,
                height=height,
                weight=weight,
                children_count=children_count,
                cesarean_count=cesarean_count,
                blood_type=blood_type.value if blood_type else None,
                has_uz_phone=has_uz_phone,
            )
            await self._phone_writer.replace_phones_on_conn(
                conn, contact_id, phone_dicts
            )
            await self._pipeline_entry.record_on_conn(
                conn,
                contact_id=contact_id,
                disposition=Disposition.MANUALLY_ADDED.value,
                telegram_id=telegram_id,
                source="webapp",
            )
```

  (e) Update the `RepoContactCreator` protocol (`call_bot/repositories/protocols.py` — `ContactCreator.create_contact_on_conn`) to add `has_uz_phone: bool = False` to its signature so mypy/tests agree.

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/call_bot/services/test_contact_form_service.py tests/call_bot/services/test_contact_form_pipeline_integration.py -q`
Expected: PASS. (If the integration test asserted the old `primary_must_be_uz` rejection, update it to assert `unsupported_country` / the new behaviour.)

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/contact_form_service.py call_bot/repositories/protocols.py tests/call_bot/services/test_contact_form_service.py
git commit -m "feat(form): normalize_phones enforces star-on-Uzbek + computes has_uz_phone"
```

---

### Task 8: webapp surfaces the `unsupported_country` 422 code

The route (`form.py:98`, `contact.py:69`) already maps `PhoneValidationError.message` → 422 `detail`. Only the client text map needs the new code.

**Files:**
- Modify: `webapp/src/i18n.js`

- [ ] **Step 1: Implement** — in `webapp/src/i18n.js`, inside `PHONE_ERRORS`, add after `invalid_phone`:

```js
  unsupported_country: {
    ru: "Этот код страны не поддерживается",
    uz: "Bu davlat kodi qo'llab-quvvatlanmaydi",
  },
```

- [ ] **Step 2: Verify the country drift-lock still passes** (this file changed)

Run: `pytest tests/libs/common/test_country_source_drift.py -q`
Expected: PASS (COUNTRY_CODES untouched).

- [ ] **Step 3: Commit**

```bash
git add webapp/src/i18n.js
git commit -m "feat(webapp): map unsupported_country 422 code to bilingual text"
```

---

### Task 9: dial guard in `on_call`

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Modify: `call_bot/features/trainee/handlers/card.py`
- Test: `tests/call_bot/features/trainee/handlers/test_card_dial_guard.py` (create)

- [ ] **Step 1: Write the failing test**

```python
"""Phase B: on_call refuses to dial a contact with no Uzbek number."""

from __future__ import annotations

from copy import replace
from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.features.trainee.handlers import card as card_mod
from call_bot.models.card_data import CardData
from call_bot.models.call_state import ContactState
from call_bot.models.contact_phone import ContactPhone


def _phone(phone: str) -> ContactPhone:
    return ContactPhone(
        id=1, contact_id=1, phone=phone, is_primary=True, created_at=datetime.now()
    )


@pytest.mark.asyncio
async def test_on_call_blocks_when_primary_not_uz(monkeypatch) -> None:
    fetcher = AsyncMock()
    fetcher.get_card_data.return_value = CardData(
        call_state=ContactState(), phones=[_phone("+79161234567")]
    )
    caller = AsyncMock()
    answer = type("A", (), {"text": None, "show_alert": False})()

    await card_mod.handle_on_call(
        bot=AsyncMock(),
        telegram_id=1,
        contact_id=1,
        callback_answer=answer,
        contact_caller=caller,
        card_fetcher=fetcher,
        webapp_url="http://x",
    )

    caller.call.assert_not_called()
    assert answer.text  # popup shown
```

(Adjust `ContactState()` construction to the model's real required fields — check `call_bot/models/call_state.py`; if it needs args, build a minimal valid instance via the existing test factory.)

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/call_bot/features/trainee/handlers/test_card_dial_guard.py -q`
Expected: FAIL — `handle_on_call` does not exist.

- [ ] **Step 3a: Add the template** — in `contact_card.py` add after `call_initiated`:

```python
    @staticmethod
    def dial_not_uz() -> str:
        return _t(
            ru="⚠️ Звонить можно только на узбекский номер",
            uz="⚠️ Faqat o'zbek raqamiga qo'ng'iroq qilish mumkin",
        )
```

- [ ] **Step 3b: Extract + guard** — in `card.py`, add at top `from libs.common.phone import parse_uz_phone`, then extract the call body into a module-level `handle_on_call` (mirroring `handle_on_contact`) and add the guard FIRST:

```python
async def handle_on_call(
    *,
    bot: Bot,
    telegram_id: int,
    contact_id: int,
    callback_answer: CallbackAnswer,
    contact_caller: ContactCaller,
    card_fetcher: CardDataFetcher,
    webapp_url: str,
) -> None:
    """Initiate a call — but only if the primary number is Uzbek (dialable).
    Belt-and-braces on top of the assign_batch has_uz_phone filter: a stale
    open card could still show 📞 for a now-foreign-only contact."""
    data = await card_fetcher.get_card_data(telegram_id, contact_id)
    primary = primary_phone(data.phones)
    if parse_uz_phone(primary) is None:
        callback_answer.text = ContactCardTemplates.dial_not_uz()
        callback_answer.show_alert = True
        logger.info(
            "dial_blocked_no_uz_phone", telegram_id=telegram_id, contact_id=contact_id
        )
        return

    new_state = await contact_caller.call(telegram_id, contact_id, primary)
    fire_and_forget_render(
        bot, telegram_id, replace(data, call_state=new_state), webapp_url=webapp_url
    )
    if new_state.started_at is not None:
        callback_answer.text = ContactCardTemplates.call_initiated()
```

Then make the `on_call` callback delegate to it (passing `settings.call.webapp_url` as `webapp_url`), matching how `on_contact` delegates to `handle_on_contact`.

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/call_bot/features/trainee/handlers/test_card_dial_guard.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py call_bot/features/trainee/handlers/card.py tests/call_bot/features/trainee/handlers/test_card_dial_guard.py
git commit -m "feat(card): dial-guard popup when no Uzbek number (not dialable)"
```

---

### Task 10: hide ⭐ on the potential card when no Uzbek number

**Files:**
- Modify: `potential/features/potential_pipeline/render/formatting.py`
- Test: `tests/potential/features/potential_pipeline/render/test_star_gated_on_uz.py` (create)

- [ ] **Step 1: Write the failing test**

```python
"""Phase B: ⭐ on the potential card is shown only when the contact is dialable."""

from __future__ import annotations

from datetime import datetime

from libs.models.contact import Contact
from libs.models.contact_phone import ContactPhone
from potential.features.potential_pipeline.render.formatting import format_card_header


def _contact(*, has_uz_phone: bool) -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": "T",
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "has_uz_phone": has_uz_phone,
        }
    )


def _phone() -> ContactPhone:
    return ContactPhone(
        id=1, contact_id=1, phone="+79161234567", is_primary=True,
        created_at=datetime.now(),
    )


def test_star_hidden_without_uz() -> None:
    header = format_card_header(_contact(has_uz_phone=False), [_phone()])
    assert "⭐" not in header


def test_star_shown_with_uz() -> None:
    header = format_card_header(_contact(has_uz_phone=True), [_phone()])
    assert "⭐" in header
```

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/potential/features/potential_pipeline/render/test_star_gated_on_uz.py -q`
Expected: FAIL — `test_star_hidden_without_uz` (⭐ shown regardless today).

- [ ] **Step 3: Implement** — in `formatting.py`:
  (a) change `_format_phone_row` signature + star line:

```python
def _format_phone_row(p: ContactPhone, index: int, *, show_star: bool) -> list[str]:
```
```python
    marks: list[str] = []
    if p.is_primary and show_star:
        marks.append("⭐")
```
  (b) change the call site in `format_card_header` (the `for i, p in enumerate(...)` loop):

```python
        for i, p in enumerate(phones, start=1):
            lines.extend(_format_phone_row(p, i, show_star=contact.has_uz_phone))
```

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/potential/features/potential_pipeline/render/test_star_gated_on_uz.py -q`
Expected: PASS. Then run the existing formatting tests: `pytest tests/potential/features/potential_pipeline/render/ -q` — fix any header snapshot that assumed an unconditional ⭐ (those contacts get `has_uz_phone=True` in the fixture).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/formatting.py tests/potential/features/potential_pipeline/render/test_star_gated_on_uz.py
git commit -m "feat(potential): hide ⭐ on card when contact has no Uzbek number"
```

---

### Task 11: ad-intake writes `has_uz_phone`

**Files:**
- Modify: `ad_telegram/repositories/ad_intake_repo.py`
- Modify: `ad_telegram/services/intake_service.py`
- Test: `tests/ad_telegram/services/test_intake_has_uz_phone.py` (create)

- [ ] **Step 1: Write the failing test**

```python
"""Phase B: ad intake computes + persists has_uz_phone via the shared helper."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from ad_telegram.models.intake import ManagerSeat
from ad_telegram.services.intake_service import IntakeService


@pytest.mark.asyncio
async def test_create_passes_has_uz_phone_true() -> None:
    repo = AsyncMock()
    repo.acquire.return_value.__aenter__.return_value = (conn := AsyncMock())
    conn.transaction.return_value.__aenter__.return_value = None
    repo.find_live_contact_by_phone_on_conn.return_value = None
    repo.get_ad_receiver_seats_on_conn.return_value = [
        ManagerSeat(telegram_id=7, pseudonym="A", last_assigned_at=None)
    ]
    repo.get_active_seats_on_conn.return_value = []
    repo.create_ad_contact_on_conn.return_value = 99

    svc = IntakeService(repo)
    await svc.submit(telegram_id=1, name="T", age=30, phone_e164="+998901234567")

    _, kwargs = repo.create_ad_contact_on_conn.call_args
    assert kwargs["has_uz_phone"] is True
```

(Match the AsyncMock acquire/transaction shape used by the existing ad intake tests in `tests/ad_telegram/services/`; reuse their fixtures if present.)

- [ ] **Step 2: Run — expect failure**

Run: `pytest tests/ad_telegram/services/test_intake_has_uz_phone.py -q`
Expected: FAIL — `create_ad_contact_on_conn` has no `has_uz_phone` kwarg.

- [ ] **Step 3: Implement**
  (a) `ad_intake_repo.py` — add `has_uz_phone: bool` keyword to `create_ad_contact_on_conn` and write it:

```python
    async def create_ad_contact_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        name: str,
        age: int,
        source: str,
        assigned_to: int | None,
        has_uz_phone: bool,
    ) -> int:
        contact_id: int = await conn.fetchval(
            """INSERT INTO call_bot.contacts
                   (name, age, status, assigned_to, assigned_at, source,
                    has_uz_phone)
               VALUES ($1, $2, 'assigned', $3::bigint,
                       CASE WHEN $3::bigint IS NULL THEN NULL ELSE now() END, $4, $5)
               RETURNING id""",
            name,
            age,
            assigned_to,
            source,
            has_uz_phone,
        )
        logger.info(
            "ad_lead_created",
            contact_id=contact_id,
            assigned_to=assigned_to,
            source=source,
        )
        return contact_id
```
  (b) Update the `AdIntakeRepo` protocol (`ad_telegram/services/protocols.py`) signature to match.
  (c) `intake_service.py` — add `from libs.common.phone import has_uz_number`, compute once, pass to the create call:

```python
        phone = normalize_phone(phone_e164)  # digits, no '+'
        dialable = has_uz_number([phone])
        async with self._repo.acquire() as conn, conn.transaction():
            ...
            contact_id = await self._repo.create_ad_contact_on_conn(
                conn,
                name=name,
                age=age,
                source=TELEGRAM_AD,
                assigned_to=assigned_to,
                has_uz_phone=dialable,
            )
```

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/ad_telegram/ -q`
Expected: PASS (existing ad tests updated for the new kwarg if they construct the repo mock with `spec`).

- [ ] **Step 5: Commit**

```bash
git add ad_telegram/repositories/ad_intake_repo.py ad_telegram/services/intake_service.py ad_telegram/services/protocols.py tests/ad_telegram/services/test_intake_has_uz_phone.py
git commit -m "feat(ad): compute + persist has_uz_phone on ad-lead create"
```

---

### Task 12: webapp form — country pre-select + remove foreign-primary blocks

**Files:**
- Modify: `webapp/app.js`
- Modify: `webapp/src/ui/screens/phone-edit.js`

- [ ] **Step 1: Implement `app.js`** — read the `country` param and assemble the full number for the create-prefill.
  (a) Add to the import block at the top: `import { assemblePhone } from "./src/utils/phone.js";`
  (b) After `const prefillPhone = params.get("phone") || "";` add:

```js
const prefillCountry = params.get("country") || "UZ";
```
  (c) In the `mode === "create"` branch, change the prefill phone object so `phone` is the full international number and `country_code` is the param:

```js
  const formData = prefillPhone
    ? {
        ...EMPTY_FORM,
        phones: [{
          id: -1,
          phone: assemblePhone(prefillCountry, prefillPhone),
          country_code: prefillCountry,
          is_primary: true,
          has_telegram: false,
          telegram_username: null,
          has_whatsapp: false,
        }],
      }
    : EMPTY_FORM;
```

- [ ] **Step 2: Implement `phone-edit.js`** — remove the two foreign-primary blocks; the server now fixes the star.
  (a) In `onDone` DELETE the block (lines ~213–219):

```js
      // A primary phone must be Uzbek (Обзвон dials it; only UZ is dialable).
      const isPrimary = phone?.is_primary ?? false;
      if (isPrimary && currentCountry !== "UZ") {
        phoneSection.showError(PHONE_ERRORS.primary_must_be_uz[lang]);
        tg?.HapticFeedback?.notificationOccurred("error");
        return;
      }
```
  (b) In `onMakePrimary` DELETE the leading block (lines ~258–264):

```js
      // Обзвон dials the primary number; only Uzbek mobiles are dialable.
      if (currentCountry !== "UZ") {
        phoneSection.showError(PHONE_ERRORS.primary_must_be_uz[lang]);
        tg?.HapticFeedback?.notificationOccurred("error");
        return;
      }
```
  Leave the digit/length validation (`validatePhoneNumber`) intact in both. `primary_must_be_uz` is now unreferenced — remove its entry from `PHONE_ERRORS` in `i18n.js` only after `grep -rn "primary_must_be_uz" webapp/` shows zero remaining references.

- [ ] **Step 3: Verify** — `grep -rn "primary_must_be_uz" webapp/` returns nothing; country drift-lock still green:

Run: `pytest tests/libs/common/test_country_source_drift.py -q`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add webapp/app.js webapp/src/ui/screens/phone-edit.js webapp/src/i18n.js
git commit -m "feat(webapp): country pre-select on prefill + allow foreign primary (server fixes star)"
```

---

### Task 13: FINAL — spec sync (manager + system PAIRS) + logging registry

Per CLAUDE.md §SPEC SYNC. **Subagents forbidden.** Run the full suite first (`pytest tests/call_bot/ tests/libs/ tests/potential/ tests/ad_telegram/ -q`) so the specs describe shipped, green behaviour. Manager specs are ENGLISH prose + screen mock-ups; EVERY RU/UZ on-screen string goes ONLY into the `## Все строки (RU / UZ)` table, UZ taken VERBATIM from the code written in Tasks 3/7/8/9. The `tests/libs/docs/` drift-lock fails on any Cyrillic outside those tables.

- [ ] **Step 1: Register logging events** — in `docs/logging-events.md` add the new snake_case events with their keys: `phone_rejected_invalid` (telegram_id, entered), `phone_rejected_unsupported_country` (telegram_id, entered), `phones_normalized` (count, has_uz_phone, star_moved_to_uz), `dial_blocked_no_uz_phone` (telegram_id, contact_id). Note: `entered` carries the full phone (PII allowed in logs per logging.md §2).

- [ ] **Step 2: Manager + system pairs** — update/refresh each PAIR to match shipped code. Build each `## Все строки (RU / UZ)` table by grepping the feature's `_t(ru=…, uz=…)`:
  - `docs/call/add-contact.md` (+ `docs/call/system/add-contact.md`) — phone accepted WITHOUT `+`; bot auto-splits into (country + local) and opens the form with both pre-filled; TWO reject messages (`phone_invalid`, `phone_unsupported_country` with the 7-flag list). Add both strings to the RU/UZ table.
  - `docs/call/phones.md` (+ `system/contact-phones.md`) — only a contact with ≥1 Uzbek number is dialable; ⭐ always ends up on an Uzbek number when one exists (manager's Uzbek choice respected, else the first Uzbek); the manager may now mark any number primary, the server fixes it on save; system twin documents `has_uz_phone` (derived, recomputed on every phone write, never touches status), the mixed `+`/no-`+` storage, and the backfill regex.
  - `docs/call/obzvon-guide.md`, `docs/call/batch-list.md` (+ system twins) — a foreign-only contact never appears in the обзвон batch/list; system twins note BOTH `assign_batch` + `assign_priority_batch` carry `has_uz_phone = true`.
  - `docs/call/calling.md` (+ `system/calling.md`) — **ADD** the dial-guard popup row (`dial_not_uz`) to the RU/UZ table and a mock-up of pressing `[📞]` on a non-dialable contact. **⚠️ COORDINATE WITH PHASE A:** re-read `calling.md` at execute time; Phase A (Bug 9) edits the card LAYOUT. ADD the dial-guard content; do NOT remove Phase A's layout deltas. If Phase A has not landed yet, add only the popup; if it has, append below it.
  - `docs/ad_telegram/ad-intake.md` (+ `system/ad-intake.md`) — ad leads route through the shared `has_uz_number`; an Uzbek ad number → dialable; system twin states the W2 `parked` status is DROPPED (link forward: W2's design will point here).
  - `docs/webapp/add-contact.md` and `docs/webapp/edit-form.md` (+ CREATE `docs/webapp/system/add-contact.md` + `docs/webapp/system/edit-form.md` twins) — form opens with country pre-selected + local digits; ⭐ tappable on any number (foreign no longer blocked client-side); server fixes ⭐-on-Uzbek on save; new `unsupported_country` 422 code → bilingual text. (webapp is not an assistant-skill project, but the two-spec rule is honored.)

- [ ] **Step 3: Drift-lock + suite green**

Run: `pytest tests/libs/docs/ -q` (no Cyrillic outside RU/UZ tables)
Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/ad_telegram/ -q`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/
git commit -m "docs(phase-b): sync manager+system spec pairs + logging events for phones & dialability"
```

---

## Self-review

**Spec coverage:** Bug 1 (Task 3), Bug 2 country split (Tasks 1, 3, 12), `has_uz_phone` column+backfill (Task 5), both assign-fn gates (Task 5 — design miss caught), 3 write points (create Task 6/7, update Task 7, ad-intake Task 11), dial guard (Task 9), ⭐-on-Uzbek invariant (Task 7), ⭐ hidden on potential card (Task 10), webapp prefill + unblock foreign primary (Task 12), `unsupported_country` surfaces (bot Task 3, server Task 7, webapp Task 8), W2 `parked` dropped (Task 13 spec), single-source via drift-lock (Task 2), all 4 open items resolved (texts in "Canonical NEW strings"; 7-country source = `libs/common/phone.py` + drift-lock; helper split = libs primitives + service orchestration; webapp files = `add-contact.md`/`edit-form.md` + system twins). Logging per logging.md (Task 13 registry + per-task INFO events; behavioural capture inherited).

**Placeholder scan:** Only deliberate "match the existing fixture name" notes (clean-DB fixture, ContactState construction, ad-intake mock shape) where the exact local helper must be confirmed at execute time; all production code is complete.

**Type consistency:** `parse_phone_for_form` → `ParsedPhone | PhoneFormError` used identically in Tasks 1/3/7; `normalize_phones` → `tuple[list[PhoneUpdate], bool]` consumed in update + create; `create_contact_on_conn(..., has_uz_phone)` matches repo (Task 6), protocol (Task 7e), ad repo (Task 11); `has_uz_number(Iterable[str])` used in Task 11; `Contact.has_uz_phone` defined (Task 4) and read (Task 10).
