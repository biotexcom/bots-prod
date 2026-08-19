# Telegram WebView Constraints and Workarounds

## Contents

- [Initialization — Do This First, Every Time](#initialization-do-this-first-every-time)
- [CSS Theme Variables](#css-theme-variables)
- [Viewport and Scroll Issues](#viewport-and-scroll-issues)

## Initialization — Do This First, Every Time

```javascript
const tg = window.Telegram.WebApp;

// 1. Call ready() IMMEDIATELY — delays cause "Mini App not available" error
tg.ready();

// 2. Expand to full height (mobile — no-op on desktop)
tg.expand();

// 3. Prevent swipe-to-close (Bot API 7.7+)
tg.disableVerticalSwipes();

// 4. Set header color to match your UI
tg.setHeaderColor("secondary_bg_color");
```

**Order matters.** `ready()` must be the first SDK call. If you do async work
(fetch, import) before `ready()`, the WebView may show "Mini App not available".

## CSS Theme Variables

Telegram injects CSS variables that match the user's current theme. Use them for
all colors — automatic dark/light mode support:

```css
:root {
  color-scheme: var(--tg-color-scheme); /* "light" or "dark" */
}

body {
  background-color: var(--tg-theme-bg-color);
  color: var(--tg-theme-text-color);
}

a { color: var(--tg-theme-link-color); }

.hint { color: var(--tg-theme-hint-color); }

.card {
  background: var(--tg-theme-secondary-bg-color);
}

.section-header {
  color: var(--tg-theme-section-header-text-color);
}

.btn-primary {
  background: var(--tg-theme-button-color);
  color: var(--tg-theme-button-text-color);
}

.btn-danger {
  color: var(--tg-theme-destructive-text-color);
}
```

**Full list of theme variables:**
- `--tg-theme-bg-color` — main background
- `--tg-theme-text-color` — main text
- `--tg-theme-hint-color` — secondary/hint text
- `--tg-theme-link-color` — links
- `--tg-theme-button-color` — primary button background
- `--tg-theme-button-text-color` — primary button text
- `--tg-theme-secondary-bg-color` — card/section background
- `--tg-theme-header-bg-color` — header bar
- `--tg-theme-accent-text-color` — accent text
- `--tg-theme-section-bg-color` — section container
- `--tg-theme-section-header-text-color` — section headers
- `--tg-theme-subtitle-text-color` — subtitles
- `--tg-theme-destructive-text-color` — destructive actions (red)
- `--tg-theme-bottom-bar-bg-color` — bottom bar

Listen for theme changes (user switches dark/light mode while Mini App is open):
```javascript
tg.onEvent("themeChanged", () => {
  document.documentElement.className = tg.colorScheme; // "light" or "dark"
});
```

## Viewport and Scroll Issues

### Swipe-to-close on scroll top

When the Mini App is at `scrollY === 0` and the user swipes down, Telegram collapses
the app instead of scrolling. Two fixes:

```css
/* Fix 1: Force document to always be scrollable */
html, body {
  height: calc(100vh + 1px);
  overscroll-behavior: contain;
}

/* Fix 2: Use Telegram's viewport height variable */
.app-container {
  min-height: var(--tg-viewport-stable-height);
}
```

```javascript
// Fix 3: Programmatic (Bot API 7.7+)
tg.disableVerticalSwipes();
```

### iOS keyboard covers input fields

`viewportHeight` on iOS does NOT update when the virtual keyboard opens (confirmed bug).
Workaround:

```css
/* Position footer/buttons accounting for keyboard */
.footer {
  position: fixed;
  bottom: 0;
  /* When keyboard opens, tg-viewport-height shrinks but bottom stays */
  transform: translateY(calc(var(--tg-viewport-stable-height) - var(--tg-viewport-height)));
}

/* Alternative: scroll input into view manually */
```

```javascript
// Scroll focused input into view when keyboard opens
document.addEventListener("focusin", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") {
    setTimeout(() => {
      e.target.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 300); // wait for keyboard animation
  }
});
```

### iOS horizontal swipe closes the app

Swiping from the screen edge on iOS triggers the system "back" gesture, which closes
the Mini App. Avoid:
- Horizontal carousels/sliders near screen edges
- Swipeable tabs that start from the left edge
- Content that requires horizontal scrolling

### Safe area insets

`env(safe-area-inset-bottom)` does NOT work in Telegram WebView on iOS.
Use Telegram's own safe area variables:

```css
.bottom-bar {
  /* BAD — doesn't work in TG WebView */
  padding-bottom: env(safe-area-inset-bottom);

  /* GOOD — Telegram provides its own */
  padding-bottom: var(--tg-safe-area-inset-bottom, 0px);
  padding-top: var(--tg-content-safe-area-inset-top, 0px);
}
```
