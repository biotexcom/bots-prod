# conveyor-2-fix-2 — Plan, PHASE A

Design: `docs/development/plans/2026-07-29-conveyor-2-fix-2-design.md` (READ §3 table +
§4.1–4.4 + §4.14 before starting). Findings ledger (owner verbatim, gitignored, MAIN
checkout): `/root/clinic-bot/others/acceptance/conveyor-2/conveyor-2-fix-2.md` —
entries 2, 4, 7, 10, 12 are this phase.

Phase A = design changes **1, 2, 3, 4, 14**. Changes 5–13 (phases B/C/D) are OUT of this
plan and each gets its own Plan session.

---

## 1. Context briefing

### Stack + architecture (what an executor must know before task 1)
- Monorepo, modular monolith, Python 3.13, aiogram 3.29.1, Dishka DI, asyncpg, Redis,
  structlog. One uvicorn process. Bot global `parse_mode` is **HTML**
  (`libs/providers/infra.py`) — every text we send is parsed as HTML.
- The manager surface («потенциальные») is `apps/potential/`. The lab group surface is
  `apps/lab/`, the doctor group surface `apps/doctor/`. Cross-project imports are
  FORBIDDEN — anything shared lives in `libs/`.
- The brain dialog engine is `libs/flows/brain_dialog.py` (libs-only imports,
  drift-locked). Its consumers ("adapters") are
  `apps/potential/.../track_b/producer_dialog.py` (DM),
  `apps/lab/features/dialog/handlers.py` and `apps/doctor/features/dialog/handlers.py`
  (groups).
- Brain replies reach a human through ONE display chain:
  `parse_reply_markers` → `scrub_marker_fragments` → `md_to_telegram_html` →
  `send_llm_text`. Anything that bypasses `md_to_telegram_html` shows raw `**`.

### Read FIRST (in this order)
1. `docs/development/plans/2026-07-29-conveyor-2-fix-2-design.md` §4.1–4.4, §4.14.
2. `.claude/rules/templates.md` (§11 bilingual `_t`, §1 per-feature templates.py,
   every templates file MUST carry a UZ-branch test).
3. `.claude/rules/handlers.md` §2 (max 5 `FromDishka` deps), §12 (callback answer
   pattern — decorator order `@router` → `@flags` → `@inject` → `async def`).
4. `.claude/rules/handlers-potential.md` §39 (per-flow prompts are ALLOWED — the
   unified-prompt mandate is REVERSED; this phase does NOT touch mid-flow prompts).
5. `.claude/rules/dependency-injection.md` §5 (never `container.get()` in business
   code), §6 (a new domain provider = a new file under `apps/<proj>/providers/`,
   auto-discovered), §14 (narrow-slice provider pattern).
6. `.claude/rules/error-handling.md` §3 (no silent bot failure), §5 (transient-complete
   Telegram degradation catches).
7. `.claude/rules/logging.md` §4 (100 % behavioural capture at INFO), §13 (paired
   `*_started`/`*_completed`).
8. `.claude/rules/testing.md` §1 (`pytest tests/` is the ONE command).

### Global constraints (exact values)
- `lint.pylint.max-args = 8` (`pyproject.toml:101`). A 9-argument function is
  `PLR0913`. **Proven** at Plan: `uv run ruff check --select PLR0913 --isolated
  --config "lint.pylint.max-args=8"` on a 9-arg def → `PLR0913 Too many arguments in
  function definition (9 > 8)`; the 8-arg def is clean.
- `# noqa: PLR0913` may NOT be added — `PLR0913` is a ratcheted code
  (`tooling/dry/size_ratchet.py:27`, baseline 59 in `tooling/dry/size-baseline.json`);
  `tests/tooling/dry/test_size_ratchets.py::test_noqa_counts_do_not_grow` goes RED.
  An over-cap signature is resolved by BUNDLING, never by suppression.
- `MAX_FILE_LINES = 1000` (same module). `libs/flows/brain_dialog.py` is 992 lines —
  **do not add lines to it**; T1 only removes.
- `container.get(` per-file pins (`tests/test_rule_guards_drift.py:63`):
  `apps/lab/features/dialog/handlers.py` = 9. Do not exceed; a drop to 0 is also RED
  (stale pin) — Phase A leaves the count unchanged.
- Line length ≤ 88 columns for every snippet copied from this plan.
- Telegram: caption ≤ 1024, message ≤ 4096 (already handled by `send_llm_text`).

### Skill audit trail (§2 — MANDATORY)
| Skill | read / skip | one-line reason |
|---|---|---|
| `python-idioms` | **read in full** | every line of T1–T8 is edited Python; guard clauses + f-strings + `dict.get` defaults used in T5/T7. |
| `error-handling-patterns` | **read in full** | T5 adds a press path that must not fail silently; T6/T7 change a send boundary — handler error matrix + narrow catches applied. |
| `structured-logging` | **read in full** | T5 adds a behavioural event; `logging.md` §4 demands INFO capture on every new path. |
| `python-testing-strategies` | **read in full** | every task is TDD; pyramid choice (unit for templates/renderers, handler-integration for T5) taken from it. |
| `dry` (cards + registry) | **read** — `cards-libs-flows.md`, `cards-libs-telegram.md` in full; `dry-registry.md` + `dry-symbols/libs.md` scanned | REUSE-CATALOG ledger below. |
| `telegram-features` | **skip** | no new Bot-API method, no new update type, no new keyboard *class*, no FSM change — T1/T4 edit an existing markup value, T5 uses the already-documented `handlers.md` §12 pattern. Mock parity unaffected (no new `bot.<method>`). |
| `python-layered-architecture` | **skip** | no new layer and no module relocation; T5's bundle is a DI value object inside the existing lab feature package. |
| `python-design-patterns` | **skip** | no new abstraction/service/class hierarchy — `LabConfirmDeps` is a frozen data holder, not a pattern choice. |
| `async-python-patterns` | **skip** | no new task, TaskGroup, cancellation or blocking call; T5 runs inside the existing `conductor.run_exclusive` supervision. |
| `postgres-patterns` | **skip** | Phase A writes no SQL and adds no migration (the `unfinished_confirms` table is change 11 = phase C). |
| `redis-patterns` | **skip** | Phase A touches no Redis key (thread msg_id + link tokens are phase B). |
| `fastapi-patterns` | **skip** | no `api/` route in phase A (`/files/{token}` is change 8 = phase B). |
| `test-quality` | **skip** | its own "when NOT" excludes thin renderers/templates/handlers; phase A adds no complex business logic. |
| `python-performance` | **skip** | no hot path — one extra regex pass per relayed message, off the UI-blocking path. |
| `docker-patterns` / `docker-networking-images` | **skip** | no deployment/compose change. |
| `context7` | **not triggered** | no library API is being learned; the ONE external-library fact needed (aiogram's `CallbackAnswerMiddleware` semantics) was read from the INSTALLED source — see the ledger below, which is stronger than docs. |
| `tighten-types` / `try-except` | **Execute-time** | run by `dev-execute` on the code written, not read here. |

### External-API verification ledger (§3 — MANDATORY)
Phase A adds **no new dependency**. The one external surface whose behaviour a task's
correctness depends on:

| Dep | Line | Proven how |
|---|---|---|
| `aiogram` 3.29.1 — `CallbackAnswerMiddleware` | constructor `(pre, text, show_alert, url, cache_time)` | `uv run python -c "import inspect, aiogram.utils.callback_answer as m; print(inspect.getsource(m.CallbackAnswerMiddleware))"` — read at Plan. |
| " | the call — `__call__` always sets `data["callback_answer"]`, answers BEFORE the handler when `answered` (i.e. `pre=True`), and in a `finally` answers AFTER the handler when `not disabled and not answered`. | same source read. |
| " | errors — the `finally` answer is **not** wrapped: a second `answerCallbackQuery` for an already-answered query raises `TelegramBadRequest` out of the middleware. **This is why T5 needs the `callback_answer` parameter and `.disable()`** — a bare `cb.answer(text=…)` under the default `pre=True` is answered-too-late, and under `pre=False` without `.disable()` double-answers. | same source read. |
| " | native retry — none at this layer; the session-level `TelegramTransientRetryMiddleware` (`libs/telegram/transient_retry.py`) already covers idempotent calls and deliberately excludes SEND-class methods. Nothing to add. | dry card `libs.telegram.transient_retry`. |
| " | limits — callback-answer text ≤ 200 chars (the repo already clamps popups via `POPUP_MAX_LEN`, `apps/potential/common/constants.py`). T5's toast comes from the brain's `[[TOAST:]]`; the DM twin (`producer_dialog.py:493`) does not clamp today, so T5 matches it exactly and does not invent a new rule. | `main_card.py:165` precedent. |
| " | probe in the consumer's shape | not needed — `aiogram` is not a new dependency and this exact pattern already ships twice (`producer_dialog.py:490-495`, `apps/doctor/.../handlers.py:680-688`). The RED fixture in T5 exercises the real dispatcher. |

Deferred-to-Execute facts: **none**. No "unverifiable-at-Plan" flag is claimed.

One external fact was deliberately **designed away** instead of proven: whether Telegram's
HTML parser accepts numeric character references (`&#x27;`). T6 preserves
`compose_relayed_speech`'s existing `quote=False` escaping by threading a `quote`
parameter through `md_to_telegram_html`, so no apostrophe ever becomes `&#x27;` on that
path and the question cannot affect correctness. (A WebFetch of
`core.telegram.org/bots/api#html-style` at Plan did not return the HTML-style section;
rather than plan on an unproven entity behaviour, the design avoids it.)

### REUSE-CATALOG ledger (§3 — MANDATORY)
- **Cards read:** `.claude/skills/dry/cards-libs-flows.md`,
  `.claude/skills/dry/cards-libs-telegram.md` (both in full);
  `docs/system/dry-registry.md` + `docs/system/dry-symbols/libs.md` scanned for the
  touched packages.
- **Probe:** the design's own probe report
  (`2026-07-29-conveyor-2-fix-2-design.md` § "New components/concepts", run 2026-07-29)
  covers this phase — phase A introduces **no new component or concept**, so no re-run
  is owed. The only new *symbol* is `LabConfirmDeps`, a DI parameter bundle, whose
  nearest existing neighbour is named below.
- **Nearest components, and the verdict:**
  - `libs.telegram.speech::compose_relayed_speech` — the ONE relayed-human-speech
    format. **Reused** (T6 fixes it in place; no second composer is created — its card
    explicitly reserves brain-authored text for `md_to_telegram_html`, and T6 makes
    that reservation true instead of duplicating the module).
  - `libs.telegram.markdown_html::md_to_telegram_html` — the ONE Markdown→HTML
    converter. **Reused** (T6 extends it with a keyword-only `quote` flag; no new
    converter).
  - `libs.templates.flows::FlowPrompts` — the ONE home of universal flow strings.
    **Reused** (T2 edits `brain_entry_prompt`, T4 edits `group_confirm_label`; no new
    template class).
  - `libs.core.i18n::_plural_ru` — the ONE Russian pluralizer. **Reused** (T3).
  - `apps.lab.features.dialog.handlers::_RelayPress` (frozen dataclass bundling press
    subject deps, docstring: *"keeps both under the handlers.md §2 arg cap without a
    `noqa`"*) — the direct precedent for T5's `LabConfirmDeps`. **Not reused
    literally** (different contents: `_RelayPress` carries the resolved press SUBJECT,
    `LabConfirmDeps` carries the handler's injected SERVICES) — same pattern, second
    instance, no third yet, so no extraction.
  - `libs.flows.group_confirm::group_confirm_keyboard` — **reused unchanged**; only the
    label template it reads changes (T4).
- **No family gains an instance**; nothing is promoted to `libs/`; nothing is demoted.

### Out of scope for this plan
Design changes 5–13 (thread message, `ConversationState`, message-kind merge, file-link
endpoint, badges, removals, instant ✅, brain voice, brain bans). The question line and
its expandable stay for now — they die in phase B. `mark_messages_seen` stays. The
`💬 есть ответ лаборатории — спроси меня` line stays (deleted in phase B, §4.9).
`ActionPrompts` mid-flow prompts stay (scope guard, §4.2). Any brain (`ai/**`) edit.

---

## 2. Norms & Safeguards

- **Language:** every artefact, comment, docstring and commit message is English.
  User-facing strings are the enumerated exception and go through `_t(ru, uz)`.
- **Naming:** self-explanatory; a new public symbol must be findable by the concept it
  implements (`dry` glossary). `LabConfirmDeps` — not `LabDeps`, not `Ctx`.
- **Typing:** `mypy --strict` clean, no `Any`, no bare generics. New value objects are
  `@dataclass(frozen=True, slots=True)`. Absence is `| None`, never a sentinel string.
- **Logging:** every new user-visible path emits a structured INFO event with
  `manager_id` / `contact_id` where known; no f-strings in events; no new `*_started`
  without its `*_completed` (`logging.md` §13 pairing guard is repo-wide).
- **Errors:** narrow catches only. A Telegram degradation catch around an outbound call
  that must not kill the flow includes `TelegramNetworkError` + `TelegramServerError`
  (`error-handling.md` §5). Never `except Exception` for degradation.
- **No silent bot failure:** a press that reaches a human must either act or say
  something.

### Invariants that must NEVER break in this phase
1. **I1 — The busy window still ends.** Removing the placeholder keyboard (T1) must not
   change any FSM transition: `_feed_input_body` still sets `normalizing`, and every
   exit path in `_turn_task` / `_turn_task_body` still returns the manager to
   `in_dialog`. T1 touches presentation only.
2. **I2 — A group still thinks silently.** `_open_placeholder` posts nothing for a
   negative chat id (F2-47). T1 must not disturb that branch.
3. **I3 — Cancel survives where the manager is waiting.** `build_confirm_keyboard`
   and `build_question_keyboard` keep their ◀ (F2-37: "◀ is eternal"); only the
   *thinking placeholder* loses its keyboard.
4. **I4 — One confirm press = exactly one `answerCallbackQuery`.** T5 must never
   double-answer (see the aiogram ledger row).
5. **I5 — `md_to_telegram_html` output contains only tags we emit.** T6's `quote` flag
   must not change the link branch, where the `href` stays `quote=True`.
6. **I6 — UZ output stays Latin.** `guard_uzbek_latin` runs on the engine's display
   halves; T6/T7 must not move text past it.
7. **I7 — Every user-facing string is bilingual and has a UZ-branch test**
   (`templates.md` §11).

---

## 3. Clarify log — every ambiguity and its resolution

Per `feedback_plan_stage_no_questions`, nothing here goes to the owner: each is resolved
from the approved design + the ledger + the code, and recorded.

**C1 — Design §3 lists change 2's files as `templates/main_card.py, analysis_templates.py`,
but neither file contains an idle prompt.**
Verified by reading both files in full: `main_card.py` holds button labels, mode banners
and popups; `analysis_templates.py` holds flow prompts, the `unread_hint` and the
question wordings. Grep for the ledger's own quoted string
(`grep -rn "Напиши, что сделать"`) returns exactly ONE production site:
`libs/templates/flows.py:86` (`FlowPrompts.brain_entry_prompt`), consumed once at
`apps/potential/.../track_b/producer_dialog.py:206`.
**Resolution:** change 2's real target is `FlowPrompts.brain_entry_prompt`. The design's
file column is corrected in this plan (the hand-off's own self-review predicted exactly
this: *"Plan must grep-verify each caller anew, not trust the design's enumeration"*).
Recorded in the hand-off as a design-doc inaccuracy to carry into phase B.

**C2 — The ledger says the universal prompt covers FOUR action surfaces; only 🧪 has an
idle prompt in code.**
Verified: `submenu_handler.py` routes 🧪 → `enter_producer_dialog` (idle brain dialog,
shows `brain_entry_prompt`); 🥼 1-й врач / 🥼🥼 2-й врач → an entry **date picker**
(`ActionPrompts.doctor_1st_date()` / `doctor_2nd_date()`) or an ACTIVE sub-card render
with NO prompt line; 🤒 Лечение → an ACTIVE sub-card render or a text-step flow
(`ActionPrompts.treatment_describe_text()`) or a popup.
The design's §4.2 SCOPE GUARD settles it: *"mid-flow per-action prompts («укажите
причину…», date-picker labels) are NOT touched — `handlers-potential.md` §39 keeps
per-flow prompts; this change replaces only the idle «what now» hint"*.
**Resolution:** T2 changes exactly one string — the idle hint. The three other surfaces
show a *mid-flow* prompt or no prompt at all, so they are already compliant. No prompt
is INVENTED for a surface that has none today (that would be a new UI element the design
does not specify). Recorded for the owner in the hand-off as an FYI.

**C3 — Does the placeholder-markup seam stay after T1?**
After the call site stops passing it, `SessionRoute.placeholder_markup` and
`_open_placeholder`'s `markup` parameter have zero producers repo-wide
(`grep -rn placeholder_markup` → only `claude_runner.py` definition/forwarding, the
brain_dialog call site, and two tests).
**Resolution:** T1 deletes the seam. A parameter no caller passes is a DEAD artifact
(`selfheal.md` ruler §4) and its mechanism test would pin a mechanism nothing uses.
Rollback if the executor finds a producer this plan missed: keep the parameter with a
`None` default and delete only the argument at the call site (T1 step 6 records this).

**C4 — Which confirm labels change in T4?**
Probed: `FlowPrompts.confirm_label()` → `'✅ Подтверждаю'` (already compliant);
`FlowPrompts.group_confirm_label()` → `'Подтвердить'` (no icon).
**Resolution:** T4 changes `group_confirm_label` only. RU stays «Подтвердить», UZ stays
«Tasdiqlash» — the ledger asks for "✅ + the word", not a new word (both halves were
owner-confirmed 2026-07-24 per the docstring, so re-wording them would undo an owner
decision).

**C5 — Which confirm press is the silent one (ledger 7: "find why this path stayed
silent")?**
Verified by reading all three press handlers:
- `producer_dialog.py:490-495` (DM) — `@flags.callback_answer(pre=False)` + explicit
  `cb.answer(text=toast)` + `callback_answer.disable()`. **Toasts.**
- `apps/doctor/.../handlers.py:196-199` + `_flash_toast` — same shape. **Toasts.**
- `apps/lab/features/dialog/handlers.py:174-192` (`on_lab_confirm`) — neither the flag
  nor any `cb.answer`. It relies on the global `CallbackAnswerMiddleware(pre=True)`,
  which answers with **no text** → the operator sees nothing. **This is the silent
  path.** All three of its outcomes are silent: the General-relay branch, the
  `not body.strip()` early return, and the normal verdict branch.
**Resolution:** T5 closes it for all three outcomes.

**C6 — Adding `callback_answer` to `on_lab_confirm` trips `PLR0913` (8 → 9 args) and a
`# noqa` is ratchet-blocked. How is it resolved?**
**Resolution:** bundle the five `FromDishka` deps into one frozen `LabConfirmDeps`,
provided by a NEW file `apps/lab/providers/confirm_deps.py` (DI §6 auto-discovery, zero
edits elsewhere). The handler drops to 5 parameters. This mirrors `_RelayPress` in the
same file, whose docstring names the very same motive. `FromDishka` count also drops
5 → 1, well inside `handlers.md` §2.

**C7 — Where exactly does the raw `**` reach the manager (ledger 10)?**
Two distinct sites, both verified by reading the code:
- **Site A (DM relay):** `apps/lab/.../handlers.py:443`
  `compose_relayed_speech(SpeakerRole.LAB_OPERATOR, cfg.name, text_ru)` →
  `send_named_dm(...)` → `bot.send_message(text=body)`. `compose_relayed_speech`
  HTML-**escapes** the words but never converts Markdown, so `**bold**` survives
  literally. Same for `relay_executor.py:275/314`, `doctor_link.py:437`,
  `mcp_producer_tools.py:1712` — five call sites, one composer.
- **Site B (inbox item):** `submenu_handler.py:454`
  `cb.bot.send_message(chat_id=…, text=item.text, reply_markup=kb)` where `item.text`
  is built in `render/inbox_items.py:78` as `f"{name}:\n{body}"` from the raw event
  payload — **neither escaped nor converted**. Under the global HTML parse mode this is
  both the `**` leak AND a hard failure: a `<` in a lab/doctor message raises
  `TelegramBadRequest: can't parse entities` and the item never posts.
**Resolution:** T6 fixes site A at the ONE composer; T7 fixes site B at the ONE
renderer; T8 pins both with a guard test.

**C8 — Phase B deletes the inbox-item flow (design §4.10). Is T7 wasted?**
**Resolution:** No. Phase A ships on its own; a live bug that can *silently drop a
message* must not wait for phase B. T7 is ~8 lines at one renderer. The durable asset is
T8's guard, which phase B's thread renderer must also satisfy. Recorded in the hand-off
so phase B deletes T7's site knowingly.

**C9 — `compose_relayed_speech` escapes with `quote=False` on purpose ("every Uzbek
apostrophe would become `&#x27;` noise"). `md_to_telegram_html` escapes with
`quote=True`. Which wins?**
**Resolution:** neither is overridden. T6 adds a keyword-only `quote: bool = True` to
`md_to_telegram_html` (default preserves every existing caller byte-for-byte) and
`compose_relayed_speech` calls it with `quote=False`, preserving its own deliberate
decision. The `href` escaping in the link branch stays `quote=True` (I5).

**C10 — Is `InboxItem.text` consumed anywhere that is NOT a rendered message?**
Verified: two consumers — `submenu_handler.py:455` (sent to Telegram) and
`inbox.py:148` → `seed_question` → `producer_dialog.py:209`, which concatenates it into
the same HTML-rendered entry message. **Neither feeds a brain prompt.**
**Resolution:** T7 may make `InboxItem.text` HTML-shaped without corrupting any prompt.

**C11 — Which age sites does the §4.14 sweep cover?**
Grep `лет|yosh` across `apps/potential/` + `libs/` returns two age-suffix renders:
- `render/header.py:32` — `suffix = _t(ru="лет", uz="yosh")` (the design's named target).
- `render/formatting.py:299` — `lines.append(f"👩 {name}, {age} лет")`: hardcoded RU
  **outside `_t`**, a `templates.md` §11 violation on top of the plural bug. Consumers:
  `render/callback_confirm.py`, `render/archive_confirm.py` (both manager-facing).
`libs/templates/anketa_block.py:68` prints `🎂 Возраст: {age}` with no suffix — no bug.
**Resolution:** T3 fixes both, which is exactly what "sweep for other hardcoded age
suffixes in потенциальные renders" asks for.

**C12 — Nothing is left open.** Every `[ ]` above is resolved. No task depends on an
owner answer.

---

## 4. Task graph

```
T1 [P] ── placeholder keyboard removed + dead seam deleted
T2 [P] ── universal idle prompt
T3 [P] ── age plural (2 sites)
T4 [P] ── group confirm label gains ✅
T5 [P] ── lab confirm press toasts (LabConfirmDeps bundle)
T6 ────── markdown boundary: md_to_telegram_html(quote=) + compose_relayed_speech
T7 ────── markdown boundary: inbox item text
T6, T7 ─→ T8 ── display-boundary guard test
T1..T8 ─→ T9 ── knowledge-sync (docs + dry cards) + hand-off
```
T1–T5 are genuinely independent: disjoint files, disjoint tests, no shared symbol.
T8 must run after T6 **and** T7 (it asserts the fixed behaviour at every site).
T9 is last by definition.

Commit after each green task (pre-authorized — never ask).

---

## 5. Tasks

### T1 — The thinking placeholder wears no keyboard (design change 1, ledger 2)

**Files**
- `libs/flows/brain_dialog.py` (edit — line 695 region, and the F2-44 comment above it)
- `libs/llm/engine/claude_runner.py` (edit — `SessionRoute`, `_open_placeholder`,
  the forwarding at :223)
- `tests/libs/flows/test_brain_dialog.py` (rewrite one test)
- `tests/libs/llm/engine/test_placeholder_markup.py` (delete — its mechanism is gone)

**Interfaces**
- consumes: nothing new.
- produces: `SessionRoute(thread_id: int | None = None, session_tid: int | None = None)`
  — the `placeholder_markup` field is REMOVED;
  `_open_placeholder(bot, chat_id, message_thread_id) -> tuple[Message | None, str | None]`
  — the `markup` parameter is REMOVED.

**TDD steps**
1. Rewrite `tests/libs/flows/test_brain_dialog.py::test_the_thinking_placeholder_keeps_the_cancel_button`
   as its inverse. Replace the whole function (lines 1253-1278) with:
   ```python
   async def test_the_thinking_placeholder_wears_no_keyboard(
       engine_deps: BrainTurnDeps, ctx: ToolContext
   ) -> None:
       """fix-2 ledger 2 (owner): «на бегающем тексте с тремя точками кнопка
       отмены не нужна там». The progress bubble carries no buttons at all;
       buttons live only on screens that WAIT for the manager (the confirm and
       question keyboards, F2-37). Reverses fix-5 F2-44."""
       await engine_deps.state.set_state(BrainDialogSG.in_dialog)
       with patch(
           "libs.flows.brain_dialog.run_once",
           AsyncMock(return_value=("Готово", None)),
       ) as run:
           await feed_input(
               engine_deps,
               prompt="INPUT: x",
               tool_context=ctx,
               log_extra={"flow_run_id": "t"},
           )
           await drain_pending_streams()
       assert run.await_args is not None
       route = run.await_args.kwargs["route"]
       assert not hasattr(route, "placeholder_markup")
   ```
2. Run: `uv run pytest tests/libs/flows/test_brain_dialog.py -k placeholder -q`
   → **expect FAIL** (`AssertionError` — the field still exists).
   *Red proven at Plan:* `SessionRoute` today declares `placeholder_markup` at
   `libs/llm/engine/claude_runner.py:141` and `brain_dialog.py:695` passes it.
3. Edit `libs/flows/brain_dialog.py`: in `_turn_task_body`'s `run_once` call, delete the
   `placeholder_markup=_cancel_keyboard(),` line **and** the three-line F2-44 comment
   above it (lines 691-695 region). Leaving the comment would make it a LIE
   (`selfheal.md` ruler §1). Replace with one line:
   ```python
           route=SessionRoute(
               thread_id=deps.target.thread_id,
               # fix-2 ledger 2: the thinking bubble carries NO keyboard — a way
               # out belongs only on a screen that waits for the manager.
               session_tid=deps.dialog_key,
           ),
   ```
4. Edit `libs/llm/engine/claude_runner.py`:
   - delete `placeholder_markup: InlineKeyboardMarkup | None = None` (:141) and the
     two-paragraph docstring block that explains it (:135-137);
   - delete the `markup` parameter of `_open_placeholder` (:148) and the `markup`
     sentence in its docstring (:155-…);
   - at :223 drop the `route.placeholder_markup if route is not None else None,`
     argument;
   - remove the now-unused `InlineKeyboardMarkup` import if nothing else in the module
     uses it (check with `grep -n InlineKeyboardMarkup libs/llm/engine/claude_runner.py`).
5. `git rm tests/libs/llm/engine/test_placeholder_markup.py` — all three of its tests
   pin the deleted parameter. The surviving group-silence guarantee (I2) is re-pinned in
   step 6.
6. Add to `tests/libs/flows/test_brain_dialog.py`, next to the rewritten test, a guard
   that I2 did not regress:
   ```python
   async def test_a_group_still_thinks_silently() -> None:
       """F2-47 survives the F2-44 removal: a negative chat id posts no
       placeholder at all (re-homed from the deleted mechanism test)."""
       bot = AsyncMock()
       placeholder, error = await _open_placeholder(bot, -100500, 12)
       assert placeholder is None
       assert error is None
       bot.send_message.assert_not_awaited()
   ```
   Import `_open_placeholder` from `libs.llm.engine.claude_runner` at the top of the
   test module.
7. Run: `uv run pytest tests/libs/flows/test_brain_dialog.py tests/libs/llm/ -q`
   → **expect PASS**.
8. Run: `uv run pytest tests/ -q` → expect PASS (full suite is the green claim).
9. Commit: `git add -A && git commit -m "fix-2 T1: the thinking bubble loses its keyboard; the F2-44 seam retires"`

**Definition of Done**
- `grep -rn placeholder_markup --include=*.py .` returns **zero** hits.
- `run_once` is called with a `SessionRoute` carrying only `thread_id` + `session_tid`.
- A DM brain turn still posts «⏳ …» (unchanged) — now with `reply_markup=None`.
- `build_confirm_keyboard()` and `build_question_keyboard()` are byte-identical (I3):
  `git diff` shows no change to lines 250-267.
- Full suite green.

**Risk / rollback**
Risk: during the busy window the manager now has no way out until the turn ends. This is
the owner's explicit ruling (ledger 2) — the busy window is bounded by `run_once` and
every exit path restores `in_dialog` (I1), so it is not a lock-in.
Rollback: `git revert` the task commit — the seam returns whole.
If step 4 finds another producer of `placeholder_markup` this plan missed, do NOT delete
the seam: keep the parameter with its `None` default, delete only the argument at
`brain_dialog.py:695`, keep `test_placeholder_markup.py`, and note it in the hand-off.

---

### T2 — One universal idle prompt (design change 2, ledger 4)

**Files**
- `libs/templates/flows.py` (edit — `FlowPrompts.brain_entry_prompt`)
- `tests/libs/templates/test_flows.py` (edit — the RU + UZ pair at :63-73)
- `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_producer_dialog.py`
  (edit — the assertion at :245)

**Interfaces** — signature unchanged: `brain_entry_prompt() -> str`.

**TDD steps**
1. Edit `tests/libs/templates/test_flows.py` (the two tests at :63-73) to the new
   strings. Keep the existing class placement and the file's own `uz_lang` fixture
   (defined at :13-19; note the file's convention of a `_ = uz_lang` line to mark the
   fixture argument as used):
   ```python
       def test_brain_entry_prompt_ru(self) -> None:
           assert FlowPrompts.brain_entry_prompt() == "<b>Что делаем дальше?</b>"

       def test_brain_entry_prompt_uz(self, uz_lang: None) -> None:
           _ = uz_lang
           assert FlowPrompts.brain_entry_prompt() == "<b>Endi nima qilamiz?</b>"
   ```
2. Run: `uv run pytest tests/libs/templates/test_flows.py -k brain_entry -q`
   → **expect FAIL**.
   *Red proven at Plan:* `FlowPrompts.brain_entry_prompt()` returns
   `'<b>«Напиши, что сделать, или задай мне вопрос»</b>'`.
3. Edit `libs/templates/flows.py:82-88`:
   ```python
       @staticmethod
       def brain_entry_prompt() -> str:
           """The ONE idle «what now» line on every action surface (fix-2
           ledger 4, owner 2026-07-28): bold, NO quotes or brackets around it.
           Mid-flow per-action prompts are untouched — handlers-potential.md
           §39 keeps them."""
           return _t(
               ru="<b>Что делаем дальше?</b>",
               uz="<b>Endi nima qilamiz?</b>",
           )
   ```
4. Run the same test → **expect PASS**.
5. Edit `tests/apps/.../test_producer_dialog.py:245` —
   `assert "Напиши, что сделать, или задай мне вопрос" in text` becomes
   `assert "Что делаем дальше?" in text`.
6. Run: `uv run pytest tests/libs/templates/ tests/apps/potential/features/potential_pipeline/handlers/track_b/ -q`
   → expect PASS.
7. Run: `uv run pytest tests/ -q` → expect PASS.
8. Commit: `git add -A && git commit -m "fix-2 T2: one universal idle prompt on the action surfaces"`

**Definition of Done**
- RU renders exactly `<b>Что делаем дальше?</b>`; UZ exactly `<b>Endi nima qilamiz?</b>`
  — no `«»`, no trailing punctuation beyond the `?`.
- `grep -rn "Напиши, что сделать"` returns **zero** hits repo-wide.
- The 🧪 dialog entry message still renders the header, then a blank line, then the bold
  prompt (`producer_dialog.py:216` is unchanged).
- `ActionPrompts` is **not** touched: `git diff --stat` shows no
  `templates/action_prompts.py`.

**Risk / rollback** — one string, one consumer. `git revert`.

---

### T3 — «33 лет» reads «33 года» (design change 14, ledger 12)

**Files**
- `apps/potential/features/potential_pipeline/render/header.py` (edit — `_age_city_line`)
- `apps/potential/features/potential_pipeline/render/formatting.py` (edit —
  `format_card_header`, the age line at :299)
- `tests/apps/potential/features/potential_pipeline/render/test_header.py` (add)
- `tests/apps/potential/features/potential_pipeline/render/test_formatting_s18.py` (add)

**Interfaces** — unchanged signatures; `_plural_ru(n, one, few, many)` is reused from
`libs/core/i18n.py:46`.

**TDD steps**
1. Add to `tests/apps/.../render/test_header.py`:
   ```python
   @pytest.mark.parametrize(
       ("age", "expected"),
       [(1, "1 год"), (2, "2 года"), (5, "5 лет"), (21, "21 год"),
        (33, "33 года"), (40, "40 лет")],
   )
   def test_age_suffix_is_pluralised_ru(age: int, expected: str) -> None:
       """fix-2 ledger 12 (owner «да сделай»): the card header printed «33 лет»."""
       assert _age_city_line(age, None) == expected
   ```
   ```python
   def test_age_suffix_is_invariant_in_uz(uz_lang: None) -> None:
       """UZ «yosh» does not decline — the plural rule is RU-only."""
       assert _age_city_line(33, None) == "33 yosh"
   ```
   Import `_age_city_line` from
   `apps.potential.features.potential_pipeline.render.header`. If the module has no
   `uz_lang` fixture in scope, set the language with `_lang_var.set("uz")` inside the
   test and reset it in a `finally` — match whatever the file already does (read it
   first).
2. Run: `uv run pytest tests/apps/potential/features/potential_pipeline/render/test_header.py -k age -q`
   → **expect FAIL** for ages 1, 2, 21, 33 (`'33 лет' != '33 года'`).
   *Red proven at Plan:* `header.py:32` hardcodes `suffix = _t(ru="лет", uz="yosh")`;
   `_plural_ru(33, "год", "года", "лет")` returns `'года'` (probed).
3. Edit `apps/potential/.../render/header.py`:
   ```python
   from libs.core.i18n import _city_display, _plural_ru, _t
   ...
   def _age_city_line(age: int | None, city_value: str | None) -> str | None:
       parts: list[str] = []
       if age:
           # fix-2 ledger 12: «33 лет» → «33 года». UZ «yosh» is invariant.
           suffix = _t(ru=_plural_ru(age, "год", "года", "лет"), uz="yosh")
           parts.append(f"{age} {suffix}")
   ```
4. Run the same test → **expect PASS**.
5. Add to `tests/apps/.../render/test_formatting_s18.py` (read the file first and follow
   its existing contact-factory style):
   ```python
   def test_card_header_age_is_pluralised_and_bilingual() -> None:
       """The §4.14 sweep site: formatting.py hardcoded «лет» OUTSIDE _t —
       both the plural bug and a templates.md §11 violation."""
       contact = make_contact(age=33)
       assert "33 года" in format_card_header(contact, [])
   ```
6. Run it → **expect FAIL** (`'33 лет'`).
7. Edit `apps/potential/.../render/formatting.py:299`:
   ```python
       if age := display_age(contact):
           # fix-2 ledger 12 sweep: pluralised AND bilingual (templates.md §11).
           suffix = _t(ru=_plural_ru(age, "год", "года", "лет"), uz="yosh")
           lines.append(f"👩 {name}, {age} {suffix}")
   ```
   Add `_plural_ru` to the module's existing `libs.core.i18n` import.
8. Run: `uv run pytest tests/apps/potential/features/potential_pipeline/render/ -q`
   → expect PASS.
9. Run: `uv run pytest tests/ -q` → expect PASS.
10. Commit: `git add -A && git commit -m "fix-2 T3: age reads «33 года»; the second hardcoded suffix goes bilingual"`

**Definition of Done**
- Concrete values: age 1 → `1 год`; 2 → `2 года`; 5 → `5 лет`; 21 → `21 год`;
  **33 → `33 года`**; 40 → `40 лет`. UZ always `33 yosh`.
- `grep -rn '} лет' --include=*.py apps/ libs/` returns **zero** hits.
- Both the sub-card header (`build_subcard_header`) and the confirm renders
  (`callback_confirm.py`, `archive_confirm.py`, via `format_card_header`) show the
  corrected suffix.

**Risk / rollback** — pure presentation. `git revert`.

---

### T4 — The group confirm button wears ✅ (design change 3a, ledger 7 first half)

**Files**
- `libs/templates/flows.py` (edit — `FlowPrompts.group_confirm_label`)
- `tests/libs/flows/test_group_confirm.py` (edit — the assertion at :30)
- `tests/libs/flows/test_brain_dialog_observer.py` (edit — the assertion at :120)
- `tests/libs/templates/test_flows.py` (add a UZ-branch test)

**TDD steps**
1. Edit `tests/libs/flows/test_group_confirm.py:30` →
   `assert btn.text == "✅ Подтвердить"`; and
   `tests/libs/flows/test_brain_dialog_observer.py:120` →
   `assert kb.inline_keyboard[0][0].text == "✅ Подтвердить"`.
2. Add to `tests/libs/templates/test_flows.py`, inside the existing
   `class TestFlowPromptsConfirmEdit` (starts at :40) — it is where `confirm_label` is
   already pinned, and it sets the language with `_lang_var.set(...)` rather than the
   module fixture; match that style:
   ```python
       def test_group_confirm_label_ru(self) -> None:
           _lang_var.set("ru")
           assert FlowPrompts.group_confirm_label() == "✅ Подтвердить"

       def test_group_confirm_label_uz(self, uz_lang: None) -> None:
           _ = uz_lang
           assert FlowPrompts.group_confirm_label() == "✅ Tasdiqlash"
   ```
3. Run: `uv run pytest tests/libs/flows/test_group_confirm.py tests/libs/flows/test_brain_dialog_observer.py tests/libs/templates/test_flows.py -q`
   → **expect FAIL**.
   *Red proven at Plan:* `FlowPrompts.group_confirm_label()` returns `'Подтвердить'`.
4. Edit `libs/templates/flows.py:60-64`:
   ```python
       @staticmethod
       def group_confirm_label() -> str:
           """The ONE blue group confirm button (F2-53 §3) — both WORDS
           owner-confirmed 2026-07-24; the ✅ prefix added fix-2 (ledger 7,
           «должно быть одинаково») so every surface's confirm looks the same
           as the DM's `confirm_label`."""
           return _t(ru="✅ Подтвердить", uz="✅ Tasdiqlash")
   ```
5. Run the same tests → **expect PASS**.
6. Run: `uv run pytest tests/ -q` → expect PASS. Any other test asserting the bare
   `"Подтвердить"` on a GROUP keyboard is part of this task; fix it here (the DM
   scenario tests that assert `"✅ Подтвердить"` already match `confirm_label` and must
   NOT be touched — check each hit's surface before editing).
7. Commit: `git add -A && git commit -m "fix-2 T4: one confirm look — the group button gains ✅"`

**Definition of Done**
- `FlowPrompts.group_confirm_label()` → `'✅ Подтвердить'` (RU) / `'✅ Tasdiqlash'` (UZ).
- `FlowPrompts.confirm_label()` is unchanged (`'✅ Подтверждаю'`) — `git diff` shows no
  edit to lines 56-58.
- `group_confirm_keyboard()` itself is unchanged — only the label it reads.
- The 64-byte callback budget is untouched (the icon rides the LABEL, not
  `callback_data`).

**Risk / rollback** — one string. `git revert`.

---

### T5 — Every confirm press answers with a toast (design change 3b, ledger 7 second half)

The lab confirm is the only silent press (C5). Closing it needs one parameter the
handler has no room for (C6), so the task bundles the handler's DI deps first, then adds
the toast.

**Files**
- `apps/lab/providers/confirm_deps.py` (**new**)
- `apps/lab/features/dialog/handlers.py` (edit — `on_lab_confirm`, `_run_lab_confirm`,
  and the three silent outcomes)
- `libs/templates/flows.py` (read only — `brain_doing()` is the fallback, already exists)
- `tests/apps/lab/features/dialog/test_lab_dialog.py` (add)
- `tests/apps/lab/features/dialog/test_general_relay.py` (add)

**Interfaces**
- produces:
  ```python
  @dataclass(frozen=True, slots=True)
  class LabConfirmDeps:
      """The ✅-press handler's injected services in ONE Dishka key.

      `on_lab_confirm` sat at the 8-argument house cap (pyproject max-args),
      so the `callback_answer` the toast needs (handlers.md §12) had nowhere
      to go and a `# noqa: PLR0913` is ratchet-blocked. Same motive as
      `_RelayPress` in the handlers module — bundle, never suppress.
      """

      registry: dict[int, LabConfig]
      sink: CandidateLabSink
      manager: LabDialogProcessManager
      conductor: TopicTurnConductor
      sender: GroupSender
  ```
  and `class LabConfirmDepsProvider(Provider)` with one
  `@provide(scope=Scope.REQUEST)` factory taking those five as parameters.
- consumes: the five existing Dishka keys, unchanged.

**TDD steps**
1. Write the RED behaviour test first, in
   `tests/apps/lab/features/dialog/test_lab_dialog.py` (read the file's existing
   dispatcher/fixture style and follow it — do NOT invent a harness):
   ```python
   async def test_lab_confirm_press_answers_with_a_toast(...) -> None:
       """fix-2 ledger 7 (owner «правильно, тоастом!»): the lab ✅ was the one
       silent confirm — the global CallbackAnswerMiddleware answered it with no
       text, so the operator saw nothing. The brain's [[TOAST:]] fires now."""
       # arrange: an in_dialog FSM with confirm_body + confirm_toast stashed
       # act: click the confirm button
       # assert: the answerCallbackQuery request carried the stashed toast text
   ```
   Assert on the mock server's recorded `answerCallbackQuery` call (the harness's
   `RequestTracker` — see `tests/mock_server/`), not on an internal mock.
2. Add the sibling test for the fallback:
   ```python
   async def test_lab_confirm_toast_falls_back_when_the_brain_skipped_it(...)
   ```
   → expects `FlowPrompts.brain_doing()` («⏳ Выполняю…») when `confirm_toast` is absent.
3. Add, in `tests/apps/lab/features/dialog/test_general_relay.py`, the third outcome:
   ```python
   async def test_general_relay_press_also_toasts(...)
   ```
4. Run: `uv run pytest tests/apps/lab/features/dialog/ -q` → **expect FAIL** on all
   three (no `answerCallbackQuery` with text is recorded).
   *Red proven at Plan by source inspection:* `on_lab_confirm`
   (`apps/lab/features/dialog/handlers.py:174-192`) carries neither
   `@flags.callback_answer(pre=False)` nor any `cb.answer` call, on any of its branches.
5. Create `apps/lab/providers/confirm_deps.py` with `LabConfirmDeps` +
   `LabConfirmDepsProvider` exactly as in **Interfaces** above. Follow
   `apps/lab/providers/dialog.py` for the module docstring + import style. It is
   auto-discovered by `get_all_providers()` — **zero edits elsewhere** (DI §6).
6. Edit `apps/lab/features/dialog/handlers.py`:
   ```python
       @router.callback_query(
           StateFilter(BrainDialogSG.in_dialog),
           FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
       )
       @flags.callback_answer(pre=False)
       @inject
       async def on_lab_confirm(
           cb: CallbackQuery,
           state: FSMContext,
           callback_answer: CallbackAnswer,
           confirm_deps: FromDishka[LabConfirmDeps],
           dishka_container: AsyncContainer,
       ) -> None:
           await _run_lab_confirm(
               cb, state, callback_answer, confirm_deps, dishka_container
           )
   ```
   Decorator order is `@router` → `@flags` → `@inject` → `async def` (handlers.md §12).
   Update `_run_lab_confirm`'s signature to
   `(cb, state, callback_answer, deps, dishka_container)` and replace every
   `registry` / `sink` / `manager` / `conductor` / `sender` read inside it with
   `deps.registry` / `deps.sink` / … (mechanical; the body is otherwise unchanged).
7. Add the toast as the FIRST thing the handler does, before the gate — so all three
   outcomes are covered by one call. Reuse the exact DM/doctor shape:
   ```python
       data = await state.get_data()
       # fix-2 ledger 7: the ✅ toast fires NOW — the brain pre-composed it on
       # the confirm turn; the outcome lands a model-turn later, past Telegram's
       # answer window. Mirrors producer_dialog + the doctor press.
       toast = str(data.get("confirm_toast") or "") or FlowPrompts.brain_doing()
       with contextlib.suppress(TelegramBadRequest):
           await cb.answer(text=toast)
       callback_answer.disable()
       logger.info(
           "lab_confirm_toast_shown",
           lab_id=None,
           manager_id=cb.from_user.id,
       )
   ```
   Place it immediately after the existing `data = await state.get_data()` (reuse that
   read — do not add a second one). `callback_answer.disable()` is mandatory: without it
   the middleware's `finally` answers a second time and raises (I4, aiogram ledger row).
   Delete the now-false comment at the `not body.strip()` branch
   (*"the middleware auto-answers silently (f7 locked rule 11: the old hint toast is
   dead)"*) — f7 retired a *hint* toast; ledger 7 mandates the *press* toast. Replace it
   with: `# Nothing to commit — the press toast already fired above.`
8. Run: `uv run pytest tests/apps/lab/ -q` → **expect PASS**.
9. Run the guards this task can trip:
   `uv run pytest tests/tooling/dry/test_size_ratchets.py tests/test_rule_guards_drift.py tests/libs/logging/ -q`
   → expect PASS. Specifically: `test_noqa_counts_do_not_grow` (no new `# noqa`),
   `test_no_container_get_in_business_code` (the file's `container.get` count must stay
   ≤ 9 and > 0 — T5 adds none and removes none),
   `test_flow_log_events_are_paired_started_completed` (`lab_confirm_toast_shown` is a
   terminal event, not a `*_started` — it needs no pair; if the guard's shrink-only
   allowlist disagrees, rename the event rather than touch the allowlist).
10. Run: `uv run ruff check apps/lab/ libs/ && uv run mypy apps/lab/` → expect clean.
    In particular confirm `on_lab_confirm` is now 5 args (no `PLR0913`).
11. Run: `uv run pytest tests/ -q` → expect PASS.
12. Commit: `git add -A && git commit -m "fix-2 T5: the lab confirm press toasts; its deps ride one Dishka key"`

**Definition of Done**
- Pressing the lab confirm shows the brain's `[[TOAST:]]` text; with no stashed toast it
  shows «⏳ Выполняю…» / «⏳ Bajaryapman…».
- All THREE outcomes toast: the girl-topic verdict, the General-relay branch, and the
  `not body.strip()` early return.
- Exactly one `answerCallbackQuery` per press (I4) — asserted by the tests.
- `on_lab_confirm` has 5 parameters and 1 `FromDishka` dep; no `# noqa` anywhere in the
  diff.
- `apps/lab/providers/confirm_deps.py` exists and required no edit to
  `get_all_providers()` or any container-construction site.

**Risk / rollback**
Risk 1 — a missed dep rename inside `_run_lab_confirm` → `NameError` at runtime. Mitigated
by mypy (step 10) plus the three behaviour tests, which drive the real dispatcher.
Risk 2 — the new REQUEST-scope provider fails to resolve because one of the five deps is
APP-scope-only in a test container. **BLAST-GREP:** before step 8, run
`grep -rn "make_async_container\|LabConfig\]\|CandidateLabSink" tests/ | grep -i "provider\|container"`
and add `LabConfirmDepsProvider` to every container-construction site that does NOT use
`get_all_providers()` (the conduit-1b C3b precedent: two un-enumerated container test
files raised `GraphMissingFactoryError`). Every site found gets its own line in the
commit.
Rollback: `git revert` — the bundle and the toast land in ONE commit, so reverting
restores the previous (silent but working) press.

---

### T6 — Brain text converts at the relay boundary (design change 4, ledger 10 — site A)

**Files**
- `libs/telegram/markdown_html.py` (edit — add keyword-only `quote`)
- `libs/telegram/speech.py` (edit — `compose_relayed_speech`)
- `tests/libs/telegram/test_markdown_html.py` (add)
- `tests/libs/telegram/test_speech.py` (**exists** — add to it; do NOT recreate)

**Two existing tests in `test_speech.py` are this task's regression net — they MUST stay
green without edits:**
- `test_owner_format_verbatim` asserts the full string
  `"🥼 <b>Natalya Nikolayevna</b>\n\nVideo ma'lumotsiz — bunday olmang, qayta oling."`
  — it contains an Uzbek apostrophe, so it is the live proof that `quote=False` (C9) is
  the correct choice: with `quote=True` this test would break on `&#x27;`.
- `test_html_escaped_at_the_boundary` asserts `"a &lt; b &amp; c"` — still true under
  `md_to_telegram_html(…, quote=False)`, which escapes `<`, `>` and `&` regardless.
If either goes red, the `quote` threading in step 3 is wrong — fix the converter, never
these two tests.

**Interfaces**
- `md_to_telegram_html(text: str, *, quote: bool = True) -> str` — default preserves
  every existing caller byte-for-byte.
- `compose_relayed_speech(role: SpeakerRole, name: str, text: str) -> str` — signature
  unchanged; the WORDS half now goes through `md_to_telegram_html(text, quote=False)`
  instead of `html.escape(text, quote=False)`.

**TDD steps**
1. Add to `tests/libs/telegram/test_markdown_html.py`:
   ```python
   def test_quote_false_leaves_apostrophes_alone() -> None:
       """The relayed-speech path escapes with quote=False on purpose — Uzbek is
       apostrophe-heavy and &#x27; is wire noise (speech.py's own decision)."""
       assert md_to_telegram_html("ma'lumot", quote=False) == "ma'lumot"

   def test_quote_default_is_unchanged() -> None:
       assert md_to_telegram_html("ma'lumot") == "ma&#x27;lumot"

   def test_quote_false_still_escapes_angle_brackets() -> None:
       assert md_to_telegram_html("a < b", quote=False) == "a &lt; b"

   def test_link_href_is_always_attribute_escaped() -> None:
       """I5: the href stays quote=True even under quote=False."""
       out = md_to_telegram_html('[x](https://e.com/?a="b")', quote=False)
       assert 'href="https://e.com/?a=&quot;b&quot;"' in out
   ```
2. Run: `uv run pytest tests/libs/telegram/test_markdown_html.py -q` → **expect FAIL**
   (`TypeError: md_to_telegram_html() got an unexpected keyword argument 'quote'`).
3. Edit `libs/telegram/markdown_html.py`:
   ```python
   def _convert_inline(text: str, *, quote: bool) -> str:
       inline = _TOKEN.sub(_replace, _html.escape(text, quote=quote))
       return _HEADING.sub(r"<b>\1</b>", inline)


   def md_to_telegram_html(text: str, *, quote: bool = True) -> str:
       """Escape `text`, then convert the **bold** / *italic* / `code` subset,
       `#`-headings (→ bold) and scheme-whitelisted [label](url) links to
       Telegram HTML. The only tags in the result are the ones we emit, so the
       output is always valid Telegram HTML.

       `quote=False` skips `"`/`'` escaping in TEXT nodes (the href is always
       attribute-escaped) — for callers that re-post human speech, where
       `&#x27;` on every Uzbek apostrophe is noise (`libs.telegram.speech`).
       """
       parts: list[str] = []
       pos = 0
       for m in _LINK.finditer(text):
           parts.append(_convert_inline(text[pos : m.start()], quote=quote))
           href = _html.escape(m.group(2), quote=True)
           parts.append(
               f'<a href="{href}">{_convert_inline(m.group(1), quote=quote)}</a>'
           )
           pos = m.end()
       parts.append(_convert_inline(text[pos:], quote=quote))
       return "".join(parts)
   ```
   Note `_html.escape`'s own default is `quote=True`, so passing it through is exact.
4. Run the same tests → **expect PASS**.
5. Append to the existing `tests/libs/telegram/test_speech.py`:
   ```python
   def test_relayed_speech_converts_the_brains_markdown() -> None:
       """fix-2 ledger 10 (owner, live): the manager saw «Yaxshi, u kelganda
       **bu tahlilni ham topshiradi**.» — raw asterisks. Relay text is written
       by a brain, so the words half converts Markdown, never just escapes it."""
       out = compose_relayed_speech(
           SpeakerRole.LAB_OPERATOR, "ACC Lab", "Yaxshi, **topshiradi**."
       )
       assert "<b>topshiradi</b>" in out
       assert "**" not in out

   def test_relayed_speech_still_escapes_html_in_the_words() -> None:
       out = compose_relayed_speech(SpeakerRole.DOCTOR, "Наталья", "a < b & c")
       assert "a &lt; b &amp; c" in out

   def test_relayed_speech_keeps_uzbek_apostrophes_raw() -> None:
       out = compose_relayed_speech(SpeakerRole.LAB_OPERATOR, "Lab", "ma'lumot")
       assert "ma'lumot" in out

   def test_relayed_speech_still_escapes_the_name() -> None:
       out = compose_relayed_speech(SpeakerRole.NURSE, "A<b>B", "x")
       assert "<b>A&lt;b&gt;B</b>" in out
   ```
6. Run: `uv run pytest tests/libs/telegram/test_speech.py -q` → **expect FAIL** on the
   first test (`'**' in out`).
   *Red proven at Plan:* `speech.py:34` is `html.escape(text, quote=False)` — a `**`
   passes through untouched.
7. Edit `libs/telegram/speech.py`:
   ```python
   from libs.telegram.markdown_html import md_to_telegram_html
   ...
   def compose_relayed_speech(role: SpeakerRole, name: str, text: str) -> str:
       """HTML body for one relayed human message; caller sends with HTML.

       The NAME is a DB value → plain escape. The WORDS are written by a brain
       (every call site relays a brain-composed payload), so they ride the ONE
       Markdown→HTML converter — fix-2 ledger 10: escaping alone let `**bold**`
       reach the manager as literal asterisks.
       """
       # quote=False on both halves: a text node needs only < > &, and Uzbek is
       # apostrophe-heavy (ma'lumot, o'sha) — &#x27; would be noise.
       return (
           f"{SPEAKER_ICONS[role]} <b>{html.escape(name, quote=False)}</b>"
           f"\n\n{md_to_telegram_html(text, quote=False)}"
       )
   ```
8. Run: `uv run pytest tests/libs/telegram/ -q` → expect PASS.
9. Run the five call sites' own suites:
   `uv run pytest tests/apps/lab/ tests/apps/doctor/ tests/apps/potential/ -q`
   → expect PASS. Any test asserting a relayed body with a literal `*` is part of this
   task.
10. Run: `uv run pytest tests/ -q` → expect PASS.
11. Commit: `git add -A && git commit -m "fix-2 T6: relayed brain speech converts Markdown instead of leaking asterisks"`

**Definition of Done**
- `compose_relayed_speech(LAB_OPERATOR, "ACC Lab", "Yaxshi, **topshiradi**.")` contains
  `<b>topshiradi</b>` and no `**`.
- `md_to_telegram_html("ma'lumot")` is still `"ma&#x27;lumot"` (default unchanged) —
  every existing caller is byte-identical.
- The href branch is attribute-escaped under both flag values (I5).
- All five `compose_relayed_speech` call sites benefit with zero edits at the call sites.
- `test_speech.py::test_owner_format_verbatim` and `::test_html_escaped_at_the_boundary`
  are still green **unedited** — the regression net that proves `quote=False` was right.

**Risk / rollback**
Risk: a human types a literal `*` in a relayed message and gets accidental italics. The
converter's italic rule requires a matched pair on one line (`\*([^*\n]+?)\*`), so a lone
`*` stays literal; a matched pair is indistinguishable from intent. Accepted — it is the
same rule every brain reply has always ridden (`send_llm_text`).
Rollback: `git revert` restores plain escaping (and the `**` leak).

---

### T7 — Inbox item text is HTML-safe (design change 4, ledger 10 — site B)

**Files**
- `apps/potential/features/potential_pipeline/render/inbox_items.py` (edit — the text
  composition in `build_inbox_items`)
- `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_inbox.py` (add)

**Interfaces** — `InboxItem.text` keeps its type (`str`) and gains a documented
contract: **it is Telegram HTML, ready to send** (both consumers render it, C10).

**TDD steps**
1. Add to `tests/apps/.../track_b/test_inbox.py`:
   ```python
   def test_inbox_item_converts_brain_markdown() -> None:
       """fix-2 ledger 10, second site: the item text went to Telegram raw under
       the global HTML parse mode — «**bold**» stayed literal."""
       ev = _lab_message(text_ru="Yaxshi, **topshiradi**.", sender_name="Айнура")
       [item] = build_inbox_items([ev], section="analyses")
       assert "<b>topshiradi</b>" in item.text
       assert "**" not in item.text

   def test_inbox_item_escapes_html_in_the_message_and_the_name() -> None:
       """Worse than cosmetic: an unescaped `<` raised «can't parse entities»
       and the unread item never posted at all."""
       ev = _lab_message(text_ru="value < 5 & rising", sender_name="A<b>B")
       [item] = build_inbox_items([ev], section="analyses")
       assert "value &lt; 5 &amp; rising" in item.text
       assert "A&lt;b&gt;B" in item.text
   ```
   Build the events with the module's existing factory style (read the file first — it
   already constructs `CandidateEvent`s for `build_inbox_items` at :192).
2. Run: `uv run pytest tests/apps/potential/features/potential_pipeline/handlers/track_b/test_inbox.py -q`
   → **expect FAIL** on both.
   *Red proven at Plan:* `inbox_items.py:78` is `text = f"{name}:\n{body}"` over raw
   payload strings; `submenu_handler.py:454` sends it with no `parse_mode` override,
   i.e. under the bot's global HTML.
3. Edit `apps/potential/.../render/inbox_items.py` — in `build_inbox_items`, replace the
   text composition:
   ```python
       name = str(first.payload.get("sender_name") or "").strip()
       body = md_to_telegram_html(_text_of(first.payload), quote=False)
       safe_name = html.escape(name, quote=False)
       text = f"<b>{safe_name}</b>:\n{body}" if name else body
   ```
   Add `import html` and
   `from libs.telegram.markdown_html import md_to_telegram_html` at the top, and extend
   the module docstring with one line: *"`InboxItem.text` is Telegram HTML — both
   consumers render it (the item message and the dialog's seed question)."*
   Apply the same conversion to the quoted-question half (`_quoted_question`'s return is
   embedded into the item text a few lines below — read the full function and convert it
   at the same boundary, so BOTH halves are HTML).
4. Run the same tests → **expect PASS**.
5. Run: `uv run pytest tests/apps/potential/ -q` → expect PASS. Any snapshot test
   asserting the old plain-text item shape is part of this task.
6. Run: `uv run pytest tests/ -q` → expect PASS.
7. Commit: `git add -A && git commit -m "fix-2 T7: inbox items render as HTML — no raw asterisks, no parse crash"`

**Definition of Done**
- An item whose body is `Yaxshi, **topshiradi**.` renders `<b>topshiradi</b>`.
- An item whose body contains `<` posts successfully (previously
  `TelegramBadRequest: can't parse entities`).
- The sender name is bold and escaped.
- The `seed_question` path (`inbox.py:148` → `producer_dialog.py:209`) still renders —
  both halves are HTML and the message already sends under HTML.

**Risk / rollback**
Risk: phase B deletes this renderer (design §4.10) — see C8; accepted deliberately.
Rollback: `git revert`.

---

### T8 — The display-boundary guard (design change 4, the sweep half)

**Files**
- `tests/libs/telegram/test_brain_text_display_boundary.py` (**new**)

**Interfaces** — none; a drift-lock.

**TDD steps**
1. Create the guard. It has two halves: a BEHAVIOUR half (every composer that prints
   brain-authored text converts Markdown) and a SOURCE half (no new site bypasses the
   converter).
   ```python
   """fix-2 ledger 10 — the display law: brain-authored text reaches a human
   ONLY through `md_to_telegram_html` (+ `scrub_marker_fragments`). Naked `**`
   must never reach a screen, on ANY surface.

   Phase A pins the sites that exist today. Phase B's thread renderer
   (`render/thread_message.py`) joins `_COMPOSERS` when it lands.
   """
   ```
   - Behaviour half — parametrize over the live composers with one markdown probe:
     ```python
     _PROBE = "Yaxshi, **topshiradi** va *ehtiyot* bo'ling."

     _COMPOSERS: tuple[tuple[str, Callable[[str], str]], ...] = (
         (
             "compose_relayed_speech",
             lambda t: compose_relayed_speech(SpeakerRole.LAB_OPERATOR, "Lab", t),
         ),
         (
             "inbox_item",
             lambda t: build_inbox_items(
                 [_lab_message(text_ru=t)], section="analyses"
             )[0].text,
         ),
         ("send_llm_text_body", md_to_telegram_html),
     )


     @pytest.mark.parametrize(
         ("name", "compose"), _COMPOSERS, ids=[c[0] for c in _COMPOSERS]
     )
     def test_no_naked_markdown_reaches_a_human(
         name: str, compose: Callable[[str], str]
     ) -> None:
         out = compose(_PROBE)
         assert "**" not in out, name
         assert "<b>topshiradi</b>" in out, name
         assert "<i>ehtiyot</i>" in out, name
     ```
   - Source half — a grep drift-lock over the DM/relay send boundary:
     ```python
     _SEND_SITES = (
         "libs/telegram/dm_files.py",
         "apps/potential/features/potential_pipeline/handlers/track_b/submenu_handler.py",
     )


     def test_send_sites_never_compose_their_own_body() -> None:
         """These modules SEND brain text but must never build it — the body
         arrives already converted from a composer above. A new f-string body
         here is exactly how ledger 10 happened."""
         for rel in _SEND_SITES:
             src = (_ROOT / rel).read_text(encoding="utf-8")
             assert "md_to_telegram_html" not in src, (
                 f"{rel} converts inline — convert at the COMPOSER instead "
                 "(libs.telegram.speech / render.inbox_items)"
             )
     ```
     Derive `_ROOT` the way the repo's other drift-locks do (read
     `tests/test_rule_guards_drift.py` for `iter_repo_files` / `_rel` and reuse them
     rather than hand-rolling a path walk).
2. Run: `uv run pytest tests/libs/telegram/test_brain_text_display_boundary.py -q`
   → **expect PASS** (T6 + T7 already landed).
3. **Prove the guard bites** — mutation check, not optional: temporarily revert
   `libs/telegram/speech.py` to `html.escape(text, quote=False)`, re-run the guard,
   confirm it goes RED, then restore. Record the observed failure line in the commit
   message. A guard that stays green under the mutation is not a guard.
4. Run: `uv run pytest tests/ -q` → expect PASS.
5. Commit: `git add -A && git commit -m "fix-2 T8: drift-lock — no brain text reaches a human without the converter"`

**Definition of Done**
- The guard exists, is green, and was proven RED under a deliberate mutation (step 3).
- Its docstring names the phase-B renderer that must join `_COMPOSERS`.

**Risk / rollback** — test-only. `git revert`.

---

### T9 — Knowledge sync + hand-off

Phase A changes user-visible behaviour on four surfaces, so the knowledge-sync gate
(`process.md`) applies. A bare "sync the docs" step is a placeholder — the invocations
are enumerated.

**Files**
- `docs/system/apps/potential/producer-dialog.md` (T1 placeholder keyboard, T2 prompt)
- `docs/system/apps/potential/main-card.md` (T3 age line)
- `docs/system/apps/lab/general-board.md` **or** the lab dialog spec (T5 toast) — run
  `grep -rln "Подтвердить\|confirm" docs/system/apps/lab/ docs/system/libs/llm/engine/`
  and sync the file that documents the lab press; if none documents it, add the press
  toast to `docs/system/apps/lab/general-board.md`.
- `docs/system/libs/llm/engine/surfaces.md` (T1 — the placeholder contract, if it
  mentions the thinking bubble; verified by grep before editing)
- `.claude/skills/dry/cards-libs-telegram.md` — re-stamp the `libs.telegram.speech`
  card: its "**NOT for**" line currently says brain-authored text belongs to
  `md_to_telegram_html`; T6 makes the composer USE it, so the line must be rewritten,
  not left contradicting the code (`selfheal.md` ruler §2).
- `.claude/skills/dry/cards-libs-flows.md` — re-stamp the `libs.flows.group_confirm`
  card (T4: the ONE blue button now reads «✅ Подтвердить»).
- `docs/development/handoff/conveyor-2-fix-2.md` (update)
- `docs/development/backlog.md` (update the phase row)
- `docs/development/ledger.md` (the Plan step ledger — written BEFORE this task, see §8)

**Steps**
1. Invoke `harden-skill` and Read `spec-template.md` **in full**; run its self-review
   gate on each `docs/system/**` file edited above. `spec-template.md` is the right
   template for all of them — these are technical system specs, not user-behaviour
   skills (`user-template.md`) and not brains (`brain-template.md`; no `ai/**` file is
   touched in phase A).
2. Edit each doc to match the SHIPPED code; every claim carries its `file:line`.
3. Re-stamp the two dry cards with the current HEAD sha (`verified <sha>`).
4. Run `uv run pytest tests/ -q` one final time → expect PASS.
5. Run `/lint` → expect clean.
6. Invoke `dev-hand-off`; update `docs/development/handoff/conveyor-2-fix-2.md`:
   check the Execute box, set **`NEXT: Post-work`**, and carry forward the residuals
   listed in §7 below.
7. Commit: `git add -A && git commit -m "fix-2 T9: docs and dry cards synced to the shipped phase A"`

**Definition of Done**
- Every edited spec's claims are traceable to a `file:line` in the shipped code.
- Both dry cards carry a fresh `verified <sha>`.
- The hand-off's `NEXT:` reads `Post-work` and its GOTCHAS carry §7's residuals.

---

## 6. Spec-coverage map

| Requirement (design / ledger) | Task(s) |
|---|---|
| §4.1 / ledger 2 — progress bubble carries no keyboard | T1 |
| §4.1 — Cancel stays on the question + confirm keyboards | T1 (invariant I3, asserted) |
| §4.2 / ledger 4 — ONE universal bold idle prompt, RU + UZ, no quotes | T2 |
| §4.2 SCOPE GUARD — mid-flow per-action prompts untouched | T2 (DoD: `action_prompts.py` not in the diff) |
| §4.3 / ledger 7 — one confirm-button look, ✅ + word, every surface | T4 |
| §4.3 / ledger 7 — every confirm press answers with a toast | T5 |
| §4.3 — "find the silent path and close it" | T5 (C5 identifies it; all 3 outcomes) |
| §4.4 / ledger 10 — brain text reaches a human only via `md_to_telegram_html` | T6 (relay), T7 (inbox) |
| §4.4 — a guard test sweeping every site that prints brain-authored text | T8 |
| §4.14 / ledger 12 — «33 лет» → «33 года» | T3 |
| §4.14 — sweep other hardcoded age suffixes | T3 (site 2, `formatting.py:299`) |
| `process.md` knowledge-sync gate | T9 |

No orphan requirement; no orphan task (every task above maps to a row).

---

## 7. Residuals to carry into the hand-off

1. **The design's change-2 file column is wrong** (C1) — `main_card.py` /
   `analysis_templates.py` hold no idle prompt; the real target was
   `libs/templates/flows.py`. Phase B must grep-verify §4.5/§4.9/§4.10's file lists the
   same way instead of trusting them.
2. **Only 🧪 has an idle prompt** (C2) — the other three action surfaces show a mid-flow
   prompt or none. If the owner meant a prompt to APPEAR on all four, that is a new UI
   element and belongs in a design amendment, not this phase.
3. **T7's site dies in phase B** (C8) — design §4.10 replaces the inbox-item flow with
   the thread message. Phase B deletes `build_inbox_items` knowingly; T8's guard
   survives and its `_COMPOSERS` tuple must gain `render/thread_message.py`.
4. **Branch state** — this plan is authored on `worktree-fix-6-postwork`, which is 31
   commits behind `master` (all of them selfheal tooling: `git diff --name-only
   HEAD...master | grep -cE '^(apps|libs|ai)/'` → **0**, so no code this plan touches is
   stale). `docs/development/ledger.md` has diverged on both sides and will CONFLICT on
   merge — resolve by union, keeping both phases' rows.

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design change 1/2/3/4/14 has a task (§6 map); terminology
  («idle prompt», «display boundary», «thinking placeholder», «press toast») matches the
  design §4 and the code's own names (`brain_entry_prompt`, `md_to_telegram_html`,
  `_open_placeholder`, `_flash_toast`).
- [x] COMPLETENESS: PASS — §6 has no orphan in either direction; §3 clarify log closes
  C1–C12 with C12 asserting nothing is open; each task lists its failure path (T1 group
  branch, T5 three outcomes + provider-resolution failure, T6 escaping branches, T7 the
  parse-crash case).
- [x] GRANULARITY: PASS — 9 tasks, each one concern, each independently reviewable and
  rejectable; the largest (T5) is one handler + one new provider file; no placeholder
  text («TBD», «handle errors», «etc.») appears in any step.
- [x] DEPENDENCY: PASS — T1–T5 marked `[P]` and verified disjoint (files, tests and
  symbols do not overlap); T8 follows T6+T7 because it asserts their fixed behaviour;
  T9 last. No migration in this phase, so no two-deploy split is owed.
- [x] TESTABILITY: PASS — every task names its exact test file, the test body, the
  `uv run pytest …` command and the expected FAIL→PASS transition; each test pins the
  requirement it came from by ledger entry number.
- [x] FRESH-EXECUTOR: PASS — §1 briefs the stack, the read-order, the exact limit values
  (`max-args=8`, `MAX_FILE_LINES=1000`, `container.get` pin 9) and the skill trail; every
  file path is absolute-from-repo-root; every snippet is complete and ≤88 columns.
- [x] SAFETY: PASS — each task carries risk + rollback; T1 and T5 carry an explicit
  alternative path if the executor's greps disagree with this plan; no irreversible
  action (no migration, no deploy, no data write) exists in phase A.
- [N/A] RELOCATIONS: N/A — phase A moves and renames no file. The only deletion is
  `tests/libs/llm/engine/test_placeholder_markup.py`, whose symbol
  (`placeholder_markup`) was grepped repo-wide in C3 (4 hits, all inside T1's own file
  list) and whose surviving guarantee is re-homed in T1 step 6.
- [x] OBSERVABILITY: PASS — T5 adds `lab_confirm_toast_shown` at INFO with `manager_id`
  (the only new user-visible code path in the phase); T1/T2/T3/T4/T6/T7 change rendering
  inside paths that already emit their events (`brain_dialog_turn`,
  `brain_dialog_started`, `observer_confirm_keyboard_stripped`,
  `lab_general_relay_failed`) — no path loses an event, and T5 step 9 runs the pairing
  guard explicitly.
- [x] ERROR-SURFACING: PASS — no new silent path. T5's `contextlib.suppress(
  TelegramBadRequest)` is scoped to the single `cb.answer` (an expired query is routine
  and non-actionable) and does NOT wrap the commit body, whose failures keep paging via
  the existing `lab_general_relay_failed` / `logger.exception` sites. T7 removes a
  silent failure (the unescaped `<` that killed the item post). T6 keeps
  `send_llm_text`'s existing `llm_html_parse_fallback` net untouched.
- [x] GROUND-TRUTH: PASS — the §1 External-API ledger is filled for the one dep whose
  behaviour a task depends on (aiogram 3.29.1 `CallbackAnswerMiddleware`: constructor,
  call, error, retry, limits), proven by reading the INSTALLED source, not docs; no
  line is deferred and no «unverifiable-at-Plan» flag is claimed. Internal facts each
  carry their `file:line` and were read at Plan: `brain_dialog.py:695`,
  `claude_runner.py:141/223`, `flows.py:58/64/86`, `group_confirm.py:43-51`,
  `speech.py:28-35`, `markdown_html.py:52-70`, `dm_files.py:34-51`,
  `inbox_items.py:78`, `submenu_handler.py:454`, `header.py:32`, `formatting.py:299`,
  `i18n.py:46`, `lab/handlers.py:174-192/443`, `producer_dialog.py:206/493`,
  `doctor/handlers.py:196/686`, `pyproject.toml:101`, `size_ratchet.py:27`,
  `test_rule_guards_drift.py:63`.
- [x] CROSS-REFS: PASS — grepped the finished doc for every `T<N>`, `C<N>`, `§<N>` and
  `I<N>` pointer after the final numbering: tasks T1–T9 all exist and are referenced
  only where intended; C1–C12 all exist and each citation (C1 in T2/§7, C2 in T2/§7,
  C3 in T1, C5/C6 in T5, C7 in T6/T7, C8 in T7/§7, C9 in T6, C10 in T7, C11 in T3)
  matches its subject; invariants I1–I7 are each cited by the task that must preserve
  them (I1/I2/I3 → T1, I4 → T5, I5 → T6, I6 → T6/T7, I7 → T2/T3/T4).
- [x] RED-FIXTURES: PASS — every claimed-red fixture was PROVEN against the live code at
  Plan by running it, not by reading: `FlowPrompts.group_confirm_label()` →
  `'Подтвердить'` (T4 red), `FlowPrompts.brain_entry_prompt()` → the quoted hint (T2
  red), `_plural_ru(33,…)` → `'года'` vs the hardcoded `'лет'` at `header.py:32` (T3
  red), `md_to_telegram_html('… **bu tahlilni ham topshiradi**')` → `<b>…</b>` proving
  the converter works and `speech.py`'s `html.escape` therefore leaks (T6 red),
  `ruff --select PLR0913` on a 9-arg def → error (T5's constraint). T1's red is a field
  existing at `claude_runner.py:141`; T5's and T7's reds are absence-of-code, both
  verified by reading the exact handler/renderer bodies. T6's new
  `tests/libs/telegram/test_speech.py` is a new module (trivially red, exempt).
- [x] PATH-PIN: PASS — every cited path was verified to exist by an explicit `ls` at
  Plan (second pass): `tests/libs/telegram/test_markdown_html.py`,
  `tests/libs/telegram/test_speech.py`,
  `tests/apps/potential/.../render/test_header.py`,
  `tests/apps/potential/.../render/test_formatting_s18.py`,
  `tests/apps/potential/.../track_b/test_inbox.py`,
  `tests/apps/lab/features/dialog/test_lab_dialog.py`,
  `tests/apps/lab/features/dialog/test_general_relay.py`,
  `tests/libs/test_migrate_fresh_db.py`, `tests/apps/lab/test_no_direct_group_io.py`,
  `apps/lab/providers/dialog.py`, `tests/libs/templates/test_flows.py` (its `uz_lang`
  fixture confirmed at :13-19). Exactly TWO paths do not exist yet and are marked
  «created by» their task: `apps/lab/providers/confirm_deps.py` (T5) and
  `tests/libs/telegram/test_brain_text_display_boundary.py` (T8).
  **First-pass correction:** an earlier `ls … | head -20` truncated the listing and this
  plan initially recorded `test_speech.py` as missing — it EXISTS, T6 appends to it, and
  its two existing tests are now named as T6's regression net. T9's lab spec target is
  deliberately a grep-then-choose because `docs/system/apps/lab/` was listed at Plan and
  no file named the press unambiguously.
- [x] BLAST-GREP: PASS — (a) DI: T5 adds a Dishka key, so T5 risk-2 mandates the
  container-construction grep before its green run, with the conduit-1b
  `GraphMissingFactoryError` precedent cited; no hardcoded count/inventory is
  invalidated (phase A adds no migration, so
  `tests/libs/test_migrate_fresh_db.py:77`'s `assert applied == 48` is untouched —
  verified: no `db/migrations/**` file is in any task's file list; the count moves in
  phase C, which ships `unfinished_confirms`). (b) No cross-namespace FK
  migration exists in this phase. (c) No ban-/scope-list gains a member. (d) Ratchets:
  `test_noqa_counts_do_not_grow` is the reason T5 bundles instead of suppressing (the
  9-arg RED was measured), and `test_no_container_get_in_business_code`'s pin for
  `apps/lab/features/dialog/handlers.py` (9) is checked in T5 step 9 against BOTH
  failure modes (over-pin and stale-pin-at-zero). (e) Boundary guards: greppped
  `tests/` for guards over every touched package —
  `tests/libs/flows/test_group_confirm.py:30` and
  `tests/libs/flows/test_brain_dialog_observer.py:120` pin the exact confirm label
  (both named in T4), `tests/libs/flows/test_brain_dialog.py:1276` and
  `tests/libs/llm/engine/test_placeholder_markup.py` pin the placeholder markup (both
  named in T1), `tests/libs/telegram/test_dm_files.py` covers the DM composer T6 feeds
  (run in T6 step 8), `tests/apps/lab/test_no_direct_group_io.py`-class transport locks
  are untouched (T5 adds no group send — `cb.answer` is a callback answer, not a group
  message), and `tests/libs/middleware/test_content_filter_drift.py` is unaffected (no
  new `waiting_*` state).
- [x] REUSE-CATALOG: PASS — the §1 ledger names the cards read
  (`cards-libs-flows.md`, `cards-libs-telegram.md`, plus `dry-registry.md` and
  `dry-symbols/libs.md`), states the reuse for each nearest component
  (`compose_relayed_speech`, `md_to_telegram_html`, `FlowPrompts`, `_plural_ru`,
  `group_confirm_keyboard` — all reused, none duplicated), names `_RelayPress` as
  `LabConfirmDeps`'s pattern precedent with the reason it is not literally reused, and
  cites the design's 2026-07-29 probe report as covering this phase (phase A introduces
  no new component or concept, so no re-run is owed).
