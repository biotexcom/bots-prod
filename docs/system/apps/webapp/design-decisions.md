# Webapp Design Decisions

Deliberate deviations from the iOS-style skills and spec. These were decided by the product owner and are **NOT to be "fixed" during audits**. Dev-facing registry — never shipped as a manager skill (lives under `system/` for that reason).

## Font
- **Inter first** in the font-family stack (`"Inter", system-ui, ...`). On iOS this loads Inter instead of SF Pro — a deliberate choice, the owner prefers Inter.
- **font-feature-settings removed** (cv01–cv04 were Inter-specific, dropped during the W6 audit).

## Separators
- **opacity 0.12** instead of iOS-native 0.29. The standard separators looked too dark — made lighter.

## Inputs
- **text-align: left** instead of iOS Settings right-aligned. Modelled on iOS Contacts (verified against an iPhone screenshot) — text is entered on the left after the label.
- **Placeholder `необязательно`/`ixtiyoriy`** at opacity 1, not an em dash `—` at opacity 0.5. A word is clearer to the user than a dash.
- **Label fixed at 115px width** in input cells (iOS Contacts style).

## Chevron
- **14x20px** instead of the spec's 7x12. Tried 10x16 and 16x22 — settled on 14x20. Heroicons SVG path with stroke-width 2.5.

## Field icons
- **SVG 20px** inside the square (CSS override) instead of the spec's 18px. Bigger reads better.
- **Phosphor Fill** paths (256x256 viewBox) for all fields. White fill on a colored background.

## Toggle
- **No squeeze effect** — the knob stays circular, never stretches on press. The squeeze looked like a bug.
- **Click on the toggle only** — the text label does not switch it (div wrapper instead of a label element).

## Dimming overlay
- **Removed** from the push/pop animation. Looked like an artifact on desktop. The -30% parallax is enough depth.

## T/W badges
- **Standalone SVG icons** 18px (Telegram blue, WhatsApp green) without a square background. Not the standard ios-badge pills.

## Desktop adaptation
- **16px** font on desktop (not 15px) — prevents iOS auto-zoom on an iPad with a keyboard.
- **All desktop overrides** via `@media (hover: hover) and (min-width: 431px)`.

## Phones
- **Per-country format**: `90 123-45-67` (UZ), `999 123-45-67` (RU). Input mask applied while typing.
- **No emoji flags** in the phone list. Circular SVG flags only on the phone-edit screen and in the country picker.
- **Primary star** — Phosphor Fill SVG gold (#FFD60A), not an emoji.

## Action buttons (phone-edit)
- **Always visible** in edit mode (Make Primary + Delete), disabled by state.
- **Separate cards** (ios-section) per button, text centered.
- **Delete** — `tg.showConfirm` on iOS, native `confirm()` on localhost.

## Username field
- **Fixed `@` prefix** + placeholder `имя_пользователя`/`foydalanuvchi_nomi`. No "Username" label.
- **Value preserved** across toggle off/on (never cleared).
