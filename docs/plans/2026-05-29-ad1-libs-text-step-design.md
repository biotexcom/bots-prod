# Phase AD1 — libs validated text-step engine

## Goal
Reusable, project-agnostic building blocks in `libs/` for the pattern «ask text → validate → on bad input self-deleting reply → on success store & advance», rendered on ONE living anchor message edited in place. Consumed first by AD2 (`ad_telegram`), later by `call_bot` add_contact. Pure infrastructure — zero ad/telegram-feature logic.

## Why its own phase
The engine is shared infra (add_contact + ad_telegram + future flows). Designing it in isolation keeps the API general, not shaped to one caller. Small, independently testable, no feature deps. Matches the monorepo DRY + libs-boundary rules.

## File map
- `libs/common/autodelete.py` — NEW. `reply_and_autodelete(...)`.
- `libs/common/phone.py` — NEW. `parse_uz_phone(...)` + `normalize_phone(...)` (shared digit-only normalizer — see §2a).
- `libs/flows/text_step.py` — NEW. `TextStep` + `register_text_step(...)`.
- `libs/templates/content_filter.py` — EDIT. add `send_text_formal()` (polite вы-form).
- tests under `tests/libs/common/`, `tests/libs/flows/`.

## 1. `reply_and_autodelete`
```python
async def reply_and_autodelete(message: Message, text: str, *, delay: float = 3.0) -> None
```
Sends `message.answer(text)` (awaited — the error reply is a direct UX response to the user's input, not background work), then `schedule_delete(bot, chat.id, [message.message_id, reply.message_id], delay)` for the auto-delete (that part stays fire-and-forget — `schedule_delete` already is). If `answer()` fails (bot blocked) → suppress (no reply id to delete).
> **AD1-1 (implementation detail — NOT a product decision).** The function MUST be `async def` and be `await`ed by the caller, not a sync `def` that internally fires the `answer()` coroutine (that would leak an un-awaited coroutine / lose exceptions). Pure code-correctness; zero effect on observable behaviour. Decided at implementation; nothing for the product owner to choose. Unifies the «wrong-value» handler reply with the «wrong-type» middleware block so both look identical (per `middleware.md` §11): user message + bot reply vanish after 3s, the persistent prompt stays. `ContentFilterMiddleware._block` MAY be refactored to use it (low-risk, optional — keep behaviour identical).
> **Known existing duplicate call-site (DRY).** `call_bot/features/trainee/handlers/add_contact.py:109-110` already inlines this exact pattern (`reply = await msg.answer(error); schedule_delete(bot, tid, [msg.message_id, reply.message_id])`). It is a third migration target alongside `ContentFilterMiddleware._block` — migrate it to `reply_and_autodelete` in a SEPARATE phase (not AD1 scope; behaviour must stay identical). Listed here so the duplication is tracked, not forgotten.

## 2. `parse_uz_phone`
```python
def parse_uz_phone(raw: str) -> str | None
```
Uses `phonenumbers` (already a dep, used in add_contact). Parse with region `"UZ"`, accept input WITHOUT `+` (`"90 123 45 67"`, `"998901234567"`), validate `is_valid_number` **AND require Uzbekistan** (`country_code == 998`) **AND require mobile** — accept `number_type(parsed) ∈ {MOBILE, FIXED_LINE_OR_MOBILE}` (phonenumbers classifies some UZ mobile prefixes as the ambiguous `FIXED_LINE_OR_MOBILE`, so requiring strictly `MOBILE` would wrongly reject valid mobiles). A foreign number (`+7…`) OR a pure UZ landline (Tashkent `71…`) returns `None`. **Wrap `phonenumbers.parse` in try/except `NumberParseException` → `None`** (empty/garbage must not crash). Returns normalized E.164 (`"+998901234567"`) or `None`. Pure — NO templates; the consumer maps `None` to its own bilingual error («Нужен узбекский номер 🇺🇿»). add_contact's hand-rolled `_validate_phone` can later delegate here (separate phase).

## 2a. `normalize_phone` (shared digit normalizer — DRY, rule-of-three already exceeded)
```python
def normalize_phone(raw: str) -> str   # strip "+", spaces, dashes → digit-only string for storage/lookup
```
The digit-only normalization `raw.lstrip("+").replace(" ", "").replace("-", "")` is ALREADY copy-pasted in **three** call-sites today:
- `call_bot/repositories/contact_phone_repo.py:50` (`find_owner_by_phone`)
- `call_bot/features/trainee/handlers/add_contact.py:113`
- `call_bot/services/call_service.py:165`

AD2's dedup/storage adds a FOURTH. Rule-of-three is already passed, so AD1 ships ONE canonical `normalize_phone` in `libs/common/phone.py` (the natural home, next to `parse_uz_phone`). **AD2 MUST use it** for its «strip `+`» storage/dedup step (per AD2 §B) instead of re-inlining. The three existing call-sites are migration targets for a SEPARATE phase (behaviour identical — pure string normalize) — listed so the duplication is tracked. `contact_phones` stores digits WITHOUT `+`, so `normalize_phone(parse_uz_phone(raw))`-style composition gives the stored form. Pure, no deps beyond stdlib. Hypothesis test over arbitrary `+`/space/dash mixes.

## 3. `text_step` engine
One validated text-input step rendered on the anchor (the consumer's single living message). The consumer owns the anchor msg id (FSM data / its session) and SAVE/CANCEL business (per `handlers.md` §36); the engine only handles the linear «valid → advance» transition.

API sketch (finalised at Plan):
```python
@dataclass(frozen=True, slots=True)
class StepValue:
    ok: bool
    value: str        # parsed value when ok, else bilingual error text

@dataclass(frozen=True, slots=True)
class TextStep:
    state: State
    prompt: Callable[[], str]                 # bilingual via _t
    validate: Callable[[str], StepValue]
    store_key: str                            # FSM data key for the parsed value
    next_state: State | None                  # None → call on_done
    allowed: frozenset[str] = frozenset({"text"})
    keyboard: Callable[[], InlineKeyboardMarkup] | None = None   # e.g. Cancel row

def register_text_step(
    router: Router,
    step: TextStep,
    *,
    anchor: Callable[[int], Awaitable[int | None]],   # telegram_id → anchor msg_id
    on_done: Callable[[int, dict], Awaitable[None]],  # telegram_id, collected FSM data
) -> None: ...
```
Handler behaviour on an inbound message in `step.state`:
- `step.validate(raw)` →
  - **error** → `await reply_and_autodelete(msg, result.value)`; delete user msg; `return` (anchor prompt unchanged);
  - **ok** → delete user msg; `state.update_data({step.store_key: result.value})`; if `next_state` → `set_state(next_state)` + edit anchor to the next step's prompt+keyboard (via `libs.telegram.edit_message.edit_message`); else → `await on_done(telegram_id, data)`.
  - **anchor edit fails (anchor gone)** → MUST NOT silently dead-end (no-silent-failure, `logging.md §5`). The engine surfaces it: if the consumer supplied an `on_anchor_lost(telegram_id)` recovery callback, call it; else log at ERROR. ad_telegram's `on_anchor_lost` re-shows the persistent greeting (which carries the bold `/start` restart hint) — see AD2 recovery model. Never just `return` into silence after deleting the user's message.
- Content-TYPE enforcement is NOT re-done here — the global `ContentFilterMiddleware` blocks non-`text` before the handler. The consumer registers `content_mw.register(step.state, ContentRule(step.allowed, ContentFilterTemplates.send_text_formal))` for each step (drift-locked by existing content-filter test).
- **Edit-a-field reuse** (AD2 «Исправить»): a step with `next_state = <confirm state>` returns to the summary instead of the next field — same engine.

## Bilingual
Engine carries NO strings except consumer-supplied `prompt`/`validate` (which use `_t`). One shared template added: `ContentFilterTemplates.send_text_formal()` → RU «✍️ Отправьте, пожалуйста, текстом» / UZ equiv — polite вы-form for public text steps (`use_menu_buttons()` stays for button-only steps). UZ-branch test required.

## Logging
`register_text_step` emits at INFO: `flow_step_input` (state name, content_type, ok bool) — behavioural capture per `logging.md`. `flow_run_id` is bound by the consumer at flow entry; engine inherits contextvars.

## Edge cases & weak spots (AD1 audit)
- **P4. number_type** — accept `{MOBILE, FIXED_LINE_OR_MOBILE}` (some UZ mobile prefixes are the ambiguous type); strict `== MOBILE` would reject valid mobiles.
- **P2. NumberParseException** — empty/garbage input → `parse` raises → catch → `None` (no crash).
- **48h delete limit** — bots can delete messages only ≤48h old; resumed-after-2-days input delete may fail → suppress (`schedule_delete` already suppresses).
- **Missing anchor (AD1-2 — no silent dead-end)** — if the anchor is gone (deleted / >48h), `edit_message` fails; the engine MUST NOT silently swallow it after deleting the user's input. It calls the consumer's `on_anchor_lost` recovery (ad_telegram → re-show greeting with bold `/start`), else logs ERROR. Recovery is ALWAYS funnelled through `/start` (consumer policy), so the engine itself only needs to surface the loss — it never leaves the person staring at an empty chat.
- **`reply_and_autodelete`** — if `answer()` fails (bot blocked), suppress (no reply id to delete).
- **Handler order** — `/start` and Cancel registered ABOVE the text-step message handler (commands bypass content-filter).
- **Validator bug** (not a user error) — do NOT swallow; let it propagate to `TelegramErrorMiddleware` → error topic.
- **keep `phonenumbers` updated** — new UZ mobile prefixes need current metadata, else a valid number is rejected.

## Tests
- `parse_uz_phone`: valid with/without `+`/spaces, FIXED_LINE_OR_MOBILE accepted, landline rejected, foreign rejected, empty/garbage → None (no exception), hypothesis over digit strings.
- `normalize_phone`: strips `+`/spaces/dashes → digit-only; idempotent (normalize(normalize(x)) == normalize(x)); matches the form `contact_phones` stores; hypothesis over arbitrary `+`/space/dash mixes.
- `reply_and_autodelete`: replies + schedules delete of BOTH ids (mock `schedule_delete`).
- `text_step` via `MockTelegramBot`: valid → advances, edits anchor, deletes input; invalid → autodelete reply, anchor unchanged, stays in state; `next_state=None` → `on_done(data)`; edit-field (`next_state=confirm`) returns to summary.

## Spec-sync
Pure infra, no trainee/manager-facing business surface → NO `docs/<project>/` business spec. Documented here + code docstrings only.

## Dependencies
None. Foundation for AD2 → AD3.
