# iOS text-input rows and toggle switches

## Contents

- [3. Text Input Row](#3-text-input-row)
- [4. Toggle Switch](#4-toggle-switch)

## 3. Text Input Row

Inline input inside a cell. Label left, right-aligned input, no border. Used for name, age, height, weight.

```html
<div class="ios-cell ios-cell--input">
  <label class="ios-cell__label" for="name">Name</label>
  <input class="ios-cell__input" id="name" type="text"
         placeholder="\u2014" autocomplete="name" enterkeyhint="next">
</div>
```

The `\u2014` is an em dash — the iOS convention for empty inline fields (not "Enter name...").

```css
.ios-cell--input {
  cursor: text;
}

.ios-cell--input:active {
  background: none; /* no pressed state on input cells */
}

.ios-cell__input {
  flex: 1;
  min-width: 0;
  border: none;
  background: none;
  outline: none;
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  color: var(--ios-text-primary);
  text-align: right;
  padding: 0;
  margin-left: 8px;
  min-height: var(--ios-cell-height);
  caret-color: var(--ios-tint);
}

.ios-cell__input::placeholder {
  color: var(--ios-text-tertiary);
  opacity: 0.5;
}

/* Numeric inputs: always right-aligned */
.ios-cell__input[inputmode="numeric"],
.ios-cell__input[inputmode="decimal"] {
  text-align: right;
}

/* Prevent iOS auto-zoom (font-size >= 16px required) */
.ios-cell__input {
  font-size: max(17px, 16px); /* redundant safety — 17 > 16 */
}
```

---

## 4. Toggle Switch

iOS-style toggle: 51x31px, green when on, animated knob.

```html
<div class="ios-cell">
  <span class="ios-cell__label">Notifications</span>
  <label class="ios-toggle">
    <input type="checkbox" class="ios-toggle__input">
    <span class="ios-toggle__track"></span>
  </label>
</div>
```

```css
.ios-toggle {
  position: relative;
  width: var(--ios-toggle-width);
  height: var(--ios-toggle-height);
  flex-shrink: 0;
  margin-left: 8px;
}

.ios-toggle__input {
  position: absolute;
  opacity: 0;
  width: 0;
  height: 0;
}

.ios-toggle__track {
  display: block;
  width: 100%;
  height: 100%;
  border-radius: calc(var(--ios-toggle-height) / 2);
  background: var(--ios-toggle-off);
  transition: background var(--ios-toggle-duration) ease;
  cursor: pointer;
  position: relative;
}

/* Knob */
.ios-toggle__track::after {
  content: "";
  position: absolute;
  top: 2px;
  left: 2px;
  width: 27px;
  height: 27px;
  border-radius: 50%;
  background: #ffffff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.15), 0 1px 1px rgba(0, 0, 0, 0.06);
  transition: transform var(--ios-toggle-duration) ease;
}

/* Checked state */
.ios-toggle__input:checked + .ios-toggle__track {
  background: var(--ios-toggle-on);
}

.ios-toggle__input:checked + .ios-toggle__track::after {
  transform: translateX(20px);
}

/* Press/hold squeeze effect — knob stretches wider (iOS native detail) */
.ios-toggle__track:active::after {
  width: 33px;
}

.ios-toggle__input:checked + .ios-toggle__track:active::after {
  width: 33px;
  transform: translateX(14px); /* adjust for wider knob */
}
```

Toggle JS (haptic feedback):

```javascript
function initToggle(toggleEl) {
  const input = toggleEl.querySelector(".ios-toggle__input");
  input.addEventListener("change", () => {
    Telegram.WebApp.HapticFeedback.impactOccurred("medium");
  });
}
```

---
