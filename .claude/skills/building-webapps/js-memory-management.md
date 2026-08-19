# Memory Leak Prevention in Telegram Mini Apps

## Contents

- [1. Event listeners that accumulate](#1-event-listeners-that-accumulate)
- [2. Timers that outlive their context](#2-timers-that-outlive-their-context)
- [3. Closures capturing large scopes](#3-closures-capturing-large-scopes)
- [4. Detached DOM nodes](#4-detached-dom-nodes)
- [5. Accidental globals](#5-accidental-globals)

Memory leaks in WebView are worse than in a regular browser — the WebView has less memory,
no tab refresh, and users don't know how to clear it. A leak that grows over a session
can cause the Mini App to freeze or crash.

## The Five Leak Categories

### 1. Event listeners that accumulate

The most common leak. Every `addEventListener` without removal keeps the handler
function (and everything it closes over) alive:

```javascript
// LEAK — every showModal() adds another listener, never removed
function showModal() {
  window.addEventListener("keydown", handleEscape);
  // User closes modal, but listener stays forever
}

// FIX — AbortController removes ALL listeners in one call
function showModal() {
  const ac = new AbortController();
  window.addEventListener("keydown", handleEscape, { signal: ac.signal });
  document.addEventListener("click", handleOutsideClick, { signal: ac.signal });

  return { close() { ac.abort(); hideModal(); } };
}
```

### 2. Timers that outlive their context

`setInterval` and `setTimeout` keep their callback (and its closure) alive:

```javascript
// LEAK — interval continues after component is removed from DOM
function initAutoSave() {
  setInterval(() => saveDraft(), 30000);
}

// FIX — store ID, clear on teardown
function initAutoSave() {
  const id = setInterval(() => saveDraft(), 30000);
  return { stop() { clearInterval(id); } };
}
```

### 3. Closures capturing large scopes

A closure retains everything in its lexical scope, not just what it uses:

```javascript
// LEAK — closure retains entire `allContacts` array (maybe 10,000 objects)
function processContacts(allContacts) {
  const count = allContacts.length;
  return () => renderCount(count);
  // `allContacts` is still in memory because the closure captured it
}

// FIX — extract only what you need BEFORE creating the closure
function processContacts(allContacts) {
  const count = allContacts.length;
  const firstId = allContacts[0]?.id;
  // allContacts is now eligible for GC (nothing references it)
  return () => renderCount(count);
}
```

### 4. Detached DOM nodes

Removing a DOM node doesn't free it if a JS variable still references it:

```javascript
// LEAK — `panel` variable prevents GC of the removed node
let panel = document.getElementById("panel");
panel.remove(); // removed from DOM but JS still holds reference

// FIX — null the reference after removal
panel.remove();
panel = null;
```

Also: `querySelectorAll` results stored in variables keep those nodes alive.
Use delegation instead of storing node references.

### 5. Accidental globals

Missing `const`/`let` creates a global property that never gets collected:

```javascript
// LEAK — `result` becomes window.result (no declaration keyword)
function update() {
  result = computeExpensive(); // global!
}

// FIX — always declare
function update() {
  const result = computeExpensive();
}
```

Use `"use strict"` (automatic in ES modules) to catch this as a ReferenceError.
