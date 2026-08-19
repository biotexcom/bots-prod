# content-visibility, scroll handlers and image optimization

## Contents

- [content-visibility](#content-visibility)
- [Scroll Handlers](#scroll-handlers)
- [Image Optimization](#image-optimization)

## content-visibility

`content-visibility: auto` is like built-in virtual scrolling — the browser skips rendering for off-screen content:

```css
.list-item {
  content-visibility: auto;
  contain-intrinsic-size: auto 64px; /* estimated height when not rendered */
}
```

The browser renders items near the viewport and skips distant ones. As the user scrolls, items are rendered on demand.

**Benefits:**
- Zero JavaScript needed
- Works with variable-height items
- Automatic — no scroll listener, no manual calculations

**Limitations:**
- **Chrome WebView 119+:** Full support
- **Safari/WKWebView 18+:** Only in Safari 18 (iOS 18+). Does NOT work in Safari 16-17
- Scrollbar may jump as items render (contain-intrinsic-size helps but isn't perfect)

**For Telegram Mini App:** Use if you only target iOS 18+ (which most users have). Otherwise, fall back to JavaScript virtual scrolling for long lists, or simply render all items (fine for <50 items).

---

## Scroll Handlers

### Passive listeners

```javascript
// Passive: browser scrolls immediately without waiting for JS
element.addEventListener("scroll", handler, { passive: true });
element.addEventListener("touchstart", handler, { passive: true });
element.addEventListener("touchmove", handler, { passive: true });
```

If you need `preventDefault()` in a touch handler (e.g., preventing overscroll), you can't use passive. Instead, use CSS `overscroll-behavior: contain`.

### rAF throttle (one update per frame)

```javascript
let ticking = false;

function onScroll() {
  if (ticking) return;
  ticking = true;
  requestAnimationFrame(() => {
    ticking = false;
    // Do your work here — runs at most once per frame
    updateVisibleItems();
  });
}

container.addEventListener("scroll", onScroll, { passive: true });
```

### Debounce for "scroll ended"

```javascript
let scrollTimer = null;

function onScrollEnd() {
  // Runs once, 150ms after scrolling stops
  saveScrollPosition();
}

container.addEventListener("scroll", () => {
  clearTimeout(scrollTimer);
  scrollTimer = setTimeout(onScrollEnd, 150);
}, { passive: true });
```

### Never read layout in scroll handlers

```javascript
// BAD — forces synchronous layout on every scroll frame
container.addEventListener("scroll", () => {
  const rect = element.getBoundingClientRect(); // FORCED LAYOUT
  element.style.top = `${rect.top + 10}px`;    // write after read = thrash
});

// GOOD — use scrollTop (cheap) and transform (composite)
container.addEventListener("scroll", () => {
  requestAnimationFrame(() => {
    element.style.transform = `translateY(${container.scrollTop}px)`;
  });
}, { passive: true });
```

---

## Image Optimization

### Lazy loading

```html
<!-- Native lazy loading — loads only when near viewport -->
<img src="photo.jpg" loading="lazy" decoding="async"
     width="300" height="200">
<!-- width/height prevent layout shift (browser reserves space) -->
```

Support: Chrome 119+ and Safari 15.4+. Both Telegram WebViews support it.

### IntersectionObserver for custom lazy loading

```javascript
const imageObserver = new IntersectionObserver(
  (entries) => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        const img = entry.target;
        img.src = img.dataset.src; // load the real image
        img.removeAttribute("data-src");
        imageObserver.unobserve(img);
      }
    }
  },
  { rootMargin: "300px" } // start loading 300px before visible
);

document.querySelectorAll("img[data-lazy]").forEach((img) => {
  imageObserver.observe(img);
});
```

### Thumbnail-first pattern

For contact photos in a list, load thumbnails first, full images on demand:

```javascript
// Initial render: small thumbnail (fast load, tiny memory)
img.src = `/api/photo/${id}?w=100`; // 100px thumbnail

// When user taps to open full view:
function showFullPhoto(id) {
  const fullImg = new Image();
  fullImg.src = `/api/photo/${id}?w=800`;
  fullImg.onload = () => {
    viewer.src = fullImg.src; // swap when loaded
  };
}
```

### Animation performance

```css
/* Only animate composite properties */
.card-enter {
  opacity: 0;
  transform: translateY(20px);
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.card-enter.visible {
  opacity: 1;
  transform: translateY(0);
}

/* Check user preference */
@media (prefers-reduced-motion: reduce) {
  * {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

`prefers-reduced-motion` is supported in both WebViews. Respect it — some users have vestibular disorders. The query reflects the OS accessibility setting, which Telegram passes through to the WebView.
