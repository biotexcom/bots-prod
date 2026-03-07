# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: next TBD
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–30.
## Phase 30 (done: 79e84eb) — OCR passport + add trainee by photo
**Goal:** Add trainee via passport photo: Owner sends photo → Textract OCR → Gemini validation → upsert manager with extracted name. Universal ContentFilterMiddleware. All templates bilingual via `_t(ru, uz)`.
**Scope:**
### A. OCR pipeline in `libs/ocr/`
- `libs/ocr/__init__.py`
- `libs/ocr/models.py` — `PassportOcrResult(frozen dataclass)`: `last_name`, `first_name`, `middle_name` (all `str | None`)
- `libs/ocr/textract_service.py` — `TextractService`: AWS Textract API → raw text from image
- `libs/ocr/gemini_service.py` — `GeminiService`: validate/structure raw text → `PassportOcrResult`. Lazy client, `Semaphore(5)`
- `libs/ocr/ocr_pipeline.py` — `OcrPipeline`: download from Telegram (`bot.download`) → preprocess (resize/normalize in `to_thread`) → Textract → Gemini → result
### B. Universal ContentFilterMiddleware
- Move from `call_bot/features/trainee/middleware/content_filter.py` → `libs/middleware/content_filter.py`
- `ContentRule(frozen dataclass)`: `allowed: frozenset[str]`, `error_msg: str`
- `ContentFilterMiddleware(default_msg, rules=None)` — two modes:
  - `rules=None` → block ALL messages (trainee dialog sub-router, current behavior)
  - `rules={state: ContentRule}` → FSM-based: no state → block; wrong content_type → block with rule's error_msg
- `_block()` → `event.answer(msg)` + `schedule_delete` both messages (user + bot reply)
- CallbackQuery → always pass through (`isinstance(event, Message)` guard)
- No templates in middleware — each feature's template files provide error messages for rules
- Trainee: `ContentFilterMiddleware(default_msg=ManagerTemplates.text_only())` on dialog sub-router
- Topic: `ContentFilterMiddleware(default_msg=MenuTemplates.use_menu_buttons(), rules={...})` on topic router (message only)
### C. Rewrite add_trainee flow
- Split `add_trainee.py` → `handlers/add_trainee/` directory:
  - `__init__.py` — `create_router()` includes all sub-routers
  - `get_id.py` — step 1: get Telegram ID
    1. `on_add_manager` (callback) → ask for Telegram ID (tracked via FSMMessageTracker)
    2. `on_manager_id_entered` (`TopicSG.waiting_manager_id`) → validate (isdigit, len ≤ 15), check DB, if not found → `state.update_data(telegram_id=...)` → FSM `waiting_passport_photo`
  - `get_passport.py` — step 2: get passport photo
    3. `on_passport_received` (`TopicSG.waiting_passport_photo, F.photo | F.document`):
       - `message.photo` → `file_id = photo[-1].file_id`
       - `message.document` → check MIME `image/*`, non-image → tracked error reply + return
       - `_process_passport(file_id)` → tracked «Обрабатываю...» → `OcrPipeline` → show extracted name → `state.update_data(real_name=...)` → FSM `waiting_pseudonym`
  - `get_pseudonym.py` — step 3: get pseudonym
    4. `on_pseudonym_entered` (`TopicSG.waiting_pseudonym`) → validate (3–15 chars) → `state.update_data(pseudonym=...)` → FSM `waiting_email`
  - `get_email.py` — step 4: get email + save
    5. `on_email_entered` (`TopicSG.waiting_email`) → validate via `email-validator` lib → read all from `state.get_data()` → upsert manager(`telegram_id`, `name=pseudonym`, `real_name=ФИО`, `email`, `is_active=True`) → tracked «Стажёр сохранён» → `state.set_state(None)`
  - No catch-all handlers — ContentFilterMiddleware blocks wrong content_type
  - ALL messages tracked via `FSMMessageTracker` (user input + bot replies + errors) for `/clear` cleanup
  - Inter-step data via `state.update_data()`: `telegram_id` (1→4), `real_name` (2→4), `pseudonym` (3→4)
- ContentFilterMiddleware rules for topic (in `setup()`): `waiting_csv` → document, `waiting_manager_id` → text, `waiting_passport_photo` → photo+document, `waiting_pseudonym` → text, `waiting_email` → text
- `call_bot/features/topic/states.py` — add `waiting_passport_photo`, `waiting_pseudonym`, `waiting_email`
- DB migration: add `email text` column to `managers` table
- `call_bot/models/manager.py` — add `email: str | None = None`
- `pyproject.toml` — add `email-validator` dependency
### C2. Split TopicTemplates → `templates/` directory
- `templates/__init__.py` — re-export all template classes
- `templates/menu.py` — `MenuTemplates`: menu_header, btn_*, no_access
- `templates/upload.py` — `UploadTemplates`: request_csv_file, import_result, import_error, invalid_file, processing
- `templates/clear.py` — `ClearTemplates`: cleared
- `templates/get_id.py` — `GetIdTemplates`: enter_manager_id, invalid_manager_id, manager_not_found, manager_link
- `templates/get_passport.py` — `GetPassportTemplates`: ask_passport_photo, processing_photo, passport_result, invalid_photo_format, retake_photo
- `templates/get_pseudonym.py` — `GetPseudonymTemplates`: ask_pseudonym, invalid_pseudonym
- `templates/get_email.py` — `GetEmailTemplates`: ask_email, invalid_email, trainee_saved
- `templates/trainee_list.py` — `TraineeListTemplates`: manager_list_header, manager_list_item, manager_list_empty, manager_card, format_name, btn_activate, btn_deactivate, btn_back_to_list, manager_activated, manager_deactivated
- Middleware error messages defined in each handler's template file (no separate middleware templates)
- ALL templates bilingual: `_t(ru=..., uz=...)` from `libs.i18n` — language auto-detected by LangMiddleware from Telegram settings
- Migrate ALL existing topic templates to `_t(ru, uz)` — add Uzbek text to every method in split template files
### D. Config + DI + Protocols
- `call_bot/config.py` — add `gemini_api_key`, `aws_access_key_id`, `aws_secret_access_key`, `aws_region`
- `call_bot/services/protocols.py` — add `PassportRecognizer(Protocol)`: `recognize(file_id, bot) -> PassportOcrResult`
- `call_bot/providers/ocr.py` — `OcrProvider` (APP scope): TextractService, GeminiService, OcrPipeline; returns `AnyOf[OcrPipeline, PassportRecognizer]`
- Handler DI: `get_id.py` → `FromDishka[ManagerAuthChecker]`, `get_passport.py` → `FromDishka[PassportRecognizer]`, `get_email.py` → `FromDishka[ManagerBulkWriter]`
### E. Tests
- Unit: `TextractService`, `GeminiService`, `OcrPipeline` (mocked external APIs)
- Unit: `TopicContentFilterMiddleware` (FSM state check)
- Integration: add_trainee photo flow (MockTelegramBot)
### Rules to update after Phase 30
- `project-structure.md` — add `libs/ocr/`, `libs/middleware/`, `providers/ocr.py`, `handlers/add_trainee/` directory, `templates/` directory
- `middleware.md` — document ContentFilterMiddleware (two modes, rules dict, `_block()`)
- `dependency-injection.md` — add OcrProvider, PassportRecognizer protocol
- `handlers.md` — document passport photo flow pattern, multi-step handler directory
- `templates.md` — update: templates now in directory per handler, topic also uses `_t(ru, uz)`
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
Then write the plan applying this knowledge. Skipping is **not allowed**.
## Workflow
- One phase = one clean session
- Plan checklist BEFORE writing code (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- Do NOT start the next phase without /clear — stale context causes mistakes
