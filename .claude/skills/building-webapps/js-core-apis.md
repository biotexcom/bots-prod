# Core browser APIs worth knowing

## Contents

- [6. State Machine for UI state — enum + transition table](#6-state-machine-for-ui-state-enum-transition-table)
- [7. Event Bus for decoupled module communication](#7-event-bus-for-decoupled-module-communication)
- [8. ESM modules with direct imports — no barrel files](#8-esm-modules-with-direct-imports-no-barrel-files)
- [9. Reactive state via Proxy for auto-rendering](#9-reactive-state-via-proxy-for-auto-rendering)
- [10. `structuredClone()` for deep copies — not JSON round-trip](#10-structuredclone-for-deep-copies-not-json-round-trip)

## HIGH

### 6. State Machine for UI state — enum + transition table

Object-lookup dispatch, not nested if/else. The transition table IS the documentation:

```javascript
function createMachine(config) {
  let current = config.initial;

  return {
    get state() { return current; },
    can(event) { return event in (config.states[current]?.on ?? {}); },
    transition(event) {
      const dest = config.states[current]?.on?.[event];
      if (!dest) return current;
      const target = typeof dest === "string" ? dest : dest.target;
      config.states[current]?.exit?.();
      dest.action?.();
      config.states[target]?.enter?.();
      current = target;
      return current;
    },
  };
}

// Usage — form lifecycle
const form = createMachine({
  initial: "idle",
  states: {
    idle:       { on: { EDIT: "editing" } },
    editing:    { on: { SUBMIT: "saving", CANCEL: "idle" } },
    saving:     {
      enter() { showSpinner(); },
      exit()  { hideSpinner(); },
      on: { SUCCESS: "idle", ERROR: "error" },
    },
    error:      { on: { RETRY: "saving", CANCEL: "idle" } },
  },
});
```

**Don't**: Use FSM for <3 states — just if/else. Don't use a library for what 20 lines cover.

### 7. Event Bus for decoupled module communication

Functional pub-sub with Map + Set, returning unsubscribe handles:

```javascript
function createEventBus() {
  const listeners = new Map();
  return {
    on(event, handler) {
      if (!listeners.has(event)) listeners.set(event, new Set());
      listeners.get(event).add(handler);
      return () => listeners.get(event)?.delete(handler); // unsubscribe
    },
    once(event, handler) {
      const unsub = this.on(event, (...args) => { unsub(); handler(...args); });
      return unsub;
    },
    emit(event, ...args) {
      listeners.get(event)?.forEach(h => {
        try { h(...args); } catch (e) { console.error(`Event "${event}" handler error:`, e); }
      });
    },
  };
}
```

**Key details:**
- `Set` prevents duplicate handler registration
- `try/catch` per handler — one broken handler doesn't kill others
- Unsubscribe handle returned from `on()` — no need to keep handler reference
- No wildcard `*` — if you need it, add `listeners.get("*")?.forEach(h => h(event, ...args))`

**Don't**: Use event bus when two modules talk directly. Use for 3+ modules communicating.

### 8. ESM modules with direct imports — no barrel files

Barrel files (`index.js` re-exporting everything) defeat lazy loading and bloat bundles.
Atlassian reported 75% faster builds after removing barrels from Jira frontend:

```javascript
// BAD — barrel file, loads ALL components even if you need one
// js/components/index.js
export { FormField } from "./form-field.js";
export { Dropdown } from "./dropdown.js";
export { DatePicker } from "./date-picker.js";
import { FormField } from "./components/index.js";

// GOOD — direct imports, only loads what's needed
import { FormField } from "./components/form-field.js";
import { Dropdown } from "./components/dropdown.js";
```

**Module rules:**
- Always include `.js` extension in import paths — browsers require it
- Named exports over default — enables better tooling and grep-ability
- No side effects at module level — run initialization from an explicit `init()` function
- Use import maps for path aliases (Chrome 89+, Safari 16.4+):

```html
<script type="importmap">
{ "imports": { "app/": "./js/", "lib/": "./js/lib/" } }
</script>
<script type="module" src="./js/main.js"></script>
```

### 9. Reactive state via Proxy for auto-rendering

Proxy enables reactive state where the UI re-renders on any property change. The core
pattern behind Vue and Valtio, in 15 lines:

```javascript
function reactive(initial, onChange) {
  return new Proxy(initial, {
    set(target, prop, value) {
      if (target[prop] === value) return true; // skip no-op
      target[prop] = value;
      onChange(prop, value);
      return true;
    },
  });
}

// Usage
const state = reactive({ name: "", city: "", loading: false }, (prop) => {
  renderField(prop, state[prop]);
});

state.name = "Alice"; // triggers renderField("name", "Alice")
state.loading = true;  // triggers renderField("loading", true)
```

**Support:** `Proxy` since Chrome 49, Safari 10. Universal in Telegram WebView.

**Don't**: Add deep reactivity (nested Proxy) unless you genuinely have nested state. Flat
state with explicit `state.nested = { ...state.nested, field: value }` is simpler to debug.

### 10. `structuredClone()` for deep copies — not JSON round-trip

```javascript
// BAD — loses Date objects, undefined values, fails on circular refs
const clone = JSON.parse(JSON.stringify(original));

// GOOD — preserves Date, Map, Set, RegExp, ArrayBuffer, circular refs
const clone = structuredClone(original);
```

Cannot clone: functions, DOM nodes, Error objects, Proxy. For form state — works perfectly.

**Support:** Chrome 98+, Safari 15.4+, Firefox 94+. Safe in Telegram WebView.
