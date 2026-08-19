# Safe-area insets, overscroll, input zoom, 100vh and fullscreen

## Contents

- [env(safe-area-inset-*) returns 0](#env-safe-area)
- [overscroll-behavior ignored on iOS](#overscroll)
- [iOS input zoom on focus](#input-zoom)
- [100vh overshoots viewport](#100vh)
- [Rubber-band scrolling interference](#rubber-band)
- [requestFullscreen blocked](#fullscreen)

## env(safe-area-inset-*) returns 0 {#env-safe-area}

**Bug:** Standard CSS `env(safe-area-inset-*)` resolves to 0 in Telegram's WebView even on notched devices.

**Affected:** iOS and Android.

**Open issues:** Telegram-iOS #1377

**Fix — Use Telegram's own variables (Bot API 8.0+):**

```css
.header {
  padding-top: var(--tg-content-safe-area-inset-top, 0px);
}
.bottom-bar {
  padding-bottom: var(--tg-safe-area-inset-bottom, 0px);
}
```

**Pre-8.0 fallback:**

```css
:root {
  --safe-bottom: calc(100vh - var(--tg-viewport-stable-height, 100vh));
}
.bottom-bar {
  padding-bottom: var(--tg-safe-area-inset-bottom, var(--safe-bottom));
}
```

**Always include the viewport meta tag:**

```html
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
```

`viewport-fit=cover` is required for safe area variables to be populated (even if env() doesn't work in TG, it matters for standalone browser testing).

---

## overscroll-behavior ignored on iOS {#overscroll}

**Bug:** `overscroll-behavior: contain` is not respected by Telegram's iOS WebView. Scroll chaining still triggers BottomSheet collapse gesture.

**Affected:** iOS. Works correctly on Android.

**Fix — Nested scroll container:**

```css
html, body {
  overflow: hidden;
  height: var(--tg-viewport-stable-height, 100vh);
}

.scroll-container {
  height: 100%;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-y: contain; /* still useful for Android */
}
```

The `overflow: hidden` on html/body is the actual fix for iOS. `overscroll-behavior` is kept for Android defense-in-depth.

**For touch event interception (iOS only):**

```javascript
let touchStartY;
const scrollEl = document.querySelector('.scroll-container');

scrollEl.addEventListener('touchstart', (e) => {
  touchStartY = e.touches[0].clientY;
}, { passive: true });

scrollEl.addEventListener('touchmove', (e) => {
  if (scrollEl.scrollTop <= 0 && touchStartY < e.changedTouches[0].clientY) {
    e.preventDefault(); // prevent pull-to-close at top
  }
}, { passive: false });
```

---

## iOS input zoom on focus {#input-zoom}

**Bug:** Inputs with `font-size` below 16px trigger Safari's auto-zoom on focus. This happens inside Telegram WebView too. The zoom is jarring and the user must manually pinch-to-zoom-out.

**Affected:** iOS only.

**Fix:**

```css
input, textarea, select {
  font-size: 16px;
}
```

If you need visually smaller text, use `transform: scale()` on the container:

```css
.small-input-container {
  transform: scale(0.875); /* visually ~14px from 16px */
  transform-origin: left top;
}
.small-input-container input {
  font-size: 16px; /* actual font-size stays 16px, no zoom */
}
```

Alternative — disable zoom entirely via meta tag (not recommended, hurts accessibility):

```html
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
```

---

## 100vh overshoots viewport {#100vh}

**Bug:** `100vh` equals the maximum possible viewport height (with browser chrome fully hidden), not the current visible area. In Telegram's BottomSheet mode, Mini App starts at partial height — `100vh` extends beyond visible area.

**Affected:** iOS and Android. `dvh`/`svh`/`lvh` are unreliable across TG client versions.

**Fix:**

```css
.app-root {
  height: var(--tg-viewport-stable-height, 100vh);
}
```

The fallback `100vh` is for browser-only testing where Telegram SDK is absent.

---

## Rubber-band scrolling interference {#rubber-band}

**Bug:** iOS WKWebView has native bounce/rubber-band scrolling at document edges. This interacts with Telegram's BottomSheet gesture — pulling down at the top bounces AND triggers collapse simultaneously.

**Affected:** iOS.

**Fix — The body-overflow pattern:**

```css
html, body {
  overflow: hidden;
  position: fixed; /* prevents iOS rubber-band on body */
  width: 100%;
  height: var(--tg-viewport-stable-height, 100vh);
}

.app-root {
  height: 100%;
  overflow: hidden;
}

.scroll-container {
  height: 100%;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-y: contain;
}
```

`position: fixed` on body prevents the document-level rubber-band. The inner scroll container provides its own contained scrolling.

---

## requestFullscreen blocked {#fullscreen}

**Bug:** Standard `element.requestFullscreen()` is blocked in Telegram's WebView. It silently fails or throws.

**Affected:** iOS and Android.

**Fix — Use Telegram's API (Bot API 8.0+):**

```javascript
Telegram.WebApp.requestFullscreen();
// To exit: Telegram.WebApp.exitFullscreen();
```

Listen for fullscreen changes:
```javascript
Telegram.WebApp.onEvent('fullscreenChanged', () => {
  console.log('Fullscreen:', Telegram.WebApp.isFullscreen);
});

Telegram.WebApp.onEvent('fullscreenFailed', (e) => {
  console.error('Fullscreen failed:', e.error);
});
```
