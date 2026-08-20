---
name: building-webapps
description: "Vanilla-JS Telegram Mini App front-end, split into parts. Use when writing or reviewing webapp/ code: native iOS Settings look — grouped tables, cells, drill-down pickers, bottom sheets, toggles and toasts (ios-telegram-style); layout thrashing, event delegation, DocumentFragment, virtual scroll and WebView memory leaks (js-performance); inputmode keyboards, touch targets, the Constraint Validation API and the iOS keyboard covering inputs (mobile-form-ux); modern ESM, fetch, AbortController, WeakRef and WebView constraints (vanilla-js-modern); folder structure, state store, API layer, component lifecycle and hash routing (webapp-architecture); design tokens, safe-area insets, 100vh, theme variables and WebView CSS gotchas (webapp-styles); and DevTools setup plus the manual test checklist (webapp-testing). Use it even when the request sounds like plain HTML, CSS or JavaScript and never mentions Telegram — one wrong inputmode or a 100vh breaks the app on a real phone while looking fine on desktop."
---

# Building Webapps

A router, not a reference. Every part below is ≤250 lines and stands alone: open the ONE
its routing line names, not the group. Parts are terminal — none links to another.

Find a topic fast: `grep -il "<concept>" .claude/skills/building-webapps/*.md`

The BOT half of a Mini App — `answerWebAppQuery`, menu buttons, initData validation
server-side — lives in `building-telegram-bots`, not here.

## Parts

### Project shape

- [architecture.md](architecture.md) — open when starting or reorganising a Mini App: folder structure, the API→state→UI direction, what goes where
- [architecture-component-pattern.md](architecture-component-pattern.md) — open when writing a component: the mount/destroy contract and a basic component
- [architecture-screen-components.md](architecture-screen-components.md) — open when a component is a whole screen: screen components, key principles, a worked select
- [architecture-state-management.md](architecture-state-management.md) — open when state outgrows a variable: the reactive store and the event bus, frameworkless
- [architecture-routing.md](architecture-routing.md) — open when adding screens: hash routing and BackButton integration

### JavaScript

- [js.md](js.md) — open when writing modern vanilla JS: the platform baseline and the CRITICAL rules for WebView code
- [js-core-apis.md](js-core-apis.md) — open when reaching for a browser API worth knowing well
- [js-optional-apis.md](js-optional-apis.md) — open when weighing a nice-to-have API: the optional set, the anti-pattern table, the decision framework
- [js-async-and-fetch.md](js-async-and-fetch.md) — open when calling the backend: fetch with timeout and AbortController
- [js-retry-and-polling.md](js-retry-and-polling.md) — open when a call must survive a flaky network: retry, promise patterns, async form submit, polling
- [js-memory-management.md](js-memory-management.md) — open when the app grows heavy over time: the five leak categories
- [js-cleanup-pattern.md](js-cleanup-pattern.md) — open when tearing a screen down: the complete cleanup pattern, WeakRef caches, leak detection
- [js-telegram-webview-constraints.md](js-telegram-webview-constraints.md) — open when code behaves differently inside Telegram: initialization order, theme variables, viewport and scroll
- [js-telegram-webview-apis.md](js-telegram-webview-apis.md) — open when using the WebView's own surfaces: data transmission, storage, navigation buttons, haptics, debugging, version checks
- [js-compatibility-table.md](js-compatibility-table.md) — open to check whether a JS feature is safe on the WebViews we support

### Performance

- [js-perf.md](js-perf.md) — open when the UI janks: layout thrashing, event delegation, DocumentFragment, animating only composite properties
- [js-perf-scheduling.md](js-perf-scheduling.md) — open when work must yield to the UI: passive listeners, IntersectionObserver, requestIdleCallback, background timers
- [js-perf-render-pipeline.md](js-perf-render-pipeline.md) — open when you need to know WHY something is slow: layout/paint/composite triggers, forced-layout APIs, rAF patterns
- [js-perf-list-optimization.md](js-perf-list-optimization.md) — open when a list is long: when virtual scroll is warranted, and CSS containment
- [js-perf-scroll-and-images.md](js-perf-scroll-and-images.md) — open when scrolling or images are the bottleneck: content-visibility, scroll handlers, image optimization
- [js-perf-memory-management.md](js-perf-memory-management.md) — open when the WebView runs out of memory: its limits, common leak patterns, AbortController cleanup, image memory

### Forms

- [forms.md](forms.md) — open when building a form: the right keyboard per field, touch targets, semantic structure, native select
- [forms-input-attributes.md](forms-input-attributes.md) — open for the exact attribute to use: inputmode, autocomplete, enterkeyhint values per field type
- [forms-validation-api.md](forms-validation-api.md) — open when validating without a library: the Constraint Validation API and its CSS pseudo-classes
- [forms-validation-display.md](forms-validation-display.md) — open when deciding WHEN and HOW to show an error: timing, display patterns, custom business rules
- [forms-validation-and-submit.md](forms-validation-and-submit.md) — open when wiring submission: blur-time validation, error CSS, submitting via fetch instead of form.action
- [forms-keyboard.md](forms-keyboard.md) — open when the iOS keyboard covers the field: keyboard detection and the covering problem
- [forms-focus-and-scroll.md](forms-focus-and-scroll.md) — open when focus jumps or the page scrolls wrongly: focus management, scroll behaviour, preventing body scroll

### iOS look and feel

- [ios.md](ios.md) — open before styling anything native-looking: what the iOS Settings look actually requires
- [ios-css-tokens.md](ios-css-tokens.md) — open when setting up the stylesheet: base setup and typography classes
- [ios-css-page-and-dark-mode.md](ios-css-page-and-dark-mode.md) — open when the page chrome or dark mode looks off, or when adapting to desktop
- [ios-components-tables.md](ios-components-tables.md) — open when building a grouped (insetGrouped) table
- [ios-components-cell-row.md](ios-components-cell-row.md) — open when building a 44pt cell row with chevrons
- [ios-components-inputs.md](ios-components-inputs.md) — open when building an inline text-input row or a toggle switch
- [ios-components-buttons-and-headers.md](ios-components-buttons-and-headers.md) — open when building action buttons, section headers/footers or a toast
- [ios-components-search.md](ios-components-search.md) — open when building the search bar
- [ios-components-states.md](ios-components-states.md) — open when a screen must show loading, empty, invalid or a badge
- [ios-icons.md](ios-icons.md) — open when you need an SF-Symbols-style icon
- [ios-navigation.md](ios-navigation.md) — open when screens must push and pop: the screen-stack concept and its CSS animation
- [ios-screen-stack.md](ios-screen-stack.md) — open when implementing that stack in JavaScript
- [ios-drill-down-picker.md](ios-drill-down-picker.md) — open when replacing a native select with a drill-down picker
- [ios-navigation-bar-and-back.md](ios-navigation-bar-and-back.md) — open when wiring the nav bar, edge-swipe back, or Telegram's own BackButton
- [ios-bottom-sheet.md](ios-bottom-sheet.md) — open when building a bottom sheet with drag gestures
- [ios-swipe-and-press.md](ios-swipe-and-press.md) — open when adding swipe-to-delete or pressed states
- [ios-pull-to-refresh.md](ios-pull-to-refresh.md) — open when adding pull-to-refresh, haptics, or fixing scroll feel

### Styles

- [styles.md](styles.md) — open when writing CSS for the Mini App: design tokens, viewport height, safe areas, scroll control, touch targets, the iOS keyboard
- [styles-typography-and-effects.md](styles-typography-and-effects.md) — open for the font stack, the type scale, animation performance, retina borders and the CSS anti-patterns
- [styles-telegram-css-variables.md](styles-telegram-css-variables.md) — open when theming from Telegram: every theme CSS variable and its fallback
- [styles-component-patterns.md](styles-component-patterns.md) — open for ready CSS: app skeleton, card/section, form input
- [styles-buttons-and-bars.md](styles-buttons-and-bars.md) — open for ready CSS: buttons, bottom bar, bottom sheet/modal
- [styles-lists-and-tokens.md](styles-lists-and-tokens.md) — open for ready CSS: lists/cells, section headers, separators, toasts, and the spacing/typography tokens
- [styles-webview-gotchas.md](styles-webview-gotchas.md) — open when CSS behaves wrongly in the WebView: keyboard overlay, scroll-to-close, position:fixed flicker
- [styles-webview-viewport.md](styles-webview-viewport.md) — open when the viewport itself misbehaves: safe-area insets returning 0, overscroll, input zoom, 100vh, fullscreen

### Testing

- [webapp-testing.md](webapp-testing.md) — open when you need to verify a Mini App: what can be checked statically and what cannot
- [webapp-testing-devtools-setup.md](webapp-testing-devtools-setup.md) — open when you need a debugger inside Telegram: DevTools and Eruda setup
- [webapp-testing-checklist.md](webapp-testing-checklist.md) — open before shipping: the manual test checklist
