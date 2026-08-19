# Vanilla JavaScript for Telegram Mini Apps (ES2020-2025)

## Contents

- [Platform Baseline](#platform-baseline)
- [CRITICAL](#critical)

## Platform Baseline

Telegram Mini Apps run inside the OS-provided WebView, not a full browser:

| Platform | Engine | Minimum Version |
|----------|--------|-----------------|
| Android | Chrome WebView (Chromium) | 119+ (may lag 1-2 behind stable) |
| iOS | WKWebView (Safari) | 16+ (tied to iOS version) |
| Desktop | Chromium Embedded / WebView2 | 120+ |

**Safe target: ES2022 syntax + ES2020 APIs.** Most ES2025 features require Chrome 122-136+
and Safari 17-18.4+ — not guaranteed in Telegram WebView. When in doubt, check
`js-compatibility-table.md`.

For async patterns (fetch, AbortController, retry, cleanup) → read `js-async-and-fetch.md`
For memory leak prevention and cleanup patterns → read `js-memory-management.md`
For Telegram WebView gotchas and workarounds → read `js-telegram-webview-constraints.md`

## CRITICAL

### 1. No browser APIs that Telegram replaces

Telegram WebView blocks or breaks several standard browser APIs. Use Telegram's own alternatives:

```javascript
// BAD — blocked in WebView
navigator.clipboard.writeText(text);       // throws NotAllowedError
navigator.vibrate(200);                    // no-op on iOS (Safari never supported)
alert("Done");                             // blocks all WebView events
document.documentElement.requestFullscreen();

// GOOD — Telegram SDK equivalents
Telegram.WebApp.readTextFromClipboard(cb); // clipboard (read only)
Telegram.WebApp.HapticFeedback.impactOccurred("medium"); // haptics
Telegram.WebApp.showAlert("Done");         // non-blocking popup
Telegram.WebApp.requestFullscreen();       // WebView fullscreen
```

Also: `window.open()` → `Telegram.WebApp.openLink()`, `confirm()` → `Telegram.WebApp.showConfirm()`.

### 2. `const` / `let` everywhere — never `var`

`var` hoists to function scope, leaks out of blocks, allows re-declaration. These cause real bugs:

```javascript
// BAD — var leaks out of for-loop, all callbacks share i=5
for (var i = 0; i < 5; i++) {
  buttons[i].addEventListener("click", () => console.log(i)); // always 5
}

// GOOD — let is block-scoped, each iteration gets its own i
for (let i = 0; i < 5; i++) {
  buttons[i].addEventListener("click", () => console.log(i)); // 0,1,2,3,4
}
```

Default to `const`. Use `let` only when reassignment is needed. Never `var`.

### 3. AbortController for ALL event listener cleanup

Forgetting to remove listeners is the #1 cause of memory leaks in Mini Apps.
AbortController removes all listeners in one call — no need to track individual references:

```javascript
const controller = new AbortController();
const { signal } = controller;

// Register multiple listeners — all tied to one signal
window.addEventListener("resize", onResize, { signal });
document.addEventListener("click", onClick, { signal });
form.addEventListener("submit", onSubmit, { signal });
form.addEventListener("input", onInput, { signal });

// One call removes everything
controller.abort();
```

**Support:** Chrome 88+, Safari 15+. Safe in all Telegram WebViews.

Every component/page/form that registers listeners MUST create its own AbortController
and call `.abort()` on teardown. No exceptions.

### 4. Event delegation over per-element listeners

One listener on a parent, dispatching by `data-action` attribute. Works with dynamically
added elements, uses less memory, and cleanup is trivial:

```javascript
// BAD — N listeners, breaks when DOM changes, must clean up each
document.querySelectorAll(".btn").forEach(btn => {
  btn.addEventListener("click", () => handleAction(btn.dataset.action));
});

// GOOD — one listener, works with any future DOM changes
container.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-action]");
  if (!btn || !container.contains(btn)) return;

  const actions = {
    save:   () => handleSave(),
    cancel: () => handleCancel(),
    delete: () => handleDelete(btn.dataset.id),
  };
  actions[btn.dataset.action]?.();
});
```

**Caveat:** `focus` and `blur` don't bubble. Use `focusin` / `focusout` instead.

### 5. `localStorage` is NOT persistent in Telegram WebView

WebView may clear storage when the Mini App closes, on app reinstall, or on cache clear.
Never treat `localStorage` as a reliable data store:

```javascript
// BAD — data may vanish between sessions
localStorage.setItem("contact_draft", JSON.stringify(draft));

// GOOD — use sessionStorage for within-session drafts (OK to lose)
sessionStorage.setItem("edit_draft", JSON.stringify(draft));

// GOOD — use server as source of truth for any important data
await fetch(`/api/contact/${id}`, {
  method: "PUT",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data),
});

// GOOD — use Telegram CloudStorage for cross-session persistence (Bot API 6.9+)
Telegram.WebApp.CloudStorage.setItem("pref_theme", "dark");
```
