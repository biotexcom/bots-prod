# JavaScript Performance for Telegram Mini Apps

## Contents

- [Layout thrashing — the #1 WebView performance killer](#layout-thrashing-the-1-webview-performance-killer)
- [Event delegation — one listener instead of many](#event-delegation-one-listener-instead-of-many)
- [Batch DOM insertion — DocumentFragment](#batch-dom-insertion-documentfragment)
- [Animate only composite properties](#animate-only-composite-properties)

Platform: Android Chrome WebView 119+, iOS WKWebView (Safari 16+), Desktop Chromium 120+.

Mobile WebView has stricter performance constraints than desktop browsers: 16ms frame budget on slower CPUs, limited GPU memory for compositing layers, and WKWebView process memory limits (~80-150MB before iOS kills it). This skill covers the WebView-specific pitfalls. For general JS patterns see `vanilla-js-modern`, for CSS see `webapp-styles`.

For reflow/repaint/composite property classification -> `js-perf-render-pipeline.md`
For memory management and leak prevention -> `js-perf-memory-management.md`
For virtual scrolling and list optimization -> `js-perf-list-optimization.md`

## Layout thrashing — the #1 WebView performance killer

Layout thrashing happens when JS interleaves DOM reads and writes. Each read after a write forces the browser to recalculate layout synchronously — turning a single layout pass into dozens.

```javascript
// BAD — forces layout recalculation on EVERY iteration
// Each offsetHeight read forces browser to flush the pending style change
items.forEach((item) => {
  item.style.height = `${container.offsetHeight / items.length}px`;
  //                      ^^^^^^^^^^^^^^^^^ forced sync layout
});

// GOOD — read once, then write in batch
const containerHeight = container.offsetHeight; // one read
items.forEach((item) => {
  item.style.height = `${containerHeight / items.length}px`; // writes only
});
```

### APIs that trigger forced synchronous layout

Any of these, when called after a pending style/DOM change, force the browser to recalculate layout before returning the value:

- **Element geometry:** `offsetTop/Left/Width/Height`, `clientTop/Left/Width/Height`, `scrollTop/Left/Width/Height`
- **Computed styles:** `getComputedStyle()`, `getBoundingClientRect()`
- **Scroll-related:** `scrollTo()`, `scrollIntoView()`, `focus()` (may trigger scroll)

**Rule: batch all reads first, then all writes.** If you need both in the same function, use requestAnimationFrame to defer the writes:

```javascript
// Read phase
const rect = element.getBoundingClientRect();
const scrollY = window.scrollY;

// Write phase (deferred to next frame)
requestAnimationFrame(() => {
  element.style.transform = `translateY(${scrollY - rect.top}px)`;
});
```

### In scroll/resize handlers — never read layout

```javascript
// BAD — forced layout on every scroll frame (up to 60x/second)
window.addEventListener("scroll", () => {
  header.style.top = `${document.scrollingElement.scrollTop}px`;
  //                     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ forced layout
});

// GOOD — read scrollTop, defer write to rAF, throttle with flag
let ticking = false;
window.addEventListener("scroll", () => {
  if (ticking) return;
  ticking = true;
  requestAnimationFrame(() => {
    header.style.transform = `translateY(${window.scrollY}px)`;
    ticking = false;
  });
}, { passive: true }); // passive: browser doesn't wait for preventDefault
```

## Event delegation — one listener instead of many

Instead of attaching a listener to every button/item in a list, attach one listener to the parent and use `event.target` to identify what was clicked.

```javascript
// BAD — 100 items = 100 listeners = 100 closures in memory
items.forEach((item) => {
  item.addEventListener("click", () => handleItem(item.dataset.id));
});

// GOOD — 1 listener on the parent
list.addEventListener("click", (e) => {
  const item = e.target.closest("[data-id]");
  if (item) handleItem(item.dataset.id);
});
```

**Why it matters on mobile:** Each listener + closure holds references to its scope. 100 listeners on a list that gets re-rendered means 100 old listeners leaked (unless you meticulously remove each one). Event delegation avoids this entirely — one listener, no cleanup needed on re-render.

### AbortController for bulk listener cleanup

When a screen/component is destroyed, clean up all its listeners at once:

```javascript
function createScreen() {
  const controller = new AbortController();
  const { signal } = controller;

  document.addEventListener("click", onClick, { signal });
  document.addEventListener("keydown", onKeydown, { signal });
  window.addEventListener("resize", onResize, { signal });

  // Cleanup: one call removes ALL listeners
  return { destroy: () => controller.abort() };
}
```

## Batch DOM insertion — DocumentFragment

Inserting elements one by one triggers layout recalculation after each insertion. Use DocumentFragment to batch them:

```javascript
// BAD — N insertions = N layout recalculations
data.forEach((item) => {
  const el = document.createElement("div");
  el.textContent = item.name;
  list.appendChild(el); // triggers layout
});

// GOOD — one insertion, one layout
const fragment = document.createDocumentFragment();
data.forEach((item) => {
  const el = document.createElement("div");
  el.textContent = item.name;
  fragment.appendChild(el); // no layout — fragment is offscreen
});
list.appendChild(fragment); // single layout recalculation
```

For replacing all children: `list.replaceChildren(...fragment.children)` or `list.textContent = ""; list.appendChild(fragment)`.

## Animate only composite properties

CSS properties fall into three rendering categories. On mobile, only composite-only properties can animate at 60fps without jank:

| Category | Properties | Cost | Animation OK? |
|----------|-----------|------|--------------|
| **Layout (reflow)** | width, height, margin, padding, top/left, display, font-size, position | Highest — recalculates entire layout tree | Never animate |
| **Paint** | background, color, border-color, box-shadow, border-radius, visibility | Medium — repaints affected area | Avoid animating |
| **Composite** | transform, opacity, filter | Lowest — GPU handles it, no main thread | Safe to animate |

```css
/* BAD — animating layout property causes reflow every frame */
.slide-in { transition: left 0.3s; }
.slide-in.active { left: 0; }

/* GOOD — transform is composite-only, handled by GPU */
.slide-in { transition: transform 0.3s; }
.slide-in.active { transform: translateX(0); }
```

### will-change — use sparingly

`will-change: transform` promotes an element to its own GPU layer, making future animations instant. But each layer consumes GPU memory (~width x height x 4 bytes).

```css
/* Add before animation starts */
.card { will-change: transform; }

/* Remove after animation ends (in JS) */
card.addEventListener("transitionend", () => {
  card.style.willChange = "auto";
}, { once: true });
```

On a 375x812 iPhone screen, each full-screen layer costs ~1.2MB of GPU memory. Promoting 10 elements = 12MB of GPU RAM. On low-end Android devices with 256MB GPU, this matters.
