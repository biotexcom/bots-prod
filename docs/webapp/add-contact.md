# Add Contact — Business Logic Spec

Mini App form for creating new contacts from the batch list.

## Entry point
- Trainee taps "+" button in batch list
- Button opens Mini App via `WebAppInfo(url="{webapp_url}?mode=create")`
- No `contact_id` in URL — form opens empty

## URL params
- `mode=create` — triggers create mode (no API fetch, empty form)
- No `contact_id` — not needed, contact doesn't exist yet

## Form behavior
- Same form layout as edit mode: 3 sections (Personal Info, Details, Phones)
- All fields start empty (null/no selection)
- Phone list starts empty — "Добавить телефон" button visible

## Titles and buttons
- Navbar title: "Добавить анкету" / "Anketa qo'shish"
- Navbar save button: "Добавить" / "Qo'shish"
- MainButton text: "Добавить анкету" / "Anketa qo'shish"
- MainButton hidden until form has any data (dirty tracking — same as edit)

## Validation (stricter than edit mode)
- **Name required**: must be filled (3+ chars). Error: "Введите имя" / "Ismni kiriting"
- **At least one phone required**: cannot create a contact without a phone number for Unitalk. Error below phone section: "Добавьте хотя бы один номер" / "Kamida bitta raqam qo'shing"
- All other validation rules same as edit mode (name format, numeric ranges, phone format)

## Save flow
- MainButton click → full validation → if errors: highlight, don't submit
- If valid: `POST /api/webapp/contact` with form data + phones
- Auth: same `Authorization: tma {initData}` header
- On success: green checkmark overlay for 0.5s → close Mini App
- On error: red toast (same as edit mode)

## Backend contract (Phase 84)
- `POST /api/webapp/contact` — creates contact in `contacts` + `contact_phones`
- Request body: same structure as PUT form update (`name`, `city`, `age`, `height`, `weight`, `children_count`, `cesarean_count`, `blood_type`, `phones[]`)
- Auth: `get_telegram_user` from initData — `assigned_to = user.id`
- Sets `disposition = manually_added` on the new contact
- Returns `{ contact_id: number }`

## Error handling
- 401 (expired session) → alert "Session expired" → close
- 422 (validation error) → toast with error detail
- Network error → toast with generic error message
- Same pattern as edit mode error handling
