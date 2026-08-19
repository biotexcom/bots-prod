# Vanilla JS Architecture for Telegram Mini Apps

## Contents

- [Project structure](#project-structure)
- [Data flow: API → State → UI](#data-flow-api-state-ui)
- [Entry point: index.html](#entry-point-indexhtml)
- [Boot: app.js](#boot-appjs)
- [API client: src/api/client.js](#api-client-srcapiclientjs)
- [Config: src/config.js](#config-srcconfigjs)
- [File size rule: <200 lines per file](#file-size-rule-200-lines-per-file)
- [When to use each layer](#when-to-use-each-layer)
- [Detailed references](#detailed-references)

No frameworks. No build tools. Pure ESM modules served directly by the web server. This architecture scales from a single-screen form to a 5+ screen CRM app while keeping every file under 200 lines.

The design mirrors the Python backend's layered architecture (services → repositories → handlers) but adapted for frontend: **API → State → UI**. Data flows down, events flow up.

For component patterns and lifecycle -> `architecture-component-pattern.md`
For state management implementation -> `architecture-state-management.md`
For router and screen navigation -> `architecture-routing.md`

## Project structure

```
webapp/
├── index.html              # Entry point — loads app.js as ESM module
├── app.js                  # Boot: init Telegram SDK, router, mount first screen
├── src/
│   ├── api/
│   │   ├── client.js       # fetch wrapper with initData auth, error handling, retry
│   │   └── contacts.js     # Contact API: getContact(id), updateContact(id, data)
│   ├── state/
│   │   ├── store.js        # Reactive store factory (Proxy-based)
│   │   └── contact.js      # Contact state: current contact, loading, errors
│   ├── ui/
│   │   ├── screens/
│   │   │   ├── edit.js     # Edit contact screen (form)
│   │   │   └── loading.js  # Loading screen (shown during data fetch)
│   │   └── components/
│   │       ├── field.js    # Form field component (label + input + error)
│   │       └── select.js   # Dropdown component (native <select> wrapper)
│   ├── router.js           # Hash-based router with screen stack
│   └── config.js           # Environment config (API URL, debug flag)
├── css/
│   ├── base.css            # Reset, theme vars, typography
│   ├── form.css            # Form-specific styles
│   └── components.css      # Component styles
└── assets/                 # Icons, images if any
```

**Why this structure:**
- **api/** — network boundary. Only these files use `fetch()`. Everything else gets data through state
- **state/** — single source of truth. UI reads state, API calls update state. No direct API→UI coupling
- **ui/screens/** — one file per screen. Each screen is a function that returns `{ el, destroy }`. Router mounts/destroys screens
- **ui/components/** — reusable UI pieces (form fields, buttons). Smaller than screens, used across screens
- **config.js** — environment detection, no hardcoded URLs in other files

## Data flow: API → State → UI

```
User taps "Save"
    → UI calls state action: contactState.save(formData)
        → State calls API: api.updateContact(id, formData)
            → API does fetch() with initData auth
            → API returns result or throws
        → State updates: store.contact = result, store.saving = false
    → UI re-renders because it subscribed to state changes
```

**The golden rule: UI never calls API directly.** State is the mediator. This means:
- Swapping the API (mock for testing, different backend) doesn't touch UI code
- Multiple UI components can react to the same state change
- Loading/error states live in one place (state), not scattered across UI functions

## Entry point: index.html

```html
<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <link rel="stylesheet" href="css/base.css">
  <link rel="stylesheet" href="css/form.css">
  <link rel="stylesheet" href="css/components.css">
  <script src="https://telegram.org/js/telegram-web-app.js"></script>
</head>
<body>
  <div id="app"></div>
  <script type="module" src="app.js"></script>
</body>
</html>
```

**Key decisions:**
- `type="module"` — enables ESM imports, deferred by default (no need for `defer`)
- `maximum-scale=1.0` — prevents iOS zoom on input focus (combined with 16px font)
- Telegram SDK loaded before app.js (synchronous, small)
- Single `#app` mount point — router swaps screens inside it

## Boot: app.js

```javascript
import { createRouter } from "./src/router.js";
import { config } from "./src/config.js";
import { editScreen } from "./src/ui/screens/edit.js";
import { loadingScreen } from "./src/ui/screens/loading.js";

const tg = window.Telegram.WebApp;

// 1. Telegram lifecycle — immediately
tg.ready();
tg.expand();
if (tg.isVersionAtLeast("7.7")) tg.disableVerticalSwipes();

// 2. Create router with screen registry
const router = createRouter(document.getElementById("app"), {
  "edit": editScreen,
  "loading": loadingScreen,
});

// 3. Parse start params and navigate
const contactId = tg.initDataUnsafe.start_param;
if (contactId) {
  router.navigate("edit", { contactId });
} else {
  tg.showAlert("Missing contact ID");
  tg.close();
}
```

App.js is **only boot logic** — Telegram init, router setup, initial navigation. No business logic, no DOM manipulation.

## API client: src/api/client.js

```javascript
import { config } from "../config.js";

const tg = window.Telegram.WebApp;

export async function apiCall(path, options = {}) {
  const url = `${config.apiUrl}${path}`;

  const response = await fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      "Authorization": `tma ${tg.initData}`,
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    if (response.status === 401) {
      tg.showAlert("Session expired. Please reopen the app.");
      tg.close();
      return;
    }
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `API error ${response.status}`);
  }

  if (response.status === 204) return null;
  return response.json();
}
```

Domain API modules use the client:

```javascript
// src/api/contacts.js
import { apiCall } from "./client.js";

export function getContact(id) {
  return apiCall(`/api/contact/${id}`);
}

export function updateContact(id, data) {
  return apiCall(`/api/contact/${id}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}
```

## Config: src/config.js

```javascript
const tg = window.Telegram.WebApp;

const IS_DEV = tg.platform === "unknown" || location.hostname === "localhost";

export const config = Object.freeze({
  apiUrl: IS_DEV ? "http://localhost:8000" : "",  // prod: same origin
  debug: IS_DEV,
});
```

`Object.freeze` prevents accidental mutation. Dev mode detected by Telegram platform or hostname.

## File size rule: <200 lines per file

If a file approaches 200 lines, split it. Signs a file needs splitting:
- **Screen file > 150 lines** — extract form validation into a helper, extract render functions into components
- **State file > 100 lines** — split into separate state slices (contactState, uiState)
- **API file > 80 lines** — you're putting business logic in the API layer; move it to state

The 200-line limit isn't arbitrary — it's the point where a single file becomes hard to hold in your head. Mobile-first apps are simple by nature; if a file is long, the code is probably doing too much.

## When to use each layer

| Task | Where it goes | Example |
|------|--------------|---------|
| `fetch()` call | api/ | `api/contacts.js` |
| Loading/error flag | state/ | `state/contact.js` → `store.loading = true` |
| "Is form valid?" | ui/ (component) | Validation in field component or screen |
| "Which screen to show?" | router.js | `router.navigate("edit", params)` |
| "Format date for display" | utils/ | `utils/format.js` |
| Telegram SDK calls | app.js or ui/ | `tg.ready()` in app.js, `tg.MainButton` in screen |
| Business rule (age 14-60) | state/ or ui/ | Simple rules in UI validation, complex in state |

## Detailed references

- `architecture-component-pattern.md` — UI component factory pattern, mount/destroy lifecycle, AbortController cleanup, form field component
- `architecture-state-management.md` — Proxy-based reactive store, subscribe/unsubscribe, state slices, async actions
- `architecture-routing.md` — hash-based router, screen stack, BackButton integration, params passing
