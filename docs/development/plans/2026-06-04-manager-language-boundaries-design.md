# Design — Manager UI language: one level (`_lang_var`), three transport boundaries

- **Date:** 2026-06-04
- **Project:** call_bot (trainee обзвон surface) + webapp + Unitalk webhook
- **Status:** scoped (design approved, ready for Plan)
- **Type:** cross-cutting bugfix (language resolution), NOT a new feature surface

---

## 1. Problem

An Uzbek-language trainee (Telegram app set to Uzbek) sees **Russian** text in parts
of the обзвон surface, and it sometimes **flips Russian → Uzbek** after the first
call. Reported for the contact-card header (`📋 Карточка контакта` →
`📋 Kontakt kartasi`) and the main-menu text
(`📞 Обзвон / 💎 Потенциальные анкеты / ❓ Помощник` →
`📞 Qoʻngʻiroqlar / 💎 Potensial anketalar / ❓ Yordamchi`).

### 1.1 Why it happens (verified in code)

The UI language is a single `ContextVar` — `_lang_var` in `libs/i18n.py`
(`default="ru"`). **Every** `_t(ru=…, uz=…)` reads only this var. The static UI is
100% bilingual (an AST scan of `call_bot` / `potential` / `libs` / `ad_telegram`
found **zero** `_t()` calls where `uz == ru`, and every Russian literal flagged has
a paired Uzbek sibling). So the leak is never a missing translation — it is always
`_lang_var` holding the wrong value at render time.

`_lang_var` is correctly set to the user's language **only** by `LangMiddleware`
(`libs/middleware/dispatcher/lang.py`), which runs on `dp.update.outer_middleware`
for **Telegram updates**. Two classes of render path get the wrong value:

1. **Overrides to a stale per-contact value.** The обзвон render layer overwrites
   the correct live `_lang_var` with `call_state.lang`:
   - `call_bot/services/tab_render_coordinator.py:300`
   - `call_bot/features/trainee/handlers/card.py:179`
   - `call_bot/api/routes/webapp/form.py` (`_try_rerender_card`, ~line 138)
   - `call_bot/services/webhook_card_renderer.py:112`

   `ContactState.lang` (`call_bot/models/call_state.py:25`) **defaults to `"ru"`** and
   only receives the real language at **call time** (`call_bot/services/call_service.py:123`
   reads `_lang_var.get()` when the trainee presses 📞). So for any contact that has
   **not been called yet**, `call_state.lang == "ru"`, and these renders paint
   Russian — overriding the trainee's real `uz`. After the first call,
   `call_state.lang` becomes `uz` and the next render flips to Uzbek. **This is the
   Russian → Uzbek flip.**

   Concretely for the symptoms: switching to the «Обзвон» tab while a not-yet-called
   card is open runs `_render_obzvon → _fetch_card` (sets `_lang_var = call_state.lang
   = "ru"`), then `render_main` paints the **main-menu text** in Russian too.

2. **No language set at all (outside `LangMiddleware`).** FastAPI webapp routes do
   not pass through aiogram middleware. `call_bot/api/routes/webapp/contact.py`
   (`_close_add_contact_block`) re-renders the main message with **no** `_lang_var`
   set → falls back to the `"ru"` default. (The potential-card re-render inside
   `form.py` PUT has the same exposure: it runs on whatever `_lang_var` happens to be.)

### 1.2 Full audit — every context that renders a `_t` string to a manager

| Context | Transport | Where `_lang_var` comes from today | Correct? |
|---|---|---|---|
| Trainee handlers, potential handlers, content-filter reply, access-denied, calendar, flows | Telegram update | `LangMiddleware` (`language_code`) | ✅ |
| Tab switch to «Обзвон» with open card | Telegram update | overridden to `call_state.lang` (`tab_render_coordinator.py:300`) | ❌ ru before first call |
| Card refresh re-render | Telegram update | overridden to `call_state.lang` (`card.py:179`) | ⚠️ ru only pre-call; refresh usually post-call |
| Webapp form save → call card re-render | Webapp (FastAPI) | overridden to `call_state.lang` (`form.py:138`) | ⚠️ ru pre-call |
| Webapp form save → potential card re-render | Webapp (FastAPI) | ambient (no set) → `"ru"` default | ❌ |
| Webapp add-contact → main message re-render | Webapp (FastAPI) | **no set** → `"ru"` default (`contact.py` `_close_add_contact_block`) | ❌ |
| Unitalk webhook → card re-render | Webhook (FastAPI) | `call_state.lang` (`webhook_card_renderer.py:112`) | ✅ in practice (a call always precedes the webhook → `uz`) |
| Card OPEN (`handle_on_contact`) | Telegram update | ambient `LangMiddleware` (no override) | ✅ |
| QA streaming "thinking" phrases | Telegram update (background task) | ambient (context copied at task creation) | ✅ |
| `ad_telegram` public intake, access-denied for non-managers | Telegram update | `LangMiddleware` (`language_code`) | ✅ (no manager row exists; out of scope) |

**Not language-bearing (no fix needed):** `webapp/error.py` (no render), `webapp/page.py`
(serves static HTML; the Mini App localizes itself in JS), `webapp/form.py` GET
(returns raw `FormData`; frontend localizes), `TelegramErrorHandler` (sends to the
developer error topic, not to a manager).

---

## 2. Decision

**Keep `_lang_var` as the single source of truth (the "one level"). Guarantee it is
set correctly at each of the three transport boundaries, each from its own live
signal. Remove the per-render overrides. No database, no new per-manager state.**

There are exactly three transports that can deliver a render to a manager. Each gets
**one** place that sets `_lang_var` on entry; business handlers never touch the
language:

| Transport | Single entry point | Language source (dynamic) |
|---|---|---|
| Telegram updates | `LangMiddleware` (already wired) | `event.from_user.language_code` |
| Webapp Mini App | `get_telegram_user` (the shared `Depends` of **all** webapp routes) | `initData → user.language_code` |
| Unitalk webhook | `webhook_card_renderer` (the webhook's render boundary) | `call_state.lang` (Redis, captured at call time) |

Shared core in `libs/i18n.py`:
- `_lang_var` — the only sink (unchanged).
- **new** `detect_lang(code) -> "ru" | "uz"` — the `language_code → language` rule,
  extracted from `LangMiddleware` so all boundaries decide identically.

### 2.1 Why no database (`managers.lang`) — rejected alternative

An earlier idea added a `managers.lang` column populated in `ManagerAccessMiddleware`.
**Rejected** because the language is already available dynamically everywhere it is
needed:
- Telegram updates carry `language_code` live.
- Webapp `initData` already carries `user.language_code` (the `TelegramUser` model in
  `schemas.py:42` already has the field; it is simply unused for `_lang_var` today).
- The **only** transport with no live language signal is the Unitalk webhook — and it
  already has the correct value via `call_state.lang` in Redis, because a CALL_END /
  CALL_ANSWER webhook is **always** preceded by a `directCall`, during which
  `call_service.py:123` captured the trainee's live `uz` into `call_state.lang`.

So a DB column would duplicate state that already exists, add a migration + model +
repository + middleware write on the hot path, and buy nothing. YAGNI.

### 2.2 Why the boundary, not explicit calls in each handler — rejected alternative

Putting `_lang_var.set(...)` explicitly in each webapp route / webhook handler is
**exactly how the bug arose**: it was done ad-hoc per render path, and `contact.py`
forgot it while the card paths set it wrong. Centralizing at the transport boundary
makes it impossible to forget (a new webapp route inherits the language through the
same `get_telegram_user` dependency it already declares) and keeps handlers thin
(`.claude/rules/handlers.md` §1).

### 2.3 What stays

`call_state.lang` stays — but **only** as the legitimate language source for the
Unitalk webhook (the one path with no live signal). It is no longer used to drive
Telegram-update or webapp renders.

---

## 3. Changes (exact, with before/after)

### 3.1 `libs/i18n.py` — add `detect_lang`

Add next to `_lang_var`:

```python
_SUPPORTED_LANGS: frozenset[str] = frozenset({"uz"})
_DEFAULT_LANG = "ru"


def detect_lang(code: str | None) -> str:
    """Resolve a Telegram ``language_code`` to a supported UI language.

    The single rule used at every transport boundary (Telegram middleware,
    webapp auth dependency): a code starting with a supported tag -> that
    language; everything else -> the default (``ru``).
    """
    prefix = code or ""
    for lang in _SUPPORTED_LANGS:
        if prefix.startswith(lang):
            return lang
    return _DEFAULT_LANG
```

### 3.2 `libs/middleware/dispatcher/lang.py` — use `detect_lang` (behaviour-preserving)

Replace the inline detection loop with the shared helper. Before:

```python
from libs.i18n import _lang_var
...
        user = data.get("event_from_user")
        code = getattr(user, "language_code", None) or ""
        lang = self._default
        for s in self._supported:
            if code.startswith(s):
                lang = s
                break
        user_id = getattr(user, "id", None)
        ...
        token = _lang_var.set(lang)
```

After:

```python
from libs.i18n import _lang_var, detect_lang
...
        user = data.get("event_from_user")
        code = getattr(user, "language_code", None)
        lang = detect_lang(code)
        user_id = getattr(user, "id", None)
        ...
        token = _lang_var.set(lang)
```

Implementation note: the `supported` / `default` constructor params become vestigial.
The **only** construction site is `libs/middleware/__init__.py:41` (`LangMiddleware()`,
no args) — verified by `grep -rn "LangMiddleware(" --include=*.py`. Since no caller
passes custom values, you may drop the two params plus their `__slots__` / `__init__`,
or keep the constructor and just have `__call__` call `detect_lang`. Either is fine;
dropping is cleaner. Keep the existing `logger.debug("lang_detected", …)` line.

### 3.3 `call_bot/api/routes/webapp/auth.py` — set language at the webapp boundary

This dependency runs for **every** webapp route (`form` GET/PUT, `contact` POST,
`error` POST). Set `_lang_var` from the validated initData user right before
returning. Add near the end of `get_telegram_user`:

```python
from libs.i18n import _lang_var, detect_lang
...
async def get_telegram_user(request: Request) -> TelegramUser:
    ...
    try:
        user = validate_init_data(init_data, settings.bot_token)
    except ValueError as e:
        logger.warning("webapp_auth_failed", reason=str(e))
        raise HTTPException(status_code=401, detail=str(e)) from None

    _lang_var.set(detect_lang(user.language_code))  # webapp language boundary
    logger.debug("webapp_auth_ok", user_id=user.id, lang=_lang_var.get())
    return user
```

Context note: a FastAPI dependency and its endpoint run in the **same** request task,
so a `ContextVar` set here is visible in the endpoint body and in any
`fire_and_forget_*` task spawned from it (tasks copy the context at creation). Each
request runs in its own task context, so there is no cross-request leak — no
`reset` needed.

### 3.4 Remove the Telegram-path overrides

Safe in **all** cases, including post-call: a Telegram render always wants the live
update's language (set by `LangMiddleware` from `language_code`), which is the
trainee's current app language. `call_state.lang` was at best an identical copy of
that and at worst the stale `"ru"` default — so removing the override can only fix,
never regress.

**`call_bot/services/tab_render_coordinator.py`** — in `_fetch_card` (~line 300),
delete the override:

```python
            return None
-       _lang_var.set(data.call_state.lang)
        return build_card_content(
            data,
            webapp_url=self._settings.call.webapp_url,
        )
```

Remove the now-unused `from libs.i18n import _lang_var` import (let ruff confirm).

**`call_bot/features/trainee/handlers/card.py`** — in `on_refresh` (~line 179),
delete the override:

```python
        if result.state_changed:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
-           _lang_var.set(data.call_state.lang)
            fire_and_forget_render(
                callback.bot,
                telegram_id,
                data,
                webapp_url=settings.call.webapp_url,
            )
```

Remove the now-unused `_lang_var` import (confirmed: it is used only at line 179).

### 3.5 Remove the webapp override in `form.py` PUT

**`call_bot/api/routes/webapp/form.py`** — in `_try_rerender_card`, delete the
override; the language now comes from `get_telegram_user` at request entry, and both
the call-card and potential-card re-renders inherit it.

```python
        async with asyncio.timeout(10):
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
-           _lang_var.set(data.call_state.lang)
            if data.msg_id is None:
                return
            await render_card(...)
```

Remove the now-unused `from libs.i18n import _lang_var` import if nothing else in the
file uses it (grep the file).

### 3.6 `call_bot/api/routes/webapp/contact.py` — no change needed

`_close_add_contact_block` needs no explicit set: `create_contact` declares
`user: TelegramUser = _get_user`, so `get_telegram_user` already set `_lang_var` from
initData before the body runs. The `fire_and_forget_batch_render` it spawns inherits
that context. (Add a one-line comment pointing to the boundary so a future reader
knows the language is established by the dependency.)

### 3.7 `call_bot/services/webhook_card_renderer.py` — no change

`_lang_var.set(data.call_state.lang)` at line 112 stays. This is the webhook's render
boundary and `call_state.lang` is the correct, call-time-captured language for it.

### 3.8 `call_state.lang` — keep

No removal. Still written at call time (`call_service.py:123`) and read by the webhook
renderer. Do **not** spend effort deleting the field; it has a real remaining consumer.

---

## 4. Edge cases (and why each is covered)

- **Not-yet-called contact, Telegram:** card open and tab switch now read live
  `LangMiddleware` value (`uz`) — override gone. ✅
- **Webapp add-contact / form-save before any call:** language from initData
  (`uz`), not the `"ru"` default. ✅
- **Background renders** (`fire_and_forget_render`, `fire_and_forget_batch_render`,
  QA streaming): spawned inside a context where `_lang_var` is already correct at the
  boundary → inherited. ✅
- **Webhook with no preceding call:** impossible — CALL_END / CALL_ANSWER only fire
  after `directCall`, which set `call_state.lang`. ✅
- **Non-managers** (`ad_telegram` public surface, access-denied users): unchanged —
  `LangMiddleware` + `language_code`. No manager identity, out of scope. ✅
- **`language_code` variants** (`"uz"`, `"uz-UZ"`, `"ru"`, `"en"`, `None`, `""`):
  handled by `detect_lang` (prefix match, default `ru`). ✅
- **Manager switches Telegram app language:** Telegram path follows it live every
  update; webapp follows it via initData; webhook follows the most recent call. ✅

---

## 5. Test plan (TDD)

Unit:
- `tests/libs/test_i18n.py` (or existing) — `detect_lang`: `"uz"`→uz, `"uz-UZ"`→uz,
  `"ru"`→ru, `"en"`→ru, `None`→ru, `""`→ru.
- `LangMiddleware` test still green (behaviour preserved) — `language_code="uz"` sets
  `_lang_var` to `uz`.

Integration / boundary:
- `get_telegram_user` sets `_lang_var` from `user.language_code`: build valid initData
  with `language_code="uz"` → after the dependency, `_lang_var.get() == "uz"`; with
  `"ru"`/absent → `"ru"`.

Drift-lock (source-grep, mirrors existing drift-lock style in `tests/libs/`):
- Assert the render layer no longer overrides language from call state: grep
  `tab_render_coordinator.py`, `features/trainee/handlers/card.py`,
  `api/routes/webapp/form.py` and assert **no** `_lang_var.set(<…>.call_state.lang)`.
  (Keep an allowlist of exactly one permitted site:
  `services/webhook_card_renderer.py`.)

E2E regression (the actual bug) — `tests/call_bot/.../` via `e2e_bot` /
`MockTelegramBot`, module-level
`pytestmark = [pytest.mark.xdist_group("call_bot_db"), pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]`:
- Drive an update with `from_user.language_code="uz"`, open a **not-yet-called**
  contact card, then switch to the «Обзвон» tab. Assert the rendered main-message text
  is the **Uzbek** variant (`💎 Potensial anketalar`, `❓ Yordamchi`) and the card
  header is `📋 Kontakt kartasi` — i.e. Uzbek from the first render, no flip.
- The mock update's `from_user` MUST carry `language_code="uz"` (set it via
  `UpdateBuilder`); without it `LangMiddleware` defaults to `ru` and the test cannot
  detect the regression. Check `tests/mock_server/` `UpdateBuilder` exposes
  `language_code`; if not, add it (mock-parity rule, `.claude/rules/testing.md`).

---

## 6. Spec sync

This is a cross-cutting language-resolution bugfix, not a new manager-facing feature,
so it does **not** introduce a new `docs/<project>/<feature>.md` + `system/` pair. The
visible behaviour (Uzbek managers see Uzbek immediately) is already the documented
intent of the bilingual UI. During Plan, grep `docs/call/` + `docs/call/system/` for
any spec that describes the contact-card / main-menu language; if one exists, add a
one-line note that language is resolved per transport boundary via `_lang_var`. Do not
create a new spec pair solely for this fix.

---

## 7. Out of scope

- Manual 🇷🇺/🇺🇿 language toggle button (deferred; would be its own feature with its
  own UX and a persisted preference — at that point a stored per-manager language
  becomes justified).
- Bot **commands menu** localization (`set_my_commands` has no `uz` variant; only
  descriptions are localized). Pre-existing, minor, separate.
- Mini App **frontend** i18n (JS) — independent of `_lang_var`.

---

## 8. File map

| File | Change |
|---|---|
| `libs/i18n.py` | **add** `detect_lang(code)` (+ `_SUPPORTED_LANGS` / `_DEFAULT_LANG`) |
| `libs/middleware/dispatcher/lang.py` | use `detect_lang`; drop vestigial params if unused |
| `call_bot/api/routes/webapp/auth.py` | `get_telegram_user` sets `_lang_var = detect_lang(user.language_code)` |
| `call_bot/services/tab_render_coordinator.py` | **remove** `_lang_var.set(call_state.lang)` (+ unused import) |
| `call_bot/features/trainee/handlers/card.py` | **remove** `_lang_var.set(call_state.lang)` (+ unused import) |
| `call_bot/api/routes/webapp/form.py` | **remove** `_lang_var.set(call_state.lang)` in `_try_rerender_card` (+ unused import) |
| `call_bot/api/routes/webapp/contact.py` | no code change (comment only — language from dependency) |
| `call_bot/services/webhook_card_renderer.py` | **no change** (legitimate webhook boundary) |
| `call_bot/models/call_state.py`, `services/call_service.py`, `repositories/redis_call_state.py` | **no change** (`call_state.lang` kept for webhook) |
| tests | `detect_lang` unit, `get_telegram_user` boundary, render-layer drift-lock, E2E regression |
