# Async Patterns and Fetch API

## Contents

- [Fetch with Timeout](#fetch-with-timeout)
- [AbortController](#abortcontroller)

## Fetch with Timeout

Always add a timeout and check `response.ok`. The fetch API does NOT throw on 4xx/5xx — only on network errors:

```javascript
async function apiFetch(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    signal: AbortSignal.timeout(options.timeoutMs ?? 8000),
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new HttpError(response.status, body);
  }

  return response.json();
}

class HttpError extends Error {
  constructor(status, body) {
    super(`HTTP ${status}: ${body}`);
    this.name = "HttpError";
    this.status = status;
    this.body = body;
  }
}
```

**Error handling in the caller:**

```javascript
try {
  const contact = await apiFetch(`/api/contact/${id}`);
  renderContact(contact);
} catch (err) {
  if (err.name === "TimeoutError") {
    showError("Server is not responding. Try again.");
  } else if (err.name === "AbortError") {
    // User navigated away — silently ignore
  } else if (err instanceof HttpError) {
    if (err.status === 404) showError("Contact not found");
    else if (err.status === 422) showError("Invalid data");
    else showError(`Server error (${err.status})`);
  } else {
    showError("Network error. Check your connection.");
  }
}
```

## AbortController

### Cancel previous request on new input (search/autocomplete)

```javascript
let activeController = null;

async function onSearchInput(query) {
  // Cancel previous in-flight request
  activeController?.abort();
  activeController = new AbortController();

  try {
    const results = await apiFetch(`/api/search?q=${encodeURIComponent(query)}`, {
      signal: activeController.signal,
    });
    renderResults(results);
  } catch (err) {
    if (err.name === "AbortError") return; // expected — new search replaced this one
    showError(err.message);
  }
}
```

### AbortController for component lifecycle cleanup

Every module/component that registers listeners or starts timers should create one
AbortController and call `.abort()` on teardown:

```javascript
function createFormController(formEl) {
  const ac = new AbortController();
  const { signal } = ac;

  // All listeners tied to this signal
  formEl.addEventListener("submit", onSubmit, { signal });
  formEl.addEventListener("input", onInput, { signal });
  window.addEventListener("beforeunload", onBeforeUnload, { signal });

  // Timer also needs cleanup
  const pollId = setInterval(saveDraft, 30000);

  return {
    destroy() {
      ac.abort();           // removes all listeners
      clearInterval(pollId); // stops timer
    },
  };
}

// Usage
const ctrl = createFormController(document.getElementById("edit-form"));
// When Mini App closes or navigates away:
ctrl.destroy();
```

### Combining signals (timeout + user abort)

`AbortSignal.any()` combines multiple signals (Chrome 124+, Safari 17.4+).
For older WebViews, use the polyfill from `js-compatibility-table.md`:

```javascript
// Modern (Chrome 124+)
const userController = new AbortController();
const signal = AbortSignal.any([
  userController.signal,
  AbortSignal.timeout(10000),
]);

// The fetch aborts on whichever happens first
await fetch(url, { signal });

// User can cancel explicitly
cancelButton.addEventListener("click", () => userController.abort());
```
