# Phase V4b: Add Girl — Duplicate Detection

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add duplicate detection to the add-girl flow: Level 1 (same passport number), Level 2 (same name+DOB, new passport), pause handling, blacklist restore with reason input.

**Architecture:** `AddGirlService` gains `check_duplicates()` returning `DuplicateCheckResult` with typed outcome enum. `photo.py` calls it after OCR and branches: immediate responses (already exists, restored, paused) edit the "⏳" message; interactive flows (level 2 confirm, blacklist restore) save OCR data to FSM and transition to new states handled by dedicated sub-routers.

**Tech Stack:** aiogram 3.x, Dishka DI, structlog, stamina retry, Pydantic, pytest-asyncio, MockTelegramBot

**Spec:** `docs/visa/girls/add-girl.md` (all duplicate flows)

**Prerequisite:** Phase V4a complete (commits 57504bc..46df6ad)

---

## Duplicate Detection Logic

```
OCR → PassportOcrResult
  │
  ├─ find_by_number(passport_number) → Passport?
  │    found → get girl → check status:
  │    ├─ paused   → PAUSED ("⏸ На паузе до ...")
  │    ├─ blacklist → BLACKLISTED ("🖤 ЧС, восстановить?")
  │    ├─ active   → LEVEL1_ACTIVE ("ℹ️ Уже в системе")
  │    └─ archived → LEVEL1_ARCHIVED (auto-restore + update file_id)
  │
  ├─ find_by_name_and_dob(first_name, middle_name, dob) → Girl?
  │    found → check status:
  │    ├─ paused    → PAUSED
  │    ├─ blacklist → BLACKLISTED
  │    └─ active/archived → LEVEL2_CONFIRM ("📋 Это она?" + photo)
  │
  └─ no match → NO_MATCH → create_girl (V4a behavior)
```

## File Structure

### New files

| File | Purpose |
|------|---------|
| `visa_bot/models/duplicate_check.py` | `DuplicateOutcome(StrEnum)` + `DuplicateCheckResult(frozen dataclass)` |
| `visa_bot/features/topic/handlers/add_girl/duplicate_confirm.py` | Level 2: "Это она?" Yes/No callbacks |
| `visa_bot/features/topic/handlers/add_girl/blacklist_restore.py` | Blacklist: "Восстановить?" Yes/No callbacks |
| `visa_bot/features/topic/handlers/add_girl/restore_reason.py` | Blacklist: text input for reason → restore |
| `tests/visa_bot/models/test_duplicate_check.py` | Model tests |
| `tests/visa_bot/services/test_check_duplicates.py` | check_duplicates service tests (9 scenarios) |
| `tests/visa_bot/services/test_girl_restorer.py` | restore/update service method tests |
| `tests/visa_bot/repositories/test_girl_find_by_name.py` | DB tests for find_by_name_and_dob |
| `tests/visa_bot/features/topic/test_duplicate_confirm_handler.py` | Level 2 handler tests |
| `tests/visa_bot/features/topic/test_blacklist_handler.py` | Blacklist + restore_reason handler tests |

### Modified files

| File | What changes |
|------|-------------|
| `visa_bot/repositories/girl_repo.py` | Add `find_by_name_and_dob()` |
| `visa_bot/repositories/passport_repo.py` | Add `update(passport_id, **fields)` |
| `visa_bot/repositories/protocols.py` | Add `GirlByNameReader`, add `update` to `PassportWriter` |
| `visa_bot/services/add_girl_service.py` | Add 4 methods + 6 new repo deps |
| `visa_bot/services/protocols.py` | Add `DuplicateChecker`, `GirlRestorer` protocols |
| `visa_bot/features/topic/handlers/add_girl/photo.py` | Modify `_process_passport` for 6 outcomes; add `reply_markup` to `_safe_edit` |
| `visa_bot/features/topic/handlers/add_girl/__init__.py` | Include 3 new sub-routers |
| `visa_bot/features/topic/states.py` | Add 3 new FSM states |
| `visa_bot/features/topic/callbacks.py` | Add `DuplicateConfirmCallback`, `BlacklistRestoreCallback` |
| `visa_bot/features/topic/__init__.py` | Add ContentFilter rule for `waiting_restore_reason` |
| `visa_bot/features/topic/templates/add_girl.py` | Add 8 new template methods |
| `visa_bot/providers/add_girl.py` | Wire new protocols + repo deps |
| `visa_bot/providers/girl.py` | Add `GirlByNameReader` to `AnyOf` |
| `tests/visa_bot/features/topic/conftest.py` | Add `DuplicateChecker`, `GirlRestorer` mocks |
| `tests/visa_bot/services/test_add_girl_service.py` | Update fixtures for new constructor (6 new deps) |

---

## Task 1: DuplicateCheckResult model

**Files:**
- Create: `visa_bot/models/duplicate_check.py`
- Test: `tests/visa_bot/models/test_duplicate_check.py`

- [ ] **Step 1: Write tests** — 6 enum values, frozen dataclass, optional fields default to None
- [ ] **Step 2: Implement DuplicateOutcome(StrEnum) + DuplicateCheckResult(frozen dataclass)**

```python
class DuplicateOutcome(StrEnum):
    NO_MATCH = "no_match"
    LEVEL1_ACTIVE = "level1_active"
    LEVEL1_ARCHIVED = "level1_archived"
    PAUSED = "paused"
    BLACKLISTED = "blacklisted"
    LEVEL2_CONFIRM = "level2_confirm"

@dataclass(frozen=True, slots=True)
class DuplicateCheckResult:
    outcome: DuplicateOutcome
    girl: Girl | None = None
    passport: Passport | None = None   # current passport of found girl
    blacklist: Blacklist | None = None  # only for BLACKLISTED
```

- [ ] **Step 3: Run tests, lint, commit**

---

## Task 2: Repository methods

Add `find_by_name_and_dob` to GirlRepository + `update` to PassportRepository + protocols.

**Files:**
- Modify: `visa_bot/repositories/girl_repo.py`, `passport_repo.py`, `protocols.py`
- Test: `tests/visa_bot/repositories/test_girl_find_by_name.py` (DB tests, `xdist_group("db")`)

- [ ] **Step 1: Add GirlByNameReader protocol + PassportWriter.update to protocols.py**

```python
@runtime_checkable
class GirlByNameReader(Protocol):
    async def find_by_name_and_dob(
        self, first_name: str, middle_name: str | None, date_of_birth: date,
    ) -> Girl | None: ...
```

- [ ] **Step 2: Implement find_by_name_and_dob in GirlRepository**

Key: match on `first_name` + `date_of_birth` + patronymic (NULL-safe):
```python
query = self._query().select("*").eq("first_name", first_name).eq("date_of_birth", dob.isoformat())
if middle_name is not None:
    query = query.eq("patronymic", middle_name)
else:
    query = query.is_("patronymic", "null")
response = await query.limit(1).execute()
```

- [ ] **Step 3: Implement update in PassportRepository** (same pattern as GirlRepository.update)
- [ ] **Step 4: Write DB tests** — find_by_name_and_dob: exact match, no match, ignores last_name, null patronymic matching. PassportRepository.update: updates file_id, returns updated passport
- [ ] **Step 5: Update GirlProvider AnyOf** — add `GirlByNameReader`
- [ ] **Step 6: Run tests, lint, commit**

---

## Task 3: AddGirlService — check_duplicates + restore methods

Expand service with 4 new methods and 6 new repo dependencies.

**Files:**
- Modify: `visa_bot/services/add_girl_service.py`
- Modify: `visa_bot/services/protocols.py`
- Test: `tests/visa_bot/services/test_check_duplicates.py`
- Test: `tests/visa_bot/services/test_girl_restorer.py`

- [ ] **Step 1: Add DuplicateChecker + GirlRestorer protocols to protocols.py**

```python
@runtime_checkable
class DuplicateChecker(Protocol):
    async def check_duplicates(
        self, *, passport_number: str, first_name: str,
        middle_name: str | None, date_of_birth: date,
    ) -> DuplicateCheckResult: ...

@runtime_checkable
class GirlRestorer(Protocol):
    async def restore_archived(self, girl_id: UUID, passport_id: UUID, file_id: str) -> Girl: ...
    async def add_passport_to_existing(
        self, *, girl_id: UUID, last_name: str, passport_number: str,
        full_name: str, valid_until: date, file_id: str,
    ) -> AddGirlResult: ...
    async def restore_from_blacklist(
        self, girl_id: UUID, blacklist_id: UUID, remove_reason: str,
    ) -> Girl: ...
```

- [ ] **Step 2: Expand AddGirlService constructor** — add 6 new deps

```python
__slots__ = (
    "_blacklist_reader", "_blacklist_writer", "_girl_reader",
    "_girls", "_name_reader", "_passport_current", "_passport_reader", "_passports",
)

def __init__(
    self,
    girls: GirlWriter,
    passports: PassportWriter,
    girl_reader: GirlByIdReader,
    passport_reader: PassportByNumberReader,
    passport_current: PassportCurrentReader,
    name_reader: GirlByNameReader,
    blacklist_reader: BlacklistReader,
    blacklist_writer: BlacklistWriter,
) -> None:
```

- [ ] **Step 3: Implement check_duplicates**

```python
async def check_duplicates(self, *, passport_number, first_name, middle_name, date_of_birth):
    # Level 1: passport number
    passport = await self._passport_reader.find_by_number(passport_number)
    if passport:
        girl = await self._girl_reader.get_by_id(passport.girl_id)
        return await self._classify_match(girl, passport)

    # Level 2: name + DOB
    girl = await self._name_reader.find_by_name_and_dob(first_name, middle_name, date_of_birth)
    if girl:
        current_passport = await self._passport_current.get_current(girl.id)
        return await self._classify_match(girl, current_passport, is_level2=True)

    return DuplicateCheckResult(outcome=DuplicateOutcome.NO_MATCH)

async def _classify_match(self, girl, passport, *, is_level2=False):
    if girl.status == GirlStatus.PAUSED:
        return DuplicateCheckResult(outcome=DuplicateOutcome.PAUSED, girl=girl)

    blacklist = await self._blacklist_reader.get_active(girl.id)
    if blacklist:
        return DuplicateCheckResult(
            outcome=DuplicateOutcome.BLACKLISTED, girl=girl, blacklist=blacklist,
        )

    if is_level2:
        return DuplicateCheckResult(
            outcome=DuplicateOutcome.LEVEL2_CONFIRM, girl=girl, passport=passport,
        )
    if girl.status == GirlStatus.ARCHIVED:
        return DuplicateCheckResult(
            outcome=DuplicateOutcome.LEVEL1_ARCHIVED, girl=girl, passport=passport,
        )
    return DuplicateCheckResult(
        outcome=DuplicateOutcome.LEVEL1_ACTIVE, girl=girl, passport=passport,
    )
```

- [ ] **Step 4: Implement restore_archived**

```python
async def restore_archived(self, girl_id: UUID, passport_id: UUID, file_id: str) -> Girl:
    await self._passports.update(passport_id, file_id=file_id)
    girl = await self._girls.update(girl_id, status="active", finish_reason=None)
    logger.info("girl_restored_from_archive", girl_id=str(girl_id))
    return girl
```

- [ ] **Step 5: Implement add_passport_to_existing**

```python
async def add_passport_to_existing(self, *, girl_id, last_name, passport_number, full_name, valid_until, file_id):
    await self._passports.deactivate_all(girl_id)
    passport = await self._passports.create(
        girl_id=girl_id, passport_number=passport_number,
        full_name=full_name, valid_until=valid_until,
        is_current=True, file_id=file_id,
    )
    girl = await self._girls.update(
        girl_id, last_name=last_name, status="active", finish_reason=None,
    )
    logger.info("passport_updated_for_existing_girl", girl_id=str(girl_id))
    return AddGirlResult(girl=girl, passport=passport)
```

- [ ] **Step 6: Implement restore_from_blacklist**

```python
async def restore_from_blacklist(self, girl_id: UUID, blacklist_id: UUID, remove_reason: str) -> Girl:
    today = date.today()
    await self._blacklist_writer.remove(blacklist_id, remove_reason=remove_reason, removed_at=today)
    girl = await self._girls.update(girl_id, status="active", finish_reason=None)
    logger.info("girl_restored_from_blacklist", girl_id=str(girl_id))
    return girl
```

- [ ] **Step 7: Write check_duplicates tests (9 scenarios)**

Test all paths: no_match, level1_active, level1_archived, level1_paused, level1_blacklisted, level2_active, level2_archived, level2_paused, level2_blacklisted.

- [ ] **Step 8: Write restore method tests** — restore_archived, add_passport_to_existing, restore_from_blacklist
- [ ] **Step 9: Update existing test_add_girl_service.py** — update fixtures for new constructor params
- [ ] **Step 10: Run tests, lint, commit**

---

## Task 4: Templates expansion

Add 8 new template methods to `AddGirlTemplates`.

**Files:**
- Modify: `visa_bot/features/topic/templates/add_girl.py`
- Modify: `tests/visa_bot/features/topic/test_add_girl_templates.py`

- [ ] **Step 1: Add template methods**

```python
# Level 1: active
@staticmethod
def girl_already_in_system(*, full_name: str, passport_number: str) -> str:
    return _t(ru=f"ℹ️ Эта девушка уже в системе:\n{full_name}\nПаспорт: {passport_number}")

# Level 1: archived → restored
@staticmethod
def girl_restored_from_archive(*, full_name: str, passport_number: str) -> str:
    return _t(ru=f"✅ Девушка восстановлена из архива:\n{full_name}\nПаспорт: {passport_number}")

# Level 2: confirm dialog (used as photo caption)
@staticmethod
def found_duplicate_confirm(*, full_name: str, passport_number: str) -> str:
    return _t(ru=f"📋 Найдена похожая девушка:\n{full_name}\nПаспорт: {passport_number}\n\nЭто она?")

# Level 2: passport updated (girl was active)
@staticmethod
def passport_updated(
    *, full_name: str, date_of_birth: date, passport_number: str, valid_until: date,
) -> str:
    return _t(ru=(
        f"✅ Паспорт обновлён:\n{full_name}\n"
        f"Дата рождения: {format_date_full_ru(date_of_birth)}\n"
        f"Новый паспорт: {passport_number}\n"
        f"Действителен до: {format_date_full_ru(valid_until)}"
    ))

# Level 2: girl restored from archive with new passport
@staticmethod
def girl_restored_with_new_passport(
    *, full_name: str, date_of_birth: date, passport_number: str, valid_until: date,
) -> str:
    return _t(ru=(
        f"✅ Девушка восстановлена из архива:\n{full_name}\n"
        f"Дата рождения: {format_date_full_ru(date_of_birth)}\n"
        f"Новый паспорт: {passport_number}\n"
        f"Действителен до: {format_date_full_ru(valid_until)}"
    ))

# Pause
@staticmethod
def girl_on_pause(*, available_from: date | None) -> str:
    if available_from:
        return _t(ru=f"⏸ Девушка на паузе до {format_date_full_ru(available_from)}.\nОткройте через список → фильтр ⏸")
    return _t(ru="⏸ Девушка на паузе.\nОткройте через список → фильтр ⏸")

# Blacklist
@staticmethod
def blacklist_ask_restore(*, reason: str) -> str:
    return _t(ru=f"🖤 Чёрный список:\n{reason}\n\nВосстановить?")

@staticmethod
def blacklist_ask_reason() -> str:
    return _t(ru="Укажите причину восстановления:")

@staticmethod
def blacklist_restored() -> str:
    return _t(ru="✅ Девушка восстановлена")

@staticmethod
def blacklist_stays() -> str:
    return _t(ru="❌ Девушка остаётся в чёрном списке")

# Button labels
@staticmethod
def btn_yes_its_her() -> str:
    return _t(ru="✅ Да, это она")

@staticmethod
def btn_no_different() -> str:
    return _t(ru="❌ Нет, другая")

@staticmethod
def btn_yes() -> str:
    return _t(ru="✅ Да")

@staticmethod
def btn_no() -> str:
    return _t(ru="❌ Нет")
```

- [ ] **Step 2: Write tests for all new templates** — assert emoji, key text, date formatting
- [ ] **Step 3: Run tests, lint, commit**

---

## Task 5: FSM states + callbacks + ContentFilter

**Files:**
- Modify: `visa_bot/features/topic/states.py`
- Modify: `visa_bot/features/topic/callbacks.py`
- Modify: `visa_bot/features/topic/__init__.py`

- [ ] **Step 1: Add 3 FSM states to VisaTopicSG**

```python
waiting_duplicate_confirm = State()   # Level 2: awaiting Yes/No callback
waiting_blacklist_restore = State()   # Blacklist: awaiting Yes/No callback
waiting_restore_reason = State()      # Blacklist: awaiting text input
```

- [ ] **Step 2: Add 2 callback classes to callbacks.py**

```python
class DuplicateConfirmAction(StrEnum):
    YES = "yes"
    NO = "no"

class DuplicateConfirmCallback(CallbackData, prefix="visa_dup"):
    action: str

class BlacklistRestoreAction(StrEnum):
    YES = "yes"
    NO = "no"

class BlacklistRestoreCallback(CallbackData, prefix="visa_bl"):
    action: str
```

- [ ] **Step 3: Add ContentFilter rule for waiting_restore_reason**

In `visa_bot/features/topic/__init__.py`, add to `rules={}`:
```python
VisaTopicSG.waiting_restore_reason.state: ContentRule(
    frozenset({"text"}),
    AddGirlTemplates.blacklist_ask_reason(),  # re-prompt on wrong content type
),
```

No rules needed for `waiting_duplicate_confirm` and `waiting_blacklist_restore` — callback-only states (callbacks bypass ContentFilter).

- [ ] **Step 4: Run tests, lint, commit**

---

## Task 6: Modify photo.py — duplicate checking

This is the core change: `_process_passport` now checks duplicates before creating.

**Files:**
- Modify: `visa_bot/features/topic/handlers/add_girl/photo.py`
- Modify: `tests/visa_bot/features/topic/test_add_girl_handler.py`

- [ ] **Step 1: Add DuplicateChecker + GirlRestorer to handler deps**

`on_photo_received` and `on_document_received` now inject:
```python
checker: FromDishka[DuplicateChecker],
creator: FromDishka[GirlCreator],
restorer: FromDishka[GirlRestorer],
```

`_process_passport` receives all three.

- [ ] **Step 2: Add reply_markup param to _safe_edit**

```python
async def _safe_edit(
    bot, chat_id, message_id, text, *,
    message_thread_id=None,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    try:
        await bot.edit_message_text(
            text, chat_id=chat_id, message_id=message_id,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as e:
        ...
```

- [ ] **Step 3: Rewrite _process_passport with match/case**

After OCR, before creating girl:

```python
check_result = await checker.check_duplicates(
    passport_number=ocr_result.passport_number,
    first_name=ocr_result.first_name,
    middle_name=ocr_result.middle_name,
    date_of_birth=date_of_birth,
)

match check_result.outcome:
    case DuplicateOutcome.NO_MATCH:
        # V4a behavior — create girl, edit "⏳" → "✅"
        result = await creator.create_girl(...)
        await _safe_edit(bot, chat_id, processing_msg_id, AddGirlTemplates.girl_added(...))
        await state.set_state(None)

    case DuplicateOutcome.LEVEL1_ACTIVE:
        await _safe_edit(bot, chat_id, processing_msg_id,
            AddGirlTemplates.girl_already_in_system(...),
            message_thread_id=thread_id)
        await state.set_state(None)

    case DuplicateOutcome.LEVEL1_ARCHIVED:
        assert check_result.girl and check_result.passport
        await restorer.restore_archived(
            check_result.girl.id, check_result.passport.id, file_id)
        await _safe_edit(bot, chat_id, processing_msg_id,
            AddGirlTemplates.girl_restored_from_archive(...),
            message_thread_id=thread_id)
        await state.set_state(None)

    case DuplicateOutcome.PAUSED:
        assert check_result.girl
        await _safe_edit(bot, chat_id, processing_msg_id,
            AddGirlTemplates.girl_on_pause(available_from=check_result.girl.available_from),
            message_thread_id=thread_id)
        await state.set_state(None)

    case DuplicateOutcome.BLACKLISTED:
        assert check_result.girl and check_result.blacklist
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=AddGirlTemplates.btn_yes(),
                callback_data=BlacklistRestoreCallback(action=BlacklistRestoreAction.YES).pack()),
            InlineKeyboardButton(text=AddGirlTemplates.btn_no(),
                callback_data=BlacklistRestoreCallback(action=BlacklistRestoreAction.NO).pack()),
        ]])
        await _safe_edit(bot, chat_id, processing_msg_id,
            AddGirlTemplates.blacklist_ask_restore(reason=check_result.blacklist.reason),
            reply_markup=kb, message_thread_id=thread_id)
        await state.update_data(
            girl_id=str(check_result.girl.id),
            blacklist_id=str(check_result.blacklist.id),
        )
        await state.set_state(VisaTopicSG.waiting_blacklist_restore)

    case DuplicateOutcome.LEVEL2_CONFIRM:
        assert check_result.girl and check_result.passport
        # Delete processing message, send photo of old passport
        await bot.delete_message(chat_id, processing_msg_id)
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=AddGirlTemplates.btn_yes_its_her(),
                callback_data=DuplicateConfirmCallback(action=DuplicateConfirmAction.YES).pack()),
            InlineKeyboardButton(text=AddGirlTemplates.btn_no_different(),
                callback_data=DuplicateConfirmCallback(action=DuplicateConfirmAction.NO).pack()),
        ]])
        caption = AddGirlTemplates.found_duplicate_confirm(
            full_name=check_result.passport.full_name,
            passport_number=check_result.passport.passport_number,
        )
        if check_result.passport.file_id:
            msg = await bot.send_photo(
                chat_id, photo=check_result.passport.file_id,
                caption=caption, reply_markup=kb,
                message_thread_id=thread_id,
            )
        else:
            msg = await bot.send_message(
                chat_id, caption, reply_markup=kb,
                message_thread_id=thread_id,
            )
        await tracker.track(msg.message_id)
        # Save OCR data + found girl for confirm handler
        await state.update_data(
            ocr_last_name=ocr_result.last_name,
            ocr_first_name=ocr_result.first_name,
            ocr_middle_name=ocr_result.middle_name,
            ocr_date_of_birth=ocr_result.date_of_birth,
            ocr_passport_number=ocr_result.passport_number,
            ocr_valid_until=ocr_result.valid_until,
            ocr_full_name=ocr_result.full_name(),
            file_id=file_id,
            found_girl_id=str(check_result.girl.id),
            found_girl_was_archived=check_result.girl.status == GirlStatus.ARCHIVED,
        )
        await state.set_state(VisaTopicSG.waiting_duplicate_confirm)
```

- [ ] **Step 4: Update existing handler tests** — update `_process_passport` mock setup (add checker + restorer)
- [ ] **Step 5: Add new handler tests** — level1_active, level1_archived, paused, blacklisted, level2_confirm
- [ ] **Step 6: Run tests, lint, commit**

---

## Task 7: duplicate_confirm.py handler

Handles level 2 "Это она?" Yes/No callbacks.

**Files:**
- Create: `visa_bot/features/topic/handlers/add_girl/duplicate_confirm.py`
- Modify: `visa_bot/features/topic/handlers/add_girl/__init__.py`
- Test: `tests/visa_bot/features/topic/test_duplicate_confirm_handler.py`

- [ ] **Step 1: Create duplicate_confirm.py**

```python
def create_router() -> Router:
    router = Router(name="visa_add_girl_duplicate_confirm")

    @router.callback_query(
        VisaTopicSG.waiting_duplicate_confirm,
        DuplicateConfirmCallback.filter(F.action == DuplicateConfirmAction.YES),
    )
    @inject
    async def on_yes(callback: CallbackQuery, state: FSMContext, restorer: FromDishka[GirlRestorer]):
        """Yes → add new passport to existing girl."""
        assert callback.bot is not None
        msg = callback.message
        assert isinstance(msg, Message)
        await callback.answer()

        data = await state.get_data()
        girl_id = UUID(data["found_girl_id"])
        was_archived = data["found_girl_was_archived"]

        result = await restorer.add_passport_to_existing(
            girl_id=girl_id,
            last_name=data["ocr_last_name"],
            passport_number=data["ocr_passport_number"],
            full_name=data["ocr_full_name"],
            valid_until=parse_date(data["ocr_valid_until"]),
            file_id=data["file_id"],
        )

        dob = parse_date(data["ocr_date_of_birth"])
        if was_archived:
            text = AddGirlTemplates.girl_restored_with_new_passport(...)
        else:
            text = AddGirlTemplates.passport_updated(...)

        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot, msg.chat.id, text,
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(None)

    @router.callback_query(
        VisaTopicSG.waiting_duplicate_confirm,
        DuplicateConfirmCallback.filter(F.action == DuplicateConfirmAction.NO),
    )
    @inject
    async def on_no(callback: CallbackQuery, state: FSMContext, creator: FromDishka[GirlCreator]):
        """No → create new girl + passport."""
        assert callback.bot is not None
        msg = callback.message
        assert isinstance(msg, Message)
        await callback.answer()

        data = await state.get_data()
        result = await creator.create_girl(
            first_name=data["ocr_first_name"],
            last_name=data["ocr_last_name"],
            patronymic=data["ocr_middle_name"],
            date_of_birth=parse_date(data["ocr_date_of_birth"]),
            passport_number=data["ocr_passport_number"],
            valid_until=parse_date(data["ocr_valid_until"]),
            file_id=data["file_id"],
        )

        text = AddGirlTemplates.girl_added(...)
        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot, msg.chat.id, text,
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(None)
```

- [ ] **Step 2: Include in __init__.py** — add `create_duplicate_confirm_router()`
- [ ] **Step 3: Write handler tests** — yes_active, yes_archived, no_creates_new
- [ ] **Step 4: Run tests, lint, commit**

---

## Task 8: blacklist_restore.py handler

Handles "Восстановить?" Yes/No callbacks for blacklisted girls.

**Files:**
- Create: `visa_bot/features/topic/handlers/add_girl/blacklist_restore.py`
- Modify: `visa_bot/features/topic/handlers/add_girl/__init__.py`
- Test: `tests/visa_bot/features/topic/test_blacklist_handler.py`

- [ ] **Step 1: Create blacklist_restore.py**

```python
def create_router() -> Router:
    router = Router(name="visa_add_girl_blacklist_restore")

    @router.callback_query(
        VisaTopicSG.waiting_blacklist_restore,
        BlacklistRestoreCallback.filter(F.action == BlacklistRestoreAction.YES),
    )
    async def on_yes(callback: CallbackQuery, state: FSMContext):
        """Yes → ask for restore reason."""
        assert callback.bot is not None
        msg = callback.message
        assert isinstance(msg, Message)
        await callback.answer()
        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot, msg.chat.id, AddGirlTemplates.blacklist_ask_reason(),
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(VisaTopicSG.waiting_restore_reason)

    @router.callback_query(
        VisaTopicSG.waiting_blacklist_restore,
        BlacklistRestoreCallback.filter(F.action == BlacklistRestoreAction.NO),
    )
    async def on_no(callback: CallbackQuery, state: FSMContext):
        """No → stays in blacklist."""
        assert callback.bot is not None
        msg = callback.message
        assert isinstance(msg, Message)
        await callback.answer()
        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot, msg.chat.id, AddGirlTemplates.blacklist_stays(),
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(None)
```

- [ ] **Step 2: Include in __init__.py**
- [ ] **Step 3: Write tests** — yes transitions to waiting_restore_reason, no shows stays message
- [ ] **Step 4: Run tests, lint, commit**

---

## Task 9: restore_reason.py handler

Handles text input for blacklist restore reason.

**Files:**
- Create: `visa_bot/features/topic/handlers/add_girl/restore_reason.py`
- Modify: `visa_bot/features/topic/handlers/add_girl/__init__.py`
- Test: `tests/visa_bot/features/topic/test_blacklist_handler.py` (append)

- [ ] **Step 1: Create restore_reason.py**

```python
def create_router() -> Router:
    router = Router(name="visa_add_girl_restore_reason")

    @router.message(VisaTopicSG.waiting_restore_reason, F.text)
    @inject
    async def on_reason(message: Message, state: FSMContext, restorer: FromDishka[GirlRestorer]):
        """Text received → restore from blacklist."""
        assert message.bot is not None
        assert message.text is not None
        data = await state.get_data()
        girl_id = UUID(data["girl_id"])
        blacklist_id = UUID(data["blacklist_id"])
        reason = message.text.strip()

        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        await restorer.restore_from_blacklist(girl_id, blacklist_id, reason)

        await tracker.send_and_track(
            message.bot, message.chat.id, AddGirlTemplates.blacklist_restored(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(None)
```

- [ ] **Step 2: Include in __init__.py**
- [ ] **Step 3: Write tests** — text input restores girl, shows success
- [ ] **Step 4: Run tests, lint, commit**

---

## Task 10: Provider update

Wire new protocols in `AddGirlProvider`.

**Files:**
- Modify: `visa_bot/providers/add_girl.py`
- Modify: `visa_bot/providers/girl.py`
- Modify: `tests/visa_bot/features/topic/conftest.py`

- [ ] **Step 1: Update AddGirlProvider**

```python
class AddGirlProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def add_girl_service(
        self,
        girls: GirlWriter,
        passports: PassportWriter,
        girl_reader: GirlByIdReader,
        passport_reader: PassportByNumberReader,
        passport_current: PassportCurrentReader,
        name_reader: GirlByNameReader,
        blacklist_reader: BlacklistReader,
        blacklist_writer: BlacklistWriter,
    ) -> AnyOf[AddGirlService, GirlCreator, DuplicateChecker, GirlRestorer]:
        return AddGirlService(
            girls=girls, passports=passports, girl_reader=girl_reader,
            passport_reader=passport_reader, passport_current=passport_current,
            name_reader=name_reader, blacklist_reader=blacklist_reader,
            blacklist_writer=blacklist_writer,
        )
```

- [ ] **Step 2: Update GirlProvider** — add `GirlByNameReader` to `AnyOf`
- [ ] **Step 3: Update test conftest** — add DuplicateChecker + GirlRestorer mocks to VisaMockHolder + _VisaMockProvider
- [ ] **Step 4: Run all tests, lint, commit**

---

## Task 11: Rules update

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/development-plan.md`

- [ ] **Step 1: Update project-structure.md** — add new files, update descriptions
- [ ] **Step 2: Update development-plan.md** — mark V4b done with commit range
- [ ] **Step 3: Commit**

---

## Post-implementation checklist

1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — full test suite
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit if needed
6. `/progress` — update PROGRESS.md
