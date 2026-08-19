# Component CSS Patterns for Telegram Mini Apps

Ready-to-use CSS for common components. All patterns use `--tg-theme-*` variables directly (no alias layer needed for simple apps). Based on TelegramUI patterns adapted for vanilla CSS.

## Contents

- [App skeleton](#app-skeleton)
- [Card / Section](#card)
- [Form input](#form-input)

---

## App skeleton {#app-skeleton}

The foundation layout. Prevents scroll-to-close, handles safe areas, provides scroll container.

```html
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
  <script src="https://telegram.org/js/telegram-web-app.js"></script>
  <link rel="stylesheet" href="app.css">
</head>
<body>
  <div class="app-root">
    <div class="scroll-container">
      <!-- content here -->
    </div>
    <div class="bottom-bar">
      <!-- bottom actions -->
    </div>
  </div>
  <script src="app.js" type="module"></script>
</body>
</html>
```

```css
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --border-width: 1px;
}
@media (min-resolution: 2dppx) {
  :root { --border-width: 0.5px; }
}

html, body {
  overflow: hidden;
  height: var(--tg-viewport-stable-height, 100vh);
}

body {
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Roboto",
               "Helvetica Neue", sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  background: var(--tg-theme-secondary-bg-color, #efeff3);
  color: var(--tg-theme-text-color, #000000);
  font-size: 17px;
  line-height: 22px;
}

.app-root {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.scroll-container {
  flex: 1;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-y: contain;
  padding: 16px;
  padding-top: calc(16px + var(--tg-content-safe-area-inset-top, 0px));
}
```

---

## Card / Section {#card}

iOS Settings-style card on gray background.

```css
.card {
  background: var(--tg-theme-section-bg-color, var(--tg-theme-bg-color, #ffffff));
  border-radius: 12px;
  padding: 16px;
  margin-bottom: 16px;
}

.card-title {
  font-size: 17px;
  font-weight: 600;
  line-height: 22px;
  color: var(--tg-theme-text-color, #000000);
}

.card-subtitle {
  font-size: 14px;
  line-height: 18px;
  color: var(--tg-theme-subtitle-text-color, var(--tg-theme-hint-color, #999999));
  margin-top: 4px;
}

.card-body {
  margin-top: 12px;
  font-size: 17px;
  line-height: 22px;
  color: var(--tg-theme-text-color, #000000);
}
```

---

## Form input {#form-input}

Input with outline via box-shadow (not border). Focus and error states.

```css
.form-group {
  margin-bottom: 16px;
}

.form-label {
  display: block;
  font-size: 14px;
  line-height: 18px;
  color: var(--tg-theme-section-header-text-color, var(--tg-theme-hint-color, #6d6d72));
  margin-bottom: 8px;
  padding-left: 4px;
}

.form-input {
  display: block;
  width: 100%;
  min-height: 48px;
  padding: 12px 16px;
  font-size: 16px; /* 16px prevents iOS zoom on focus */
  line-height: 22px;
  color: var(--tg-theme-text-color, #000000);
  background: var(--tg-theme-section-bg-color, var(--tg-theme-bg-color, #ffffff));
  border: none;
  border-radius: 12px;
  outline: none;
  box-shadow: inset 0 0 0 var(--border-width) var(--tg-theme-section-separator-color, rgba(0,0,0,0.15));
  -webkit-appearance: none;
  appearance: none;
  transition: box-shadow 0.15s ease;
}

.form-input::placeholder {
  color: var(--tg-theme-hint-color, #999999);
}

.form-input:focus {
  box-shadow: inset 0 0 0 2px var(--tg-theme-button-color, #2481cc);
}

.form-input--error {
  box-shadow: inset 0 0 0 2px var(--tg-theme-destructive-text-color, #ff3b30);
}

.form-error {
  font-size: 13px;
  line-height: 18px;
  color: var(--tg-theme-destructive-text-color, #ff3b30);
  margin-top: 4px;
  padding-left: 4px;
}

/* Select dropdown */
.form-select {
  display: block;
  width: 100%;
  min-height: 48px;
  padding: 12px 40px 12px 16px;
  font-size: 16px;
  line-height: 22px;
  color: var(--tg-theme-text-color, #000000);
  background: var(--tg-theme-section-bg-color, var(--tg-theme-bg-color, #ffffff));
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1l5 5 5-5' stroke='%23999' fill='none' stroke-width='1.5' stroke-linecap='round'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 16px center;
  border: none;
  border-radius: 12px;
  outline: none;
  box-shadow: inset 0 0 0 var(--border-width) var(--tg-theme-section-separator-color, rgba(0,0,0,0.15));
  -webkit-appearance: none;
  appearance: none;
  transition: box-shadow 0.15s ease;
}

.form-select:focus {
  box-shadow: inset 0 0 0 2px var(--tg-theme-button-color, #2481cc);
}
```

---
