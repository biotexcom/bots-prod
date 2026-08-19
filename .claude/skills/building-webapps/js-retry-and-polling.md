# Retry, promise patterns, async form submission and polling

## Contents

- [Retry](#retry)
- [Promise Patterns](#promise-patterns)
- [Async Form Submission](#async-form-submission)
- [Polling Pattern](#polling-pattern)

## Retry

### Exponential backoff for server errors

Only retry 5xx (server errors) and network errors. Never retry 4xx (client errors):

```javascript
async function fetchRetry(url, options = {}, maxRetries = 3) {
  let lastError;

  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    try {
      const response = await fetch(url, {
        ...options,
        signal: options.signal ?? AbortSignal.timeout(8000),
      });

      if (response.ok) return response;

      // Don't retry client errors (4xx)
      if (response.status < 500) {
        throw new HttpError(response.status, await response.text().catch(() => ""));
      }

      lastError = new HttpError(response.status, "Server error");
    } catch (err) {
      // Never retry aborts
      if (err.name === "AbortError" || err.name === "TimeoutError") throw err;
      // Don't retry client errors
      if (err instanceof HttpError && err.status < 500) throw err;

      lastError = err;
    }

    if (attempt < maxRetries) {
      // Exponential backoff: 1s, 2s, 4s
      await new Promise(r => setTimeout(r, 1000 * 2 ** attempt));
    }
  }

  throw lastError;
}
```

### Usage with apiFetch

```javascript
async function saveContact(id, data) {
  const response = await fetchRetry(`/api/contact/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new HttpError(response.status, await response.text());
  }

  return response.json();
}
```

## Promise Patterns

### Parallel independent requests

```javascript
async function loadCardData(contactId) {
  const [contact, history] = await Promise.all([
    apiFetch(`/api/contact/${contactId}`),
    apiFetch(`/api/contact/${contactId}/history`),
  ]);
  return { contact, history };
}
```

### Sequential dependent requests

```javascript
async function loadFullProfile(contactId) {
  const contact = await apiFetch(`/api/contact/${contactId}`);
  // Second request depends on first result
  const manager = await apiFetch(`/api/manager/${contact.manager_id}`);
  return { contact, manager };
}
```

### Promise.allSettled for non-critical parallel data

When some data is optional and failure shouldn't block rendering:

```javascript
async function loadDashboard(contactId) {
  const results = await Promise.allSettled([
    apiFetch(`/api/contact/${contactId}`),        // critical
    apiFetch(`/api/contact/${contactId}/stats`),   // optional
    apiFetch(`/api/contact/${contactId}/notes`),   // optional
  ]);

  const contact = results[0].status === "fulfilled"
    ? results[0].value
    : null; // critical — show error if failed

  const stats = results[1].status === "fulfilled" ? results[1].value : null;
  const notes = results[2].status === "fulfilled" ? results[2].value : [];

  if (!contact) throw new Error("Failed to load contact");
  return { contact, stats, notes };
}
```

## Async Form Submission

Complete pattern for a Mini App form with loading state, error handling, and disable-on-submit:

```javascript
async function handleFormSubmit(e) {
  e.preventDefault();
  const form = e.target;
  const submitBtn = form.querySelector("[type=submit]");
  const data = Object.fromEntries(new FormData(form));

  // Prevent double submission
  if (submitBtn.disabled) return;
  submitBtn.disabled = true;

  // Show loading via Telegram MainButton
  const tg = Telegram.WebApp;
  tg.MainButton.showProgress();

  try {
    await saveContact(data.contact_id, data);
    tg.HapticFeedback.notificationOccurred("success");
    tg.showAlert("Saved!", () => tg.close());
  } catch (err) {
    tg.HapticFeedback.notificationOccurred("error");

    if (err instanceof HttpError && err.status === 422) {
      showValidationErrors(JSON.parse(err.body));
    } else {
      tg.showAlert("Failed to save. Try again.");
    }
  } finally {
    submitBtn.disabled = false;
    tg.MainButton.hideProgress();
  }
}
```

## Polling Pattern

For checking status updates (e.g., waiting for a background task):

```javascript
function createPoller(url, { interval = 3000, maxAttempts = 20, signal } = {}) {
  let attempt = 0;

  return {
    async start(onUpdate) {
      while (attempt < maxAttempts) {
        if (signal?.aborted) return;

        try {
          const data = await apiFetch(url, { signal });
          onUpdate(data);

          if (data.status === "complete" || data.status === "failed") return;
        } catch (err) {
          if (err.name === "AbortError") return;
          console.warn("Poll error:", err.message);
        }

        attempt++;
        await new Promise(r => setTimeout(r, interval));
      }

      onUpdate({ status: "timeout" });
    },
  };
}

// Usage
const ac = new AbortController();
const poller = createPoller("/api/task/123/status", { signal: ac.signal });
poller.start((data) => {
  if (data.status === "complete") renderResult(data);
  else if (data.status === "failed") showError(data.error);
  else if (data.status === "timeout") showError("Timed out waiting for result");
  else updateProgress(data.progress);
});

// Cancel on navigation
ac.abort();
```
