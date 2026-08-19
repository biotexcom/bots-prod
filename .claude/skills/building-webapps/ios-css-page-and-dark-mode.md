# iOS base page setup, dark mode and desktop adaptation

## Contents

- [Base Page Setup](#base-page-setup)
- [Dark Mode Tweaks](#dark-mode-tweaks)
- [Desktop Adaptation](#desktop-adaptation)

## Base Page Setup

```css
* {
  box-sizing: border-box;
  -webkit-tap-highlight-color: transparent;
}

html, body {
  margin: 0;
  overflow: hidden;
  height: var(--tg-viewport-stable-height, 100vh);
  background: var(--ios-page-bg);
  color: var(--ios-text-primary);
}

body {
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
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
  /* Momentum scrolling is automatic in WKWebView since iOS 13.
     -webkit-overflow-scrolling: touch is a no-op — do not add it. */
  overscroll-behavior-y: contain; /* prevents scroll chaining to parent */
  padding-bottom: calc(16px + var(--tg-safe-area-inset-bottom, 0px));
}

/* Scrollbar styling — only works on DESKTOP (Chrome/Safari macOS).
   iOS ignores ::-webkit-scrollbar entirely — the native thin
   overlay scrollbar (3px, fade after 1.5s) is already perfect.
   Do NOT fight the native iOS scrollbar. */
.scroll-container::-webkit-scrollbar {
  width: 3px;
}

.scroll-container::-webkit-scrollbar-thumb {
  background: rgba(0, 0, 0, 0.15);
  border-radius: 3px;
}

.scroll-container::-webkit-scrollbar-track {
  background: transparent;
}
```

## Dark Mode Tweaks

Telegram handles most dark mode via CSS variables. For the few cases where you need explicit dark adjustments:

```javascript
// Set once at init + on themeChanged
document.documentElement.dataset.theme = Telegram.WebApp.colorScheme;
Telegram.WebApp.onEvent("themeChanged", () => {
  document.documentElement.dataset.theme = Telegram.WebApp.colorScheme;
});
```

```css
/* Dark mode: adjust tokens for dark background */
[data-theme="dark"] {
  --ios-pressed-bg: rgba(255, 255, 255, 0.05);
  --ios-toggle-off: rgba(120, 120, 128, 0.32);
  --ios-green: #30d158; /* systemGreen dark variant */
  --ios-search-bg: rgba(118, 118, 128, 0.24);
}

/* Dark mode: no box-shadows (they look bad on dark bg) */
[data-theme="dark"] .ios-section {
  box-shadow: none;
}

/* === Reduced Motion === */
/* iOS replaces all slides with cross-fades when Reduce Motion is on.
   Never remove transitions entirely — instant jumps feel broken. */
@media (prefers-reduced-motion: reduce) {
  :root {
    --ios-push-duration: 0.01ms;
    --ios-sheet-duration: 0.01ms;
    --ios-fade-duration: 150ms;
    --ios-toggle-duration: 150ms;
    --ios-pressed-duration: 100ms;
  }

  .ios-screen {
    transition: opacity 150ms ease !important;
    transform: none !important;
  }
}
```

## Desktop Adaptation

```css
@media (min-width: 441px) {
  .app-root {
    max-width: var(--ios-max-width);
    margin: 0 auto;
    /* Optional: subtle container shadow on desktop */
    box-shadow: 0 0 20px rgba(0, 0, 0, 0.05);
  }
}
```
