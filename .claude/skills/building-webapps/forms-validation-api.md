# Form Validation Patterns

## Contents

- [Constraint Validation API](#constraint-validation-api)
- [CSS Pseudo-Classes](#css-pseudo-classes)

---

## Constraint Validation API

The browser has a built-in validation system. Use it for structural validation (required, format, length, range) and add custom JS for business rules.

### validity object

Every `<input>`, `<select>`, `<textarea>` has a `.validity` property (ValidityState):

| Property | True when | HTML attribute |
|----------|-----------|---------------|
| `valueMissing` | Empty + `required` | `required` |
| `typeMismatch` | Value doesn't match `type` | `type="email"`, `type="url"` |
| `patternMismatch` | Value doesn't match `pattern` | `pattern="[0-9]*"` |
| `tooShort` | Shorter than `minlength` | `minlength="3"` |
| `tooLong` | Longer than `maxlength` | `maxlength="100"` |
| `rangeUnderflow` | Less than `min` | `min="14"` |
| `rangeOverflow` | Greater than `max` | `max="60"` |
| `stepMismatch` | Doesn't match `step` | `step="0.5"` |
| `badInput` | Browser can't parse input | `type="number"` with letters |
| `customError` | `setCustomValidity()` was called | JS code |
| `valid` | All above are `false` | |

### Methods

```javascript
// Check if field is valid (returns boolean, no side effects)
field.checkValidity();    // true/false

// Check + show browser's native error tooltip (avoid in WebView)
field.reportValidity();   // true/false + shows tooltip

// Set custom error (makes field invalid until cleared)
field.setCustomValidity("Phone already exists");
// Clear custom error (makes field valid again, if other checks pass)
field.setCustomValidity("");

// Browser's auto-generated error message
field.validationMessage;  // "Please fill out this field." etc.
```

### reportValidity() in WebView

`reportValidity()` shows native browser error tooltips. These look different on every platform:
- **iOS WebView:** Small popover above the field — but may be clipped by the viewport edge
- **Android WebView:** Tooltip below the field — may overlap other elements
- **Desktop:** Standard Chrome tooltip

Because the appearance can't be styled and may be clipped in WebView, prefer **manual error display** (inline `<span>` elements) over `reportValidity()`.

---

## CSS Pseudo-Classes

### The page-load problem

`:invalid` applies **immediately on page load** to empty `required` fields — the form shows red borders before the user has typed anything.

### Solutions

**Option 1: Class-based (recommended)**

Don't use `:invalid` at all. Add/remove a class in JS after user interaction:

```css
/* Only show error styles when JS adds the class */
input.invalid { border-color: var(--tg-theme-destructive-text-color, #ff3b30); }
```

```javascript
function validateField(field) {
  if (!field.checkValidity()) {
    field.classList.add("invalid");
  } else {
    field.classList.remove("invalid");
  }
}
```

**Option 2: `:user-invalid` (modern browsers)**

`:user-invalid` only matches after user interaction. Supported in Chrome 119+, Safari 16.5+.

```css
input:user-invalid {
  border-color: var(--tg-theme-destructive-text-color, #ff3b30);
}
```

This works in Telegram WebView (Android 119+, iOS 16.5+) — but the class-based approach is more reliable and gives you more control.

**Option 3: `:not(:placeholder-shown):invalid`**

Works if every input has a `placeholder`. Matches "has content AND invalid":

```css
input:not(:placeholder-shown):invalid {
  border-color: red;
}
```

Limitation: doesn't work for `<select>` or inputs without placeholders.

### Useful pseudo-classes

| Selector | Matches | Safe in WebView? |
|----------|---------|-----------------|
| `:valid` | Field passes validation | Yes |
| `:invalid` | Field fails validation (careful: fires on load) | Yes |
| `:required` | Has `required` attribute | Yes |
| `:optional` | No `required` attribute | Yes |
| `:placeholder-shown` | Placeholder visible (empty field) | Yes |
| `:user-valid` | Valid after user interaction | Chrome 119+, Safari 16.5+ |
| `:user-invalid` | Invalid after user interaction | Chrome 119+, Safari 16.5+ |
| `:focus-visible` | Focused via keyboard (not touch) | Yes |
| `:disabled` | Disabled state | Yes |
| `:read-only` | Has `readonly` attribute | Yes |

---
