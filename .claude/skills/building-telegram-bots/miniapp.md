# Telegram WebApp JavaScript SDK

## Contents

- [Lifecycle (CRITICAL — get this wrong and the app silently breaks)](#lifecycle-critical-get-this-wrong-and-the-app-silently-breaks)
- [MainButton — the primary action button](#mainbutton-the-primary-action-button)
- [BackButton — navigation back](#backbutton-navigation-back)
- [sendData — one-shot data transfer to bot (Keyboard Mini Apps only)](#senddata-one-shot-data-transfer-to-bot-keyboard-mini-apps-only)
- [CloudStorage — persistent key-value storage](#cloudstorage-persistent-key-value-storage)
- [HapticFeedback — native feel](#hapticfeedback-native-feel)
- [Popups — native dialogs (never use alert/confirm/prompt)](#popups-native-dialogs-never-use-alertconfirmprompt)

Platform: Android Chrome WebView 119+, iOS WKWebView (Safari 16+), Desktop Chromium 120+.

The SDK is injected by Telegram via `<script src="https://telegram.org/js/telegram-web-app.js"></script>`. The global `Telegram.WebApp` object provides all APIs. This skill covers the SDK specifics — for vanilla JS patterns use `vanilla-js-modern`, for CSS use `webapp-styles`.

For complete API reference (all methods, properties, events) -> `miniapp-api-reference.md`
For server-side initData validation (Python HMAC) -> `miniapp-auth-validation.md`
For platform gotchas and version history -> `miniapp-platform-gotchas.md`

## Lifecycle (CRITICAL — get this wrong and the app silently breaks)

Every Mini App must follow this exact boot sequence:

```javascript
// 1. Access the SDK object
const tg = window.Telegram.WebApp;

// 2. Signal ready IMMEDIATELY — before any async work
// Telegram shows a loading placeholder until ready() is called.
// If you fetch data first, users see a blank screen for seconds.
tg.ready();

// 3. Expand to full height (unless you specifically want half-screen)
tg.expand();

// 4. Disable swipe-to-close if your app has its own scroll/swipe
// Without this, vertical scrolling triggers the "close" gesture on iOS
if (tg.isVersionAtLeast("7.7")) {
  tg.disableVerticalSwipes();
}

// 5. NOW do your async initialization
loadData().then(render);
```

**Why this order matters:**
- `ready()` before anything else — removes the loading placeholder. Delayed `ready()` = users think the app is broken
- `expand()` right after — the default half-screen mode is almost never what you want
- `disableVerticalSwipes()` before content renders — prevents the "pulling down closes the app" gesture from conflicting with your scrollable content
- Version check before calling version-gated methods — calling `disableVerticalSwipes()` on Bot API <7.7 is a no-op but sloppy

**Common mistakes:**
- Calling `ready()` inside a `DOMContentLoaded` listener — adds unnecessary delay
- Calling `ready()` after `fetch()` completes — users see blank screen during network request
- Forgetting `expand()` — app renders in a tiny strip at the bottom of the screen
- Not checking `isVersionAtLeast()` for newer features — method doesn't exist on old clients

## MainButton — the primary action button

The MainButton sits at the bottom of the screen, styled to match Telegram's native look. It's a `BottomButton` object (same type as SecondaryButton).

```javascript
const tg = window.Telegram.WebApp;

// Configure and show
tg.MainButton.setParams({
  text: "Save Changes",
  color: tg.themeParams.button_color,
  text_color: tg.themeParams.button_text_color,
  is_active: true,
  is_visible: true,
});

// Click handler — ALWAYS use a named function (not anonymous)
// so you can remove it later with offClick
function onMainButtonClick() {
  tg.MainButton.showProgress(false); // false = disable button during progress
  submitForm()
    .then(() => tg.close())
    .catch((err) => {
      tg.MainButton.hideProgress();
      tg.showAlert(err.message);
    });
}
tg.MainButton.onClick(onMainButtonClick);

// Cleanup when done (prevents double-fire on re-render)
// tg.MainButton.offClick(onMainButtonClick);
```

**Key gotchas:**
- `onClick` does NOT replace previous handlers — it ADDS. If you call `onClick(fn)` twice, `fn` fires twice per click. Always `offClick(old)` before `onClick(new)`
- `showProgress(false)` disables the button AND shows spinner. `showProgress(true)` keeps it active (rare — user could click again during loading)
- `show()` / `hide()` and `setParams({is_visible: true/false})` are equivalent. Use `setParams` when setting multiple properties at once
- Methods return the button itself (chainable): `tg.MainButton.setText("Go").show()`

## BackButton — navigation back

```javascript
function showEditScreen() {
  tg.BackButton.show();
  tg.BackButton.onClick(onBack);
  renderEditForm();
}

function onBack() {
  tg.BackButton.offClick(onBack);
  tg.BackButton.hide();
  renderMainScreen();
}
```

Always `offClick` + `hide` when leaving the screen that showed the BackButton.

## sendData — one-shot data transfer to bot (Keyboard Mini Apps only)

```javascript
// Sends data to the bot as a web_app_data service message
// CLOSES the Mini App immediately after sending
// Max 4096 bytes
// ONLY works for Mini Apps opened via KeyboardButton (not inline)
tg.sendData(JSON.stringify({ contact_id: 123, name: "Updated" }));
```

**sendData vs closing with no data:**
- `sendData(data)` — bot receives `message.web_app_data.data` in a Message update
- `tg.close()` — bot receives nothing
- For inline Mini Apps (opened via `WebAppInfo` in InlineKeyboardButton), use `answerWebAppQuery` server-side instead

## CloudStorage — persistent key-value storage

localStorage doesn't work reliably in Telegram WebView (especially iOS). Use CloudStorage instead — it's server-side, persists across devices, and has a callback-based API.

```javascript
// Store
tg.CloudStorage.setItem("draft", JSON.stringify(formData), (err, ok) => {
  if (err) console.error("CloudStorage write failed:", err);
});

// Retrieve single
tg.CloudStorage.getItem("draft", (err, value) => {
  if (err) return;
  const data = value ? JSON.parse(value) : null;
});

// Retrieve multiple
tg.CloudStorage.getItems(["draft", "settings"], (err, values) => {
  // values = { draft: "...", settings: "..." }
});

// List all keys
tg.CloudStorage.getKeys((err, keys) => {
  // keys = ["draft", "settings", ...]
});

// Delete
tg.CloudStorage.removeItem("draft");
tg.CloudStorage.removeItems(["old1", "old2"]);
```

**Limits:**
- Max 1024 keys per bot per user
- Key: 1-128 chars, `[A-Za-z0-9_-]` only
- Value: 0-4096 chars per key
- All methods are async (callback-based, no Promises)

**Bot API 9.0+ adds DeviceStorage** (5MB, device-local) and **SecureStorage** (10 items, uses Keychain/Keystore). Use CloudStorage for cross-device data, DeviceStorage for large local data, SecureStorage for sensitive tokens.

## HapticFeedback — native feel

```javascript
// Physical impact (button press, drag snap)
tg.HapticFeedback.impactOccurred("medium");
// Styles: "light" | "medium" | "heavy" | "rigid" | "soft"

// Outcome notification (form submit result)
tg.HapticFeedback.notificationOccurred("success");
// Types: "error" | "success" | "warning"

// Selection change (picker scroll, toggle)
tg.HapticFeedback.selectionChanged();
```

Use `impactOccurred("light")` for button taps, `"medium"` for toggles, `"heavy"` for destructive actions. `selectionChanged()` for continuous feedback (like scrolling a picker). All methods return the HapticFeedback object (chainable).

## Popups — native dialogs (never use alert/confirm/prompt)

```javascript
// Alert (single "Close" button)
tg.showAlert("Contact saved successfully");

// Confirm (OK / Cancel)
tg.showConfirm("Delete this contact?", (confirmed) => {
  if (confirmed) deleteContact();
});

// Custom popup (up to 3 buttons)
tg.showPopup({
  title: "Unsaved Changes",      // 0-64 chars, optional
  message: "Save before closing?", // 1-256 chars, required
  buttons: [
    { id: "save", type: "default", text: "Save" },
    { id: "discard", type: "destructive", text: "Discard" },
    { id: "cancel", type: "cancel" },
  ],
}, (buttonId) => {
  if (buttonId === "save") saveAndClose();
  else if (buttonId === "discard") tg.close();
});
```

**Button types:** `"default"` (needs text), `"ok"`, `"close"`, `"cancel"`, `"destructive"` (needs text). Max 3 buttons.

**Never use browser `alert()` / `confirm()` / `prompt()`** — they block all WebView events and the extension can't receive further commands.
