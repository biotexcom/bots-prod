# Components — iOS Design System for Telegram Mini Apps

Production-ready CSS and JS for every iOS Settings.app component. All components use the CSS tokens from `ios-css-tokens.md`.

## 1. Grouped Table

The foundation of every iOS Settings screen. Gray page background, white rounded sections with inset margins.

```html
<div class="scroll-container">
  <div class="ios-section">
    <!-- cells go here -->
  </div>
  <div class="ios-section">
    <!-- cells go here -->
  </div>
</div>
```

```css
.ios-section {
  background: var(--ios-section-bg);
  border-radius: var(--ios-section-radius);
  margin: 0 var(--ios-section-inset);
  overflow: hidden; /* clips children to rounded corners */
}

/* Gap between sections — use margin-top on all but first */
.ios-section + .ios-section {
  margin-top: var(--ios-section-gap);
}

/* First section: top margin from screen edge or header */
.scroll-container > .ios-section:first-child {
  margin-top: var(--ios-section-gap);
}

/* Last section: bottom margin */
.scroll-container > .ios-section:last-child {
  margin-bottom: var(--ios-section-gap);
}
```

---
