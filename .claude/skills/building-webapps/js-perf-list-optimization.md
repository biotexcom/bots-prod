# List Optimization & Virtual Scrolling

## Contents

- [When Needed](#when-needed)
- [Virtual Scroll](#virtual-scroll)
- [CSS Containment](#css-containment)

---

## When Needed

Virtual scrolling renders only the visible items (plus a buffer) instead of the entire list. It matters when:

- **50+ items** with complex DOM per item (images, multiple text elements, buttons)
- **100+ items** even with simple DOM
- **Any list with images** — each visible image decodes into GPU memory

For the Telegram Mini App contact form (Phase 74), virtual scrolling is NOT needed — it's a single form with 8 fields. But it would matter for a contact list, batch list, or history view.

---

## Virtual Scroll

A simple fixed-height-item virtual scroll for a Telegram Mini App:

```javascript
function createVirtualList(container, items, itemHeight, renderItem) {
  const totalHeight = items.length * itemHeight;
  const bufferCount = 5; // render 5 extra items above/below viewport

  // Spacer to create correct scrollbar size
  const spacer = document.createElement("div");
  spacer.style.height = `${totalHeight}px`;
  spacer.style.position = "relative";
  container.appendChild(spacer);

  // Pool of reusable DOM elements
  const pool = [];

  function render() {
    const scrollTop = container.scrollTop;
    const viewportHeight = container.clientHeight;

    const startIdx = Math.max(0, Math.floor(scrollTop / itemHeight) - bufferCount);
    const endIdx = Math.min(
      items.length,
      Math.ceil((scrollTop + viewportHeight) / itemHeight) + bufferCount
    );

    // Hide all pool elements first
    pool.forEach((el) => { el.style.display = "none"; });

    // Render visible range
    for (let i = startIdx; i < endIdx; i++) {
      let el = pool[i - startIdx];
      if (!el) {
        el = document.createElement("div");
        el.style.position = "absolute";
        el.style.width = "100%";
        el.style.height = `${itemHeight}px`;
        spacer.appendChild(el);
        pool.push(el);
      }
      el.style.display = "";
      el.style.top = `${i * itemHeight}px`;
      renderItem(el, items[i], i);
    }
  }

  // Throttled scroll handler
  let ticking = false;
  container.addEventListener("scroll", () => {
    if (!ticking) {
      ticking = true;
      requestAnimationFrame(() => {
        render();
        ticking = false;
      });
    }
  }, { passive: true });

  render(); // initial render
  return { render, destroy: () => { spacer.remove(); } };
}
```

**Usage:**
```javascript
const list = createVirtualList(
  document.getElementById("contact-list"),
  contacts,       // array of data
  64,             // item height in px
  (el, contact) => {
    el.textContent = `${contact.name} — ${contact.city}`;
    el.className = "contact-item";
  }
);
```

**Limitations of this simple implementation:**
- Requires fixed item height (all items same size)
- No variable-height items (would need height measurement + position cache)
- No sticky headers

For Phase 74 (contact edit form), you don't need this. For a future contact list feature, this pattern handles 1000+ items smoothly.

---

## CSS Containment

`contain` tells the browser that an element's internals don't affect the rest of the page, allowing optimization:

```css
/* Layout containment: element's layout doesn't affect ancestors */
.list-item { contain: layout; }

/* Paint containment: element's paint doesn't affect outside */
.list-item { contain: paint; }

/* Both: element is a fully independent island */
.list-item { contain: content; }

/* Strictest: size + layout + paint (element has intrinsic size) */
.list-item { contain: strict; }
```

**Browser support:**
- Chrome WebView 119+: Full support
- Safari/WKWebView 16+: Full support for `contain: layout|paint|content|strict`

**When to use:** On list items, card components, or any repeated element. The browser can skip layout/paint for off-screen contained elements.

---
