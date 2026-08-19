# iOS cell rows

## Contents

- [Cell with icon](#cell-with-icon)
- [Cell with subtitle](#cell-with-subtitle)

## 2. Cell Row

Standard iOS cell: label left, value + chevron right. 44px height, inset separator.

```html
<div class="ios-section">
  <button class="ios-cell" data-action="open-city">
    <span class="ios-cell__label">City</span>
    <span class="ios-cell__value">Tashkent</span>
    <span class="ios-cell__chevron" aria-hidden="true"></span>
  </button>
  <button class="ios-cell" data-action="open-blood">
    <span class="ios-cell__label">Blood Type</span>
    <span class="ios-cell__value">A+</span>
    <span class="ios-cell__chevron" aria-hidden="true"></span>
  </button>
</div>
```

```css
.ios-cell {
  display: flex;
  align-items: center;
  width: 100%;
  min-height: var(--ios-cell-height);
  padding: 0 var(--ios-cell-padding-h);
  background: none;
  border: none;
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;
  position: relative;
  -webkit-tap-highlight-color: transparent;
}

/* Inset separator between cells */
.ios-cell + .ios-cell::before {
  content: "";
  position: absolute;
  top: 0;
  left: var(--ios-separator-inset);
  right: 0;
  height: var(--ios-separator-height);
  background: var(--ios-separator);
}

/* Cell with icon: wider separator inset */
.ios-cell--has-icon + .ios-cell::before {
  left: var(--ios-separator-inset-icon);
}

.ios-cell__label {
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  flex: 1;
  min-width: 0;
}

.ios-cell__value {
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  color: var(--ios-text-secondary);
  margin-left: 8px;
  text-align: right;
  flex-shrink: 0;
  max-width: 60%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Chevron (CSS-only, no SVG needed) */
.ios-cell__chevron {
  width: 7px;
  height: 12px;
  margin-left: 6px;
  flex-shrink: 0;
  position: relative;
}

.ios-cell__chevron::after {
  content: "";
  position: absolute;
  top: 50%;
  left: 0;
  width: 8.5px;
  height: 8.5px;
  border-right: 2px solid var(--ios-text-tertiary);
  border-bottom: 2px solid var(--ios-text-tertiary);
  transform: translateY(-50%) rotate(-45deg);
  opacity: 0.35;
}

/* Pressed state */
.ios-cell:active {
  background: var(--ios-pressed-bg);
}

/* Pressed fade out (applied via JS on touchend) */
.ios-cell--pressed-fade {
  transition: background var(--ios-pressed-duration) ease;
  background: transparent;
}

/* Non-interactive cell (display only, no chevron) */
.ios-cell--static {
  cursor: default;
}

.ios-cell--static:active {
  background: none;
}
```

### Cell with icon

```html
<button class="ios-cell ios-cell--has-icon" data-action="wifi">
  <span class="ios-cell__icon" style="background: #007aff">
    <svg width="18" height="18" viewBox="0 0 24 24" fill="white">
      <!-- icon path -->
    </svg>
  </span>
  <span class="ios-cell__label">Wi-Fi</span>
  <span class="ios-cell__value">Home Network</span>
  <span class="ios-cell__chevron" aria-hidden="true"></span>
</button>
```

```css
.ios-cell__icon {
  width: 29px;
  height: 29px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-right: 12px;
}

.ios-cell__icon svg {
  width: 18px;
  height: 18px;
}
```

### Cell with subtitle

```css
.ios-cell--subtitle {
  min-height: var(--ios-cell-height-subtitle);
  flex-wrap: wrap;
  align-content: center;
  padding-top: 8px;
  padding-bottom: 8px;
}

.ios-cell--subtitle .ios-cell__label {
  width: 100%;
}

.ios-cell__subtitle {
  font-size: 15px;
  line-height: 20px;
  letter-spacing: -0.24px;
  color: var(--ios-text-secondary);
  width: 100%;
}
```

---
