# Buttons, bottom bars and bottom sheets

## Contents

- [Button](#button)
- [Bottom bar](#bottom-bar)
- [Bottom sheet / Modal](#bottom-sheet)

## Button {#button}

Primary (filled), secondary (bezeled), and destructive variants.

```css
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 48px;
  padding: 12px 24px;
  font-size: 17px;
  font-weight: 600;
  line-height: 22px;
  border-radius: 12px;
  border: none;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  user-select: none;
  transition: opacity 0.15s ease;
  text-decoration: none;
}

.btn:active { opacity: 0.65; }

.btn--block {
  display: flex;
  width: 100%;
}

/* Primary — filled with theme button color */
.btn--primary {
  background: var(--tg-theme-button-color, #2481cc);
  color: var(--tg-theme-button-text-color, #ffffff);
}

/* Secondary — tinted background */
.btn--secondary {
  background: color-mix(in srgb, var(--tg-theme-button-color, #2481cc) 12%, transparent);
  color: var(--tg-theme-button-color, #2481cc);
}

/* Fallback for browsers without color-mix */
@supports not (background: color-mix(in srgb, red 10%, transparent)) {
  .btn--secondary {
    background: var(--tg-theme-secondary-bg-color, #efeff3);
    color: var(--tg-theme-button-color, #2481cc);
  }
}

/* Destructive — text only */
.btn--destructive {
  background: transparent;
  color: var(--tg-theme-destructive-text-color, #ff3b30);
}

/* Disabled */
.btn:disabled {
  opacity: 0.4;
  pointer-events: none;
}

/* Small size */
.btn--sm {
  min-height: 36px;
  padding: 8px 16px;
  font-size: 15px;
  border-radius: 20px;
}
```

---

## Bottom bar {#bottom-bar}

Fixed bottom area for primary actions. Uses flex layout (not position: fixed).

```css
.bottom-bar {
  flex-shrink: 0;
  padding: 12px 16px;
  padding-bottom: calc(12px + var(--tg-safe-area-inset-bottom, 0px));
  background: var(--tg-theme-bg-color, #ffffff);
  border-top: var(--border-width) solid var(--tg-theme-section-separator-color, rgba(0,0,0,0.1));
}

/* With blur effect */
.bottom-bar--blur {
  background: transparent;
  -webkit-backdrop-filter: blur(20px) saturate(180%);
  backdrop-filter: blur(20px) saturate(180%);
}
```

---

## Bottom sheet / Modal {#bottom-sheet}

Slides up from bottom. Uses transform animation (not top/bottom).

```css
.sheet-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  z-index: 100;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.3s ease;
}

.sheet-overlay.is-open {
  opacity: 1;
  pointer-events: auto;
}

.sheet {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  max-height: 96vh;
  max-height: calc(var(--tg-viewport-stable-height, 96vh) * 0.96);
  background: var(--tg-theme-bg-color, #ffffff);
  border-radius: 16px 16px 0 0;
  display: flex;
  flex-direction: column;
  z-index: 101;
  transform: translateY(100%);
  transition: transform 0.3s cubic-bezier(0.32, 0.72, 0, 1);
}

.sheet.is-open {
  transform: translateY(0);
}

.sheet-handle {
  width: 36px;
  height: 4px;
  border-radius: 2px;
  background: var(--tg-theme-hint-color, #999999);
  opacity: 0.4;
  margin: 8px auto;
  flex-shrink: 0;
}

.sheet-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 4px 16px 12px;
  flex-shrink: 0;
}

.sheet-title {
  font-size: 19px;
  font-weight: 600;
  line-height: 24px;
  color: var(--tg-theme-text-color, #000000);
}

.sheet-close {
  font-size: 17px;
  color: var(--tg-theme-link-color, #2481cc);
  background: none;
  border: none;
  cursor: pointer;
  padding: 4px;
  -webkit-tap-highlight-color: transparent;
}

.sheet-body {
  flex: 1;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  padding: 0 16px 16px;
  padding-bottom: calc(16px + var(--tg-safe-area-inset-bottom, 0px));
}
```

---
