# iOS action buttons, section headers and toasts

## Contents

- [5. Action Buttons](#5-action-buttons)
- [6. Section Header & Footer](#6-section-header-footer)
- [7. Toast](#7-toast)

## 5. Action Buttons

iOS forms use text-style buttons — never filled. Blue for actions, red for destructive.

```html
<!-- In a section: tappable cell-style button -->
<div class="ios-section">
  <button class="ios-cell ios-cell--action">
    <span class="ios-cell__label ios-cell__label--tint">Add Phone</span>
  </button>
</div>

<!-- Destructive button -->
<div class="ios-section">
  <button class="ios-cell ios-cell--action">
    <span class="ios-cell__label ios-cell__label--destructive">Delete Contact</span>
  </button>
</div>

<!-- Centered action (like "Sign Out" in Settings) -->
<div class="ios-section">
  <button class="ios-cell ios-cell--action ios-cell--centered">
    <span class="ios-cell__label ios-cell__label--destructive">Sign Out</span>
  </button>
</div>
```

```css
.ios-cell__label--tint {
  color: var(--ios-tint);
}

.ios-cell__label--destructive {
  color: var(--ios-destructive);
}

.ios-cell--centered {
  justify-content: center;
}

/* Button press: lower opacity */
.ios-cell--action:active {
  opacity: 0.3;
}
```

---

## 6. Section Header & Footer

```html
<div class="ios-section-header">GENERAL</div>
<div class="ios-section">
  <!-- cells -->
</div>
<div class="ios-section-footer">
  Your name will be visible to other users.
</div>
```

```css
.ios-section-header {
  font-size: 13px;
  line-height: 18px;
  letter-spacing: -0.08px;
  text-transform: uppercase;
  color: var(--ios-text-secondary);
  padding: 0 calc(var(--ios-section-inset) + var(--ios-cell-padding-h));
  padding-bottom: var(--ios-section-header-padding-bottom);
}

.ios-section-footer {
  font-size: 13px;
  line-height: 18px;
  letter-spacing: -0.08px;
  color: var(--ios-text-secondary);
  padding: var(--ios-section-footer-padding-top) calc(var(--ios-section-inset) + var(--ios-cell-padding-h)) 0;
}

/* When header follows a section (not first on page) */
.ios-section + .ios-section-header {
  margin-top: var(--ios-section-gap);
}

/* When footer is followed by a header, reduce gap */
.ios-section-footer + .ios-section-header {
  margin-top: calc(var(--ios-section-gap) - 12px);
}
```

---

## 7. Toast

Semi-transparent notification with backdrop blur, appears at top.

```html
<div class="ios-toast" role="status" aria-live="polite">
  <span class="ios-toast__text">Saved</span>
</div>
```

```css
.ios-toast {
  position: fixed;
  top: calc(12px + var(--tg-content-safe-area-inset-top, 0px));
  left: 50%;
  transform: translateX(-50%) translateY(-100px);
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 20px;
  border-radius: 20px;
  background: rgba(0, 0, 0, 0.7);
  -webkit-backdrop-filter: blur(20px);
  backdrop-filter: blur(20px);
  color: #ffffff;
  font-size: 15px;
  line-height: 20px;
  letter-spacing: -0.24px;
  font-weight: 500;
  z-index: 1000;
  pointer-events: none;
  opacity: 0;
  transition:
    transform var(--ios-sheet-duration) var(--ios-push-easing),
    opacity var(--ios-fade-duration) ease;
}

.ios-toast--visible {
  transform: translateX(-50%) translateY(0);
  opacity: 1;
}
```

Toast JS:

```javascript
function showToast(text, duration = 2000) {
  const toast = document.createElement("div");
  toast.className = "ios-toast";
  toast.setAttribute("role", "status");
  toast.textContent = text;
  document.body.appendChild(toast);

  // Trigger animation (next frame)
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      toast.classList.add("ios-toast--visible");
    });
  });

  setTimeout(() => {
    toast.classList.remove("ios-toast--visible");
    toast.addEventListener("transitionend", () => toast.remove(), { once: true });
  }, duration);
}
```

---
