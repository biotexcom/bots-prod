# Memory Management & Leak Prevention

## Contents

- [WebView Memory Limits](#webview-memory-limits)
- [Common Leak Patterns](#common-leak-patterns)
- [AbortController Cleanup](#abortcontroller-cleanup)
- [WeakRef and FinalizationRegistry](#weakref-and-finalizationregistry)
- [Image Memory](#image-memory)

---

## WebView Memory Limits

### iOS WKWebView

- **Process memory limit:** ~80-150MB before iOS jetsam terminates the WebView process. The exact limit varies by device (more RAM = higher limit), but plan for ~100MB as a safe ceiling
- **What happens at limit:** The WebView process crashes silently. Telegram shows a blank white screen. The user must close and reopen the Mini App. No JS error is thrown — the process is killed by the OS
- **No `performance.memory` API** — WKWebView doesn't expose memory usage to JavaScript. You cannot monitor memory from code
- **Canvas memory:** Separate from main heap. Large canvases (2000x2000+) can push over the limit quickly

### Android Chrome WebView

- **No hard process limit** — Android uses a different memory management model. Low-memory devices may kill background processes, but the active WebView is rarely killed
- **`performance.memory` available** (Chrome-specific, non-standard):
  ```javascript
  if (performance.memory) {
    console.log("Used:", performance.memory.usedJSHeapSize);
    console.log("Total:", performance.memory.totalJSHeapSize);
    console.log("Limit:", performance.memory.jsHeapSizeLimit);
  }
  ```
- **GPU memory:** Limited by device GPU (128-512MB typically). Over-promoted layers cause GPU memory pressure → jank
- **Low-end Android devices** (2-3GB RAM, Snapdragon 400 series): effective WebView memory ~200MB before system pressure

### Practical limits for Telegram Mini App

For a contact editing form (Phase 74), memory is not a concern — simple forms use <10MB. Memory matters for:
- Long lists (100+ items with images)
- Canvas-based content
- Rich media (photos, videos)
- Apps that stay open for extended periods (leak accumulation)

---

## Common Leak Patterns

### 1. Detached DOM trees

```javascript
// BAD — removed from DOM but still referenced in JS
const element = document.createElement("div");
document.body.appendChild(element);
document.body.removeChild(element);
// `element` variable still holds a reference — GC can't collect it + its children

// GOOD — nullify the reference after removal
document.body.removeChild(element);
element = null; // or let it go out of scope
```

The bigger problem: event listeners and closures that reference detached DOM nodes create invisible retention chains.

### 2. Event listener accumulation

```javascript
// BAD — every call adds ANOTHER listener (never removed)
function showScreen() {
  window.addEventListener("resize", onResize);
  document.addEventListener("click", onClick);
}

// GOOD — remove before adding, or use AbortController
function showScreen() {
  // Option A: remove first
  window.removeEventListener("resize", onResize);
  window.addEventListener("resize", onResize);

  // Option B: AbortController (see section below)
}
```

### 3. Closures holding large objects

```javascript
// BAD — closure holds reference to entire `data` array (10MB)
const data = fetchLargeDataset(); // 10MB array
button.addEventListener("click", () => {
  // Only uses data.length, but closure retains all of `data`
  showCount(data.length);
});

// GOOD — extract what you need, let the large object be collected
const count = fetchLargeDataset().length;
button.addEventListener("click", () => {
  showCount(count); // closure holds only a number
});
```

### 4. Uncleared timers

```javascript
// BAD — interval runs forever, even after screen is destroyed
setInterval(() => pollData(), 5000);

// GOOD — clear when done
const intervalId = setInterval(() => pollData(), 5000);
// On cleanup:
clearInterval(intervalId);
```

### 5. Forgotten observer/listener cleanup

```javascript
// BAD — observer keeps watching even after elements are removed
const observer = new MutationObserver(callback);
observer.observe(target, { childList: true });
// target is removed from DOM but observer keeps it alive

// GOOD — disconnect when done
observer.disconnect();
```

---

## AbortController Cleanup

The cleanest pattern for managing multiple listeners in a component/screen lifecycle:

```javascript
function createContactForm(contactId) {
  const controller = new AbortController();
  const { signal } = controller;

  // All listeners use the same signal
  document.addEventListener("click", handleClick, { signal });
  window.addEventListener("resize", handleResize, { signal });
  form.addEventListener("submit", handleSubmit, { signal });
  form.addEventListener("focusout", handleBlur, { signal });
  form.addEventListener("input", handleInput, { signal });

  // Timer cleanup via signal
  const intervalId = setInterval(autosave, 30000);
  signal.addEventListener("abort", () => clearInterval(intervalId));

  // Observer cleanup
  const observer = new IntersectionObserver(handleIntersect);
  observer.observe(lazyImage);
  signal.addEventListener("abort", () => observer.disconnect());

  return {
    destroy() {
      controller.abort(); // ONE call removes ALL listeners + clears timers + disconnects observers
    },
  };
}

// Usage
const form = createContactForm(123);
// Later, when navigating away:
form.destroy();
```

This is the recommended pattern for Telegram Mini App screens. Each screen creates its own AbortController, and `destroy()` cleans up everything.

---

## WeakRef and FinalizationRegistry

### WeakRef — reference that doesn't prevent GC

```javascript
// Hold a reference without preventing garbage collection
const cache = new Map();

function getCachedElement(id) {
  const ref = cache.get(id);
  if (ref) {
    const element = ref.deref(); // returns element or undefined (if GC'd)
    if (element) return element;
    cache.delete(id); // clean up stale entry
  }
  const element = document.getElementById(id);
  cache.set(id, new WeakRef(element));
  return element;
}
```

**When to use:** Caches of DOM elements or large objects where you want to keep them if available but don't want to prevent GC.

**Supported:** Chrome 84+, Safari 14.1+ — both available in Telegram WebView.

### FinalizationRegistry — callback when object is GC'd

```javascript
const registry = new FinalizationRegistry((heldValue) => {
  console.log(`Object associated with "${heldValue}" was garbage collected`);
  // Clean up external resources (close connections, release handles)
});

function createWidget(name) {
  const widget = { /* ... */ };
  registry.register(widget, name); // `name` is passed to callback when widget is GC'd
  return widget;
}
```

**When to use:** Rarely. Useful for debugging leaks or cleaning up external resources (WebSocket connections, GPU textures) tied to JS objects. Don't use for critical cleanup — GC timing is unpredictable.

**Supported:** Same as WeakRef — Chrome 84+, Safari 14.1+.

---

## Image Memory

Decoded image memory = **width x height x 4 bytes** (RGBA).

| Image size | Decoded RAM | Notes |
|-----------|-------------|-------|
| 100x100 | 40 KB | Icon — negligible |
| 500x500 | 1 MB | Thumbnail |
| 1000x1000 | 4 MB | Photo |
| 2000x2000 | 16 MB | Full-size photo |
| 4000x3000 | 48 MB | Camera photo (12MP) |

On iOS WKWebView with ~100MB limit, just 6 full-size photos can use over half the available memory.

### Strategies

```html
<!-- Lazy loading: browser loads only when near viewport -->
<img src="photo.jpg" loading="lazy" decoding="async">

<!-- Responsive: serve appropriate size -->
<img srcset="photo-300.jpg 300w, photo-600.jpg 600w, photo-1200.jpg 1200w"
     sizes="(max-width: 375px) 300px, 600px"
     src="photo-600.jpg">
```

```javascript
// Release image memory: remove src
function releaseImage(img) {
  img.src = ""; // browser can release decoded pixels
  img.removeAttribute("srcset");
}
```

`loading="lazy"` works in Chrome WebView 119+ and Safari 15.4+. `decoding="async"` prevents image decode from blocking the main thread (supported in both WebViews).
