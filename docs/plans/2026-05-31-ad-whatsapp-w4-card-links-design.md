# Design — W4: Clickable WhatsApp/Telegram links in cards

> Phase 4 of 4. Umbrella: `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`
> (§7a is the authority). **Independent of WhatsApp intake** — pure render over
> existing phone flags. Depends on: nothing (can ship any time / in parallel).

## 1. Goal

In BOTH the обзвон card and the Потенциальные card, each phone shows a clickable
icon to open the chat — driven by the phone's flags (NOT by contact source):
- `has_whatsapp` → clickable 💬 → `https://wa.me/{digits}`.
- `has_telegram` → `@username` (Telegram auto-links it) if `telegram_username`
  set, else clickable 📱 → `https://t.me/+{digits}`.
The phone number text stays plain (selectable / copyable).

## 2. Scope

**In:**
- **One shared phone-block formatter in `libs/`** (umbrella §8a #2): emits
  `📞 {number}` + plain-emoji links per flag. Replaces:
  - Потенциальные `potential/.../render/phone_format.py` (today custom-emoji
    markers, no links) → use the shared formatter;
  - обзвон `call_bot/features/trainee/templates/contact_card.py` phone lines
    (today `📞 <code>{phone}</code>`, **no markers**) → use the shared formatter
    (adds the linked icons).
- **Plain emoji, not custom emoji** (umbrella §7a HTML rule — CONFIRMED:
  `<tg-emoji>` cannot be nested in `<a href>`). Plain 💬/📱 inside `<a href>` is
  clickable. `parse_mode="HTML"` already in use; HTML-escape at the boundary.

**Out:** the fresh-lead BADGE on the list button (stays custom emoji — different
surface, handled in W2/§7). No webapp changes (flags + re-render already exist).

## 3. Reuse (umbrella §8 — verified, NO new infra)

- **Webapp re-render on flag toggle ALREADY EXISTS**: `call_bot/api/routes/webapp/
  form.py` PUT re-renders BOTH cards (`render_card` + `try_rerender_potential_card`);
  `webapp/src/ui/screens/phone-edit-messaging.js` toggles
  `has_whatsapp`/`has_telegram`/`telegram_username`; `schemas.py`/`form.py`
  persist them. So "set flag → link appears" works with zero new webapp code.
- `ContactPhone` model already in `libs/models/contact_phone.py`.
- wa.me / t.me link formats verified (umbrella §7, §7a).

## 4. Tests

- Unit (shared formatter): `has_whatsapp` → wa.me link; `has_telegram`+username
  → `@username`; `has_telegram` no username → t.me/+phone link; neither → plain
  number only; HTML-escape; multiple phones; primary ordering.
- Both cards render via the shared formatter (assert identical output).
- Bilingual (label/aria if any) via `_lang_var` if any text is added.
- Manual/ра E2E: toggle flag in webapp → card re-renders with the link (reuse the
  existing form-save re-render path).

## 4a. Edge cases (umbrella §15)

Must cover: **E12** (strip leading `@` from `telegram_username` before
`t.me/{username}`; HTML-escape username + number inside `<a href>`). Also: a
phone with no flags → plain number only (no icon); `parked`/foreign contacts have
no обзвон card surface, so links there are moot.

## 5. Spec sync (final task)

Update `docs/call/trainee/*` (card) and `docs/selection|potential/*` (card) specs:
non-technical RU/UZ — "tap the 💬/📱 next to a number to open the WhatsApp/
Telegram chat; the number itself is plain text you can copy; the icon appears
when WhatsApp/Telegram is marked on that number". Touch `docs/<project>/` only.

## 6. Open items

- Confirm on a real client that plain-emoji-in-`<a>` renders clickable in both
  cards (it should — standard HTML link).
- Decide exact placement/order of icons relative to the number and the `⭐`
  primary marker (keep Потенциальные's existing order where possible).
