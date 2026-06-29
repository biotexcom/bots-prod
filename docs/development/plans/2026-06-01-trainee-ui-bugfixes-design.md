# Design — Trainee UI bugfixes (2026-06-01)

Status: **ready for Plan** — bugs #1–#4 are FINAL and owner-approved. Collection is
closed. Each bug records the exact **before → after** code (file:line) so the
Plan/Execute sessions do not guess.

Cycle: this is the **Design** step. Next: `superpowers:writing-plans` →
`docs/plans/2026-06-01-trainee-ui-bugfixes.md` (TDD steps). Spec-sync target per bug.

### Reading guide for the Plan/Execute session (READ THIS FIRST)
- **Do NOT invent anything.** Every fact needed to implement is in THIS file:
  root causes, the owner's decisions, the web-verified facts (with Sources), the
  cross-file/edge/bottleneck analysis. If something is not stated here, OPEN the
  referenced file and read it — do not guess.
- **Line numbers are anchors as of 2026-06-01** (the `~` ones are approximate).
  Before editing, open the file and locate the named function / symbol; the code
  may have shifted a few lines. A `...` inside a Before/After snippet means
  «keep the existing surrounding code unchanged — read the file to see it».
- **Web findings are already captured** in each bug's «Verified (web + repo)» and
  «Sources» blocks. You do NOT need to re-search; trust the recorded facts.
- **Status:** Bugs #1–#4 are FINAL and approved by the owner. Collection is CLOSED
  (the owner confirmed no more bugs). Proceed straight to `superpowers:writing-plans`.
- **Cross-bug coupling:** Bug #2 §2 and Bug #3 §5 edit the SAME line in
  `libs/flows/text_input_cli.py` — implement per Bug #3's «Cross-bug interaction».

---

## Bug #1 — 💎 Потенциальные / ❓ Помощник tabs must stay red while a contact card is open

### Symptom
On the Обзвон contact card (screenshot: «Kontakt kartasi … Qo'ng'iroq natijasi …
Ro'yxatga»), the 💎 and ❓ tabs show blue instead of red. They must be **red**
for the whole time a card is on screen.

### Desired behaviour (owner, verbatim)
> «Пока не нажала "вернуться к списку" — кнопки всегда красные.»

So: a contact card is open ⟹ 💎 and ❓ are **red** (`danger`). The trainee taps
«◀️ Ro'yxatga / К списку» ⟹ tabs flip to **blue** (`primary`). Nothing else
changes the tab colours while a card is open.

### Root cause
The tab colours live on a separate pinned «anchor» message. They change **only**
when something explicitly calls `MainMessageService.set_anchor_block(...)` /
`update_anchor_tab(...)`. Card rendering (`render_card` / `fire_and_forget_render`)
edits **only the main message** — it never touches the anchor.

The red block is asserted in exactly **one** of many card-render doors —
`handle_on_contact` (`call_bot/features/trainee/handlers/card.py:53`). Every other
render path leaves the anchor at whatever colour it happened to be:

| Card-render path | File | Sets red today? |
|---|---|---|
| open card (click number) | `handlers/card.py` `handle_on_contact` | ✅ yes |
| 📞 call | `handlers/card.py` `on_call` | ❌ no |
| 🔄 refresh | `handlers/card.py` `on_refresh` | ❌ no |
| pick disposition | `handlers/disposition.py` `_on_disposition` | ❌ no |
| webhook CALL_END / CALL_ANSWER | `services/webhook_card_renderer.py` | ❌ no |
| switch back to Обзвон tab | `services/tab_render_coordinator.py:177` (`render_main`, default `blocked_tabs=frozenset()`) | ❌ no |

The «red while card open» invariant is bolted onto one entry point instead of
being a property of state, so any other door (or a stale anchor after a bot
restart) shows the wrong colour.

### Fix — approach A (centralize the Обзвон red-block rule)
Make the anchor colour a pure function of the two flags that already encode
"the Обзвон surface is locked": `current_contact_id` (a contact card is open)
**OR** `adding_contact` (the add-contact phone flow is in progress). One helper
is the single source of truth; transition points call it instead of hardcoding
blocked sets.

`current_contact_id is not None OR adding_contact` → red `{"potential", "qa"}`;
else → blue.

#### Compatibility / edge-case findings (cross-file pass — MUST hold)
1. **Two lock sources, not one.** The red block is set today by BOTH
   `current_contact_id` (card: `handlers/card.py:53`) AND `adding_contact`
   (add-contact: `handlers/add_contact.py:84`, `api/routes/webapp/contact.py:107`).
   A helper keyed on `current_contact_id` alone would compute *blue* mid-add-contact
   and wrongly clear that block. → the helper reads **both** flags.
2. **Off-tab guard.** `set_anchor_block` paints relative to the *active* tab. If
   the helper ran while active_tab is potential/qa it could paint the active tab
   red. → helper early-returns unless `active_tab == "obzvon"`. (Under the
   invariant the lock flags are only set on Обзвон, so this is defence-in-depth.)
3. **Red persists by itself — do NOT spray the helper on hot paths.** `on_call` /
   `on_refresh` / `on_disposition` edit ONLY the main message; the anchor keeps
   its colour. After `handle_on_contact` set red, it stays red through all
   re-renders with **zero** extra calls. Adding an awaited `editMessageReplyMarkup`
   to each click would cost a Telegram round-trip even on the "not modified" path
   (~100-200 ms, visible under `pre=False` for disposition, plus rate-limit load).
   So those three handlers get **no change**.

#### Provider scopes (verified)
`MainMessageServiceProvider` and `WebhookCardRendererProvider` are both
`Scope.REQUEST`; the webhook route opens a REQUEST scope per call → injecting
`MainMessageService` into `WebhookCardRenderer` is safe. `MainMessageService`
needs `RedisTraineeSession` + `Bot`, both already REQUEST-available.

### Before → After

#### 0. Typed constant — `libs/templates/main_keyboard.py`
To avoid a `frozenset[str]` vs `frozenset[ActiveTab]` mypy mismatch (do NOT write a
locally-annotated ternary `blocked: frozenset[ActiveTab] = … if … else …`), add one
typed constant next to `ALL_TAB_LABELS` (line 38). `ActiveTab` + `Final` are already
imported (lines 14, 25):
```python
LOCKED_TABS: Final[frozenset[ActiveTab]] = frozenset({"potential", "qa"})
```

#### 1. New helper — `call_bot/services/main_message_service.py`
Add at the end of `MainMessageService` (after `set_anchor_block`, line ~263).
Extend the existing import (line 32) to add the constant:
`from libs.templates.main_keyboard import ActiveTab, LOCKED_TABS, build_tab_row`.
`self._session` is `RedisTraineeSession`. Session getters confirmed:
`get_active_tab` (l.132), `get_current_contact_id` (l.160), `get_adding_contact` (l.183).

```python
    async def sync_obzvon_anchor(self, telegram_id: int) -> None:
        """Bug #1: the 💎/❓ tabs stay red the whole time the Обзвон surface is
        locked (a contact card is open OR the add-contact flow is in progress)
        and flip to blue only when the trainee returns to the list.

        Single source of truth for the Обзвон red-block. Off the Обзвон tab this
        is a no-op (blocked-tab colours apply only to that surface).
        """
        if await self._session.get_active_tab(telegram_id) != "obzvon":
            return
        current = await self._session.get_current_contact_id(telegram_id)
        adding = await self._session.get_adding_contact(telegram_id)
        # Both branches are frozenset[ActiveTab] (LOCKED_TABS is typed; empty
        # frozenset() unifies) → `blocked` is frozenset[ActiveTab]: no annotation,
        # no frozenset[str] mismatch.
        blocked = LOCKED_TABS if (current is not None or adding) else frozenset()
        await self.set_anchor_block(telegram_id, blocked_tabs=blocked)
```

#### 2. `handle_on_contact` — `handlers/card.py:51-55` (DRY: replace explicit block)
Before:
```python
    await trainee_session.save_current_contact_id(telegram_id, contact_id)
    fire_and_forget_render(bot, telegram_id, data, webapp_url=settings.call.webapp_url)
    await main_msg.set_anchor_block(
        telegram_id, blocked_tabs=frozenset({"potential", "qa"})
    )
```
After:
```python
    await trainee_session.save_current_contact_id(telegram_id, contact_id)
    fire_and_forget_render(bot, telegram_id, data, webapp_url=settings.call.webapp_url)
    await main_msg.sync_obzvon_anchor(telegram_id)  # card open → red
```

#### 3. `handle_on_back` — `handlers/batch.py:44-45` (DRY: replace explicit blue)
`on_back` clears `current_contact_id` FIRST, so the helper resolves to blue.
Before:
```python
    await trainee_session.save_current_contact_id(telegram_id, None)
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
```
After:
```python
    await trainee_session.save_current_contact_id(telegram_id, None)
    await main_msg.sync_obzvon_anchor(telegram_id)  # card closed → blue
```

#### 4. Add-contact — `handlers/add_contact.py` (DRY, behaviour identical)
- `handle_on_add_contact` (line 84-86): replace
  `set_anchor_block(... frozenset({"potential","qa"}))` with
  `await main_msg.sync_obzvon_anchor(telegram_id)` — but the `adding_contact`
  flag is saved at line 76 BEFORE this, so the helper resolves to red. ✓
- `handle_on_cancel_add` (line 104-105): flag cleared at line 104 BEFORE → helper
  resolves to blue. Replace the explicit `set_anchor_block(... frozenset())`.

#### 5. Webapp create — `api/routes/webapp/contact.py:106-107` (DRY)
`_close_add_contact_block` clears `adding_contact` (line 106) then sets blue.
Replace line 107 `set_anchor_block(... frozenset())` with
`await main_msg.sync_obzvon_anchor(telegram_id)` (no card opened → blue).

#### 6. `switch_tab` → obzvon — `services/tab_render_coordinator.py` (latent leak; no extra call)
`render_main` already flips the anchor on a tab change but always with implicit
`blocked_tabs=frozenset()`. Extend `render_main` to accept `blocked_tabs` and
have the obzvon branch derive it. (Under the invariant this renders the LIST with
no card, so blocked is empty in practice — but this closes the defensive gap
without an extra API call.)

**`MainMessageService.render_main`** (`main_message_service.py:165-204`) — two exact changes: (a) add `blocked_tabs` param; (b) pass it at the `update_anchor_tab` call (line 198).
Before (signature, lines 165-173):
```python
    async def render_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> None:
```
After:
```python
    async def render_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
        blocked_tabs: frozenset[ActiveTab] = frozenset(),
    ) -> None:
```
Before (line 197-198, unchanged body above it stays):
```python
        # Tab flipped — also update the anchor (and persist active_tab inside).
        await self.update_anchor_tab(telegram_id, active_tab=active_tab)
```
After:
```python
        # Tab flipped — also update the anchor (and persist active_tab inside).
        await self.update_anchor_tab(
            telegram_id, active_tab=active_tab, blocked_tabs=blocked_tabs
        )
```

**Coordinator obzvon branch** (`tab_render_coordinator.py:177-185`).
Before:
```python
        elif target == "obzvon":
            text, kb = await self._render_obzvon(telegram_id)
            await self._main_msg.render_main(
                telegram_id,
                active_tab=target,
                main_msg_id=main_msg_id,
                content_text=text,
                content_kb=kb,
            )
```
After:
```python
        elif target == "obzvon":
            text, kb = await self._render_obzvon(telegram_id)
            current = await self._session.get_current_contact_id(telegram_id)
            adding = await self._session.get_adding_contact(telegram_id)
            blocked = LOCKED_TABS if (current is not None or adding) else frozenset()
            await self._main_msg.render_main(
                telegram_id,
                active_tab=target,
                main_msg_id=main_msg_id,
                content_text=text,
                content_kb=kb,
                blocked_tabs=blocked,
            )
```
Extend the existing `tab_render_coordinator.py` import (line 40-44) to add the
constant: `from libs.templates.main_keyboard import (ActiveTab, LOCKED_TABS,
tab_already_active_popup, tab_blocked_from_card_popup)`. `blocked` is
`frozenset[ActiveTab]` (both branches typed) — no local annotation needed.

#### 7. Webhook renderer — `services/webhook_card_renderer.py` (only genuinely-new re-assert)
The webhook is the one path that re-shows a card **unprompted** (after a bot
restart the anchor could be stale-blue). Inject `MainMessageService`, sync after
a successful render. `render_if_active` already gates on `active_tab=="obzvon"
AND current==contact_id`, so this fires ≈once per call result — not a hot path.

**`services/webhook_card_renderer.py`** — exact edits.
New import (top of file, with the other `call_bot.services` imports):
```python
from call_bot.services.main_message_service import MainMessageService
```
Before (slots, line 32):
```python
    __slots__ = ("_bot", "_card_fetcher", "_session", "_settings")
```
After:
```python
    __slots__ = ("_bot", "_card_fetcher", "_main_msg", "_session", "_settings")
```
Also add the type annotation next to the existing ones (lines 34-37):
```python
    _main_msg: MainMessageService
```
Before (`__init__`, lines 39-49):
```python
    def __init__(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._bot = bot
        self._session = trainee_session
        self._settings = settings
```
After:
```python
    def __init__(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
        main_msg: MainMessageService,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._bot = bot
        self._session = trainee_session
        self._settings = settings
        self._main_msg = main_msg
```
`_render` success path — the method currently ends with the `stamina.retry_context`
block wrapped in `try/except (TelegramAPIError, httpx.HTTPError, RedisError)` (lines
114-135). Add the anchor sync INSIDE the `try`, right after the `async for attempt …`
loop completes (so it runs only when the render succeeded, before the `except`):
```python
            async for attempt in stamina.retry_context(
                on=TelegramNetworkError,
                attempts=2,
                wait_initial=1.0,
                wait_max=1.0,
                wait_jitter=0.0,
            ):
                with attempt:
                    await render_card(
                        self._bot,
                        telegram_id,
                        data,
                        webapp_url=self._settings.call.webapp_url,
                    )
            await self._main_msg.sync_obzvon_anchor(telegram_id)  # ← add this line
        except (TelegramAPIError, httpx.HTTPError, RedisError):
            logger.exception(
                "webhook_render_failed",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
```

**Provider** — `call_bot/providers/webhook_card_renderer.py`. Exact.
New import:
```python
from call_bot.services.main_message_service import MainMessageService
```
Before (lines 14-22):
```python
    @provide(scope=Scope.REQUEST)
    def webhook_card_renderer(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
    ) -> WebhookCardRenderer:
        return WebhookCardRenderer(card_fetcher, bot, trainee_session, settings)
```
After:
```python
    @provide(scope=Scope.REQUEST)
    def webhook_card_renderer(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
        main_msg: MainMessageService,
    ) -> WebhookCardRenderer:
        return WebhookCardRenderer(
            card_fetcher, bot, trainee_session, settings, main_msg
        )
```
(Dishka resolves `MainMessageService` at REQUEST scope — same scope as the
provider — so no scope change is needed.)

> **Out of scope (verified safe to skip):** `on_call`, `on_refresh`,
> `on_disposition` — anchor untouched, red persists; no DI change, no extra call.
> `on_new_batch` / `on_refresh_batch`, `/start` — only reachable with the surface
> unlocked → blue by construction.

### Bottleneck summary
- Hot path (every card click): **0** extra Telegram calls — red persists.
- Transitions (open/back/add/cancel/create): same one anchor edit as today,
  just routed through the helper (no new calls).
- Webhook: ≤1 anchor edit per call result. (If even that is unwanted, add a
  Redis `anchor_blocked: bool` flag + `save/get` so the helper skips the edit
  when already correct — deferred unless profiling shows it matters.)

### Tests (TDD — write first, watch fail, then implement)
- `tests/call_bot/services/test_main_message_service.py` — `sync_obzvon_anchor`
  truth table: card open → red; adding_contact → red; both clear → blue;
  active_tab != obzvon → no-op (no `update_anchor_tab` call). Plus `render_main`
  passes `blocked_tabs` through to `update_anchor_tab`.
- `tests/call_bot/features/trainee/test_card_handlers.py` /
  `test_add_contact_block.py` — `on_contact`/`on_back`/add/cancel call
  `sync_obzvon_anchor` (replace existing `set_anchor_block` assertions).
- `tests/call_bot/api/webapp/test_contact.py` — create calls `sync_obzvon_anchor`.
- webhook renderer test — sync called on success; not called when render skipped.
- `tests/call_bot/services/test_tab_render_coordinator.py` — obzvon switch-back
  passes the derived `blocked_tabs`.
- E2E: open card → 💎/❓ red; call/refresh/disposition → still red; «К списку» → blue;
  add-contact → red; cancel → blue.

### Spec-sync (final task of the phase)
`docs/call/` — the card / tab spec: while a contact card is open **or** the
add-contact flow is in progress, the 💎 and ❓ tabs are **red** (RU «красные» /
UZ «qizil»); they become **blue** only after «◀️ К списку / Ro'yxatga» or
cancelling/finishing add-contact. Non-technical wording, RU/UZ.

---

## Bug #2 — LLM/assistant output rendered as HTML → Telegram rejects the send

### Symptom
When the потенциальные LLM normalizer or the QA Помощник answers, the reply
fails to render: the manager sees nothing after the streaming animation (or no
answer at all). The model returns plain text / Markdown containing `<`, `>`, `&`,
which Telegram's HTML parser rejects with `400 "can't parse entities"`.

### Root cause
The bot is built with a **global default** `parse_mode=ParseMode.HTML`
(`libs/providers/infra.py:62`). Any `send_message` / `send_message_draft` that
omits `parse_mode` is parsed as HTML. The LLM/Claude output is NOT valid HTML.

Two final-message sites send raw LLM text as HTML:

1. **Потенциальные** — `libs/flows/text_input_cli.py:205-210`: sends the
   normalizer result with `parse_mode="HTML"` and **no try/except, no escape**.
   A single `<`/`&` → `TelegramBadRequest` → caught only by `fire_and_forget_stream`'s
   error logger → the review message (Confirm/Edit/Cancel) **never appears**.
2. **QA Помощник** — `qa/features/qa_assistant/handlers/handler.py:59-72`: tries
   HTML, catches the parse error, but the fallback re-send **omits `parse_mode=None`**,
   so the global HTML default still applies → it fails **again**, this time
   outside the `try` → uncaught → no answer reaches the user.

Plus the live draft stream (`libs/services/claude_streaming.py`, 4 ×
`send_message_draft`) inherits the HTML default; partial frames with `<` 400 and
are silently swallowed (`except TelegramBadRequest: pass`) → stream stutters.

### Verified (web + repo, June 2026)
- **`parse_mode=None` overrides the global HTML default → plain text** — aiogram
  Global-defaults docs, and already used deliberately in this repo
  (`potential/.../render/callback_confirm.py:136`, `archive_confirm.py:97`).
- **`sendMessageDraft` accepts `parse_mode` / `entities`** — aiogram 3.27 / Bot
  API 9.3 (2025-12-31), available to all bots since 9.5 (2026-03-01). So drafts
  can be sent `parse_mode=None`.
- Text length is `1-4096` after entity parsing; an over-long text yields a
  different error («too long»), NOT «can't parse entities» — so the substring
  guard is safe.

### Fix — one shared helper (DRY), used by both surfaces
Render free-form LLM/assistant text through a single helper that tries HTML
(preserves any valid formatting) and gracefully degrades to plain on a parse
error. Fixes Потенциальные (adds the missing fallback) and QA (repairs the
broken fallback) in one place.

#### Before → After

##### 1. New helper — `libs/telegram/llm_message.py` (new file)
```python
"""Send free-form LLM/assistant text safely under a global HTML parse_mode.

The bot's default parse_mode is HTML (libs/providers/infra.py), but Claude/LLM
output is not valid Telegram HTML, so a raw send can 400 "can't parse entities".
Try HTML (keeps any valid formatting); on a parse error fall back to plain text.
"""
from __future__ import annotations

import structlog
from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, Message

logger = structlog.get_logger(__name__)


async def send_llm_text(
    bot: Bot,
    chat_id: int,
    text: str,
    *,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    try:
        return await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as e:
        if "can't parse entities" not in str(e):
            raise  # "too long" / "chat not found" / "bot blocked" must propagate
        logger.info("llm_html_parse_fallback", chat_id=chat_id, error=str(e))
        return await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=None,  # override the global HTML default → plain text
            reply_markup=reply_markup,
        )
```

##### 2. Потенциальные — `libs/flows/text_input_cli.py:205-210`
Before:
```python
    final_msg = await bot.send_message(
        chat_id=tid,
        text=final_text,
        parse_mode="HTML",
        reply_markup=reply_markup,
    )
```
After (import `from libs.telegram.llm_message import send_llm_text`):
```python
    final_msg = await send_llm_text(bot, tid, final_text, reply_markup=reply_markup)
```
> ⚠️ **Bug #3 §5 changes this SAME line further** (`final_text` → `display_text`).
> If implementing both bugs, converge to Bug #3's final form — see Bug #3
> «Cross-bug interaction». Do not apply as two independent diffs.

##### 3. QA Помощник — `qa/features/qa_assistant/handlers/handler.py:59-72`
Before:
```python
    try:
        final_msg = await bot.send_message(
            chat_id=telegram_id,
            text=final_text,
            parse_mode=ParseMode.HTML,
        )
    except TelegramBadRequest as e:
        if "can't parse entities" not in str(e):
            raise
        logger.info("qa_html_parse_fallback", tid=telegram_id, error=str(e))
        final_msg = await bot.send_message(
            chat_id=telegram_id,
            text=final_text,
        )
```
After (import `send_llm_text`; drop now-unused `ParseMode` / `TelegramBadRequest`
imports):
```python
    final_msg = await send_llm_text(bot, telegram_id, final_text)
```

##### 4. Draft stream — `libs/services/claude_streaming.py` (same root cause)
Add `parse_mode=None` to all 4 `send_message_draft(...)` calls (lines 38, 92,
107, 117) so partial LLM frames with `<`/`&` stop 400-ing and being dropped. No
extra calls — just the explicit param. Example:
```python
                await bot.send_message_draft(
                    chat_id=chat_id,
                    draft_id=draft_id,
                    text=draft_text,
                    parse_mode=None,
                )
```

> **Out of scope / verified safe to leave:** `classify_error(...)` error banners
> are controlled bilingual templates (not raw LLM) — keep HTML. The Uzbek
> translation result and the card render use `format_full_text_block` (HTML-escape)
> — already safe. Over-4096 truncation: QA already truncates; for the normalizer
> it stays a propagated «too long» error (rare) — note as a possible follow-up,
> not part of this fix.

### Bottleneck / cost (how it is bounded)
- Final message: a normal normalized note («хочет программу») has no `<`/`&` → the
  HTML attempt succeeds on the first try = **1** Telegram call. The double call
  (HTML → plain) happens ONLY when the text actually contains an HTML-breaking
  char — rare → negligible. No retry loop, no per-char escaping.
- Draft frames: adding `parse_mode=None` is a pure parameter change — **0** extra
  calls; it removes the silent frame-drop instead of adding work.
- No new state, no Redis, no DB. Decision: keep the try-HTML→plain helper (vs
  plain-only) so any valid formatting the model emits is preserved; the rare
  second call is an acceptable cost for that.

### Tests (TDD)
- `tests/libs/telegram/test_llm_message.py` — `send_llm_text`: valid text → one
  HTML send; text with `<`/`&` → HTML 400 «can't parse entities» → second send
  with `parse_mode=None`; other `TelegramBadRequest` (e.g. «too long») → re-raised,
  no second send; `reply_markup` passed through in both branches.
- `tests/qa/.../test_handler.py` — `on_question_logic` routes through `send_llm_text`
  (mock raising «can't parse entities» on first call → plain send succeeds, answer
  delivered).
- `tests/potential/.../test_text_input_cli.py` (or the owning flow test) — review
  message is delivered when `final_text` contains `<`.
- `tests/.../test_claude_streaming.py` — draft sends pass `parse_mode=None`.

### Spec-sync (final task)
`docs/potential/` and `docs/qa/` (or the assistant spec): note that normalizer /
assistant replies are always displayed even when they contain special characters
(`<`, `>`, `&`) — non-technical wording, RU/UZ. No user-visible behaviour change
beyond «the answer now always shows».

### Sources
- aiogram Global defaults — https://docs.aiogram.dev/en/latest/api/defaults.html
- aiogram sendMessageDraft (3.27) — https://docs.aiogram.dev/en/dev-3.x/api/methods/send_message_draft.html
- Telegram Bot API changelog (9.3 sendMessageDraft) — https://core.telegram.org/bots/api-changelog

---

## Bug #3 — normalizer persists the «Подтверждаешь?» confirmation line (and prefixes)

### Symptom
When the потенциальные normalizer cleans a note, the **saved** text (and its Uzbek
translation) includes the trailing confirmation prompt «**Подтверждаешь?**» /
«**Tasdiqlaysizmi?**». Only the pure normalized text must be stored — no prefix,
no suffix, nothing the model added on its own.

### Root cause
The confirmation line is **instructed by the normalizer prompt** — it is not an
LLM mistake:
- `potential-normalizer/CLAUDE.md:28` — «End every normalized text with
  **Подтверждаешь?** … For merge mode: **Добавил к лечению. Подтверждаешь?**»
- `potential-normalizer/CLAUDE.md:11-12` (output discipline) — «response is …
  Normalized text + **Подтверждаешь?**»
- `potential-normalizer/.claude/rules/potential-normalizer-formatting.md` rule 4
  — «The confirmation line at the end is always **bold**.»
- All 14 examples in `potential-normalizer-examples.md` end with `**Подтверждаешь?**`.

`libs/flows/text_input_cli.py` then persists the **whole** model output:
`last_normalized_text = final_text` (line 227) → on confirm `final_ru = last_text`
(line 265) → translated (Uzbek gets «Tasdiqlaysizmi?» too) → written to the event.
So a UI prompt leaks into stored data. (Prefixes like «Готово»/«Вот перевод» are
already forbidden by the prompt — the confirmation suffix is the real offender.)

### Decision (owner)
**Approach B — the model outputs ONLY the normalized text; the bot renders the
«Подтверждаешь?» prompt as its own bilingual UI line.** Robust (no string surgery
on data), fixes the Uzbek translation and the correction-context, cleanly
separates DATA (normalized text) from UI (confirm prompt). A tiny defensive
`strip_confirm_line` stays in code as a safety net in case the model slips.

> Scope note: this edits `potential-normalizer/CLAUDE.md` + its
> `.claude/rules/*.md`. These are the **normalizer feature's runtime prompt**
> (shipped in S50), NOT the repository governance `CLAUDE.md` / `.claude/rules/`
> that the phase rules forbid touching. The executor must edit the
> `potential-normalizer/` prompt deliberately (it IS the implementation here).

### Ultrathink note (researched, June 2026)
`ultrathink` (~31 999 thinking-token budget) works with `--model sonnet` in
`claude -p` — it is an in-context instruction recognised by Claude Code. But it
is **irrelevant to this bug**: the «Подтверждаешь?» line is *instructed*, not a
reasoning failure, so more thinking cannot remove it. It also adds latency
(thinking billed as output tokens) which hurts the normalizer's streaming UX, the
keyword is deprecated in recent Claude Code (auto-thinking / `/effort`), and a
known `stream-json` regression (v2.1.8) dropped thinking blocks the normalizer
parses. → do NOT add ultrathink; fix via prompt + code.

### Before → After

#### 1. `potential-normalizer/CLAUDE.md` — output discipline + style
- **output-discipline** (lines 10-16): change item 1 from «Normalized text +
  **Подтверждаешь?**» to «Normalized text ONLY — no confirmation line, no
  prefix, no suffix, nothing the model adds on its own». Keep items 2
  (clarification, starts with ❓) and 3 (pure translation) as-is.
- **Style** (line 28): DELETE the bullet «End every normalized text with
  **Подтверждаешь?** … For merge mode: **Добавил к лечению. Подтверждаешь?**».

#### 2. `potential-normalizer/.claude/rules/potential-normalizer-formatting.md`
- Rule 4: DELETE «The confirmation line at the end is always **bold**.» (the rest
  of rule 4 — Markdown emphasis, no HTML tags — stays).

#### 3. `potential-normalizer/.claude/rules/potential-normalizer-examples.md`
- Remove the trailing `**Подтверждаешь?**` / `**Tasdiqlaysizmi?**` line (and the
  blank line before it) from EVERY example, so each example's Output is the pure
  normalized text. KEEP the «Correction (NO meta-comments)» example's lesson, but
  drop its confirm lines too. (Contradiction-free: instructions say no confirm
  line ⟹ examples must not show one.)

#### 4. New UI template — `libs/templates/flows.py` (`FlowPrompts`)
```python
    @staticmethod
    def confirm_question() -> str:
        return _t(ru="Подтверждаешь?", uz="Tasdiqlaysizmi?")
```
(Plain text — no `**`/`<b>`: the review message goes through `send_llm_text`
which may fall back to plain; the Confirm/Edit/Cancel buttons already carry the
action. Keep it un-styled to avoid literal-`<b>` on the plain fallback.)

#### 5. `libs/flows/text_input_cli.py` `_normalization_task` (lines ~179-228)
Add a defensive strip helper (module-level), separate stored DATA from displayed UI,
and route the send through `send_llm_text` (bug #2).
```python
import re

_CONFIRM_RE = re.compile(
    r"\s*\**\s*(Подтверждаешь\?|Tasdiqlaysizmi\?|Добавил к лечению\.\s*Подтверждаешь\?)\s*\**\s*$"
)

def strip_confirm_line(text: str) -> str:
    """Safety net: the normalizer prompt no longer appends a confirmation line,
    but if the model slips, drop a trailing «Подтверждаешь?»/«Tasdiqlaysizmi?»."""
    return _CONFIRM_RE.sub("", text).rstrip()
```
Before:
```python
    is_clarification = final_text.lstrip().startswith("❓")
    ...
    final_msg = await bot.send_message(
        chat_id=tid,
        text=final_text,
        parse_mode="HTML",
        reply_markup=reply_markup,
    )
    cli_msg_ids.append(final_msg.message_id)
    ...
    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=final_text,
    )
```
After — fold `display_text` INTO the EXISTING `is_clarification` if/else (the one
that already builds `reply_markup` at current lines 186-203). Do NOT add a second
`if is_clarification`. Keep the `cancel_btn` / `confirm_btn` / `edit_btn` building
exactly as today:
```python
    is_clarification = final_text.lstrip().startswith("❓")
    # normalized = stored DATA (pure); display_text = what the manager sees.
    normalized = final_text if is_clarification else strip_confirm_line(final_text)

    cancel_btn = styled_button(...)                      # unchanged
    if is_clarification:
        reply_markup = InlineKeyboardMarkup(inline_keyboard=[[cancel_btn]])  # unchanged
        display_text = final_text                        # a question — show as-is
    else:
        confirm_btn = styled_button(...)                 # unchanged
        edit_btn = styled_button(...)                    # unchanged
        reply_markup = InlineKeyboardMarkup(             # unchanged
            inline_keyboard=[[confirm_btn, edit_btn], [cancel_btn]],
        )
        display_text = f"{normalized}\n\n{FlowPrompts.confirm_question()}"

    final_msg = await send_llm_text(bot, tid, display_text, reply_markup=reply_markup)
    cli_msg_ids.append(final_msg.message_id)
    ...
    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=normalized,  # pure: drives both save + correction context
    )
```
`strip_confirm_line` + `_CONFIRM_RE` go at module level (top of `text_input_cli.py`,
with the other imports — add `import re`).
`handle_confirm_callback` already reads `last_normalized_text` → `final_ru` →
translates → returns `CliSaveContext`. With `normalized` pure, the saved `full_ru`
AND the Uzbek `full_uz` are now clean — no further change needed there.

### Edge cases / compatibility
- **Clarification branch** unchanged: model still returns `❓…`, no confirm line,
  not stored as normalized data. `normalized = final_text` for that path.
- **Correction context**: `Предыдущий текст: {last_normalized}` now gets the pure
  text — strictly better.
- **Uzbek translation**: `final_ru` is pure → translate prompt («output ONLY the
  translation») yields pure `final_uz`. Fixes the «Tasdiqlaysizmi?» leak.
- **Defensive strip is a no-op** once the prompt is fixed; it only catches model
  drift. Anchored to end-of-string so it never touches a legitimate mid-text «?».
- **No bottleneck**: same number of Telegram/Claude calls; only text composition.

### Verified (web + repo, June 2026)
- **`claude -p` loads the project `CLAUDE.md`.** Claude Code memory docs: CLAUDE.md
  is loaded at the start of every conversation (print mode is one conversation).
  Empirically proven: the current normalizer already obeys this CLAUDE.md (appends
  «Подтверждаешь?», uses the ДИФ/КОК glossary, asks clarifications) — so editing
  it changes behaviour. Caveat from the docs: CLAUDE.md is delivered as a user
  message with «no guarantee of strict compliance» → exactly why the code-side
  `strip_confirm_line` safety net stays. Optional hardening (not required): add
  `--append-system-prompt "Output ONLY the normalized text, never a confirmation
  line"` to `NormalizerProcessManager.start` (subclass-only, so QA is unaffected).
- **All `last_normalized_text` consumers live in `text_input_cli.py`** (lines
  66/75/97/227/261) — fully centralized, no external reader expects the confirm
  line. Truthiness checks (`bool(last_normalized)`, `if last_normalized`) hold for
  pure non-empty text.
- **Every track flow** (period / treatment / doctor / flight / archive …) routes
  through `start_cli_normalization` + `handle_confirm_callback`, so the single fix
  covers all of them.
- **Card renderers** read the saved `full_ru` via `format_full_text_block`
  (HTML-escape) — now clean text; that is the fix, not a break.
- `potential-normalizer/` is its own directory with its own `.git`, containing
  only `CLAUDE.md` + 4 rule files; editing it touches ONLY the normalizer. QA uses
  a separate `qa-assistant/` prompt. `FlowPrompts` has no `confirm_question` yet —
  no name collision.

### Cross-bug interaction (MUST coordinate in the plan)
Bug #2 §2 and Bug #3 §5 edit the **same** send in `text_input_cli.py`. Implement
the `send_llm_text` helper (Bug #2) first; the final combined state of that line is:
```python
    final_msg = await send_llm_text(bot, tid, display_text, reply_markup=reply_markup)
```
where `display_text = normalized + "\n\n" + FlowPrompts.confirm_question()` (non-
clarification) or `final_text` (clarification). Do NOT apply the two edits as
independent diffs — converge them.

### Tests (TDD)
- `tests/libs/flows/test_text_input_cli.py` — with a mocked normalizer returning
  «…текст\n\n**Подтверждаешь?**»: `last_normalized_text` stored == «…текст» (no
  confirm line); displayed message contains `FlowPrompts.confirm_question()`;
  clarification («❓…») stored verbatim, no confirm prompt appended.
- `strip_confirm_line` unit table: RU/UZ/merge variants stripped; mid-text «?»
  preserved; already-clean text unchanged.
- `tests/libs/templates/test_flows.py` — `confirm_question()` UZ branch via
  `_lang_var.set("uz")`.
- Manual: re-run `scripts/probe_full_text_format_v2.py` (memory) against the
  edited prompt to confirm outputs no longer carry the confirmation line.

### Spec-sync (final task)
`docs/potential/` — note that the stored normalized text is exactly what the
manager confirmed, with NO «Подтверждаешь?»/«Tasdiqlaysizmi?» suffix; that prompt
is a screen-only cue. Non-technical RU/UZ wording.

### Sources (ultrathink research)
- Claude Code thinking triggers / ultrathink budget — https://kentgigger.com/posts/claude-code-thinking-triggers
- Ultrathink deprecated / auto extended thinking — https://decodeclaude.com/ultrathink-deprecated/
- Model config (extended thinking, Sonnet) — https://code.claude.com/docs/en/model-config

---

## Bug #4 — normalized text not shown above the calendar in the «Другое» (and flight-reschedule) flow

### Symptom
In «💭 Другое» (Track C entry): the manager types a reason → it is normalized →
confirm → the calendar opens, but the normalized reason text is **gone** from the
calendar screen.

### How it should be (spec)
`docs/potential/llm-normalization.md:99`:
> **Calendar actions:** a date picker appears as a new message below. **The
> manager's text and Claude's response stay visible above.** Everything is cleaned
> up after the manager picks a date.

So the calendar screen must show: contact header → the normalized reason (expandable
block) → «выберите дату» → calendar.

### Root cause (two layers)
`build_flow_screen_text` (`render/flow_screen.py:48-116`) renders the normalized
text (`full_ru_override`) ONLY inside the `if track_context` + `if lines` path. It
has two early-returns that **drop the override**: `if not track_context: return
header` and `if not lines: return header`.

1. **`other_text_flow.py` passes no `track_context`** → first early-return drops the
   text. (`track_d/flight_reschedule_flow.py` has the same omission.)
2. **«Другое» creates a track from scratch** — it is the only compound flow whose
   track is EMPTY at confirm (stage 1 writes 0 events). `build_track_c_lines(EMPTY)`
   → `[]` → second early-return drops the text even WITH `track_context`.

### Audit — all 17 LLM+calendar compound flows (so the problem exists nowhere else)
Verified each `show_stage2_calendar` caller for `track_context` (call + builder):
- ✅ **15 correct**: period_cancel/reschedule, coke_stop, all track_b
  (analyses/treatment/1st-doctor/2nd-doctor/donor), dif_skip/reschedule, not_flown,
  other_reschedule, other_cancel.
- ❌ **2 broken** (`call_track_context=0`, `builder_track_context=0`):
  `track_c/other_text_flow.py`, `track_d/flight_reschedule_flow.py`.
- ~40 date-only pickers (no LLM text) — spec requires the text only for
  LLM+calendar actions; nothing to show, not affected.
Fix #3 below (standalone fallback) additionally bulletproofs ALL flows against this
class recurring.

### Before → After

#### 1. `render/flow_screen.py` `build_flow_screen_text` — standalone-override fallback
THREE exact edits inside `build_flow_screen_text` (lines 48-116). The big
`track_context == …` lines-building block (lines 62-101) is UNCHANGED — leave it.

Edit 1 — insert the nested helper right after `header` is built. Before (lines 58-60):
```python
    header = build_subcard_header(card, program_type=program_type)
    if not track_context:
        return header
```
After:
```python
    header = build_subcard_header(card, program_type=program_type)

    def _with_override() -> str | None:
        if not (full_ru_override or full_uz_override):
            return None
        accordion = format_full_text_block(
            full_ru=full_ru_override, full_uz=full_uz_override
        )
        return f"{header}\n\n{accordion}" if accordion else None

    if not track_context:
        return _with_override() or header
```
Edit 2 — the second early-return. Before (lines 103-104):
```python
    if not lines:
        return header
```
After:
```python
    if not lines:
        return _with_override() or header
```
(`format_full_text_block` is already imported at line 23-25; the `parts`/`track_block`
tail at lines 106-116 is unchanged.)

#### 2. `track_c/other_text_flow.py` — pass `track_context="other"` (2 spots)
Spot A — config, before (line 119-125):
```python
    config = TextInputLLMConfig(
        states=OtherFlowSG,
        entry_filter=_NeverEntry(),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(),
    )
```
After (only the last arg changes):
```python
        screen_builder=make_flow_screen_builder(track_context="other"),
```
Spot B — `stage1_confirm`, before (line 167-177):
```python
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
        )
```
After (add ONE line — `track_context="other",`):
```python
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="other",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
        )
```

#### 3. `track_d/flight_reschedule_flow.py` — pass `track_context="flight"` (2 spots)
Spot A — config, before (line 55-61):
```python
    config = TextInputLLMConfig(
        states=FlightRescheduleSG,
        entry_filter=TrackDSub.filter(F.action == TrackDSubAction.FLY_RESC),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(),
    )
```
After (only the last arg changes):
```python
        screen_builder=make_flow_screen_builder(track_context="flight"),
```
Spot B — `stage1_confirm`, before (line 102-112):
```python
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
        )
```
After (add ONE line — `track_context="flight",`):
```python
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="flight",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
        )
```
(Flight is active here → its track line exists → `track_context` alone suffices;
the §1 fallback is belt-and-braces.)

### Compatibility / edge / bottleneck (verified)
- **No data change**: `stage2_calendar_step` saves `full_ru`/`full_uz` from FSM
  (set in `stage1_confirm`), independent of the screen — the event was already
  correct; this is a display-only fix.
- **All 24 `build_flow_screen_text` callers safe**: the fallback fires only when an
  override is non-empty AND no line is produced. Callers with no override
  (`enter_other_flow:97`, `program_choice`, `make_flow_screen_builder._builder`)
  pass `full_ru_override=""` → unchanged. Callers with track_context + active lines
  → normal path, unchanged.
- **Month navigation** on the calendar edits only the keyboard
  (`calendar.process_selection`), so the text set by `show_stage2_calendar` persists;
  cleanup on date-pick via `repost_main_card_fresh`.
- **HTML-safe**: text rendered via `format_full_text_block` (escapes at the
  embedding boundary); calendar message already `parse_mode="HTML"`. No overlap
  with Bug #2 (this path escapes, never sends raw LLM text).
- **Bottleneck**: zero new API/DB calls — pure string composition.
- **Edge — second «Другое»** (a previous one is CLOSED → a line exists):
  `track_context="other"` attaches the new text to the closed line's accordion —
  text is visible (minor cosmetic on the transient calendar screen; acceptable).

### Tests (TDD)
- `tests/.../render/test_flow_screen.py` — `build_flow_screen_text`:
  override + `track_context=None` → header + accordion; override + track_context but
  EMPTY track (`lines == []`) → header + accordion; no override → header only
  (both early-return paths); override + active line → attaches to the line (unchanged).
- `tests/.../track_c/test_other_text_flow.py` — after `stage1_confirm`, the
  calendar message text contains the normalized reason (full_ru) accordion.
- `tests/.../track_d/test_flight_reschedule_flow.py` — same assertion.
- Drift-lock idea: a source-grep test asserting every `show_stage2_calendar(...)`
  call that passes `full_ru_override=` also passes `track_context=` (prevents a
  future flow from re-introducing the omission).

### Spec-sync (final task)
`docs/potential/` — confirm the «Другое» (and flight-reschedule) calendar screen
shows the entered/normalized reason above the date picker, per
`llm-normalization.md:99`. RU/UZ, non-technical.
