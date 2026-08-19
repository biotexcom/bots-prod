# Input Attributes Reference

## Contents

- [inputmode](#inputmode)
- [type vs inputmode](#type-vs-inputmode)
- [autocomplete](#autocomplete)
- [enterkeyhint](#enterkeyhint)
- [Common Field Recipes](#common-field-recipes)

---

## inputmode

The `inputmode` attribute controls which on-screen keyboard appears when the user taps the field. It's a **hint only** — it doesn't validate input or change behavior, just the keyboard layout.

### Keyboard mapping by platform

| inputmode | iOS WKWebView (Safari 16+) | Android Chrome WebView 119+ |
|-----------|---------------------------|----------------------------|
| `"none"` | No keyboard appears | No keyboard appears |
| `"text"` | Standard QWERTY, Return key | Standard QWERTY, Enter key |
| `"numeric"` | Number pad (0-9 only, no decimal) | Number pad (0-9, some phones show decimal) |
| `"decimal"` | Number pad + decimal point (`.` or `,` by locale) | Number pad + decimal point |
| `"tel"` | Phone pad (0-9, *, #, +) | Phone pad (0-9, *, #, +, pause/wait) |
| `"email"` | QWERTY with `@` and `.` prominent, space bar shrunk | QWERTY with `@` and `.com` button |
| `"url"` | QWERTY with `/`, `.` prominent, no space (or small space) | QWERTY with `/` and `.com`, Go button |
| `"search"` | QWERTY with "Search" action button | QWERTY with "Search" action button |

### iOS-specific keyboard details

- **`numeric`**: Shows the number pad (same as `type="number"` keyboard) — large buttons, no letters. Does NOT include decimal point or minus sign
- **`decimal`**: Same as numeric BUT with a decimal separator (`.` in US/UK locale, `,` in EU locales). The separator matches the user's locale setting
- **`tel`**: Phone-style keypad with larger buttons, `+*#` at bottom. Different from `numeric` — has phone-specific symbols
- **`email`**: Full QWERTY but with `@` key added to the bottom row and `.` more accessible. The space bar is smaller to make room
- **`url`**: Full QWERTY, `.` and `/` prominent, space bar replaced with `.` in some iOS versions. "Go" action button instead of "Return"

### Android-specific keyboard details

- **`numeric`**: Number pad, but some devices (Samsung, Pixel) also show a decimal point and minus sign
- **`decimal`**: Consistently shows decimal point across all Android devices
- **`tel`**: Phone dialpad layout (T9-style on some devices, standard on others)
- **`email`**: Standard QWERTY with `.com` suggestion button and `@` more accessible
- **`url`**: Similar to email but with `/` prominent and autocomplete suggestions from browsing history (in Chrome, not always in WebView)

### Gotchas

1. **`numeric` vs `decimal` on iOS**: `numeric` has NO decimal point on iOS. If the field needs decimals (price, weight, height), use `decimal`
2. **`numeric` on Android**: Some Android keyboards show decimals even with `numeric`. Don't rely on the keyboard to prevent decimal input — validate in JS
3. **Locale-dependent separator**: `decimal` shows `,` instead of `.` in French, German, Russian locales. Parse with: `value.replace(",", ".")`
4. **No minus key**: Neither `numeric` nor `decimal` reliably show a minus key. If you need negative numbers, use `type="text"` with a custom toggle

---

## type vs inputmode

| Need | Use | Why |
|------|-----|-----|
| Phone number | `type="tel"` | Validates phone format + shows phone keyboard |
| Email address | `type="email"` | Validates email format + shows email keyboard |
| URL | `type="url"` | Validates URL format + shows URL keyboard |
| Password | `type="password"` | Masks input + enables Keychain autofill |
| Whole number (age, count) | `type="text" inputmode="numeric" pattern="[0-9]*"` | No spinner, allows empty string, shows number pad |
| Decimal number (weight, height) | `type="text" inputmode="decimal"` | Shows decimal keyboard without number input quirks |
| Date | `type="date"` | Native date picker (iOS wheel, Android calendar) |
| Search query | `type="search"` | Shows "Search" button + clear icon (×) |

### Why avoid `type="number"`

`type="number"` has several problems on mobile:

1. **Spinner arrows** — adds increment/decrement arrows that are tiny and useless on mobile
2. **Empty string for invalid input** — if user types "12abc", `.value` returns `""` not `"12abc"`, making validation impossible
3. **No pattern attribute** — `pattern` is ignored on `type="number"`
4. **Scientific notation** — allows `e` and `E` characters (try typing "1e2" in a number input)
5. **Locale issues** — some browsers expect `,` as decimal separator, others `.`

The `inputmode="numeric"` approach gives the same keyboard without any of these problems.

---

## autocomplete

The `autocomplete` attribute tells the browser what kind of data to autofill. On mobile, this triggers OS-level autofill (iOS Keychain, Android Google Autofill) which is much faster than typing.

### Most useful values for forms

| autocomplete value | What it fills | iOS | Android |
|-------------------|---------------|-----|---------|
| `"name"` | Full name | From Contacts/Keychain | Google Autofill |
| `"given-name"` | First name | From Contacts | Google Autofill |
| `"family-name"` | Last name | From Contacts | Google Autofill |
| `"email"` | Email address | From Keychain/Contacts | Google Autofill |
| `"tel"` | Phone number (full) | From Contacts | Google Autofill |
| `"tel-national"` | Phone without country code | From Contacts | Google Autofill |
| `"street-address"` | Street address | From Contacts | Google Autofill |
| `"postal-code"` | ZIP/postal code | From Contacts | Google Autofill |
| `"country"` | Country | | |
| `"bday"` | Birthday | | |
| `"sex"` | Gender | | |
| `"one-time-code"` | SMS/OTP code | Auto-fills from SMS (iOS 14+) | Auto-fills from SMS |
| `"off"` | Disable autofill | Respected | May be ignored by Chrome |
| `"new-password"` | New password (suggests strong password) | Password generator | Password generator |
| `"current-password"` | Existing password | Keychain lookup | Google Password Manager |

### iOS autofill in Telegram WebView

- **Contacts autofill works** — `autocomplete="name"` / `"email"` / `"tel"` pulls from iOS Contacts
- **Keychain passwords may not work** — Telegram's WKWebView doesn't always have access to the iOS Keychain for password autofill. Don't rely on it
- **SMS OTP auto-fill works** — `autocomplete="one-time-code"` fills from incoming SMS on iOS 14+ (even in WebView)
- **`autocomplete="off"` is respected** on iOS (unlike Chrome which sometimes ignores it)

### Android autofill in Telegram WebView

- **Google Autofill works** — autocomplete values trigger the standard Google Autofill bar
- **`autocomplete="off"` may be ignored** — Chrome-based WebViews sometimes ignore `"off"`. Use `autocomplete="nope"` or a random string as a hacky workaround if you truly need to disable autofill

---

## enterkeyhint

Controls the label on the keyboard's action button (the big button at bottom-right).

| enterkeyhint | iOS label | Android label | Use when |
|-------------|-----------|---------------|----------|
| `"enter"` | Return | Enter | Multi-line textarea |
| `"done"` | Done | Done | Last field in form |
| `"go"` | Go | Go | Single-field form (search, URL) |
| `"next"` | Next | Next | Moving to next field |
| `"previous"` | Previous | Previous | Moving to previous field |
| `"search"` | Search | Search | Search input |
| `"send"` | Send | Send | Chat/message input |

### Best practice for forms

```html
<input id="name" enterkeyhint="next">      <!-- first field -->
<input id="city" enterkeyhint="next">      <!-- middle field -->
<input id="age" enterkeyhint="next">       <!-- middle field -->
<input id="weight" enterkeyhint="done">    <!-- last field -->
```

Handle the keyboard action in JS:
```javascript
form.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    const fields = [...form.querySelectorAll("input, select, textarea")];
    const idx = fields.indexOf(e.target);
    if (e.target.enterKeyHint === "next" && idx < fields.length - 1) {
      e.preventDefault();
      fields[idx + 1].focus();
    } else if (e.target.enterKeyHint === "done") {
      e.preventDefault();
      e.target.blur(); // close keyboard
      form.requestSubmit(); // trigger submit
    }
  }
});
```

---

## Common Field Recipes

### Phone number (Uzbekistan)
```html
<input type="tel" id="phone"
       autocomplete="tel" enterkeyhint="next"
       pattern="\+?998[0-9]{9}"
       placeholder="+998901234567"
       aria-describedby="phone-error">
```

### Age (14-60)
```html
<input type="text" id="age"
       inputmode="numeric" pattern="[0-9]*"
       min="14" max="60" enterkeyhint="next"
       aria-describedby="age-error">
```

### Height in cm (100-220)
```html
<input type="text" id="height"
       inputmode="numeric" pattern="[0-9]*"
       min="100" max="220" enterkeyhint="next"
       aria-describedby="height-error">
```

### Weight in kg (30-200, whole number)
```html
<input type="text" id="weight"
       inputmode="numeric" pattern="[0-9]*"
       min="30" max="200" enterkeyhint="done"
       aria-describedby="weight-error">
```

### Name (with autofill)
```html
<input type="text" id="name"
       autocomplete="name" enterkeyhint="next"
       required minlength="2" maxlength="100"
       aria-describedby="name-error">
```

### City (dropdown)
```html
<select id="city" required enterkeyhint="next"
        aria-describedby="city-error">
  <option value="">Select city...</option>
  <option value="tashkent">Tashkent</option>
  <option value="samarkand">Samarkand</option>
  <!-- Use native <select> — opens iOS wheel / Android picker -->
</select>
```

### Blood type (small set → radio buttons or select)
```html
<select id="blood_type" aria-describedby="blood-error">
  <option value="">Unknown</option>
  <option value="I">I (O)</option>
  <option value="II">II (A)</option>
  <option value="III">III (B)</option>
  <option value="IV">IV (AB)</option>
</select>
```
