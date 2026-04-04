# Edit Form — Business Logic Spec

Mini App form for editing contact fields during active calls.

## Visual design

### Layout
- **2 sections**: "Контактные данные" (all 8 fields) + "Телефоны" (phone list)
- iOS-style grouped table: rounded groups (`border-radius: 12px`) on secondary background, rows separated by 0.5px hairline dividers (inset from left edge)
- Section labels: uppercase, small font, muted color, above each group
- Colors: Telegram `var(--tg-theme-*)` CSS variables — adapts to user's light/dark theme automatically
- Touch targets: minimum 44px height per row
- Font: 16px minimum on inputs (prevents iOS auto-zoom)

### Field rows
- Each row: emoji icon (left) + label + value/input (right-aligned)
- Text inputs: transparent background, right-aligned text, placeholder when empty
- Dropdowns (city, children_count, cesarean_count, blood_type): value + chevron `›`, tap opens native `<select>` (OS picker)
- Numeric inputs (age, height, weight): `inputmode="numeric"` — numeric keyboard, no spinner

### Phone list
- Each phone row: ⭐ (if primary) + country flag + formatted number + badge icons (T = Telegram blue, W = WhatsApp green)
- "➕ Добавить номер" / "➕ Raqam qo'shish" button at bottom (hidden when 5 phones reached)
- Tap phone → **bottom sheet** with overlay (dimmed background)

### Phone bottom sheet
- Slide-up panel with drag handle, rounded top corners
- Title: flag + full number (edit mode) or "Новый номер" / "Yangi raqam" (add mode)
- Fields:
  - Country code: label + value with flag + chevron (tap → native select with 7 countries)
  - Phone number: label + text input (`inputmode="tel"`)
  - Telegram toggle: badge icon + label + iOS-style switch. When ON → @username input appears below (fixed `@` prefix, placeholder "username")
  - WhatsApp toggle: badge icon + label + iOS-style switch
- Buttons (edit mode): "⭐ Сделать основным" / "⭐ Asosiy qilish" + "Удалить" / "O'chirish" (red)
- Buttons (add mode): "Отмена" / "Bekor qilish" (grey) + "Добавить" / "Qo'shish" (blue)

### Loading state
- Simplified shimmer skeleton: 2 rounded group blocks with 3-4 shimmer bars each
- Moving gradient animation (like Instagram/Facebook loading)
- Matches section layout (larger block for fields, smaller for phones)
- No interaction possible during loading

### Load error state
- Centered: ⚠️ icon (large) + error message + "Повторить" / "Qayta urinish" button
- BackButton closes Mini App

### Saving state
- Form dimmed + disabled (opacity 0.5, pointer-events none)
- MainButton shows spinner + "Сохранение..." / "Saqlanmoqda..."
- BackButton disabled
- No double-submit possible

### Save error state
- Red toast above MainButton: "Не удалось сохранить, попробуйте ещё раз" / "Saqlab bo'lmadi, qayta urinib ko'ring"
- Toast disappears after 3 seconds
- Form re-enabled, MainButton active for retry

### Success state
- Green checkmark circle ✓ + "Сохранено" / "Saqlandi" overlay
- Shown for 0.5s, then `Telegram.WebApp.close()`
- Bot receives `web_app_data` message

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
- **Telegram username** (text input): hidden by default, appears when Telegram toggle ON. Fixed `@` prefix (non-editable), user types only the username. 5–32 chars, Latin + digits + underscore only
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
- List of phones below main fields, each showing: number, country flag, ⭐ icon if primary, T/W badge icons
- Telegram and WhatsApp badges: small rounded squares (T blue #2AABEE, W green #25D366)
- "➕ Добавить номер" / "➕ Raqam qo'shish" button (hidden when 5 phones reached)
- Tap phone → bottom sheet slides up with dimmed overlay
- Tap overlay or swipe down → closes bottom sheet
- Add new phone → same bottom sheet, empty fields, focus on number input, buttons: Cancel / Add

## Prefill
- GET API returns current contact values
- Each field prefilled with current DB value if exists
- If value is null — text input empty, dropdown shows "not selected" placeholder

## Save behavior
- Telegram MainButton text: "Обновить" / "Yangilash" (depends on language)
- MainButton hidden until form has changes (diff with original data)
- If no changes — BackButton closes Mini App, no MainButton shown
- On MainButton click: full form validation → if errors: highlight fields, don't submit → if ok: PUT request to API
- On success: green checkmark overlay for 0.5s → close Mini App (`Telegram.WebApp.close()`)
- On backend error (any): red toast "Не удалось сохранить, попробуйте ещё раз" / "Saqlab bo'lmadi, qayta urinib ko'ring", toast disappears after 3s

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
1. **Loading** — shimmer skeleton (2 rounded group blocks with gradient animation). No interaction possible
2. **Load error** — centered ⚠️ icon + "Не удалось загрузить, попробуйте ещё раз" / "Yuklab bo'lmadi, qayta urinib ko'ring" + "Повторить" / "Qayta urinish" button. Backend error → logger.error() → error topic
3. **Ready** — form filled with data, user can edit. MainButton hidden until changes detected
4. **Saving** — form dimmed + disabled, MainButton shows spinner + "Сохранение..." / "Saqlanmoqda...", no double-submit
5. **Save error** — red toast above MainButton, form re-enabled, MainButton active for retry. Toast auto-hides after 3s
6. **Success** — green ✓ overlay + "Сохранено" / "Saqlandi" for 0.5s → Mini App closes (`Telegram.WebApp.close()`)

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
