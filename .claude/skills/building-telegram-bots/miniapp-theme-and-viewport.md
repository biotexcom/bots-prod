# Mini App theme, viewport, fullscreen and event cleanup

## Contents

- [Theme integration](#theme-integration)
- [Version checking — feature detection](#version-checking-feature-detection)
- [Event handling — cleanup pattern](#event-handling-cleanup-pattern)
- [Viewport height — never use 100vh](#viewport-height-never-use-100vh)
- [Fullscreen mode (Bot API 8.0+)](#fullscreen-mode-bot-api-80)
- [QR Scanner (Bot API 6.4+)](#qr-scanner-bot-api-64)
- [Opening links](#opening-links)
- [Detailed references](#detailed-references)

## Theme integration

```javascript
// Read current theme
const isDark = tg.colorScheme === "dark";
const colors = tg.themeParams;
// colors.bg_color, colors.text_color, colors.button_color, etc.

// React to theme changes (user switches dark/light mode in Telegram)
tg.onEvent("themeChanged", () => {
  // tg.colorScheme and tg.themeParams are already updated
  document.body.className = tg.colorScheme;
  updateColors(tg.themeParams);
});
```

Theme colors are also available as CSS variables (`--tg-theme-bg-color`, etc.) — see `webapp-styles` skill. The CSS approach is usually simpler unless you need JS-side color logic.

## Version checking — feature detection

```javascript
// ALWAYS check before using version-gated features
if (tg.isVersionAtLeast("7.7")) {
  tg.disableVerticalSwipes();
}

if (tg.isVersionAtLeast("8.0")) {
  tg.requestFullscreen();
}

// tg.version is a string like "6.9", "7.10", "8.0"
// isVersionAtLeast() does proper semver comparison (not string comparison)
// "7.10" > "7.9" — isVersionAtLeast handles this correctly
```

## Event handling — cleanup pattern

```javascript
// ALWAYS use named functions for event handlers
// Anonymous functions can't be removed with offEvent

// BAD — memory leak, can't remove
tg.onEvent("viewportChanged", (e) => { /* ... */ });

// GOOD — removable
function onViewportChange(event) {
  if (event.isStateStable) {
    adjustLayout(tg.viewportStableHeight);
  }
}
tg.onEvent("viewportChanged", onViewportChange);

// Cleanup when no longer needed
tg.offEvent("viewportChanged", onViewportChange);
```

## Viewport height — never use 100vh

```css
/* BAD — 100vh includes hidden browser chrome on mobile */
.container { height: 100vh; }

/* GOOD — Telegram provides the actual visible height */
.container { height: var(--tg-viewport-stable-height); }
```

In JavaScript:
```javascript
// viewportHeight — changes during drag gestures (jumpy)
// viewportStableHeight — only updates when gesture completes (use this for layout)
tg.onEvent("viewportChanged", ({ isStateStable }) => {
  if (isStateStable) {
    document.documentElement.style.setProperty(
      "--app-height", `${tg.viewportStableHeight}px`
    );
  }
});
```

## Fullscreen mode (Bot API 8.0+)

```javascript
if (tg.isVersionAtLeast("8.0")) {
  tg.requestFullscreen();

  tg.onEvent("fullscreenChanged", () => {
    if (tg.isFullscreen) {
      // Apply safe area padding — status bar and notch are now overlapping your content
      const si = tg.safeAreaInset;       // device: notch, status bar
      const ci = tg.contentSafeAreaInset; // Telegram UI: header
      document.body.style.paddingTop = `${si.top + ci.top}px`;
    } else {
      document.body.style.paddingTop = "";
    }
  });

  tg.onEvent("fullscreenFailed", ({ error }) => {
    // error: "UNSUPPORTED" | "ALREADY_FULLSCREEN"
    console.warn("Fullscreen failed:", error);
  });
}
```

## QR Scanner (Bot API 6.4+)

```javascript
tg.showScanQrPopup({ text: "Scan ticket QR code" }, (text) => {
  // Called for EACH scanned QR code
  // Return true to close the scanner after successful scan
  if (isValidTicket(text)) {
    processTicket(text);
    return true; // closes scanner
  }
  tg.showAlert("Invalid QR code, try again");
  // returning undefined/false keeps scanner open
});
```

## Opening links

```javascript
// External browser (app stays open)
tg.openLink("https://example.com");
tg.openLink("https://example.com", { try_instant_view: true }); // 6.4+

// Inside Telegram (navigates in-app)
tg.openTelegramLink("https://t.me/username");
// WARNING: Before Bot API 7.0, this CLOSES the Mini App
```

## Detailed references

- `miniapp-api-reference.md` — complete method/property/event listing with types and version requirements
- `miniapp-auth-validation.md` — Python server-side initData HMAC validation, Ed25519 third-party validation
- `miniapp-platform-gotchas.md` — iOS vs Android differences, version history, common bugs and workarounds
