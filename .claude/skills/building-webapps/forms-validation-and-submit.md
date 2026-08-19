# Form validation, error display and fetch submission

## Contents

- [Validation — show errors on blur, block on submit](#validation-show-errors-on-blur-block-on-submit)
- [Error display CSS](#error-display-css)
- [Form submission via fetch (never form.action)](#form-submission-via-fetch-never-formaction)
- [Detailed references](#detailed-references)

## Validation — show errors on blur, block on submit

```javascript
const form = document.getElementById("contact-form");

// Validate on blur (when user leaves a field) — immediate feedback
form.addEventListener("focusout", (e) => {
  if (e.target.matches("input, select, textarea")) {
    validateField(e.target);
  }
});

// Block submit if invalid
form.addEventListener("submit", (e) => {
  e.preventDefault(); // always prevent — we submit via fetch
  if (validateAll()) {
    submitForm();
  }
});

function validateField(field) {
  const errorEl = document.getElementById(`${field.id}-error`);
  if (!errorEl) return;

  // Clear previous error
  errorEl.textContent = "";
  field.removeAttribute("aria-invalid");
  field.classList.remove("invalid");

  // Check validity
  if (!field.checkValidity()) {
    showFieldError(field, errorEl, getErrorMessage(field));
    return false;
  }

  // Custom business rules (beyond HTML validation)
  const customError = checkBusinessRules(field);
  if (customError) {
    field.setCustomValidity(customError);
    showFieldError(field, errorEl, customError);
    return false;
  }

  field.setCustomValidity(""); // clear custom errors
  return true;
}

function showFieldError(field, errorEl, message) {
  errorEl.textContent = message;
  field.setAttribute("aria-invalid", "true");
  field.classList.add("invalid");
}

function getErrorMessage(field) {
  const v = field.validity;
  if (v.valueMissing) return "Required";
  if (v.typeMismatch) return `Enter a valid ${field.type}`;
  if (v.patternMismatch) return field.title || "Invalid format";
  if (v.tooShort) return `At least ${field.minLength} characters`;
  if (v.tooLong) return `Max ${field.maxLength} characters`;
  if (v.rangeUnderflow) return `Min ${field.min}`;
  if (v.rangeOverflow) return `Max ${field.max}`;
  return field.validationMessage; // browser fallback
}

function validateAll() {
  const fields = form.querySelectorAll("input, select, textarea");
  let firstInvalid = null;
  for (const field of fields) {
    if (!validateField(field) && !firstInvalid) {
      firstInvalid = field;
    }
  }
  if (firstInvalid) {
    firstInvalid.focus();
    firstInvalid.scrollIntoView({ behavior: "smooth", block: "center" });
    // Haptic feedback for error
    Telegram.WebApp.HapticFeedback.notificationOccurred("error");
  }
  return !firstInvalid;
}
```

**Why `focusout` (not `input` or `change`):**
- `input` fires on every keystroke — annoying to show errors while still typing
- `change` fires only on blur for text inputs — same timing as `focusout`
- `focusout` bubbles (unlike `blur`) — one listener on the form catches all fields

**Why `novalidate` + manual validation:**
- Browser's `reportValidity()` shows native tooltips that look inconsistent across platforms and can't be styled
- Manual validation gives full control over error presentation and timing
- Still uses `checkValidity()` and `validity` object — the Constraint Validation API does the actual checking, we just control display

## Error display CSS

```css
.error {
  display: block;
  min-height: 20px; /* reserve space to prevent layout shift */
  color: var(--tg-theme-destructive-text-color, #ff3b30);
  font-size: 13px;
  padding-top: 4px;
}

.form-field input.invalid,
.form-field select.invalid {
  border-color: var(--tg-theme-destructive-text-color, #ff3b30);
}

/* Shake animation on submit error */
@keyframes shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-6px); }
  75% { transform: translateX(6px); }
}

.form-field.shake {
  animation: shake 0.3s ease-in-out;
}
```

## Form submission via fetch (never form.action)

In Telegram Mini Apps, always submit forms via `fetch()` with initData auth — never use `<form action="...">` which would navigate away from the app.

```javascript
async function submitForm() {
  const tg = Telegram.WebApp;
  tg.MainButton.showProgress(false); // disable + show spinner

  const data = Object.fromEntries(new FormData(form));

  try {
    const res = await fetch(`/api/contact/${contactId}`, {
      method: "PUT",
      headers: {
        "Authorization": `tma ${tg.initData}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Save failed");
    }

    tg.HapticFeedback.notificationOccurred("success");
    tg.close();
  } catch (err) {
    tg.MainButton.hideProgress();
    tg.showAlert(err.message);
  }
}
```

## Detailed references

- `forms-input-attributes.md` — inputmode keyboard mapping (iOS/Android), autocomplete values, enterkeyhint
- `forms-validation-api.md` — Constraint Validation API, CSS pseudo-classes, error display patterns
- `forms-keyboard.md` — iOS keyboard covering inputs, scrollIntoView, viewport height, focus management
