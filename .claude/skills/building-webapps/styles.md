# CSS for Telegram Mini Apps

## Contents

- [Design token architecture](#design-token-architecture)
- [Viewport height — never use 100vh](#viewport-height-never-use-100vh)
- [Safe area insets](#safe-area-insets)
- [Scroll control — prevent app collapse](#scroll-control-prevent-app-collapse)
- [Touch targets](#touch-targets)
- [iOS keyboard — the biggest WebView pain point](#ios-keyboard-the-biggest-webview-pain-point)

Platform: Android Chrome WebView 119+, iOS WKWebView (Safari 16+), Desktop Chromium 120+.

Telegram injects 26 CSS variables into every Mini App. The SDK handles dark/light switching automatically — you never need `@media (prefers-color-scheme)`. The skill value is Telegram WebView specifics that diverge from standard mobile CSS.

For complete variable reference with fallback values → `styles-telegram-css-variables.md`
For iOS/Android WebView bugs and workarounds → `styles-webview-gotchas.md`
For ready-to-use component CSS → `styles-component-patterns.md`

## Design token architecture

Telegram injects `--tg-theme-*` variables with the user's current theme colors. For a simple Mini App, use them directly. For apps that need browser-testing fallbacks, alias to your own tokens:

```css
:root {
  /* Direct usage — simplest approach */
  background: var(--tg-theme-secondary-bg-color);
  color: var(--tg-theme-text-color);
}
```

```css
:root {
  /* Alias layer — adds fallbacks for dev/testing outside Telegram */
  --app-bg: var(--tg-theme-secondary-bg-color, #efeff3);
  --app-text: var(--tg-theme-text-color, #000000);
  --app-hint: var(--tg-theme-hint-color, #999999);
  --app-link: var(--tg-theme-link-color, #2481cc);
  --app-btn-bg: var(--tg-theme-button-color, #2481cc);
  --app-btn-text: var(--tg-theme-button-text-color, #ffffff);
  --app-card-bg: var(--tg-theme-section-bg-color, var(--tg-theme-secondary-bg-color, #ffffff));
  --app-separator: var(--tg-theme-section-separator-color, rgba(0, 0, 0, 0.1));
  --app-destructive: var(--tg-theme-destructive-text-color, #ff3b30);
}
```

Color hierarchy (matches Telegram's native UI):
- **Page background** → `secondary_bg_color` (gray)
- **Card/section background** → `section_bg_color` (white)
- **Header background** → `header_bg_color`
- **Bottom bar** → `bottom_bar_bg_color`

Dark mode is automatic — Telegram sends different color values via the same variables. To add dark-specific tweaks (divider opacity, shadows), use `--tg-color-scheme`:

```javascript
// In JS, once at init + on themeChanged event
document.documentElement.dataset.theme = Telegram.WebApp.colorScheme;
```
```css
[data-theme="dark"] .card { box-shadow: none; }
[data-theme="light"] .card { box-shadow: 0 1px 2px rgba(0,0,0,0.1); }
```

## Viewport height — never use 100vh

`100vh` is broken in Telegram Mini Apps:
- On mobile, `100vh` = maximum viewport (browser chrome hidden), not current visible area
- In BottomSheet mode, Mini App starts at partial height — `100vh` overshoots
- `dvh`/`svh`/`lvh` are unreliable across TG client versions

Use Telegram's CSS variable instead:

```css
.app-root {
  height: var(--tg-viewport-stable-height, 100vh);
}
```

`--tg-viewport-stable-height` updates after animations complete (safe for layout). `--tg-viewport-height` updates during drag/resize (too jittery for layout, useful for real-time tracking).

## Safe area insets

`env(safe-area-inset-*)` does NOT work in Telegram's WebView — resolves to 0 even on notched iPhones (open bug: Telegram-iOS#1377). Use Telegram's own variables (Bot API 8.0+):

```css
.header {
  padding-top: calc(12px + var(--tg-content-safe-area-inset-top, 0px));
}

.bottom-bar {
  padding-bottom: calc(12px + var(--tg-safe-area-inset-bottom, 0px));
}
```

Two layers of insets:
- `--tg-safe-area-inset-*` — device hardware (notch, Dynamic Island, home indicator)
- `--tg-content-safe-area-inset-*` — Telegram's own UI (header bar, bottom bar)

Pre-8.0 fallback: `calc(100vh - var(--tg-viewport-stable-height, 100vh))` approximates bottom inset.

## Scroll control — prevent app collapse

Swiping down at scroll position 0 collapses the Mini App (Telegram's BottomSheet gesture). Two fixes:

**JS fix (Bot API 7.7+):**
```javascript
Telegram.WebApp.disableVerticalSwipes();
```

**CSS fix — the scroll container pattern:**
```css
html, body {
  margin: 0;
  overflow: hidden;
  height: var(--tg-viewport-stable-height, 100vh);
}

.app-root {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.scroll-container {
  flex: 1;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-y: contain;
}

.bottom-bar {
  flex-shrink: 0;
}
```

`overscroll-behavior: contain` works on Android but is ignored on iOS. For iOS, the `overflow: hidden` on html/body + inner scroll container is the only reliable approach.

## Touch targets

Minimum 48px height for all tappable elements (covers both Apple HIG 44px and Material 48dp). Inputs must be `font-size: 16px` to prevent iOS auto-zoom on focus.

```css
.tappable {
  min-height: 48px;
  -webkit-tap-highlight-color: transparent;
}

.tappable:active {
  opacity: 0.65; /* Telegram's native feedback style */
}

input, textarea, select {
  font-size: 16px; /* prevents iOS zoom on focus */
}
```

## iOS keyboard — the biggest WebView pain point

On iOS, the virtual keyboard overlays the viewport instead of resizing it. `viewportHeight` does NOT update when keyboard opens (open bug: Telegram-iOS#1296). `position: fixed` bottom elements get hidden behind the keyboard.

Workarounds:
1. **Avoid `position: fixed` for bottom elements** — use flexbox layout (see scroll container pattern above)
2. **Use `visualViewport` API** for keyboard-aware positioning:

```javascript
function onKeyboard() {
  const vv = window.visualViewport;
  if (!vv) return;
  const keyboardHeight = window.innerHeight - vv.height;
  document.documentElement.style.setProperty('--keyboard-height', keyboardHeight + 'px');
}
window.visualViewport?.addEventListener('resize', onKeyboard);
```

```css
.input-area {
  /* Shifts up when keyboard opens */
  transform: translateY(calc(-1 * var(--keyboard-height, 0px)));
  transition: transform 0.2s ease;
}
```

3. **Force scroll reset** to prevent iOS scroll-behind-keyboard:
```javascript
window.addEventListener('scroll', () => {
  if (window.scrollY !== 0) window.scrollTo(0, 0);
});
```
