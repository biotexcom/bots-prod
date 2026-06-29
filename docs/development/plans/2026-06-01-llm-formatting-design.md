# Design — LLM/assistant rich-text formatting (bold / italic / code) (2026-06-01)

Status: **ready for Plan** — §9 decisions locked by owner (2026-06-01). This is the
**Design** step. Next: `superpowers:writing-plans` →
`docs/plans/2026-06-01-llm-formatting.md` (TDD steps). No owner input is pending;
the plan can proceed straight from the locked decisions in §9.

## Reading guide for the Plan/Execute session (READ FIRST)
- Every fact here is grounded in the current code (file:line as of 2026-06-01).
  Before editing, open the named file and locate the symbol — lines may shift.
- This is a **cross-cutting display fix**, NOT a new feature surface. No DB, no
  migration, no new route, no FSM change. Pure render-boundary + one new helper.
- Do NOT change the LLM prompts to emit HTML. The prompts already (correctly)
  instruct Markdown; the bug is that nothing converts that Markdown for Telegram.

---

## 1. Symptom (owner, verbatim intent)
Normalizer and QA-Помощник replies do **not** show bold / italic, and the QA
assistant's button names no longer show their «синеватый» (bluish) styling.
«Когда явно указывали модели как показывать в HTML — было всё верно.»

So: rich emphasis the model is told to produce (`**bold**`, `*italic*`,
`` `code` ``) renders as **literal characters** (`**`, `` ` ``) instead of styled
text, on every LLM-output surface.

## 2. Root cause (verified in code)
The bot's global default is `parse_mode=HTML` (`libs/providers/infra.py:62`).
Telegram's HTML parser does **not** understand Markdown, so `**bold**` /
`` `code` `` are shown literally. The model is instructed to emit **Markdown**, but
nothing converts Markdown → Telegram-HTML before sending. Two distinct surfaces,
both broken, for the same reason:

| Surface | Send path | Today |
|---|---|---|
| Normalizer review message (pre-confirm) | `send_llm_text` (HTML, no escape) — `libs/flows/text_input_cli.py:238` | `**`/`` ` `` shown literally |
| QA-Помощник answer | `send_llm_text` (HTML) — `qa/features/qa_assistant/handlers/handler.py:58` | `**`/`*`/`` ` `` shown literally |
| Card accordion (`<blockquote expandable>`) | `format_full_text_block` — `…/render/full_text_block.py` (used by **15** render files) | `html.escape()`s everything → `**` literal; a model `<b>` would show as `&lt;b&gt;` |

Prompt evidence (these are CORRECT intent, keep them):
- `docs/potential/potential-normalizer-formatting.md` rule 4: «Use Markdown for
  emphasis: **bold**, *italic*. No HTML tags.»
- `docs/potential/qa-claude.md:14`: «Use Markdown freely: **bold**, *italic*,
  `` `code` ``» and `:25` «Reference buttons exactly: `[🟢 Улетела]` …» (button
  names in backticks → `` `code` `` → the «синеватый» chip).

Empirical confirmation (run in this session):
- `format_full_text_block(full_ru="**жирный**")` → `<blockquote expandable>**жирный**</blockquote>`
  (asterisks survive escape → literal in Telegram).
- `format_full_text_block(full_ru="<b>жирный</b>")` → `…&lt;b&gt;жирный&lt;/b&gt;…`
  (escaped → literal angle brackets). So even HTML from the model can't render here.

## 3. Why NOT «just let the model emit HTML» (rejected approach A)
Two hard failures, both already learned in the trainee-ui-bugfixes phase (bug #2):
1. Raw model HTML breaks Telegram's parser on a stray `<` (e.g. «вес <5 кг») or a
   malformed tag → `400 can't parse entities` → message never arrives. This is the
   exact failure `send_llm_text` (bug #2) was built to survive.
2. The card path **must** `html.escape()` LLM text inside `<blockquote>` (S12
   review finding C1 — injection / parser-break safety). Model HTML there renders
   as visible `&lt;b&gt;`.

Conclusion: never trust the model to emit HTML. The model emits **Markdown**; the
bot generates the HTML tags itself, so they are always well-formed and safe.

## 4. Chosen fix — a controlled Markdown→Telegram-HTML converter (approach B)
One shared, pure helper applied at every LLM-output render boundary. It runs in a
fixed order so the generated tags are the ONLY angle brackets in the result:

1. `html.escape(text)` — neutralise every `<`, `>`, `&` the model wrote (so model
   text can never inject or break the parser).
2. `**x**` → `<b>x</b>` (bold) — run BEFORE single-`*` so `**` is not eaten.
3. `*x*` → `<i>x</i>` (italic).
4. `` `x` `` → `<code>x</code>` (the «синеватый» button/code chip).

Because step 1 ran first, the only `<`/`>` in the output are the tags WE emit in
steps 2-4 → the result is **always valid Telegram HTML** → it cannot 400.

### 4.1 New helper (proposed)
`libs/telegram/markdown_html.py`:
```python
def md_to_telegram_html(text: str) -> str:
    """Escape free-form text, then convert a safe Markdown subset
    (**bold**, *italic*, `code`) to Telegram HTML. The only tags in the
    result are the ones we emit, so the output is always valid HTML."""
```
Decision on the regex subset, ordering, and edge cases is in §6/§9.

### 4.2 Integration points (exactly three)
- **`libs/telegram/llm_message.py::send_llm_text`** — convert `text` via
  `md_to_telegram_html` before the HTML send. Covers BOTH the normalizer review
  message and the QA answer in one place (both callers already route through it).
  Interaction with bug #2: once the text is converter-produced valid HTML, the
  `can't parse entities` 400 effectively cannot happen for these payloads, so the
  plain-text fallback becomes a rarely-hit safety net (keep it — defence in depth).
- **`…/render/full_text_block.py::format_full_text_block`** — replace the bare
  `html.escape(picked)` with `md_to_telegram_html(picked)` inside the
  `<blockquote expandable>…</blockquote>`. Covers ALL 15 card-accordion callers at
  once (single chokepoint — verified they all go through this function).
- **Live streaming drafts** (`libs/services/claude_streaming.py`, `parse_mode=None`)
  — **NOT converted.** They are transient «typing» frames; only the final message
  (sent via `send_llm_text`) carries formatting. Confirm in plan: drafts stay plain.

## 5. Storage / data model — unchanged
- The normalizer stores `last_normalized_text = normalized` (Markdown, with `**`).
  That stays the canonical stored form — safe (no angle brackets), and the card
  re-render converts it on display. No migration, no payload change.
- QA answers are not persisted (chat reply only) — only the send path matters.
- `FlowPrompts.confirm_question()` stays plain text («Подтверждаешь?») — no markup,
  unaffected by the converter.

## 6. Edge cases the plan MUST cover (and lock with tests)
1. **Unbalanced markers** — «вес *5 кг» (one `*`), «цена **5» (one `**`). The regex
   must require a closing marker (`\*\*(.+?)\*\*`), so a lone marker is left literal,
   not turned into a dangling tag.
2. **Ordering** — bold (`**`) before italic (`*`) so `**x**` doesn't become
   `<i>*x*</i>`.
3. **`code` spans containing `*`** — decide: does `` `a*b` `` keep the `*` literal
   inside `<code>`? Telegram does not nest emphasis inside `<code>`. Plan should
   convert code FIRST or mask code spans so their contents are not emphasis-parsed.
4. **Multiline / lists** — the normalizer emits numbered lists; ensure `*`/`**`
   spanning a newline (`.+?` without DOTALL) does NOT cross lines unintentionally.
5. **Escape-then-convert invariant** — a model literal `<` («<5 кг») must survive as
   `&lt;5 кг`; assert no raw `<` except our tags remain.
6. **Uzbek** — same converter applies to `full_uz`; assert UZ branch via
   `_lang_var.set("uz")`.
7. **Idempotence / double-render** — card re-renders run the converter on already
   stored Markdown each time; confirm converting twice is stable (the stored text is
   Markdown, never HTML, so re-conversion is well-defined).
8. **Underscores `_`** — Telegram Markdown also uses `_italic_`; the QA/normalizer
   prompts use `*`, so the subset is `*`/`**`/`` ` `` only. Decide whether to also
   support `_`/`__` (recommend NOT, to avoid mangling medical text / file-like
   tokens). Document the chosen subset.

## 7. Bottleneck / safety
- Pure string transform, no I/O, no new API/DB calls — runs on each render (cheap).
- Converter output is always valid HTML → removes a whole class of `400` sends
  (strictly safer than today, where bug #2 only papers over the failure by dropping
  to plain and losing all formatting).

## 8. Tests (TDD — write first)
- `tests/libs/telegram/test_markdown_html.py` — the converter table: bold, italic,
  code, all three combined, unbalanced markers left literal, `<`/`>`/`&` escaped,
  ordering (`**` before `*`), code span with inner `*`, multiline non-crossing,
  empty string, already-plain text unchanged, idempotence.
- `tests/libs/telegram/test_llm_message.py` — `send_llm_text` now converts:
  `**x**` in → `<b>x</b>` sent; a stray `<` in → escaped, single HTML send succeeds
  (no fallback needed); fallback still covered for a forced 400.
- `tests/…/render/test_full_text_block.py` (or test_flow_screen) — accordion shows
  `<b>`/`<i>`/`<code>` for Markdown input; model `<` escaped.
- `tests/qa/…/test_handler.py` — QA answer with `` `[🟢 Улетела]` `` renders
  `<code>[🟢 Улетела]</code>`.
- A regression/visual note: final Telegram **rendering** (does it look bold?) can
  only be confirmed on a real client — list it as a manual post-deploy check.

## 9. DECISIONS (locked by owner — 2026-06-01)
1. **Subset = `**bold**`, `*italic*`, `` `code` `` ONLY.** No `_underscore_`, no
   `~~strikethrough~~`, no links — they add mangling risk on medical text and the
   prompts don't use them. The converter recognises exactly these three.
2. **Hand-rolled in-repo regex converter** (`libs/telegram/markdown_html.py`). No
   new dependency — matches CLAUDE.md «stack is LOCKED» and the «we generate the
   tags» safety story (full control over exactly which tags can appear). Do NOT add
   `telegramify-markdown` / pull in `aiogram.utils.formatting` as a parser.
3. **All three surfaces in ONE phase** (normalizer review + QA answer via
   `send_llm_text`, and card accordions via `format_full_text_block`). Same helper,
   same risk profile — splitting buys nothing.

These are final; the plan implements them directly. No further owner confirmation
needed before Plan/Execute.

## 10. Spec-sync (final task of the phase)
- `docs/potential/` and the QA assistant spec: state that bold / italic / button
  («синеватый») styling now renders in normalizer and Помощник replies and in card
  accordions; non-technical RU/UZ wording. No behaviour change beyond «formatting
  now shows».

## 11. File map (for the plan)
- New: `libs/telegram/markdown_html.py` + `tests/libs/telegram/test_markdown_html.py`.
- Modify: `libs/telegram/llm_message.py` (convert in `send_llm_text`).
- Modify: `potential/features/potential_pipeline/render/full_text_block.py`
  (`format_full_text_block` → converter inside the blockquote).
- Tests: `test_llm_message.py`, `test_full_text_block.py`/`test_flow_screen.py`,
  `tests/qa/.../test_handler.py`.
- Prompts: **no change** (already instruct Markdown). Verify no prompt says
  «avoid emphasis».
- Spec-sync: `docs/potential/*` + QA spec.
