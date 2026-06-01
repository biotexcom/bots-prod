# Card / Form Bugfixes Implementation Plan

> **For agentic workers:** Execute task-by-task in MAIN CONTEXT per `superpowers:executing-plans` (subagents are FORBIDDEN in Execute per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Three independent trainee-facing fixes bundled into one phase: (A) clickable WhatsApp/Telegram icons + ⭐ primary marker on both contact cards, (B) content-filter replies follow the user's language instead of always Russian, (C) the webapp form's primary phone may only be Uzbek (+998).

**Architecture:** A — one shared pure formatter `libs/templates/phone_block.py` consumed by both card renderers (DRY per `templates.md §12`); plain emoji inside `<a href>` links (custom `<tg-emoji>` cannot nest in `<a>`). B — defer `_t(ru, uz)` resolution from startup to send-time by switching `ContentRule.error_msg` / `ContentFilterMiddleware._default_msg` from `str` to `Callable[[], str]`, resolved inside the request where `LangMiddleware` has set `_lang_var`. C — defense-in-depth: a client guard in `phone-edit.js` plus a server guard in the single write-path chokepoint `_validate_phones`.

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka, FastAPI, structlog, pytest-asyncio; vanilla-JS Telegram Mini App (`webapp/`).

**The three fixes are INDEPENDENT** (different surfaces/layers). They are kept as three separate task groups (A / B / C), each red→green→commit on its own, followed by one final docs-only SPEC-SYNC task.

---

## Read before executing — MANDATORY audit trail

### Skills READ in main context (one-line why)
- **telegram-features** — A emits `<a href>` links rendered via the bot's global `parse_mode=HTML` (`infra.py:62 DefaultBotProperties(parse_mode=ParseMode.HTML)`); confirmed `<tg-emoji>` cannot nest in `<a>` so plain emoji is required, and HTML must be escaped at the embedding boundary.
- **python-testing-strategies** — every task is TDD: unit tests at the formatter/service boundary, AAA structure, `AsyncMock` only at boundaries, `@pytest.mark.asyncio(loop_scope="session")` per existing convention.
- **test-quality** — A's formatter has many marker-combination branches and B's callable-resolution + C's `country_code != "UZ"` guard are exactly the boundary logic mutation testing targets; tests parametrize the branch matrix.
- **structured-logging** — verify no new silent failure path; B keeps the existing `content_blocked` DEBUG log; C reuses the existing `PhoneValidationError` surfaced by the route (no new swallow).
- **fastapi-patterns** — C's server guard raises `PhoneValidationError`, already mapped to HTTP 422 in BOTH `form.py:98` (PUT/update) and `contact.py:69` (POST/create) per Pattern 4/5 (`detail` = error code, frontend localizes).
- **python-idioms** — formatter uses guard clauses + comprehensions; C guard is a flat guard clause; no anti-patterns (no `range(len)`, no bare except, no mutable defaults).

### Skills SKIPPED (one-line proof)
- **postgres-patterns** — no migration, no SQL, no query change; phones are already stored; `_validate_phones` is pure Python.
- **python-performance** — no hot loop / data-structure choice; formatter is O(n) over ≤5 phones (DB trigger caps at 5).
- **async-python-patterns** — no new task/cancellation/fire-and-forget; the formatter and guard are sync, B's resolution is a sync call inside an already-async `_block`.
- **python-layered-architecture** — no new layer/module beyond one shared `libs/templates/` formatter, which IS the established pattern (`templates.md §12`).
- **python-design-patterns** — no new abstraction/class hierarchy; B is a `str`→`Callable` field swap, A is a pure function, C is a guard clause.
- **error-handling-patterns** — reuses the existing `PhoneValidationError`; no new exception type, no new `except`, no retry; handler matrix unchanged.
- **docker-patterns / docker-networking-images** — no container/compose/volume change.
- **redis-patterns** — no Redis data-structure or access change (B reads `_lang_var` contextvar, not Redis).
- **mock-sync / mock parity** — no NEW Telegram API method and no new registered update type (styled buttons + `<a href>` already in use); confirmed — no `/mock-sync` needed.

---

## File Map

**Group A — clickable icons + ⭐ (both cards)**
- Create: `libs/templates/phone_block.py` — shared phone-block formatter `format_phone_block(phones)`.
- Create: `tests/libs/templates/test_phone_block.py` — formatter unit tests.
- Create: `tests/libs/templates/test_phone_block_both_cards.py` — both-cards-identical-block test.
- Modify: `potential/features/potential_pipeline/render/header.py` — call `format_phone_block`; DELETE `_primary_username`; drop the `phone_format` import.
- Delete: `potential/features/potential_pipeline/render/phone_format.py` — replaced by the shared formatter.
- Delete: `tests/potential/features/potential_pipeline/render/test_phone_format.py` — tests the deleted module.
- Modify: `tests/potential/features/potential_pipeline/render/test_custom_emoji_markers.py` — remove `TestPhoneFormatMarkers` (imports deleted `_markers`); KEEP `TestListFormattingMarkers` (list-row, out of scope).
- Modify: `call_bot/features/trainee/templates/contact_card.py` — phone lines via `format_phone_block`.

**Group B — content-filter language**
- Modify: `libs/middleware/dialog/content_filter.py` — `error_msg` / `_default_msg` → `Callable[[], str]`; `_block` resolves the callable.
- Modify: `main.py:86` — `default_msg=ContentFilterTemplates.use_menu_buttons` (drop `()`).
- Modify: `call_bot/features/trainee/handlers/__init__.py:51` — `error_msg=ContentFilterTemplates.send_text` (drop `()`).
- Modify: `potential/features/potential_pipeline/handlers/__init__.py:234,238,251` — `send_text`, `translation_in_progress` ×2 (drop `()`).
- Modify: `ad_telegram/features/intake/__init__.py:54,62,76` — `send_text_formal`, `use_menu_buttons`, `post_submit_hint` (drop `()`).
- Modify (7 test files, callable signature): `tests/libs/middleware/test_content_filter.py`, `test_content_filter_register.py`, `test_content_filter_global.py`, `test_content_filter_no_state.py`; `tests/libs/common/test_discovery_async.py`; `tests/ad_telegram/features/intake/test_flow.py`, `test_content_rules_drift.py`.
- Create test: regression + re-register-identity assertions added to `tests/libs/middleware/test_content_filter.py`.

**Group C — primary phone must be Uzbek**
- Modify: `call_bot/services/contact_form_service.py:_validate_phones` — UZ guard after `exactly_one_primary`.
- Modify: `webapp/src/ui/screens/phone-edit.js` — guard in `onMakePrimary()` + `onDone()`.
- Modify: `webapp/src/i18n.js` — new `PHONE_ERRORS.primary_must_be_uz` RU/UZ.
- Modify test: `tests/call_bot/services/test_contact_form_service.py` (or the existing `_validate_phones` test file — locate via grep in C1) — UZ-guard cases.

**Final — SPEC SYNC (docs only, `docs/<project>/`)**
- Modify: `docs/call/trainee/call.md` (Обзвон card phone display), `docs/call/trainee/edit-contact.md` (form primary-UZ rule), `docs/potential/main-card.md` (Потенциальные card phone display), and the content-filter-language note where the reply wording is documented (`docs/call/rules.md` / `docs/ad_telegram/ad-intake.md` — confirm via grep).

---

## Canonical phone-block format (A — both cards converge here)

- **Format-agnostic on the stored string** — there is NO Pydantic validator on `ContactPhone.phone`; real rows hold BOTH `+998901234567` and `998901234567`. Display the phone AS-IS (HTML-escaped); build link digits with `re.sub(r"\D", "", phone)`.
- **Per-line shape:** anchor line `📞{phone}{markers}`; every continuation line `   {phone}{markers}` (3-space indent, NO `📞`). No space between `📞` and the phone; markers concatenated directly after the phone (matches the existing Потенциальные layout and `test_header.py:107` `"📞+998901234567"`).
- **Ordering:** primary phone first, then the rest in original order; if there is no primary, all phones in original order with the first as anchor.
- **markers** (in this exact order, each independent):
  - `⭐` when `is_primary` (shown for ANY primary regardless of messenger flags).
  - `<a href="https://wa.me/{digits}">💬</a>` when `has_whatsapp` (digits-only — `wa.me/+…` is invalid).
  - Telegram part when `has_telegram`: if `telegram_username` set → `<a href="https://t.me/{username}">@{username}</a>` (strip a leading `@` from the stored value first; HTML-escape username); else → `<a href="https://t.me/+{digits}">📱</a>` (ALWAYS prefix `+` to the stripped digits).
  - no flag → nothing.
- **Escaping:** HTML-escape the phone display text AND the username at the `<a>` boundary (both cards render HTML globally).
- **Empty/`None` phones → return `""`.**
- This SUPERSEDES Потенциальные's old layout (username was on its own indented line and only for the primary). New: `@username` is INLINE and PER-PHONE. The Обзвон card gains `⭐` + icons + inline `@username` it never had, and LOSES its old `<code>` wrapping — intended convergence (both cards produce an identical block).

---

## Task A1: Shared phone-block formatter

**Files:**
- Create: `libs/templates/phone_block.py`
- Test: `tests/libs/templates/test_phone_block.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/libs/templates/test_phone_block.py`:

```python
"""Unit tests for the shared phone-block formatter (Group A)."""

from __future__ import annotations

from datetime import UTC, datetime

from libs.models.contact_phone import ContactPhone
from libs.templates.phone_block import format_phone_block


def _phone(
    pid: int = 1,
    phone: str = "+998901234567",
    *,
    is_primary: bool = False,
    has_whatsapp: bool = False,
    has_telegram: bool = False,
    telegram_username: str | None = None,
) -> ContactPhone:
    return ContactPhone(
        id=pid,
        contact_id=1,
        phone=phone,
        country_code="UZ",
        is_primary=is_primary,
        has_whatsapp=has_whatsapp,
        has_telegram=has_telegram,
        telegram_username=telegram_username,
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
    )


def test_empty_list_returns_empty_string() -> None:
    assert format_phone_block([]) == ""


def test_primary_marker_only() -> None:
    out = format_phone_block([_phone(is_primary=True)])
    assert out == "📞+998901234567⭐"


def test_whatsapp_link_uses_digits_only() -> None:
    out = format_phone_block([_phone(phone="+998901234567", has_whatsapp=True)])
    assert '<a href="https://wa.me/998901234567">💬</a>' in out
    assert "wa.me/+" not in out


def test_telegram_username_link_inline() -> None:
    out = format_phone_block(
        [_phone(has_telegram=True, telegram_username="masha")]
    )
    assert '<a href="https://t.me/masha">@masha</a>' in out


def test_telegram_no_username_uses_tme_plus_digits() -> None:
    out = format_phone_block([_phone(phone="998901234567", has_telegram=True)])
    assert '<a href="https://t.me/+998901234567">📱</a>' in out


def test_marker_order_star_whatsapp_telegram() -> None:
    out = format_phone_block(
        [
            _phone(
                is_primary=True,
                has_whatsapp=True,
                has_telegram=True,
                telegram_username="masha",
            )
        ]
    )
    star = out.index("⭐")
    wa = out.index("wa.me")
    tg = out.index("t.me")
    assert star < wa < tg


def test_star_independent_of_messenger_flags() -> None:
    # Primary with NO messenger flags still shows ⭐.
    out = format_phone_block([_phone(is_primary=True)])
    assert "⭐" in out
    assert "wa.me" not in out
    assert "t.me" not in out


def test_primary_sorted_first_continuation_has_no_phone_emoji() -> None:
    phones = [
        _phone(pid=1, phone="998900000001"),
        _phone(pid=2, phone="998900000002", is_primary=True),
    ]
    out = format_phone_block(phones)
    lines = out.split("\n")
    assert lines[0] == "📞998900000002⭐"
    assert lines[1] == "   998900000001"
    assert "📞" not in lines[1]


def test_no_primary_first_phone_is_anchor() -> None:
    phones = [_phone(pid=1, phone="998900000001"), _phone(pid=2, phone="998900000002")]
    out = format_phone_block(phones)
    lines = out.split("\n")
    assert lines[0] == "📞998900000001"
    assert lines[1] == "   998900000002"
    assert "⭐" not in out


def test_strips_leading_at_from_username() -> None:
    out = format_phone_block(
        [_phone(has_telegram=True, telegram_username="@masha")]
    )
    assert "@@" not in out
    assert '<a href="https://t.me/masha">@masha</a>' in out


def test_html_escapes_username_and_phone() -> None:
    out = format_phone_block(
        [_phone(phone="<b>998</b>", has_telegram=True, telegram_username="<i>x</i>")]
    )
    assert "<b>998</b>" not in out
    assert "&lt;b&gt;998&lt;/b&gt;" in out
    assert "<i>x</i>" not in out
    assert "&lt;i&gt;x&lt;/i&gt;" in out


def test_format_agnostic_displays_phone_as_is() -> None:
    # Stored WITHOUT leading '+' → displayed without '+', link still digits-only.
    out = format_phone_block([_phone(phone="998901234567", has_whatsapp=True)])
    assert "📞998901234567" in out
    assert "wa.me/998901234567" in out
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/templates/test_phone_block.py -q`
Expected: FAIL — `ModuleNotFoundError: libs.templates.phone_block`.

- [ ] **Step 3: Write the formatter**

Create `libs/templates/phone_block.py`:

```python
"""Shared phone-block formatter for contact cards (Обзвон + Потенциальные).

One multi-line block. Format-agnostic on the stored phone string (some rows
hold "+998…", some "998…"; CSV imports may lack the "+"). Display text is the
phone AS-IS (HTML-escaped); link hrefs are built from digits-only.

Per-line shape (icons inline, in this order):
    📞{phone}{markers}   ← anchor line (primary first, else the first phone)
       {phone}{markers}   ← continuation lines (3-space indent, no 📞)

markers = ⭐(if primary) 💬(wa.me link, if has_whatsapp) Telegram-part(if
has_telegram): @{username} as a t.me link when telegram_username is set, else
📱 t.me/+digits link.

Plain emoji inside <a href> (NOT custom <tg-emoji> — it cannot nest in <a>).
Both cards render with parse_mode="HTML" (global DefaultBotProperties); the
phone text and username are HTML-escaped at this boundary.
"""

from __future__ import annotations

import html as _html
import re

from libs.models.contact_phone import ContactPhone

_NON_DIGIT = re.compile(r"\D")


def _digits(phone: str) -> str:
    return _NON_DIGIT.sub("", phone)


def _markers(phone: ContactPhone) -> str:
    parts: list[str] = []
    if phone.is_primary:
        parts.append("⭐")
    digits = _digits(phone.phone)
    if phone.has_whatsapp:
        parts.append(f'<a href="https://wa.me/{digits}">💬</a>')
    if phone.has_telegram:
        username = (phone.telegram_username or "").lstrip("@")
        if username:
            safe = _html.escape(username)
            parts.append(f'<a href="https://t.me/{safe}">@{safe}</a>')
        else:
            parts.append(f'<a href="https://t.me/+{digits}">📱</a>')
    return "".join(parts)


def _line(phone: ContactPhone, *, anchor: bool) -> str:
    prefix = "📞" if anchor else "   "
    return f"{prefix}{_html.escape(phone.phone)}{_markers(phone)}"


def format_phone_block(phones: list[ContactPhone]) -> str:
    """Build the card phone block, or "" when there are no phones."""
    if not phones:
        return ""
    primary = next((p for p in phones if p.is_primary), None)
    if primary is not None:
        ordered = [primary, *(p for p in phones if p is not primary)]
    else:
        ordered = list(phones)
    return "\n".join(
        _line(p, anchor=(i == 0)) for i, p in enumerate(ordered)
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/templates/test_phone_block.py -q`
Expected: PASS (12 tests).

- [ ] **Step 5: Commit**

```bash
git add libs/templates/phone_block.py tests/libs/templates/test_phone_block.py
git commit -m "feat(libs): shared clickable phone-block formatter for contact cards"
```

---

## Task A2: Rewire Потенциальные main card to the shared formatter

**Files:**
- Modify: `potential/features/potential_pipeline/render/header.py`
- Test: `tests/potential/features/potential_pipeline/render/test_header.py` (verify stays green)

- [ ] **Step 1: Edit `header.py` — swap the import**

Replace:

```python
from potential.features.potential_pipeline.render.phone_format import (
    format_phones_block,
)
```

with:

```python
from libs.templates.phone_block import format_phone_block
```

- [ ] **Step 2: Edit `header.py` — delete `_primary_username` and use the shared formatter**

Delete the entire `_primary_username` function (lines 86–91):

```python
def _primary_username(card: PotentialCardData) -> str | None:
    """Lift the telegram_username from the primary phone (if any)."""
    primary = next((p for p in card.phones if p.is_primary), None)
    if primary and primary.telegram_username:
        return primary.telegram_username
    return None
```

In `build_main_card_header`, replace:

```python
    phones_block = format_phones_block(card.phones, _primary_username(card))
```

with:

```python
    phones_block = format_phone_block(card.phones)
```

- [ ] **Step 3: Run the potential render tests**

Run: `pytest tests/potential/features/potential_pipeline/render/test_header.py tests/potential/features/potential_pipeline/render/test_main_card_uses_universal_header.py tests/potential/features/potential_pipeline/render/test_sub_cards_use_universal_header.py -q`
Expected: PASS. `test_header.py` asserts `"📞+998901234567"` and `"@masha_ivanova"` substrings — both still hold (the fixture phone has `telegram_username="masha_ivanova"`; the username is now inline inside an `<a>`). The HTML-escape-name test still passes (name escaping is in `_name_line`, untouched).

- [ ] **Step 4: Commit**

```bash
git add potential/features/potential_pipeline/render/header.py
git commit -m "refactor(potential): main card uses shared clickable phone-block formatter"
```

---

## Task A3: Delete the obsolete `phone_format.py` and fix its tests

**Files:**
- Delete: `potential/features/potential_pipeline/render/phone_format.py`
- Delete: `tests/potential/features/potential_pipeline/render/test_phone_format.py`
- Modify: `tests/potential/features/potential_pipeline/render/test_custom_emoji_markers.py`

- [ ] **Step 1: Confirm no remaining importers**

Run: `grep -rn "phone_format\|format_phones_block" --include='*.py' | grep -v __pycache__`
Expected: only `test_custom_emoji_markers.py` (imports `_markers`) and `test_no_relative_date_phrasing.py:44` (a string literal `"phone_format.py"` in a doc-style list, NOT an import — verify it is a plain string, leave it). `header.py` must NO longer appear. If any production module still imports it, STOP — that surface was missed.

- [ ] **Step 2: Delete the module and its test**

```bash
git rm potential/features/potential_pipeline/render/phone_format.py
git rm tests/potential/features/potential_pipeline/render/test_phone_format.py
```

- [ ] **Step 3: Edit `test_custom_emoji_markers.py` — drop the deleted-module tests, keep the list-row tests**

Remove the import line `from potential.features.potential_pipeline.render.phone_format import (_markers,)` and the ENTIRE `class TestPhoneFormatMarkers:` (every method in it calls `_markers`). KEEP `class TestListFormattingMarkers:` (it imports `_format_phone_row` from `formatting.py`, the LIST row — explicitly out of scope; the list keeps custom-emoji markers).

- [ ] **Step 4: Run the affected tests**

Run: `pytest tests/potential/features/potential_pipeline/render/test_custom_emoji_markers.py -q`
Expected: PASS (only the `TestListFormattingMarkers` cases remain).

- [ ] **Step 5: Commit**

```bash
git add tests/potential/features/potential_pipeline/render/test_custom_emoji_markers.py
git commit -m "refactor(potential): delete obsolete phone_format module (replaced by shared formatter)"
```

---

## Task A4: Rewire Обзвон card to the shared formatter

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Test: `tests/call_bot/features/trainee/test_templates.py` (verify stays green)

- [ ] **Step 1: Edit `contact_card.py` — add the runtime import**

At the top of the file (after the existing `from libs.i18n import ...`), add:

```python
from libs.templates.phone_block import format_phone_block
```

(The existing `if TYPE_CHECKING: from call_bot.models.contact_phone import ContactPhone` stays — it is the type used in the signature; `call_bot.models.contact_phone` re-exports the libs model, so it is the same class the formatter accepts.)

- [ ] **Step 2: Edit `contact_card.py` — replace the phone lines**

In `contact_card(...)`, replace:

```python
        if phones:
            primary = next((p for p in phones if p.is_primary), phones[0])
            lines.append(f"\U0001f4de <code>{primary.phone}</code>")
            for p in phones:
                if p is not primary:
                    lines.append(f"   \U0001f4de <code>{p.phone}</code>")
```

with:

```python
        if phones:
            block = format_phone_block(phones)
            if block:
                lines.append(block)
```

- [ ] **Step 3: Run the call_bot template + render tests**

Run: `pytest tests/call_bot/features/trainee/test_templates.py tests/call_bot/features/trainee/test_render.py tests/call_bot/features/trainee/test_templates_hypothesis.py tests/call_bot/features/trainee/test_card_refresh.py -q`
Expected: PASS. These assert the phone string is PRESENT (`"+998901234567" in result`, `phone in result`) — still true with the new format. `test_card_refresh.py:44` asserts `📞` in `refresh_too_early()` (an unrelated template method) — unaffected. If `test_templates_hypothesis.py::test_phone_always_present_in_card` fails for a generated phone containing `&`/`<`/`>`, the formatter HTML-escapes it; adjust that test to compare against `html.escape(phone)` (note this in the commit).

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py tests/call_bot/features/trainee/
git commit -m "feat(call): Обзвон card uses shared clickable phone-block formatter"
```

---

## Task A5: Both-cards-identical-block test

**Files:**
- Test: `tests/libs/templates/test_phone_block_both_cards.py`

- [ ] **Step 1: Write the test**

Create `tests/libs/templates/test_phone_block_both_cards.py`:

```python
"""Both contact cards embed the identical shared phone block (Group A).

Covers the design's '⭐ and 💬 coexist on the same line' requirement and the
'both cards produce identical output' guarantee.
"""

from __future__ import annotations

from datetime import UTC, datetime

from call_bot.models.contact import Contact
from call_bot.features.trainee.templates.contact_card import ContactCardTemplates
from libs.i18n import _lang_var
from libs.models.contact_phone import ContactPhone
from libs.templates.phone_block import format_phone_block
from potential.features.potential_pipeline.render.header import build_main_card_header
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


def _phones() -> list[ContactPhone]:
    return [
        ContactPhone(
            id=1,
            contact_id=1,
            phone="+998901234567",
            country_code="UZ",
            is_primary=True,
            has_whatsapp=True,
            has_telegram=True,
            telegram_username="masha",
            created_at=datetime(2026, 5, 1, tzinfo=UTC),
        ),
    ]


def _contact() -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": "Anna",
            "age": 28,
            "created_at": datetime(2026, 1, 1),
            "updated_at": datetime(2026, 1, 1),
        }
    )


def _card(phones: list[ContactPhone]) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=phones,
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def test_star_and_whatsapp_coexist_in_block() -> None:
    block = format_phone_block(_phones())
    assert "⭐" in block
    assert "wa.me/998901234567" in block
    # Same line: ⭐ then 💬 link before the next newline.
    first_line = block.split("\n")[0]
    assert "⭐" in first_line and "wa.me" in first_line


def test_both_cards_embed_identical_block() -> None:
    _lang_var.set("ru")
    phones = _phones()
    block = format_phone_block(phones)

    obzvon = ContactCardTemplates.contact_card(
        name="Anna",
        city=None,
        age=28,
        height=None,
        weight=None,
        children_count=None,
        cesarean_count=None,
        blood_type=None,
        phones=phones,
    )
    potential = build_main_card_header(_card(phones))

    assert block in obzvon
    assert block in potential
```

- [ ] **Step 2: Run it**

Run: `pytest tests/libs/templates/test_phone_block_both_cards.py -q`
Expected: PASS. If `Contact.model_validate` requires more fields, mirror the minimal payload used in `tests/potential/features/potential_pipeline/render/test_callback_confirm_render.py::_contact`.

- [ ] **Step 3: Commit**

```bash
git add tests/libs/templates/test_phone_block_both_cards.py
git commit -m "test(libs): assert both contact cards embed the identical phone block"
```

---

## Task B: Content-filter replies follow the user's language

**Files:**
- Modify: `libs/middleware/dialog/content_filter.py`
- Modify: `main.py`, `call_bot/features/trainee/handlers/__init__.py`, `potential/features/potential_pipeline/handlers/__init__.py`, `ad_telegram/features/intake/__init__.py`
- Modify: 7 test files (see File Map)
- Test: `tests/libs/middleware/test_content_filter.py` (regression + re-register-identity)

**Why:** `ContentRule.error_msg` and `_default_msg` are plain `str`, resolved ONCE at startup by calling a `_t(ru, uz)` method while `_lang_var` is the default `"ru"`. The frozen Russian string is then sent to every user. Defer resolution to send-time: store the bound `@staticmethod` reference and call it inside `_block`, where `LangMiddleware` (on `dp.update.outer_middleware`, before message dispatch) has set `_lang_var`.

- [ ] **Step 1: Write the failing regression + identity tests**

Append to `tests/libs/middleware/test_content_filter.py`:

```python
from libs.i18n import _lang_var
from libs.templates.content_filter import ContentFilterTemplates


@pytest.mark.asyncio(loop_scope="session")
class TestLanguageResolvedAtSendTime:
    """error_msg is resolved per-request, honoring _lang_var (Group B)."""

    async def test_block_sends_uzbek_when_lang_uz(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=ContentFilterTemplates.use_menu_buttons)
        mw.register(
            "SomeState:step",
            ContentRule(frozenset({"text"}), ContentFilterTemplates.send_text),
        )
        handler = AsyncMock()
        msg = _make_message(content_type="photo")
        state = _make_state("SomeState:step")
        _lang_var.set("uz")

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            await mw(handler, msg, {"state": state})

        # Assert — the Uzbek branch of send_text().
        msg.answer.assert_awaited_once_with("✍️ Iltimos, matn yuboring")

    async def test_block_sends_russian_when_lang_ru(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=ContentFilterTemplates.use_menu_buttons)
        mw.register(
            "SomeState:step",
            ContentRule(frozenset({"text"}), ContentFilterTemplates.send_text),
        )
        handler = AsyncMock()
        msg = _make_message(content_type="photo")
        state = _make_state("SomeState:step")
        _lang_var.set("ru")

        # Act
        with patch("libs.middleware.dialog.content_filter.schedule_delete"):
            await mw(handler, msg, {"state": state})

        # Assert
        msg.answer.assert_awaited_once_with("✍️ Отправь текстом, пожалуйста")

    async def test_reregister_same_method_reference_is_idempotent(self) -> None:
        # Arrange — same bound staticmethod reference → equal ContentRule → no raise.
        mw = ContentFilterMiddleware(default_msg=ContentFilterTemplates.use_menu_buttons)
        rule = ContentRule(frozenset({"text"}), ContentFilterTemplates.send_text)

        # Act + Assert
        mw.register("S:step", rule)
        mw.register("S:step", rule)  # must NOT raise
        assert mw._rules == {"S:step": rule}
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest "tests/libs/middleware/test_content_filter.py::TestLanguageResolvedAtSendTime" -q`
Expected: FAIL — under the current `str`-typed code, `_block` passes the function object to `event.answer`, so `assert_awaited_once_with("✍️ Iltimos…")` fails (it was awaited with a function, not the string).

- [ ] **Step 3: Change the middleware to callables**

In `libs/middleware/dialog/content_filter.py`:

Add `from libs.i18n import ...`? No — not needed. Update the dataclass field type:

```python
@dataclass(frozen=True, slots=True)
class ContentRule:
    """Rule for an FSM state. `allowed` is checked against `event.content_type`.

    `error_msg` is a zero-arg factory resolved at SEND time (inside the request),
    so the per-user language set by LangMiddleware is honored. Storing a bound
    `_t(ru, uz)` `@staticmethod` reference keeps the frozen dataclass hashable and
    equality-comparable by function identity (idempotent re-register still works).
    """

    allowed: frozenset[str]
    error_msg: Callable[[], str]
```

Update `__init__` and the slot type:

```python
    def __init__(self, default_msg: Callable[[], str]) -> None:
        self._default_msg = default_msg
        self._rules: dict[str, ContentRule] = {}
        super().__init__()
```

In `__call__`, the two `self._block(event, self._default_msg)` calls and `self._block(event, rule.error_msg)` now pass callables (no change to the call lines themselves — they already pass `self._default_msg` / `rule.error_msg`).

Update `_block` to resolve:

```python
    @staticmethod
    async def _block(event: Message, msg_factory: Callable[[], str]) -> None:
        """Resolve `msg_factory()` in-request (honors _lang_var), reply, schedule_delete."""
        user_id = event.from_user.id if event.from_user else None
        logger.debug(
            "content_blocked",
            user_id=user_id,
            content_type=event.content_type,
        )
        reply = await event.answer(msg_factory())
        assert event.bot is not None
        schedule_delete(
            event.bot,
            event.chat.id,
            [event.message_id, reply.message_id],
        )
```

`Callable` is already imported (`from collections.abc import Awaitable, Callable`).

- [ ] **Step 4: Update the 4 registration sites to pass method references (drop `()`)**

`main.py:86`:
```python
    content_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons,
    )
```

`call_bot/features/trainee/handlers/__init__.py:51`:
```python
            ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text,
            ),
```

`potential/features/potential_pipeline/handlers/__init__.py` — three sites (lines ~234, 238, 251):
```python
    text_rule = ContentRule(
        allowed=frozenset({"text"}),
        error_msg=ContentFilterTemplates.send_text,
    )
    block_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress,
    )
    ...
    translation_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress,
    )
```

`ad_telegram/features/intake/__init__.py` — three sites (lines ~54, 62, 76):
```python
                    error_msg=ContentFilterTemplates.send_text_formal,
                ...
                error_msg=ContentFilterTemplates.use_menu_buttons,
                ...
                error_msg=AdIntakeTemplates.post_submit_hint,
```

- [ ] **Step 5: Update the 7 test files to pass callables**

In each of `tests/libs/middleware/test_content_filter.py`, `test_content_filter_register.py`, `test_content_filter_global.py`, `test_content_filter_no_state.py`:
- `ContentFilterMiddleware(default_msg="...")` → `ContentFilterMiddleware(default_msg=lambda: "...")`.
- `ContentRule(frozenset({...}), "...")` → `ContentRule(frozenset({...}), lambda: "...")`.
- Assertions like `msg.answer.assert_awaited_once_with("use buttons")` stay UNCHANGED — `_block` resolves the lambda to the same string.
- `test_content_filter_register.py`: keep reusing the SAME `rule` object where idempotency/equality is asserted (same lambda object → equal). The conflict test builds two different `ContentRule`s (different lambdas) → still raises. `assert mw._rules == {"...": rule}` stays valid (same object).
- `test_content_filter_global.py:135` uses `default_msg=default_msg` (a parametrized value) — change the parametrized inputs to callables, or wrap: `default_msg=lambda: default_msg`. Keep the awaited-with assertion comparing the resolved string.

In `tests/libs/common/test_discovery_async.py` (3 sites) and `tests/ad_telegram/features/intake/test_flow.py` + `test_content_rules_drift.py` (1 site each):
- `ContentFilterMiddleware(default_msg="x")` → `ContentFilterMiddleware(default_msg=lambda: "x")`.
- `test_content_rules_drift.py` asserts only `state in _rules` and `.allowed == frozenset()` — NO resolved-string comparison; it stays correct after the callable swap (no further edits beyond the constructor).

- [ ] **Step 6: Run the full B surface**

Run: `pytest tests/libs/middleware/ tests/libs/common/test_discovery_async.py tests/ad_telegram/features/intake/ -q`
Expected: PASS, including the drift-locks (`test_content_filter_drift.py` boots `create_dp` + auto_discover — exercises the updated registration sites).

- [ ] **Step 7: Type-check the touched files**

Run: `mypy libs/middleware/dialog/content_filter.py main.py call_bot/features/trainee/handlers/__init__.py potential/features/potential_pipeline/handlers/__init__.py ad_telegram/features/intake/__init__.py`
Expected: no errors (the `()`-dropped references are `Callable[[], str]`).

- [ ] **Step 8: Commit**

```bash
git add libs/middleware/dialog/content_filter.py main.py call_bot/features/trainee/handlers/__init__.py potential/features/potential_pipeline/handlers/__init__.py ad_telegram/features/intake/__init__.py tests/libs/middleware/ tests/libs/common/test_discovery_async.py tests/ad_telegram/features/intake/
git commit -m "fix(libs): content-filter replies follow per-user language (defer _t to send-time)"
```

---

## Task C1: Server guard — primary phone must be Uzbek

**Files:**
- Modify: `call_bot/services/contact_form_service.py`
- Test: locate the existing `_validate_phones` test file (Step 1)

- [ ] **Step 1: Locate the existing test for `_validate_phones`**

Run: `grep -rln "_validate_phones\|exactly_one_primary\|too_many_phones\|create_contact\|update_form" tests/call_bot/ | grep -v __pycache__`
Use the file that already tests `ContactFormService` / `_validate_phones` (likely `tests/call_bot/services/test_contact_form_service.py`). If none exists, create `tests/call_bot/services/test_contact_form_service.py`.

- [ ] **Step 2: Write the failing tests**

Add (adjust the import path / helper to match the located file):

```python
import pytest

from call_bot.errors import PhoneValidationError
from call_bot.services.contact_form_service import PhoneUpdate, _validate_phones


def _pu(
    *,
    phone: str = "+998901234567",
    country_code: str = "UZ",
    is_primary: bool = False,
) -> PhoneUpdate:
    return PhoneUpdate(
        phone=phone,
        country_code=country_code,
        is_primary=is_primary,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


def test_validate_phones_rejects_non_uz_primary() -> None:
    phones = [_pu(phone="+79001234567", country_code="RU", is_primary=True)]
    with pytest.raises(PhoneValidationError, match="primary_must_be_uz"):
        _validate_phones(phones)


def test_validate_phones_accepts_uz_primary_with_foreign_secondary() -> None:
    phones = [
        _pu(phone="+998901234567", country_code="UZ", is_primary=True),
        _pu(phone="+79001234567", country_code="RU", is_primary=False),
    ]
    _validate_phones(phones)  # must NOT raise
```

- [ ] **Step 3: Run to verify failure**

Run: `pytest tests/call_bot/services/test_contact_form_service.py -k "uz" -q`
Expected: `test_validate_phones_rejects_non_uz_primary` FAILS (no guard yet); the accept-case passes.

- [ ] **Step 4: Add the guard in `_validate_phones`**

In `call_bot/services/contact_form_service.py`, after the `exactly_one_primary` check, before the per-phone `phonenumbers` loop:

```python
    primary_count = sum(1 for p in phones if p.is_primary)
    if primary_count != 1:
        raise PhoneValidationError("exactly_one_primary")

    # Обзвон dials the primary number; only UZ mobiles are dialable.
    primary = next(p for p in phones if p.is_primary)
    if primary.country_code != "UZ":
        raise PhoneValidationError("primary_must_be_uz")
```

- [ ] **Step 5: Run to verify pass**

Run: `pytest tests/call_bot/services/test_contact_form_service.py -q`
Expected: PASS. This guard runs for BOTH webapp write paths (`update_form` → `_validate_phones` at `:136`, and `create_contact` → `:177`); both routes already map `PhoneValidationError` → HTTP 422 (`form.py:98`, `contact.py:69`).

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/contact_form_service.py tests/call_bot/services/test_contact_form_service.py
git commit -m "fix(call): reject non-Uzbek primary phone at the form write boundary"
```

---

## Task C2: Client guard — block making a non-UZ number primary

**Files:**
- Modify: `webapp/src/i18n.js`
- Modify: `webapp/src/ui/screens/phone-edit.js`

No JS unit-test harness exists in this repo (`tests/webapp/` absent) — this layer is covered by the server guard (C1) plus the manual checklist below. Frontend is the UX layer; the server is the source of truth.

- [ ] **Step 1: Add the bilingual error key**

In `webapp/src/i18n.js`, add to `PHONE_ERRORS`:

```javascript
  primary_must_be_uz: {
    ru: "Основной номер — только узбекский (+998)",
    uz: "Asosiy raqam faqat o'zbek (+998)",
  },
```

- [ ] **Step 2: Guard `onMakePrimary()` in `phone-edit.js`**

At the very top of `onMakePrimary()`:

```javascript
    function onMakePrimary() {
      if (currentCountry !== "UZ") {
        phoneSection.showError(PHONE_ERRORS.primary_must_be_uz[lang]);
        tg?.HapticFeedback?.notificationOccurred("error");
        return;
      }
      const digits =
        phoneInput.input.value.replace(/\D/g, "") ||
        stripDialCode(/** @type {string} */ (phone?.phone), currentCountry);
      // ... unchanged ...
```

- [ ] **Step 3: Guard `onDone()` in `phone-edit.js`**

In `onDone()`, after the username validation block and `messagingSection.clearError();`, before building `payload` / calling save:

```javascript
      const isPrimary = phone?.is_primary ?? false;
      if (isPrimary && currentCountry !== "UZ") {
        phoneSection.showError(PHONE_ERRORS.primary_must_be_uz[lang]);
        tg?.HapticFeedback?.notificationOccurred("error");
        return;
      }
```

This mirrors the existing `phone_wrong_length` inline-error path: show the error, fire error haptic, and `return` WITHOUT calling `options.onSave` / `nav.pop()`.

- [ ] **Step 4: Manual smoke checklist (record result in the commit body)**

  1. Open the form on a contact, edit a phone, switch country to Russia (+7), tap «Сделать основным» → inline error «Основной номер — только узбекский (+998)», phone NOT saved.
  2. With the bot language set to Uzbek, repeat → Uzbek error text appears.
  3. Editing an already-primary phone, switch its country to non-UZ, tap «Готово» → same inline error, NOT saved.
  4. UZ primary + RU secondary saves fine.

- [ ] **Step 5: Commit**

```bash
git add webapp/src/i18n.js webapp/src/ui/screens/phone-edit.js
git commit -m "fix(webapp): block making a non-Uzbek phone primary (client guard + RU/UZ error)"
```

---

## Task D (FINAL): SPEC SYNC — `docs/<project>/` only

**MANDATORY per `CLAUDE.md` § SPEC SYNC.** Non-technical RU/UZ; describe every screen/marker/error a manager would see; NO code, variable names, or DB columns. NEVER touch `CLAUDE.md` / `.claude/rules/*`.

**Files (confirm exact section names via grep before editing):**
- `docs/call/trainee/call.md` — Обзвон contact card.
- `docs/call/trainee/edit-contact.md` — the webapp edit form.
- `docs/potential/main-card.md` — Потенциальные main card.
- Content-filter language note — `docs/call/rules.md` and/or `docs/ad_telegram/ad-intake.md` (grep for the «Используйте кнопки меню» / «Отправь текстом» wording).

- [ ] **Step 1: Locate the exact sections**

Run: `grep -rn "Телефон\|телефон\|основной\|WhatsApp\|Telegram\|Используйте кнопки\|Отправь текстом" docs/call/trainee/call.md docs/call/trainee/edit-contact.md docs/potential/main-card.md docs/call/rules.md docs/ad_telegram/ad-intake.md`

- [ ] **Step 2: Update A — card phone display (call.md + main-card.md)**

In the card-screen section of BOTH `docs/call/trainee/call.md` and `docs/potential/main-card.md`, describe the phone block (RU + UZ), e.g.:

```
Рядом с каждым номером могут стоять значки:
- ⭐ — основной номер (по нему звонит бот). Он всегда первый в списке.
- 💬 — нажми, чтобы открыть чат WhatsApp с этим номером.
- 📱 или @имя — нажми, чтобы открыть чат Telegram.
Сам номер — обычный текст, его можно выделить и скопировать.
Если у номера нет WhatsApp/Telegram — значка нет.
```

Add the Uzbek mirror in the doc's existing RU/UZ table style. Note that a primary WhatsApp number shows ⭐ and 💬 together on one line, and that both cards (Обзвон and Потенциальные) look identical.

- [ ] **Step 3: Update C — form primary-UZ rule (edit-contact.md)**

In the phone-editing section of `docs/call/trainee/edit-contact.md`, add (RU + UZ):

```
Основным можно сделать только узбекский номер (+998), потому что бот звонит
именно по основному номеру. Если выбрать другую страну и нажать «Сделать
основным» (или «Готово» для уже основного номера) — появится подсказка
«Основной номер — только узбекский (+998)», и номер не сохранится.
Дополнительные (не основные) номера могут быть любой страны.
```

- [ ] **Step 4: Update B — content-filter language note**

Where the "use the menu buttons" / "send text" reply is documented, add one line (RU + UZ): the bot's reply when a wrong message type is sent now matches the user's language (Russian for Russian users, Uzbek for Uzbek users).

- [ ] **Step 5: Commit**

```bash
git add docs/
git commit -m "docs: sync specs for clickable phone block, primary-UZ rule, content-filter language"
```

---

## Self-review checklist (run before handoff to post-work)

- [ ] **Full test scope green:** `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/ad_telegram/ -q`.
- [ ] **No production importer of the deleted `phone_format.py`** (A3 Step 1 grep clean).
- [ ] **Both cards embed the identical block** (A5 passes) and the Обзвон card no longer wraps phones in `<code>`.
- [ ] **Content-filter Uzbek regression passes** (B Step 1 tests) and all 7 callable-migrated test files are green.
- [ ] **Server primary-UZ guard covers create + update** (single `_validate_phones` chokepoint).
- [ ] **No `CLAUDE.md` / `.claude/rules/*` edits** in any commit.
- [ ] **Phase completion:** after post-work, delete the `card-form-bugfixes` row from `.claude/rules/development-plan.md`.
