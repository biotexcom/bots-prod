# Lists, cells, separators, toasts and the spacing tokens

## Contents

- [List / Cell](#list-cell)
- [Section header](#section-header)
- [Separator](#separator)
- [Toast / Snackbar](#toast)
- [Typography tokens](#typography)
- [Spacing and sizing tokens](#spacing)

## List / Cell {#list-cell}

Tappable list rows (like iOS UITableView cells).

```css
.cell {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 48px;
  padding: 10px 16px;
  background: var(--tg-theme-section-bg-color, var(--tg-theme-bg-color, #ffffff));
  -webkit-tap-highlight-color: transparent;
  cursor: pointer;
  transition: opacity 0.15s ease;
}

.cell:active { opacity: 0.65; }

.cell + .cell {
  border-top: var(--border-width) solid var(--tg-theme-section-separator-color, rgba(0,0,0,0.1));
  margin-left: 16px; /* separator doesn't extend to left edge — Telegram style */
}

.cell-text {
  flex: 1;
  min-width: 0; /* allows text-overflow to work */
}

.cell-title {
  font-size: 17px;
  line-height: 22px;
  color: var(--tg-theme-text-color, #000000);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cell-subtitle {
  font-size: 14px;
  line-height: 18px;
  color: var(--tg-theme-subtitle-text-color, var(--tg-theme-hint-color, #999999));
  margin-top: 2px;
}

.cell-value {
  font-size: 17px;
  line-height: 22px;
  color: var(--tg-theme-hint-color, #999999);
  flex-shrink: 0;
}

/* Destructive cell (delete action) */
.cell--destructive .cell-title {
  color: var(--tg-theme-destructive-text-color, #ff3b30);
}

/* Cell in card (rounded corners on first/last) */
.card > .cell:first-child { border-radius: 12px 12px 0 0; }
.card > .cell:last-child { border-radius: 0 0 12px 12px; }
.card > .cell:only-child { border-radius: 12px; }
.card > .cell:first-child + .cell { border-top: none; margin-left: 0; }
```

---

## Section header {#section-header}

Section title above a card (iOS Settings style).

```css
.section-header {
  font-size: 13px;
  line-height: 18px;
  font-weight: 400;
  text-transform: uppercase;
  letter-spacing: 0.02em;
  color: var(--tg-theme-section-header-text-color, var(--tg-theme-hint-color, #6d6d72));
  padding: 24px 16px 8px;
}

/* Hint text below a card */
.section-footer {
  font-size: 13px;
  line-height: 18px;
  color: var(--tg-theme-hint-color, #999999);
  padding: 8px 16px 0;
}
```

---

## Separator {#separator}

```css
.separator {
  height: var(--border-width);
  background: var(--tg-theme-section-separator-color, rgba(0,0,0,0.1));
  margin: 0 16px;
}

/* Full-width separator */
.separator--full {
  margin: 0;
}
```

---

## Toast / Snackbar {#toast}

Notification that slides up from bottom, auto-dismisses.

```css
.toast {
  position: fixed;
  bottom: calc(16px + var(--tg-safe-area-inset-bottom, 0px));
  left: 16px;
  right: 16px;
  padding: 12px 16px;
  border-radius: 14px;
  font-size: 15px;
  line-height: 20px;
  color: #ffffff;
  -webkit-backdrop-filter: blur(28px);
  backdrop-filter: blur(28px);
  background: rgba(56, 56, 56, 0.85);
  z-index: 200;
  transform: translateY(calc(100% + 32px));
  transition: transform 0.35s cubic-bezier(0.32, 0.72, 0, 1);
}

.toast.is-visible {
  transform: translateY(0);
}
```

---

## Typography tokens {#typography}

CSS custom properties matching TelegramUI's type scale.

```css
:root {
  --type-large-title: 600 34px/42px var(--font-family);
  --type-title1: 600 28px/34px var(--font-family);
  --type-title2: 600 24px/32px var(--font-family);
  --type-title3: 600 20px/24px var(--font-family);
  --type-headline: 600 19px/24px var(--font-family);
  --type-body: 400 17px/22px var(--font-family);
  --type-subheadline1: 400 16px/22px var(--font-family);
  --type-subheadline2: 400 15px/20px var(--font-family);
  --type-caption1: 400 13px/18px var(--font-family);
  --type-caption2: 400 11px/14px var(--font-family);

  --font-family: system-ui, -apple-system, BlinkMacSystemFont, "Roboto",
                 "Helvetica Neue", sans-serif;
}

/* Usage: font: var(--type-body); */
```

---

## Spacing and sizing tokens {#spacing}

```css
:root {
  /* Spacing */
  --space-xs: 4px;
  --space-sm: 8px;
  --space-md: 12px;
  --space-lg: 16px;
  --space-xl: 24px;
  --space-2xl: 32px;

  /* Sizing */
  --touch-target: 48px;    /* min tappable area */
  --input-height: 48px;    /* form input min-height */
  --btn-height: 48px;      /* button min-height */
  --btn-height-sm: 36px;   /* small button */
  --radius-sm: 8px;        /* small elements */
  --radius-md: 12px;       /* cards, inputs, buttons */
  --radius-lg: 16px;       /* bottom sheets, modals */
  --radius-pill: 9999px;   /* pill/capsule shape */
}
```
