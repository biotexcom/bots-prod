# Passive listeners, IntersectionObserver, idle callbacks and timers

## Contents

- [Passive scroll listeners](#passive-scroll-listeners)
- [IntersectionObserver — lazy loading without scroll listeners](#intersectionobserver-lazy-loading-without-scroll-listeners)
- [requestIdleCallback — defer non-urgent work](#requestidlecallback-defer-non-urgent-work)
- [textContent vs safe DOM methods](#textcontent-vs-safe-dom-methods)
- [Background/foreground timer behavior](#backgroundforeground-timer-behavior)
- [Detailed references](#detailed-references)

## Passive scroll listeners

By default, the browser waits to see if a scroll/touch listener calls `preventDefault()` before scrolling. This adds latency. Mark listeners as passive to tell the browser "I won't call preventDefault, scroll immediately":

```javascript
// passive: true — browser scrolls immediately, no jank
element.addEventListener("scroll", onScroll, { passive: true });
element.addEventListener("touchstart", onTouch, { passive: true });
element.addEventListener("touchmove", onTouchMove, { passive: true });

// If you NEED preventDefault (e.g., preventing overscroll), you can't use passive
// In that case, use CSS overscroll-behavior instead
```

Chrome DevTools warns about non-passive scroll/touch listeners. In Telegram WebView, non-passive touchmove handlers on body can cause visible scroll jank.

## IntersectionObserver — lazy loading without scroll listeners

```javascript
const observer = new IntersectionObserver(
  (entries) => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        loadContent(entry.target);
        observer.unobserve(entry.target); // stop watching after load
      }
    }
  },
  { rootMargin: "200px" } // start loading 200px before visible
);

// Observe all lazy elements
document.querySelectorAll("[data-lazy]").forEach((el) => observer.observe(el));
```

Much more efficient than scroll listeners + getBoundingClientRect() (which forces layout). Available in both WKWebView 16+ and Chrome WebView 119+.

## requestIdleCallback — defer non-urgent work

```javascript
// Chrome WebView: native requestIdleCallback
// Safari/WKWebView: NOT available — use polyfill
const scheduleIdle = window.requestIdleCallback || ((cb) => setTimeout(cb, 1));

// Defer analytics, prefetching, non-visible DOM updates
scheduleIdle(() => {
  trackPageView();
  prefetchNextScreen();
});

// With deadline: check if there's time left in idle period
scheduleIdle((deadline) => {
  while (deadline.timeRemaining() > 0 && workQueue.length > 0) {
    processItem(workQueue.shift());
  }
  if (workQueue.length > 0) {
    scheduleIdle(processQueue); // continue in next idle period
  }
});
```

`requestIdleCallback` runs when the browser is idle (no pending frames, no user input). Use it for work that doesn't need to happen immediately: analytics pings, pre-rendering next screen, cache warming.

## textContent vs safe DOM methods

```javascript
// Setting text: textContent is fastest and safe from XSS
element.textContent = userInput; // escapes HTML automatically

// Building HTML from data: use DOM methods, not innerHTML
const el = document.createElement("div");
el.className = "card";
el.textContent = data.name; // safe
parent.appendChild(el);
```

Avoid `innerHTML` when inserting user-provided data — it's an XSS vector and slower than DOM methods for small updates.

## Background/foreground timer behavior

When the user switches away from the Mini App (backgrounds Telegram, switches to another chat):

- **setTimeout/setInterval:** Throttled to max 1 execution per second (Chrome) or paused entirely (Safari/WKWebView)
- **requestAnimationFrame:** Paused completely — no callbacks fire
- **Telegram SDK `activated`/`deactivated` events (8.0+):** Reliable signal for background state

```javascript
const tg = Telegram.WebApp;

// Pause expensive work when Mini App is backgrounded
if (tg.isVersionAtLeast("8.0")) {
  tg.onEvent("deactivated", () => {
    pauseAnimations();
    clearInterval(pollingInterval);
  });
  tg.onEvent("activated", () => {
    resumeAnimations();
    pollingInterval = setInterval(pollData, 5000);
  });
}
```

## Detailed references

- `js-perf-render-pipeline.md` — complete property classification (layout/paint/composite), forced layout triggers, rAF patterns
- `js-perf-memory-management.md` — leak patterns, WeakRef, FinalizationRegistry, AbortController cleanup, WKWebView memory limits
- `js-perf-list-optimization.md` — virtual scrolling, content-visibility, CSS containment, image optimization
