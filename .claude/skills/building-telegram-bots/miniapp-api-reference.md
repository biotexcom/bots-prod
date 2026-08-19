# Telegram WebApp SDK — Complete API Reference

## Contents

- [WebApp Properties](#webapp-properties)
- [WebApp Methods](#webapp-methods)

---

## WebApp Properties

Access via `Telegram.WebApp.*` or alias `const tg = window.Telegram.WebApp`.

| Property | Type | Version | Description |
|----------|------|---------|-------------|
| `initData` | String | 6.0 | Raw query string for server-side HMAC validation |
| `initDataUnsafe` | WebAppInitData | 6.0 | Parsed init data (use after server validation) |
| `version` | String | 6.0 | Bot API version (e.g. "7.10", "8.0") |
| `platform` | String | 6.0 | `"ios"` `"android"` `"web"` `"tdesktop"` `"macos"` `"unknown"` |
| `colorScheme` | String | 6.0 | `"light"` or `"dark"` |
| `themeParams` | ThemeParams | 6.0 | Current theme colors object |
| `isExpanded` | Boolean | 6.0 | True if at maximum height |
| `viewportHeight` | Float | 6.0 | Current visible height (px), updates during gestures |
| `viewportStableHeight` | Float | 6.0 | Stable visible height (px), updates after gestures |
| `headerColor` | String | 6.0 | Current header color `#RRGGBB` |
| `backgroundColor` | String | 6.0 | Current background color `#RRGGBB` |
| `bottomBarColor` | String | 7.10 | Current bottom bar color `#RRGGBB` |
| `isClosingConfirmationEnabled` | Boolean | 6.2 | Close confirmation dialog active |
| `isVerticalSwipesEnabled` | Boolean | 7.7 | Swipe-to-close gesture active |
| `isFullscreen` | Boolean | 8.0 | Currently in fullscreen mode |
| `isOrientationLocked` | Boolean | 8.0 | Orientation locked to current mode |
| `isActive` | Boolean | 8.0 | Mini App is active (not minimized) |
| `safeAreaInset` | SafeAreaInset | 8.0 | Device safe area (notch, nav bar) |
| `contentSafeAreaInset` | ContentSafeAreaInset | 8.0 | Telegram UI safe area (header) |
| `MainButton` | BottomButton | 6.0 | Primary action button |
| `SecondaryButton` | BottomButton | 7.10 | Secondary action button |
| `BackButton` | BackButton | 6.1 | Navigation back button |
| `SettingsButton` | SettingsButton | 7.0 | Settings menu item |
| `HapticFeedback` | HapticFeedback | 6.1 | Haptic feedback controller |
| `CloudStorage` | CloudStorage | 6.9 | Server-side key-value storage |
| `DeviceStorage` | DeviceStorage | 9.0 | Device-local persistent storage (5MB) |
| `SecureStorage` | SecureStorage | 9.0 | Encrypted storage (Keychain/Keystore, 10 items) |
| `BiometricManager` | BiometricManager | 7.2 | Biometric authentication |
| `Accelerometer` | Accelerometer | 8.0 | Device accelerometer |
| `DeviceOrientation` | DeviceOrientation | 8.0 | Device orientation sensor |
| `Gyroscope` | Gyroscope | 8.0 | Device gyroscope |
| `LocationManager` | LocationManager | 8.0 | Geolocation access |

CSS variables auto-injected by the SDK:
- `--tg-color-scheme` — `"light"` or `"dark"`
- `--tg-viewport-height` — current viewport height in px
- `--tg-viewport-stable-height` — stable viewport height in px
- `--tg-safe-area-inset-top/bottom/left/right` — device safe area (8.0+)
- `--tg-content-safe-area-inset-top/bottom/left/right` — content safe area (8.0+)
- `--tg-theme-bg-color`, `--tg-theme-text-color`, etc. — all ThemeParams as CSS vars

---

## WebApp Methods

All methods are called on `Telegram.WebApp` (or your alias).

### Lifecycle

| Method | Signature | Version | Notes |
|--------|-----------|---------|-------|
| `ready()` | `() => void` | 6.0 | Call ASAP — hides loading placeholder |
| `expand()` | `() => void` | 6.0 | Expand to maximum height |
| `close()` | `() => void` | 6.0 | Close Mini App |
| `isVersionAtLeast()` | `(version: String) => Boolean` | 6.0 | Semver comparison (handles "7.10" > "7.9") |

### Appearance

| Method | Signature | Version | Notes |
|--------|-----------|---------|-------|
| `setHeaderColor()` | `(color: String) => void` | 6.1 | `#RRGGBB` or `"bg_color"` / `"secondary_bg_color"`. Any hex from 6.9+ |
| `setBackgroundColor()` | `(color: String) => void` | 6.1 | `#RRGGBB` or keyword |
| `setBottomBarColor()` | `(color: String) => void` | 7.10 | `#RRGGBB` or keyword incl. `"bottom_bar_bg_color"`. Also sets Android nav bar |
| `enableClosingConfirmation()` | `() => void` | 6.2 | Shows "Close app?" dialog on swipe/back |
| `disableClosingConfirmation()` | `() => void` | 6.2 | Removes close confirmation |
| `enableVerticalSwipes()` | `() => void` | 7.7 | Re-enable swipe-to-close |
| `disableVerticalSwipes()` | `() => void` | 7.7 | Disable swipe-to-close (for apps with scrolling) |

### Fullscreen & Orientation (8.0+)

| Method | Signature | Version | Notes |
|--------|-----------|---------|-------|
| `requestFullscreen()` | `() => void` | 8.0 | Requests fullscreen; triggers `fullscreenChanged` |
| `exitFullscreen()` | `() => void` | 8.0 | Exits fullscreen |
| `lockOrientation()` | `() => void` | 8.0 | Locks to current orientation |
| `unlockOrientation()` | `() => void` | 8.0 | Allows device rotation |

### Communication

| Method | Signature | Version | Notes |
|--------|-----------|---------|-------|
| `sendData()` | `(data: String) => void` | 6.0 | Keyboard Mini Apps ONLY. Max 4096 bytes. Closes app. Bot gets `message.web_app_data.data` |
| `switchInlineQuery()` | `(query: String, choose_chat_types?: String[]) => void` | 6.7 | Inserts `@botname query` in chat. Types: `"users"` `"bots"` `"groups"` `"channels"` |
| `shareMessage()` | `(msg_id: String, callback?: (sent: Boolean) => void) => void` | 8.0 | Share PreparedInlineMessage |

### Links

| Method | Signature | Version | Notes |
|--------|-----------|---------|-------|
| `openLink()` | `(url: String, options?: {try_instant_view?: Boolean}) => void` | 6.0 | External browser. Call in response to user action |
| `openTelegramLink()` | `(url: String) => void` | 6.0 | Opens in Telegram. **Before 7.0: closes Mini App** |
| `openInvoice()` | `(url: String, callback?: (status: String) => void) => void` | 6.1 | Status: `"paid"` `"cancelled"` `"failed"` `"pending"` |

### Dialogs

| Method | Signature | Version | Notes |
|--------|-----------|---------|-------|
| `showPopup()` | `(params: PopupParams, callback?: (buttonId: String) => void) => void` | 6.2 | 1-3 buttons, title 0-64, message 1-256 chars |
| `showAlert()` | `(message: String, callback?: () => void) => void` | 6.2 | Single "Close" button |
| `showConfirm()` | `(message: String, callback?: (ok: Boolean) => void) => void` | 6.2 | OK / Cancel |

### QR Scanner

| Method | Signature | Version | Notes |
|--------|-----------|---------|-------|
| `showScanQrPopup()` | `(params: ScanQrPopupParams, callback?: (text: String) => Boolean) => void` | 6.4 | Return `true` from callback to close. `scanQrPopupClosed` event on 7.7+ |
| `closeScanQrPopup()` | `() => void` | 6.4 | Programmatically close scanner |

### Permissions & Features

| Method | Signature | Version | Notes |
|--------|-----------|---------|-------|
| `readTextFromClipboard()` | `(callback?: (text: String\|null) => void) => void` | 6.4 | Attachment menu Mini Apps only, requires user interaction |
| `requestWriteAccess()` | `(callback?: (granted: Boolean) => void) => void` | 6.9 | Permission to send messages |
| `requestContact()` | `(callback?: (sent: Boolean) => void) => void` | 6.9 | Permission to share phone number |
| `addToHomeScreen()` | `() => void` | 8.0 | Prompts home screen install |
| `checkHomeScreenStatus()` | `(callback?: (status: String) => void) => void` | 8.0 | `"unsupported"` `"unknown"` `"added"` `"missed"` |
| `shareToStory()` | `(media_url: String, params?: StoryShareParams) => void` | 7.8 | HTTPS media URL required |
| `downloadFile()` | `(params: DownloadFileParams, callback?: (accepted: Boolean) => void) => void` | 8.0 | Needs CORS + Content-Disposition headers on server |
| `setEmojiStatus()` | `(custom_emoji_id: String, params?: EmojiStatusParams, callback?: (set: Boolean) => void) => void` | 8.0 | Opens user confirmation dialog |
| `requestEmojiStatusAccess()` | `(callback?: (granted: Boolean) => void) => void` | 8.0 | Requests emoji status permission |
| `requestChat()` | `(req_id: String, callback?: (ok: Boolean) => void) => void` | 9.6 | Chat selection via PreparedKeyboardButton |
| `hideKeyboard()` | `() => void` | 9.1 | Hides on-screen keyboard |

---
