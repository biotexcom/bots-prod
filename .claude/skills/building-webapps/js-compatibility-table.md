# Browser Compatibility for Telegram WebView

## Contents

- [ES2025 Features](#es2025-features)
- [Safe ES2020-2023 Features (use freely)](#safe-es2020-2023-features-use-freely)
- [Browser APIs](#browser-apis)
- [Module System](#module-system)
- [CSS Features](#css-features)
- [Polyfills for Common Gaps](#polyfills-for-common-gaps)

Target platforms: Android Chrome WebView 119+, iOS WKWebView/Safari 16+, Desktop Chromium 120+.

## ES2025 Features

| Feature | Chrome | Safari | Safe? | Notes |
|---------|--------|--------|-------|-------|
| Iterator helpers (.map, .filter, .take) | 122+ | 18.4+ | NO | Safari 16-18.3 missing. Polyfill or use Array methods |
| Set methods (union, intersection, etc.) | 122+ | 17+ | CAUTION | Chrome 119 gap. Safari 17+ OK |
| Promise.withResolvers() | 119+ | 17.4+ | CAUTION | Safari 16-17.3 missing |
| Promise.try() | 128+ | 18.2+ | NO | Easy polyfill (see below) |
| Import attributes (`with { type: "json" }`) | 123+ | 17.2+ | NO | Use `fetch()` for JSON instead |
| RegExp.escape() | 136+ | 18.2+ | NO | Easy polyfill (see below) |
| RegExp pattern modifiers | 136+ | 18.2+ | NO | No polyfill — restructure regex |
| Duplicate named capture groups | 125+ | 17.5+ | NO | Structure regex differently |
| Float16Array | 135+ | 18.2+ | NO | Unlikely needed in Mini App |
| Decorators | NOT SHIPPED | NOT SHIPPED | BLOCKER | Requires transpilation |
| Temporal API | 144+ (2026) | NOT SHIPPED | BLOCKER | Use Intl.DateTimeFormat or date-fns |
| Top-level await (in modules) | 89+ | 15+ | YES | Universal |

## Safe ES2020-2023 Features (use freely)

| Feature | Chrome | Safari | Notes |
|---------|--------|--------|-------|
| `const` / `let` | 49+ | 10+ | |
| Arrow functions | 45+ | 10+ | |
| Template literals | 41+ | 9+ | |
| Destructuring | 49+ | 10+ | |
| Spread / rest | 46+ | 10+ | |
| `class` | 49+ | 10+ | |
| `async` / `await` | 55+ | 10.1+ | |
| `?.` optional chaining | 80+ | 13.1+ | |
| `??` nullish coalescing | 80+ | 13.1+ | |
| `Promise.allSettled()` | 76+ | 13+ | |
| `Promise.any()` | 85+ | 14+ | |
| `globalThis` | 71+ | 12.1+ | |
| `Array.flat()` / `flatMap()` | 69+ | 12+ | |
| `Object.fromEntries()` | 73+ | 12.1+ | |
| `for await...of` | 63+ | 11+ | |
| `#private` class fields | 74+ | 14.1+ | |
| `static` class fields | 72+ | 14.1+ | |
| Logical assignment (`??=`, `||=`, `&&=`) | 85+ | 14+ | |
| `at()` method | 92+ | 15.4+ | |
| `Object.hasOwn()` | 93+ | 15.4+ | |
| `structuredClone()` | 98+ | 15.4+ | |
| `Object.groupBy()` | 117+ | 17.4+ | CAUTION — Safari 16 gap |
| `Array.fromAsync()` | 121+ | — | NO — not in Safari |
| RegExp `v` flag | 112+ | 17+ | CAUTION — Safari 16 gap |

## Browser APIs

| Feature | Chrome | Safari | Safe? | Notes |
|---------|--------|--------|-------|-------|
| `structuredClone()` | 98+ | 15.4+ | YES | |
| `AbortController` / `AbortSignal` | 66+ | 12.1+ | YES | |
| `AbortSignal.timeout()` | 103+ | 16+ | YES | |
| `AbortSignal.any()` | 124+ | 17.4+ | CAUTION | Chrome 119-123 gap (see polyfill) |
| `IntersectionObserver` | 58+ | 12.1+ | YES | |
| `MutationObserver` | 26+ | 7+ | YES | |
| `ResizeObserver` | 64+ | 13.1+ | YES | |
| `CustomEvent` | 15+ | 6.1+ | YES | |
| `URLSearchParams` | 49+ | 10.1+ | YES | |
| `Fetch API` | 42+ | 10.1+ | YES | |
| `requestAnimationFrame` | 22+ | 6+ | YES | |
| `queueMicrotask` | 71+ | 12.1+ | YES | |
| `Web Locks API` | 69+ | 15.4+ | YES | |
| `localStorage` / `sessionStorage` | 4+ | 4+ | YES* | *Not persistent in TG WebView |
| `Proxy` | 49+ | 10+ | YES | |
| `WeakRef` / `FinalizationRegistry` | 84+ | 14.1+ | YES | |
| `navigator.vibrate` | 30+ | NEVER | NO on iOS | Use TG HapticFeedback |
| `Navigator.clipboard` | 66+ | 13.1+ | BLOCKED | Use TG readTextFromClipboard |
| `requestFullscreen` | — | — | BLOCKED | Use TG requestFullscreen() |
| `Notification API` | — | — | BLOCKED | Not available in WebView |

## Module System

| Feature | Chrome | Safari | Safe? |
|---------|--------|--------|-------|
| `<script type="module">` | 61+ | 11+ | YES |
| Dynamic `import()` | 63+ | 11.1+ | YES |
| `import.meta` | 64+ | 12+ | YES |
| Import maps | 89+ | 16.4+ | YES |

## CSS Features

| Feature | Chrome | Safari | Safe? | Notes |
|---------|--------|--------|-------|-------|
| Flexbox | 29+ | 9+ | YES | |
| CSS Grid | 57+ | 10.1+ | YES | |
| CSS Custom Properties | 49+ | 9.1+ | YES | Essential for TG theme |
| `@layer` (cascade layers) | 99+ | 15.4+ | YES | |
| CSS `:has()` | 105+ | 15.4+ | YES | |
| CSS Container Queries | 106+ | 16+ | YES | |
| CSS Nesting | 120+ | 17.2+ | CAUTION | Safari 16-17.1 gap |
| `color-scheme` | 81+ | 13+ | YES | |
| `overscroll-behavior` | 63+ | 16+ | YES | Essential for TG |
| View Transitions API | 111+ | 18+ | NO | Safari 16-17 gap |
| Scroll-driven animations | 115+ | 26+ (2026) | BLOCKER | No Safari support |
| `dvh` / `svh` / `lvh` units | 108+ | 15.4+ | YES | |

## Polyfills for Common Gaps

### Promise.try() (Chrome <128, Safari <18.2)
```javascript
if (!Promise.try) {
  Promise.try = function(fn) {
    return new Promise(resolve => resolve(fn()));
  };
}
```

### RegExp.escape() (Chrome <136, Safari <18.2)
```javascript
if (!RegExp.escape) {
  RegExp.escape = (s) => s.replace(/[\\^$.*+?()[\]{}|]/g, "\\$&");
}
```

### AbortSignal.any() (Chrome <124, Safari <17.4)
```javascript
function combinedSignal(signals, timeoutMs) {
  const controller = new AbortController();
  let timeoutId;
  if (timeoutMs) {
    timeoutId = setTimeout(
      () => controller.abort(new DOMException("TimeoutError", "TimeoutError")),
      timeoutMs,
    );
  }
  for (const signal of signals) {
    if (signal.aborted) { controller.abort(signal.reason); break; }
    signal.addEventListener("abort", () => controller.abort(signal.reason), {
      once: true,
      signal: controller.signal,
    });
  }
  return controller.signal;
}
```

### Object.groupBy() (Safari <17.4)
```javascript
if (!Object.groupBy) {
  Object.groupBy = (items, keyFn) => {
    const result = Object.create(null);
    for (const item of items) {
      const key = keyFn(item);
      (result[key] ??= []).push(item);
    }
    return result;
  };
}
```
