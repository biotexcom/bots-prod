# Mobile Form UX for Telegram Mini Apps

## Contents

- [The right keyboard for the right field (CRITICAL)](#the-right-keyboard-for-the-right-field-critical)
- [Touch target sizing](#touch-target-sizing)
- [Form structure — semantic HTML](#form-structure-semantic-html)
- [Native `<select>` — always prefer over custom dropdowns](#native-select-always-prefer-over-custom-dropdowns)

Platform: Android Chrome WebView 119+, iOS WKWebView (Safari 16+), Desktop Chromium 120+.

Forms in Telegram Mini Apps have no framework — vanilla HTML + JS. The skill value is knowing which attributes control which keyboard, how validation works without React/Vue, and the iOS WebView quirks that make forms painful. For CSS styling see `webapp-styles`, for JS patterns see `vanilla-js-modern`, for Telegram SDK see `telegram-webapp`.

For inputmode/autocomplete/enterkeyhint reference tables -> `forms-input-attributes.md`
For validation patterns and error display -> `forms-validation-api.md`
For keyboard management and scroll fixes -> `forms-keyboard.md`

## The right keyboard for the right field (CRITICAL)

The keyboard that appears when a user taps a field is controlled by `type` and `inputmode`. Getting this wrong means users have to switch keyboards manually on every field — a terrible experience.

**Rule: use `type` when you want validation, `inputmode` when you only want the keyboard.**

```html
<!-- Phone number: tel keyboard (0-9, *, #) + phone validation -->
<input type="tel" autocomplete="tel" enterkeyhint="next">

<!-- Age: numeric keyboard (0-9 only), but type="text" to avoid
     spinner arrows and allow empty value (type="number" can't be empty string) -->
<input type="text" inputmode="numeric" pattern="[0-9]*" enterkeyhint="next">

<!-- Height/weight (whole numbers): numeric keyboard (0-9 only) -->
<input type="text" inputmode="numeric" pattern="[0-9]*" enterkeyhint="next">

<!-- Price/percentage (needs decimal point): decimal keyboard -->
<input type="text" inputmode="decimal" pattern="[0-9]*\.?[0-9]{0,2}" enterkeyhint="done">

<!-- Name: standard text keyboard -->
<input type="text" autocomplete="name" enterkeyhint="next">

<!-- Email: keyboard with @ and .com shortcuts -->
<input type="email" autocomplete="email" enterkeyhint="next">

<!-- ZIP/postal code: numeric on mobile, no spinner -->
<input type="text" inputmode="numeric" pattern="[0-9]*" autocomplete="postal-code">
```

**`numeric` vs `decimal` — which to choose:**
- **`inputmode="numeric"`** — whole numbers only (age, height in cm, count, ZIP code). iOS shows 0-9 pad with NO decimal point
- **`inputmode="decimal"`** — numbers that may have decimals (weight in kg, price, percentage). iOS shows 0-9 pad WITH decimal point (`.` or `,` by locale)
- If the field can ever have a decimal, use `decimal`. On iOS, `numeric` has no way to type a period

**Why `type="text" inputmode="numeric"` instead of `type="number"`:**
- `type="number"` adds spinner arrows (ugly on mobile), prevents empty string value (always returns `""` for invalid), fires `onChange` with empty string for non-numeric input, and doesn't support `pattern` attribute
- `inputmode="numeric"` shows the same 0-9 keyboard but keeps normal text input behavior — you can read the value, check it, and the form behaves predictably

## Touch target sizing

Every tappable element must be at least **44px tall** (Apple HIG). This isn't about making elements visually large — it's about the tappable area.

```css
/* Form inputs — minimum 44px touch target */
input, select, textarea {
  min-height: 44px;
  padding: 12px 16px;
  font-size: 16px; /* prevents iOS zoom on focus (< 16px triggers zoom) */
}

/* Buttons */
button {
  min-height: 44px;
  padding: 12px 24px;
}

/* Checkbox/radio — visual is small, touch target is large */
.checkbox-label {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 44px;
  padding: 8px 0;
}

/* Spacing between adjacent targets — prevents mis-taps */
.form-field + .form-field {
  margin-top: 8px; /* minimum 8px gap */
}
```

**The 16px font-size rule:** iOS Safari (and WebView) auto-zooms into inputs with `font-size < 16px`. This zoom is disorienting and hard to undo. Always use `font-size: 16px` or larger on inputs. Alternatively, add `maximum-scale=1` to viewport meta — but this disables all pinch-to-zoom, which hurts accessibility.

## Form structure — semantic HTML

```html
<form id="contact-form" novalidate>
  <!-- novalidate: disable browser tooltips, we handle errors ourselves -->

  <div class="form-field">
    <label for="name">Name</label>
    <input id="name" type="text" autocomplete="name"
           required enterkeyhint="next"
           aria-describedby="name-error">
    <span id="name-error" class="error" role="alert" aria-live="polite"></span>
  </div>

  <div class="form-field">
    <label for="city">City</label>
    <select id="city" required enterkeyhint="next"
            aria-describedby="city-error">
      <option value="">Select city...</option>
      <option value="tashkent">Tashkent</option>
      <!-- ... -->
    </select>
    <span id="city-error" class="error" role="alert"></span>
  </div>

  <div class="form-field">
    <label for="age">Age</label>
    <input id="age" type="text" inputmode="numeric" pattern="[0-9]*"
           min="14" max="60" required enterkeyhint="next"
           aria-describedby="age-error">
    <span id="age-error" class="error" role="alert"></span>
  </div>
</form>
```

**Key attributes:**
- `novalidate` on `<form>` — disables browser's native error tooltips (they look bad in WebView and can't be styled)
- `for="id"` on `<label>` — tapping the label focuses the input (doubles touch target)
- `aria-describedby="error-id"` — screen readers announce the error when the field is focused
- `role="alert"` on error container — screen readers announce errors when they appear
- `enterkeyhint="next"` — shows "Next" on the keyboard instead of "Return" (guides user through the form)
- `enterkeyhint="done"` on the last field — shows "Done" button

## Native `<select>` — always prefer over custom dropdowns

On mobile, native `<select>` opens the OS picker:
- **iOS:** scrolling wheel picker at the bottom of the screen
- **Android:** bottom sheet with radio buttons

This is familiar, accessible, and works perfectly in WebView. Custom dropdown implementations (div + ul + JS) have terrible UX on mobile: they don't respond to swipe gestures, overflow the viewport, and fight with the keyboard.

**Use native `<select>` unless** you need: searchable options (50+ items), multi-select with checkboxes, or grouped option categories. In those cases, consider opening a dedicated screen rather than a dropdown.
