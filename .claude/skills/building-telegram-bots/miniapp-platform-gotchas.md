# Platform Gotchas & Version History

## Contents

- [iOS WebView Gotchas](#ios-webview-gotchas)
- [Android WebView Gotchas](#android-webview-gotchas)
- [Desktop Gotchas](#desktop-gotchas)

---

## iOS WebView Gotchas

### localStorage is unreliable

iOS WKWebView may clear localStorage between sessions, on low storage, or when the user hasn't opened the app recently. Data you stored yesterday may be gone today.

**Fix:** Use `CloudStorage` for all persistent data. Use `DeviceStorage` (9.0+) for larger local data.

### Keyboard pushes entire viewport up

When the on-screen keyboard opens, iOS pushes the entire WebView content up rather than resizing the viewport. Elements at the bottom of the screen get pushed off-screen.

**Fix:**
```css
/* Keep input fields in view */
input:focus {
  /* iOS auto-scrolls to focused element, but may overshoot */
}

/* Prevent the viewport from jumping */
body {
  overflow: hidden;
  position: fixed;
  width: 100%;
}
```

Or use `viewportChanged` event to detect keyboard and adjust:
```javascript
tg.onEvent("viewportChanged", ({ isStateStable }) => {
  if (isStateStable) {
    // viewportStableHeight decreased = keyboard opened
    document.body.style.height = `${tg.viewportStableHeight}px`;
  }
});
```

### Scroll bounce (rubber-banding)

iOS has elastic scroll bounce on the body element. This interferes with pull-to-refresh and makes the app feel non-native.

**Fix:**
```css
html, body {
  overscroll-behavior: none;
  -webkit-overflow-scrolling: touch; /* smooth momentum scrolling */
}
```

### `position: fixed` breaks during keyboard animation

During keyboard open/close animation, `position: fixed` elements may jump or disappear.

**Fix:** Use `position: absolute` with a fixed-height container, or use the MainButton (which handles its own positioning).

### `env(safe-area-inset-*)` does NOT work in Telegram WebView

Standard CSS environment variables for safe areas don't work in Telegram's WebView on iOS. Telegram provides its own CSS variables instead (from Bot API 8.0+).

**Fix:**
```css
/* BAD — doesn't work */
padding-top: env(safe-area-inset-top);

/* GOOD — Telegram's own variables */
padding-top: var(--tg-safe-area-inset-top, 0px);
padding-bottom: var(--tg-safe-area-inset-bottom, 0px);
```

For content safe area (below Telegram's header):
```css
padding-top: var(--tg-content-safe-area-inset-top, 0px);
```

### `100vh` is wrong on iOS

`100vh` includes the address bar height on iOS Safari, and in Telegram WebView it includes the Telegram header. Your content overflows.

**Fix:**
```css
/* Use Telegram's calculated height */
.container {
  height: var(--tg-viewport-stable-height);
}
```

### Touch event 300ms delay

Older iOS WebViews may have a 300ms delay on click events (waiting for double-tap-to-zoom).

**Fix:**
```css
/* Disable the delay */
* { touch-action: manipulation; }
```

---

## Android WebView Gotchas

### Hardware back button

Android's system back button fires `backButtonClicked` event if `BackButton.isVisible`. If BackButton is hidden, the system back button closes the Mini App.

**Fix:** Show `BackButton` on any screen where back navigation makes sense. Handle `backButtonClicked` to navigate within your app.

### Keyboard resizes viewport

Unlike iOS (which pushes content), Android resizes the WebView viewport when the keyboard opens. This triggers `viewportChanged` events.

**Fix:** Listen to `viewportChanged` and adjust layout:
```javascript
tg.onEvent("viewportChanged", ({ isStateStable }) => {
  if (isStateStable) {
    adjustLayout(tg.viewportStableHeight);
  }
});
```

### Chrome version lag

Android WebView uses the system Chrome, which may be 1-2 versions behind the latest stable Chrome. Features that work in Chrome DevTools may not work on Android.

**Safe baseline:** ES2022 syntax, ES2020 APIs. Check `references/compatibility-table.md` in `vanilla-js-modern` skill.

### `setBottomBarColor` affects system navigation bar

On Android, `setBottomBarColor()` also changes the system navigation bar color (the bar with back/home/recent buttons). This is usually what you want, but be aware it affects UI outside your app.

---

## Desktop Gotchas

### No haptic feedback

`HapticFeedback` methods are no-ops on desktop — they don't throw, they just do nothing.

### Window can be resized

Desktop Mini Apps can be resized by the user. The `viewportChanged` event fires on resize. Design responsively.

### No safe area insets

Desktop has no notch or system navigation bar. `safeAreaInset` and `contentSafeAreaInset` are all zeros except `contentSafeAreaInset.top` (Telegram header height).

---
