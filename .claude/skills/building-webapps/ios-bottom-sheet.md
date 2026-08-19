# Gestures — iOS Touch Interactions for Telegram Mini Apps

## Contents

- [HTML Structure](#html-structure)
- [CSS](#css)
- [Bottom Sheet JS](#bottom-sheet-js)

iOS apps feel alive because every element responds to touch. This reference covers the gesture patterns that make a WebView feel native: bottom sheets, swipe-to-delete, active/pressed states, and haptic feedback mapping.

## Bottom Sheet

A panel that slides up from the bottom with a drag handle. Supports drag-to-dismiss and snap points.

### HTML Structure

```html
<!-- Overlay + sheet, appended to body when shown -->
<div class="ios-sheet-overlay"></div>
<div class="ios-sheet">
  <div class="ios-sheet__handle"></div>
  <div class="ios-sheet__content">
    <!-- Sheet content here -->
  </div>
</div>
```

### CSS

```css
.ios-sheet-overlay {
  position: fixed;
  inset: 0;
  background: var(--ios-overlay);
  z-index: 100;
  opacity: 0;
  transition: opacity var(--ios-sheet-duration) ease;
  pointer-events: none;
}

.ios-sheet-overlay--visible {
  opacity: 1;
  pointer-events: auto;
}

.ios-sheet {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  max-height: 90vh;
  background: var(--ios-section-bg);
  border-radius: 12px 12px 0 0;
  z-index: 101;
  transform: translateY(100%);
  transition: transform var(--ios-sheet-duration) ease;
  padding-bottom: var(--tg-safe-area-inset-bottom, 0px);
  will-change: transform;
}

.ios-sheet--visible {
  transform: translateY(0);
}

.ios-sheet__handle {
  width: 36px;
  height: 5px;
  border-radius: 3px;
  background: rgba(0, 0, 0, 0.15);
  margin: 8px auto;
}

[data-theme="dark"] .ios-sheet__handle {
  background: rgba(255, 255, 255, 0.2);
}

.ios-sheet__content {
  overflow-y: auto;
  max-height: calc(90vh - 30px);
  padding: 0 0 16px;
}

/* Desktop: constrain width */
@media (min-width: 431px) {
  .ios-sheet {
    max-width: var(--ios-max-width);
    left: 50%;
    transform: translateX(-50%) translateY(100%);
  }

  .ios-sheet--visible {
    transform: translateX(-50%) translateY(0);
  }
}
```

### Bottom Sheet JS

```javascript
/**
 * Creates an iOS-style bottom sheet with drag-to-dismiss.
 * @param {object} options
 * @param {function} options.render - (contentEl) => void — renders content
 * @param {function} [options.onDismiss] - Called when sheet is dismissed
 * @returns {object} { show(), dismiss(), destroy() }
 */
export function createBottomSheet({ render, onDismiss }) {
  const tg = Telegram.WebApp;
  const DISMISS_THRESHOLD = 0.25; // 25% of sheet height (or velocity > 300pt/s)

  // Create elements
  const overlay = document.createElement("div");
  overlay.className = "ios-sheet-overlay";

  const sheet = document.createElement("div");
  sheet.className = "ios-sheet";

  const handle = document.createElement("div");
  handle.className = "ios-sheet__handle";

  const content = document.createElement("div");
  content.className = "ios-sheet__content";

  sheet.appendChild(handle);
  sheet.appendChild(content);

  render(content);

  // Drag state
  let startY = 0;
  let currentY = 0;
  let sheetHeight = 0;
  let dragging = false;

  function onTouchStart(e) {
    // Only drag from handle or when content is scrolled to top
    const isHandle = e.target.closest(".ios-sheet__handle");
    const isContentAtTop = content.scrollTop <= 0;

    if (!isHandle && !isContentAtTop) return;

    startY = e.touches[0].clientY;
    sheetHeight = sheet.offsetHeight;
    dragging = true;
    sheet.style.transition = "none";
  }

  function onTouchMove(e) {
    if (!dragging) return;

    currentY = e.touches[0].clientY;
    const dy = Math.max(0, currentY - startY); // only allow downward drag

    sheet.style.transform = `translateY(${dy}px)`;
    overlay.style.opacity = String(1 - (dy / sheetHeight));
  }

  function onTouchEnd() {
    if (!dragging) return;
    dragging = false;

    const dy = currentY - startY;
    const progress = dy / sheetHeight;

    sheet.style.transition = "";

    if (progress > DISMISS_THRESHOLD) {
      dismiss();
    } else {
      // Snap back
      sheet.style.transform = "";
      overlay.style.opacity = "";
    }
  }

  function show() {
    document.body.appendChild(overlay);
    document.body.appendChild(sheet);

    // Prevent background scroll
    document.body.style.overflow = "hidden";

    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        overlay.classList.add("ios-sheet-overlay--visible");
        sheet.classList.add("ios-sheet--visible");
      });
    });

    // Event listeners
    sheet.addEventListener("touchstart", onTouchStart, { passive: true });
    sheet.addEventListener("touchmove", onTouchMove, { passive: true });
    sheet.addEventListener("touchend", onTouchEnd, { passive: true });
    overlay.addEventListener("click", dismiss);

    tg.HapticFeedback.impactOccurred("light");
  }

  function dismiss() {
    overlay.classList.remove("ios-sheet-overlay--visible");
    sheet.classList.remove("ios-sheet--visible");

    document.body.style.overflow = "";

    sheet.addEventListener("transitionend", () => {
      sheet.remove();
      overlay.remove();
      onDismiss?.();
    }, { once: true });
  }

  function destroy() {
    sheet.removeEventListener("touchstart", onTouchStart);
    sheet.removeEventListener("touchmove", onTouchMove);
    sheet.removeEventListener("touchend", onTouchEnd);
    overlay.removeEventListener("click", dismiss);
    sheet.remove();
    overlay.remove();
    document.body.style.overflow = "";
  }

  return { show, dismiss, destroy };
}
```
