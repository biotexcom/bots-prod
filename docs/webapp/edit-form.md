# Edit Form — Business Logic Spec

Mini App form for editing contact fields during active calls.

## Fields

### name (text input)
- Not required (can be left empty)
- Min 3, max 100 characters
- Only Cyrillic or Latin letters + spaces (no digits, special chars, dots)
- Cannot mix: either all Cyrillic or all Latin
- Max 3 words (space delimiter)
- Trim spaces on edges
- Auto Title Case on save: each word capitalized (`мухаббатхон абдурахманова` → `Мухаббатхон Абдурахманова`)
- Valid: `Мухаббатхон`, `Мухаббатхон Абдурахманова`, `Мухаббатхон Абдурахманова Ботировна`, `Muhabbatxon Abduraxmanova`
- Invalid: `Мухаббатхон Abduraxmanova` (mixed), `Мухаббатхон А.` (dot), `Му` (< 3), 4+ words

### city (dropdown)
- Not required (can leave unselected)
- Fixed list: 14 Uzbekistan regions from `City` enum
- Display language depends on user's Telegram `language_code` (ru/uz)
- DB stores Russian value after Phase 74 enum migration
- Backend validates value is in allowed enum list

### age (text input, numeric)
- Not required
- Integer, 0–100
- `inputmode="numeric"` on frontend (numeric keyboard, no spinner)
- Frontend: error if not integer, < 0, > 100
- Backend: same rules
- Trainee records actual age as reported — no business restrictions

### height (text input, numeric)
- Not required
- Integer, 0–250 cm
- `inputmode="numeric"` on frontend (numeric keyboard, no spinner)
- Frontend: error if not integer, < 0, > 250
- Backend: same rules

### weight (text input, numeric)
- Not required
- Integer, 0–200 kg
- `inputmode="numeric"` on frontend (numeric keyboard, no spinner)
- Frontend: error if not integer, < 0, > 200
- Backend: same rules

### children_count (dropdown)
- Not required (can leave unselected)
- Dropdown: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
- Cannot enter custom value — select from list only
- Stores exact integer in DB
- Frontend: native `<select>`, opens OS picker
- Backend: validates integer in 0–10 range

### cesarean_count (dropdown)
- Not required (can leave unselected)
- Dropdown: 0, 1, 2, 3, 4, 5
- Cannot enter custom value — select from list only
- Stores exact integer in DB (replaces current `CesareanCount` enum — Phase 74 migration)
- Frontend: native `<select>`, opens OS picker
- Backend: validates integer in 0–5 range

### blood_type (dropdown)
- Not required (can leave unselected)
- Dropdown: I+, I-, II+, II-, III+, III-, IV+, IV-, Не знаю
- Cannot enter custom value — select from list only
- Stores enum value in DB
- Display language: "Не знаю" (ru) / "Bilmayman" (uz) — depends on Telegram language
- Frontend: native `<select>`, opens OS picker
- Backend: validates value is in allowed enum list

## Phones section
Contact can have multiple phone numbers. Displayed below the main fields.

### Phone fields
- **Country code** (dropdown): 🇺🇿 +998 (default), 🇰🇿 +7, 🇺🇦 +380, 🇲🇩 +373, 🇷🇺 +7, 🇹🇷 +90, 🇰🇬 +996
- **Phone number** (text input): `inputmode="tel"`, digits only, without country code
- **Telegram** (toggle): optional, default off
- **Telegram username** (text input): hidden by default, appears on button tap. Fixed `@` prefix (non-editable), user types only the username. 5–32 chars, Latin + digits + underscore only
- **WhatsApp** (toggle): optional, default off
- **Primary** (toggle): one phone must be primary — used for Unitalk directCall

### Phone rules
- Max 5 phones per contact
- First phone added is automatically primary
- Cannot delete primary phone (must assign another as primary first)
- Cannot delete the only phone
- Primary phone = the number Unitalk calls via directCall
- Frontend validation: digits only, length check per country code
- Backend validation: `phonenumbers.parse()` + `is_valid_number()`
- DB stores full international format: `+998901234567`

### Phone UX in Mini App
- List of phones below main fields, each showing: number, country flag, ⭐ icon if primary, Telegram/WhatsApp SVG icons
- Telegram and WhatsApp toggles use official SVG logo icons (stored in `webapp/assets/`)
- "➕ Добавить номер" / "➕ Raqam qo'shish" button (hidden when 5 phones reached)
- Tap phone → expand inline: edit number, Telegram toggle (SVG icon) + username field if on, WhatsApp toggle (SVG icon), "Make primary" button, "Delete" button
- Tap outside or collapse button to close

## Prefill
- GET API returns current contact values
- Each field prefilled with current DB value if exists
- If value is null — text input empty, dropdown shows "not selected" placeholder

## Save behavior
- Telegram MainButton text: "Обновить" / "Yangilash" (depends on language)
- MainButton hidden until form has changes (diff with original data)
- If no changes — BackButton closes Mini App, no MainButton shown
- On MainButton click: full form validation → if errors: highlight fields, don't submit → if ok: PUT request to API
- On success: close Mini App (`Telegram.WebApp.close()`)
- On backend error (any): single message "Не удалось сохранить, попробуйте ещё раз" / "Saqlab bo'lmadi, qayta urinib ko'ring"
- Backend errors (DB down, timeout) → `logger.error()` → TelegramErrorHandler → error topic with full details

## Validation
- **On blur**: validate field when user leaves it, show error under field
- **On submit**: validate all fields before sending to API
- **Backend**: same rules, rejects with 422 if invalid

### Validation messages (bilingual)
**name:**
- < 3 chars: "Минимум 3 символа" / "Kamida 3 belgi"
- > 100 chars: "Максимум 100 символов" / "Ko'pi bilan 100 belgi"
- Forbidden chars: "Только буквы" / "Faqat harflar"
- Mixed alphabets: "Не смешивайте алфавиты" / "Alifbolarni aralashtirmang"
- > 3 words: "Максимум 3 слова" / "Ko'pi bilan 3 so'z"
**age:** "От 0 до 100" / "0 dan 100 gacha"
**height:** "От 0 до 250" / "0 dan 250 gacha"
**weight:** "От 0 до 200" / "0 dan 200 gacha"
**Non-integer input (age/height/weight):** "Введите число" / "Raqam kiriting"
**Dropdowns:** no validation errors possible — select from list only

## Form states
1. **Loading** — data fetching from API. Show skeleton (grey placeholder rectangles matching form layout: input fields, dropdowns, labels). No interaction possible
2. **Load error** — GET API failed. Show "Не удалось загрузить, попробуйте ещё раз" / "Yuklab bo'lmadi, qayta urinib ko'ring" + "Повторить" / "Qayta urinish" button. Backend error → logger.error() → error topic
3. **Ready** — form filled with data, user can edit. MainButton hidden until changes detected
4. **Saving** — MainButton shows progress (showProgress), form inputs disabled, no double-submit
5. **Error** — save failed. Show error message, form re-enabled, MainButton active again for retry
6. **Success** — Mini App closes (`Telegram.WebApp.close()`)

## Bot integration
- After save: bot receives `web_app_data` message → re-renders card with updated data
- If CALL_END arrives during editing → bot stores result, shows disposition buttons after Mini App closes

## Edit button availability
- ✏️ button appears after CALL_ANSWER (trainee is talking)
- Stays visible after call ends with ANSWER result
- NOT shown if call was not answered (NOANSWER, BUSY, FAIL, etc.)

## Future optimization: SSR pre-render
Not for Phase 1 — implement if loading feels slow after measuring.
1. Trainee clicks contact → bot shows card → **server pre-renders HTML with data and caches by contact_id**
2. Trainee calls → clicks ✏️ → Mini App opens → **cached HTML served instantly, no GET request**
3. Trainee navigates to another contact / refreshes list → cache invalidated
