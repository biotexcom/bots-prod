# Screen components, key principles and a worked select component

## Contents

- [Screen component](#screen-component)
- [Key principles](#key-principles)
- [Select component example](#select-component-example)

## Screen component

A screen is a larger component that mounts into the `#app` container and manages its own sub-components.

```javascript
// src/ui/screens/edit.js
import { createField } from "../components/field.js";
import { createSelect } from "../components/select.js";
import { contactState } from "../../state/contact.js";

export function editScreen({ contactId }) {
  const controller = new AbortController();
  const { signal } = controller;
  const tg = window.Telegram.WebApp;

  // Root element
  const el = document.createElement("div");
  el.className = "screen edit-screen";

  // Create sub-components
  const nameField = createField({ id: "name", label: "Name", required: true });
  const cityField = createSelect({ id: "city", label: "City", options: CITIES });
  const ageField = createField({ id: "age", label: "Age", inputmode: "numeric", pattern: "[0-9]*" });

  const form = document.createElement("form");
  form.setAttribute("novalidate", "");
  form.append(nameField.el, cityField.el, ageField.el);
  el.appendChild(form);

  // Load data
  contactState.load(contactId).then((contact) => {
    nameField.setValue(contact.name);
    cityField.setValue(contact.city);
    ageField.setValue(contact.age);
  });

  // MainButton
  tg.MainButton.setText("Save");
  tg.MainButton.show();

  function onSave() {
    const data = {
      name: nameField.getValue(),
      city: cityField.getValue(),
      age: ageField.getValue(),
    };
    contactState.save(contactId, data)
      .then(() => tg.close())
      .catch((err) => tg.showAlert(err.message));
  }

  tg.MainButton.onClick(onSave);

  // Keyboard navigation
  form.addEventListener("focusout", (e) => {
    if (e.target.matches("input, select")) {
      validateField(e.target);
    }
  }, { signal });

  return {
    el,
    destroy() {
      controller.abort();           // remove all DOM listeners
      tg.MainButton.offClick(onSave); // remove Telegram listener
      tg.MainButton.hide();
      nameField.destroy();          // cleanup sub-components
      cityField.destroy();
      ageField.destroy();
    },
  };
}
```

---

## Key principles

### 1. Factory function, not class

Classes add complexity without benefit for simple components. A factory function is:
- Easier to read (no `this` confusion)
- Naturally encapsulates state in closure
- Composable (call other factories to build sub-components)

### 2. AbortController for all listeners

Every component creates its own `AbortController`. All `addEventListener` calls pass `{ signal }`. `destroy()` calls `controller.abort()` — one call removes everything.

Exception: Telegram SDK listeners (`MainButton.onClick`) don't support signals — remove them explicitly in `destroy()`.

### 3. destroy() cleans up EVERYTHING

The `destroy()` function must:
- Abort the AbortController (removes all DOM listeners)
- Remove Telegram SDK listeners (`offClick`, `BackButton.offClick`)
- Destroy all sub-components
- Clear any timers (`clearInterval`, `clearTimeout`)
- Unsubscribe from state changes

If you forget any of these, you get a memory leak. The AbortController pattern makes DOM listeners impossible to forget — it's the timer and state subscriptions you need to be careful about.

### 4. Components don't know about routing

A component receives data as parameters and exposes methods to get/set values. It never calls `router.navigate()` — that's the screen's job. This keeps components reusable.

### 5. Screens own Telegram SDK interaction

`MainButton`, `BackButton`, `HapticFeedback` — all Telegram SDK calls happen in screens, not components. A form field component doesn't know it's in Telegram. A screen does.

---

## Select component example

```javascript
// src/ui/components/select.js
export function createSelect({ id, label, options, required, placeholder = "Select..." }) {
  const wrapper = document.createElement("div");
  wrapper.className = "form-field";

  const labelEl = document.createElement("label");
  labelEl.htmlFor = id;
  labelEl.textContent = label;

  const select = document.createElement("select");
  select.id = id;
  if (required) select.required = true;

  // Placeholder option
  const placeholderOpt = document.createElement("option");
  placeholderOpt.value = "";
  placeholderOpt.textContent = placeholder;
  placeholderOpt.disabled = true;
  placeholderOpt.selected = true;
  select.appendChild(placeholderOpt);

  // Populate options
  for (const { value, text } of options) {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = text;
    select.appendChild(opt);
  }

  const errorEl = document.createElement("span");
  errorEl.id = `${id}-error`;
  errorEl.className = "field-error";
  errorEl.setAttribute("role", "alert");

  wrapper.append(labelEl, select, errorEl);

  return {
    el: wrapper,
    getValue: () => select.value,
    setValue: (v) => { select.value = v ?? ""; },
    showError: (msg) => { errorEl.textContent = msg; select.classList.add("invalid"); },
    clearError: () => { errorEl.textContent = ""; select.classList.remove("invalid"); },
    focus: () => select.focus(),
    destroy: () => {},  // native select has no listeners to clean up
  };
}
```
