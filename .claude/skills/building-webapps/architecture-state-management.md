# State Management

## Contents

- [Proxy-Based Reactive Store](#proxy-based-reactive-store)
- [State slices (one store per domain)](#state-slices-one-store-per-domain)
- [Subscribing from UI](#subscribing-from-ui)
- [When you DON'T need a store](#when-you-dont-need-a-store)
- [Event bus (alternative to Proxy store)](#event-bus-alternative-to-proxy-store)

## Proxy-Based Reactive Store

A minimal reactive store using `Proxy`. When a property changes, all subscribers are notified. No framework, no library — just a Proxy and a Set of callbacks.

```javascript
// src/state/store.js

export function createStore(initialState) {
  const subscribers = new Set();
  let notifyScheduled = false;

  const state = new Proxy({ ...initialState }, {
    set(target, key, value) {
      if (target[key] === value) return true; // no change, skip
      target[key] = value;
      scheduleNotify();
      return true;
    },
  });

  function scheduleNotify() {
    // Batch: multiple property changes in one sync block → one notification
    if (notifyScheduled) return;
    notifyScheduled = true;
    queueMicrotask(() => {
      notifyScheduled = false;
      for (const fn of subscribers) fn(state);
    });
  }

  function subscribe(fn) {
    subscribers.add(fn);
    return () => subscribers.delete(fn); // returns unsubscribe function
  }

  return { state, subscribe };
}
```

### Why queueMicrotask for batching

Without batching, setting 3 properties triggers 3 notifications:
```javascript
state.name = "John";   // notify
state.loading = false;  // notify
state.error = null;     // notify
```

With `queueMicrotask`, all 3 changes happen synchronously, then ONE notification fires after the current microtask completes. This prevents unnecessary re-renders.

---

## State slices (one store per domain)

Don't put everything in one global store. Create separate stores for separate concerns:

```javascript
// src/state/contact.js
import { createStore } from "./store.js";
import * as api from "../api/contacts.js";

const { state, subscribe } = createStore({
  contact: null,
  loading: false,
  saving: false,
  error: null,
});

// Actions — the only way to change state
async function load(contactId) {
  state.loading = true;
  state.error = null;
  try {
    state.contact = await api.getContact(contactId);
  } catch (err) {
    state.error = err.message;
  } finally {
    state.loading = false;
  }
}

async function save(contactId, data) {
  state.saving = true;
  state.error = null;
  try {
    state.contact = await api.updateContact(contactId, data);
  } catch (err) {
    state.error = err.message;
    throw err; // re-throw so the screen can show alert
  } finally {
    state.saving = false;
  }
}

export const contactState = {
  get contact() { return state.contact; },
  get loading() { return state.loading; },
  get saving() { return state.saving; },
  get error() { return state.error; },
  subscribe,
  load,
  save,
};
```

### Why expose getters, not the Proxy directly

Exposing `state` directly lets any module do `state.contact = null` — bypassing actions. The getter pattern enforces that only actions mutate state, same as how Python services mediate between handlers and repositories.

---

## Subscribing from UI

```javascript
// In a screen component
const unsubscribe = contactState.subscribe((state) => {
  if (state.loading) {
    showLoadingSpinner();
  } else if (state.error) {
    showError(state.error);
  } else if (state.contact) {
    populateForm(state.contact);
  }
});

// In destroy():
unsubscribe();
```

The subscribe callback receives the entire state. The component decides what changed and what to re-render. For a simple form, this is just "populate fields when data arrives" — no diffing needed.

---

## When you DON'T need a store

For Phase 74 (single-screen contact edit form), a full reactive store is overkill. The data flow is:

1. Load contact data on mount → populate form
2. User edits fields
3. User taps Save → read form values → POST to API → close

There's no shared state between screens, no real-time updates, no complex UI reactions. A simpler approach:

```javascript
// Direct approach for single-screen apps
let contact = null;

async function init(contactId) {
  contact = await api.getContact(contactId);
  populateForm(contact);
}

async function save(contactId) {
  const data = readFormValues();
  await api.updateContact(contactId, data);
}
```

Use the store pattern when:
- Multiple screens need the same data
- UI needs to react to background data changes
- You have loading/error/success states that multiple components display
- The app stays open long enough for state to change

---

## Event bus (alternative to Proxy store)

For cross-module communication that doesn't fit into state (e.g., "keyboard opened", "screen transitioned"):

```javascript
// src/utils/events.js
const listeners = new Map();

export function on(event, fn) {
  if (!listeners.has(event)) listeners.set(event, new Set());
  listeners.get(event).add(fn);
  return () => listeners.get(event)?.delete(fn);
}

export function emit(event, data) {
  for (const fn of listeners.get(event) ?? []) fn(data);
}
```

Use sparingly. Events are hard to trace and debug. Prefer direct function calls for most communication. Events are appropriate for truly decoupled concerns: analytics, logging, global UI state (keyboard open/close).
