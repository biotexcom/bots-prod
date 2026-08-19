# The iOS navigation bar, edge-swipe back and Telegram's BackButton

## Contents

- [Navigation Bar (optional)](#navigation-bar-optional)
- [Edge Swipe Back (interactive pop)](#edge-swipe-back-interactive-pop)
- [Integration with Telegram BackButton](#integration-with-telegram-backbutton)

## Navigation Bar (optional)

For screens that need a top bar with title and action buttons (like "Done" / "Cancel"):

```html
<div class="ios-navbar">
  <button class="ios-navbar__btn ios-navbar__btn--left">Cancel</button>
  <span class="ios-navbar__title">Edit Phone</span>
  <button class="ios-navbar__btn ios-navbar__btn--right">Done</button>
</div>
```

Note: this renders a flat, opaque nav bar. As of iOS 26 (Sept 2025), Apple's "Liquid Glass" redesign makes nav bars and toolbars a translucent, blurred material rather than a flat-colored bar with a hairline border — the CSS below no longer matches the current native look.

```css
.ios-navbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 44px;
  padding: 0 var(--ios-cell-padding-h);
  background: var(--ios-section-bg);
  border-bottom: var(--ios-separator-height) solid var(--ios-separator);
  position: sticky;
  top: 0;
  z-index: 10;
}

.ios-navbar__title {
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  font-weight: 600;
  text-align: center;
  flex: 1;
  /* Prevent title from overlapping buttons */
  padding: 0 8px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ios-navbar__btn {
  background: none;
  border: none;
  color: var(--ios-tint);
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  padding: 0;
  cursor: pointer;
  white-space: nowrap;
  min-width: 60px;
}

.ios-navbar__btn--left {
  text-align: left;
}

.ios-navbar__btn--right {
  text-align: right;
  font-weight: 600; /* "Done" is bold in iOS */
}

.ios-navbar__btn:active {
  opacity: 0.3;
}

.ios-navbar__btn--destructive {
  color: var(--ios-destructive);
}
```

## Edge Swipe Back (interactive pop)

Detects touch from the left 20px edge and allows interactive pop — the screen follows the finger.

```javascript
/**
 * Enable edge swipe back gesture for a navigation stack.
 * Touch from left 20px of screen → interactive pop.
 *
 * @param {HTMLElement} container - The .ios-nav container
 * @param {function} onPop - Called when swipe completes (triggers nav.pop())
 */
export function enableEdgeSwipe(container, onPop) {
  const EDGE_WIDTH = 20;    // px from left edge
  const THRESHOLD = 0.35;   // 35% of screen width to trigger pop
  let startX = 0;
  let startY = 0;
  let tracking = false;
  let screenWidth = 0;

  container.addEventListener("touchstart", (e) => {
    const touch = e.touches[0];
    if (touch.clientX > EDGE_WIDTH) return;

    startX = touch.clientX;
    startY = touch.clientY;
    tracking = true;
    screenWidth = container.offsetWidth;
  }, { passive: true });

  container.addEventListener("touchmove", (e) => {
    if (!tracking) return;

    const touch = e.touches[0];
    const dx = touch.clientX - startX;
    const dy = touch.clientY - startY;

    // If vertical movement > horizontal, cancel tracking
    if (Math.abs(dy) > Math.abs(dx)) {
      tracking = false;
      return;
    }

    // Only track rightward swipes
    if (dx < 0) return;

    const progress = Math.min(dx / screenWidth, 1);
    const topScreen = container.querySelector(".ios-screen:last-child");
    if (topScreen) {
      topScreen.style.transform = `translateX(${progress * 100}%)`;
      topScreen.style.transition = "none";
    }
  }, { passive: true });

  container.addEventListener("touchend", (e) => {
    if (!tracking) return;
    tracking = false;

    const touch = e.changedTouches[0];
    const dx = touch.clientX - startX;
    const progress = dx / screenWidth;

    const topScreen = container.querySelector(".ios-screen:last-child");
    if (!topScreen) return;

    if (progress > THRESHOLD) {
      // Complete the pop
      topScreen.style.transition = `transform ${200}ms var(--ios-push-easing)`;
      topScreen.style.transform = "translateX(100%)";
      topScreen.addEventListener("transitionend", () => {
        topScreen.style.transform = "";
        topScreen.style.transition = "";
        onPop();
      }, { once: true });
    } else {
      // Cancel — snap back
      topScreen.style.transition = `transform ${200}ms var(--ios-push-easing)`;
      topScreen.style.transform = "translateX(0)";
      topScreen.addEventListener("transitionend", () => {
        topScreen.style.transform = "";
        topScreen.style.transition = "";
      }, { once: true });
    }
  }, { passive: true });
}
```

## Integration with Telegram BackButton

The nav stack automatically manages BackButton visibility. When using it alongside edge swipe:

```javascript
const nav = createNavStack(document.querySelector(".ios-nav"));
enableEdgeSwipe(document.querySelector(".ios-nav"), () => nav.pop());

// Push root screen (no BackButton shown)
nav.push("main", (el) => renderMainScreen(el));

// Drill-down (BackButton auto-shown)
pushPicker(nav, {
  title: "City",
  items: cities,
  selected: currentCity,
  onSelect: (value) => updateCity(value),
});
```
