# DevTools Setup Per Platform

## Contents

- [Android — Chrome DevTools via USB](#android-chrome-devtools-via-usb)
- [iOS — Safari Web Inspector via USB](#ios-safari-web-inspector-via-usb)
- [Desktop Telegram — Built-in Inspector](#desktop-telegram-built-in-inspector)
- [Eruda — No USB Required](#eruda-no-usb-required)
- [vconsole — Alternative to Eruda](#vconsole-alternative-to-eruda)

## Android — Chrome DevTools via USB

### One-time setup in Telegram
1. Open Telegram Settings
2. Long-press the version number at the bottom **twice**
3. A "Debug" menu appears — tap "Enable WebView Debug"
4. This persists across app restarts

### Connecting DevTools
1. Connect phone to computer via USB
2. Enable USB debugging on the phone (Settings > Developer options > USB debugging)
3. Open Chrome on computer: `chrome://inspect/#devices`
4. Open the Mini App in Telegram on the phone
5. The WebView appears in the device list under "WebView in com.telegram.messenger"
6. Click "inspect" — Chrome DevTools opens for the Mini App

### Troubleshooting
- **Device not showing:** Try `adb devices` in terminal. If empty, reinstall ADB drivers or try a different USB cable
- **WebView not listed:** Make sure "Enable WebView Debug" is on in Telegram (it can get disabled on update)
- **"Inspecting detached view":** The Mini App was closed. Reopen it in Telegram
- **Multiple WebViews:** If Telegram shows multiple WebViews, the Mini App is usually the last one. Check the URL to identify it

---

## iOS — Safari Web Inspector via USB

### One-time setup on iPhone
1. Go to iOS **Settings > Safari > Advanced** (at the bottom)
2. Enable **Web Inspector**
3. In Telegram: tap Settings icon 5 times (or 10 times on some versions) to enable debug mode

### One-time setup on Mac
1. Open Safari > Settings > Advanced
2. Check "Show features for web developers" (or "Show Develop menu in menu bar" in older Safari)

### Connecting Inspector
1. Connect iPhone to Mac via USB (Lightning or USB-C)
2. Trust the computer on the phone if prompted
3. Open the Mini App in Telegram on the phone
4. In Safari on Mac: Develop menu > [your iPhone name] > [Mini App page]
5. Safari Web Inspector opens

### Troubleshooting
- **Device not in Develop menu:** Make sure Web Inspector is ON in iOS Settings > Safari > Advanced. Also try unlocking the phone
- **"No Inspectable Applications":** Telegram's WebView may not appear immediately. Wait 5 seconds after opening the Mini App, then check again
- **Can't inspect on Windows:** Safari Web Inspector only works from a Mac. Use Eruda as alternative on Windows
- **iOS 16.4+ required:** Older iOS versions don't expose WKWebView to Safari Inspector in all cases

---

## Desktop Telegram — Built-in Inspector

### Telegram Desktop (tdesktop)
1. Open Settings > Advanced
2. Enable "Experimental settings" or "Enable webview inspecting" (varies by version)
3. Open a Mini App
4. Right-click inside the Mini App > "Inspect Element"
5. Chromium DevTools opens (Telegram Desktop uses Chromium WebView)

### Telegram macOS
1. Click the Settings icon 5 times rapidly to enable Debug Menu
2. Open Debug Menu > Miscellaneous > "Enable WebView Inspection"
3. Right-click in Mini App > "Inspect Element"
4. Safari-like DevTools opens (macOS Telegram uses WKWebView)

### Web Telegram (web.telegram.org)
- The Mini App runs in an iframe
- Open browser DevTools (F12 or Cmd+Option+I)
- Select the iframe context in the Console dropdown
- Full DevTools access — easiest platform for debugging

---

## Eruda — No USB Required

For situations where USB debugging isn't possible (testing on someone else's phone, QA team, production issues).

### Setup
```html
<script src="https://cdn.jsdelivr.net/npm/eruda"></script>
<script>
  if (location.search.includes("debug=1")) {
    eruda.init();
  }
</script>
```

### Features
- **Console:** See logs, errors, warnings
- **Elements:** Inspect DOM tree, see computed styles
- **Network:** See fetch/XHR requests (basic — no waterfall)
- **Resources:** View localStorage, sessionStorage, cookies
- **Info:** User agent, screen size, features

### Activating on demand
Add a hidden gesture (e.g., tap the header 5 times) to activate Eruda without URL params:

```javascript
let debugTaps = 0;
let debugTimer = null;
header.addEventListener("click", () => {
  debugTaps++;
  clearTimeout(debugTimer);
  debugTimer = setTimeout(() => { debugTaps = 0; }, 1000);
  if (debugTaps >= 5) {
    const script = document.createElement("script");
    script.src = "https://cdn.jsdelivr.net/npm/eruda";
    script.onload = () => eruda.init();
    document.head.appendChild(script);
    debugTaps = 0;
  }
});
```

### When NOT to use Eruda
- Don't ship Eruda to production by default (adds ~100KB)
- Don't include it in the main bundle — load dynamically only when needed
- Don't use it as a replacement for proper error logging (users don't check Eruda)

---

## vconsole — Alternative to Eruda

```html
<script src="https://unpkg.com/vconsole/dist/vconsole.min.js"></script>
<script>
  if (location.search.includes("debug=1")) {
    new window.VConsole();
  }
</script>
```

Smaller than Eruda (~40KB vs ~100KB), similar features. Choose based on preference — both work in Telegram WebView.
