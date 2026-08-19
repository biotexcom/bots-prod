# iOS loading skeletons, empty states, validation errors and badges

## Contents

- [9. Loading Skeleton](#9-loading-skeleton)
- [10. Empty State](#10-empty-state)
- [11. Validation Error](#11-validation-error)
- [12. Badge](#12-badge)

## 9. Loading Skeleton

Shimmer animation matching content layout. Gray rectangles with moving gradient.

```html
<div class="ios-section">
  <div class="ios-cell ios-cell--static">
    <div class="ios-skeleton ios-skeleton--text" style="width: 40%"></div>
    <div class="ios-skeleton ios-skeleton--text" style="width: 30%; margin-left: auto"></div>
  </div>
  <div class="ios-cell ios-cell--static">
    <div class="ios-skeleton ios-skeleton--text" style="width: 50%"></div>
    <div class="ios-skeleton ios-skeleton--text" style="width: 25%; margin-left: auto"></div>
  </div>
</div>
```

```css
.ios-skeleton {
  height: 14px;
  border-radius: 4px;
  background: linear-gradient(
    90deg,
    rgba(0, 0, 0, 0.06) 25%,
    rgba(0, 0, 0, 0.10) 50%,
    rgba(0, 0, 0, 0.06) 75%
  );
  background-size: 200% 100%;
  animation: ios-shimmer 1.5s ease infinite;
}

@keyframes ios-shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

.ios-skeleton--text {
  height: 14px;
}

.ios-skeleton--circle {
  width: 29px;
  height: 29px;
  border-radius: 6px;
  flex-shrink: 0;
  margin-right: 12px;
}

/* Dark mode skeleton */
[data-theme="dark"] .ios-skeleton {
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.05) 25%,
    rgba(255, 255, 255, 0.10) 50%,
    rgba(255, 255, 255, 0.05) 75%
  );
  background-size: 200% 100%;
}
```

---

## 10. Empty State

Centered layout with large icon, title, subtitle, and optional action button.

```html
<div class="ios-empty">
  <div class="ios-empty__icon">
    <svg width="50" height="50" viewBox="0 0 24 24" fill="none"
         stroke="currentColor" stroke-width="1.5">
      <!-- icon path -->
    </svg>
  </div>
  <div class="ios-empty__title">No Contacts</div>
  <div class="ios-empty__subtitle">Import contacts to get started</div>
  <button class="ios-empty__action">Import CSV</button>
</div>
```

```css
.ios-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 60px var(--ios-section-inset);
  min-height: 300px;
}

.ios-empty__icon {
  color: var(--ios-text-tertiary);
  margin-bottom: 16px;
  opacity: 0.6;
}

.ios-empty__title {
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  font-weight: 600;
  color: var(--ios-text-primary);
  margin-bottom: 4px;
}

.ios-empty__subtitle {
  font-size: 15px;
  line-height: 20px;
  letter-spacing: -0.24px;
  color: var(--ios-text-secondary);
  margin-bottom: 20px;
  max-width: 280px;
}

.ios-empty__action {
  background: none;
  border: none;
  color: var(--ios-tint);
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  cursor: pointer;
  padding: 8px 16px;
}

.ios-empty__action:active {
  opacity: 0.3;
}
```

---

## 11. Validation Error

Red error text below section (not below individual field). Shake animation on invalid field.

```css
.ios-section-error {
  font-size: 13px;
  line-height: 18px;
  letter-spacing: -0.08px;
  color: var(--ios-destructive);
  padding: var(--ios-section-footer-padding-top) calc(var(--ios-section-inset) + var(--ios-cell-padding-h)) 0;
  min-height: 0;
  overflow: hidden;
  transition: opacity var(--ios-fade-duration) ease;
}

.ios-section-error:empty {
  display: none;
}

/* Shake animation on invalid field */
@keyframes ios-shake {
  0%, 100% { transform: translateX(0); }
  20% { transform: translateX(-6px); }
  40% { transform: translateX(6px); }
  60% { transform: translateX(-4px); }
  80% { transform: translateX(4px); }
}

.ios-cell--shake {
  animation: ios-shake 0.3s ease-in-out;
}
```

Validation JS:

```javascript
function showSectionError(sectionEl, message) {
  let errorEl = sectionEl.nextElementSibling;
  if (!errorEl?.classList.contains("ios-section-error")) {
    errorEl = document.createElement("div");
    errorEl.className = "ios-section-error";
    errorEl.setAttribute("role", "alert");
    sectionEl.after(errorEl);
  }
  errorEl.textContent = message;
}

function clearSectionError(sectionEl) {
  const errorEl = sectionEl.nextElementSibling;
  if (errorEl?.classList.contains("ios-section-error")) {
    errorEl.textContent = "";
  }
}

function shakeCell(cellEl) {
  cellEl.classList.remove("ios-cell--shake");
  // Force reflow to restart animation
  void cellEl.offsetWidth;
  cellEl.classList.add("ios-cell--shake");
  Telegram.WebApp.HapticFeedback.notificationOccurred("error");
}
```

---

## 12. Badge

Small colored indicator, typically on cells or icons.

```css
.ios-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: 10px;
  background: var(--ios-destructive);
  color: #ffffff;
  font-size: 13px;
  line-height: 18px;
  font-weight: 500;
  flex-shrink: 0;
  margin-left: 8px;
}

.ios-badge--tint {
  background: var(--ios-tint);
}

.ios-badge--muted {
  background: var(--ios-text-secondary);
}
```
