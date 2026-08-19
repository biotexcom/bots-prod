# Components — iOS Design System for Telegram Mini Apps

Production-ready CSS and JS for every iOS Settings.app component. All components use the CSS tokens from `css-tokens.md`.

## Table of Contents

1. [Grouped Table (insetGrouped)](#1-grouped-table)
2. [Cell Row](#2-cell-row)
3. [Text Input Row (inline)](#3-text-input-row)
4. [Toggle Switch](#4-toggle-switch)
5. [Action Buttons (text-style)](#5-action-buttons)
6. [Section Header & Footer](#6-section-header--footer)
7. [Toast with Blur](#7-toast)
8. [Search Bar](#8-search-bar)
9. [Loading Skeleton](#9-loading-skeleton)
10. [Empty State](#10-empty-state)
11. [Validation Error](#11-validation-error)
12. [Badge](#12-badge)

---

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
