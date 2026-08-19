# Telegram WebView CSS Gotchas

Platform-specific bugs and workarounds. Each entry includes the issue, affected platforms, and a tested fix.

## Contents

- [iOS keyboard overlays viewport](#ios-keyboard)
- [Scroll-to-close (BottomSheet collapse)](#scroll-to-close)
- [position: fixed flickers on iOS](#position-fixed)

---

## iOS keyboard overlays viewport {#ios-keyboard}

**Bug:** On iOS, the virtual keyboard overlays the viewport instead of resizing it. `viewportHeight` does NOT update when keyboard opens. `position: fixed; bottom: 0` elements get hidden behind keyboard.

**Affected:** iOS only. Android resizes viewport correctly.

**Open issues:** Telegram-iOS #1296, #1410, #1637

**Fix 1 — Flexbox layout (recommended):**

Avoid fixed positioning entirely. Use a flex column where the scroll container takes remaining space:

```css
.app-root {
  height: var(--tg-viewport-stable-height, 100vh);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.content { flex: 1; overflow-y: auto; -webkit-overflow-scrolling: touch; }
.input-area { flex-shrink: 0; }
```

When input is inside `.content`, iOS scroll brings it into view automatically.

**Fix 2 — visualViewport API:**

```javascript
function trackKeyboard() {
  const vv = window.visualViewport;
  if (!vv) return;
  const update = () => {
    const kbHeight = window.innerHeight - vv.height;
    document.documentElement.style.setProperty('--keyboard-height', kbHeight + 'px');
  };
  vv.addEventListener('resize', update);
  return () => vv.removeEventListener('resize', update);
}
```

```css
.bottom-panel {
  transform: translateY(calc(-1 * var(--keyboard-height, 0px)));
  transition: transform 0.15s ease;
}
```

**Fix 3 — Prevent scroll-behind-keyboard:**

```javascript
window.addEventListener('scroll', () => {
  if (window.scrollY !== 0) window.scrollTo(0, 0);
});
```

---

## Scroll-to-close (BottomSheet collapse) {#scroll-to-close}

**Bug:** When `scrollY === 0` or content height <= viewport, swiping down collapses/minimizes the Mini App instead of scrolling.

**Affected:** iOS and Android (Android more aggressive).

**Fix 1 — API method (Bot API 7.7+):**

```javascript
Telegram.WebApp.disableVerticalSwipes();
```

**Fix 2 — CSS scroll container (pre-7.7 or as defense-in-depth):**

```css
html, body {
  overflow: hidden;
  margin: 0;
  height: var(--tg-viewport-stable-height, 100vh);
}

.scroll-container {
  height: 100%;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-y: contain;
}
```

Body doesn't scroll → BottomSheet gesture doesn't trigger. Inner container handles scrolling.

**Fix 3 — Content taller than viewport (legacy):**

```css
.content-wrapper {
  min-height: calc(100% + 1px);
}
```

```javascript
// Keep scrollY >= 1 to prevent collapse at position 0
document.querySelector('.scroll-container')
  .addEventListener('touchstart', () => {
    if (window.scrollY === 0) window.scrollTo(0, 1);
  });
```

---

## position: fixed flickers on iOS {#position-fixed}

**Bug:** Fixed elements flicker, disappear during momentum scroll, and jump when safe area padding causes document overscroll.

**Affected:** iOS only.

**Related issue (closed):** Telegram-Mini-Apps/issues #50

**Fix — Replace fixed with flex layout:**

```css
/* Don't do this */
.bottom-bar { position: fixed; bottom: 0; left: 0; right: 0; }

/* Do this instead */
.app-root {
  height: var(--tg-viewport-stable-height, 100vh);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.content { flex: 1; overflow-y: auto; -webkit-overflow-scrolling: touch; }
.bottom-bar { flex-shrink: 0; }
```

**If you must use position: fixed:**

```css
.fixed-element {
  position: fixed;
  transform: translateZ(0);          /* force GPU layer */
  -webkit-transform: translateZ(0);
  will-change: transform;
}
```

Do NOT nest fixed elements inside transformed parents — `transform` on a parent breaks `position: fixed` (children become relative to transformed parent).

---
