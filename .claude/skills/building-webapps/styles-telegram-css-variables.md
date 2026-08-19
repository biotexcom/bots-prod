# Telegram Mini App CSS Variables — Complete Reference

## Contents

- [Theme color variables (15)](#theme-color-variables-15)
- [Color scheme variable](#color-scheme-variable)
- [Viewport variables (2)](#viewport-variables-2)
- [Safe area insets (8) — Bot API 8.0+](#safe-area-insets-8-bot-api-80)
- [Events that update variables](#events-that-update-variables)

All 26 variables are injected by `telegram-web-app.js` into `document.documentElement.style`. Theme variables update automatically on `themeChanged` event — no manual rebinding needed.

## Theme color variables (15)

All are optional — any may be absent depending on Telegram client version. Always provide fallback values.

| CSS Variable | Bot API | Purpose | Light fallback | Dark fallback |
|---|---|---|---|---|
| `--tg-theme-bg-color` | Base | Primary background | `#ffffff` | `#17212b` |
| `--tg-theme-text-color` | Base | Main text | `#000000` | `#f5f5f5` |
| `--tg-theme-hint-color` | Base | Secondary/hint/placeholder text | `#999999` | `#708499` |
| `--tg-theme-link-color` | Base | Hyperlinks | `#2481cc` | `#6ab3f3` |
| `--tg-theme-button-color` | Base | Primary button background | `#2481cc` | `#5288c1` |
| `--tg-theme-button-text-color` | Base | Primary button text | `#ffffff` | `#ffffff` |
| `--tg-theme-secondary-bg-color` | 6.1+ | Page-level alternate background | `#efeff3` | `#232e3c` |
| `--tg-theme-header-bg-color` | 7.0+ | Header/navigation bar | `#ffffff` | `#17212b` |
| `--tg-theme-bottom-bar-bg-color` | 7.10+ | Bottom bar | `#ffffff` | `#17212b` |
| `--tg-theme-accent-text-color` | 7.0+ | Accent/highlighted text | `#2481cc` | `#6ab2f2` |
| `--tg-theme-section-bg-color` | 7.0+ | Card/section background | `#ffffff` | `#17212b` |
| `--tg-theme-section-header-text-color` | 7.0+ | Section header text | `#6d6d72` | `#708499` |
| `--tg-theme-section-separator-color` | 7.6+ | Section divider lines | `#c8c7cc` | `#111921` |
| `--tg-theme-subtitle-text-color` | 7.0+ | Subtitle text | `#999999` | `#708499` |
| `--tg-theme-destructive-text-color` | 7.0+ | Destructive/danger actions | `#ff3b30` | `#ec3942` |

Light/dark fallback values are based on the default iOS/Android Day/Night themes. Users with custom Telegram themes will have different values — never hardcode, always use variables.

### Color hierarchy (matches Telegram native UI)

```
Page background     → --tg-theme-secondary-bg-color  (gray)
  Card/section      → --tg-theme-section-bg-color     (white)
    Text            → --tg-theme-text-color            (black)
    Secondary text  → --tg-theme-subtitle-text-color   (gray)
    Hint/placeholder→ --tg-theme-hint-color            (light gray)
    Links           → --tg-theme-link-color            (blue)
    Accent          → --tg-theme-accent-text-color     (blue)
    Destructive     → --tg-theme-destructive-text-color(red)
  Section header    → --tg-theme-section-header-text-color
  Separator         → --tg-theme-section-separator-color
Header bar          → --tg-theme-header-bg-color
Bottom bar          → --tg-theme-bottom-bar-bg-color
Primary button      → --tg-theme-button-color (bg) + --tg-theme-button-text-color (text)
```

### Special case in telegram-web-app.js

When `bg_color === '#1c1c1d'` and `bg_color === secondary_bg_color`, the SDK forces `secondary_bg_color = '#2c2c2e'` to ensure visual contrast. This means the two values will differ even if the theme sends identical colors.

## Color scheme variable

| CSS Variable | Values | Source |
|---|---|---|
| `--tg-color-scheme` | `"light"` or `"dark"` | Derived from `bg_color` brightness |

The SDK calculates this from `bg_color` — it is NOT the OS dark mode setting.

```css
/* Use for color-scheme property */
body { color-scheme: var(--tg-color-scheme); }

/* Use data attribute for conditional CSS */
[data-theme="dark"] .card { border-color: rgba(255,255,255,0.1); }
```

## Viewport variables (2)

| CSS Variable | JS Property | Behavior |
|---|---|---|
| `--tg-viewport-height` | `viewportHeight` | Real-time during drag/resize. Too jittery for layout |
| `--tg-viewport-stable-height` | `viewportStableHeight` | Updates after animation completes. Use for layout |

Values are strings with `px` unit (e.g., `"600px"`).

`viewportChanged` event fires with `{ isStateStable: boolean }`. When `isStateStable === true`, stable height has updated.

## Safe area insets (8) — Bot API 8.0+

### System safe area (device hardware)

Avoids notch, Dynamic Island, home indicator, rounded corners.

| CSS Variable | Default |
|---|---|
| `--tg-safe-area-inset-top` | `0px` |
| `--tg-safe-area-inset-bottom` | `0px` |
| `--tg-safe-area-inset-left` | `0px` |
| `--tg-safe-area-inset-right` | `0px` |

### Content safe area (Telegram UI)

Avoids Telegram's own header bar, bottom bar.

| CSS Variable | Default |
|---|---|
| `--tg-content-safe-area-inset-top` | `0px` |
| `--tg-content-safe-area-inset-bottom` | `0px` |
| `--tg-content-safe-area-inset-left` | `0px` |
| `--tg-content-safe-area-inset-right` | `0px` |

### Usage pattern

```css
.header {
  padding-top: calc(12px + var(--tg-content-safe-area-inset-top, 0px));
}

.bottom-bar {
  padding-bottom: calc(
    12px
    + var(--tg-safe-area-inset-bottom, 0px)
    + var(--tg-content-safe-area-inset-bottom, 0px)
  );
}

.sidebar {
  padding-left: calc(8px + var(--tg-safe-area-inset-left, 0px));
}
```

### Pre-8.0 bottom inset fallback

```css
:root {
  --safe-bottom-fallback: calc(100vh - var(--tg-viewport-stable-height, 100vh));
}
.bottom-bar {
  padding-bottom: calc(12px + var(--tg-safe-area-inset-bottom, var(--safe-bottom-fallback)));
}
```

## Events that update variables

| Event | Variables updated |
|---|---|
| `themeChanged` | All 15 `--tg-theme-*` + `--tg-color-scheme` |
| `viewportChanged` | `--tg-viewport-height`, `--tg-viewport-stable-height` |
| `safeAreaChanged` | All 4 `--tg-safe-area-inset-*` |
| `contentSafeAreaChanged` | All 4 `--tg-content-safe-area-inset-*` |

The SDK updates CSS variables automatically on these events. No manual JS needed for CSS — only if you need JS-side logic (e.g., setting data-theme attribute).
