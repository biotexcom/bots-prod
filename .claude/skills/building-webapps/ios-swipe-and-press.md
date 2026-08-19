# Swipe-to-delete and active/pressed states

## Contents

- [Swipe-to-Delete](#swipe-to-delete)
- [Active/Pressed States](#activepressed-states)

## Swipe-to-Delete

Swipe left on a cell to reveal a red "Delete" button.

```css
.ios-cell--swipeable {
  overflow: hidden;
  position: relative;
}

.ios-cell__swipe-content {
  display: flex;
  align-items: center;
  width: 100%;
  min-height: var(--ios-cell-height);
  padding: 0 var(--ios-cell-padding-h);
  background: var(--ios-section-bg);
  position: relative;
  z-index: 1;
  transition: transform 250ms ease;
}

.ios-cell__delete-btn {
  position: absolute;
  right: 0;
  top: 0;
  bottom: 0;
  width: 80px;
  background: var(--ios-destructive);
  color: white;
  border: none;
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* When swiped open */
.ios-cell--swiped .ios-cell__swipe-content {
  transform: translateX(-80px);
}
```

### Swipe-to-Delete JS

```javascript
/**
 * Enable swipe-to-delete on a cell.
 * @param {HTMLElement} cellEl - The .ios-cell--swipeable element
 * @param {function} onDelete - Called when delete button is tapped
 */
export function enableSwipeDelete(cellEl, onDelete) {
  const swipeContent = cellEl.querySelector(".ios-cell__swipe-content");
  const deleteBtn = cellEl.querySelector(".ios-cell__delete-btn");
  const DELETE_WIDTH = 80;
  const THRESHOLD = 40; // px to trigger open

  let startX = 0;
  let tracking = false;

  swipeContent.addEventListener("touchstart", (e) => {
    startX = e.touches[0].clientX;
    tracking = true;
    swipeContent.style.transition = "none";
  }, { passive: true });

  swipeContent.addEventListener("touchmove", (e) => {
    if (!tracking) return;
    const dx = e.touches[0].clientX - startX;

    // Only allow left swipe, clamped to delete button width
    const offset = Math.min(0, Math.max(-DELETE_WIDTH, dx));
    swipeContent.style.transform = `translateX(${offset}px)`;
  }, { passive: true });

  swipeContent.addEventListener("touchend", (e) => {
    if (!tracking) return;
    tracking = false;
    swipeContent.style.transition = "";

    const dx = e.changedTouches[0].clientX - startX;

    if (dx < -THRESHOLD) {
      // Open delete button
      cellEl.classList.add("ios-cell--swiped");
      Telegram.WebApp.HapticFeedback.impactOccurred("light");
    } else {
      // Close
      cellEl.classList.remove("ios-cell--swiped");
      swipeContent.style.transform = "";
    }
  }, { passive: true });

  deleteBtn.addEventListener("click", () => {
    Telegram.WebApp.HapticFeedback.impactOccurred("heavy");
    onDelete();
  });

  // Close on tap outside
  document.addEventListener("touchstart", (e) => {
    if (!cellEl.contains(e.target) && cellEl.classList.contains("ios-cell--swiped")) {
      cellEl.classList.remove("ios-cell--swiped");
      swipeContent.style.transform = "";
    }
  }, { passive: true });
}
```

## Active/Pressed States

iOS cells show an instant gray background on press, then fade it out on release.

```javascript
/**
 * Initialize iOS-style pressed states on all cells within a container.
 * Uses event delegation — one listener for all current and future cells.
 *
 * @param {HTMLElement} container - Parent element containing .ios-cell elements
 */
export function initPressedStates(container) {
  // Pressed on touchstart (instant)
  container.addEventListener("touchstart", (e) => {
    const cell = e.target.closest(".ios-cell:not(.ios-cell--static):not(.ios-cell--input)");
    if (!cell) return;
    cell.style.background = "var(--ios-pressed-bg)";
  }, { passive: true });

  // Fade out on touchend
  container.addEventListener("touchend", (e) => {
    const cell = e.target.closest(".ios-cell:not(.ios-cell--static):not(.ios-cell--input)");
    if (!cell) return;

    // Use transition for fade out
    cell.style.transition = `background var(--ios-pressed-duration) ease`;
    cell.style.background = "transparent";

    // Clean up inline styles after transition
    cell.addEventListener("transitionend", () => {
      cell.style.transition = "";
      cell.style.background = "";
    }, { once: true });
  }, { passive: true });

  // Cancel on touchmove (finger moved away)
  container.addEventListener("touchmove", (e) => {
    const cell = e.target.closest(".ios-cell");
    if (!cell) return;
    cell.style.transition = "";
    cell.style.background = "";
  }, { passive: true });
}
```
