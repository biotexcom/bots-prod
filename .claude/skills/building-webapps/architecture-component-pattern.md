# UI Component Pattern

## Contents

- [The Contract](#the-contract)
- [Basic component](#basic-component)

## The Contract

Every UI component is a **factory function** that returns an object with `el` (DOM element) and `destroy` (cleanup function). This is the only pattern — no classes, no inheritance, no render loops.

```javascript
// The component contract:
// createComponent(params) → { el: HTMLElement, destroy: () => void }
```

The router calls `destroy()` when navigating away. The component cleans up all its listeners, timers, and subscriptions in `destroy()`.

---

## Basic component

```javascript
// src/ui/components/field.js
export function createField({ id, label, type = "text", inputmode, pattern, required, error }) {
  const controller = new AbortController();
  const { signal } = controller;

  // Build DOM
  const wrapper = document.createElement("div");
  wrapper.className = "form-field";

  const labelEl = document.createElement("label");
  labelEl.htmlFor = id;
  labelEl.textContent = label;

  const input = document.createElement("input");
  input.id = id;
  input.type = type;
  if (inputmode) input.inputMode = inputmode;
  if (pattern) input.pattern = pattern;
  if (required) input.required = true;
  input.enterKeyHint = "next";

  const errorEl = document.createElement("span");
  errorEl.id = `${id}-error`;
  errorEl.className = "field-error";
  errorEl.setAttribute("role", "alert");
  errorEl.setAttribute("aria-live", "polite");
  input.setAttribute("aria-describedby", errorEl.id);

  wrapper.append(labelEl, input, errorEl);

  // Methods
  function getValue() {
    return input.value.trim();
  }

  function setValue(value) {
    input.value = value ?? "";
  }

  function showError(message) {
    errorEl.textContent = message;
    input.classList.add("invalid");
    input.setAttribute("aria-invalid", "true");
  }

  function clearError() {
    errorEl.textContent = "";
    input.classList.remove("invalid");
    input.removeAttribute("aria-invalid");
  }

  function focus() {
    input.focus();
  }

  return {
    el: wrapper,
    input,
    getValue,
    setValue,
    showError,
    clearError,
    focus,
    destroy: () => controller.abort(),
  };
}
```

### Usage in a screen

```javascript
const nameField = createField({ id: "name", label: "Name", required: true });
const ageField = createField({ id: "age", label: "Age", inputmode: "numeric", pattern: "[0-9]*" });

form.append(nameField.el, ageField.el);

// Later, read values:
const name = nameField.getValue();

// Cleanup when screen is destroyed:
nameField.destroy();
ageField.destroy();
```

---
