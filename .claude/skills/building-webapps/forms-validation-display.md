# Validation timing, error display and custom business rules

## Contents

- [Validation Timing](#validation-timing)
- [Error Display Patterns](#error-display-patterns)
- [Custom Business Rules](#custom-business-rules)

## Validation Timing

### When to validate each field

| Event | When it fires | Best for |
|-------|--------------|----------|
| `focusout` | User leaves the field | First-time validation — show error after user finishes typing |
| `input` | Every keystroke/change | Clearing errors as user corrects them |
| `submit` | Form submit attempted | Final validation before sending |

### Recommended strategy: validate on blur, clear on input

```javascript
// Show error when user leaves the field
form.addEventListener("focusout", (e) => {
  if (e.target.matches("input, select, textarea")) {
    validateField(e.target);
  }
});

// Clear error as soon as user starts fixing it
form.addEventListener("input", (e) => {
  if (e.target.classList.contains("invalid")) {
    // Re-validate to possibly clear the error
    validateField(e.target);
  }
});
```

This gives users immediate feedback when they leave a field wrong, and instant relief when they start correcting it. Don't show errors while the user is still typing — it's annoying and discouraging.

### `<select>` validation timing

`<select>` fires `change` (not `input`) when the user picks an option. Add a `change` listener:

```javascript
form.addEventListener("change", (e) => {
  if (e.target.matches("select") && e.target.classList.contains("invalid")) {
    validateField(e.target);
  }
});
```

---

## Error Display Patterns

### Pattern 1: Inline errors (recommended for mobile)

Error text below each field. Reserves space to prevent layout shift.

```html
<div class="form-field">
  <label for="age">Age</label>
  <input id="age" type="text" inputmode="numeric" pattern="[0-9]*"
         aria-describedby="age-error">
  <span id="age-error" class="field-error" role="alert" aria-live="polite"></span>
</div>
```

```css
.field-error {
  display: block;
  min-height: 20px; /* prevents layout shift */
  font-size: 13px;
  line-height: 20px;
  color: var(--tg-theme-destructive-text-color, #ff3b30);
  padding-top: 4px;
  /* Empty span takes space but shows nothing */
}
```

### Pattern 2: Shake animation on submit

When user taps "Save" with invalid fields, shake the first invalid field:

```css
@keyframes shake {
  0%, 100% { transform: translateX(0); }
  20% { transform: translateX(-8px); }
  40% { transform: translateX(8px); }
  60% { transform: translateX(-4px); }
  80% { transform: translateX(4px); }
}

.form-field.shake {
  animation: shake 0.4s ease-in-out;
}
```

```javascript
function shakeField(field) {
  const wrapper = field.closest(".form-field");
  wrapper.classList.add("shake");
  wrapper.addEventListener("animationend", () => {
    wrapper.classList.remove("shake");
  }, { once: true });
}
```

### Pattern 3: Summary error at top (for long forms)

If the form has many fields and errors below the fold, show a summary using safe DOM methods:

```javascript
function showFormErrors(errors) {
  const summary = document.getElementById("error-summary");
  summary.textContent = ""; // clear previous
  for (const { fieldId, message } of errors) {
    const link = document.createElement("a");
    link.href = `#${fieldId}`;
    link.className = "error-link";
    link.textContent = message;
    summary.appendChild(link);
  }
  summary.hidden = false;
  summary.scrollIntoView({ behavior: "smooth" });
}
```

### Haptic feedback

Always pair error display with Telegram haptic feedback:

```javascript
if (hasErrors) {
  Telegram.WebApp.HapticFeedback.notificationOccurred("error");
}
```

---

## Custom Business Rules

HTML validation handles format (required, pattern, min/max). Business rules need JS:

```javascript
function checkBusinessRules(field) {
  switch (field.id) {
    case "age": {
      const age = parseInt(field.value, 10);
      if (Number.isNaN(age)) return "Enter a number";
      if (age < 14) return "Minimum age is 14";
      if (age > 60) return "Maximum age is 60";
      return null;
    }
    case "weight": {
      const weight = parseFloat(field.value.replace(",", "."));
      if (Number.isNaN(weight)) return "Enter a number";
      if (weight < 30) return "Minimum weight is 30 kg";
      if (weight > 200) return "Maximum weight is 200 kg";
      return null;
    }
    case "phone": {
      const phone = field.value.replace(/\D/g, "");
      if (phone.length < 9) return "Phone number too short";
      if (phone.length > 12) return "Phone number too long";
      return null;
    }
    default:
      return null;
  }
}
```

Note: `min`/`max` attributes on `type="text"` don't trigger `rangeUnderflow`/`rangeOverflow` (those only work on `type="number"`, `type="date"`, etc.). For text inputs with numeric content, validate ranges in JS.
