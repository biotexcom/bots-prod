# WebView data transmission, storage, navigation, haptics and debugging

## Contents

- [Data Transmission](#data-transmission)
- [Storage](#storage)
- [Navigation Buttons](#navigation-buttons)
- [Haptic Feedback](#haptic-feedback)
- [Debugging](#debugging)
- [Version Checking](#version-checking)

## Data Transmission

### sendData — ONLY from keyboard buttons

`sendData(data)` sends data to the bot and closes the Mini App. But it ONLY works when
the Mini App is launched from a **keyboard button** (`KeyboardButton` with `web_app`).

It does NOT work when launched from:
- Inline button (`InlineKeyboardButton` with `web_app`)
- Menu button
- Direct link

```javascript
// For keyboard button launches only
tg.sendData(JSON.stringify({ action: "save", contactId: 123 }));
// Max 4096 bytes. One-time. Closes app immediately.
```

**For inline button launches (Phase 74):** Use your own API endpoint:

```javascript
// POST to your backend with initData for authentication
const response = await fetch("/api/contact/123", {
  method: "PUT",
  headers: {
    "Content-Type": "application/json",
    "Authorization": `tma ${tg.initData}`, // HMAC-validated on server
  },
  body: JSON.stringify(formData),
});
```

### Passing parameters via URL

Telegram strips query parameters from Mini App URLs. Use `startapp` parameter instead:

```python
# Bot-side (Python): encode multiple params with delimiter
url = f"https://domain/webapp/edit?contact_id={contact_id}"
button = InlineKeyboardButton(
    text="Edit",
    web_app=WebAppInfo(url=url),
)
```

If you need to pass params through `startapp` (bot link launches):
```javascript
// Parse startapp param (delimiter-separated)
const startParam = tg.initDataUnsafe?.start_param ?? "";
const [contactId, action] = startParam.split("__");
```

## Storage

| Method | Persistent? | Limit | Use Case |
|--------|-------------|-------|----------|
| `sessionStorage` | No (session only) | 5MB | Form drafts, temp state |
| `localStorage` | Unreliable in TG | 5MB | Don't rely on it |
| `CloudStorage` | Yes (Bot API 6.9+) | 1KB/key, 1024 keys | User preferences |
| Server API | Yes | Unlimited | All important data |

```javascript
// CloudStorage — async, callback-based
tg.CloudStorage.setItem("theme", "dark", (err) => {
  if (err) console.error("CloudStorage write failed:", err);
});

tg.CloudStorage.getItem("theme", (err, value) => {
  if (!err && value) applyTheme(value);
});
```

## Navigation Buttons

### BackButton

```javascript
tg.BackButton.show();
tg.BackButton.onClick(() => {
  if (hasUnsavedChanges()) {
    tg.showConfirm("Discard changes?", (confirmed) => {
      if (confirmed) tg.close();
    });
  } else {
    tg.close();
  }
});

// Cleanup
tg.BackButton.offClick(handler);
tg.BackButton.hide();
```

### MainButton (primary action)

```javascript
tg.MainButton.setText("Save");
tg.MainButton.show();

tg.MainButton.onClick(async () => {
  tg.MainButton.showProgress(false); // false = don't disable click
  try {
    await saveData();
    tg.close();
  } catch (err) {
    tg.showAlert("Failed to save");
  } finally {
    tg.MainButton.hideProgress();
  }
});

// Disable when form is invalid
tg.MainButton.disable(); // grays out
tg.MainButton.enable();
```

## Haptic Feedback

Cross-platform haptics (works on iOS and Android, no-op on desktop):

```javascript
// Impact — for button presses
tg.HapticFeedback.impactOccurred("light");   // subtle
tg.HapticFeedback.impactOccurred("medium");  // button tap
tg.HapticFeedback.impactOccurred("heavy");   // significant action

// Notification — for results
tg.HapticFeedback.notificationOccurred("success"); // green checkmark feel
tg.HapticFeedback.notificationOccurred("warning"); // caution
tg.HapticFeedback.notificationOccurred("error");   // red X feel

// Selection — for selection changes
tg.HapticFeedback.selectionChanged(); // tiny tick, like scrolling a picker
```

## Debugging

| Platform | Setup | Tool |
|----------|-------|------|
| Android | TG debug settings → "WebView Debug" + USB | `chrome://inspect` |
| iOS | iOS Settings → Safari → Web Inspector + USB | Safari Develop menu |
| Desktop | Settings → Advanced → "Enable webview inspecting" | Right-click → Inspect |
| macOS | Click Settings 5x → Debug Menu → "Debug Mini Apps" | Safari Develop |
| Any | Add `<script src="https://cdn.jsdelivr.net/npm/eruda"></script>` | Eruda console |

**Eruda quick setup (remove before production):**
```html
<script src="https://cdn.jsdelivr.net/npm/eruda"></script>
<script>
  // Only in dev — check URL param or Telegram user ID
  if (location.search.includes("debug=1")) {
    eruda.init();
  }
</script>
```

## Version Checking

Some SDK methods require specific Bot API versions. Check before calling:

```javascript
function versionAtLeast(required) {
  const current = tg.version.split(".").map(Number);
  const target = required.split(".").map(Number);
  for (let i = 0; i < target.length; i++) {
    if ((current[i] ?? 0) > target[i]) return true;
    if ((current[i] ?? 0) < target[i]) return false;
  }
  return true;
}

// Usage
if (versionAtLeast("7.7")) {
  tg.disableVerticalSwipes();
}
if (versionAtLeast("6.9")) {
  tg.CloudStorage.setItem("key", "value");
}
```

**Version requirements for key features:**
- baseline (no gate) — `MainButton.setParams()`. The METHOD carries no version
  badge in the Mini Apps reference; individual `params` FIELDS do (e.g.
  `icon_custom_emoji_id` is Bot API 9.5+), so gate the field, never the call.
- `6.1` — `BackButton`
- `6.2` — `showPopup()`, `showAlert()`, `showConfirm()`
- `6.4` — `showScanQrPopup()`
- `6.9` — `CloudStorage`
- `7.0` — `SettingsButton`
- `7.7` — `disableVerticalSwipes()`
- `7.10` — `SecondaryButton`, `BottomBar` (`bottomBarColor`, `setBottomBarColor`)
- `8.0` — `requestFullscreen()`, `exitFullscreen()`

Every gate above verified 2026-08-04 against
<https://core.telegram.org/bots/api-changelog>, except the baseline entry, which
was settled at <https://core.telegram.org/bots/webapps> (a method with no version
badge there is baseline). Gating a method too HIGH silently disables a feature
clients already have; gating it too LOW calls a method that does not exist yet
and throws.
