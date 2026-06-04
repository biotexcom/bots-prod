# Edit Form — Business Logic Spec

Mini App form for editing contact fields during active calls.

## Visual design

### Layout — iOS grouped table
- **3 sections** on gray page background (`--ios-bg-grouped`):
  - "Personal Info" — 4 inline input cells (name, city, age, height, weight — city removed from Details, added here as input)
  - "Details" — 4 drill-down picker cells (city, children_count, cesarean_count, blood_type)
  - "Phones" — phone rows + "Add Phone" button
- White section cards with 10px border-radius, separated by gray gaps
- Section headers: 13px uppercase muted text above each card
- Rows separated by 0.33–0.5px Retina hairline dividers (inset 20px from left)
- Colors: `--ios-*` CSS custom properties mapped from Telegram `var(--tg-theme-*)` — auto dark/light
- Touch targets: 44px minimum height per row
- Font: Inter (Google Fonts), 17px body with -0.41px letter-spacing, 16px minimum on inputs (prevents iOS auto-zoom)
- Desktop adaptation: `@media (hover: hover)` — 15px font, 38px cells, 25x25 icons

### Field rows — icons + cells
- Each row has a 29x29 colored square icon (white SVG on colored background) on the left
- **Input cells** (name, age, height, weight): right-aligned inline text input, em dash `—` as placeholder when empty
- **Picker cells** (city, children_count, cesarean_count, blood_type): display current value + chevron (SVG data URI), tap pushes a fullscreen picker screen via nav stack
- Numeric inputs: `inputmode="numeric"` — numeric keyboard, no spinner

### Drill-down pickers
- `pushPicker()` pushes a new screen with navigation bar (title + back) and a scrollable list of options
- Current selection shown with blue checkmark
- Tapping an option selects it and auto-pops back to the form (350ms transition)
- Used for: city (14 regions), children_count (0–10), cesarean_count (0–5), blood_type (9 values), country code (7 countries)
- No native `<select>` elements — all selection via push navigation

### Push navigation
- `createNavStack(container)` manages screen stack with iOS-style transitions
- 350ms cubic-bezier(0.2, 0.9, 0.3, 1) slide animation, -30% parallax on background screen, 7% dimming overlay
- Edge swipe back gesture: 20px trigger zone, 35% threshold to complete
- Scroll position saved/restored per screen
- BackButton auto-managed: hidden on root, shown on pushed screens

### Phone list
- Each phone row: country flag + formatted number + badge icons (T = Telegram blue, W = WhatsApp green) + star if primary
- "Add Phone" / "Raqam qo'shish" button at bottom (hidden when 5 phones reached)
- Tap phone → **push navigation** to phone edit screen (replaces old bottom sheet)

### Phone edit screen (push)
- Navigation bar: "Cancel" (left) / title / "Done" (right, blue tint)
- Country code: picker cell → nested push (navigation depth 3: form → phone → country)
- Phone number: input cell with `inputmode="tel"`
- Telegram toggle: iOS toggle switch (51x31, circular knob, haptic). When ON → @username input appears below. Toggle OFF hides username but preserves value (not cleared)
- WhatsApp toggle: iOS toggle switch
- Phone number: blur validation (length per country). Input mask auto-formats digits (e.g. "90 123-45-67")
- "Make Primary" + "Delete" — action buttons, always visible in edit mode (hidden in add mode)

#### Action button states

| Button | Enabled | Disabled |
|---|---|---|
| Сделать основным | Phone is NOT primary | Phone is already primary |
| Удалить | Phone is NOT primary AND there are other phones | Phone IS primary OR it's the only phone |

Disabled buttons use `opacity: 0.3`, `pointer-events: none`. "Delete" triggers `tg.showConfirm()` before deletion

### iOS toggle switches
- 51x31px track with circular knob (sized via CSS calc, auto-adapts to desktop)
- No squeeze animation — knob stays circular
- Haptic feedback via `tg.HapticFeedback.impactOccurred("medium")`
- Green track when on, gray when off
- Click only on toggle itself (not text label)

### Input validation
- **On blur:** error shown below section with field name prefix (e.g. "Имя: минимум 3 символа")
- **On submit:** same validation as guard before save
- **Input filtering:** name accepts only letters+spaces, numeric fields accept only digits
- **City label:** "Область" / "Viloyat" (region, not city)

### Loading state
- Shimmer skeleton matching section layout (ios-skeleton component)
- Pulse animation on gray placeholder bars
- No interaction possible during loading

### Load error state
- Centered: icon + error message + "Retry" / "Qayta urinish" button
- BackButton closes Mini App

### Saving state
- Form dimmed + disabled (opacity reduction, pointer-events none)
- MainButton shows spinner + "Saving..." / "Saqlanmoqda..."
- BackButton disabled
- No double-submit possible

### Save error state
- Toast notification with backdrop-blur: "Could not save, try again" / "Saqlab bo'lmadi, qayta urinib ko'ring"
- Toast disappears after 3 seconds
- Form re-enabled, MainButton active for retry

### Success state
- Green checkmark circle + "Saved" / "Saqlandi" overlay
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

### city (drill-down picker)
- Not required (can leave unselected)
- Fixed list: 14 Uzbekistan regions from `City` enum
- Display language depends on user's Telegram `language_code` (ru/uz)
- DB stores Russian value after Phase 74 enum migration
- Backend validates value is in allowed enum list
- Frontend: drill-down picker via `pushPicker()` (fullscreen list with checkmark)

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

### children_count (drill-down picker)
- Not required (can leave unselected)
- Options: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
- Cannot enter custom value — select from list only
- Stores exact integer in DB
- Frontend: drill-down picker via `pushPicker()` (fullscreen list with checkmark)
- Backend: validates integer in 0–10 range

### cesarean_count (drill-down picker)
- Not required (can leave unselected)
- Options: 0, 1, 2, 3, 4, 5
- Cannot enter custom value — select from list only
- Stores exact integer in DB (replaces current `CesareanCount` enum — Phase 74 migration)
- Frontend: drill-down picker via `pushPicker()` (fullscreen list with checkmark)
- Backend: validates integer in 0–5 range

### blood_type (drill-down picker)
- Not required (can leave unselected)
- Options: I+, I-, II+, II-, III+, III-, IV+, IV-, Не знаю
- Cannot enter custom value — select from list only
- Stores enum value in DB
- Display language: "Не знаю" (ru) / "Bilmayman" (uz) — depends on Telegram language
- Frontend: drill-down picker via `pushPicker()` (fullscreen list with checkmark)
- Backend: validates value is in allowed enum list

## Phones section
Contact can have multiple phone numbers. Displayed below the main fields.

### Phone fields
- **Country code** (drill-down picker): 🇺🇿 +998 (default), 🇰🇿 +7, 🇺🇦 +380, 🇲🇩 +373, 🇷🇺 +7, 🇹🇷 +90, 🇰🇬 +996. Nested push (nav depth 3: form → phone → country)
- **Phone number** (text input): `inputmode="tel"`, digits only, without country code
- **Telegram** (toggle): optional, default off
- **Telegram username** (text input): hidden by default, appears when Telegram toggle ON. Fixed `@` prefix (non-editable), user types only the username. 5–32 chars, Latin + digits + underscore only
- **WhatsApp** (toggle): optional, default off
- **Primary** (toggle): one phone must be primary — used for Unitalk directCall. The primary may be tapped on a phone of **any** country; the form no longer blocks a foreign primary (Phase B). The server then guarantees the star ends up on an Uzbek number whenever one exists (any valid Uzbek number — mobile or landline — is dialable; only foreign numbers are not).

### Phone rules
- Max 5 phones per contact
- First phone added is automatically primary
- Cannot delete primary phone (must assign another as primary first)
- Cannot delete the only phone
- Primary phone = the number Unitalk calls via directCall
- **Primary may be any country on the client; the server fixes the star on save** (Phase B). The two old client-side blocks (in «Сделать основным» and «Готово») are removed — `phone-edit.js` no longer rejects a foreign primary, and the `primary_must_be_uz` error string is deleted. On save, `normalize_phones` moves the star onto an Uzbek number if the contact has one (respecting a star already on an Uzbek number), and computes `has_uz_phone`. A contact with no Uzbek number keeps its star where it is but is not dialable.
- Frontend validation: digits only, length check per country code (the only client-side gate that remains)
- Backend validation: `parse_phone_for_form()` (Variant-A 7-country whitelist) per phone → `unsupported_country` (valid number outside the 7) / `invalid_phone` (unparseable)
- DB stores full international format: `+998901234567`

### Phone UX in Mini App
- List of phones below main fields, each showing: country flag, formatted number, T/W badge icons, star if primary
- Telegram and WhatsApp badges: small rounded squares (T blue #2AABEE, W green #25D366)
- "Add Phone" / "Raqam qo'shish" button at bottom (hidden when 5 phones reached)
- Tap phone → push navigation to phone edit screen (iOS-style slide transition)
- Back via BackButton, edge swipe, or Cancel button on navbar
- Add new phone → same push screen, empty fields, navbar: Cancel / Done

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
**phone (server 422 codes → bilingual text):**
- `too_many_phones`: "Не более 5 номеров" / "5 tadan ko'p bo'lmasin"
- `exactly_one_primary`: "Нужен ровно один основной номер" / "Aniq bitta asosiy raqam kerak"
- `invalid_phone`: "Неверный номер" / "Raqam noto'g'ri"
- `unsupported_country` (Phase B — valid number outside the 7): "Этот код страны не поддерживается" / "Bu davlat kodi qo'llab-quvvatlanmaydi"
**Pickers:** no validation errors possible — select from list only

## Form states
1. **Loading** — shimmer skeleton (2 rounded group blocks with gradient animation). No interaction possible
2. **Load error** — centered ⚠️ icon + "Не удалось загрузить, попробуйте ещё раз" / "Yuklab bo'lmadi, qayta urinib ko'ring" + "Повторить" / "Qayta urinish" button. Backend error → logger.error() → error topic
3. **Ready** — form filled with data, user can edit. MainButton hidden until changes detected
4. **Saving** — form dimmed + disabled, MainButton shows spinner + "Сохранение..." / "Saqlanmoqda...", no double-submit
5. **Save error** — red toast above MainButton, form re-enabled, MainButton active for retry. Toast auto-hides after 3s
6. **Success** — green ✓ overlay + "Сохранено" / "Saqlandi" for 0.5s → Mini App closes (`Telegram.WebApp.close()`)

## Bot integration
- After save: `PUT /api/webapp/form/{contact_id}` re-renders both the call_bot card AND the potential card (if the trainee has the potential card open for that contact). See `docs/potential/main-card.md` §28 for the potential card re-render spec.
- If CALL_END arrives during editing → bot stores result, shows disposition buttons after Mini App closes

## Edit button availability
- ✏️ button appears after CALL_ANSWER (trainee is talking)
- Stays visible after call ends with ANSWER result
- NOT shown if call was not answered (NOANSWER, BUSY, FAIL, etc.)

## Create mode (W13)
The same form supports creating new contacts. See `docs/webapp/add-contact.md` for the full spec.
Key differences from edit mode:
- URL: `/webapp?mode=create` (no `contact_id`)
- No API fetch on load — empty form mounted directly
- Name required (edit mode: optional)
- At least one phone required (edit mode: phones already exist from DB)
- Save: `POST /api/webapp/contact` instead of `PUT /api/webapp/form/{id}`
- Navbar title: "Добавить анкету" instead of "Редактирование"
- MainButton: "Добавить анкету" instead of "Обновить"

## Future optimization: SSR pre-render
Not for Phase 1 — implement if loading feels slow after measuring.
1. Trainee clicks contact → bot shows card → **server pre-renders HTML with data and caches by contact_id**
2. Trainee calls → clicks ✏️ → Mini App opens → **cached HTML served instantly, no GET request**
3. Trainee navigates to another contact / refreshes list → cache invalidated
