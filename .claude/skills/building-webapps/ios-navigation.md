# Navigation — iOS Push/Pop Transitions for Telegram Mini Apps

## Contents

- [Screen Stack Concept](#screen-stack-concept)
- [CSS for Push/Pop Animation](#css-for-pushpop-animation)

iOS Settings uses push/pop navigation for drill-down: tap a cell → new screen slides in from the right. Back button → screen slides back right. This replaces native `<select>` for picker-style selections and modals for sub-screens.

## Screen Stack Concept

A screen stack manages which screen is visible and handles transitions between them. Each push adds a screen on top, each pop removes it.

```
[Main Screen] → push → [City Picker] → push → [City Detail]
[Main Screen] ← pop  ← [City Picker] ← pop  ← [City Detail]
```

The stack integrates with Telegram's BackButton — show it when depth > 1, hide on root.

## CSS for Push/Pop Animation

```css
/* Screen container — holds all screens */
.ios-nav {
  position: relative;
  width: 100%;
  height: 100%;
  overflow: hidden;
}

/* Individual screen — full-size, positioned for sliding */
.ios-screen {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  overflow-y: auto;
  overscroll-behavior-y: contain;
  background: var(--ios-page-bg);
  will-change: transform;
}

/* Push animation: new screen enters from right */
.ios-screen--push-enter {
  transform: translateX(100%);
}

.ios-screen--push-enter-active {
  transform: translateX(0);
  transition: transform var(--ios-push-duration) var(--ios-push-easing);
}

/* Push animation: current screen moves left (parallax effect) */
.ios-screen--push-exit {
  transform: translateX(0);
}

.ios-screen--push-exit-active {
  transform: translateX(-30%);
  transition: transform var(--ios-push-duration) var(--ios-push-easing);
}

/* Pop animation: top screen exits to the right */
.ios-screen--pop-exit {
  transform: translateX(0);
}

.ios-screen--pop-exit-active {
  transform: translateX(100%);
  transition: transform var(--ios-push-duration) var(--ios-push-easing);
}

/* Pop animation: underlying screen comes back from left */
.ios-screen--pop-enter {
  transform: translateX(-30%);
}

.ios-screen--pop-enter-active {
  transform: translateX(0);
  transition: transform var(--ios-push-duration) var(--ios-push-easing);
}

/* Shadow on the entering screen edge (depth effect) */
.ios-screen--push-enter::before,
.ios-screen--pop-exit::before {
  content: "";
  position: absolute;
  top: 0;
  left: -20px;
  width: 20px;
  height: 100%;
  background: linear-gradient(to right, transparent, rgba(0, 0, 0, 0.05));
  pointer-events: none;
}

/* Dimming overlay on the screen being pushed back.
   iOS dims the background screen to ~7% opacity during push. */
.ios-screen--push-exit-active::after {
  content: "";
  position: absolute;
  inset: 0;
  background: rgba(0, 0, 0, 0.07);
  pointer-events: none;
  transition: opacity var(--ios-push-duration) var(--ios-push-easing);
}
```
