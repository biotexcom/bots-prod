# Stale flow buttons + banner-classifier polish — design (2026-06-10)

Self-contained design for ONE small phase. Four items, all born from the
6-agent review of the `claude-sdk-memory` phase (post-work 2026-06-10) —
findings the owner chose to ship as their own phase: L5 (stale buttons), L6
(greedy `limit` keyword), plus two type-hygiene items (drop `ClassifiedError.of`,
`Literal` surface type). No new features; no new screens; one reused string.

**Scope is потенциальные + `libs/` only.** The QA assistant has no inline
buttons and no `FlowStepCb` — items 1–2 do not touch `qa/`. Обзвон is not
touched at all.

---

## 1. Problem / motivation (all verified in code 2026-06-10)

### 1.1 Stale flow buttons are dead in three different ways (review L5)

A normalization result / error banner / ❓ screen carries
`[✏️ Исправить] [◀ Отмена]` (and the confirm card also `[✅ Подтверждаю]`) —
all `FlowStepCb` callbacks (`fls:`, steps `edit|cancel|confirm`,
`libs/flows/text_input_llm.py:50-57`). In the LIVE flow everything works and
old keyboards are stripped at every step. But a message with live-looking
buttons can OUTLIVE its flow:

- the manager pressed `/start` mid-dialog (frees the lock, messages stay);
- the FSM session expired (Redis TTL 7 d) while the card screen remained;
- the bot restarted at an unlucky moment.

Pressing those orphaned buttons today (manager's perspective):

| Button | What happens today | Why |
|---|---|---|
| `✏️` | the keyboard VANISHES, then silence; typing gets «👆 Используйте кнопки меню» — pointing at buttons that just disappeared; dead end until `/start` | the single parent-level edit handler (`potential/features/potential_pipeline/handlers/__init__.py:287`) strips the markup FIRST, then sees the dead state and silently returns (`potential/flows/text_input_cli.py::handle_edit_callback`) |
| `◀` | NOTHING — buttons stay, bot silent, tap repeats forever | every flow CANCEL handler carries a `StateFilter` (mandatory, handlers.md §34, drift-locked) — none matches a dead state, no handler fires |
| `✅` | NOTHING — same as `◀` | every flow CONFIRM handler is also state-filtered (e.g. `verdict_treatment_flow.py:146-148`) |

All three violate the project's no-silent-dead-end principle (logging.md §5):
the manager pressed a button and the bot gave no answer. Rare path, but when
it happens it reads as "the bot is broken".

### 1.2 Greedy `limit` keyword misleads the banner (review L6)

`ClaudeBannerTemplates.classify_error` (`libs/templates/claude_banners.py:107`)
maps ANY error containing `rate` OR `limit` to `rate_limit` → banner
«⚠️ Лимит запросов исчерпан. Попробуйте позже.». A hypothetical
"buffer limit exceeded" or "memory limit hit" would tell the manager to wait
for a quota refresh that is not the problem. The category in the error topic
is correct either way (developers see the raw text), so this is banner
cosmetics — but the fix is one line and removes a real lie-to-the-user class.

### 1.3 `ClassifiedError.of` is a vestigial second constructor (review)

`ClassifiedError.of(text, category)` (`libs/templates/claude_banners.py:33-35`)
is a byte-for-byte duplicate of the keyword constructor. It existed to derive
`severity` — that field was deleted in the `claude-sdk-memory` phase. Two
spellings of construction for zero gain; delete.

### 1.4 `surface` is a bare string — a typo silently splits memory (review)

`RedisSessionStore(r, surface="norm")` — both normalizer providers
(`potential/providers/normalizer.py:46,62`) must spell `"norm"` identically,
or one manager gets TWO disjoint memory namespaces and resume silently stops
finding earlier turns. Nothing catches a typo today. A
`Literal["qa", "norm"]` makes it a mypy error.

## 2. Decisions

### 2.1 Stale-button catch-all — strip + «session expired» notice

**ONE behaviour for all three buttons:** pressing a `FlowStepCb` button whose
flow is dead → the bot strips the keyboard from that message (best-effort,
suppress `TelegramBadRequest`) and sends the EXISTING string
`MainCardTemplates.popup_session_expired()`
(«⚠️ Сессия истекла, начни заново» / «⚠️ Sessiya tugadi, qaytadan boshla»,
`potential/.../templates/main_card.py:153`) as a normal chat message. No new
strings, no new FSM states.

**Mechanism — two touch points** (matches how the three buttons die
differently, §1.1):

1. **`✏️` — extend the existing stale branch.** `handle_edit_callback`
   (`potential/flows/text_input_cli.py`) already detects the dead state
   (`current is None or "waiting_llm_review" not in current`) and silently
   returns. That branch additionally sends the notice and logs. The
   keyboard-strip already happens there. Lazy import of `MainCardTemplates`
   (the templates package pulls in the pipeline handlers, which import back
   into this module — the cycle is already documented at the
   `normalizer_confirm_missing_contact` guard).
2. **`◀` + `✅` — a NEW catch-all sub-router included LAST.**
   `create_stale_flow_button_router()` with a single handler on
   `FlowStepCb.filter()` (NO step filter, NO StateFilter). Registered as the
   FINAL `include_router(...)` line of `register_all`
   (`potential/features/potential_pipeline/handlers/__init__.py`, currently
   ends at `create_flight_reschedule_router()`).
   **Why included-LAST is correct and safe:** aiogram dispatches a router's
   OWN handlers first, then sub-routers in include order; every live flow's
   CANCEL/CONFIRM handler is state-filtered (handlers.md §34, drift-locked),
   so a click that any live flow claims never reaches the catch-all. The
   catch-all only ever sees clicks NOBODY wanted — exactly the stale ones.
   (`✏️` never reaches it either: the parent-level edit handler at
   `handlers/__init__.py:287` runs before all sub-routers and always claims
   EDIT — which is why touch point 1 exists.)

The handler body: strip markup (suppress `TelegramBadRequest`) → send the
notice → log. It deliberately does NOT touch FSM (nothing to clean — the flow
is already dead) and does NOT delete the old message (the note text is the
manager's context; only the buttons lie).

Implementation hints for the plan: the `CallbackQuery` carries everything
needed (`cb.from_user.id` for the chat, `cb.bot`/`cb.message` for the sends);
guard `cb.message is None` (inaccessible message) — strip is then skipped, the
notice still goes out. Extract the catch-all handler as a module-level
function for direct test invocation (project pattern, handlers.md §28). The
callback itself is already answered by the global
`CallbackAnswerMiddleware(pre=True)` — no `cb.answer` calls.

### 2.2 Classifier: `rate_limit` requires a rate-limit-shaped error

In `classify_error`, replace check #3:

```python
# before
if "rate" in low or "limit" in low:
# after
if "rate limit" in low or "rate_limit" in low or "ratelimit" in low or "429" in low:
```

- Still matched: `rate limited`, `rate limit exceeded`, Anthropic's
  `rate_limit_error` payloads, HTTP `429`.
- No longer matched: bare `limit` / bare `rate` (e.g. "buffer limit
  exceeded") → falls to `unknown` → the SURFACE's own fallback banner via
  `banner_or` («Не получилось обработать…») — honest instead of wrong.
- **Untouched on purpose:** check #4 (`credit` / `usage limit` →
  `credit_limit`) — the $200/mo Agent-SDK pool exhaustion (CLAUDE.md § Claude
  budget) classifies through THOSE keywords; this change cannot affect the
  limit-exhaustion banner. Order stays #5→#4→#1→#2→#3→#6.
- **No manager-facing text changes** — banner strings are untouched; only
  WHICH banner is picked for a `limit`-shaped-but-not-rate-limit error
  changes. The MANAGER spec needs NO edit for this item (system specs only,
  §5).

### 2.3 Delete `ClassifiedError.of`

`classify_error`'s six branches construct `ClassifiedError(text=…,
category=…)` directly. No behaviour change; tests touching `.of` updated.

### 2.4 `type Surface = Literal["qa", "norm"]`

In `libs/services/redis_session_store.py`:

```python
type Surface = Literal["qa", "norm"]
def __init__(self, r: redis.Redis, *, surface: Surface) -> None: ...
```

A typo in a provider becomes a mypy error. Known cost, accepted: a future
third Claude surface adds its literal to this one line in `libs/` (the
alternative — free-form strings — already nearly caused a silent memory
split; cheap insurance wins). Tests constructing stores with `surface="norm"`
need no change.

## 3. File map

| File | Change | Item |
|---|---|---|
| `potential/flows/text_input_cli.py` | `handle_edit_callback` stale branch: + notice + log | 2.1 |
| `potential/features/potential_pipeline/handlers/stale_flow_button.py` (NEW) | `create_stale_flow_button_router()` — catch-all for unclaimed `fls:` clicks | 2.1 |
| `potential/features/potential_pipeline/handlers/__init__.py` | + final `include_router(create_stale_flow_button_router())` | 2.1 |
| `libs/templates/claude_banners.py` | classifier #3 keywords; delete `.of` (6 construction sites) | 2.2, 2.3 |
| `libs/services/redis_session_store.py` | `Surface` Literal | 2.4 |
| `tests/...` | see §7 | all |
| `docs/potential/llm-normalization.md` + `system/llm-normalization.md` | spec pair (see §5) | 2.1, 2.2 |
| `docs/potential/system/normalizer/potential-normalizer-lifecycle.md` | error-matrix row #3 substrings; `.of` mention | 2.2, 2.3 |
| `docs/logging-events.md`, `docs/potential/system/logging-events.md` | + new event | 2.1 |

## 4. Edge cases (all walked through)

1. **Stale tap while a DIFFERENT flow is live** — the manager opened a new
   flow, then taps an OLD message's `◀`: the LIVE flow's cancel handler fires
   and cancels the CURRENT flow. This is pre-existing shared-callback
   semantics (`fls:cancel` carries no flow id) and is OUT of scope — the
   catch-all only changes the case where NO handler fires.
2. **Kill middleware on stale `◀`** — `NormalizerKillMiddleware` fires before
   any handler and runs stop/clear housekeeping. Both are no-ops on a dead
   flow (`stop_background` on absent process, `clear_memory` on absent keys)
   — harmless, keep.
3. **Repeat taps** — after the strip, that message has no buttons; OTHER old
   messages may still carry buttons, each tap gets the same notice
   (idempotent, no state involved).
4. **Strip fails** (message too old / already edited) — suppressed
   `TelegramBadRequest`; the notice still goes out — the notice is the
   load-bearing part.
5. **Notice send fails** (Telegram blip) — the click stays answered (global
   `CallbackAnswerMiddleware(pre=True)`), the error propagates to
   `TelegramErrorMiddleware` → error topic. No retry loop for a cosmetic
   notice.
6. **Stale `✅` with FSM data present but state dead** — cannot reach the
   per-flow confirm logic (state-filtered); lands in the catch-all like `◀`.
   The separate in-flow guard (`normalizer_confirm_missing_contact`, data
   wiped but state ALIVE) is untouched — different failure, already replies.
7. **A future flow forgets `StateFilter` on its cancel** — its clicks would
   be claimed by that (buggy) handler before the catch-all; the existing §34
   drift-lock (`test_cancel_handlers_have_state_filter.py`) already fails the
   suite for that, independent of this phase.
8. **Catch-all accidentally included EARLIER than a flow router** — it would
   steal live clicks. Locked by a new drift-lock (§7.4).
9. **Stale `✏️` branch can NEVER fire for a live flow (false-positive
   analysis).** The branch triggers whenever the state is not
   `waiting_llm_review` — could a LIVE flow's `✏️` land there? No: at any
   moment at most ONE message carries live flow buttons (the strip
   discipline: each new input strips `entry_msg_id` + all previous
   `cli_msg_ids`; pressing `✏️`/`✅` strips that message's own keyboard
   first), and that one message exists only while the state IS the matching
   `waiting_llm_review`. So every `✏️` click reaching the stale branch comes
   from a genuinely dead screen — the «session expired» wording is always
   truthful. Same argument covers the catch-all (state-filtered live handlers
   claim everything else first).
10. **Classifier: real rate-limit phrasings** — `rate limited`,
    `rate_limit_error`, `429` all still match (§2.2); the existing
    case-insensitivity test keeps covering lowercasing.
11. **Pool exhaustion after 2026-06-15** — classifies via `credit`/`usage
    limit` (#4), untouched (§2.2).

## 5. Specs to sync (manager + system pairs) — drafted here, finalized at Execute

| Spec | Type | What changes |
|---|---|---|
| `docs/potential/llm-normalization.md` | MANAGER (→Skill) | new outcome in the buttons/errors section: pressing the buttons of an EXPIRED note (after `/start`, a long pause, or a bot restart) removes those buttons and shows the session-expired notice — the manager re-opens the card and starts over; nothing is saved or lost (the note was never confirmed). «Все строки» += the `⚠️` session-expired RU/UZ pair (VERBATIM from `main_card.py`; the same pair already appears in the `main-card-buttons` and `terminal` skills — cross-skill repetition is existing practice, the per-skill ONE-STRING=ONE-TABLE rule is satisfied). |
| `docs/potential/system/llm-normalization.md` | SYSTEM | stale-button dispatch: parent edit handler's stale branch + catch-all router included LAST (why aiogram ordering makes it safe), strip-then-notice contract, log event. |
| `docs/potential/system/normalizer/potential-normalizer-lifecycle.md` | SYSTEM | error-matrix row #3 detect substrings → `rate limit` / `rate_limit` / `ratelimit` / `429`; note that bare `limit` is `unknown`; drop the `ClassifiedError.of` mention (constructed directly). |
| `docs/logging-events.md` + `docs/potential/system/logging-events.md` | SYSTEM | + `normalizer_stale_flow_button`. |

Manager-spec language rules apply as always (English prose/mock-ups, RU/UZ
only in the tables, Uzbek verbatim from code).

## 6. Logging (structlog)

- New business event: `normalizer_stale_flow_button` (INFO) — fields `tid`,
  `step` (`edit|cancel|confirm`), `fsm_state` (the dead state or `None`).
  Emitted from BOTH touch points (edit stale branch + catch-all). Raw click
  capture is already central (`BehaviourLogMiddleware` → `button_pressed`);
  manager/contact attribution inherited from contextvars.
- No level changes elsewhere; classifier change emits nothing new (category
  lands in the existing error events as before).

## 7. Testing

1. **Stale `✏️`** (`tests/potential/flows/test_text_input_cli.py`): dead
   state → markup stripped, notice text == `popup_session_expired()`, event
   logged; live state → behaviour unchanged (existing tests are the lock).
2. **Catch-all router** (NEW `tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py`):
   stale `◀` and stale `✅` → strip + notice + event; uses the existing
   handler-test patterns (AsyncMock cb/state).
3. **Live flows untouched** — the existing per-flow cancel/confirm tests plus
   the §34 StateFilter drift-lock already lock that live clicks never fall
   through to the catch-all.
4. **Include-order drift-lock** (same new test file): source-grep
   `handlers/__init__.py` — `create_stale_flow_button_router()` is the LAST
   `include_router` call (regex over the function body; mirrors the
   emitted-kinds lock style).
5. **Classifier** (`tests/libs/templates/test_claude_banners.py`):
   parametrize — `rate limited`/`rate_limit_error`/`429` → `rate_limit`;
   `buffer limit exceeded`/`memory limit hit` → `unknown`; existing
   `usage limit`→`credit_limit` and order tests stay green.
6. **`.of` deletion** — existing banner tests keep passing; any `.of` call in
   tests is rewritten to the constructor.
7. **Surface Literal** — mypy is the enforcement; no runtime test needed
   (existing store/provider tests construct with valid literals).
8. UZ branches: no new strings → no new `_lang_var` tests; the notice string
   is already UZ-tested where it lives.

## 8. Performance / timezone / budget

- **Performance:** the catch-all router sits at the very END of the dispatch
  chain and is reached only by clicks no other handler claimed — zero cost on
  live paths. No render/list/card files touched (§9.1 discipline of the
  previous phase holds).
- **Timezone:** none. No `timezone.md` row.
- **Claude budget:** none — no Claude calls added or changed; the classifier
  change only picks a different banner for the same already-failed call.

## 9. Out of scope (explicitly)

- Per-flow ids in `fls:` callbacks (edge case 1) — a separate, larger design
  if cross-flow cancel ever becomes a real complaint.
- `CliSaveContext.cli_msg_ids` tuple-freeze and the `_normalization_task`
  banner/state reorder — both reviewed and REJECTED in the claude-sdk-memory
  post-work (see its review commit message); do not resurrect.
- Any change to banner TEXTS or the classification ORDER.

## 10. Backlog row (owner adds — rules files are not editable by the phase)

```
| stale-flow-buttons-polish — dead [✏️][◀][✅] on expired notes get strip + «session expired» notice (catch-all router included LAST) + classifier rate_limit needs rate-limit-shaped error + drop ClassifiedError.of + Literal Surface | designed | `docs/plans/2026-06-10-stale-flow-buttons-polish-design.md` | — |
```
