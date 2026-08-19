# Font stack, typography scale, animation, retina borders, anti-patterns

## Font stack

```css
body {
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Roboto",
               "Helvetica Neue", sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}
```

## Typography scale (from TelegramUI)

| Role | Size | Line-height | iOS line-height |
|------|------|------------|-----------------|
| Large title | 34px | 42px | 42px |
| Title 1 | 28px | 36px | 34px |
| Title 2 | 24px | 32px | 32px |
| Title 3 | 20px | 24px | 24px |
| Headline | 19px | 28px | 24px |
| Text (body) | 17px | 26px | 22px |
| Subheadline 1 | 16px | 24px | 24px |
| Subheadline 2 | 15px | 22px | 22px |
| Caption 1 | 13px | 20px | 20px |
| Caption 2 | 11px | 16px | 16px |

## Animation performance

Only animate `transform` and `opacity` — everything else triggers layout recalculation and jank in WebView:

```css
/* Good — compositor-only, 60fps */
.slide-up { transform: translateY(0); transition: transform 0.3s ease; }

/* Bad — triggers layout, causes jank */
.slide-up-bad { bottom: 0; transition: bottom 0.3s; }
```

Use `will-change: transform` sparingly — each promoted layer consumes VRAM. Apply before animation, remove after.

Force GPU compositing for fixed-like elements on iOS: `transform: translateZ(0)`.

## Retina borders

Standard 1px borders look thick on Retina displays. Use half-pixel borders:

```css
@media (min-resolution: 2dppx) {
  :root { --border-width: 0.5px; }
}
:root { --border-width: 1px; }

.separator {
  height: var(--border-width);
  background: var(--tg-theme-section-separator-color, rgba(0,0,0,0.1));
}
```

## Anti-patterns

| Anti-pattern | Problem | Fix |
|---|---|---|
| `height: 100vh` | Overshoots in BottomSheet mode | `var(--tg-viewport-stable-height, 100vh)` |
| `env(safe-area-inset-*)` | Returns 0 in TG WebView | `var(--tg-safe-area-inset-*, 0px)` |
| `position: fixed; bottom: 0` | Hidden by iOS keyboard, flickers on scroll | Flexbox layout with `flex-shrink: 0` |
| `@media (prefers-color-scheme)` | Telegram controls theme, not OS | Use `--tg-theme-*` variables directly |
| `overscroll-behavior` alone | Ignored on iOS | Add `overflow: hidden` on html/body |
| `font-size < 16px` on inputs | iOS auto-zooms on focus | Always `font-size: 16px` on inputs |
| `border: 1px solid` | Thick on Retina | `box-shadow: 0 0 0 var(--border-width)` or half-pixel |
| Hardcoded colors | Breaks with custom themes | Always use `var(--tg-theme-*)` |
| `transition: all` | Animates layout properties, causes jank | Explicit `transition: transform, opacity` |
