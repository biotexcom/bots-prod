# Five Small Bugfixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task IN MAIN CONTEXT. Subagents are FORBIDDEN in Execute (per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship five independent, self-contained internal bugfixes through one cycle: (1) webhook IP-pin, (2) UZ-phone `is_possible`, (3) global link-preview off, (4) Потенциальные list resilience, (5) 💤 idle tie-break.

**Architecture:** Five unrelated fixes, no shared code, no ordering. Each Task group is a complete TDD slice (failing test → minimal change → green → commit). Tasks 1–5 may be executed in any order; Task 6 (spec sync) runs LAST. All five are INTERNAL — no new manager/trainee screen; two REMOVE a popup / a preview. No new `docs/<project>` manager/system pair; only existing spec lines are touched.

**Tech Stack:** Python 3.13, aiogram 3.27.0 (`set_webhook(ip_address=…)` + `DefaultBotProperties(link_preview_is_disabled=…)` both verified present), pydantic-settings, structlog, asyncpg, pytest-asyncio (auto mode), Dishka.

---

## Read before executing — audit trail (MANDATORY)

**Design:** `docs/plans/2026-06-05-five-small-bugfixes-design.md` (5 bugs, each with a LOCKED decision).

**Skills READ in main context (why):**
- `error-handling-patterns` — bug 4 narrow `except (ValueError, KeyError)` + "log OR raise" + minimal try-scope; bug 2 guard removal (telephony is final arbiter). Matrix: data-corruption skip vs bug-propagation.
- `telegram-features` — bug 1 `Bot.set_webhook(ip_address=…)` + bug 3 `DefaultBotProperties(link_preview_is_disabled=…)`; confirmed aiogram 3.27.0 supports both (version-gate check done, see below).
- `structured-logging` — bug 4 `logger.exception("candidate_fold_failed", contact_id=…)` at ERROR → `TelegramErrorHandler` forwards to error topic; snake_case event name; ID-only (no PII).
- `python-testing-strategies` — all bugs: AsyncMock at service boundary, parametrize edge cases, AAA, `@pytest_asyncio` not needed (auto mode), one concept per test.
- `test-quality` — bug 4 "assert a real bug (TypeError) still propagates"; bug 5 mutation-check "flip the sort id source → test fails".

**Skills SKIPPED (proof):**
- `python-design-patterns` — no new abstraction/hierarchy; changes are field additions + one-line guards + a pure helper.
- `python-performance` — no data-structure / hot-path change; bug-4 guard adds O(1) try/except per already-iterated row.
- `postgres-patterns` — design states NO migration, NO SQL/query change in any bug.
- `python-layered-architecture` — bug-4 guards sit inside the EXISTING services that already fold (`list_service`, `filter_counts_service`); no module placement / layer-boundary decision.
- `python-idioms` — no idiom refactor; edits match surrounding style.
- `async-python-patterns` — bug 1 reuses the existing supervised-task pattern unchanged; no new async primitive.
- `fastapi-patterns` — no new route/endpoint/schema.
- `docker-patterns` / `docker-networking-images` — no Dockerfile/compose change; prod `TELEGRAM_WEBHOOK_IP` is an operator `.env` edit (not in git).
- `redis-patterns` — no Redis code change.

**Version-gate verification (run once before Task 1 / Task 3, lock the evidence):**

- [ ] **Step 0: Confirm aiogram API surface**

Run:
```bash
python -c "import inspect; from aiogram import Bot; print('ip_address' in inspect.signature(Bot.set_webhook).parameters)"
python -c "from aiogram.client.default import DefaultBotProperties; print('link_preview_is_disabled' in DefaultBotProperties.__class_vars__ or 'link_preview_is_disabled' in DefaultBotProperties.model_fields)"
```
Expected: both print `True` (verified on aiogram 3.27.0).

---

## Re-review of both specs ("what result did we miss?")

The design's spec-sync list was re-checked against the touched code:
- **Bug 2 popup:** the «только узбекский» call-guard popup is documented in `docs/call/calling.md` (manager) + `docs/call/system/calling.md` (system). Both must drop it. Confirm no OTHER manager spec still asserts the popup.
- **Bug 3 preview:** any manager/system spec line that claims a card shows a web/link preview must be corrected to "no preview" (grep `preview` under `docs/call`, `docs/potential`).
- **Bug 4/5 prose:** `docs/potential/list.md` (manager, clean prose only) + `docs/potential/system/list.md` (technical). Manager prose: a contact with damaged data is temporarily hidden and flagged for the owner; the 💤 "finished" line always shows the most recently completed step. System: the per-contact fold guard (skip + ERROR topic + `contact_id`) and the uniform `closed_event_id` idle tie-break, with file maps + invariants.
- **NO new on-screen strings** across the 5 bugs (two REMOVE strings: `dial_not_uz`; one removes a preview; logging events are snake_case, not UI). So the assistant-Skill regeneration needs only refreshed prose — **no RU/UZ table churn**. The Cyrillic-drift-lock (`tests/libs/docs/test_docs_flat_clean.py`) must stay green: keep all Russian inside existing RU/UZ tables only.

---

## Task 1: Bug 1 — Webhook IP-pin (skip DuckDNS resolution on `setWebhook`)

**Files:**
- Modify: `libs/config.py` (add `telegram_webhook_ip: str = ""` to `Settings`)
- Modify: `main.py` (`_setup_webhook`, `_set_webhook_forever`, new pure helper `_resolve_webhook_ip`, lifespan call site)
- Test: `tests/test_main_webhook.py`

### Subtask 1a: settings field

- [ ] **Step 1: Write the failing test**

Add to `tests/libs/providers/test_infra_provider.py` (or a new `tests/libs/config/test_settings_webhook_ip.py` — use the existing file to avoid a new conftest). Append:

```python
def test_settings_has_optional_telegram_webhook_ip_defaulting_empty() -> None:
    import os
    from libs.config import Settings

    s = Settings(_env_file=os.environ.get("ENV_FILE", ".env.test"))  # type: ignore[call-arg]
    assert s.telegram_webhook_ip == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/providers/test_infra_provider.py::test_settings_has_optional_telegram_webhook_ip_defaulting_empty -v`
Expected: FAIL — `AttributeError: 'Settings' object has no attribute 'telegram_webhook_ip'`.

- [ ] **Step 3: Add the setting**

In `libs/config.py`, in `class Settings`, immediately after `telegram_webhook_secret: str = ""` (line ~58):

```python
    # Telegram webhook
    domain: str = ""
    telegram_webhook_secret: str = ""
    # Pin setWebhook to a fixed IPv4 (skips DuckDNS resolution on Telegram's
    # side). Empty → DNS fallback (today's behaviour). Optional — NOT in the
    # prod-required validator; operator sets TELEGRAM_WEBHOOK_IP in prod .env.
    telegram_webhook_ip: str = ""
```

Do NOT add it to `_check_prod_required` (it is optional by design).

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/providers/test_infra_provider.py::test_settings_has_optional_telegram_webhook_ip_defaulting_empty -v`
Expected: PASS.

### Subtask 1b: pure IP resolver + thread into webhook functions

- [ ] **Step 5: Write the failing tests**

Append to `tests/test_main_webhook.py`:

```python
from types import SimpleNamespace


def test_resolve_webhook_ip_prod_returns_pin() -> None:
    s = SimpleNamespace(telegram_webhook_ip="3.66.137.254")
    assert main._resolve_webhook_ip(s, use_ngrok=False) == "3.66.137.254"


def test_resolve_webhook_ip_empty_returns_none() -> None:
    s = SimpleNamespace(telegram_webhook_ip="")
    assert main._resolve_webhook_ip(s, use_ngrok=False) is None


def test_resolve_webhook_ip_ngrok_forces_none() -> None:
    s = SimpleNamespace(telegram_webhook_ip="3.66.137.254")
    assert main._resolve_webhook_ip(s, use_ngrok=True) is None


async def test_setup_webhook_passes_ip_address() -> None:
    bot = AsyncMock()
    app = FastAPI()
    await main._setup_webhook(
        app, bot, "https://x/webhook/telegram", "sec", ip="1.2.3.4"
    )
    bot.set_webhook.assert_awaited_once_with(
        "https://x/webhook/telegram", secret_token="sec", ip_address="1.2.3.4"
    )


async def test_setup_webhook_default_ip_is_none() -> None:
    bot = AsyncMock()
    app = FastAPI()
    await main._setup_webhook(app, bot, "https://x/webhook/telegram", "sec")
    bot.set_webhook.assert_awaited_once_with(
        "https://x/webhook/telegram", secret_token="sec", ip_address=None
    )


async def test_set_webhook_forever_passes_ip_each_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    bot = AsyncMock()
    bot.set_webhook.side_effect = [OSError("dns"), None]  # one failure, then success
    await main._set_webhook_forever(
        bot, "https://x/webhook/telegram", "sec", ip="1.2.3.4"
    )
    assert bot.set_webhook.await_count == 2
    for call in bot.set_webhook.await_args_list:
        assert call.kwargs["ip_address"] == "1.2.3.4"
```

- [ ] **Step 6: Run tests to verify they fail**

Run: `pytest tests/test_main_webhook.py -k "resolve_webhook_ip or passes_ip or default_ip" -v`
Expected: FAIL — `AttributeError: module 'main' has no attribute '_resolve_webhook_ip'` and `set_webhook` called without `ip_address`.

- [ ] **Step 7: Implement — add resolver + thread `ip` through**

In `main.py`:

(1) Add the pure helper above `_set_webhook_forever` (after `create_dp`):

```python
def _resolve_webhook_ip(settings: object, *, use_ngrok: bool) -> str | None:
    """Pin the webhook to a fixed IPv4 in prod; never in dev (ngrok).

    Prod with TELEGRAM_WEBHOOK_IP set → that IP (Telegram talks straight to EC2,
    skipping DuckDNS resolution; TLS still validated by SNI hostname). Empty →
    None → today's DNS behaviour. Dev/ngrok → always None (the pin never applies
    in dev). `settings` is duck-typed on `.telegram_webhook_ip` for testability.
    """
    if use_ngrok:
        return None
    return getattr(settings, "telegram_webhook_ip", "") or None
```

(2) `_set_webhook_forever` — add `ip` param + pass it:

```python
async def _set_webhook_forever(
    bot: Bot, url: str, secret: str, *, ip: str | None = None
) -> None:
    ...
    while True:
        try:
            async with asyncio.timeout(30):
                await bot.set_webhook(url, secret_token=secret, ip_address=ip)
        ...
```
(Only the `set_webhook` line changes — backoff/logging/cancellation untouched.)

(3) `_setup_webhook` — add `ip` param, pass to inline call AND to the retry task:

```python
async def _setup_webhook(
    app: FastAPI, bot: Bot, url: str, secret: str, *, ip: str | None = None
) -> None:
    ...
    try:
        async with asyncio.timeout(15):
            await bot.set_webhook(url, secret_token=secret, ip_address=ip)
        logger.info("telegram_webhook_set", url=url, attempt=0)
    except (TimeoutError, TelegramAPIError, OSError):
        logger.warning("telegram_webhook_deferred", url=url)
        task = asyncio.create_task(
            _set_webhook_forever(bot, url, secret, ip=ip), name="set-webhook-retry"
        )
        task.add_done_callback(_on_webhook_task_done)
        app.state.webhook_task = task
```

(4) lifespan call site (replace the `await _setup_webhook(...)` at ~line 283):

```python
        use_ngrok = settings.debug and settings.call.ngrok_domain
        domain = settings.call.ngrok_domain if use_ngrok else settings.domain
        webhook_url = f"https://{domain}/webhook/telegram"
        webhook_ip = _resolve_webhook_ip(settings, use_ngrok=bool(use_ngrok))
        await _setup_webhook(
            app, bot, webhook_url, settings.telegram_webhook_secret, ip=webhook_ip
        )
```

- [ ] **Step 8: Run the bug-1 tests + existing resilience tests**

Run: `pytest tests/test_main_webhook.py -v`
Expected: PASS — new tests green AND all pre-existing resilience tests (`test_setup_webhook_success_schedules_no_task`, `..._defers_on_failure_without_raising`, `..._retries_then_succeeds`, `..._is_cancellable`) still green (they pass no `ip`, default `None`).

- [ ] **Step 9: Commit**

```bash
git add libs/config.py main.py tests/test_main_webhook.py tests/libs/providers/test_infra_provider.py
git commit -m "fix(webhook): pin setWebhook to TELEGRAM_WEBHOOK_IP to skip DuckDNS resolution

Telegram resolves the webhook host via DNS; DuckDNS NS flaps periodically
break setWebhook and the bot silently stops receiving updates. Add optional
Settings.telegram_webhook_ip, thread ip_address into both webhook paths
(empty=DNS fallback, ngrok forced None). aiogram 3.27.0 set_webhook accepts
ip_address natively; TLS still validated by SNI.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

> **Deploy note (NOT code):** operator adds `TELEGRAM_WEBHOOK_IP=3.66.137.254` to prod `.env` (confirm the live EC2 IP at deploy). Empty/omitted = safe DNS fallback.

---

## Task 2: Bug 2 — UZ phone `is_valid` → `is_possible` + remove the call-guard popup

**Files:**
- Modify: `libs/common/phone.py` (`parse_uz_phone`)
- Modify: `call_bot/features/trainee/handlers/card.py` (remove guard + unused import)
- Modify: `call_bot/features/trainee/templates/contact_card.py` (remove `dial_not_uz`)
- Test: `tests/libs/common/test_phone.py`, `tests/call_bot/features/trainee/handlers/test_card_dial_guard.py`, `tests/call_bot/features/trainee/test_templates.py`

### Subtask 2a: `parse_uz_phone` accepts code-96

- [ ] **Step 1: Write the failing test**

In `tests/libs/common/test_phone.py`, add to the `test_parse_uz_phone_accepts_valid_uz_numbers` parametrize list a code-96 case:

```python
        ("+998966941920", "+998966941920"),  # operator code 96 (is_possible, not is_valid)
```

And add a focused test below it:

```python
def test_parse_uz_phone_accepts_unknown_operator_code_96() -> None:
    # Code 96 is absent from libphonenumber UZ metadata, so is_valid_number
    # rejected it (the prod bug on contact 7805). is_possible_number accepts
    # any 998-prefixed plausible-length number.
    assert parse_uz_phone("+998966941920") == "+998966941920"
```

Also assert `has_uz_number` now counts it:

```python
def test_has_uz_number_counts_code_96() -> None:
    from libs.common.phone import has_uz_number

    assert has_uz_number(["+998966941920"]) is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/common/test_phone.py -k "code_96" -v`
Expected: FAIL — `parse_uz_phone("+998966941920")` returns `None` (is_valid rejects code 96).

- [ ] **Step 3: Implement — `is_valid` → `is_possible`**

In `libs/common/phone.py::parse_uz_phone`, change line ~77 and the docstring:

```python
def parse_uz_phone(raw: str) -> str | None:
    """Return E.164 (``+998…``) for any *dialable* Uzbek number, else ``None``.

    Accepts input with or without ``+`` and with spaces/dashes (region ``UZ``).
    "Dialable UZ" = country code ``998`` + a plausible length
    (``is_possible_number``), NOT strict operator-prefix validity
    (``is_valid_number``). libphonenumber's UZ metadata omits newer/unknown
    operator codes (e.g. ``96``), so ``is_valid_number`` wrongly rejected real
    ``+998 96…`` numbers; ``is_possible_number`` lets them through while still
    rejecting wrong-length garbage. Foreign numbers (country code != 998) are
    rejected; telephony stays the final arbiter of reachability. Pure: no
    templates — the caller maps ``None`` to its own bilingual error.
    """
    try:
        parsed = phonenumbers.parse(raw, "UZ")
    except NumberParseException:
        return None
    if not phonenumbers.is_possible_number(parsed):
        return None
    if parsed.country_code != 998:
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
```

- [ ] **Step 4: Run the phone tests**

Run: `pytest tests/libs/common/test_phone.py -v`
Expected: PASS — code-96 accepted; foreign (`+79161234567`), short (`12345`), empty/garbage still rejected (`is_possible` still length-checks); `test_parse_uz_phone_never_raises` property test green.

- [ ] **Step 5: Commit**

```bash
git add libs/common/phone.py tests/libs/common/test_phone.py
git commit -m "fix(phone): parse_uz_phone uses is_possible_number so code-96 dials

libphonenumber UZ metadata omits operator code 96, so is_valid_number wrongly
rejected real +998 96… numbers (prod contact 7805). is_possible_number keeps
the length check + 998 country gate; telephony is the final arbiter.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

### Subtask 2b: remove the call-guard popup

- [ ] **Step 6: Rewrite the failing handler tests**

In `tests/call_bot/features/trainee/handlers/test_card_dial_guard.py`, REPLACE the two guard tests so they assert the call now PROCEEDS (guard removed), keeping the UZ happy-path test. New file body for the two tests:

```python
@pytest.mark.asyncio
async def test_on_call_dials_even_when_primary_not_uz() -> None:
    # Guard removed: a stale card showing a now-foreign primary still dials —
    # telephony is the final arbiter (Wrong phone → auto-trash downstream).
    fetcher = AsyncMock()
    fetcher.get_card_data.return_value = _card("+79161234567")
    caller = AsyncMock()
    caller.call.return_value = ContactState(started_at=123.0)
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

    caller.call.assert_awaited_once_with(1, 1, "+79161234567")


@pytest.mark.asyncio
async def test_on_call_dials_with_empty_when_no_phones() -> None:
    # No phones → primary_phone([]) == "" → the call is attempted with "";
    # telephony rejects it (Wrong phone). The former popup guard is gone.
    fetcher = AsyncMock()
    fetcher.get_card_data.return_value = _card_no_phones()
    caller = AsyncMock()
    caller.call.return_value = ContactState()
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

    caller.call.assert_awaited_once_with(1, 1, "")
```

(`test_on_call_dials_when_primary_is_uz` stays unchanged.)

- [ ] **Step 7: Run to verify they fail**

Run: `pytest tests/call_bot/features/trainee/handlers/test_card_dial_guard.py -v`
Expected: FAIL — the guard still blocks (`caller.call` not awaited; `answer.text == dial_not_uz()`).

- [ ] **Step 8: Implement — remove guard + unused import**

In `call_bot/features/trainee/handlers/card.py`:

(1) Remove the import at line 23 `from libs.common.phone import parse_uz_phone` (now unused; verify `parse_uz_phone` appears nowhere else in the file).

(2) In `handle_on_call`, remove the guard block (lines ~76–83) so the body becomes:

```python
    data = await card_fetcher.get_card_data(telegram_id, contact_id)
    primary = primary_phone(data.phones)
    new_state = await contact_caller.call(telegram_id, contact_id, primary)
    fire_and_forget_render(
        bot, telegram_id, replace(data, call_state=new_state), webapp_url=webapp_url
    )
    if new_state.started_at is not None:
        callback_answer.text = ContactCardTemplates.call_initiated()
```

Update the docstring of `handle_on_call` to drop the "only if the primary number is Uzbek" claim (telephony is the arbiter now).

- [ ] **Step 9: Run the handler tests**

Run: `pytest tests/call_bot/features/trainee/handlers/test_card_dial_guard.py -v`
Expected: PASS.

### Subtask 2c: delete the orphan `dial_not_uz` template

- [ ] **Step 10: Remove the template test, then the method**

In `tests/call_bot/features/trainee/test_templates.py`, delete the `test_dial_not_uz` test (lines ~108–113). In `call_bot/features/trainee/templates/contact_card.py`, delete the `dial_not_uz` staticmethod (lines ~66–71).

- [ ] **Step 11: Verify no dangling references**

Run:
```bash
grep -rn "dial_not_uz" --include=*.py
```
Expected: NO output (every reference removed).

- [ ] **Step 12: Run lint + the touched test dirs**

Run: `ruff check call_bot/features/trainee/ && pytest tests/call_bot/features/trainee/ -q`
Expected: ruff clean (no unused `parse_uz_phone` import); tests green.

- [ ] **Step 13: Commit**

```bash
git add call_bot/features/trainee/handlers/card.py call_bot/features/trainee/templates/contact_card.py tests/call_bot/features/trainee/
git commit -m "fix(card): drop the 'only Uzbek number' call-guard popup

обзвон membership requires has_uz_phone and ⭐ is forced onto a UZ number, so
the dialed primary is always UZ; the only firing case was a stale card after a
phone edit, which telephony already handles. Remove the redundant popup +
orphan dial_not_uz template.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 3: Bug 3 — disable link previews globally

**Files:**
- Modify: `libs/providers/infra.py` (`Bot` `DefaultBotProperties`)
- Test: `tests/libs/providers/test_infra_provider.py`, `tests/libs/templates/test_phone_block.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/libs/providers/test_infra_provider.py` (inside `class TestInfraProvider`):

```python
    async def test_bot_disables_link_preview_globally(self) -> None:
        container = make_async_container(InfraProvider())
        bot = await container.get(Bot)

        assert bot.default.link_preview_is_disabled is True
        await container.close()
```

Append a regression assertion to `tests/libs/templates/test_phone_block.py` (markers stay clickable `<a href>` — nothing in the phone block changed). The public helper is `format_phone_block(phones: list[ContactPhone]) -> str`; `ContactPhone` requires `created_at`:

```python
def test_markers_stay_clickable_links_after_global_preview_off() -> None:
    # Disabling previews globally must NOT touch the wa.me/t.me anchors — the
    # 💬/📱 emoji remain clickable links; only the auto-preview plashka is gone.
    from datetime import UTC, datetime

    from libs.models.contact_phone import ContactPhone
    from libs.templates.phone_block import format_phone_block

    phone = ContactPhone(
        id=1,
        contact_id=1,
        phone="998901234567",
        is_primary=True,
        has_whatsapp=True,
        created_at=datetime.now(UTC),
    )
    block = format_phone_block([phone])
    assert 'href="https://wa.me/998901234567"' in block
    assert "💬" in block
```

> `tests/libs/templates/test_phone_block.py` already imports `format_phone_block` and `ContactPhone` with `from datetime import UTC, datetime` — reuse the module-level imports instead of re-importing inside the test if they are already present.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/providers/test_infra_provider.py -k link_preview tests/libs/templates/test_phone_block.py -k markers_stay -v`
Expected: the infra test FAILS (`link_preview_is_disabled` is `None`); the phone-block test should already PASS (markers unchanged) — if its API call doesn't compile, fix the call to match the real signature first.

- [ ] **Step 3: Implement — global default**

In `libs/providers/infra.py`, the `bot` provider (line ~62):

```python
    @provide(scope=Scope.APP)
    def bot(self, settings: Settings) -> Bot:
        """Telegram bot — HTML parse mode + link previews disabled globally.

        link_preview_is_disabled=True removes the auto web-preview plashka that
        Telegram renders for the wa.me/t.me marker links on contact cards. The
        💬/📱 markers stay clickable; no business message relies on a preview.
        """
        return Bot(
            token=settings.bot_token,
            default=DefaultBotProperties(
                parse_mode=ParseMode.HTML,
                link_preview_is_disabled=True,
            ),
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/providers/test_infra_provider.py tests/libs/templates/test_phone_block.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/providers/infra.py tests/libs/providers/test_infra_provider.py tests/libs/templates/test_phone_block.py
git commit -m "fix(cards): disable Telegram link previews globally

A wa.me/t.me marker link on a contact card auto-expands into a large
WhatsApp.com/Telegram web-preview plashka. Set link_preview_is_disabled=True on
the global DefaultBotProperties — covers every send/edit; the 💬/📱 markers stay
clickable, only the plashka is removed. Verified field present in aiogram 3.27.0.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 4: Bug 4 — one corrupt-date contact must not brick the whole Потенциальные list

**Files:**
- Modify: `potential/services/list_service.py` (per-contact guard `_safe_build_candidate_row`)
- Modify: `potential/services/filter_counts_service.py` (mirror guard so counts match the list)
- Modify: `potential/services/track_state/analysis.py` (fix stale docstring)
- Test: `tests/potential/services/test_list_service.py` (or a new `test_list_service_resilience.py`), `tests/potential/services/test_filter_counts_resilience.py`

**Decision (LOCKED):** keep `ValueError` from `parse_iso_date`; catch `(ValueError, KeyError)` at the per-contact boundary (do NOT introduce `InvalidPayloadDateError`). Narrow except only — a real bug (`TypeError`) must still propagate.

### Subtask 4a: list_service per-contact guard

- [ ] **Step 1: Write the failing tests**

Create `tests/potential/services/test_list_service_resilience.py`:

```python
"""Bug 4 — a single corrupt-date contact must not blank the whole list."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from structlog.testing import capture_logs

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.list_page import ContactRow
from potential.services.list_service import ListPageService

pytestmark = pytest.mark.asyncio


def _contact(i: int) -> ContactRow:
    return ContactRow(id=i, name=f"C{i}", pipeline_added_at=datetime(2026, 4, 1))


def _sched(contact_id: int, *, appointment_date: str | None) -> CandidateEvent:
    payload: dict[str, object] = {"kind": "analysis"}
    if appointment_date is not None:
        payload["appointment_date"] = appointment_date
    return CandidateEvent(
        id=contact_id * 10,
        contact_id=contact_id,
        event_type=EventType.ACTION_SCHEDULED,
        payload=payload,
        created_at=datetime(2026, 4, 2),
        created_by=None,
    )


async def test_corrupt_and_missing_key_contacts_are_skipped_others_render() -> None:
    reader = AsyncMock()
    reader.get_page.return_value = [_contact(1), _contact(2), _contact(3)]
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {
        2: [_sched(2, appointment_date="not-a-date")],  # ValueError
        3: [_sched(3, appointment_date=None)],  # KeyError (missing key)
    }  # contact 1 has no events → clean EMPTY row
    service = ListPageService(reader=reader, events=events)

    with capture_logs() as logs:
        page = await service.fetch_page(1, filter_=None, page=1)

    rendered_ids = {r.id for r in page.rows}
    assert rendered_ids == {1}
    failed = {
        e["contact_id"] for e in logs if e["event"] == "candidate_fold_failed"
    }
    assert failed == {2, 3}


async def test_real_bug_typeerror_still_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader = AsyncMock()
    reader.get_page.return_value = [_contact(1)]
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {}
    service = ListPageService(reader=reader, events=events)

    def boom(*_a: object, **_k: object) -> None:
        raise TypeError("genuine bug")

    monkeypatch.setattr(ListPageService, "_build_candidate_row", staticmethod(boom))
    with pytest.raises(TypeError, match="genuine bug"):
        await service.fetch_page(1, filter_=None, page=1)
```

> Note: `capture_logs()` captures `candidate_fold_failed` correctly even though prod config sets `cache_logger_on_first_use=True` — empirically verified (the event arrives with `contact_id`, `log_level="error"`, `exc_info=True`). The project already uses `capture_logs` for service-log assertions (e.g. `tests/potential/features/potential_pipeline/handlers/test_transfer.py`).

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/potential/services/test_list_service_resilience.py -v`
Expected: `test_corrupt_and_missing_key_contacts_are_skipped_others_render` FAILS — the comprehension raises `ValueError`/`KeyError` out of `fetch_page` (no row renders). The TypeError test would pass trivially but keep it (it guards the narrow-except discipline once the guard exists).

- [ ] **Step 3: Implement — `_safe_build_candidate_row` + skip in the fold loop**

In `potential/services/list_service.py`:

(1) Replace the comprehension in `_load_folded_rows` (lines ~102–105):

```python
        now: date = business_today()
        rows = [
            row
            for cr in all_contact_rows
            if (
                row := self._safe_build_candidate_row(
                    cr, events_by_id.get(cr.id, []), now=now
                )
            )
            is not None
        ]
        self._cache.set(telegram_id, rows)
```

(2) Add the guard staticmethod next to `_build_candidate_row`:

```python
    @staticmethod
    def _safe_build_candidate_row(
        contact: ContactRow,
        events: list[CandidateEvent],
        *,
        now: date,
    ) -> CandidateRow | None:
        """Fold one contact; skip it (return None) if its stored dates are corrupt.

        A single contact with a malformed (`ValueError` from `parse_iso_date`) or
        absent-required-key (`KeyError`) stage-date payload must not blank the
        whole list. The except is NARROW — genuine bugs (`TypeError`, …) still
        propagate to the error middleware. The skipped contact's id is logged at
        ERROR → `TelegramErrorHandler` forwards it (dedup-suppressed) to the error
        topic so the owner repairs the data by hand; the contact reappears once
        fixed. Data is currently clean on prod+dev (defensive guard).
        """
        try:
            return ListPageService._build_candidate_row(contact, events, now=now)
        except (ValueError, KeyError):
            logger.exception("candidate_fold_failed", contact_id=contact.id)
            return None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/potential/services/test_list_service_resilience.py -v`
Expected: PASS — only contact 1 renders; both corrupt ids logged; TypeError propagates.

### Subtask 4b: filter_counts_service mirror guard

- [ ] **Step 5: Write the failing test**

Create `tests/potential/services/test_filter_counts_resilience.py`:

```python
"""Bug 4 — a corrupt contact must not blow up the filter counts either."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from structlog.testing import capture_logs

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.filter_counts_service import FilterCountsService

pytestmark = pytest.mark.asyncio


def _sched(contact_id: int, appointment_date: str) -> CandidateEvent:
    return CandidateEvent(
        id=contact_id * 10,
        contact_id=contact_id,
        event_type=EventType.ACTION_SCHEDULED,
        payload={"kind": "analysis", "appointment_date": appointment_date},
        created_at=datetime(2026, 4, 2),
        created_by=None,
    )


async def test_corrupt_contact_skipped_counts_still_computed() -> None:
    reader = AsyncMock()
    reader.get_active_ids.return_value = {1: None, 2: None}
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {2: [_sched(2, "not-a-date")]}
    service = FilterCountsService(reader=reader, events=events)

    with capture_logs() as logs:
        counts = await service.compute_counts(1)

    assert isinstance(counts, dict)  # did NOT raise
    failed = {e["contact_id"] for e in logs if e["event"] == "candidate_fold_failed"}
    assert failed == {2}
```

- [ ] **Step 6: Run to verify it fails**

Run: `pytest tests/potential/services/test_filter_counts_resilience.py -v`
Expected: FAIL — `ValueError` escapes `compute_counts`.

- [ ] **Step 7: Implement — wrap the per-cid fold**

In `potential/services/filter_counts_service.py`, change the loop body (lines ~69–94) to guard the fold:

```python
        for cid in ids:
            events = events_by_id.get(cid, [])
            try:
                f = fold_card_states(
                    events, now=now, program_type=id_to_program[cid]
                )
                is_fresh = compute_is_fresh_cycle(events)
                base = CandidateRow(
                    id=cid,
                    name=None,
                    pipeline_added_at=_EPOCH,
                    period=f.period,
                    coke=f.coke,
                    track_c=f.track_c,
                    track_d=f.track_d,
                    final=f.final,
                    card_mode=f.mode,
                    priority_group=PriorityGroup.IDLE,
                    sort_key=_DUMMY_SORT,
                    is_fresh_cycle=is_fresh,
                    analyses=f.analyses,
                    doctor_1st=f.doctor_1st,
                    doctor_2nd=f.doctor_2nd,
                    treatment=f.treatment,
                )
                row = replace(base, priority_group=compute_priority_group(base))
            except (ValueError, KeyError):
                logger.exception("candidate_fold_failed", contact_id=cid)
                continue
            for cat in FilterCategory:
                if matches_filter(cat, row):
                    counts[cat] += 1
```

(The `matches_filter` counting loop stays OUTSIDE the `try` — it runs on a successfully-built row, so a `KeyError`/`TypeError` there is a genuine bug and must propagate.)

- [ ] **Step 8: Run to verify it passes**

Run: `pytest tests/potential/services/test_filter_counts_resilience.py -v`
Expected: PASS.

### Subtask 4c: fix the stale docstring

- [ ] **Step 9: Correct `parse_iso_date` docstring**

In `potential/services/track_state/analysis.py`, replace the stale "corrupt payloads are still in production DB" claim:

```python
def parse_iso_date(raw: str) -> date:
    """Tolerant parser for payload date strings.

    Accepts both pure-date ISO ('2026-04-02') and full-datetime ISO
    ('2026-04-02T00:00:00') because an earlier analyses_picker handler stored the
    calendar's `datetime` return as `.isoformat()` without coercing to date.
    Raises `ValueError` on a non-ISO string; callers fold per-contact and the
    list/counts services catch `(ValueError, KeyError)` at the contact boundary
    (Bug 4) so one damaged payload can't blank the whole page. Both prod and dev
    are currently clean (0 malformed / 0 missing-key date payloads, verified
    2026-06-05) — this is a defensive guard, not an active repair.
    """
    return date.fromisoformat(raw.split("T", 1)[0])
```

- [ ] **Step 10: Run the full potential suite + commit**

Run: `pytest tests/potential/ -q`
Expected: PASS (no regression).

```bash
git add potential/services/list_service.py potential/services/filter_counts_service.py potential/services/track_state/analysis.py tests/potential/services/test_list_service_resilience.py tests/potential/services/test_filter_counts_resilience.py
git commit -m "fix(potential): skip a corrupt-date contact instead of bricking the whole list

One contact with a malformed/absent stage-date payload made the entire
Потенциальные list (and filter counts) fail to render. Guard each per-contact
fold with a narrow except (ValueError, KeyError): skip the row + log
candidate_fold_failed(contact_id) at ERROR → forwarded to the error topic for a
hand repair. Real bugs (TypeError) still propagate. Data verified clean today;
defensive. Fix the stale analysis.py docstring.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 5: Bug 5 — 💤 idle line tie-break uses the closing event id uniformly

**Files:**
- Modify: `potential/models/analyses_state.py`, `treatment_state.py`, `doctor_1st_state.py`, `doctor_2nd_state.py` (add `closed_event_id: int = 0`)
- Modify: `potential/services/track_state/compute_analyses.py`, `compute_treatment.py`, `compute_doctor_1st.py`, `compute_doctor_2nd.py` (set `closed_event_id=ev.id` at each close transition)
- Modify: `potential/features/potential_pipeline/render/idle_line.py` (feed `<stage>.closed_event_id`, drop `or 0`)
- Test: `tests/potential/services/track_state/test_compute_{analyses,treatment,doctor_1st,doctor_2nd}.py`, `tests/potential/features/potential_pipeline/render/test_idle_line_tiebreak.py`

**Why:** the idle line sorts candidates by `(close_date, event_id)` desc. coke/period/track_c/track_d feed the CLOSING event id, but the 4 Track-B stages feed the OPENING id (`appointment_event_id`/`scheduled_event_id`). On a same-day double-close the comparison is apples-to-oranges → the wrong stage icon can win. Fix: store a real closing id per Track-B stage and sort by it uniformly.

### Subtask 5a: the behavioural tie-break test (failing first)

- [ ] **Step 1: Write the failing idle-line tie-break test**

Create `tests/potential/features/potential_pipeline/render/test_idle_line_tiebreak.py`:

```python
"""Bug 5 — same-day double-close: the LAST actually-closed Track-B stage wins."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.track_state import CokeState, OtherTrackState, PeriodState

TODAY = date(2026, 5, 27)
_TS = datetime(2026, 4, 1)
_CLOSE = date(2026, 5, 20)


def _row(*, analyses: AnalysesState, doctor_1st: Doctor1stState) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Test",
        pipeline_added_at=_TS,
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.IDLE,
        sort_key=(5, 0, 0.0, 1),
        analyses=analyses,
        doctor_1st=doctor_1st,
    )


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_higher_closing_id_wins_on_same_day_tie() -> None:
    # analyses closed by event 900; doctor_1st closed by event 950 — same date.
    # doctor_1st (the later close) must own the 💤 icon.
    analyses = AnalysesState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=_CLOSE,
        appointment_event_id=10,  # opening id — must NOT decide the tie
        closed_event_id=900,
        full_ru="analyses note",
    )
    doctor_1st = Doctor1stState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=_CLOSE,
        scheduled_event_id=20,  # opening id — must NOT decide the tie
        closed_event_id=950,
        verdict="rejected",
        full_ru="doctor note",
    )
    line, full = build_idle_line(_row(analyses=analyses, doctor_1st=doctor_1st), TODAY)
    assert ActionIcon.DOCTOR_1ST.value in line
    assert ActionIcon.ANALYSES.value not in line
    assert "doctor note" in full
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/render/test_idle_line_tiebreak.py -v`
Expected: FAIL — `closed_event_id` is not a field on the states yet (`TypeError: unexpected keyword argument`).

### Subtask 5b: add the field to the 4 models

- [ ] **Step 3: Add `closed_event_id` to each Track-B state**

Append `closed_event_id: int = 0` as the LAST field of each dataclass (default keeps existing keyword constructions valid; appending avoids any positional shift):

- `potential/models/analyses_state.py` — after `full_uz`:
  ```python
      full_ru: str = ""
      full_uz: str = ""
      closed_event_id: int = 0
  ```
- `potential/models/treatment_state.py` — after `closed_reason_code`:
  ```python
      closed_at: date | None = None
      closed_reason_code: str | None = None
      closed_event_id: int = 0
  ```
- `potential/models/doctor_1st_state.py` — after `full_uz`:
  ```python
      full_ru: str = ""
      full_uz: str = ""
      closed_event_id: int = 0
  ```
- `potential/models/doctor_2nd_state.py` — after `donor_full_uz`:
  ```python
      donor_full_ru: str = ""
      donor_full_uz: str = ""
      closed_event_id: int = 0
  ```

- [ ] **Step 4: Run the tie-break test — now fails on the SORT, not construction**

Run: `pytest tests/potential/features/potential_pipeline/render/test_idle_line_tiebreak.py -v`
Expected: FAIL still — the states accept `closed_event_id`, but `idle_line` still sorts by `appointment_event_id or 0` (10) vs `scheduled_event_id or 0` (20), so the winner is wrong/ambiguous (and `closed_event_id` is unused).

### Subtask 5c: set `closed_event_id` at each close transition (with fold tests)

- [ ] **Step 5: Write the failing fold tests (one per stage)**

Add to each fold's test file a closing-id assertion. Examples:

`tests/potential/services/track_state/test_compute_analyses.py`:
```python
def test_submitted_sets_closed_event_id_to_submit_event() -> None:
    from datetime import datetime
    from potential.models.candidate_event import CandidateEvent
    from potential.models.enums import EventType, TrackBStageKind
    from potential.services.track_state.compute_analyses import compute_analyses

    sched = CandidateEvent(
        id=100,
        contact_id=1,
        event_type=EventType.ACTION_SCHEDULED,
        payload={"kind": "analysis", "appointment_date": "2026-05-01"},
        created_at=datetime(2026, 4, 20),
        created_by=None,
    )
    submit = CandidateEvent(
        id=200,
        contact_id=1,
        event_type=EventType.ANALYSIS_SUBMITTED,
        payload={"previous_event_id": 100, "submitted_at": "2026-05-02"},
        created_at=datetime(2026, 5, 2),
        created_by=None,
    )
    state = compute_analyses([sched, submit], now=__import__("datetime").date(2026, 5, 3))
    assert state.kind == TrackBStageKind.CLOSED_SUCCESS
    assert state.closed_event_id == 200
```

Write the analogous test for each remaining fold, asserting `closed_event_id == <closing event id>`:
- `test_compute_treatment.py` — `ACTION_CANCELLED(reason=treatment_completed)` and `(not_treated)` → `closed_event_id` == the cancel event id.
- `test_compute_doctor_1st.py` — `ANALYSIS_RESULT(verdict=ok|rejected)` → `closed_event_id` == the result event id.
- `test_compute_doctor_2nd.py` — `ANALYSIS_DONOR_RESULT(verdict=ok|rejected)` → `closed_event_id` == the **donor-verdict** event id (NOT the schedule id — gotcha).

> Reuse each test file's existing event-builder helpers/fixtures where present (the files already construct `ACTION_SCHEDULED`/result events); mirror their style instead of re-deriving payload shapes.

- [ ] **Step 6: Run the fold tests to verify they fail**

Run: `pytest tests/potential/services/track_state/test_compute_analyses.py::test_submitted_sets_closed_event_id_to_submit_event tests/potential/services/track_state/ -k closed_event_id -v`
Expected: FAIL — `closed_event_id` defaults to `0` at every close (not yet set in the folds).

- [ ] **Step 7: Implement — set `closed_event_id=ev.id` at each close branch**

Add `closed_event_id=ev.id,` to the `<State>(kind=CLOSED_*, …)` construction at EVERY close transition:

`compute_analyses.py`:
- ANALYSIS_SUBMITTED → CLOSED_SUCCESS (the `AnalysesState(kind=CLOSED_SUCCESS, …)` at ~line 73).
- ACTION_CANCELLED(no_show) → CLOSED_NEGATIVE (~line 95).
- CONTACT_REJECTED → CLOSED_SUCCESS (~line 110).

`compute_treatment.py`:
- ACTION_CANCELLED(not_treated) → CLOSED_NEGATIVE (~line 94).
- ACTION_CANCELLED(treatment_completed) → CLOSED_SUCCESS (~line 116).

`compute_doctor_1st.py`:
- ANALYSIS_RESULT verdict=="rejected" → CLOSED_NEGATIVE (~line 57).
- ANALYSIS_RESULT verdict in ("ok","treatment_needed") → CLOSED_SUCCESS (~line 71).

`compute_doctor_2nd.py`:
- ANALYSIS_DONOR_RESULT verdict=="ok" → CLOSED_SUCCESS (~line 60) — `ev` is the donor-verdict event, so `ev.id` is correct.
- ANALYSIS_DONOR_RESULT verdict=="rejected" → CLOSED_NEGATIVE (~line 73).
- CONTACT_REJECTED → CLOSED_SUCCESS (~line 102).

Example (compute_analyses, ANALYSIS_SUBMITTED branch):
```python
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_SUCCESS,
                appointment_date=state.appointment_date,
                extension_count=state.extension_count,
                is_retake=state.is_retake,
                submitted_at=submitted_at,
                closed_at=submitted_at,
                full_ru=state.full_ru,
                full_uz=state.full_uz,
                closed_event_id=ev.id,
            )
```

- [ ] **Step 8: Run the fold tests to verify they pass**

Run: `pytest tests/potential/services/track_state/ -k closed_event_id -v`
Expected: PASS for all four folds.

### Subtask 5d: switch the idle line to the closing id

- [ ] **Step 9: Feed `closed_event_id` into the idle candidates**

In `potential/features/potential_pipeline/render/idle_line.py`, change the four Track-B `_IdleCandidate` event-id args (drop the opening-id `or 0`):

- analyses (~line 100): `a.appointment_event_id or 0` → `a.closed_event_id`
- treatment (~line 113): `t.scheduled_event_id or 0` → `t.closed_event_id`
- doctor_1st (~line 125): `d1.scheduled_event_id or 0` → `d1.closed_event_id`
- doctor_2nd (~line 138): `d2.scheduled_event_id or 0` → `d2.closed_event_id`

- [ ] **Step 10: Run the tie-break test + full idle-line + fold suites**

Run: `pytest tests/potential/features/potential_pipeline/render/test_idle_line_tiebreak.py tests/potential/features/potential_pipeline/render/ -k idle tests/potential/services/track_state/ -q`
Expected: PASS — tie-break test green; existing idle-line tests (`test_idle_line*.py`) green (single-close common case unchanged); all fold tests green.

- [ ] **Step 11: Mutation check (manual)**

Temporarily revert ONE idle-line line (e.g. `a.closed_event_id` → `a.appointment_event_id or 0`) and rerun `test_idle_line_tiebreak.py` — it MUST go RED. Restore the fix. (Confirms the test pins the sort-id source.)

- [ ] **Step 12: Run the whole potential suite + commit**

Run: `pytest tests/potential/ -q`
Expected: PASS.

```bash
git add potential/models/analyses_state.py potential/models/treatment_state.py potential/models/doctor_1st_state.py potential/models/doctor_2nd_state.py potential/services/track_state/compute_analyses.py potential/services/track_state/compute_treatment.py potential/services/track_state/compute_doctor_1st.py potential/services/track_state/compute_doctor_2nd.py potential/features/potential_pipeline/render/idle_line.py tests/potential/
git commit -m "fix(potential): idle 💤 tie-break uses the closing event id uniformly

On a same-day double-close the 💤 line could show the wrong stage icon: the 4
Track-B stages fed the OPENING id while coke/period/other/dif fed the CLOSING
id, making the (date, event_id) tie-break apples-to-oranges. Add closed_event_id
to the 4 Track-B states, set it at every close transition (the donor-verdict id
for doctor_2nd), and sort the idle line by it — honest 'last actually-closed
wins'.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 6: Spec sync (FINAL task — touch only existing spec lines)

**Files (edit only — NO new pair):**
- `docs/call/calling.md` + `docs/call/system/calling.md` (Bug 2: drop the «только узбекский» call popup)
- `docs/potential/list.md` (Bug 4 + Bug 5 manager prose) + `docs/potential/system/list.md` (Bug 4 + Bug 5 technical)
- Any `docs/call/**` or `docs/potential/**` line claiming a card shows a web/link preview (Bug 3)

- [ ] **Step 1: Locate the exact spec lines**

Run:
```bash
grep -rn "узбекск\|o'zbek raqam\|только на узбек" docs/call/calling.md docs/call/system/calling.md
grep -rni "preview\|плашк" docs/call docs/potential | grep -v system/foundation
```

- [ ] **Step 2: Bug 2 — remove the popup from the обзвон calling specs**

In `docs/call/calling.md` (manager, clean prose): delete the sentence/row describing the «только на узбекский номер» popup on 📞. Replace with prose that the 📞 button always attempts the call (the contact already qualifies as Uzbek) — keep it manager-readable, NO code/field names. Keep any Russian/Uzbek button strings inside the existing `## Все строки (RU / UZ)` table; if the only RU/UZ entry for that popup is now dead, remove that single table row (no new strings added).

In `docs/call/system/calling.md` (technical): replace the guard description with: the dial guard + `dial_not_uz` popup were removed; `parse_uz_phone` now uses `is_possible_number`; telephony is the final arbiter (Wrong phone → auto-trash).

- [ ] **Step 3: Bug 3 — note previews are gone (if any spec claims one)**

If Step 1 found a manager/system line implying a card renders a link/web preview, correct it to "no link preview is shown (markers stay clickable)". If none exists, record in the commit body that no spec asserted a preview (nothing to change).

- [ ] **Step 4: Bug 4 + Bug 5 — `docs/potential/list.md` (manager) prose**

Add to the manager `list.md`, in clean prose (NO field/DB names):
- "If a contact's saved data is damaged, it is temporarily hidden from the list and the owner is notified to fix it by hand; the contact reappears once repaired."
- "The 💤 'finished' line always shows the step that was completed most recently."

- [ ] **Step 5: Bug 4 + Bug 5 — `docs/potential/system/list.md` (technical)**

Record:
- Per-contact fold guard: `list_service._safe_build_candidate_row` + `filter_counts_service` catch `(ValueError, KeyError)` per contact → skip the row + `logger.exception("candidate_fold_failed", contact_id=…)` → error topic (dedup). Narrow except; `TypeError` propagates. Data verified clean 2026-06-05 (defensive).
- Idle tie-break: 4 Track-B states carry `closed_event_id` (set at the close transition; doctor_2nd = donor-verdict id); `idle_line` sorts every candidate by `(close_date, closed_event_id)` desc.

- [ ] **Step 6: Confirm no new on-screen strings + drift-lock green**

Run:
```bash
pytest tests/libs/docs/ -q
```
Expected: PASS — `test_docs_flat_clean.py` (Cyrillic only inside RU/UZ tables) green; no new RU/UZ rows were introduced (Bug 2 only REMOVED a popup row; Bugs 1/3/4/5 add none).

- [ ] **Step 7: Commit**

```bash
git add docs/call/calling.md docs/call/system/calling.md docs/potential/list.md docs/potential/system/list.md
git commit -m "docs: sync specs for the 5 bugfixes (drop UZ-call popup; list resilience + idle tie-break; no preview)

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Final verification (before handoff to Post-work)

- [ ] **Step 1: Full default suite green**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS, no new xfails.

- [ ] **Step 2: Confirm tree state**

Run: `git status` and `git log --oneline main..HEAD | head`
Expected: clean tree; 6 new commits (one per bug + spec sync) on top of `master`.

> **Post-deploy reminders (NOT in this phase's code):** operator sets `TELEGRAM_WEBHOOK_IP=3.66.137.254` in prod `.env` (Bug 1); update memory `project_deploy_dns_crashloop_incident` "permanent fix" line once Bug 1 ships. No data backfill needed (Bug 4 data is clean).

---

## Self-review (run against the design)

**Spec coverage:** Bug 1 → Task 1 (settings + resolver + both webhook fns + ngrok-None). Bug 2 → Task 2 (`is_possible` + guard removal + template delete). Bug 3 → Task 3 (global `link_preview_is_disabled`). Bug 4 → Task 4 (list_service + filter_counts guards + docstring + TypeError-propagates). Bug 5 → Task 5 (4 models + 4 folds + idle_line + mutation check). Cross-cutting spec sync → Task 6. Every design "Decision (LOCKED)" is implemented.

**Open question resolved:** Bug 4 keeps `ValueError` + boundary catch (`InvalidPayloadDateError` NOT introduced) — matches the design default.

**Placeholder scan:** every code step shows full code; every run step states the exact command + expected result. No TBD/TODO.

**Type consistency:** `_resolve_webhook_ip(settings, *, use_ngrok)` and `_setup_webhook(..., *, ip=None)` / `_set_webhook_forever(..., *, ip=None)` signatures match across steps; `_safe_build_candidate_row(contact, events, *, now) -> CandidateRow | None` matches its call site; `closed_event_id: int = 0` is the same field name in all 4 models, all 4 folds, and `idle_line`.
