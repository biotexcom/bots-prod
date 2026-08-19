# Focus management and scroll behaviour in forms

## Contents

- [Focus Management](#focus-management)
- [Scroll Behavior in Forms](#scroll-behavior-in-forms)
- [Preventing Body Scroll](#preventing-body-scroll)

## Focus Management

### Auto-focus first field on load

```javascript
// Focus the first editable field after the app is ready
// Don't focus immediately — wait for Telegram loading placeholder to clear
setTimeout(() => {
  const firstField = form.querySelector("input:not([type=hidden]), select, textarea");
  if (firstField) firstField.focus();
}, 500);
```

**Caveat:** Auto-focus triggers the keyboard on mobile. Only do this if the form IS the primary content (like an edit form). Don't auto-focus if the form is one section of a larger page.

### Navigate between fields with keyboard "Next" button

```javascript
form.addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;

  const fields = [...form.querySelectorAll(
    "input:not([type=hidden]):not(:disabled), select:not(:disabled), textarea:not(:disabled)"
  )];
  const currentIdx = fields.indexOf(e.target);

  if (currentIdx === -1) return;

  if (currentIdx < fields.length - 1) {
    // Not the last field — move to next
    e.preventDefault();
    fields[currentIdx + 1].focus();
  } else {
    // Last field — close keyboard and submit
    e.preventDefault();
    e.target.blur();
    form.requestSubmit();
  }
});
```

### Focus first invalid field on submit error

```javascript
function focusFirstInvalid() {
  const firstInvalid = form.querySelector(".invalid");
  if (firstInvalid) {
    firstInvalid.focus();
    firstInvalid.scrollIntoView({ behavior: "smooth", block: "center" });
    Telegram.WebApp.HapticFeedback.notificationOccurred("error");
  }
}
```

---

## Scroll Behavior in Forms

### Form container setup

```css
/* Form fills the available viewport */
.form-container {
  height: var(--tg-viewport-stable-height);
  overflow-y: auto;
  overscroll-behavior: contain; /* prevents pull-to-close */
  -webkit-overflow-scrolling: touch;
}

/* Content area scrolls, header/footer stay fixed */
.form-layout {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.form-header {
  flex-shrink: 0;
  padding: 16px;
}

.form-body {
  flex: 1;
  overflow-y: auto;
  padding: 0 16px 16px;
  overscroll-behavior: contain;
}

.form-footer {
  flex-shrink: 0;
  padding: 16px;
  /* MainButton handles this — but if you need custom footer */
}
```

### Reserve space for errors (prevent layout shift)

```css
.field-error {
  min-height: 20px; /* always occupies space even when empty */
}
```

Without this, showing an error shifts all fields below it, potentially scrolling the focused field off-screen.

---

## Preventing Body Scroll

When a form is the full page, prevent body scroll to avoid Telegram's swipe-to-close gesture interfering.

```css
html, body {
  height: var(--tg-viewport-stable-height);
  overflow: hidden;
  overscroll-behavior: none;
}
```

Only the `.form-body` container should scroll:

```css
.form-body {
  overflow-y: auto;
  overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch;
}
```

### Combining with disableVerticalSwipes

```javascript
const tg = Telegram.WebApp;
if (tg.isVersionAtLeast("7.7")) {
  tg.disableVerticalSwipes();
}
```

This prevents the "swipe down to close" gesture. Combined with `overscroll-behavior: contain` on scroll containers, form scrolling works correctly without accidentally closing the app.

### The 1px scroll buffer trick

On iOS, when scroll position is exactly 0, a downward swipe triggers the close gesture even with `overscroll-behavior`. The workaround:

```javascript
const scrollContainer = document.querySelector(".form-body");
scrollContainer.addEventListener("touchstart", () => {
  if (scrollContainer.scrollTop === 0) {
    scrollContainer.scrollTop = 1; // tiny invisible scroll offset
  }
});
```

This ensures the scroll container is never at exactly position 0, preventing the close gesture from firing.
