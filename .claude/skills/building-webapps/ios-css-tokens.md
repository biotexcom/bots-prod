# CSS Tokens — iOS Design System for Telegram Mini Apps

## Contents

- [Base Setup](#base-setup)
- [Typography Classes](#typography-classes)

## Base Setup

```css
:root {
  /* === Page & Section Colors === */
  --ios-page-bg: var(--tg-theme-secondary-bg-color, #f2f2f7);
  --ios-section-bg: var(--tg-theme-section-bg-color, #ffffff);
  --ios-header-bg: var(--tg-theme-header-bg-color, #f2f2f7);

  /* === Text Colors === */
  --ios-text-primary: var(--tg-theme-text-color, #000000);
  --ios-text-secondary: var(--tg-theme-hint-color, #8e8e93);
  --ios-text-tertiary: var(--tg-theme-hint-color, #8e8e93);
  /* iOS secondaryLabel: rgba(60,60,67,0.6) light / rgba(235,235,245,0.6) dark */
  /* iOS tertiaryLabel:  rgba(60,60,67,0.3) light / rgba(235,235,245,0.3) dark */

  /* === Tint Colors === */
  --ios-tint: var(--tg-theme-link-color, #007aff);
  --ios-destructive: var(--tg-theme-destructive-text-color, #ff3b30);
  --ios-green: #34c759; /* light mode; dark mode is #30d158 */

  /* === Separator === */
  /* iOS native: rgba(60,60,67,0.29) light / rgba(84,84,88,0.6) dark
     TG var overrides with theme-appropriate value when available */
  --ios-separator: var(--tg-theme-section-separator-color, rgba(60, 60, 67, 0.29));

  /* === Separator thickness (Retina-aware) === */
  --ios-separator-height: 0.5px;

  /* === Spacing === */
  --ios-cell-height: 44px;
  --ios-cell-height-subtitle: 56px;
  --ios-cell-padding-h: 16px;
  --ios-section-radius: 10px;
  --ios-section-inset: 20px;
  --ios-section-gap: 35px;
  --ios-separator-inset: 16px;
  --ios-separator-inset-icon: 52px;
  --ios-section-header-padding-bottom: 6px;
  --ios-section-footer-padding-top: 6px;

  /* === Toggle === */
  --ios-toggle-width: 51px;
  --ios-toggle-height: 31px;
  --ios-toggle-on: var(--ios-green);
  --ios-toggle-off: rgba(120, 120, 128, 0.16);

  /* === Pressed / Active === */
  --ios-pressed-bg: rgba(0, 0, 0, 0.05);
  --ios-pressed-duration: 300ms;

  /* === Transitions === */
  /* iOS uses spring animations (stiffness:1000, damping:500, mass:3).
     The spring settles at ~500ms, but perceptual completion is ~350ms.
     Use 350ms for snappy CSS feel or 500ms for spring-accurate timing. */
  --ios-push-duration: 350ms;
  --ios-push-easing: cubic-bezier(0.2, 0.9, 0.3, 1);
  --ios-spring-easing: cubic-bezier(0.23, 1, 0.32, 1); /* interactive gesture spring */
  --ios-keyboard-easing: cubic-bezier(0.17, 0.59, 0.4, 0.77); /* iOS keyboard curve */
  --ios-keyboard-duration: 250ms;
  --ios-sheet-duration: 300ms;
  --ios-sheet-easing: ease;
  --ios-fade-duration: 200ms;
  --ios-alert-duration: 250ms;
  --ios-toggle-duration: 200ms;

  /* === Overlay === */
  --ios-overlay: rgba(0, 0, 0, 0.4);

  /* === Search === */
  --ios-search-bg: rgba(118, 118, 128, 0.12);
  --ios-search-height: 36px;
  --ios-search-radius: 10px;

  /* === Desktop constraint === */
  --ios-max-width: 440px;
}

/* 3x Retina displays: use 0.33px separators */
@media (min-resolution: 3dppx) {
  :root {
    --ios-separator-height: 0.33px;
  }
}

/* 1x displays: use 1px separators */
@media (max-resolution: 1dppx) {
  :root {
    --ios-separator-height: 1px;
  }
}
```

## Typography Classes

```css
/* Font stack — SF Pro on iOS, Roboto on Android, system on others */
body {
  font-family: system-ui, -apple-system, BlinkMacSystemFont, "Roboto",
               "Helvetica Neue", sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

.ios-large-title {
  font-size: 34px;
  line-height: 41px;
  letter-spacing: 0.37px;
  font-weight: 700;
}

.ios-title1 {
  font-size: 28px;
  line-height: 34px;
  letter-spacing: 0.36px;
  font-weight: 700;
}

.ios-title2 {
  font-size: 22px;
  line-height: 28px;
  letter-spacing: 0.35px;
  font-weight: 700;
}

.ios-title3 {
  font-size: 20px;
  line-height: 24px;
  letter-spacing: 0.38px;
  font-weight: 600;
}

.ios-headline {
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  font-weight: 600;
}

.ios-body {
  font-size: 17px;
  line-height: 22px;
  letter-spacing: -0.41px;
  font-weight: 400;
}

.ios-callout {
  font-size: 16px;
  line-height: 21px;
  letter-spacing: -0.32px;
  font-weight: 400;
}

.ios-subheadline {
  font-size: 15px;
  line-height: 20px;
  letter-spacing: -0.24px;
  font-weight: 400;
}

.ios-footnote {
  font-size: 13px;
  line-height: 18px;
  letter-spacing: -0.08px;
  font-weight: 400;
}

.ios-caption1 {
  font-size: 12px;
  line-height: 16px;
  letter-spacing: 0;
  font-weight: 400;
}

.ios-caption2 {
  font-size: 11px;
  line-height: 13px;
  letter-spacing: 0.07px;
  font-weight: 400;
}
```
