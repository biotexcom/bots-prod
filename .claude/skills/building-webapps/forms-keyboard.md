# Keyboard Management & Scroll Fixes

## Contents

- [iOS Keyboard Covering Inputs](#ios-keyboard-covering-inputs)
- [Keyboard Detection](#keyboard-detection)

---

## iOS Keyboard Covering Inputs

The #1 mobile form UX problem in Telegram WebView. When the iOS keyboard opens, it covers the bottom half of the screen. Fields below the fold become invisible and unreachable.

### The problem

iOS WKWebView handles keyboard differently from Safari:
- **Safari:** viewport shrinks, content reflows, focused input stays visible
- **WKWebView (Telegram):** viewport may NOT shrink. Keyboard overlays content. `viewportHeight` may not update. Input may be hidden behind keyboard

### The fix: scrollIntoView on focus

```javascript
document.addEventListener("focusin", (e) => {
  const el = e.target;
  if (el.matches("input, select, textarea")) {
    // Wait for keyboard animation to complete
    setTimeout(() => {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 300);
  }
});
```

**Why 300ms delay:** iOS keyboard animation takes ~250ms. Without delay, `scrollIntoView` fires before the keyboard is fully shown, scrolling to the wrong position.

**Why `block: "center"`:** Centers the input vertically in the visible area. `block: "nearest"` may leave it at the very edge, partially hidden. `block: "start"` scrolls too far if the input is near the middle.

### Enhanced version with viewport tracking

```javascript
const tg = Telegram.WebApp;

document.addEventListener("focusin", (e) => {
  const el = e.target;
  if (!el.matches("input, select, textarea")) return;

  // Use Telegram's stable viewport height for better positioning
  setTimeout(() => {
    const rect = el.getBoundingClientRect();
    const viewportBottom = tg.viewportStableHeight;

    // Only scroll if the input is below the visible area
    if (rect.bottom > viewportBottom - 20) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, 300);
});
```

### Alternative: CSS scroll-margin

```css
/* Add scroll margin so the field isn't flush with the top/bottom */
input, select, textarea {
  scroll-margin-top: 100px;
  scroll-margin-bottom: 100px;
}
```

This ensures `scrollIntoView` leaves padding above and below the focused element.

---

## Keyboard Detection

Telegram WebView doesn't have a reliable "keyboard opened" event, but you can detect it:

### Method 1: viewportChanged event

```javascript
let keyboardOpen = false;
let baseHeight = tg.viewportStableHeight;

tg.onEvent("viewportChanged", ({ isStateStable }) => {
  if (isStateStable) {
    const newHeight = tg.viewportStableHeight;
    const heightDiff = baseHeight - newHeight;

    if (heightDiff > 100) {
      // Keyboard opened (viewport shrank significantly)
      keyboardOpen = true;
      document.body.classList.add("keyboard-open");
    } else if (heightDiff < 50 && keyboardOpen) {
      // Keyboard closed (viewport restored)
      keyboardOpen = false;
      document.body.classList.remove("keyboard-open");
    }
  }
});
```

**Caveat:** On iOS WKWebView, `viewportStableHeight` may not change when keyboard opens. This method is more reliable on Android.

### Method 2: focusin/focusout events

```javascript
let focusedInput = null;

document.addEventListener("focusin", (e) => {
  if (e.target.matches("input, select, textarea")) {
    focusedInput = e.target;
    document.body.classList.add("keyboard-open");
  }
});

document.addEventListener("focusout", (e) => {
  // Small delay to check if focus moved to another input
  setTimeout(() => {
    if (!document.activeElement?.matches("input, select, textarea")) {
      focusedInput = null;
      document.body.classList.remove("keyboard-open");
    }
  }, 100);
});
```

This is simpler and works on all platforms. The 100ms delay in `focusout` prevents flicker when focus moves between two inputs (blur fires before focus on the next field).

### CSS for keyboard state

```css
/* Hide non-essential UI when keyboard is open */
.keyboard-open .form-header {
  display: none; /* save vertical space */
}

.keyboard-open .form-actions {
  /* Move action buttons above the keyboard area */
  position: sticky;
  bottom: 0;
}
```

---
