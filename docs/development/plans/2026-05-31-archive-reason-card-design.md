# Phase — Archive-reason in обзвон card (expandable) — Design

> Status: design approved (user, 2026-05-31). Next step: write the TDD plan
> (`superpowers:writing-plans`) → `docs/plans/2026-05-31-archive-reason-card.md`.

## Problem

When a re-registered lead (e.g. via ad-intake) opens in the обзвон card, the
bottom "archive history" block shows a generic «архив» instead of the REAL
last reason she was archived:
- archived from **Потенциальные** → real reason (doctor's note / manager's
  free text like «камни в почках», «злостный нарушитель») lives in
  `candidate_events` (`contact_archived` event → `payload.full_ru/full_uz`),
  but `move_to_trash` hardcodes `trash_reason='archived_by_manager'`, so the
  card never sees it.
- archived from **обзвон** → `trash_reason` holds a real disposition value
  (`rejected`/`wrong_gender`/`not_exists`/`wrong_number`) or `dead_number`,
  which DOES map to a readable label today.

The renderer `_reason_label()` only knows the 4 trash dispositions +
`dead_number`; everything else (including `archived_by_manager`) falls back to
«архив». So the doctor/manager reason is invisible in the card.

## Goal

The обзвон card shows the **latest** archive reason as a Telegram
**expandable blockquote**:

```
🗑 Ранее была в архиве
<blockquote expandable>21.05.2026 — камни в почках</blockquote>
```

- archived from Потенциальные → description = free text `full_ru`/`full_uz`
- archived from обзвон → description = readable disposition label (already exists
  via `DispositionTemplates.selected_text`)
- header line «🗑 Ранее была в архиве» stays; icon is the trash can 🗑
  (was 🗂)
- the «дата — описание» line is the expandable body (not a plain ▍ line)
- always the **latest** archive record (newest event / newest trash row)

## Decisions (all locked with user)

1. **Show description only** — NOT the category (`reason_code` like «отказ
   врача»). User explicitly chose «без категории, только описание».
2. **Keep the header** «🗑 Ранее была в архиве».
3. **Icon = 🗑** (trash can), replacing 🗂.
4. **Expandable** — the `дата — описание` line is wrapped in
   `<blockquote expandable>` (reuse the existing accordion pattern), not a
   plain text line.
5. **Latest record** — newest `contact_archived` event for the Потенциальные
   path; for обзвон, the newest trash row (current behaviour).
6. **Source of the Потенциальные reason** = `candidate_events` (Variant B —
   read from the event store, do NOT change what `move_to_trash` writes).
   `trash_reason` stays untouched.
7. **Bilingual** RU/UZ, HTML-escaped, `parse_mode=HTML` (already on the card).

## Data flow / matching

A re-registered contact has a NEW `contacts.id`. The archive event is keyed to
the OLD id, preserved in `contacts_trash.id` (migration 005) and surviving the
trash copy because `candidate_events.contact_id`'s CASCADE was removed (005).
Link new → old strictly by **phone**:

```
call_bot.contact_phones            (new live contact, by contact_id)
  → cp.phone = cpt.phone
call_bot.contact_phones_trash cpt
  → cpt.contact_trash_id = ct.id
call_bot.contacts_trash ct         (ct.id == OLD contact_id == trashed_at source)
  → LEFT JOIN call_bot.candidate_events ce
       ON ce.contact_id = ct.id AND ce.event_type = 'contact_archived'
ORDER BY ct.trashed_at DESC, ce.created_at DESC
LIMIT 1
```

- `ct.trashed_at` → the date shown.
- `ce.payload->>'full_ru'` / `full_uz` → Потенциальные reason text (when the
  event exists).
- `ct.trash_reason` → обзвон fallback (disposition value / `dead_number`).
- `count(*) OVER ()` over the trash rows → "(N раз)" header variant (kept).

No cross-project import: the query runs on the shared `call_bot` schema
directly from `ContactPhoneRepository` (same established pattern as today's
`get_archive_history_by_contact` and the way `potential` reaches `call_bot`
tables). `candidate_events` is a physical table in that schema.

## Description resolution (render)

Priority for the expandable description text:
1. Потенциальные event present AND `full_ru`/`full_uz` non-empty (current lang,
   cross-lang fallback) → that free text.
2. Потенциальные event present but text empty (e.g. `reason_code=auto_criteria`)
   → a short bilingual label by `reason_code`
   (`auto_criteria` → «не подходит по критериям» / `doctor_reject_reused` →
   «отказ врача» / `manager_custom` → «решение менеджера»). Append-only map,
   never drop a key (database.md backward-read rule).
3. No event (archived from обзвон) → `DispositionTemplates.selected_text(
   trash_reason)` for the 4 trash dispositions, «мёртвый номер» for
   `dead_number`, else «архив».

Final visible line inside the blockquote: `«{dd.mm.yyyy} — {description}»`.

## Files affected (for the plan)

| File | Action |
|---|---|
| `call_bot/models/archive_history.py` | Add `full_ru/full_uz/reason_code` (or a nested reason) — keep `reason` (trash_reason) for the обзвон fallback |
| `call_bot/repositories/contact_phone_repo.py` | Extend `get_archive_history_by_contact` SQL: LEFT JOIN `candidate_events` for the latest `contact_archived`; return new fields |
| `call_bot/features/trainee/render_card_trash.py` | New description resolution (Потенциальные text > reason_code label > disposition fallback); emit via `<blockquote expandable>` |
| `call_bot/features/trainee/templates/archive.py` | 🗑 icon; `archive_block` returns header + expandable body; bilingual |
| `tests/call_bot/...` | repo test (both paths + latest), render test (RU/UZ, escape, both sources), drift if needed |
| `docs/call/<spec>.md` | Spec-sync: manager-facing RU/UZ description of the card archive block (phase final task) |

## Edge cases

- No archive at all → block renders `""` (unchanged).
- Multiple archives → newest wins; header shows «(N раз)» when count > 1.
- Event text contains HTML → escaped at the embedding boundary (reuse
  `format_full_text_block`-style escape).
- Both an obzvon trash row AND a potential event exist for the same phone →
  newest by date wins; if same row, prefer the event text.
- UZ user → `full_uz` (fallback to `full_ru` when uz empty), labels bilingual.

## Bug Fix 2 — batch badge shows TWO icons

**Symptom (user screenshot):** a fresh-ad batch button renders BOTH the
Telegram custom-emoji icon AND a 📱 text emoji — two icons side by side.
Only the single Telegram custom-emoji icon should show.

**Root cause:** `render_batch.py::build_batch_keyboard` builds the badge button
with `text="📱"` AND `icon_custom_emoji_id=TELEGRAM_EMOJI_ID` at the same time
(lines ~104-108). Telegram renders the custom-emoji icon AND the button text,
so two glyphs appear. The 📱 was meant only as a Premium-lapse fallback.

**Fix:** drop the visible 📱 fallback so only the custom-emoji icon shows.
`InlineKeyboardButton.text` is required and must be non-empty, so use a single
space `text=" "` (or the minimal allowed) together with `icon_custom_emoji_id`.
Verify in the mock server that a space text + `icon_custom_emoji_id` is
accepted and that the rendered button exposes only the icon. If a space is
rejected by Telegram/aiogram validation, fall back to keeping a SINGLE glyph:
EITHER the custom emoji (no text emoji) — i.e. set `text` to a zero-width or
neutral char — confirmed against the mock-server validator before shipping.

**Files:** `call_bot/features/trainee/render_batch.py` (badge button) +
`tests/call_bot/features/trainee/test_badge_keyboard.py` (assert the badge
button has the custom-emoji icon and NO 📱 text). Mock-parity: confirm the
mock server accepts the chosen `text` value with `icon_custom_emoji_id`.

**Note:** this is bundled into the SAME phase as the archive-reason card per
the user's request (both are обзвон-card UX fixes for the ad flow).

## Out of scope (separate)

- Changing what `move_to_trash` writes (we deliberately read from events
  instead — Variant B).

## Verification (in the plan)

- Repo test: seed trash + `contact_archived` event by phone → reader returns
  the event text + date; obzvon-only trash → returns disposition label; newest
  of several wins.
- Render test: Потенциальные source → expandable with free text; обзвон source
  → expandable with disposition label; RU and UZ; HTML-escaped; header 🗑;
  empty archive → "".
- Full suite green; `/lint` `/test-quality` `/audit` `/pr-review` `/commit`
  per the project post-work order.
