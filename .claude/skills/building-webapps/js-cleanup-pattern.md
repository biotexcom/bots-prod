# The complete cleanup pattern, WeakRef caches and leak detection

## Contents

- [Complete Cleanup Pattern for Mini App](#complete-cleanup-pattern-for-mini-app)
- [WeakRef for Optional Caches](#weakref-for-optional-caches)
- [Detection in Telegram WebView](#detection-in-telegram-webview)

## Complete Cleanup Pattern for Mini App

Every page/view/component should follow this lifecycle:

```javascript
function createEditPage(contactId) {
  // --- Lifecycle tracking ---
  const ac = new AbortController();
  const { signal } = ac;
  const timers = [];

  // --- State ---
  let contact = null;
  let dirty = false;

  // --- Init ---
  async function init() {
    contact = await apiFetch(`/api/contact/${contactId}`);
    renderForm(contact);

    // All listeners tied to AbortController
    document.getElementById("form").addEventListener("submit", onSubmit, { signal });
    document.getElementById("form").addEventListener("input", onInput, { signal });
    window.addEventListener("beforeunload", onBeforeUnload, { signal });

    // Timers tracked for cleanup
    timers.push(setInterval(autoSave, 30000));

    // Telegram events
    Telegram.WebApp.BackButton.show();
    Telegram.WebApp.BackButton.onClick(onBack);
    Telegram.WebApp.MainButton.setText("Save");
    Telegram.WebApp.MainButton.show();
    Telegram.WebApp.MainButton.onClick(onSave);
  }

  function onInput() { dirty = true; }
  function onBeforeUnload(e) { if (dirty) e.preventDefault(); }

  async function onSubmit(e) {
    e.preventDefault();
    await saveAndClose();
  }

  async function onSave() { await saveAndClose(); }

  function onBack() {
    if (dirty) {
      Telegram.WebApp.showConfirm("Discard changes?", (ok) => {
        if (ok) destroy();
      });
    } else {
      destroy();
    }
  }

  async function autoSave() {
    if (!dirty) return;
    const data = Object.fromEntries(new FormData(document.getElementById("form")));
    sessionStorage.setItem(`draft_${contactId}`, JSON.stringify(data));
  }

  async function saveAndClose() {
    Telegram.WebApp.MainButton.showProgress();
    try {
      const data = Object.fromEntries(new FormData(document.getElementById("form")));
      await apiFetch(`/api/contact/${contactId}`, {
        method: "PUT",
        body: JSON.stringify(data),
      });
      dirty = false;
      sessionStorage.removeItem(`draft_${contactId}`);
      Telegram.WebApp.close();
    } catch (err) {
      Telegram.WebApp.showAlert("Failed to save: " + err.message);
    } finally {
      Telegram.WebApp.MainButton.hideProgress();
    }
  }

  // --- Cleanup: ONE function that tears down everything ---
  function destroy() {
    ac.abort();                    // removes all DOM listeners
    timers.forEach(clearInterval); // stops all timers
    timers.length = 0;

    // Telegram cleanup
    Telegram.WebApp.BackButton.hide();
    Telegram.WebApp.BackButton.offClick(onBack);
    Telegram.WebApp.MainButton.hide();
    Telegram.WebApp.MainButton.offClick(onSave);

    // Null references to large objects
    contact = null;

    Telegram.WebApp.close();
  }

  return { init, destroy };
}

// Boot
const page = createEditPage(getContactIdFromUrl());
page.init();
```

**Key points:**
- One `AbortController` for ALL DOM listeners — `abort()` removes them all
- Timers stored in an array — cleared in `destroy()`
- Telegram button handlers registered with `onClick` / cleaned with `offClick`
- `destroy()` is a single function that tears down everything
- Large objects nulled after teardown

## WeakRef for Optional Caches

When you cache expensive computations but don't want the cache to prevent GC:

```javascript
const imageCache = new Map();

async function getCachedImage(url) {
  const ref = imageCache.get(url);
  const cached = ref?.deref();
  if (cached) return cached;

  const blob = await fetch(url).then(r => r.blob());
  const bitmap = await createImageBitmap(blob);
  imageCache.set(url, new WeakRef(bitmap));
  return bitmap;
}
```

**Caution:** GC timing is unpredictable. Never depend on `WeakRef.deref()` returning
a value — always have a fallback (re-fetch). Use only for optional/rebuildable caches.

## Detection in Telegram WebView

### Android: Chrome DevTools
1. Enable "WebView Debug" in Telegram debug settings (long-press version number twice)
2. Connect phone via USB
3. Open `chrome://inspect/#devices` in desktop Chrome
4. Click "Inspect" on the WebView
5. Memory tab → take heap snapshots before/after user actions, compare

### iOS: Safari Web Inspector
1. Enable Web Inspector: iOS Settings → Safari → Advanced → Web Inspector
2. Connect to Mac via USB
3. Safari → Develop menu → select device → select WebView
4. Memory tab for leak detection

### Quick check without DevTools
Include Eruda for a mobile-friendly console:

```html
<!-- Remove before production -->
<script src="https://cdn.jsdelivr.net/npm/eruda"></script>
<script>eruda.init();</script>
```

### Signs of a memory leak
- Mini App gets progressively slower during a session
- Scroll becomes janky after repeated page transitions
- Form inputs lag after opening/closing modals multiple times
- WebView crashes after extended use
