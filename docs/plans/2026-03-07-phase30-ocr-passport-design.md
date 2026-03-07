# Phase 30: OCR Passport + Add Trainee by Photo — Design

**Date:** 2026-03-07
**Goal:** Add trainee via passport photo: Owner sends photo → Textract OCR → Gemini validation → upsert manager with extracted name. Universal ContentFilterMiddleware. All topic templates bilingual via `_t(ru, uz)`.

## 1. Add Trainee Flow (4 steps)

```
Menu button "Add manager" (callback)
  |
Step 1 (get_id): "Enter Telegram ID" → validate format (isdigit, <=15 chars) → FSM stores telegram_id
  |
Step 2 (get_passport): "Send passport photo" → photo/document(image/*) → OcrPipeline
  → show extracted FIO as info text → auto-proceed
  |
Step 3 (get_pseudonym): "Enter pseudonym" → validate (3-50 chars) → FSM stores pseudonym
  |
Step 4 (get_email): "Enter email" → validate via email-validator → read all FSM data
  → upsert manager(telegram_id, name=pseudonym, real_name=FIO, email, role=trainee, is_active=True)
  → "Trainee saved" → state=None
```

### Decisions
- **No DB lookup** in step 1 — flow is purely for creating trainees. `upsert` handles insert-or-update automatically
- **No name confirmation** — OCR result shown as info, auto-proceed to pseudonym (fewer steps)
- **Email validation** via `email-validator` library (`check_deliverability=False` — no MX lookup)

### Inter-step data via FSM
- Step 1 stores `telegram_id: int`
- Step 2 stores `real_name: str` (FIO from OCR)
- Step 3 stores `pseudonym: str`
- Step 4 reads all, upserts manager

### Error handling in step 2
| Error | User message | Error topic | Logs |
|-------|-------------|-------------|------|
| `OcrApiError` (Textract/Gemini down) | `OcrTemplates.service_unavailable()` | Yes (technical details) | `logger.error` |
| `OcrExtractionError` (bad photo) | `OcrTemplates.unreadable_photo()` | No | `logger.warning` |
| Document with non-image MIME | `GetPassportTemplates.invalid_document_type()` | No | No |

All errors: stay in `waiting_passport_photo` state, user can retry.

### All messages tracked via FSMMessageTracker — cleaned up by "Clear".

## 2. ContentFilterMiddleware (universal, two modes)

**Move** from `features/trainee/middleware/content_filter.py` → `libs/middleware/content_filter.py` (shared).

```python
@dataclass(frozen=True, slots=True)
class ContentRule:
    allowed: frozenset[str]   # {"text"}, {"photo", "document"}, etc.
    error_msg: str
```

### Two modes

| Mode | Constructor | Behavior |
|------|------------|----------|
| Block ALL | `ContentFilterMiddleware(default_msg="...")` | Blocks every message (trainee dialog sub-router) |
| FSM rules | `ContentFilterMiddleware(default_msg="...", rules={...})` | Checks FSM state, applies matching rule |

### FSM rules mode logic
1. `CallbackQuery` → always pass through (not a `Message`)
2. No FSM state → block with `default_msg` (random text in topic)
3. FSM state has no rule → pass through to handler
4. FSM state has rule → check `message.content_type in rule.allowed`:
   - Yes → pass through
   - No → block with `rule.error_msg`

`_block()` → `event.answer(msg)` + `schedule_delete` both messages (3s auto-delete).

### Topic rules (in `setup()`)
- `waiting_csv` → `frozenset({"document"})` + UploadTemplates error
- `waiting_manager_id` → `frozenset({"text"})` + GetIdTemplates error
- `waiting_passport_photo` → `frozenset({"photo", "document"})` + GetPassportTemplates error
- `waiting_pseudonym` → `frozenset({"text"})` + GetPseudonymTemplates error
- `waiting_email` → `frozenset({"text"})` + GetEmailTemplates error

### Trainee stays as-is
`ContentFilterMiddleware(default_msg=ManagerTemplates.text_only())` — blocks all.

**Removes** `on_non_csv_in_upload` catch-all handler (middleware handles it now).

## 3. OCR Pipeline

```
libs/ocr/
  __init__.py
  models.py              # PassportOcrResult (frozen dataclass)
  templates.py           # OcrTemplates (service_unavailable, unreadable_photo) — reusable across projects
  errors.py              # OcrError, OcrApiError, OcrExtractionError
  textract_service.py    # TextractService
  gemini_service.py      # GeminiService
  ocr_pipeline.py        # OcrPipeline (orchestrator)
```

### PassportOcrResult
```python
@dataclass(frozen=True, slots=True)
class PassportOcrResult:
    last_name: str | None
    first_name: str | None
    middle_name: str | None  # may be None for Uzbek passports

    def full_name(self) -> str:
        return " ".join(p for p in (self.last_name, self.first_name, self.middle_name) if p)
```

### TextractService (APP scope)
- `async recognize(image_bytes: bytes) -> str` — AWS Textract `detect_document_text` → raw text
- `@stamina.retry(on=(ClientError, TimeoutError), attempts=3, timeout=15)`
- Raises `OcrApiError` on non-retryable failure

### GeminiService (APP scope, lazy client + `Semaphore(5)`)
- `async extract_name(raw_text: str) -> PassportOcrResult` — Gemini prompt → JSON → result
- Returns `PassportOcrResult` with None fields if can't extract → raises `OcrExtractionError`
- Raises `OcrApiError` on API failure

### OcrPipeline (APP scope, orchestrator)
- `async recognize(file_id: str, bot: Bot) -> PassportOcrResult`
- Steps: `bot.download(file_id)` → `to_thread(preprocess)` → TextractService → GeminiService → result
- Preprocess: resize large images (max 2000px side) in `asyncio.to_thread`

### Custom errors in `libs/ocr/errors.py`
- `OcrError(CallBotError)` — base
- `OcrApiError(OcrError)` — Textract/Gemini API failure
- `OcrExtractionError(OcrError)` — can't extract name from text

### OcrTemplates in `libs/ocr/templates.py` (reusable)
- `service_unavailable()` — `_t(ru="...", uz="...")`
- `unreadable_photo()` — `_t(ru="...", uz="...")`

## 4. Templates split + bilingual

### TopicTemplates → `templates/` directory
Current single class splits into per-handler files:

```
call_bot/features/topic/templates/
  __init__.py              # re-exports all template classes
  menu.py                  # MenuTemplates: menu_header, btn_*, no_access
  upload.py                # UploadTemplates: request_csv_file, import_result, import_error, invalid_file, processing
  clear.py                 # ClearTemplates: cleared
  get_id.py                # GetIdTemplates: enter_manager_id, invalid_manager_id
  get_passport.py          # GetPassportTemplates: ask_passport_photo, processing_photo, passport_result, invalid_document_type
  get_pseudonym.py         # GetPseudonymTemplates: ask_pseudonym, invalid_pseudonym
  get_email.py             # GetEmailTemplates: ask_email, invalid_email, trainee_saved
  trainee_list.py          # TraineeListTemplates: list/card/format_name/btn_*/activated/deactivated
```

All methods migrated to `_t(ru=..., uz=...)`.

## 5. Config + DI + Protocols

### Config (call_bot/config.py)
New fields (empty defaults — bot starts without them):
- `gemini_api_key: str = ""`
- `aws_access_key_id: str = ""`
- `aws_secret_access_key: str = ""`
- `aws_region: str = "us-east-1"`

### Protocol (call_bot/services/protocols.py)
```python
@runtime_checkable
class PassportRecognizer(Protocol):
    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult: ...
```

### DI (call_bot/providers/ocr.py)
`OcrProvider` (APP scope): TextractService, GeminiService, OcrPipeline.
Returns `AnyOf[OcrPipeline, PassportRecognizer]`.

## 6. Model + States

### Manager model
Add `email: str | None = None` to `call_bot/models/manager.py`. No DB migration needed (column exists).

### TopicSG states
Add: `waiting_passport_photo`, `waiting_pseudonym`, `waiting_email`.

### Handler directory structure
```
handlers/add_trainee/
  __init__.py           # create_router() assembles sub-routers
  get_id.py             # step 1: on_add_manager (callback), on_manager_id_entered
  get_passport.py       # step 2: on_passport_received
  get_pseudonym.py      # step 3: on_pseudonym_entered
  get_email.py          # step 4: on_email_entered + save
```

### Dependencies
- `pyproject.toml` — add `email-validator`
- `pyproject.toml` — add `boto3` (AWS Textract)
- `pyproject.toml` — add `google-generativeai` (Gemini)
- `pyproject.toml` — add `Pillow` (image preprocessing)

## 7. Error notification

For `OcrApiError` — handler sends to BOTH:
1. **Owner topic** (`owner_thread_id`) — friendly bilingual `OcrTemplates.service_unavailable()`
2. **Error topic** (`error_topic_id`) — technical: traceback, file_id, error details
