# Optional APIs, the anti-pattern table and the decision framework

## Contents

- [MEDIUM](#medium)
- [Anti-Patterns Table](#anti-patterns-table)
- [Decision Framework](#decision-framework)

## MEDIUM

### 11. Template literals for HTML generation — not string concatenation

```javascript
// BAD — hard to read, injection risk, O(n) string copies
let html = "";
for (const c of contacts) {
  html += "<li>" + c.name + " — " + c.city + "</li>";
}

// GOOD — readable, single expression
const html = contacts
  .map(c => `<li>${escapeHtml(c.name)} &mdash; ${escapeHtml(c.city)}</li>`)
  .join("");

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}
```

Always escape user content before inserting as HTML. Or use `textContent` for text-only nodes.

### 12. `{ once: true }` for single-fire listeners

```javascript
// BAD — fires every click, must manually remove
button.addEventListener("click", handleSubmit);

// GOOD — automatically removed after first invocation
button.addEventListener("click", handleSubmit, { once: true });
```

Use for: initialization events, one-time animations, confirmation buttons.

### 13. `?.` and `??` for safe access — not `&&` chains

```javascript
// BAD — falsy trap: empty string, 0, false are all valid values
const name = data && data.contact && data.contact.name || "Unknown";

// GOOD — optional chaining + nullish coalescing
const name = data?.contact?.name ?? "Unknown";
```

`??` only falls through on `null`/`undefined`. `||` falls through on any falsy value.

### 14. `Object.fromEntries()` + `FormData` for form serialization

```javascript
// BAD — manual field-by-field extraction
const data = {
  name: form.querySelector("[name=name]").value,
  city: form.querySelector("[name=city]").value,
  age: form.querySelector("[name=age]").value,
};

// GOOD — one line, works with any form
const data = Object.fromEntries(new FormData(form));
```

### 15. `URLSearchParams` for query strings — not manual concatenation

```javascript
// BAD — no encoding, breaks on special chars
const url = `/api/contact?id=${id}&name=${name}`;

// GOOD — auto-encodes special characters
const params = new URLSearchParams({ id, name });
const url = `/api/contact?${params}`;
```

Also use to parse Telegram's `startapp` parameter:
```javascript
const startParam = Telegram.WebApp.initDataUnsafe?.start_param ?? "";
const [contactId, action] = startParam.split("__");
```

## Anti-Patterns Table

| Anti-Pattern | Problem | Fix |
|---|---|---|
| `var` | Hoisting, scope leak, re-declaration | `const` / `let` |
| `str.substr()` | Deprecated, confusing args | `str.slice()` |
| DOM manipulation in loops | N reflows = O(n) layout cost | Build HTML string, single `innerHTML=` |
| `element.onclick = fn` | One handler max, can't remove | `addEventListener` with `{ signal }` |
| Callback nesting (>2 levels) | Unreadable, error handling nightmare | `async`/`await` |
| Global variables | Name collision, untraceable mutation | ESM modules, closure scope |
| `innerHTML += chunk` | Re-parses entire container each time | `insertAdjacentHTML("beforeend", chunk)` |
| `setTimeout` for sequencing | Fragile timing, race conditions | `async`/`await`, event bus |
| Manual `removeEventListener` | Must keep exact function reference | `AbortController` signal |
| `JSON.parse(JSON.stringify(x))` | Loses Date/Map/Set, fails on circular | `structuredClone(x)` |
| `for...in` on arrays | Iterates prototype properties too | `for...of` or `.forEach()` |
| jQuery in 2025 | 90KB for `$(".btn")` | `document.querySelector()`, `fetch()`, `classList` |
| `lodash.cloneDeep` | 70KB for one function | `structuredClone()` |
| `moment.js` | 300KB, mutable, deprecated | `Intl.DateTimeFormat` |

## Decision Framework

1. **State management**: <3 states → if/else; 3-6 states → state machine object; complex UI flows → state machine + event bus
2. **Communication**: 2 modules → direct calls; 3+ modules → event bus; parent-child DOM → CustomEvent with bubbling
3. **Rendering**: Static content → template literal; Reactive fields → Proxy + targeted DOM update; Lists → `.map().join("")` + `innerHTML`
4. **Data fetching**: Single request → `fetch` + `async/await`; Parallel → `Promise.all()`; Cancellable → `AbortController`; Retryable → retry wrapper (see `js-async-and-fetch.md`)
5. **Cleanup**: Event listeners → `AbortController.abort()`; Timers → clear in destroy; DOM refs → null after remove
6. **Storage**: Session-only draft → `sessionStorage`; Persistent user pref → Telegram CloudStorage; Important data → server API
7. **ES2025 feature?**: Check `js-compatibility-table.md` first. If Chrome <122 or Safari <17 required → polyfill or alternative
