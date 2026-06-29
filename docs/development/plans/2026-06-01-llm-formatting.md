# LLM/Assistant Rich-Text Formatting — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `**bold**` / `*italic*` / `` `code` `` that the LLM emits must RENDER (bold, italic, «синеватый» chip) on every LLM-output surface — normalizer review message, QA «Помощник» answer, and card accordions — instead of showing literal `*` / `` ` `` characters.

**Architecture:** One pure helper `md_to_telegram_html(text)` — `html.escape()` FIRST, then a single hand-rolled regex emits ONLY our own `<b>`/`<i>`/`<code>` tags, so the output is always valid Telegram HTML and can never `400`. Wired at exactly two render boundaries: `send_llm_text` (normalizer + QA) and `format_full_text_block` (all 15 card accordions). `send_llm_text` additionally **splits** an over-4096 answer into several messages (owner decision 2026-06-01: deliver the FULL answer, never truncate, never overflow) and returns `list[Message]`.

**Tech Stack:** Python 3.13, aiogram 3.27 (global `parse_mode=HTML`), `re` + `html` stdlib (no new dependency — §9 locked), pytest-asyncio + Hypothesis.

---

## Read before executing — skill audit trail (MANDATORY)

**Skills READ in main context during planning (why):**
- `python-testing-strategies` — phase adds a pure-unit test table + handler-integration tests; AAA, AsyncMock/MagicMock at the `bot.send_message` boundary, one-concept-per-test.
- `error-handling-patterns` — send path keeps a NARROW `except TelegramBadRequest` + substring match; the "no silent failure" rule drives full-delivery-via-split (not truncate); log-OR-raise (`logger.info` only on the fallback path).
- `telegram-features` — 4096-char hard limit; `MESSAGE_TOO_LONG` vs `can't parse entities` matrix (the former is NOT a parse error → must be prevented by splitting, not caught); `send_message_draft` drafts stay `parse_mode=None` (do NOT convert); global `parse_mode=HTML`.
- `python-idioms` — guard clauses, f-strings, `enumerate`, comprehensions, walrus in regex `if (m := ...)`; no `range(len)`.
- `test-quality` — the existing Hypothesis round-trip property in `test_full_text_block.py` BREAKS once `*`/`` ` `` convert; replace it with a stronger invariant (output contains no raw `<`/`>` except our own tags); assert tag OUTPUT, not just substring presence (mutation-resistant).

**Skills SKIPPED (proof):**
- `python-design-patterns` — no class hierarchy / abstraction; one pure function + two private helpers.
- `python-performance` — pure string transform on ≤few-KB payloads; the only loop (binary-search hard-split) is O(log n) and on a rarely-hit path.
- `postgres-patterns` — File Map has no SQL / migration / repository.
- `python-layered-architecture` — no layer boundary change; the helper lives in the existing `libs/telegram/` home.
- `async-python-patterns` — no new task/concurrency; reuses the existing `fire_and_forget_stream` supervision.
- `fastapi-patterns` — no API route touched.
- `docker-patterns`, `docker-networking-images` — no Docker/compose change.
- `redis-patterns` — no Redis data-structure change; reuses `qa_session.add_msg_id` / FSM `cli_msg_ids` as-is.
- `structured-logging` — no NEW event names. Governing rule applied from `.claude/rules/logging.md §2` (logs are full): removing the pre-log truncation in QA means the existing `qa_answer_sent` event now carries the FULL answer.
- `mock-telegram-server` / Mock parity — no new `bot.<method>` call and no new update type; `send_message` is already served and `tests/mock_server/validators.py` already enforces ≤4096 per message (which splitting satisfies). No `/mock-sync` needed.

**Also read before coding:** `docs/plans/2026-06-01-llm-formatting-design.md` (authoritative; §9 locked), `.claude/rules/error-handling.md` §3 (no silent failure), `.claude/rules/logging.md` §2/§4.

---

## File Structure

**New:**
- `libs/telegram/markdown_html.py` — `md_to_telegram_html(text) -> str`. Pure converter. Single responsibility: escape + emit our tag subset.
- `tests/libs/telegram/test_markdown_html.py` — converter table + invariant property.

**Modified:**
- `libs/telegram/llm_message.py` — `send_llm_text` now converts + splits, returns `list[Message]`; add `_split_source_for_telegram` + `_hard_split_line` + `_send_one` privates + `_TELEGRAM_MAX_LEN`.
- `tests/libs/telegram/test_llm_message.py` — updated for list return + conversion + split.
- `qa/features/qa_assistant/handlers/handler.py` — remove truncation block + `_MAX_MESSAGE_LEN`; consume the list; log full answer.
- `tests/qa/features/qa_assistant/handlers/test_handler.py` — `test_truncates_long_answer` → `test_splits_long_answer`.
- `libs/flows/text_input_cli.py` — remove truncation block + `_MAX_MESSAGE_LEN`; consume the list (`cli_msg_ids.extend(...)`).
- `tests/libs/flows/test_text_input_cli.py` — `test_overlong_display_truncated_but_stored_full` → `test_overlong_display_split_not_truncated`.
- `potential/features/potential_pipeline/render/full_text_block.py` — `md_to_telegram_html(picked)` instead of `_html.escape(picked)`.
- `tests/potential/features/potential_pipeline/render/test_full_text_block.py` — add conversion cases; replace the broken round-trip property.
- `libs/templates/claude_streaming.py` — remove now-dead `truncated_suffix`.
- `tests/qa/features/qa_assistant/test_templates.py` — remove the two `truncated_suffix` tests.

**Spec-sync (final task):**
- `docs/potential/llm-normalization.md`, `docs/potential/main-card.md`, new `docs/qa/assistant.md`.

**Untouched (by design):**
- `libs/services/claude_streaming.py` — streaming drafts stay `parse_mode=None`, plain (design §4.2). Do NOT convert.
- LLM prompts (`docs/potential/potential-normalizer-formatting.md`, `docs/potential/qa-claude.md`) — already instruct Markdown.

---

## Task 1: The converter `md_to_telegram_html`

**Files:**
- Create: `libs/telegram/markdown_html.py`
- Test: `tests/libs/telegram/test_markdown_html.py`

- [ ] **Step 1: Write the failing test table**

```python
# tests/libs/telegram/test_markdown_html.py
"""md_to_telegram_html — escape-first Markdown→Telegram-HTML for the locked
subset (**bold**, *italic*, `code`). The only tags in the output are the ones
we emit, so the result is always valid Telegram HTML (cannot 400)."""

from __future__ import annotations

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.i18n import _lang_var
from libs.telegram.markdown_html import md_to_telegram_html


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # bold / italic / code
        ("**жирный**", "<b>жирный</b>"),
        ("*курсив*", "<i>курсив</i>"),
        ("`код`", "<code>код</code>"),
        # all three combined in one string
        ("**b** and *i* and `c`", "<b>b</b> and <i>i</i> and <code>c</code>"),
        # ordering: ** wins over single *
        ("**x**", "<b>x</b>"),
        # code span keeps inner * literal (code processed first)
        ("`a*b`", "<code>a*b</code>"),
        ("`a**b`", "<code>a**b</code>"),
        # unbalanced markers stay literal
        ("вес *5 кг", "вес *5 кг"),
        ("цена **5", "цена **5"),
        ("один ` бэктик", "один ` бэктик"),
        # escape-then-convert: a model "<" survives as &lt;, no raw tags injected
        ("вес <5 кг", "вес &lt;5 кг"),
        ("a < b & c > d", "a &lt; b &amp; c &gt; d"),
        # escaped metachar AND emphasis together
        ("**<5 кг**", "<b>&lt;5 кг</b>"),
        # empty + already-plain
        ("", ""),
        ("просто текст", "просто текст"),
        # markers do NOT cross a newline
        ("*line1\nline2*", "*line1\nline2*"),
        # multiline with per-line emphasis
        ("**a**\n**b**", "<b>a</b>\n<b>b</b>"),
    ],
)
def test_converts_subset(raw: str, expected: str) -> None:
    assert md_to_telegram_html(raw) == expected


def test_is_deterministic() -> None:
    text = "**b** *i* `c` <x>"
    assert md_to_telegram_html(text) == md_to_telegram_html(text)


def test_uz_branch_same_converter() -> None:
    # The converter is language-agnostic; assert it runs under the uz ContextVar.
    _lang_var.set("uz")
    assert md_to_telegram_html("**qalin**") == "<b>qalin</b>"


# The real safety property: no raw angle bracket survives except inside the
# six tags WE emit. Replaces the old html.unescape round-trip (which assumed
# escape-only and breaks now that * / ` convert).
_OUR_TAGS = re.compile(r"</?(?:b|i|code)>")


@given(text=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=400))
@settings(max_examples=200, deadline=None)
def test_output_has_no_stray_angle_brackets(text: str) -> None:
    out = md_to_telegram_html(text)
    stripped = _OUR_TAGS.sub("", out)
    assert "<" not in stripped
    assert ">" not in stripped
```

- [ ] **Step 2: Run it to verify failure**

Run: `pytest tests/libs/telegram/test_markdown_html.py -q`
Expected: FAIL — `ModuleNotFoundError: libs.telegram.markdown_html`.

- [ ] **Step 3: Implement the converter**

```python
# libs/telegram/markdown_html.py
"""Convert a locked Markdown subset to Telegram HTML, safely.

The bot's global parse_mode is HTML (libs/providers/infra.py). The LLM is
instructed to emit Markdown (**bold**, *italic*, `code`). This converter
escapes the text FIRST, then emits ONLY <b>/<i>/<code> tags — so the only
angle brackets in the result are the ones we generate, and the output is
always valid Telegram HTML that cannot raise "can't parse entities".

Locked subset (design §9): **bold**, *italic*, `code`. No _underscore_,
~~strike~~, or links — they add mangling risk on medical text.
"""

from __future__ import annotations

import html as _html
import re

# One pass, alternation order = priority: code first (so * inside `code`
# stays literal), then bold (so ** is not eaten by single-* italic), then
# italic. Each content group forbids its own marker and a newline, so a lone
# marker stays literal and emphasis never crosses a line break.
_TOKEN = re.compile(
    r"`([^`\n]+?)`"  # 1: code
    r"|\*\*([^*\n]+?)\*\*"  # 2: bold
    r"|\*([^*\n]+?)\*"  # 3: italic
)


def _replace(match: re.Match[str]) -> str:
    if (code := match.group(1)) is not None:
        return f"<code>{code}</code>"
    if (bold := match.group(2)) is not None:
        return f"<b>{bold}</b>"
    return f"<i>{match.group(3)}</i>"


def md_to_telegram_html(text: str) -> str:
    """Escape `text`, then convert the **bold** / *italic* / `code` subset to
    Telegram HTML. The only tags in the result are the ones we emit."""
    return _TOKEN.sub(_replace, _html.escape(text))
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/libs/telegram/test_markdown_html.py -q`
Expected: PASS (all parametrized + property cases).

Note on `html.escape`: default `quote=True` also turns `"`→`&quot;` / `'`→`&#x27;`. That matches the existing `full_text_block` behaviour (its test asserts `&quot;`) — keep the default.

- [ ] **Step 5: Commit**

```bash
git add libs/telegram/markdown_html.py tests/libs/telegram/test_markdown_html.py
git commit -m "feat(libs): md_to_telegram_html — escape-first Markdown→Telegram-HTML converter"
```

---

## Task 2: `send_llm_text` — convert + split to ≤4096, return `list[Message]`, and update both callers

This is the cohesive send-path change. It changes the return type, so BOTH callers and their tests are updated in the same task to keep the suite green at the task boundary.

**Files:**
- Modify: `libs/telegram/llm_message.py`
- Modify: `tests/libs/telegram/test_llm_message.py`
- Modify: `qa/features/qa_assistant/handlers/handler.py:24,38-62`
- Modify: `tests/qa/features/qa_assistant/handlers/test_handler.py:77-104`
- Modify: `libs/flows/text_input_cli.py:37,234-239`
- Modify: `tests/libs/flows/test_text_input_cli.py:242-251`
- Modify: `libs/templates/claude_streaming.py:60-65`
- Modify: `tests/qa/features/qa_assistant/test_templates.py:63-72`

- [ ] **Step 1: Rewrite `test_llm_message.py` for the new contract (failing)**

```python
# tests/libs/telegram/test_llm_message.py
"""send_llm_text — converts Markdown→HTML, splits >4096 into several messages
(full answer, never truncated, never overflows), graceful plain-text fallback."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest

from libs.telegram.llm_message import send_llm_text


def _bad_request(message: str) -> TelegramBadRequest:
    return TelegramBadRequest(method=MagicMock(), message=message)


def _bot_returning_new_message() -> AsyncMock:
    bot = AsyncMock()
    bot.send_message.side_effect = lambda **kw: MagicMock()
    return bot


async def test_short_text_sends_one_html_message() -> None:
    bot = _bot_returning_new_message()

    result = await send_llm_text(bot, 42, "plain note")

    assert len(result) == 1
    bot.send_message.assert_awaited_once()
    assert bot.send_message.await_args.kwargs["parse_mode"] == ParseMode.HTML


async def test_markdown_is_converted_to_html() -> None:
    bot = _bot_returning_new_message()

    await send_llm_text(bot, 42, "**жирный** и `кнопка`")

    sent = bot.send_message.await_args.kwargs["text"]
    assert sent == "<b>жирный</b> и <code>кнопка</code>"


async def test_long_text_split_into_several_messages_each_within_limit() -> None:
    bot = _bot_returning_new_message()
    long_text = "\n".join("строка " * 80 for _ in range(40))  # well over 4096

    result = await send_llm_text(bot, 42, long_text)

    assert len(result) >= 2
    for call in bot.send_message.await_args_list:
        assert len(call.kwargs["text"]) <= 4096


async def test_reply_markup_only_on_last_message() -> None:
    bot = _bot_returning_new_message()
    long_text = "\n".join("строка " * 80 for _ in range(40))
    kb = MagicMock()

    await send_llm_text(bot, 42, long_text, reply_markup=kb)

    calls = bot.send_message.await_args_list
    assert calls[-1].kwargs["reply_markup"] is kb
    for call in calls[:-1]:
        assert call.kwargs["reply_markup"] is None


async def test_parse_error_falls_back_to_plain_chunk() -> None:
    bot = AsyncMock()
    sent = MagicMock()
    bot.send_message.side_effect = [_bad_request("can't parse entities"), sent]

    result = await send_llm_text(bot, 42, "a < b")

    assert result == [sent]
    assert bot.send_message.await_count == 2
    assert bot.send_message.await_args_list[1].kwargs["parse_mode"] is None


async def test_non_parse_bad_request_reraised() -> None:
    bot = AsyncMock()
    bot.send_message.side_effect = _bad_request("chat not found")

    with pytest.raises(TelegramBadRequest):
        await send_llm_text(bot, 42, "hi")
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/libs/telegram/test_llm_message.py -q`
Expected: FAIL — `send_llm_text` returns a `Message`, not a list; no conversion/splitting yet.

- [ ] **Step 3: Implement convert + split in `llm_message.py`**

```python
# libs/telegram/llm_message.py
"""Send free-form LLM/assistant text under the global HTML parse_mode.

The model emits Markdown; md_to_telegram_html turns it into valid Telegram
HTML (escape-first, only our tags). An over-4096 answer is split on line
boundaries into several messages so the FULL answer is delivered, never
truncated and never overflowing the 4096 limit. The plain-text fallback
(parse error) is defence-in-depth — now rarely reachable.
"""

from __future__ import annotations

import structlog
from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, Message

from libs.telegram.markdown_html import md_to_telegram_html

logger = structlog.get_logger(__name__)

# Telegram hard limit on a single message body (chars after entity parsing).
_TELEGRAM_MAX_LEN: int = 4096


def _hard_split_line(line: str) -> list[str]:
    """Split a single line whose HTML conversion exceeds the limit into
    char-prefix pieces that each fit. Last-resort path (a >4096-char line with
    no newline). Binary-search the largest fitting prefix per piece."""
    pieces: list[str] = []
    remaining = line
    while remaining:
        lo, hi, best = 1, len(remaining), 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if len(md_to_telegram_html(remaining[:mid])) <= _TELEGRAM_MAX_LEN:
                best, lo = mid, mid + 1
            else:
                hi = mid - 1
        pieces.append(remaining[:best])
        remaining = remaining[best:]
    return pieces


def _split_source_for_telegram(text: str) -> list[str]:
    """Split raw Markdown into chunks whose HTML conversion each fits 4096.

    Splits on newline boundaries only — emphasis spans never cross a newline
    (the converter forbids it), so a chunk boundary never breaks a tag. A
    single over-long line is hard-split by characters.
    """
    if len(md_to_telegram_html(text)) <= _TELEGRAM_MAX_LEN:
        return [text]

    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        candidate = f"{current}\n{line}" if current else line
        if len(md_to_telegram_html(candidate)) <= _TELEGRAM_MAX_LEN:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        if len(md_to_telegram_html(line)) <= _TELEGRAM_MAX_LEN:
            current = line
        else:
            chunks.extend(_hard_split_line(line))
    if current:
        chunks.append(current)
    return chunks


async def _send_one(
    bot: Bot,
    chat_id: int,
    chunk: str,
    reply_markup: InlineKeyboardMarkup | None,
) -> Message:
    html_body = md_to_telegram_html(chunk)
    try:
        return await bot.send_message(
            chat_id=chat_id,
            text=html_body,
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as e:
        if "can't parse entities" not in str(e):
            # "too long" cannot happen (chunks are ≤4096); "chat not found"
            # and the rest must propagate.
            raise
        logger.info("llm_html_parse_fallback", chat_id=chat_id, error=str(e))
        return await bot.send_message(
            chat_id=chat_id,
            text=chunk,  # raw markdown, readable; override the global HTML default
            parse_mode=None,
            reply_markup=reply_markup,
        )


async def send_llm_text(
    bot: Bot,
    chat_id: int,
    text: str,
    *,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> list[Message]:
    """Send `text` (LLM Markdown) as one or more HTML messages. Returns every
    sent Message in order. `reply_markup` is attached to the LAST message only."""
    chunks = _split_source_for_telegram(text)
    last_index = len(chunks) - 1
    return [
        await _send_one(
            bot,
            chat_id,
            chunk,
            reply_markup if index == last_index else None,
        )
        for index, chunk in enumerate(chunks)
    ]
```

- [ ] **Step 4: Run the converter+send tests**

Run: `pytest tests/libs/telegram/test_llm_message.py -q`
Expected: PASS.

- [ ] **Step 5: Update the QA handler to consume the list + drop truncation**

In `qa/features/qa_assistant/handlers/handler.py`:
- Delete the constant `_MAX_MESSAGE_LEN: int = 4096` (line 24).
- Replace the body from the truncation block through the send/track lines (current lines 50-62) with:

```python
    current = await state.get_state()
    if current != QASg.waiting_response.state:
        return

    final_msgs = await send_llm_text(bot, telegram_id, final_text)

    for msg in final_msgs:
        await qa_session.add_msg_id(telegram_id, msg.message_id)
    await state.set_state(QASg.waiting_question)
    logger.info("qa_answer_sent", tid=telegram_id, question=question, answer=final_text)
```

(`ClaudeStreamingTemplates` import stays — still used by `classify_error`.)

- [ ] **Step 6: Update the QA handler test (`test_truncates_long_answer` → split)**

In `tests/qa/features/qa_assistant/handlers/test_handler.py`, replace `test_truncates_long_answer` (lines 77-104) with:

```python
async def test_splits_long_answer_no_truncation() -> None:
    long_text = "\n".join("предложение " * 60 for _ in range(50))  # > 4096

    async def fake_send(tid: int, question: str):
        yield StreamEvent(kind="text", text=long_text)
        yield StreamEvent(kind="end", text=long_text)

    pm = AsyncMock()
    pm.send = fake_send
    qa_session = AsyncMock()
    bot = AsyncMock()
    bot.send_message.side_effect = lambda **kw: MagicMock(message_id=1)
    state = _make_state()

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
        state=state,
    )

    assert bot.send_message.await_count >= 2
    for call in bot.send_message.await_args_list:
        assert len(call.kwargs["text"]) <= 4096
        assert "⚠️" not in call.kwargs["text"]  # no "answer truncated" suffix
    assert qa_session.add_msg_id.await_count == bot.send_message.await_count
```

Update the import line at the top if needed — `AsyncIterator` is already imported; `StreamEvent`, `AsyncMock`, `MagicMock` already imported.

- [ ] **Step 7: Update the normalizer caller to consume the list + drop the cap**

In `libs/flows/text_input_cli.py`:
- Delete the constant `_MAX_MESSAGE_LEN: int = 4096` (line 37, with its comment).
- Delete the truncation block (current lines 234-236, the `if len(display_text) > _MAX_MESSAGE_LEN:` block) including the comment above it (lines 230-233).
- Replace the send + track (current lines 238-239) with:

```python
    final_msgs = await send_llm_text(bot, tid, display_text, reply_markup=reply_markup)
    cli_msg_ids.extend(msg.message_id for msg in final_msgs)
```

(`ClaudeStreamingTemplates` import stays — still used by the error banner at ~line 190.)

- [ ] **Step 8: Update the normalizer overlong test (truncate → split)**

In `tests/libs/flows/test_text_input_cli.py`, replace `test_overlong_display_truncated_but_stored_full` (lines 242-251) with:

```python
    async def test_overlong_display_split_not_truncated(self) -> None:
        # A >4096-char normalization is delivered IN FULL across several
        # messages (no truncation, no overflow); the stored text stays full.
        long_note = "\n".join("А" * 200 for _ in range(40))  # > 4096
        state, bot = await self._run(long_note)

        stored = state.update_data.await_args.kwargs["last_normalized_text"]
        assert stored == long_note  # stored data is not truncated
        assert bot.send_message.await_count >= 2
        for call in bot.send_message.await_args_list:
            assert len(call.kwargs["text"]) <= 4096
```

Note: `self._run` sets `bot.send_message.return_value = sent` (one MagicMock reused for every call). With ≥2 chunks every call returns the same mock — fine for these assertions; `cli_msg_ids.extend` just records `777` twice. The other tests in this class (`test_confirm_suffix_not_stored_but_shown`, `test_clarification_stored_verbatim_no_confirm`, `test_review_message_delivered_when_text_has_html_chars`) use short inputs → one chunk → `bot.send_message.await_args` still resolves; they pass unchanged.

- [ ] **Step 9: Remove the now-dead `truncated_suffix` template + its tests**

In `libs/templates/claude_streaming.py`, delete the `truncated_suffix` staticmethod (lines 60-65).
In `tests/qa/features/qa_assistant/test_templates.py`, delete `test_truncated_suffix_ru` and `test_truncated_suffix_uz` (lines 63-72).

Verify no other reference remains:

Run: `grep -rn "truncated_suffix" libs/ potential/ qa/ tests/`
Expected: no output.

- [ ] **Step 10: Run the full default suite**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q`
Expected: PASS. If a potential card/render test feeds a literal `*` or `` ` `` into an accordion and asserts the old literal output, update it to the converted form (expected, not a regression) — but Task 5 owns `full_text_block`; such failures should not appear until Task 5. Investigate any failure here before proceeding.

- [ ] **Step 11: Commit**

```bash
git add libs/telegram/llm_message.py tests/libs/telegram/test_llm_message.py \
  qa/features/qa_assistant/handlers/handler.py \
  tests/qa/features/qa_assistant/handlers/test_handler.py \
  libs/flows/text_input_cli.py tests/libs/flows/test_text_input_cli.py \
  libs/templates/claude_streaming.py tests/qa/features/qa_assistant/test_templates.py
git commit -m "feat(libs): send_llm_text converts Markdown + splits long answers (full, no truncation)"
```

---

## Task 3: Card accordions render formatting (`format_full_text_block`)

**Files:**
- Modify: `potential/features/potential_pipeline/render/full_text_block.py`
- Modify: `tests/potential/features/potential_pipeline/render/test_full_text_block.py`

- [ ] **Step 1: Add failing conversion tests + replace the broken property**

In `tests/potential/features/potential_pipeline/render/test_full_text_block.py`:

Add these tests:

```python
def test_converts_markdown_bold_inside_blockquote() -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru="**жирный** текст", full_uz="")
    assert out == "<blockquote expandable><b>жирный</b> текст</blockquote>"


def test_converts_code_chip_inside_blockquote() -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru="нажми `[🟢 Улетела]`", full_uz="")
    assert out == "<blockquote expandable>нажми <code>[🟢 Улетела]</code></blockquote>"


def test_model_angle_bracket_escaped_inside_blockquote() -> None:
    _lang_var.set("ru")
    out = format_full_text_block(full_ru="вес <5 кг", full_uz="")
    assert out == "<blockquote expandable>вес &lt;5 кг</blockquote>"
```

Replace the Hypothesis property `test_hypothesis_format_full_text_block_never_crashes_and_round_trips` (it assumed escape-only and breaks now that `*`/`` ` `` convert) with the valid-HTML invariant:

```python
import re

_OUR_TAGS = re.compile(r"</?(?:b|i|code)>")


@given(
    text=st.text(
        alphabet=st.characters(blacklist_categories=["Cs"]),
        min_size=0,
        max_size=500,
    ),
)
@settings(max_examples=100, deadline=None)
def test_hypothesis_blockquote_body_has_no_stray_angle_brackets(text: str) -> None:
    """Property: inside the blockquote the only angle brackets are our own
    <b>/<i>/<code> tags — a model '<' can never inject or break the parser."""
    _lang_var.set("ru")
    out = format_full_text_block(full_ru=text, full_uz="")
    if not text:
        assert out == ""
        return
    body = out.removeprefix("<blockquote expandable>").removesuffix("</blockquote>")
    stripped = _OUR_TAGS.sub("", body)
    assert "<" not in stripped
    assert ">" not in stripped
```

Remove the now-unused `import html as _html` if nothing else in the file uses it (the parametrized `test_escapes_html_metachars` only references string literals, not `_html`).

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/potential/features/potential_pipeline/render/test_full_text_block.py -q`
Expected: FAIL — bold/code not converted; new property may also fail on `*`/`` ` `` inputs.

- [ ] **Step 3: Convert instead of escape in `full_text_block.py`**

```python
# potential/features/potential_pipeline/render/full_text_block.py
"""format_full_text_block — emit <blockquote expandable> for the full LLM text.

Phase S13 §3.2 — every track-line with `full_*` text emits a Telegram
expandable accordion. The body is run through md_to_telegram_html: it escapes
the LLM-derived value (S12 review C1 — injection / parser-break safety) AND
renders the Markdown subset (**bold**, *italic*, `code`) the model emits.
"""

from __future__ import annotations

from libs.i18n import _lang_var
from libs.telegram.markdown_html import md_to_telegram_html


def format_full_text_block(*, full_ru: str, full_uz: str) -> str:
    """Return `<blockquote expandable>{converted}</blockquote>` or `""`.

    Picks `full_ru` / `full_uz` by `_lang_var.get()` with cross-lang fallback.
    The body is escaped + Markdown-converted, so it is always valid HTML.
    """
    lang = _lang_var.get()
    picked = full_uz if lang == "uz" else full_ru
    if not picked:
        picked = full_ru if lang == "uz" else full_uz
    if not picked:
        return ""
    return f"<blockquote expandable>{md_to_telegram_html(picked)}</blockquote>"
```

- [ ] **Step 4: Run the file's tests**

Run: `pytest tests/potential/features/potential_pipeline/render/test_full_text_block.py -q`
Expected: PASS. The existing `test_escapes_html_metachars` cases (`<script>`, `a & b`, `"quoted"`, `a > b < c`) still hold — they contain no `*`/`` ` ``, so the converter only escapes them, identically to before.

- [ ] **Step 5: Run the potential render + card suite (catch literal-markup assertions)**

Run: `pytest tests/potential/ -q`
Expected: PASS. If any card/sub-card/flow-screen test fed a literal `*`/`` ` `` into an accordion and asserted the old literal output, update the expected value to the converted `<b>`/`<i>`/`<code>` form (expected churn — the design predicted this). Do not weaken an assertion to hide a real diff.

- [ ] **Step 6: Commit**

```bash
git add potential/features/potential_pipeline/render/full_text_block.py \
  tests/potential/features/potential_pipeline/render/test_full_text_block.py
git commit -m "feat(potential): render bold/italic/code inside card accordions"
```

---

## Task 4: Full-suite verification + draft-stays-plain guard

**Files:** none (verification only).

- [ ] **Step 1: Confirm streaming drafts are untouched**

Run: `grep -n "parse_mode" libs/services/claude_streaming.py`
Expected: every `send_message_draft` call still passes `parse_mode=None`. No conversion was added here (design §4.2). If anything changed, revert it.

- [ ] **Step 2: Run the full default suite**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q`
Expected: PASS.

- [ ] **Step 3: Run the whole suite (scenarios / e2e included)**

Run: `pytest tests/ -q`
Expected: PASS. Investigate and fix any e2e/scenario that asserted truncation or literal markup (expected churn). No silent skips.

- [ ] **Step 4: Commit (only if step 3 required fixes)**

```bash
git add -A
git commit -m "test: align scenario/e2e expectations with formatting + split delivery"
```

---

## Task 5 (FINAL): Spec-sync — business docs reflect the new behaviour

Per CLAUDE.md SPEC SYNC: non-technical, manager-facing, bilingual where strings are user-facing. No code/variable/DB terms.

**Files:**
- Modify: `docs/potential/llm-normalization.md` (§2.3)
- Modify: `docs/potential/main-card.md` (§13 sub-card blockquotes / "Expandable text")
- Create: `docs/qa/assistant.md`

- [ ] **Step 1: `llm-normalization.md` §2.3 — formatting + full delivery**

After the existing Rules list in §2.3 (around line 60), add two bullets:

```markdown
- **Formatting shows.** When the bot marks something important, it appears as **bold** or *italic* text — the manager no longer sees raw `*` or `` ` `` symbols.
- **Long notes are never cut.** A very long normalized note is delivered in full as several consecutive messages, each complete — the manager always sees the whole text, never a "…(trimmed)" ending.
```

- [ ] **Step 2: `main-card.md` — accordion formatting**

In the sub-card blockquotes section (§13, around line 399) or next to the "Expandable text (▶)" description (line 104), add:

```markdown
**Formatting inside the ▶ block:** bold, *italic*, and `button-name`/code styling now render as real styled text inside the expandable block — managers no longer see raw `*` or `` ` `` characters.
```

- [ ] **Step 3: Create `docs/qa/assistant.md` — the «Помощник» tab (manager-facing)**

```markdown
# Помощник (❓) — спутник по Потенциальным

> STRICT RULE: this is a non-technical description of the «Помощник» tab for a
> manager/owner. It describes WHAT the manager sees and does — no code.

## 1. Что это
The ❓ **Помощник** tab is an in-bot assistant that answers questions ONLY about
the Потенциальные feature (what a card means, what a button does, how a flow
works). It does not touch обзвон, the webapp, or deployment.

## 2. Как пользоваться
1. The manager opens the ❓ tab and types a question in plain language.
2. While the assistant is thinking, an animated "typing" status is shown
   (rotating phrases with dots) — this is temporary and plain.
3. The assistant replies with the answer.

## 3. Как выглядит ответ
- **Formatting shows.** Important terms appear in **bold** or *italic*, and a
  referenced button name appears as a highlighted chip (e.g. the «синеватый»
  `[🟢 Улетела]`) — the manager never sees raw `*` or `` ` `` symbols.
- **The full answer always arrives.** A long answer is delivered as several
  consecutive messages, each complete — nothing is cut off and the manager is
  never left without a reply.
- **Language follows the question** — RU question → RU answer, UZ question → UZ
  answer.

| | RU | UZ |
|---|---|---|
| Thinking status | rotating phrase + `.` `..` `...` | rotating phrase + `.` `..` `...` |
| Server busy | `⚠️ Сервер временно недоступен.` | `⚠️ Server vaqtincha ishlamayapti.` |
| No answer / didn't know | the assistant says it answers only about Потенциальные | `Men faqat Potensial haqida javob beraman.` |
```

- [ ] **Step 4: Commit**

```bash
git add docs/potential/llm-normalization.md docs/potential/main-card.md docs/qa/assistant.md
git commit -m "docs: spec-sync — formatting renders + full answer delivery (normalizer/Помощник/cards)"
```

---

## Self-Review (run after writing — done during planning)

**1. Spec coverage (design → task):**
- Converter (design §4.1, §9 subset, §6 edge cases) → Task 1. Edge cases 1-6/8 covered by the parametrized table; idempotence (§6.7) → `test_is_deterministic` + "stored text is always Markdown, never HTML" (never double-converted).
- Integration point `send_llm_text` (§4.2) → Task 2; covers normalizer review + QA answer.
- Integration point `format_full_text_block` (§4.2, 15 callers) → Task 3 (single chokepoint).
- Drafts NOT converted (§4.2) → Task 4 step 1 guard.
- Keep bug #2 fallback (§3) → Task 2 `_send_one` keeps the `can't parse entities` plain fallback.
- No prompt change (§ reading guide) → File Structure "Untouched".
- Owner extension (split, no truncation, full answer) → Task 2 splitting + dead-code removal of `truncated_suffix`.
- Tests (§8) → Tasks 1-3 test steps; QA `` `[🟢 Улетела]` `` case lives in Task 3 (`test_converts_code_chip_inside_blockquote`) and the converter table.
- Spec-sync (§10) → Task 5.

**2. Placeholder scan:** no TBD/"handle edge cases"/"similar to" — every code/test step shows full content.

**3. Type consistency:** `md_to_telegram_html(text: str) -> str` used identically in Tasks 1/2/3. `send_llm_text(...) -> list[Message]` consumed as a list in both callers (`for msg in final_msgs` / `cli_msg_ids.extend(msg.message_id for msg in final_msgs)`). `_TELEGRAM_MAX_LEN`/`_split_source_for_telegram`/`_hard_split_line`/`_send_one` defined and referenced only within `llm_message.py`.

**Known residual (documented, not a blocker):** a pathological `**a*b**` (a `*` inside a bold span) renders imperfectly but always as valid HTML (`<i>` balanced) — acceptable; the model is instructed not to nest emphasis.

---

## Post-work (separate clean session — do NOT run here)

Per `.claude/rules/development-plan.md`, after Execute and `/clear`, run STRICTLY: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (subagents only here) → `/commit`. Do NOT add an `llm-formatting` backlog row (governance: row additions to `development-plan.md` are forbidden; this phase was never in the backlog). Do NOT touch `development-plan.md` (it is entangled with a parallel session).
```
