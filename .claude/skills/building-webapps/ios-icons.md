# Icons — SVG Icon System for iOS-Style Telegram Mini Apps

## Contents

- [Icon Specs](#icon-specs)
- [Recommended Icon Sets](#recommended-icon-sets)
- [Cell Icon Style (Settings.app colored squares)](#cell-icon-style-settingsapp-colored-squares)
- [Inline SVG vs Sprite Sheet](#inline-svg-vs-sprite-sheet)
- [Checkmark in Picker Lists](#checkmark-in-picker-lists)

## Icon Specs

iOS Settings uses SF Symbols — Apple's proprietary icon set. Since SF Symbols aren't available in WebView, use open-source alternatives that match the same visual weight and style.

### Sizing

| Context | Icon size | Container | Notes |
|---------|-----------|-----------|-------|
| Cell row (standalone) | 22x22px | None | Inline with text, `currentColor` |
| Cell row (with bg) | 18x18px | 29x29px, 6px radius | White icon on colored square |
| Empty state | 50x50px | None | Muted color, centered |
| Search bar | 16x16px | None | Gray, left of input |
| Toast | 17x17px | None | White, before text |
| Tab bar | 24x24px | None | Tint color when active |

### Visual Style

- **Stroke weight:** 1.5–2px (matches SF Symbols Regular weight)
- **Line cap:** Round (`stroke-linecap="round"`)
- **Line join:** Round (`stroke-linejoin="round"`)
- **Fill:** `none` for outline icons, `currentColor` for solid
- **Color:** `currentColor` (inherits from parent CSS)
- **No drop shadows, no gradients** — flat monochrome only

### SVG Template

```html
<!-- Outline icon (most common) -->
<svg width="22" height="22" viewBox="0 0 24 24" fill="none"
     stroke="currentColor" stroke-width="1.5"
     stroke-linecap="round" stroke-linejoin="round"
     aria-hidden="true">
  <!-- paths here -->
</svg>

<!-- Solid icon (for active states) -->
<svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor"
     aria-hidden="true">
  <!-- paths here -->
</svg>
```

Always include `aria-hidden="true"` on decorative icons. If the icon conveys meaning without adjacent text, add `role="img"` and `aria-label="..."` instead.

## Recommended Icon Sets

### 1. Heroicons (recommended)

**Source:** https://heroicons.com/
**License:** MIT
**Why:** Designed by the Tailwind CSS team. Clean 24x24 viewBox, 1.5px stroke, round joins — closest to SF Symbols style. Four variants: outline, solid, mini, and micro (mini/micro are pre-sized for smaller UI contexts, e.g. 20px/16px).

How to use:
1. Browse https://heroicons.com/
2. Copy the SVG markup directly
3. Set `width`/`height` to your target size (22px for cells, 18px for cell icons)
4. `fill="none" stroke="currentColor"` for outline, `fill="currentColor"` for solid

### 2. Tabler Icons

**Source:** https://tabler.io/icons
**License:** MIT
**Why:** 6150+ icons, 24x24 viewBox, 2px stroke. Slightly heavier than SF Symbols but covers more use cases. Good for apps that need many different icons.

### 3. Lucide

**Source:** https://lucide.dev/
**License:** ISC (MIT-compatible)
**Why:** Fork of Feather Icons with more icons and active maintenance. 24x24 viewBox, 2px stroke. Clean and consistent.

### Avoid

- **Font Awesome** — too heavy, different visual language from iOS
- **Material Icons** — Android design language, looks wrong in iOS context
- **Emoji as icons** — inconsistent across platforms, can't style

## Cell Icon Style (Settings.app colored squares)

In iOS Settings, each top-level menu item has an icon on a colored square background (Wi-Fi = blue, Bluetooth = blue, Cellular = green, etc.).

```html
<button class="ios-cell ios-cell--has-icon" data-action="wifi">
  <span class="ios-cell__icon" style="background: #007aff">
    <svg width="18" height="18" viewBox="0 0 24 24" fill="white"
         stroke="none" aria-hidden="true">
      <!-- wifi icon path -->
    </svg>
  </span>
  <span class="ios-cell__label">Wi-Fi</span>
  <span class="ios-cell__value">Home</span>
  <span class="ios-cell__chevron" aria-hidden="true"></span>
</button>
```

### Icon Background Colors (from iOS Settings)

| Color | Hex | Used for |
|-------|-----|----------|
| Blue | `#007AFF` | Wi-Fi, Bluetooth, General |
| Green | `#34C759` | Battery, Cellular |
| Orange | `#FF9500` | Notifications |
| Red | `#FF3B30` | Privacy, Emergency |
| Purple | `#AF52DE` | Focus, Accessibility |
| Gray | `#8E8E93` | Developer, Reset |
| Pink | `#FF2D55` | Music, Photos |
| Teal | `#5AC8FA` | Screen Time |
| Indigo | `#5856D6` | App Store |

### CSS for cell icon (from components.md)

```css
.ios-cell__icon {
  width: 29px;
  height: 29px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-right: 12px;
}

.ios-cell__icon svg {
  width: 18px;
  height: 18px;
}
```

## Inline SVG vs Sprite Sheet

For Telegram Mini Apps (no build tools), inline SVG is the simplest approach:

- **Inline SVG** — paste directly in HTML. Works with `currentColor`. No extra HTTP requests. Best for <20 unique icons.
- **SVG sprite** — define icons in a hidden `<svg>` at the top of the page, reference with `<use href="#icon-name">`. Better for 20+ icons to reduce HTML size.

### SVG Sprite Example

```html
<!-- Hidden sprite at top of body -->
<svg style="display:none" xmlns="http://www.w3.org/2000/svg">
  <symbol id="icon-chevron" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round">
    <polyline points="9 18 15 12 9 6"/>
  </symbol>
  <symbol id="icon-check" viewBox="0 0 24 24" fill="none"
          stroke="currentColor" stroke-width="2.5"
          stroke-linecap="round" stroke-linejoin="round">
    <polyline points="20 6 9 17 4 12"/>
  </symbol>
</svg>

<!-- Usage anywhere -->
<svg width="22" height="22" aria-hidden="true">
  <use href="#icon-chevron"/>
</svg>
```

`<use>` inherits `currentColor` from the parent CSS, so the same icon can be different colors in different contexts.

## Checkmark in Picker Lists

For drill-down pickers, the selected item shows a blue checkmark on the right. Use the Unicode checkmark character for simplicity, or an SVG for pixel-perfect alignment:

```html
<!-- Simple: Unicode checkmark -->
<span class="ios-cell__check">&#x2713;</span>

<!-- Pixel-perfect: SVG checkmark -->
<svg class="ios-cell__check" width="14" height="14" viewBox="0 0 24 24"
     fill="none" stroke="currentColor" stroke-width="3"
     stroke-linecap="round" stroke-linejoin="round">
  <polyline points="20 6 9 17 4 12"/>
</svg>
```

```css
.ios-cell__check {
  color: var(--ios-tint);
  font-size: 17px;
  font-weight: 600;
  margin-left: auto;
  flex-shrink: 0;
  min-width: 20px;
  text-align: center;
}
```
