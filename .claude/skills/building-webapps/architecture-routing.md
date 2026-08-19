# Routing & Screen Navigation

## Contents

- [Hash-Based Router](#hash-based-router)
- [Key design decisions](#key-design-decisions)
- [Passing params between screens](#passing-params-between-screens)
- [Screen registration](#screen-registration)
- [Replace navigation (no back history)](#replace-navigation-no-back-history)
- [For single-screen apps (Phase 74)](#for-single-screen-apps-phase-74)
- [Multi-screen flow example](#multi-screen-flow-example)

## Hash-Based Router

Hash routing (`#edit`, `#loading`) works in all WebViews without server configuration. The hash changes don't trigger page reloads, and the browser fires `hashchange` events. Telegram's BackButton integrates naturally with a screen stack.

```javascript
// src/router.js

export function createRouter(container, screens) {
  const tg = window.Telegram.WebApp;
  const stack = [];    // screen history for back navigation
  let current = null;  // { name, instance, params }

  function navigate(name, params = {}) {
    const screenFactory = screens[name];
    if (!screenFactory) {
      console.error(`Unknown screen: ${name}`);
      return;
    }

    // Destroy current screen
    if (current) {
      current.instance.destroy();
      container.removeChild(current.instance.el);

      // Push to stack for back navigation (unless replacing)
      if (!params._replace) {
        stack.push({ name: current.name, params: current.params });
      }
    }

    // Create and mount new screen
    const instance = screenFactory(params);
    container.appendChild(instance.el);
    current = { name, instance, params };

    // Update hash (for debugging, not for routing)
    location.hash = name;

    // Show/hide BackButton based on stack depth
    updateBackButton();
  }

  function back() {
    if (stack.length === 0) {
      tg.close(); // nothing to go back to — close the app
      return;
    }
    const prev = stack.pop();

    // Destroy current
    if (current) {
      current.instance.destroy();
      container.removeChild(current.instance.el);
    }

    // Restore previous screen (recreate it — simpler than caching)
    const instance = screens[prev.name](prev.params);
    container.appendChild(instance.el);
    current = { name: prev.name, instance, params: prev.params };

    location.hash = prev.name;
    updateBackButton();
  }

  function updateBackButton() {
    if (stack.length > 0) {
      tg.BackButton.show();
    } else {
      tg.BackButton.hide();
    }
  }

  // BackButton click handler
  function onBackButton() {
    back();
  }
  tg.BackButton.onClick(onBackButton);

  function destroy() {
    tg.BackButton.offClick(onBackButton);
    tg.BackButton.hide();
    if (current) {
      current.instance.destroy();
    }
  }

  return { navigate, back, destroy };
}
```

---

## Key design decisions

### Why recreate screens on back() instead of caching?

Caching (keeping the old screen's DOM hidden) is tempting but creates problems:
- Memory: two screens' worth of DOM + listeners in memory
- Stale data: the form may have outdated data if the user edited something
- Listener conflicts: two screens both trying to set MainButton text

Recreating is simpler. For a CRM form app, the data fetch on creation takes <100ms — no perceivable delay. The screen factory receives the same params, so it reconstructs identically.

### Why hash-based, not History API?

Hash routing (`location.hash = "edit"`) works without server-side configuration. History API (`pushState`) requires the server to serve index.html for every route path — otherwise refreshing the page gives a 404. Since Telegram Mini Apps are often served by a simple static file server (Caddy, nginx), hash routing avoids configuration headaches.

The hash is mostly for debugging (you can see which screen is active in the URL). The actual navigation is driven by the `navigate()` / `back()` calls in JS.

### Why BackButton closes the app when stack is empty?

In Telegram Mini Apps, BackButton at the top-left is the standard "go back" control. When there's nowhere to go back to, closing the app is the expected behavior — same as what happens when BackButton is hidden and the user taps the system back gesture (Android) or swipes back (iOS).

---

## Passing params between screens

```javascript
// From one screen to another
router.navigate("edit", { contactId: 123 });

// The screen receives params in its factory function
export function editScreen({ contactId }) {
  // contactId = 123
}
```

Params are plain objects. Don't pass DOM elements, Promises, or callbacks — pass IDs and let the screen fetch its own data. This keeps screens independent and recreatable.

---

## Screen registration

```javascript
// app.js
import { editScreen } from "./src/ui/screens/edit.js";
import { loadingScreen } from "./src/ui/screens/loading.js";
import { successScreen } from "./src/ui/screens/success.js";

const router = createRouter(document.getElementById("app"), {
  edit: editScreen,
  loading: loadingScreen,
  success: successScreen,
});
```

Each screen is registered by name. The router imports are centralized in app.js — adding a new screen is one import + one object key.

---

## Replace navigation (no back history)

Sometimes you want to navigate without adding to the back stack (e.g., replacing "loading" with "edit" after data is fetched):

```javascript
// _replace: true — doesn't push current screen to back stack
router.navigate("edit", { contactId: 123, _replace: true });
```

This is useful for:
- Loading → Edit (user shouldn't go "back" to a loading screen)
- Success → Close (no need for success screen in back stack)

---

## For single-screen apps (Phase 74)

If your Mini App has only one screen (contact edit form), you don't need a router at all:

```javascript
// app.js — simplified, no router
import { editScreen } from "./src/ui/screens/edit.js";

const tg = window.Telegram.WebApp;
tg.ready();
tg.expand();

const contactId = tg.initDataUnsafe.start_param;
const app = document.getElementById("app");
const screen = editScreen({ contactId });
app.appendChild(screen.el);

// Cleanup on close (optional — app is closing anyway)
// screen.destroy();
```

Add the router when you need a second screen. The screen component pattern (factory + destroy) works the same with or without a router.

---

## Multi-screen flow example

A CRM Mini App with edit + photo upload:

```
Open app → Loading screen
  ↓ (data fetched)
Loading → Edit screen (replace, no back)
  ↓ (user taps "Upload Photo" button)
Edit → Photo screen (push to stack, BackButton appears)
  ↓ (user taps Back)
Photo → Edit screen (pop from stack, BackButton hidden)
  ↓ (user taps Save)
Edit → close app
```

```javascript
// In edit screen:
function onUploadPhoto() {
  router.navigate("photo", { contactId });
}

// In photo screen:
function onPhotoSaved(photoUrl) {
  // Go back to edit with updated data
  router.back();
}
```
