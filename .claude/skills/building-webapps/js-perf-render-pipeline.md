# Render Pipeline Reference

## Contents

- [Browser Rendering Pipeline](#browser-rendering-pipeline)
- [Layout Triggers](#layout-triggers)
- [Paint Triggers](#paint-triggers)
- [Composite-Only](#composite-only)
- [Forced Layout APIs](#forced-layout-apis)
- [rAF Patterns](#raf-patterns)

---

## Browser Rendering Pipeline

Every frame follows this pipeline: **JS → Style → Layout → Paint → Composite**

1. **JavaScript** — DOM changes, event handlers, timers
2. **Style calculation** — which CSS rules apply to which elements
3. **Layout** — calculate positions and sizes of all elements
4. **Paint** — fill in pixels (colors, borders, shadows, text)
5. **Composite** — combine layers (GPU-accelerated)

On mobile, you have **16ms** for the entire pipeline (60fps). Layout and paint are the expensive steps — avoid triggering them unnecessarily.

---

## Layout Triggers

These CSS property changes force layout recalculation (most expensive). Never animate these:

**Box model:**
`width`, `height`, `min-width`, `min-height`, `max-width`, `max-height`,
`padding`, `margin`, `border-width`

**Positioning:**
`top`, `left`, `right`, `bottom`, `position`, `display`, `float`, `clear`

**Text:**
`font-size`, `font-family`, `font-weight`, `line-height`, `text-align`,
`vertical-align`, `white-space`, `word-spacing`, `letter-spacing`

**Other:**
`overflow`, `flex-*`, `grid-*`, `table-layout`, `writing-mode`

**Impact:** Changes to any of these invalidate layout for the element AND potentially its ancestors/descendants. On a complex page, a single layout trigger can recalculate hundreds of elements.

---

## Paint Triggers

These cause repaint but NOT relayout (medium cost):

`background`, `background-color`, `background-image`, `background-position`,
`color`, `border-color`, `border-style`, `border-radius`,
`box-shadow`, `text-shadow`, `text-decoration`,
`outline`, `outline-color`, `visibility`

**Impact:** Only the affected element (and overlapping elements) need repainting. Cheaper than layout, but still not free — especially with large box-shadows or complex gradients on mobile.

---

## Composite-Only

These are handled entirely by the GPU compositor. Changing them doesn't trigger layout or paint:

| Property | What it does | Animation use |
|----------|-------------|--------------|
| `transform` | Translate, rotate, scale, skew | Moving, sliding, zooming |
| `opacity` | Transparency | Fade in/out |
| `filter` | Blur, brightness, contrast, etc. | Visual effects |

These are the **only properties safe to animate at 60fps on mobile**. The GPU handles them on a separate thread — even if your JS is busy, the animation stays smooth.

```css
/* Smooth animation — composite only */
.card {
  transition: transform 0.3s ease, opacity 0.3s ease;
}
.card.hidden {
  transform: translateY(20px);
  opacity: 0;
}

/* Translate instead of top/left for movement */
.slide { transform: translateX(-100%); }  /* not left: -100% */
.scale { transform: scale(1.1); }          /* not width: 110% */
.fade  { opacity: 0; }                     /* not visibility: hidden (paint) */
```

---

## Forced Layout APIs

These DOM APIs force the browser to calculate layout synchronously when called. If you've made style changes, calling any of these forces a "forced reflow" — the browser must stop and recalculate before returning the value.

### Element geometry reads

```javascript
element.offsetTop       // forces layout
element.offsetLeft      // forces layout
element.offsetWidth     // forces layout
element.offsetHeight    // forces layout
element.clientTop       // forces layout
element.clientLeft      // forces layout
element.clientWidth     // forces layout
element.clientHeight    // forces layout
element.scrollTop       // forces layout (reading)
element.scrollLeft      // forces layout (reading)
element.scrollWidth     // forces layout
element.scrollHeight    // forces layout
```

### Computed styles and rects

```javascript
window.getComputedStyle(element)          // forces layout + style
element.getBoundingClientRect()            // forces layout
element.getClientRects()                   // forces layout
```

### Other

```javascript
element.focus()             // may force layout (scroll into view)
element.scrollTo()          // forces layout
element.scrollIntoView()    // forces layout
window.scrollX / scrollY    // forces layout
document.scrollingElement   // forces layout
```

### How to avoid forced reflow

**Pattern 1: Read first, write later**
```javascript
// Read all values first
const width1 = el1.offsetWidth;
const width2 = el2.offsetWidth;
const width3 = el3.offsetWidth;

// Then write
el1.style.width = `${width1 * 2}px`;
el2.style.width = `${width2 * 2}px`;
el3.style.width = `${width3 * 2}px`;
```

**Pattern 2: Defer writes to rAF**
```javascript
const width = element.offsetWidth; // read now

requestAnimationFrame(() => {
  element.style.width = `${width * 2}px`; // write next frame
});
```

**Pattern 3: Use CSS classes instead of direct style manipulation**
```javascript
// BAD — setting individual styles triggers layout per change
element.style.width = "100px";
element.style.height = "50px";
element.style.margin = "10px";

// GOOD — one class change, one layout recalculation
element.className = "expanded"; // CSS handles all properties
```

---

## rAF Patterns

### Basic: defer visual updates

```javascript
requestAnimationFrame(() => {
  // This runs just before the next paint
  element.style.transform = `translateX(${position}px)`;
});
```

### Throttle to one update per frame

```javascript
let rafId = null;

function scheduleUpdate() {
  if (rafId) return; // already scheduled
  rafId = requestAnimationFrame(() => {
    rafId = null;
    doExpensiveUpdate();
  });
}

// Call scheduleUpdate() as many times as you want — only runs once per frame
window.addEventListener("scroll", scheduleUpdate, { passive: true });
```

### Double-rAF: after next paint

Sometimes you need code to run after the browser has painted (e.g., measuring the result of a DOM change):

```javascript
// DOM change
element.classList.add("visible");

// After browser paints the change:
requestAnimationFrame(() => {
  requestAnimationFrame(() => {
    // Now the element is painted — safe to measure
    const rect = element.getBoundingClientRect();
  });
});
```

The first rAF fires before paint. The second rAF fires before the NEXT paint — meaning the previous paint has completed.

### Animation loop

```javascript
function animate(timestamp) {
  // Update positions based on timestamp
  const progress = (timestamp - startTime) / duration;
  if (progress >= 1) {
    // Animation complete
    element.style.transform = "translateX(0)";
    return;
  }
  
  element.style.transform = `translateX(${progress * distance}px)`;
  requestAnimationFrame(animate);
}

requestAnimationFrame(animate);
```

### rAF in WebView

- **Chrome WebView (Android):** rAF fires at display refresh rate (usually 60Hz). May drop to 30Hz on very low-end devices or under heavy load
- **WKWebView (iOS):** rAF fires at 60Hz on standard displays, 120Hz on ProMotion displays (iPad Pro, iPhone 13 Pro+). Throttled to 0Hz when backgrounded
- **Both:** rAF callbacks are paused when the Mini App is in background (Telegram minimized or user in another chat)
