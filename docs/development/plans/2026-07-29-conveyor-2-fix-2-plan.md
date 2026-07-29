# conveyor-2-fix-2 — Plan (ONE phase, changes 1–15)

Design: `docs/development/plans/2026-07-29-conveyor-2-fix-2-design.md` (READ the §3
table + §4.1–4.15 before starting). Findings ledger (owner verbatim, gitignored, MAIN
checkout): `/root/clinic-bot/others/acceptance/conveyor-2/conveyor-2-fix-2.md`.

The owner collapsed the A/B/C/D phase split into ONE phase (2026-07-29, «одной фазой»;
design § Phases). This plan covers ALL 15 changes:
- **Part I (T1–T9)** — changes 1, 2, 3, 4, 14 (the former quick-UX slice, written first
  as a standalone phase plan and kept verbatim — its tasks are unchanged).
- **Part II (T10–T23)** — changes 5–13 and 15 (correspondence threads, file links,
  badges, removals, instant ✅, brain voice + bans, the doctor screens).

Execution order: T1–T9 first (small, independent, they harden the surfaces Part II
builds on), then Part II per its own graph (§ Task graph — Part II). T9's hand-off step
is superseded — the FINAL task (T23) owns the hand-off; T9 keeps only its doc syncs.

Model note (`agent-models.md`): this plan authors brain wording verbatim (T20/T21), so
Plan AND Execute run on **Fable + xhigh**. The T20/T21 texts are owner-approved BEFORE
Execute (R1 rider) — they are presented in chat at the end of this Plan session.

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
| `telegram-features` | **read in full** (Part II re-triggered the skip) | T15's `ThreadCb` (64-byte budget, prefix uniqueness), the error matrix for T13's getFile path, `deleteMessages` ≤100 ids, rate limits. The Part-I-only skip reasons no longer hold. |
| `python-layered-architecture` | **read in full** (Part II) | T10 adds a fold (service layer), T12 a `libs/files/` service, T13 a route — layer contracts + Protocol placement applied. |
| `python-design-patterns` | **read in full** (Part II) | T10/T12 are new components — "start with functions, frozen value records" applied (`ConversationState` mirrors `FoldedStates`, not a class hierarchy). |
| `async-python-patterns` | **read in full** (Part II) | T15's debounce (named task + strong-ref set + re-arm), T19's supervised background confirm — the no-fire-and-forget rules and `add_done_callback` pattern applied. |
| `postgres-patterns` | **read in full** (Part II) | T11's migration + repo: `$1` params, `timestamptz`, FK index, narrow asyncpg catches, fresh-DB count test. |
| `redis-patterns` | **read in full** (Part II) | T12's token keys (SET+EX, SADD+EXPIRE, UNLINK-not-DEL, pipeline `transaction=False`), T15's thread-anchor hash — key naming + TTL rules applied. No stamina on local-Redis repos (`error-handling.md` §4 overrides the skill's stamina default — repo convention wins). |
| `fastapi-patterns` | **read in full** (Part II) | T13 is a `DishkaRoute` endpoint — thin route, domain-error→HTTPException, no business logic in the route. |
| `test-quality` | **read in full** (Part II) | T10's fold is real business logic — property tests (invariant: a read never resurrects; per-performer isolation) named in the task. |
| `python-performance` | **skip** | no hot path — one extra regex pass per relayed message, off the UI-blocking path. |
| `docker-patterns` / `docker-networking-images` | **skip** | no deployment/compose change. |
| `context7` | **not triggered** | no library API is being learned; the ONE external-library fact needed (aiogram's `CallbackAnswerMiddleware` semantics) was read from the INSTALLED source — see the ledger below, which is stronger than docs. |
| `tighten-types` / `try-except` | **Execute-time** | run by `dev-execute` on the code written, not read here. |

### External-API verification ledger (§3 — MANDATORY)
The phase adds **no new dependency** — every external surface below belongs to an
already-installed package and was proven against the INSTALLED source at Plan
(`inspect.signature` / source read), never from memory.

**Part II rows** (all proven 2026-07-29 by a `uv run python` probe in this repo):

| Dep | Line | Proven |
|---|---|---|
| aiogram 3.29.1 (api 10.1) — file fetch | `Bot.get_file(file_id) -> File`; `Bot.download_file(file_path, destination=None, timeout=30, chunk_size=65536, seek=True) -> BinaryIO \| None`; `Bot.download(file, destination=None, ...)`. | signatures printed from installed source. |
| aiogram — local Bot API semantics | `TelegramAPIServer(base, file, is_local, wrap_local_file)`; **the prod bot is already built with `is_local=True`** (`libs/providers/infra.py:83`), and its own comment states: *"is_local=True → get_file returns an absolute on-disk path"*. So T13's prod branch reads the returned `file_path` from DISK; the dev (cloud) branch downloads via `download_file` (≤20 MB — official FAQ, verified at Design). The repo precedent for this exact split is the LAB2b intake. | source read + `infra.py:77-83`. |
| aiogram — errors on the fetch path | `TelegramBadRequest` (bad/expired file_id → 404 to the client), `TelegramNetworkError`/`TelegramServerError` (transient → 502, no retry loop in-route — the session-level `TelegramTransientRetryMiddleware` already retries idempotent calls, and `getFile` is a read). | `telegram-features` error matrix + `transient_retry` dry card. |
| FastAPI (installed) — streaming | `StreamingResponse(content, status_code=200, headers=None, media_type=None, background=None)`; `FileResponse(path, media_type=..., headers=...)` for the on-disk prod branch. | signature printed from installed source. |
| stdlib `secrets` | `token_urlsafe(16)` → 22-char urlsafe string = 128 bits. | probe printed a sample + length. |
| redis-py (installed, already in-repo) | `SET key val EX ttl` via `set(name, value, ex=)`; `SADD`+`EXPIRE`; `UNLINK` (never `DEL` — skill §5); pipeline `transaction=False` (the repo's own `RedisPotentialSession` pattern, `redis_potential_session.py:64-67`). | skill + in-repo precedent; no new client config. |
| asyncpg (installed, already in-repo) | migration runner applies `db/migrations/{namespace}/*.sql` in filename order; namespace map `MIGRATION_NAMESPACES` (`db/migrate.py:21`); cross-namespace FK precedent EXISTS — `candidate_events` (potential namespace) already FKs `call_bot.contacts`, so `call_bot`-before-`potential` apply order is proven by every fresh test DB. | `db/migrate.py` read + `database.md` §18. |

**Part I row** (unchanged):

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

**Part II additions** (the design's own 2026-07-29 probe covers these — "the genuinely
new pieces have no catalog neighbour"; re-verified against the cards read above):
  - `libs.flows.brain_markers` + `libs.telegram.markdown_html` — **reused** (T14 thread
    lines ride the same display chain; T8's guard extends to the thread renderer).
  - `libs.telegram.speech` — **extended** (T14 adds the thread-line composers into the
    ONE relayed-speech home — its card names it the single format for re-posted human
    words; a second composer module would be the exact drift it exists to prevent).
  - `render/repost.py::_delete_then_send_persist` — **pattern reused** (T15's thread
    repost is delete-then-send-persist with a thread-anchor key instead of
    `main_msg_id`; not extracted — 2 consumers share a shape, not code, rule of three
    not met).
  - `unread_partner_message_events` (`fold.py:102`) — **generalized** (T10's fold reuses
    its watermark+item-set pass verbatim for legacy continuity).
  - `libs.flows.delivered_refs` — **composed** (T15 records the thread message so a
    native swipe-reply resolves; the degrading wrappers `record_delivered_ref` /
    `resolve_delivered_refs` are used as-is).
  - `libs.telegram.dm_files` / `media_albums` / `group_sender` — **untouched** (outbound
    file transport to groups stays; their cards' merge-barriers respected).
  - Genuinely new, no neighbour (per the design probe): `conversation_state` fold,
    `libs/files/link_tokens.py`, `libs/api/routes/files.py`, `unfinished_confirms`
    (+ repo), `render/thread_message.py`, the debounce keeper in T15.

### Out of scope for this plan
Design §7 only: Mini App chat view; native private-chat topics; general-topic
conversation HISTORY beyond the same-look thread; telephony/observer surfaces.
Plus (owner rulings in §4.15): 🤒 Лечение and everything conveyor-3 — its sub-card,
its three buttons, its flows, and the doctor-plan step launch (the KNOWN GAP stays
open by design). `ActionPrompts` mid-flow prompts stay (scope guard, §4.2).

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

**C13 — Legacy read-watermarks must keep counting (continuity).** Live girls carry
`PARTNER_MESSAGES_SEEN` events. If the new fold read only `CONVERSATION_READ`, every
already-read message would resurface as unread on ship day.
**Resolution:** the T10 fold computes each performer's watermark as
`max(legacy PARTNER_MESSAGES_SEEN pass, latest CONVERSATION_READ.up_to_event_id)` —
the legacy pass is `unread_partner_message_events`' own logic (`fold.py:102-137`),
reused verbatim. New writes stop emitting `PARTNER_MESSAGES_SEEN` (design §4.6); the
event stays readable forever (`database.md` §20 — removal needs a graceful-fallback
period, which this IS).

**C14 — Which performer owns a DOCTOR_MESSAGE.** The design wants per-performer threads
(lab / doctor_1st / doctor_2nd), but today's `DOCTOR_MESSAGE` payloads carry no doctor
attribution (verified: `_run_deliver_to_doctor` writes direction/section/text/… — no
duty; `_run_ask_doctor` buries `program` inside `question`).
**Resolution:** additive payload key `performer` ("doctor_1st"/"doctor_2nd"/"lab") on
every NEW conversation-message write (T16 stamps it in the tools + both relay paths —
the writers all KNOW the duty at write time); the fold falls back to
`question_state._performer_of`'s inference and finally to `doctor_1st` for legacy rows
(the same default `_performer_of` uses, `question_state.py:112-121`). JSONB-additive —
old readers ignore it (`database.md` §20).

**C15 — Where the thread message id lives.** Per (manager, contact, performer);
must survive restarts and join cleanups.
**Resolution:** a new Redis hash `pot:thread:{tid}:{contact_id}` (field = performer,
value = msg_id, TTL 30 d — the `pot:session` conventions, `redis_potential_session.py`),
written through `RedisPotentialSession` (new methods, T15); every posted thread message
is ALSO pushed to the `/start` cleanup list via the existing `track_cleanup_msg_id`
(`:112-118`) so /start drains it like everything else. Girl-less threads:
`pot:thread:general:{tid}` (field = performer).

**C16 — Girl-less (General) threads have no event lane.** `candidate_events.contact_id`
is NOT NULL; a girl-less lab/doctor conversation cannot fold from events (the shipped
C26 rule: a girl-less ask is deliver-only).
**Resolution (kept minimal, matching design §7's "no long history surface"):** a
girl-less thread renders the CURRENT delivery only (the relayed text + files from the
relay payload), same look and buttons; its msg_id lives in Redis (C15); [Прочитано]
deletes the message + kills its tokens — no event is written (nothing to fold);
[Ответить] opens the producer dialog with `contact_id=0` and a GENERAL-REPLY first-turn
context block carrying the relayed text — the brain's existing `general: true` tools
answer back; girl-required tools keep refusing exactly as today (`_no_contact`).

**C17 — Badge source unification without a repo-wide rename.** Every consumer reads
`unseen_lab_msgs` / `unseen_doctor_msgs` (fold → CandidateRow → PotentialCardData →
4 render sites).
**Resolution:** keep the field NAMES; change their SOURCE — `fold_card_states` computes
them from the T10 conversation fold (per-performer unseen sums: lab → `unseen_lab_msgs`;
doctor_1st + doctor_2nd → `unseen_doctor_msgs`). Zero consumer signature churn; the
badge RENDER rule changes in exactly the 2 places the design names (`list_view.py:85`
drops the `>1` special case; `sub_track_b_menu.py:114` gains the number).

**C18 — The instant-✅ restructure keeps the brain turn intact.** The owner note allows
any implementation; restructuring the brain's On-✅ tool order would be a second brain
change with its own risk.
**Resolution:** code-only. The press handler: weekday seatbelt (unchanged, it is a
REFUSAL path and must stay synchronous) → toast + strip (unchanged) → sync INSERT into
`unfinished_confirms` → **collapse the dialog into the fresh card NOW** (the existing
`_on_success` collapse machinery, minus outcome checks) + Redis `main_msg_id` binding →
supervised background task runs the UNCHANGED `confirm_turn` (outcome_ok / facts
cross-check as today); success → DELETE the row; failure → `logger.error` (pages) +
repaint the card back from fresh state. The background confirm turn must not post
«⏳ Запускаюсь…» — `SessionRoute` gains `silent: bool = False` and `_open_placeholder`
is skipped when set (T19). The startup lifespan step pages + repaints rows older than
120 s.

**C19 — `question_answer_full` dies with its last consumer.** Verified consumers:
`question_line.py` (dies whole, T18) and `idle_line.py:222` (the closed-question rung —
dies, T18). After T18 the composer has zero callers → deleted in the same task; the
templates `question_to_doctor(_days)` / `question_to_lab(_days)` likewise
(`analysis_templates.py:569-595`, `:809+`).

**C20 — "Answered counts as read" becomes CONVERSATION_READ.** The inbox reply path
writes per-item seen payloads today (`_seen_payload_for`, `inbox.py:130-140` +
`_close_answered_inbox_item`). Design §4.6: the manager's own reply = read.
**Resolution:** T16 replaces those writes with one `CONVERSATION_READ {performer,
up_to_event_id=<latest incoming event id for that performer>}` append; the granular
per-item semantics die WITH the inbox-item UI (one thread = read-all-at-once, ledger 8:
«reading one thread with several unread replies clears them all at once»).

**C21 — The "untracked kind" merge deletes NO transport tool.** Verified: `ask_lab` /
`deliver_to_topic` / `ask_doctor` / `deliver_to_doctor` all already write
LAB_MESSAGE/DOCTOR_MESSAGE events (the girl-bound branches). The split that dies is
(a) the DISPLAY split — the thread shows every message, question or not; (b) the BRAIN
framing («posts a message and forgets it», `8-producer.md:182`); (c) the girl-less
event GAP stays (C16 — deliberate). The `question` payload survives for the gate
(`question_state.py` keep-list). The ONE tool deleted is `mark_messages_seen`
(design §4.10 / grill §5.6).

**C22 — File links render from payload `file_ids`; kinds are additive.** Incoming
lab/doctor event payloads carry `file_ids` but no kinds.
**Resolution:** new writes stamp `file_kinds` (additive, same index as `file_ids`);
the renderer maps kind → «📎 фото» / «📎 документ» / «🎥 видео», legacy rows without
kinds render «📎 документ» (honest generic). Numbering per repeated kind, SPACES only
(owner: no dots).

**C23 — Debounce constant.** Grill §5.7 demands one; the design deferred the value.
**Resolution:** `THREAD_REPOST_DEBOUNCE_S = 3` (module constant in T15) — inside the
lab's own burst cadence (`topic_turns` QUIET_WINDOW precedent), far under a human's
notice. Process-local timer task per (tid, contact, performer), named, strong-ref set +
`add_done_callback` (async-python-patterns §Task Lifecycle); a burst re-arms the timer;
architecture.md allows process-local timers (single-process LOCKED, `main.md`).

**C24 — The ❓ ban gets a code seatbelt, not just brain wording.** The surface
CLAUDE.md ALREADY says «In the 🧪 producer dialog there is no icon at all: just ask» —
and the owner still saw ❓ live (ledger 6). Wording alone is proven insufficient.
**Resolution:** T21 adds a deterministic strip of a leading `❓` (+ following space)
from the reply body in `brain_dialog._turn_task_body` right after
`scrub_marker_fragments` — safe repo-wide: NO surface wants a leading ❓ (DM producer —
ledger 6; groups — f8b «questions are plain messages»). Brain wording is strengthened
too, but the guarantee is code's (the `guard_uzbek_latin` precedent: ≈1/3 failure rate
survived every prompt fix).

**C25 — The confirm-question fallback.** `_turn_task_body` falls back to
`FlowPrompts.confirm_question()` («**Подтверждаешь?**») for a marker-only confirm —
unchanged by this phase; Frame B governs the brain-COMPOSED confirm body only.

**C26 — Endpoint response shapes.** Prod (local Bot API): `get_file().file_path` is an
absolute on-disk path (infra.py:77-83) → `FileResponse(path, media_type=…, headers=…)`.
Dev (cloud): `download_file` into memory (≤20 MB by API cap) → `Response(content=…)`.
Over-cap on dev → 404 with the honest dev-degradation note logged (design §4.8).
`media_type` by kind: photo→`image/jpeg`, video→`video/mp4`, document→
`application/octet-stream`. Headers on every branch:
`Cache-Control: no-store, private`.

**C27 — New callback prefix.** `thr` for `ThreadCb` — grep-verified absent from the
repo-wide `prefix=` list at Plan (the full list was printed; `ibx` stays until T18
deletes the inbox flow). Worst packed case `thr:r:9999999:doctor_2nd` = 22 bytes ≪ 64.

**C12 → C28 — Nothing is left open.** Every entry above is resolved from the design,
the owner's chat rulings (2026-07-29), or the code. No task depends on an owner answer;
the ONE owner action this plan creates is the R1 approval of T20/T21's verbatim brain
texts, presented in chat at the end of the Plan session — Execute must not start T20/T21
without his word (every other task may proceed).

---

## 4. Task graph

**Part I (run first):**
```
T1 [P] ── placeholder keyboard removed + dead seam deleted
T2 [P] ── universal idle prompt
T3 [P] ── age plural (2 sites)
T4 [P] ── group confirm label gains ✅
T5 [P] ── lab confirm press toasts (LabConfirmDeps bundle)
T6 ────── markdown boundary: md_to_telegram_html(quote=) + compose_relayed_speech
T7 ────── markdown boundary: inbox item text
T6, T7 ─→ T8 ── display-boundary guard test
T1..T8 ─→ T9 ── knowledge-sync, Part-I slice (docs + dry cards; hand-off → T23)
```

**Part II:**
```
T10 [P] ── CONVERSATION_READ + conversation_state fold
T11 [P] ── unfinished_confirms migration + repo + provider
T12 [P] ── link_tokens service + provider
T12 ─→ T13 ── GET /files/{token} endpoint
T10, T12 ─→ T14 ── thread-message renderer (speech extension, word-links, names)
T14 ─→ T15 ── thread lifecycle: ThreadCb, Redis anchor, debounce, reposts, E2E
T15 ─→ T16 ── caller migration: performer stamps, reply=read, relays → threads,
              girl-less General threads, mark_messages_seen retired
T10 ─→ T17 ── badges: one source, one look
T15, T16 ─→ T18 ── removals: question line + expandable + idle rung + ladder re-map
                   + templates + unread_hint + inbox-item flow
T11 ─→ T19 ── instant ✅ + SessionRoute.silent + startup check
T20 [brain] ── voice principles + Frame A/B + passport rewrite (OWNER-GATED, R1)
T21 [brain] ── bans: caption-date, ❓ strip (code + wording), re-telling dies,
               ai/** drift-lock (after T16/T18 — the retired rule must be GONE first)
T15, T18 ─→ T22 ── the doctor screens lose every button (change 15)
ALL ─→ T23 ── logging registry + whole-phase knowledge sync + hand-off (NEXT: Post-work)
```
T10/T11/T12 are `[P]` — disjoint files. T20 may run any time after the owner's word;
T21 runs after T16+T18 (its grep-guard asserts the retired brain rule and tool are gone).
T22 after T15+T18 (the doctor screens must have the thread to fall back on).

Commit after each green task (pre-authorized — never ask). Every task's final step is
the full `uv run pytest tests/ -q` (testing.md §1) — narrower runs are the inner loop
only.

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
- `tests/apps/potential/features/potential_pipeline/render/test_header.py` (add — BOTH
  sites)

**Execute amendment (2026-07-29).** The plan routed the `format_card_header` test to
`test_formatting_s18.py`; reading that file showed it tests
`format_candidate_state_lines` and owns a `_row()` CandidateRow factory, no `Contact`
one — the header test would have had to import a second factory into a file about a
different function. `test_header.py` is titled *"Universal header builder tests"*,
already owns the `_contact(*, age=…)` factory `format_card_header` needs, and
`format_card_header` IS a header builder. Both age-suffix tests live there; the
production change is unchanged.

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

### T9 — Knowledge sync for the Part-I slice (docs only — the hand-off moved to T23)

The Part-I changes are user-visible, so the knowledge-sync gate (`process.md`) applies
to them as soon as they ship — do not batch them into T23 (a red Part II must not leave
Part I's docs stale). A bare "sync the docs" step is a placeholder — the invocations
are enumerated. **Steps 6–7 below (hand-off + NEXT) are SUPERSEDED by T23** — at T9,
commit the doc syncs only.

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

---

# PART II — changes 5–13, 15

Zero-context note for the executor: read design §2 (decision), §4.5–§4.15 and the
clarify log C13–C27 before T10. Every Part II task follows the same TDD discipline as
Part I; where a task creates a NEW module, the failing test is trivially red
(ImportError — exempt from the red-proof rule); where it changes EXISTING behaviour,
the red state is named with its `file:line`.

### T10 — `CONVERSATION_READ` + the conversation fold (design §4.6)

**Files**
- `apps/potential/models/enums.py` (edit — one `EventType` member)
- `apps/potential/services/track_state/conversation_state.py` (**new**)
- `apps/potential/services/track_state/fold.py` (edit — unseen counts re-sourced, C17)
- `tests/apps/potential/services/track_state/test_conversation_state.py` (**new**)

**Interfaces**
```python
class ConversationPerformer(StrEnum):  # mirrors QuestionPerformer on purpose —
    LAB = "lab"                        # separate enum: questions ≠ conversations
    DOCTOR_1ST = "doctor_1st"          # (a future performer may converse but
    DOCTOR_2ND = "doctor_2nd"          # never hold a formal question)

@dataclass(frozen=True, slots=True)
class ConversationItem:
    event_id: int
    incoming: bool            # direction != "manager"
    author_name: str          # payload sender_name, "" when absent
    text: str                 # text_ru first, text_uz fallback (the _TEXT_KEYS rule)
    file_ids: tuple[str, ...]
    file_kinds: tuple[str, ...]  # C22 — padded with "document" to len(file_ids)

@dataclass(frozen=True, slots=True)
class Conversation:
    items: tuple[ConversationItem, ...]  # id-ascending, AFTER the read watermark
    unseen_count: int                    # incoming items among them

@dataclass(frozen=True, slots=True)
class ConversationState:
    by_performer: Mapping[ConversationPerformer, Conversation]
    def for_performer(...) -> Conversation  # empty default — the QuestionState idiom

def compute_conversation_state(events: list[CandidateEvent]) -> ConversationState
```
- `EventType.CONVERSATION_READ = "conversation_read"`, payload
  `{"performer": str, "up_to_event_id": int}`.
- Performer attribution: `payload["performer"]` when present (C14); else the
  `question_state._performer_of` inference for question-bearing rows; else
  LAB_MESSAGE→LAB, DOCTOR_MESSAGE→DOCTOR_1ST (legacy default).
- Watermark per performer = max(legacy `PARTNER_MESSAGES_SEEN` pass — the EXACT
  `unread_partner_message_events` logic including per-item `seen_event_ids`, C13 —
  and the performer's latest `CONVERSATION_READ.up_to_event_id`).
- Message rows: LAB_MESSAGE (both directions, section "analyses") for LAB;
  DOCTOR_MESSAGE (both directions, section "doctor") for the doctors.

**TDD steps**
1. Write the unit tests first (new module — trivially red): a lab thread folds both
   directions in id order; `CONVERSATION_READ(performer=lab)` hides everything ≤
   up_to; a lab read leaves a doctor thread untouched (grill §5.1 — the design's own
   named failure); legacy `PARTNER_MESSAGES_SEEN` still hides its rows (C13); a
   manager-direction row never counts in `unseen_count`; file kinds pad to
   "document"; performer stamp beats inference.
2. Property tests (test-quality — this is real fold logic): with
   `st.lists` of generated message/read events — (a) invariant: adding a
   `CONVERSATION_READ` never INCREASES any `unseen_count`; (b) per-performer
   isolation: events of performer X never change performer Y's fold. Use the repo's
   `tests/strategies.py` conventions; `max_examples=50`.
3. Implement; run `uv run pytest tests/apps/potential/services/track_state/ -q` → PASS.
4. Re-source the counts (C17): `fold_card_states` computes `unseen_lab_msgs` /
   `unseen_doctor_msgs` from this fold (lab; d1+d2). RED first:
   `test_unseen_counts_come_from_the_conversation_fold` — a girl with a legacy
   watermark AND a newer `CONVERSATION_READ` shows the SMALLER unseen count on
   `FoldedStates` (today's `compute_unseen_*` ignores `CONVERSATION_READ` —
   `fold.py:140-163` — so this is red against live code).
5. Full suite → PASS. Commit:
   `git commit -m "fix-2 T10: the conversation fold — per-performer threads with one read watermark"`

**DoD** — the fold is the ONE source: `compute_unseen_lab_msgs` /
`compute_unseen_doctor_msgs` either delegate to it or are deleted with their callers
re-pointed (grep both names; `mcp_producer_tools.py:1914` still calls the lab one —
it survives until T16 retires the tool). Both property tests green at 50 examples.

**Risk / rollback** — pure fold + one enum member; `git revert`. The enum member is
additive; no consumer iterates EventType exhaustively (BLAST-GREP: run
`grep -rn "for .* in EventType\|list(EventType)" --include=*.py apps/ tests/` and add
a scoping step for any hit — none known at Plan).

---

### T11 — `unfinished_confirms`: migration + repo + provider (design §4.11)

**Files**
- `db/migrations/potential/004_unfinished_confirms.sql` (**new**)
- `apps/potential/repositories/unfinished_confirms_repo.py` (**new**)
- `apps/potential/providers/unfinished_confirms.py` (**new** — auto-discovered, DI §6)
- `tests/libs/test_migrate_fresh_db.py` (edit — the count)
- `tests/apps/potential/repositories/test_unfinished_confirms_repo.py` (**new**)

**Migration** (potential namespace applies AFTER call_bot — the `candidate_events`
cross-namespace FK precedent, External-API ledger row):
```sql
CREATE TABLE IF NOT EXISTS call_bot.unfinished_confirms (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id bigint NOT NULL
        REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    manager_id bigint NOT NULL,
    facts jsonb,
    confirm_msg_id bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_unfinished_confirms_contact
    ON call_bot.unfinished_confirms (contact_id);
CREATE INDEX IF NOT EXISTS idx_unfinished_confirms_created
    ON call_bot.unfinished_confirms (created_at);
```
(bigint/text/timestamptz per database.md §3; FK indexed per postgres-patterns §2; the
row is the owner's minimal trace — girl · action facts · confirm message id.)

**Repo** — `UnfinishedConfirmsRepo(pool)`, three methods, `$1` params only:
`insert(contact_id, manager_id, facts: dict | None, confirm_msg_id) -> int`;
`delete(row_id) -> None`; `stale(older_than_s: int) -> list[UnfinishedConfirmRow]`
(`WHERE created_at < now() - make_interval(secs => $1)`). Frozen dataclass row model.
No stamina (local-PG repo rule, error-handling.md §4).

**TDD steps**
1. Repo tests first against the real test DB (`testing.md` §11 conventions —
   per-worker DB, `cleanup_pg` FK-ordered): insert→stale(0) finds it; delete→gone;
   stale(3600) finds nothing fresh. Trivially red (no module).
2. Migration lands; **the fresh-DB count moves**: edit
   `tests/libs/test_migrate_fresh_db.py:77` → `assert applied == 49` and its comment
   (`22 call_bot + 4 potential + …`). RED first (48 ≠ 49 after adding the file —
   run the count test before editing it to watch it go red, then fix).
3. Provider: REQUEST-scope `@provide` returning the repo (mirror an existing
   `apps/potential/providers/` file); auto-discovered — zero edits elsewhere.
   BLAST-GREP (the conduit-1b C3b precedent): `grep -rn "make_async_container" tests/`
   → any container built WITHOUT `get_all_providers()` that resolves this repo gets
   the provider added; every hit is a line in the commit.
4. Full suite → PASS. Commit:
   `git commit -m "fix-2 T11: the unfinished-confirms trace — one row per ✅ in flight"`

**DoD** — fresh DB applies 49 migrations; the repo round-trips; `psql`-visible schema
matches the SQL above. **Risk** — none live until T19 wires it; `git revert` + a
follow-up migration to drop the table (never edit an applied migration, database.md §18).

---

### T12 — Temp link tokens (design §4.8, Redis half)

**Files**
- `libs/files/__init__.py`, `libs/files/link_tokens.py` (**new**)
- `libs/providers/link_tokens.py` (**new**)
- `libs/providers/__init__.py` (edit — MANUAL list, DI §6: libs providers never
  auto-register; add `LinkTokenProvider()` to `get_libs_providers`)
- `tests/libs/files/test_link_tokens.py` (**new**)

**Interfaces**
```python
@dataclass(frozen=True, slots=True)
class LinkTarget:
    file_id: str
    kind: str  # "photo" | "video" | "document"

class LinkTokenService:
    __slots__ = ("_redis",)
    async def create(self, target: LinkTarget, *, conversation_key: str) -> str
    async def resolve(self, token: str) -> LinkTarget | None
    async def kill_conversation(self, conversation_key: str) -> None
```
- `create`: `secrets.token_urlsafe(16)` (128-bit, probe-verified 22 chars);
  pipeline `transaction=False`: `SET link:{token} <json> EX 604800` (7-day safety
  TTL, design §4.8) + `SADD linkset:{conversation_key} token` +
  `EXPIRE linkset:{conversation_key} 604800`.
- `resolve`: GET + json parse; None on miss/garbage (a garbage value logs WARNING).
- `kill_conversation`: `SMEMBERS` → `UNLINK` each `link:{token}` + the set itself
  (UNLINK, never DEL — redis-patterns §5).
- `conversation_key` format: `"{tid}:{contact_id}:{performer}"`, girl-less
  `"{tid}:general:{performer}"` (C15/C16 alignment).
- Logging: `link_token_created` / `link_tokens_killed` at INFO with counts and the
  conversation_key — **never the token value** (design §4.8: not logged at INFO).

**TDD steps** — fakeredis (`FakeRedis(decode_responses=True)`, testing.md §23), new
module → trivially red: create→resolve round-trips; resolve of an unknown token →
None; kill_conversation kills every token of that key and ONLY that key; TTL is set
(assert `ttl > 0`, never sleep); token value absent from captured INFO logs
(`capture_logs`). Then the provider: APP scope (stateless over the APP Redis),
`LinkTokenProvider` added to `get_libs_providers` — RED first via a container test
asserting `LinkTokenService` resolves from the full container (mirrors the existing
libs-provider tests; find them with `grep -rn "get_libs_providers" tests/ | head`).
Full suite → PASS. Commit:
`git commit -m "fix-2 T12: temp file-link tokens — 128-bit, per-conversation, killed on read"`

**DoD** — round-trip + kill + TTL green; the provider resolves from
`make_async_container(*get_libs_providers(), …)`; no token at INFO.
**Risk** — none live until T13/T14; `git revert`.

---

### T13 — `GET /files/{token}` (design §4.8, HTTP half)

**Files**
- `libs/api/routes/files.py` (**new** — `APIRouter(route_class=DishkaRoute)`)
- `main.py` (edit — ONE line: `app.include_router(files_router)` beside the existing
  includes at `main.py:452-456`)
- `tests/libs/api/test_files_route.py` (**new**)

**Route** (fastapi-patterns Pattern 1 — thin, zero business logic):
```python
@router.get("/files/{token}")
async def serve_file(
    token: str,
    request: Request,
    links: FromDishka[LinkTokenService],
    bot: FromDishka[Bot],
) -> Response: ...
```
- Rate limit FIRST: module-level `TTLCache(maxsize=10_000, ttl=60)` keyed by client
  host, 30/min → 429 (the `webapp/error.py:18-34` pattern, verbatim shape).
- `resolve(token)` → None → 404 `detail="not_found"` (no oracle difference between
  expired and never-existed — security posture §4.8).
- `bot.get_file(target.file_id)`; **prod branch**: the session is local
  (`infra.py:83 is_local=True`) → `file.file_path` is an absolute on-disk path →
  `FileResponse(path, media_type=…, headers=_NO_STORE)`. **dev branch** (no
  `bot_api_base_url`): `bot.download_file(file.file_path)` → `Response(content=…)`;
  the branch switch reads `Settings` (the same field the infra provider reads —
  grep `bot_api_base_url` in `libs/core/config.py:46`). C26 media types.
- Errors: `TelegramBadRequest` → 404 (`from None`); `TelegramNetworkError` /
  `TelegramServerError` → 502 + `logger.error("file_link_fetch_failed", …)` (pages —
  a manager clicked a link and got nothing; error-handling.md §3). No in-route retry
  (session middleware already retries getFile — External-API ledger row).
- `_NO_STORE = {"Cache-Control": "no-store, private"}` on every 200.
- Logging: `file_link_served` INFO (kind, size when known, conversation-less — by
  token→target only, no token value).

**TDD steps** — new files → trivially red. Tests use `httpx.AsyncClient` over the app
factory with the container overridden at the two boundaries (`LinkTokenService` real
over fakeredis; `Bot` an `AsyncMock` whose `get_file` returns a `File` with a
`tmp_path` file for the prod branch / whose `download_file` returns bytes for the dev
branch — follow `tests/libs/api/` conventions if present, else the webapp route tests'
harness; find with `ls tests/libs/api/ tests/apps/call_bot/api/ 2>/dev/null`). Cases:
200 + no-store + media_type per kind (both branches); unknown token → 404; expired
(killed) token → 404; TelegramBadRequest → 404; 31st request in a minute → 429.
Full suite → PASS. Commit:
`git commit -m "fix-2 T13: /files/{token} — the thread's word-links open in the webview"`

**DoD** — both branches serve; the four failure shapes return their codes; the route
has no conditional business logic beyond branch/media dispatch.
**Risk** — a public-ish endpoint: token unguessable (128-bit), short-lived,
rate-limited, no-store, PII-free URL (grill §5.3 — all five named mitigations land
here). Rollback: `git revert` (one include line + new files).

---

### T14 — The thread-message renderer (design §4.5)

**Files**
- `libs/telegram/speech.py` (edit — the thread-line composers join the ONE
  relayed-speech home; its card is re-stamped at T23)
- `apps/potential/features/potential_pipeline/render/thread_message.py` (**new**)
- `tests/libs/telegram/test_speech.py` (add)
- `tests/apps/potential/features/potential_pipeline/render/test_thread_message.py` (**new**)

**Interfaces**
```python
# speech.py — the line format, ONE home (dry card):
def compose_thread_header(display_name: str, role_label: str) -> str
    # «💬 <b>Айнура</b> (лаборатория)» — HTML-escaped name, plain role label
def compose_thread_line(author: str | None, body_html: str) -> str
    # author None → «— Ты: {body_html}»; else «— {escaped author}: {body_html}»
    # body_html arrives ALREADY converted (md_to_telegram_html, quote=False) —
    # the composer never double-escapes (the T6/T8 display law).

# render/thread_message.py:
@dataclass(frozen=True, slots=True)
class ThreadView:
    text: str                      # full HTML body
    keyboard: InlineKeyboardMarkup # [Ответить] [Прочитано] (ThreadCb, C27)

async def build_thread_view(
    conversation: Conversation, *, performer: ConversationPerformer,
    header_name: str, role_label: str, links: LinkTokenService,
    conversation_key: str, contact_id: int,
) -> ThreadView
```
- Word-links (C22/design): per item, files render after the words as
  `<a href="{domain}/files/{token}">📎 фото</a>` — icon+word by kind, repeated kinds
  numbered («📎 фото 1  📎 фото 2  🎥 видео»), joined by TWO SPACES, no dots (owner
  verbatim). `domain` from `Settings.domain` (config.py:79). Tokens minted via
  `links.create(...)` per render (a repost re-mints; [Прочитано] kills the set).
- Header names, never invented (design §4.5): lab → the LAB's `cfg.name`
  (`lab_partner_operators` has no per-operator name column — migration 019 comment at
  `lab/handlers.py:442` — so the LAB name is the registry name, fallback
  «Лаборатория»); doctors → `ProducerStateSource`'s doctor registry names (the fix-6
  T5c `doctor_names()` seam, `producer_state.py:61-72`), fallback «Врач». Role labels
  bilingual via `_t`: (лаборатория/laboratoriya · врач/shifokor). Counterpart lines
  are signed by the ITEM's own `author_name` (the real speaker: «— Гульнора
  (медсестра): …» arrives as sender_name on the relay event); manager lines are
  «— Ты:».
- Keyboard: `ThreadCb(prefix="thr")` `{act: "r"|"k", cid: int, perf: str}`; labels
  `_t(ru="Ответить", uz="Javob berish")` / `_t(ru="Прочитано", uz="O'qildi")` in a
  per-feature templates home (`templates/thread_templates.py`, new, UZ-branch test —
  templates.md §11).

**TDD steps** — new modules → trivially red. Unit tests: header shapes (named + the
two fallbacks); «— Ты:» vs signed lines; chronological order; markdown in a
counterpart line converts (`**bold**` → `<b>` — the T8 law; add the thread composer to
T8's `_COMPOSERS` tuple in THIS task, its docstring already reserves the slot); the
file row shapes (single, numbered same-kind, mixed, legacy kind-less → «📎 документ»);
link href carries the token; SPACES-only separator (assert no `.` between links).
UZ branch test for the two labels + role labels. Full suite → PASS. Commit:
`git commit -m "fix-2 T14: the thread message — one conversation surface, word-links and real names"`

**DoD** — the owner's mock renders byte-shape-identically (ledger 8 example):
header + chronological lines + `[Ответить] [Прочитано]`; T8's guard now covers the
thread composer. **Risk** — render-only until T15 wires it; `git revert`.

---

### T15 — Thread lifecycle: post, repost, read, reply, debounce (design §4.5)

**Files**
- `apps/potential/features/potential_pipeline/handlers/track_b/thread.py` (**new** —
  the ThreadCb router + the posting/repost helpers; registered in
  `handlers/__init__.py::register_all` beside the inbox router)
- `apps/potential/repositories/redis_potential_session.py` (edit — thread-anchor
  methods, C15)
- `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_thread.py`
  (**new**)
- `tests/apps/potential/scenarios/test_thread_e2e.py` (**new**)

**Behaviour (each a test)**
1. **Card open draws the thread fresh, exactly one copy** (ledger 9's cure): opening
   a girl's card/submenu calls `post_thread_fresh(...)` per performer with a
   non-empty current conversation — delete the old anchor (Redis hash, C15) +
   `bot.delete_messages`, send the new view, persist the anchor, push to the /start
   cleanup list (`track_cleanup_msg_id`). The `_delete_then_send_persist` shape
   (repost.py:35-64) — reused as a pattern, thread-anchor instead of `main_msg_id`.
2. **[Прочитано]** (`act="k"`): append `CONVERSATION_READ {performer,
   up_to_event_id=max incoming id}` via `EventWriter`; delete the thread message;
   `links.kill_conversation(key)`; clear the anchor. Toast «Прочитано»/«O'qildi».
   INFO `conversation_read` (manager_id, contact_id, performer, up_to).
3. **[Ответить]** (`act="r"`): resolve the newest incoming item's
   `topic_message_id` as the anchor and enter the producer dialog exactly as the
   inbox reply does today (`inbox.py:146-179` — `enter_producer_dialog(...,
   reply_to_message_id=anchor)`); the thread message stays on screen (it reposts on
   the next incoming reply).
4. **Incoming reply while her card is open** → repost to the bottom with full history
   (delete-then-send), through the **debounce** (C23): `schedule_thread_repost(tid,
   contact_id, performer)` arms/extends a 3 s named task (strong-ref set +
   `add_done_callback`); a 5-message burst = ONE repost (grill §5.7).
5. **Reply while elsewhere** → badges only (the fold already counts it): the repost
   helper checks `RedisPotentialSession.get_ui_state(tid)["opened_contact_id"]` ==
   the girl — else no post.
6. **Native swipe-reply** on the thread message = [Ответить] (design: an EQUAL
   explicit binding): record the posted thread message in `delivered_refs`
   (`record_delivered_ref`, kind `manager_msg`, ref `{contact_id, performer}`) so the
   producer dialog's message handler can resolve a `msg.reply_to_message` into the
   same anchor — ONE `resolve_delivered_refs` call in `on_dialog_input` where
   `msg.reply_to_message` is present.

**TDD steps** — handler tests through the real dispatcher (MockTelegramBot harness);
E2E: lab reply lands (seed a LAB_MESSAGE event) → open card → thread posts → click
[Прочитано] → message deleted + `CONVERSATION_READ` in DB + badge drops to zero.
Debounce test: `asyncio` — two schedules within the window produce one post (no
sleeps beyond the 3 s constant patched to 0.05 in tests via monkeypatch of the module
constant). New-module reds are trivial; behaviour 5's red is meaningless pre-wire (new
path). Add the new fire-and-forget poster to `_drain_all_renders`
(`tests/mock_server/client.py` — testing.md §21, MANDATORY: no auto-discovery).
Full suite → PASS. Commit:
`git commit -m "fix-2 T15: the thread lives — one copy on screen, read kills it, bursts debounce"`

**DoD** — the ledger-9 repro is dead: open → back → open collects ONE copy (E2E
asserts message count); [Прочитано] leaves no thread message, no live tokens, zero
unseen. **Risk** — the delete+send pair can race a simultaneous [Прочитано]; both
paths clear the same anchor field and deletes suppress `TelegramBadRequest`
(`_TG_ERRORS` precedent) — idempotent by construction. Rollback per-task revert.

---

### T16 — One conversation shape: writers stamp, reply = read, relays repost (design §4.7)

**Files**
- `apps/potential/mcp_producer_tools.py` (edit — 4 writers + tool retirement)
- `apps/potential/features/potential_pipeline/handlers/track_b/inbox.py` (edit —
  reply path re-pointed; the item flow itself dies in T18)
- `apps/doctor/services/relay_executor.py` (edit — `_deliver_manager`)
- `apps/lab/features/dialog/handlers.py` (edit — `_general_relay_body`,
  `_ManagerTarget` branch)
- the girl-bound incoming writers (grep at Execute:
  `grep -rn "LAB_MESSAGE\|DOCTOR_MESSAGE" --include=*.py apps/ | grep -v test | grep append` —
  every writer found gets the stamp; the design's §4.7 caller map names the known
  four, the grep is the belt per the hand-off's own self-review)
- `tests/…` mirrors per edited module

**Steps**
1. **Performer + kinds stamps (C14/C22):** every conversation-message `append` gains
   `"performer": …` and `"file_kinds": […]`. RED: T10's
   `test_performer_stamp_beats_inference` plus one writer test per tool asserting the
   payload keys (extend the existing tool tests — find them:
   `grep -rln "deliver_to_doctor\|ask_lab" tests/apps/potential/`).
2. **Reply = read (C20):** `deliver_to_doctor` / `ask_doctor` / `ask_lab` /
   `deliver_to_topic` (girl-bound branch) append `CONVERSATION_READ` for their
   performer after the message event; `_close_answered_inbox_item`'s per-item seen
   write is REPLACED by it. RED: a tool test — after a reply, the performer's
   `unseen_count` is 0 even though older incoming rows existed.
3. **Doctor relay → thread (design §4.7):** `RelayExecutor._deliver_manager` still
   sends the named DM? NO — it now (a) writes the DOCTOR_MESSAGE event (it already
   rides the doctor sink path — verify at Execute with
   `grep -n "DOCTOR_MESSAGE" apps/doctor/ apps/potential/adapters/ -r`; the event IS
   the thread content) and (b) calls the T15 repost scheduler instead of
   `send_named_dm` — the manager sees the THREAD, not a bare DM. The lab General
   `_ManagerTarget` branch likewise → the girl-less thread (C16). `send_named_dm`
   itself STAYS (its card: the doctor-group and other consumers).
4. **`mark_messages_seen` retired (C21/grill §5.6):** delete `_run_mark_messages_seen`
   + its `register()` entry + schema; the brain half dies in T21 (T16 must land
   FIRST — the tool must be gone before the rule that names it). RED: the tool-
   registry test enumerating producer tools (find:
   `grep -rn "mark_messages_seen" tests/` — every hit is a repoint in THIS task).
5. Full suite → PASS. Commit:
   `git commit -m "fix-2 T16: one conversation shape — writers stamp, a reply reads, relays repost the thread"`

**DoD** — a doctor's relay reaches the manager ONLY as a thread repost; every new
conversation event carries `performer`; `grep -rn "mark_messages_seen" apps/ libs/`
→ zero hits (ai/** hits die in T21).
**Risk** — the §4.7 caller-map miss (grill §5.5): the step-1 grep IS the mitigation —
every `append(` of the two event types found repo-wide gets the stamp, not just the
named four. Rollback: revert; the stamps are additive so a partial revert cannot
corrupt readers.

---

### T17 — Badges: one source, one look (design §4.9)

**Files**
- `apps/potential/features/potential_pipeline/render/list_view.py` (edit — :82-85)
- `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py` (edit — :114)
- tests beside each (add) — `tests/…/render/test_badges.py` exists (listed at Plan) —
  extend it.

**Steps** — RED first against live code:
- `list_view.py:85` shows bare ` 💬` for exactly 1 unread (`unseen > 1` special case)
  → ALWAYS ` 💬{n}` (test: unseen=1 → `💬1`).
- `sub_track_b_menu.py:114` shows numberless ` 💬` on the analyses button → ` 💬{n}`.
- The tab row (`main_keyboard.py:78`) and card tab (`render/main_card.py:63`) are
  ALREADY numbered — pin both with a test if `test_badges.py` doesn't (read it first).
- Decrement/zero behaviour needs no new code — the counts re-sourced in T10 (C17)
  already drop per read and hide at zero (`unseen > 0` guards); the E2E in T15
  asserts the live decrement.
Full suite → PASS. Commit:
`git commit -m "fix-2 T17: 💬N everywhere — always with the number, one counting source"`

**DoD** — all four sites show `💬{n}`; zero → no icon; one source (the T10 fold).
**Risk** — cosmetic; `git revert`.

---

### T18 — Removals: the question surface dies (design §4.10, ledger 11)

**Files** (deletions + call-site repoints; every path pinned at Plan)
- DELETE `render/question_line.py` (whole file).
- `render/track_line.py` (edit — the question block at :175-182, incl. the lazy
  import).
- `render/track_b_stage_view.py` (edit — the question-winner branch in
  `build_b_winner_line` at :90-108 + the `question_state` imports).
- `apps/potential/services/track_state/priority.py` (edit — the question rung in the
  ladder; grep `question` in the file at Execute and remove its ranking arm — the
  fix-5 T11 «ladder already put it at its performer's rung» comment names it).
- `render/idle_line.py` (edit — the closed-question rung at :212-230 region + the
  imports at :17, :25-28).
- `templates/analysis_templates.py` (edit — DELETE `question_to_doctor(_days)` /
  `question_to_lab(_days)` (:569-595), `question_answer_full` (:809+ — C19), and
  `unread_hint` (:539-545, design §4.9 — its caller is `producer_dialog.py:222`,
  delete the hint block there too: the unread hint above the invitation dies with
  the re-telling world).
- The inbox-item flow dies (design §4.10): DELETE `render/inbox_items.py` +
  `_send_inbox_items` (`submenu_handler.py:424-460`) + its call sites (:163, :235) +
  the `InboxCb` handlers in `inbox.py` EXCEPT the reply-entry logic T15/T16
  re-pointed into the thread router (move what survives into
  `handlers/track_b/thread.py`; delete `inbox.py` when empty).
- Tests: every test file pinning the deleted surfaces — enumerate at Execute with
  `grep -rln "build_question_line\|question_to_doctor\|question_to_lab\|question_answer_full\|build_inbox_items\|InboxCb\|unread_hint" tests/`
  — each hit is DELETED (surface gone) or REWRITTEN (asserts the new absence);
  T8's `_COMPOSERS` loses the `inbox_item` entry (renderer deleted — T14 already
  added the thread composer that replaces it).

**RED first:** a card-render test asserting NO question line renders for a girl with
an open question (red against live code — `track_line.py:178` appends it today), and
the list-ladder test: a ladder-winning open question renders the PERFORMER'S OWN
stage line instead (re-map, grill §5.10 — not a bare delete: `build_b_winner_line`
falls through to the `group_for_track` arm).
Then delete; run the enumerated test sweep; full suite → PASS. Commit:
`git commit -m "fix-2 T18: the question line, its expandable and the inbox items are gone — the thread is the surface"`

**DoD** — `grep -rn "question_line\|question_answer_full\|build_inbox_items" apps/ libs/`
→ zero; `question_state.py` itself UNTOUCHED (`git diff --stat` proves it — the
keep-list: gates + Q↔A pairing + brain STATE, design §4.6/§4.10).
**Risk** — the ladder re-map is the subtle half; its dedicated RED test pins it.
`git revert` restores the whole surface.

---

### T19 — Instant ✅ (design §4.11, C18)

**Files**
- `libs/llm/engine/claude_runner.py` (edit — `SessionRoute.silent: bool = False`;
  `run_once` skips `_open_placeholder` when set)
- `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
  (edit — `on_confirm` restructured per C18)
- `main.py` (edit — one lifespan step AFTER `run_migrations` (`main.py:248`; boot
  order per `main.md`): `page_stale_confirms(container)` — select stale(120) → per
  row `logger.error("unfinished_confirm_stale", …)` (pages) + repaint that girl's
  card back via the card fetcher + `main_msg_id`)
- `tests/libs/llm/engine/` (add — the silent route), producer-dialog tests +
  a scenario test (add)

**TDD steps**
1. `SessionRoute.silent` — RED: `test_a_silent_route_posts_no_placeholder` (DM
   chat_id>0, `silent=True` → `bot.send_message` never awaited for the placeholder).
   Implement (one guard in `run_once` before `_open_placeholder`). The kw_only
   dataclass gains a field — additive, no caller changes.
2. `on_confirm` restructure — RED (behavioural, against live code): a dispatcher test
   clicking ✅ with a stubbed `confirm_turn` that BLOCKS on an event — assert the
   card redraw happened BEFORE the brain turn resolved (today it happens inside
   `_on_success` after the turn — `producer_dialog.py:545-620`). New order (C18):
   seatbelt → toast+strip → `repo.insert(...)` (sync — its failure ABORTS the
   instant path and falls back to today's awaited flow: the net must never make ✅
   less safe than before) → collapse-to-card + `save_main_msg_id` → supervised
   background task (named, strong-ref set, `add_done_callback` logging — the
   `fire_and_forget_*` house pattern) runs `confirm_turn(deps, …,
   route silent)` with `on_success` reduced to the facts cross-check + row DELETE,
   and a failure branch: `logger.error` (pages) + repaint back + row DELETE (the row
   exists to survive the CRASH window — a handled failure needs no leftover row).
3. Startup check — RED: seed a stale row in the test DB, run the lifespan step,
   assert the page log + the repaint call; a fresh row unpaged.
4. Double-✅: the instant strip already kills the button (Part-I world); assert a
   second click while background runs is a no-op (state already `committing`).
5. Full suite → PASS. Commit:
   `git commit -m "fix-2 T19: ✅ answers instantly — the card first, the work behind, one row of truth in Postgres"`

**DoD** — press-to-card-redraw < 500 ms in the scenario test (architecture.md UI
budget; assert ordering, not wall-clock); a killed process between INSERT and DELETE
pages on the next boot and repaints; `«⏳ Запускаюсь…»` never appears on the ✅ path
(assert placeholder absent). **Risk** — the biggest task; the fallback in step 2
(insert-failure → old awaited flow) caps the blast radius. Rollback: `git revert`
restores the awaited confirm wholesale.

---

### T20 — Brain: the human voice (design §4.12, ledger 1) — **OWNER-GATED (R1)**

**Files** — `ai/surfaces/potential-normalizer/CLAUDE.md` (new «Voice with the
manager» section) · `.claude/rules/8-producer.md` («Reading a passport» rewrite,
«The fact-sheet on every confirm» rewrite, «Identity» silence line). Calibration
examples from the ledger are NEVER transferred (R1) — the plan's own examples below
are freshly composed.

**Verbatim text** (English — brains are English-only; owner approves BEFORE Execute):

CLAUDE.md, new section after «## Output discipline»:
```markdown
## Voice with the manager (the 🧪 dialog)

You are a colleague, not a terminal. Seven rules govern every dialog reply:
1. Outcome first, then the next question. One to three short sentences.
2. Reading a document, say out loud only the name and the date of birth — that is
   how the manager sees you read the right girl. Passport number, MRZ, validity,
   document type are never spoken; the code saves them to the card.
3. A technical detail is spoken only when it IS the reason: expired → the expiry
   date; forged → what does not match, in one sentence.
4. No internal kitchen: card numbers, "I'll create a new one", check reports —
   never spoken. A check that found nothing is silence, not a report.
5. Say only what you actually know, and only what the manager needs. A base match
   is a human fact: she was here before; who worked with her — when you truly
   know it.
6. An inexact match → one simple question: is this the same girl? No forks, no
   "if yes… if no…" — after the answer, do the right thing yourself, silently.
7. Never volunteer references nobody asked for: age blocks, caption translations,
   transliteration remarks. (When the manager ASKS for something a block forbids,
   the «Age & program blocks» rule still answers early — that is an answer, not a
   volunteered reference.)

These rules govern DIALOG replies. Normalized card records keep their own
formatting rules. The confirm frame stays — one human sentence (see the
producer's confirm rule).
<example>
Manager sends a passport photo of a new girl. Reply: "Норматова Дилноза,
14.03.1996 — у нас её раньше не было. На какой день записать?"
</example>
<example>
The document is expired. Reply: "Паспорт просрочен — действие закончилось
02.11.2025. С таким документом отправить её не могу."
</example>
```

8-producer.md, «Reading a passport», the presentation sentence REPLACED (the read/
authenticity halves stay):
```markdown
A photo arrives as `[файл получен: …]` (a marker the code injects verbatim — an
interface token, not prose) — call `read_file`. Out loud, name ONLY who you read:
the surname, the given name and the date of birth, in prose — the code saves every
other extracted field to the card silently (the «Voice with the manager» rules).
The document's authenticity and its dates are the shared passport-authenticity
rule: the `date_checks` block arrives computed in the read_file result — state the
facts from there and do no date arithmetic of your own. An unreadable or
non-passport file on this surface → say what you saw and ask for the passport (the
file is already captured regardless — never ask to resend for storage reasons).
```

8-producer.md, «The fact-sheet on every confirm» → retitled «The confirm — one
human sentence»:
```markdown
## The confirm — one human sentence
Every dispatch/reschedule confirm is ONE plain sentence that carries exactly the
three pre-commit facts: the program, the lab, and the date WITH its weekday
(weekday first, then day and month, in the manager's language) — then the confirm
frame's markers. These three are always spoken; dumping anything else is
forbidden. A material caveat the manager just gave (a no-show, a refusal, an MRZ
warning) may ride as ONE extra short sentence — logistics trivia never.
On the same confirm include one
`[[FACTS: {"appointment_date": "YYYY-MM-DD", "lab_id": N, "program": "…"}]]`
line — exactly these keys; the code cross-checks the committed send against it and
refuses a mismatch.
<example>
"Отправляю Норматову Дилнозу как сурмаму в Lab A во вторник, 4 августа —
подтверди?"
</example>
```

8-producer.md, «Identity — after every successful passport read», append:
```markdown
A search that found nothing is SILENT — no «no matches» report, no base-check
narration; simply continue (the voice rule: a check that found nothing is
silence).
```

8-producer.md, «Identity confrontation — screen B» — the confrontation sentence
REPLACED (found by the owner-conditioned contradiction sweep 2026-07-29: the card-№
and phone dump violate voice principles 4 and 6; the ladder mechanics stay):
```markdown
When `search_identity` returns a candidate that is not an exact match, confront
the way a person would — in one message: the matched card's passport photo via
`[[PHOTO: <file_id>]]` when the result carries one, then ONE plain sentence
naming what matched and what differs (the date of birth, the passport, the name
spelling) and who worked with her before, when you truly know it. No card
numbers, no phone dumps, no internal labels. Then the one question: is this the
same girl?
```
(The rest of the section — what a «yes» / «no» / «wait» records, the pending
reminder — is byte-untouched.)

8-producer.md, «The lab note», the first sentence's styling half REPLACED (same
sweep — ledger 6 bans icons on questions/offers):
```markdown
Offer the lab note plainly, as one optional sentence — never as a blocking
question, never with an icon, and always last, after the mandatory gaps (offer
it as skippable: anything to pass to the lab about her, or skip).
```

**Steps** — owner approves the texts (chat, R1) → apply verbatim → R2 rider: re-read
the WHOLE bundle for contradictions with the new sections (the known one is
pre-fixed: «present every field» is the rewrite target — ledger 1's note; sweep
`3-examples.md` for confirm-shaped examples contradicting Frame B — its current
examples are normalization-record ones, Frame A, untouched by design). Polygon note:
probes for these principles live in the Конвейер-5 case bank per the standing owner
rule — no probe authored here. Then the guard: extend the T21 grep-guard file with
`test_producer_confirm_rule_names_the_three_facts` (greps 8-producer.md for the
`[[FACTS:` contract line — wording-drift tripwire). Full suite → PASS. Commit:
`git commit -m "fix-2 T20: the producer speaks like a colleague — outcome first, name and birth date only"`

**DoD** — the four texts land byte-identical to the owner-approved versions; the
ledger's calibration examples appear NOWHERE in `ai/**`
(`grep -rn "Сартбаева\|SARTBAYEVA" ai/` → zero).
**Risk** — brain behaviour shifts are validated live at Конвейер-5; rollback is
`git revert` of the bundle edit.

---

### T21 — Brain bans + the ai/** drift-lock (design §4.13, ledger 3/6)

**Files** — `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` ·
`libs/flows/brain_dialog.py` (the ❓ strip, C24) · **new**
`tests/test_brain_rules_drift.py` · tests for the strip.

**Verbatim brain texts** (owner approves with T20's):

8-producer.md, «Appointment date», append after the calendar-strip paragraph:
```markdown
The date comes ONLY from the manager's own words in this dialog. A caption baked
into a photo, a file name, anything printed inside a document NEVER sets the
date — at most mention that you saw it. No date from the manager → ask.
```

8-producer.md, DELETE the whole «Unread lab messages — first duty» section; in its
place, under «An active send — conduct it, no buttons», append one bullet:
```markdown
- **Unread correspondence** — you see it in STATE and HISTORY; never recite it
  unprompted and never mark it read yourself. Reading belongs to the manager's
  [Прочитано] on the thread; discuss a message only when she asks about it.
```

8-producer.md, «A question for the LAB that needs an answer», the first sentence
REPLACED: `deliver_to_topic` and `ask_lab` both land in the SAME conversation the
manager sees as one thread; the difference is only whether the card TRACKS the
question until the lab answers (`ask_lab`) or not (`deliver_to_topic`). (Kills the
«posts a message and forgets it» no-trace framing — C21.)

`9-responsibility-map.md`, the Analyses and Doctor rows' stale facts updated to the
thread world (same sweep — a responsibility map that describes the dead inbox is a
LIE the brain will repeat to the manager): «deliver each result back into her card»
/ «carry the answer into her card inbox» → the conveyor delivers each answer as the
THREAD message under her card; «light the 💬 badge» stays; reading belongs to the
manager's [Прочитано] on the thread — the brain never marks anything read (the
retired `mark_messages_seen` line in the map, if present after T16, dies here).

**Code seatbelt (C24):** in `_turn_task_body`, after `scrub_marker_fragments`:
```python
    # fix-2 ledger 6: the ❓ era is over on EVERY surface — a question is plain
    # human text. Deterministic (the guard_uzbek_latin precedent: wording alone
    # failed live).
    if body.lstrip().startswith("❓"):
        body = body.lstrip().removeprefix("❓").lstrip()
        logger.info("brain_dialog_question_icon_stripped", **log_extra)
```
RED: `test_a_leading_question_icon_never_reaches_the_screen` — stub `run_once` to
return `"❓ Зачем ей АМГ?"`, assert the sent text starts with `Зачем`.
`brain_dialog.py` is under the 1000-line cap watch — this adds ~6 lines to a
992-line file; if the cap trips, house the helper in `brain_markers.py` (its scrub
family) instead.

**The drift-lock** (`tests/test_brain_rules_drift.py`, design §4.7):
- `test_no_brain_rule_instructs_a_no_trace_delivery` — greps `ai/**/*.md` for
  "forgets it" / "no event" / "не отслеживается" — zero hits;
- `test_no_brain_rule_names_the_retired_tool` — `mark_messages_seen` absent from
  `ai/**` (RED before this task's edits — `8-producer.md:244` names it today; T16
  already deleted the tool, this deletes the words);
- `test_no_calibration_verbatims_in_the_brain` — the ledger's example names absent
  (T20 DoD, mechanized).
Full suite → PASS. Commit:
`git commit -m "fix-2 T21: the brain bans — no caption dates, no ❓, no re-telling; the grep-guard watches"`

**DoD** — the three greps green; the strip test green; the deleted section gone.
**Risk** — low; texts owner-approved; `git revert`.

---

### T22 — The doctor screens lose every button (design §4.15, change 15)

**Files** (the §4.15 lists, pinned at Plan)
- DELETE: `render/sub_doctor_1st.py`, `render/sub_donor_verdict.py`,
  `handlers/track_b/verdict_ok.py`, `verdict_rejected_flow.py`,
  `donor_verdict_ok.py`, `donor_verdict_rejected_flow.py`,
  `doctor_reschedule_flow.py`, `doctor_1st_entry_picker.py`,
  `doctor_2nd_entry_picker.py`; their `SubDoctor1stTemplates` /
  `SubDonorVerdictTemplates` button methods; their `TrackBSubAction` members.
- `verdict_treatment_flow.py` — **entry filter ONLY** (`:154`,
  `TrackBSub.filter(F.action == VERDICT_TREATMENT)`); `enter_conveyor_treatment`
  (`:98`) and its `submenu_handler.py:306` caller SURVIVE (the two-doors rule,
  §4.15 — deleting the file breaks 🤒).
- `submenu_handler.py` — the 🥼/🥼🥼 branches (`on_doctor_1st_stage` :175-248, the
  doctor-2nd twin) become: fetch card → `enter_producer_dialog(...)` (the 🧪 branch's
  exact shape at :159-172, minus `_send_inbox_items` which died in T18). EMPTY,
  ACTIVE, awaiting — ALL enter the dialog (the 1c §4.4 precedent).
- UNTOUCHED (ruling 3): `render/sub_treatment.py`, `treatment_done_picker.py`,
  `treatment_prolong_flow.py`, `treatment_cancel_flow.py`.

**BLAST-GREP (each hit = a step in this task, run before coding):**
`grep -rln "sub_doctor_1st\|sub_donor_verdict\|VERDICT_OK\|VERDICT_REJECTED\|DONOR_OK\|DONOR_REJECTED\|DOCTOR1_RESCHEDULE\|doctor_1st_entry_picker\|doctor_2nd_entry_picker" apps/ tests/`
— known at Plan: the cancel-handler drift-lock `_SCOPE` tuple
(`test_cancel_handlers_have_state_filter.py` — deleted flows leave the tuple), the
content-filter drift-lock (deleted `waiting_*` states leave the walk — it asserts
registration per existing state, so deletions self-heal, verify), E2E scenarios
driving the deleted buttons (`tests/apps/potential/scenarios/` — each becomes a
thread/dialog-era test or is deleted with its surface), `card.py` dispatch arms.

**RED first:** a dispatcher test — pressing 🥼 1-й врач on an ACTIVE doctor girl
enters `BrainDialogSG.in_dialog` (red today: it renders the sub-card,
`submenu_handler.py:224-235`). And the KNOWN-GAP pin:
`test_doctor_plan_treatment_step_stays_unlaunched` — a girl with a doctor plan step
`treatment` has NO manager-side launcher; the test's docstring cites §4.15 KNOWN GAP
+ `feedback_conveyor_no_interim_stubs` so no later session "fixes" it with a stub.
Full suite → PASS. Commit:
`git commit -m "fix-2 T22: the doctor screens are conversations now — every button but Назад is gone"`

**DoD** — 🥼/🥼🥼 press → brain dialog, ◀ the only button anywhere on those
surfaces; 🤒 byte-identical (`git diff --stat` shows no sub_treatment/treatment_*
edits beyond the entry-filter line); the import-tree guard green
(`test_import_tree_integrity.py`).
**Risk** — deleting flows with registered states/routes: the BLAST-GREP enumerates;
pytest + the drift-locks catch stragglers. Rollback: `git revert` restores the
buttons wholesale.

---

### T23 — Whole-phase knowledge sync + hand-off

**Files** — `docs/system/apps/potential/`: `producer-dialog.md` (threads, instant ✅,
voice), `track-b.md` (doctor screens, question-surface removal), `lab-receive.md`
(thread delivery), `events-catalog.md` (+`CONVERSATION_READ`, +`performer`/
`file_kinds` keys, `PARTNER_MESSAGES_SEEN` legacy note), `redis-keys.md`
(+`pot:thread:*`, +`link:*`/`linkset:*`), `db-schema.md` (+`unfinished_confirms`),
`main-card.md` + `list.md` (badges, no question line), `logging-events.md` (every
new event: `conversation_read`, `thread_reposted`, `file_link_served`,
`link_token_created`, `link_tokens_killed`, `unfinished_confirm_stale`,
`brain_dialog_question_icon_stripped`, `lab_confirm_toast_shown` — logging.md §8);
`docs/system/apps/doctor/observer.md` + `docs/system/apps/lab/general-board.md`
(relay → thread); dry cards: `cards-libs-telegram.md` (`speech` — thread composers;
T6's rewrite), `cards-libs-flows.md` (`group_confirm` label), NEW cards for
`link_tokens` + `conversation_state` (the dry skill's card template); re-stamp every
touched card `verified <sha>`.

**Steps** — invoke `harden-skill`, Read `spec-template.md` in full, run its
self-review gate per edited spec (they are technical specs; no `user-template` /
`brain-template` file is touched — the brain CHANGES were T20/T21, and their home
doc is the bundle itself). Then `/lint` → clean; `uv run pytest tests/ -q` → PASS
(the phase's final full-suite evidence). Then `dev-hand-off`: tick Execute with the
last work-commit hash, set **NEXT: Post-work**, refresh NOT-DONE (the KNOWN GAP line
carries forward) + Self-review; sync the backlog row. Commit:
`git commit -m "fix-2 T23: docs, cards and registry synced — the phase is on the record"`

**DoD** — every claim in the edited specs carries a `file:line`; the logging
registry names every event the phase added; the hand-off's NEXT reads Post-work.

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
| §4.5 / ledger 8 — the thread message (header, names, «— Ты:», word-links, buttons) | T14 |
| §4.5 / ledger 9 — one copy on screen, fresh on card open, navigation-proof | T15 |
| §4.5 — reply burst debounce (grill §5.7) | T15 (C23) |
| §4.5 — native swipe-reply = [Ответить] | T15 (step 6, delivered_refs) |
| §4.5 — girl-less General threads, same look | T16 (C16) |
| §4.6 — `CONVERSATION_READ`, per-performer (grill §5.1) | T10 |
| §4.6 — legacy `PARTNER_MESSAGES_SEEN` stays readable | T10 (C13) |
| §4.6 — reply = read | T16 (C20) |
| §4.7 / ledger 8 — one message kind; caller map; ai/** grep-guard | T16 + T21 |
| §4.7 — `mark_messages_seen` retired WITH the rule (grill §5.6) | T16 (tool) + T21 (rule) |
| §4.8 — link tokens: 128-bit, TTL, kill-on-read | T12 |
| §4.8 — `GET /files/{token}`: prod disk / dev ≤20 MB, no-store, rate limit (grill §5.3) | T13 |
| §4.9 / ledger 8 — 💬N everywhere, one source, live decrement | T17 (+T10 C17) |
| §4.9 — «спроси меня» line deleted | T18 (`unread_hint`) |
| §4.10 / ledger 11 — question line + expandable + idle rung + ladder re-map (grill §5.10) | T18 |
| §4.10 — `question_state.py` bookkeeping STAYS | T18 DoD (`git diff --stat` proof) |
| §4.10 — inbox-item flow replaced by the thread | T15 (new) + T18 (removal) |
| §4.11 / ledger 5 — instant ✅: toast → row → redraw → background; failures page + repaint | T19 (C18) |
| §4.11 — `unfinished_confirms` + startup check in the lifespan | T11 + T19 |
| §4.11 — no «⏳ Запускаюсь…» on the ✅ path | T19 (`SessionRoute.silent`) |
| §4.12 / ledger 1 — the 7 voice principles + Frames A/B, verbatim, owner-approved | T20 |
| §4.12 — «present every field» rewritten with the principles | T20 (passport rewrite) |
| §4.12 — calibration examples never enter the brain | T20 DoD + T21 grep-guard |
| §4.13 / ledger 3 — caption never sets a date | T21 |
| §4.13 / ledger 6 — no ❓, shorter questions | T21 (code strip + wording) + T20 (principle 1) |
| §4.13 — no re-telling; R2 contradiction sweep | T21 + T20 (R2 step) |
| §4.15 — doctor screens: pure deletion, ◀ only, dialog entry | T22 |
| §4.15 — `verdict_treatment_flow` two-doors rule | T22 (entry filter only) |
| §4.15 — KNOWN GAP pinned, never stubbed | T22 (the gap test) |
| §2 — event-fold, no conversation tables (D6) | T10 (construction — no new table but T11's outbox, which is not conversation state) |
| `process.md` knowledge-sync gate | T9 (Part-I slice) + T23 (whole phase) |
| design success (е) — polygon probes | Конвейер-5 per the standing owner rule (T20 notes it; out of this plan) |

No orphan requirement; no orphan task (every task above maps to a row).

---

## 7. Residuals to carry into the hand-off

1. **The design's file columns must be grep-verified at Execute** (C1 proved change 2's
   wrong; the Part II tasks therefore carry their own grep steps — T16 step 1, T18's
   test sweep, T22's blast-grep — run them, never trust the enumeration alone).
2. **The idle prompt now REACHES all four surfaces via T22** — the C2 finding (only 🧪
   had one) is resolved by the owner's change-15 ruling: the doctor screens enter the
   same dialog, which shows the same prompt. 🤒 stays prompt-less until conveyor 3.
3. **T7's site dies in T18** (C8) — fixed first anyway (a live crash must not wait);
   T8's guard survives, its `_COMPOSERS` gains the thread composer at T14 and loses
   `inbox_item` at T18.
4. **Branch state** — this plan is authored on `worktree-fix-6-postwork`; `master` is
   31 commits ahead (all selfheal tooling: `git diff --name-only HEAD...master |
   grep -cE '^(apps|libs|ai)/'` → **0**). `docs/development/ledger.md` conflicts on
   merge — resolve by union.
5. **T20/T21 brain texts await the owner's word (R1)** — presented in chat at the end
   of this Plan session; Execute runs every other task freely but must not touch
   `ai/**` before the approval.
6. **The KNOWN GAP** (§4.15): after T22, a doctor-prescribed treatment step has no
   launcher until conveyor 3. Deliberate; pinned by T22's gap test; never stub it.

---

## Self-verify (gate — Plan)

Two passes ran: the Part-I pass (2026-07-29 morning, its findings recorded below where
still relevant) and the WHOLE-PLAN pass after Part II was written (same day, Fable
session). Items below cover the full T1–T23 plan.

- [x] CONSISTENCY (whole plan): PASS — every design change 1–15 maps to tasks (§6);
  every §5-grill mitigation is a named task element (per-performer read → T10;
  repaint-before-page ordering → T19 step 2; link privacy five-fold → T13; caller map →
  T16 step-1 grep; mark_messages_seen pairing → T16+T21 ordering; burst debounce → T15;
  prompt scope → T2; badge fan-out → T17 reuses the existing tab source; ladder re-map
  → T18's dedicated RED test). Terminology follows the design and the code
  (`performer`, `conversation_key`, `thread anchor`).
- [x] COMPLETENESS (whole plan): PASS — §6 has no orphan in either direction; the
  clarify log C1–C28 closes with nothing open; every Part II task names its failure
  paths (T13 four failure shapes; T15 race note; T19 insert-failure fallback; T16
  additive-stamp partial-revert safety).
- [x] GRANULARITY: PASS — 23 tasks; the largest (T19) is one handler + one flag + one
  lifespan step, each with its own RED; no placeholder text ("TBD"/"etc."/"handle
  errors") — grepped the finished doc: zero hits outside quoted prohibitions.
- [x] DEPENDENCY: PASS — both graphs topologically valid; T10/T11/T12 verified disjoint
  (files listed, no overlap); T16 after T15 (repost helper), T21 after T16+T18 (its
  greps assert absence), T22 after T15+T18 (thread + inbox death), T23 last. No
  rename/drop migration → no two-deploy split owed (the ONE migration is additive).
- [x] TESTABILITY: PASS — every task names its test files, the concrete cases, the run
  command and the FAIL→PASS transition; new-module tasks claim the ImportError
  exemption explicitly; behavioural reds cite the live line they contradict
  (T10 step 4 → `fold.py:140-163`; T18 → `track_line.py:178`; T19 →
  `producer_dialog.py:545-620`; T22 → `submenu_handler.py:224-235`).
- [x] FRESH-EXECUTOR: PASS — Part II opens with its own zero-context note; every
  interface is spelled as a signature; every «find it» instruction carries the exact
  grep command; the C-entries resolve every judgment call in advance.
- [x] SAFETY: PASS — per-task risk+rollback; T19 carries the insert-failure fallback to
  the old awaited flow; T11's rollback names the never-edit-applied-migrations rule;
  the only irreversible-ish act (brain edits) is owner-gated (R1).
- [N/A] RELOCATIONS: N/A — no file is moved or renamed; deletions (T18/T22) carry
  enumerated grep sweeps instead (their hits are repoints in the same task).
- [x] OBSERVABILITY: PASS — every new path names its events: T12
  `link_token_created`/`link_tokens_killed`; T13 `file_link_served`/
  `file_link_fetch_failed`; T15 `conversation_read`/`thread_reposted` (+ the E2E
  asserts the badge drop); T19 `unfinished_confirm_stale` + the existing confirm
  events; T21 `brain_dialog_question_icon_stripped`; T23 registers ALL of them in
  `logging-events.md` (logging.md §8) and the pairing guard is named in T5 step 9.
  Correlation: thread/confirm events carry manager_id + contact_id (+ flow_run_id
  where the dialog owns one).
- [x] ERROR-SURFACING: PASS — T13's 502 branch pages (`file_link_fetch_failed` at
  ERROR); T19's failure branch pages BEFORE repainting (grill §5.2 ordering) and the
  startup check pages stale rows; T15's deletes suppress only the routine
  `_TG_ERRORS`; no new silent path — the phase RETIRES two (T7's parse crash, the
  silent lab press).
- [x] GROUND-TRUTH: PASS — the External-API ledger covers both parts (aiogram
  CallbackAnswerMiddleware · get_file/download/TelegramAPIServer/is_local ·
  FastAPI StreamingResponse/FileResponse · secrets · redis-py · the migration
  runner), every line proven against installed source or the repo's own files at
  Plan; internal facts pinned by file:line throughout (the Part II pins:
  `fold.py:102-163`, `question_state.py:112-121`, `redis_potential_session.py:64-118`,
  `producer_dialog.py:206-222/396-640`, `claude_runner.py:125-226`,
  `mcp_producer_tools.py:1206-1940`, `relay_executor.py:255-318`,
  `lab/handlers.py:426-540`, `submenu_handler.py:159-460`, `repost.py:35-64`,
  `infra.py:77-83`, `config.py:46/79`, `migrate.py:21`, `main.py:248/452-456`,
  `libs/providers/__init__.py:20-45`, `8-producer.md` whole + `CLAUDE.md` whole,
  `test_migrate_fresh_db.py:77`). No «unverifiable-at-Plan» flag is claimed.
- [x] CROSS-REFS: PASS — after final numbering, audited every `T<N>` (T1–T23 all
  exist; references point where intended — the audit script output is in the ledger),
  every `C<N>` (C1–C28; C12 renamed to C28 with the pointer updated in place), and
  §-references against the design's real section numbers (§4.5–§4.15 exist post-
  amendment).
- [x] RED-FIXTURES: PASS — Part I's probes unchanged (run live: plural, labels,
  converter, ruff 9-arg). Part II: every claimed-red-against-live-code fixture cites
  the exact live line it contradicts (listed under TESTABILITY); new-module fixtures
  are ImportError-exempt; NO Part II fixture claims a red that needs a DB/dispatcher
  run to prove at Plan — those are named as behavioural reds for Execute to watch
  fail first, with the contradicting line pre-cited.
- [x] PATH-PIN: PASS — second-pass `ls` verified every existing path cited in Part II
  (`fold.py`, `question_state.py`, `redis_potential_session.py`, `repost.py`,
  `idle_line.py`, `track_line.py`, `track_b_stage_view.py`, `analysis_templates.py`,
  `inbox.py`, `submenu_handler.py`, the three sub-card renders, the seven doomed flow
  files, `relay_executor.py`, `lab/handlers.py`, `mcp_producer_tools.py`,
  `db/migrations/potential/` (3 files → 004 is next), `libs/providers/__init__.py`,
  `main.py`, `8-producer.md`, `3-examples.md`, `tests/mock_server/methods/forum.py`
  (getFile served — mock parity holds), `tests/…/render/test_badges.py`). New paths
  are each marked «new» with their creating task. The Part-I truncated-`ls` lesson is
  recorded under the first pass.
- [x] BLAST-GREP: PASS — (a) DI: T11's provider auto-discovers (apps domain) but
  still carries the container-test grep; T12's provider is a LIBS provider —
  MANUALLY added to `get_libs_providers` (DI §6 explicit, `__init__.py:20-26`
  quoted); (b) the migration count moves 48→49 in T11 with the RED-first
  instruction (`test_migrate_fresh_db.py:77`); the FK crosses namespaces with the
  `candidate_events` precedent cited; (c) T18/T22 deletions cross-checked against
  the plan's own keep-lists (question_state.py untouched — DoD-proven;
  verdict_treatment_flow two-doors — its own step); (d) ratchets: no new `# noqa`
  anywhere in Part II (T21's cap-risk names the escape: house the helper in
  brain_markers.py); no new `container.get(` in business code (tools use
  `ctx.container()` — the MCP exclusion, `test_rule_guards_drift.py:56`);
  (e) boundary guards enumerated per task: content-filter drift-lock (T22),
  cancel-handler `_SCOPE` (T22), `_drain_all_renders` (T15 — testing.md §21),
  import-tree guard (T22 DoD), T8's own `_COMPOSERS` (T14 add / T18 remove), the
  EventType-iteration grep (T10 risk), mock parity (getFile already served —
  `mock_server/server.py:209`).
- [x] REUSE-CATALOG: PASS — the §1 ledger names the cards read and the Part II
  verdicts (extend `speech`; pattern-reuse `repost`; generalize the watermark fold;
  compose `delivered_refs`; new-with-no-neighbour per the design's own probe:
  `conversation_state`, `link_tokens`, files route, `unfinished_confirms`, thread
  renderer). The design's probe report covers Part II's concepts — no re-run owed;
  `LabConfirmDeps`' precedent stays recorded from the first pass.

**First-pass findings kept on the record** (they shaped Part I and still bind):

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
