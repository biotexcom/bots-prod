# Mini App storage, event-handler leaks and debugging setup

## Contents

- [CloudStorage vs localStorage](#cloudstorage-vs-localstorage)
- [Event Handler Leaks](#event-handler-leaks)
- [initData Validation Mistakes](#initdata-validation-mistakes)
- [URL and Infrastructure Gotchas](#url-and-infrastructure-gotchas)
- [Debugging Setup](#debugging-setup)

## CloudStorage vs localStorage

| Feature | localStorage | CloudStorage |
|---------|-------------|-------------|
| Persistence | Unreliable on iOS | Server-side, reliable |
| Cross-device | No | Yes (same bot, same user) |
| Max size | 5-10MB | 1024 keys x 4096 chars |
| API | Sync | Async (callbacks) |
| Availability | May be blocked | Always available (6.9+) |

**Rule:** Never use `localStorage` in Telegram Mini Apps. Use `CloudStorage` (6.9+) or `DeviceStorage` (9.0+).

If you must support Bot API < 6.9, wrap localStorage with a try-catch:
```javascript
function safeGetItem(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
```

---

## Event Handler Leaks

Every `onEvent` call adds a listener. Without cleanup, listeners accumulate.

```javascript
// BAD — adds a new listener on every screen transition
function showScreen() {
  tg.onEvent("viewportChanged", adjustLayout);
}

// GOOD — track and clean up
let viewportHandler = null;

function showScreen() {
  viewportHandler = adjustLayout;
  tg.onEvent("viewportChanged", viewportHandler);
}

function hideScreen() {
  if (viewportHandler) {
    tg.offEvent("viewportChanged", viewportHandler);
    viewportHandler = null;
  }
}
```

---

## initData Validation Mistakes

1. **Wrong HMAC key/message order** — `HMAC(key="WebAppData", msg=bot_token)`, NOT the reverse
2. **Including `hash` in data-check-string** — must be excluded before sorting
3. **String comparison** — use constant-time comparison (`hmac.compare_digest` in Python) to prevent timing attacks
4. **Not checking `auth_date`** — allows replay attacks with old initData
5. **URL-encoded values in data-check-string** — use decoded values, not `%20` etc.
6. **Sorting by value instead of key** — must sort alphabetically by key name
7. **Wrong newline character** — use `\n` (0x0A), not `\r\n`

---

## URL and Infrastructure Gotchas

### Custom query parameters stripped

Telegram strips all custom query parameters from Mini App URLs. Only `startapp` survives. Max 512 characters, `[A-Za-z0-9_-]` only.

**Workaround:** Pack multiple params with a delimiter:
```javascript
// Bot side: WebAppInfo(url=f"...?startapp={contact_id}__{action}")
// JS side:
const [contactId, action] = tg.initDataUnsafe.start_param?.split("__") ?? [];
```

### HTTPS required

Mini Apps must be served over HTTPS. HTTP fails silently. Self-signed certificates work on Desktop but NOT on iOS/Android (stricter OS enforcement). Use ngrok for mobile development.

### SPA routing

Hash-based routing (`#/path`) works. History API `pushState`/`replaceState` works but BackButton must be manually wired up. The native OS back button fires `backButtonClicked` if BackButton is visible, otherwise closes the WebView.

### URL-encoded JSON in initData

The `user` field in initData is URL-encoded JSON that may contain escaped forward slashes (`https:\/\/`). When computing the data-check-string, use the ORIGINAL URL-decoded string, NOT a re-serialized version. `parse_qs` returns decoded values — use them directly.

---

## Debugging Setup

| Platform | Setup | Tool |
|---|---|---|
| Android | TG Settings > long-press version x2 > "WebView Debug" + USB | `chrome://inspect` |
| iOS | iOS Settings > Safari > Web Inspector + USB cable | Safari Develop menu |
| Desktop | Settings > Advanced > "Enable webview inspecting" | Right-click > Inspect |
| Any (fallback) | Add Eruda script to HTML | In-app console |

Eruda quick setup:
```html
<script src="https://cdn.jsdelivr.net/npm/eruda"></script>
<script>if (location.search.includes("debug=1")) eruda.init();</script>
```

---
