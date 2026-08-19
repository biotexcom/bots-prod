# Mini App SDK pitfalls — lifecycle, MainButton, sendData

## Contents

- [SDK Lifecycle Mistakes](#sdk-lifecycle-mistakes)
- [MainButton Pitfalls](#mainbutton-pitfalls)
- [sendData Limitations](#senddata-limitations)

## SDK Lifecycle Mistakes

### 1. Not calling `ready()` first

```javascript
// BAD — user sees loading placeholder for 2+ seconds
const data = await fetch("/api/data");
Telegram.WebApp.ready(); // too late

// GOOD — loading placeholder removed immediately
Telegram.WebApp.ready();
Telegram.WebApp.expand();
const data = await fetch("/api/data");
```

### 2. Calling SDK methods before the script loads

```html
<!-- BAD — script may not have loaded yet -->
<script>
  Telegram.WebApp.ready(); // ReferenceError
</script>
<script src="https://telegram.org/js/telegram-web-app.js"></script>

<!-- GOOD — SDK script first -->
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<script>
  Telegram.WebApp.ready();
</script>
```

Or use `defer`:
```html
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<script src="app.js" defer></script>
```

### 3. Forgetting `expand()`

Default behavior is a small half-screen panel. Almost every app wants full height.

### 4. Using `disableVerticalSwipes()` without version check

```javascript
// BAD — method doesn't exist on older clients
tg.disableVerticalSwipes(); // TypeError on Bot API < 7.7

// GOOD
if (tg.isVersionAtLeast("7.7")) {
  tg.disableVerticalSwipes();
}
```

---

## MainButton Pitfalls

### onClick ADDS handlers (doesn't replace)

```javascript
// BAD — handler accumulates on each render
function render() {
  tg.MainButton.onClick(handleSubmit); // 1st render: 1 handler
  // 2nd render: 2 handlers, 3rd: 3 handlers, etc.
}

// GOOD — remove before adding
function render() {
  tg.MainButton.offClick(handleSubmit);
  tg.MainButton.onClick(handleSubmit);
}

// BETTER — set up once, not in render loop
tg.MainButton.onClick(handleSubmit);
tg.MainButton.show();
```

### Anonymous functions can't be removed

```javascript
// BAD — can never offClick this
tg.MainButton.onClick(() => submit());

// GOOD — named function
function onSubmit() { submit(); }
tg.MainButton.onClick(onSubmit);
// Later: tg.MainButton.offClick(onSubmit);
```

### showProgress disables the button

```javascript
tg.MainButton.showProgress();     // button is now disabled + spinning
tg.MainButton.showProgress(true); // button stays active (user can click again)
```

Use `showProgress(false)` (default) to prevent double-clicks during submission.

---

## sendData Limitations

1. **4096 bytes max** — larger payloads are silently truncated or rejected
2. **Closes the app** — after `sendData()`, the Mini App is immediately closed
3. **Only once** — calling `sendData()` a second time has no effect
4. **Keyboard Mini Apps only** — doesn't work for inline Mini Apps (opened via InlineKeyboardButton). For inline, use your own API endpoint + `answerWebAppQuery` server-side
5. **Bot receives `message.web_app_data`** — it's a special message type, not a regular text message

```javascript
// For inline Mini Apps, use API calls instead:
await fetch("/api/save", {
  method: "POST",
  headers: {
    "Authorization": `tma ${tg.initData}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify(data),
});
tg.close(); // close manually after API call
```

---
