# Manual Testing Checklist for Telegram Mini Apps

## Contents

- [1. Lifecycle](#1-lifecycle)
- [2. Forms & Input](#2-forms-input)
- [3. Telegram SDK Integration](#3-telegram-sdk-integration)
- [4. Theme & Visual](#4-theme-visual)
- [5. Navigation (multi-screen apps)](#5-navigation-multi-screen-apps)
- [6. Error Handling](#6-error-handling)
- [7. Performance (test on low-end Android)](#7-performance-test-on-low-end-android)
- [8. Cross-Platform Check](#8-cross-platform-check)
- [Quick smoke test (2 minutes)](#quick-smoke-test-2-minutes)
- [When to test on which platform](#when-to-test-on-which-platform)

Use this checklist after every significant code change. Test on **at least one real phone** (iOS or Android) — Desktop is not sufficient.

---

## 1. Lifecycle

- [ ] **Loading placeholder disappears quickly** — `ready()` is called before any async work. No 1-2 second blank screen
- [ ] **App fills full height** — `expand()` is called. App isn't stuck in half-screen mode
- [ ] **No white flash on open** — SDK script loads before app script, `ready()` called immediately
- [ ] **Vertical swipes disabled** — scroll down doesn't trigger "close app" gesture (if `disableVerticalSwipes()` is used)
- [ ] **App works if reopened** — close and reopen via the same button/link. No stale state, no blank screen

## 2. Forms & Input

- [ ] **Correct keyboard per field** — phone: phone pad, age: number pad, name: standard QWERTY, email: keyboard with @
- [ ] **Font size >= 16px on inputs** — no iOS zoom on focus
- [ ] **Touch targets >= 44px** — inputs, buttons, and checkboxes are easy to tap
- [ ] **Keyboard doesn't cover input** — bottom fields visible when keyboard is open (scrollIntoView working)
- [ ] **"Next" keyboard button** — moves to next field (enterkeyhint="next")
- [ ] **"Done" keyboard button** — on last field, closes keyboard or submits
- [ ] **Validation shows inline errors** — no browser tooltips, errors appear below fields
- [ ] **Validation on blur** — errors don't show while still typing, only after leaving field
- [ ] **First invalid field focused on submit** — user sees which field needs fixing
- [ ] **Native select for dropdowns** — opens iOS wheel / Android picker, not custom JS dropdown
- [ ] **Form submits via fetch** — no page navigation, no form action redirect

## 3. Telegram SDK Integration

- [ ] **MainButton shows and works** — text is correct, click handler fires once (not multiple times)
- [ ] **MainButton progress spinner** — shows during save, hides on success/error
- [ ] **BackButton shows when navigating** — appears when screen has somewhere to go back to
- [ ] **BackButton hides at root** — hidden when on the first/only screen
- [ ] **BackButton navigates back** — returns to previous screen, not just closes app
- [ ] **HapticFeedback fires** — success vibration on save, error vibration on validation fail
- [ ] **showAlert for errors** — uses Telegram native alert, not browser `alert()`
- [ ] **initData sent to server** — API calls include `Authorization: tma {initData}` header
- [ ] **401 handling** — shows "session expired" alert and closes app on auth failure

## 4. Theme & Visual

- [ ] **Light theme looks correct** — text readable, contrast sufficient
- [ ] **Dark theme looks correct** — switch Telegram to dark mode, reopen Mini App. Colors adapt via `--tg-theme-*` variables
- [ ] **No hardcoded colors** — all colors from Telegram theme variables or with fallbacks
- [ ] **Safe area respected** — content not hidden behind notch (iPhone) or system nav bar (Android)
- [ ] **Viewport height correct** — uses `--tg-viewport-stable-height`, not `100vh`

## 5. Navigation (multi-screen apps)

- [ ] **Screen transitions work** — navigate forward and back between screens
- [ ] **No memory leak on transition** — old screen's destroy() cleans up listeners, timers, subscriptions
- [ ] **Back to previous screen** — data is not lost (or is re-fetched correctly)
- [ ] **URL hash updates** — for debugging, hash reflects current screen

## 6. Error Handling

- [ ] **Network error shown** — disconnect WiFi, tap save. User sees an error message, not blank screen
- [ ] **API error shown** — server returns 500. User sees a meaningful message
- [ ] **Error logging works** — unhandled errors sent to backend (check server logs)
- [ ] **App doesn't crash silently** — no white screen after any user action

## 7. Performance (test on low-end Android)

- [ ] **Scroll is smooth** — no jank when scrolling a list or form
- [ ] **Animations are smooth** — slide/fade transitions at 60fps
- [ ] **No layout thrashing** — check DevTools Performance tab for forced reflow warnings
- [ ] **No memory growth** — navigate between screens 10 times, check memory doesn't grow steadily (DevTools Memory tab)

## 8. Cross-Platform Check

| Check | iOS | Android | Desktop |
|-------|-----|---------|---------|
| App opens | | | |
| Form fills correctly | | | |
| Keyboard works | | | |
| Save succeeds | | | |
| Theme switches | | | |
| BackButton works | | | |
| No console errors | | | |

---

## Quick smoke test (2 minutes)

If you're short on time, test just these on a real phone:

1. Open app — no blank screen, fills full height
2. Tap an input — correct keyboard, field visible above keyboard
3. Fill and save — MainButton works, data saves, app closes
4. Reopen — no stale data

If these 4 pass, you've caught the most common bugs. The full checklist catches the long tail.

---

## When to test on which platform

| Situation | Platforms to test |
|-----------|------------------|
| CSS/layout change | iOS + Android (Desktop is Chromium, rarely different) |
| Form/input change | iOS (keyboard and scroll differ most from Desktop) |
| Telegram SDK change | All 3 (MainButton, BackButton behavior varies) |
| Performance work | Android (low-end device reveals jank that Desktop hides) |
| New feature | All 3 for first release, then iOS + Android for iterations |
| Bug fix | The platform the bug was reported on + iOS (most fragile) |
