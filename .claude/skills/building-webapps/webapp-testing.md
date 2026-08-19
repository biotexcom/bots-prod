# Testing & Debugging Telegram Mini Apps

## Contents

- [DevTools quick reference](#devtools-quick-reference)
- [Eruda — in-app console without USB](#eruda-in-app-console-without-usb)
- [Production error logging](#production-error-logging)
- [Testing initData validation](#testing-initdata-validation)
- [Dev vs production URL handling](#dev-vs-production-url-handling)
- [Platform-specific testing priorities](#platform-specific-testing-priorities)
- [Quick manual test flow](#quick-manual-test-flow)
- [Detailed references](#detailed-references)

No test framework, no Selenium, no Playwright — Telegram Mini Apps run inside a WebView that can't be automated. Testing is manual + DevTools + production error logging. This skill covers the Telegram-specific parts that are different from normal web debugging.

For DevTools connection setup per platform -> `webapp-testing-devtools-setup.md`
For the complete manual testing checklist -> `webapp-testing-checklist.md`

## DevTools quick reference

| Platform | Setup | Tool |
|----------|-------|------|
| **Android** | TG Settings > long-press version 2x > "Enable WebView Debug" + USB | `chrome://inspect` |
| **iOS** | iOS Settings > Safari > Web Inspector ON + USB cable | Safari > Develop > device |
| **Desktop** | TG Settings > Advanced > "Enable webview inspecting" (beta) | Right-click > Inspect |
| **Any (no USB)** | Add Eruda to HTML | In-app floating console |

**The #1 debugging mistake:** Testing only on Desktop. Desktop Telegram uses Chromium — everything works. iOS WKWebView and Android WebView have different behaviors for keyboard, scroll, safe areas, and storage. Always test on a real phone.

## Eruda — in-app console without USB

When you can't connect DevTools (user's phone, QA tester, production):

```html
<!-- Add to index.html, controlled by URL param or debug mode -->
<script src="https://cdn.jsdelivr.net/npm/eruda"></script>
<script>
  // Only init in debug mode — don't ship to production
  if (location.search.includes("debug=1") || localStorage.getItem("debug")) {
    eruda.init();
  }
</script>
```

Eruda adds a floating button that opens a console, network inspector, element viewer, and storage viewer — all inside the WebView. Works on iOS and Android.

**Activate in production (emergency):** Store a secret URL param in your app: `https://yourapp.com/edit?debug=1`. Share it with the user who reports a bug. They open the Mini App with that URL, Eruda appears, they screenshot the console.

## Production error logging

Catch unhandled errors and send them to your backend — the only way to see what fails on users' phones:

```javascript
// src/utils/error-logger.js
const tg = window.Telegram.WebApp;

function sendError(error, context = "") {
  const payload = {
    message: error.message || String(error),
    stack: error.stack || "",
    context,
    platform: tg.platform,
    version: tg.version,
    url: location.href,
    timestamp: new Date().toISOString(),
  };

  // Fire-and-forget — don't let error logging cause more errors
  fetch("/api/log/error", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": `tma ${tg.initData}`,
    },
    body: JSON.stringify(payload),
  }).catch(() => {}); // swallow fetch errors
}

// Catch unhandled errors
window.addEventListener("error", (event) => {
  sendError(event.error || new Error(event.message), "window.onerror");
});

// Catch unhandled promise rejections
window.addEventListener("unhandledrejection", (event) => {
  sendError(event.reason || new Error("Unhandled rejection"), "unhandledrejection");
});

export { sendError };
```

**Include `tg.platform` and `tg.version`** in every error — this tells you which platform/version the bug is on. Most bugs are iOS-only or Android-only.

## Testing initData validation

### BotFather test environment

Telegram provides a test environment for bot development. Test bots have separate initData signatures:

1. Create a test bot via `@BotFather` in the test environment (test.telegram.org)
2. The test bot has a different bot token — use it for test environment validation
3. Ed25519 public key for test: `40055058a4ee38156a06562e52eece92a771bcd8346a8c4615cb7376eddf72ec`
4. Production public key: `e7bf03a2fa4602af4580703d88dda5bb59f32ed8b02a56c187fe7d34caed242d`

### Testing validation locally

For development, you need real initData to test HMAC validation. Options:

**Option A: Log initData from Telegram, replay in dev**
```javascript
// In your Mini App, temporarily log initData to console
console.log("initData:", tg.initData);
// Copy from DevTools, use in your test requests
```

**Option B: Generate test initData in Python**
```python
import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

def create_test_init_data(bot_token: str, user_id: int = 123456) -> str:
    """Generate valid initData for testing."""
    user = json.dumps({"id": user_id, "first_name": "Test", "username": "testuser"})
    params = {
        "user": user,
        "auth_date": str(int(time.time())),
    }
    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(params.items())
    )
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    hash_value = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    params["hash"] = hash_value
    return urlencode(params)
```

**Option C: Skip validation in dev mode**
```python
# In your FastAPI endpoint
if settings.debug:
    return {"id": 0, "first_name": "Dev"}  # skip HMAC check
```

## Dev vs production URL handling

```javascript
// src/config.js
const tg = window.Telegram.WebApp;
const IS_DEV = tg.platform === "unknown" || location.hostname === "localhost";

export const config = Object.freeze({
  apiUrl: IS_DEV ? "http://localhost:8000" : "",
  debug: IS_DEV,
});
```

`tg.platform === "unknown"` — when opened in a regular browser (not Telegram), the platform is "unknown". This is your signal for dev mode.

## Platform-specific testing priorities

### iOS (most bugs)
- Keyboard covering inputs (scrollIntoView with delay)
- `100vh` wrong (use `--tg-viewport-stable-height`)
- localStorage unreliable (use CloudStorage)
- `env(safe-area-inset-*)` doesn't work (use `--tg-safe-area-inset-*`)
- Swipe-to-close conflicts with scrolling

### Android (fewer bugs, more variation)
- Low-end device performance (test on a cheap phone)
- Keyboard resizes viewport (different from iOS push behavior)
- `setBottomBarColor` affects system nav bar
- Back button behavior with BackButton visible/hidden

### Desktop (fewest bugs)
- No haptic feedback (no-ops, check for errors)
- Window can be resized (responsive design needed)
- No safe area insets
- No swipe gestures

## Quick manual test flow

After any code change, test this sequence on a real phone:

1. Open Mini App — loading placeholder disappears quickly (ready() called early)
2. App fills full height (expand() working)
3. Scroll content — doesn't close the app (disableVerticalSwipes)
4. Tap input field — keyboard appears with correct type, field stays visible
5. Fill form, tap "Next" on keyboard — moves to next field
6. Tap "Done" on last field — keyboard closes
7. Tap MainButton — loading spinner, then action completes
8. Switch Telegram theme (light/dark) — Mini App adapts colors
9. Tap BackButton (if visible) — navigates back correctly
10. Close and reopen — no stale state

## Detailed references

- `webapp-testing-devtools-setup.md` — step-by-step DevTools connection for each platform, troubleshooting
- `webapp-testing-checklist.md` — comprehensive checklist: lifecycle, forms, theme, navigation, performance, error handling
