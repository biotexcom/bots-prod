# Pull-to-refresh, haptics and scroll behaviour

## Contents

- [Pull-to-Refresh](#pull-to-refresh)
- [Haptic Feedback Quick Reference](#haptic-feedback-quick-reference)
- [Scroll Behavior](#scroll-behavior)

## Pull-to-Refresh

Pull down on the scroll container to trigger a refresh.

```css
.ios-pull-indicator {
  display: flex;
  justify-content: center;
  padding: 12px 0;
  height: 0;
  overflow: hidden;
  transition: height 200ms ease;
}

.ios-pull-indicator--active {
  height: 44px;
}

.ios-spinner {
  width: 20px;
  height: 20px;
  border: 2px solid var(--ios-text-tertiary);
  border-top-color: transparent;
  border-radius: 50%;
  animation: ios-spin 0.8s linear infinite;
}

@keyframes ios-spin {
  to { transform: rotate(360deg); }
}
```

```javascript
/**
 * Enable pull-to-refresh on a scroll container.
 * @param {HTMLElement} scrollEl - The scrollable container
 * @param {function} onRefresh - async () => void — called when pull triggers
 */
export function enablePullRefresh(scrollEl, onRefresh) {
  const THRESHOLD = 60;
  let startY = 0;
  let pulling = false;

  const indicator = document.createElement("div");
  indicator.className = "ios-pull-indicator";
  const spinner = document.createElement("div");
  spinner.className = "ios-spinner";
  indicator.appendChild(spinner);
  scrollEl.prepend(indicator);

  scrollEl.addEventListener("touchstart", (e) => {
    if (scrollEl.scrollTop <= 0) {
      startY = e.touches[0].clientY;
      pulling = true;
    }
  }, { passive: true });

  scrollEl.addEventListener("touchmove", (e) => {
    if (!pulling) return;
    const dy = e.touches[0].clientY - startY;
    if (dy > 0 && dy < 120) {
      indicator.style.height = `${Math.min(dy * 0.5, 44)}px`;
    }
  }, { passive: true });

  scrollEl.addEventListener("touchend", async (e) => {
    if (!pulling) return;
    pulling = false;

    const dy = e.changedTouches[0].clientY - startY;
    if (dy > THRESHOLD) {
      indicator.classList.add("ios-pull-indicator--active");
      Telegram.WebApp.HapticFeedback.impactOccurred("medium");
      await onRefresh();
    }
    indicator.classList.remove("ios-pull-indicator--active");
    indicator.style.height = "";
  }, { passive: true });
}
```

## Haptic Feedback Quick Reference

| Interaction | Haptic call | iOS equivalent |
|---|---|---|
| Cell tap | `impactOccurred("light")` | UIImpactFeedbackGenerator(.light) |
| Toggle switch | `impactOccurred("medium")` | UIImpactFeedbackGenerator(.medium) |
| Picker scroll (each item) | `selectionChanged()` | UISelectionFeedbackGenerator |
| Destructive action | `impactOccurred("heavy")` | UIImpactFeedbackGenerator(.heavy) |
| Save success | `notificationOccurred("success")` | UINotificationFeedbackGenerator(.success) |
| Validation error | `notificationOccurred("error")` | UINotificationFeedbackGenerator(.error) |
| Warning (unsaved changes) | `notificationOccurred("warning")` | UINotificationFeedbackGenerator(.warning) |
| Pull-to-refresh trigger | `impactOccurred("medium")` | System pull-to-refresh |
| Swipe-to-delete reveal | `impactOccurred("light")` | System swipe gesture |
| Sheet dismiss | (none) | System sheet dismiss |
| Push navigation | `impactOccurred("light")` | System navigation |

## Scroll Behavior

```css
/* Thin iOS-style scrollbar */
.scroll-container::-webkit-scrollbar {
  width: 3px;
}

.scroll-container::-webkit-scrollbar-thumb {
  background: rgba(0, 0, 0, 0.15);
  border-radius: 3px;
}

[data-theme="dark"] .scroll-container::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.15);
}

.scroll-container::-webkit-scrollbar-track {
  background: transparent;
}

/* Momentum scrolling is automatic in WKWebView since iOS 13.
   -webkit-overflow-scrolling: touch is a no-op — do not add it. */
.scroll-container {
  overscroll-behavior-y: contain; /* prevents scroll chaining to parent */
}
```
