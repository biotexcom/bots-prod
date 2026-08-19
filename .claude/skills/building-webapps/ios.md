# iOS Native Design System for Telegram Mini Apps

## Contents

- [The iOS Settings.app DNA](#the-ios-settingsapp-dna)
- [Color System](#color-system)
- [Typography](#typography)
- [Spacing Constants](#spacing-constants)
- [Component Checklist](#component-checklist)
- [Haptic Feedback Mapping](#haptic-feedback-mapping)
- [Desktop Adaptation](#desktop-adaptation)
- [Anti-Patterns](#anti-patterns)
- [Reference Files](#reference-files)

Makes a Telegram Mini App WebView look indistinguishable from iOS Settings.app. Vanilla CSS + JS, no frameworks. Every dimension, timing curve, and color in this skill comes from measuring the real iOS 17+ Settings app and cross-referencing with Apple HIG and TelegramUI source. Note: this baseline predates Apple's "Liquid Glass" redesign shipped with iOS 26 (Sept 2025) — the current live iOS Settings app uses translucent, blurred chrome (nav bars, toolbars, controls) rather than the flat, opaque surfaces measured here; this skill has not been updated to match it.

This skill builds on top of existing skills — it doesn't replace them:
- `webapp-styles` — Telegram CSS variables, viewport height, safe areas, scroll control
- `telegram-webapp` — SDK lifecycle, MainButton, BackButton, HapticFeedback
- `mobile-form-ux` — inputmode, touch targets, validation
- `js-performance` — layout thrashing, event delegation, compositing
- `vanilla-js-modern` — state machine, event bus, AbortController

For CSS tokens (all variables, colors, typography) -> `ios-css-tokens.md`
For ready-to-use component CSS+JS -> `ios-components-tables.md`
For page transitions and drill-down navigation -> `ios-navigation.md`
For gesture handling (drag, swipe, haptics) -> `ios-bottom-sheet.md`
For icon specs and recommendations -> `ios-icons.md`

## The iOS Settings.app DNA

iOS Settings has a specific visual structure that users recognize instantly:

1. **Gray page, white rounded sections** — `#F2F2F7` background with `#FFFFFF` cards, 10pt radius
2. **44pt cell rows** — label left, value+chevron right, thin inset separators
3. **Text buttons, not filled** — blue text for actions, red for destructive. Filled buttons are rare
4. **Push/pop navigation** — new screen slides in from right (350ms), back slides right. Never modal for drill-down
5. **Nothing closes instantly** — every dismiss has a transition (slide, fade, or both)
6. **Haptic on every interaction** — light tap on press, medium on toggle, selection change on picker scroll

If any one of these is wrong, the whole thing feels "web-appy" instead of native.

## Color System

Map Telegram theme variables to iOS roles. The TG SDK handles dark/light automatically — never use `@media (prefers-color-scheme)`.

| iOS Role | Light | Dark | Telegram Variable |
|----------|-------|------|-------------------|
| Page background | `#F2F2F7` | `#000000` | `--tg-theme-secondary-bg-color` |
| Section background | `#FFFFFF` | `#1C1C1E` | `--tg-theme-section-bg-color` |
| Primary text | `#000000` | `#FFFFFF` | `--tg-theme-text-color` |
| Secondary text | `#8E8E93` | `#8E8E93` | `--tg-theme-hint-color` |
| Tint / link | `#007AFF` | `#0A84FF` | `--tg-theme-link-color` |
| Destructive | `#FF3B30` | `#FF453A` | `--tg-theme-destructive-text-color` |
| Separator | `rgba(60,60,67,0.12)` | `rgba(84,84,88,0.65)` | `--tg-theme-section-separator-color` |
| Header background | `#F2F2F7` | `#1C1C1E` | `--tg-theme-header-bg-color` |

Full CSS variable system with fallbacks -> `ios-css-tokens.md`

## Typography

iOS uses SF Pro with specific sizes, line-heights, and letter-spacing. In WebView, `system-ui` resolves to SF Pro on iOS, Roboto on Android.

| Role | Size | Line-height | Letter-spacing | Use for |
|------|------|-------------|----------------|---------|
| Large Title | 34px | 41px | 0.37px | Screen titles (rare in Settings) |
| Title 1 | 28px | 34px | 0.36px | — |
| Title 3 | 20px | 24px | 0.38px | Section-level headings |
| Headline | 17px | 22px | -0.41px | Bold cell labels |
| Body | 17px | 22px | -0.41px | Regular cell labels, input text |
| Subheadline | 15px | 20px | -0.24px | Secondary values in cells |
| Footnote | 13px | 18px | -0.08px | Section headers (UPPERCASE), captions |
| Caption 1 | 12px | 16px | 0pt | Timestamps, minor labels |
| Caption 2 | 11px | 13px | 0.07px | Badge text |

The negative letter-spacing on Body/Headline is what makes iOS text feel "tight" compared to web defaults. Missing it makes text look loose and web-like.

## Spacing Constants

| Constant | Value | Where |
|----------|-------|-------|
| Cell height | 44px | Standard cell row |
| Cell height (subtitle) | 56px | Cell with secondary line |
| Horizontal padding | 16px | Cell content padding |
| Section corner radius | 10px | insetGrouped sections |
| Section horizontal inset | 20px | Left/right margin of sections |
| Section vertical gap | 35px | Between sections |
| Separator thickness | 0.33px (3x Retina) / 0.5px (2x) | Inset separators |
| Separator left inset | 16px (no icon) / 52px (with icon) | From cell left edge |
| Section header bottom padding | 6px | Below UPPERCASE header text |
| Section footer top padding | 6px | Above footer text |

## Component Checklist

When building an iOS-style screen, verify each element against this list:

| Component | Key requirement | Common mistake |
|-----------|----------------|----------------|
| Page background | Gray (`secondary-bg-color`) | White background |
| Section | White card, 10px radius, 20px inset | No border-radius, full-width |
| Cell row | 44px height, chevron `>` for navigation | Too tall, missing chevron |
| Separator | 0.33-0.5px, inset from left | Full-width 1px borders |
| Text input | Inline in cell, right-aligned, no border | Separate input with border |
| Dropdown/picker | Drill-down push screen with checkmark | Native `<select>` |
| Toggle | 51x31px, green `#34C759` | Checkbox, or wrong size/color |
| Button | Blue text (action), red text (destructive) | Filled/rounded button |
| Section header | 13px UPPERCASE, hint color | Normal case, too large |
| Navigation | Push from right 350ms | Instant screen swap |
| Back | Slide right 350ms | Instant swap |
| Dismiss (sheet) | Slide down 300ms | Instant removal |
| Loading | Skeleton shimmer matching layout | Spinner only |
| Empty state | Centered icon + title + subtitle + action | "No data" text |
| Error text | 13px red below section | Red border on field |
| Pressed state | Gray bg on press, fade out 300ms | No feedback, or blue flash |

## Haptic Feedback Mapping

```javascript
const tg = Telegram.WebApp;

// Cell tap / button press
tg.HapticFeedback.impactOccurred("light");

// Toggle switch
tg.HapticFeedback.impactOccurred("medium");

// Picker selection change (each item scroll)
tg.HapticFeedback.selectionChanged();

// Destructive action (delete confirmation)
tg.HapticFeedback.impactOccurred("heavy");

// Save success
tg.HapticFeedback.notificationOccurred("success");

// Validation error
tg.HapticFeedback.notificationOccurred("error");

// Warning (unsaved changes)
tg.HapticFeedback.notificationOccurred("warning");
```

## Desktop Adaptation

On desktop (window > 440px), center the content and add subtle containment:

```css
@media (min-width: 441px) {
  .app-root {
    max-width: 440px;
    margin: 0 auto;
  }
}
```

440px is the widest iPhone screen (iPhone 16 Pro Max / iPhone 17 Pro Max in portrait). Wider than that is clearly desktop — constrain to mobile width for authentic feel.

## Anti-Patterns

| Anti-pattern | Why it breaks iOS feel | Fix |
|---|---|---|
| Native `<select>` for settings | iOS Settings uses drill-down screens, not pickers | Push screen with checkmark list |
| Filled buttons in forms | iOS forms use text buttons (blue/red text only) | `background: none; color: var(--link)` |
| `border: 1px solid` separators | Too thick, looks web-like | 0.33-0.5px height, inset from left |
| Instant screen transitions | iOS always animates (350ms push/pop) | CSS transform + cubic-bezier |
| Full-width sections | iOS insetGrouped has 20px horizontal inset | `margin: 0 20px` on sections |
| Red border on invalid input | iOS shows red text below section, no field border | Error text below section |
| Gray placeholder text in input | iOS inline inputs show "—" (em dash) as placeholder | `placeholder="—"` |
| Checkbox for on/off | iOS uses toggle switch, never checkbox | 51x31px toggle component |
| Modal/popup for sub-selection | iOS uses push navigation (slide from right) | Drill-down screen with back |
| `border-radius: 8px` | iOS uses exactly 10px (insetGrouped) | `border-radius: 10px` |
| White page background | iOS grouped style is always gray page + white cards | `secondary-bg-color` for page |
| Missing `-webkit-tap-highlight-color: transparent` | Blue flash on tap in WebView | Add to all tappable elements |

## Reference Files

Read these as needed — each contains production-ready code:

- `ios-css-tokens.md` — Complete CSS variable system, typography classes, color tokens
- `ios-components-tables.md` — Ready CSS+JS for all 12 components (grouped table, cell, input, toggle, sheet, buttons, toast, search, skeleton, empty state, error, badge)
- `ios-navigation.md` — Push/pop transitions, drill-down picker, screen stack, BackButton integration, edge swipe
- `ios-bottom-sheet.md` — Bottom sheet drag, swipe-to-delete, scroll behavior, haptic mapping, active/pressed states
- `ios-icons.md` — SVG icon specs, cell icon style (colored square bg), recommended icon sets, integration guide
