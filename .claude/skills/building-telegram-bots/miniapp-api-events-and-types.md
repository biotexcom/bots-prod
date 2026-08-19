# Mini App SDK events and data types

## Contents

- [Events](#events)
- [Data Types](#data-types)

## Events

Register with `tg.onEvent(name, handler)`, remove with `tg.offEvent(name, handler)`.

### Core Events

| Event | Version | Handler Signature | Notes |
|-------|---------|-------------------|-------|
| `themeChanged` | 6.0 | `() => void` | Read `tg.themeParams`, `tg.colorScheme` |
| `viewportChanged` | 6.0 | `({isStateStable: Boolean}) => void` | Use `tg.viewportStableHeight` when `isStateStable=true` |
| `mainButtonClicked` | 6.0 | `() => void` | |
| `secondaryButtonClicked` | 7.10 | `() => void` | |
| `backButtonClicked` | 6.1 | `() => void` | |
| `settingsButtonClicked` | 6.1 | `() => void` | |

### Dialog Events

| Event | Version | Handler Signature |
|-------|---------|-------------------|
| `popupClosed` | 6.2 | `({button_id: String\|null}) => void` |
| `invoiceClosed` | 6.1 | `({url: String, status: String}) => void` |
| `qrTextReceived` | 6.4 | `({data: String}) => void` |
| `scanQrPopupClosed` | 7.7 | `() => void` |
| `clipboardTextReceived` | 6.4 | `({data: String\|null}) => void` |

### Permission Events

| Event | Version | Handler Signature |
|-------|---------|-------------------|
| `writeAccessRequested` | 6.9 | `({status: String}) => void` — `"allowed"` or `"cancelled"` |
| `contactRequested` | 6.9 | `({status: String}) => void` — `"sent"` or `"cancelled"` |

### Biometric Events

| Event | Version | Handler Signature |
|-------|---------|-------------------|
| `biometricManagerUpdated` | 7.2 | `() => void` |
| `biometricAuthRequested` | 7.2 | `({isAuthenticated: Boolean, biometricToken?: String}) => void` |
| `biometricTokenUpdated` | 7.2 | `({isUpdated: Boolean}) => void` |

### Fullscreen Events (8.0+)

| Event | Handler Signature |
|-------|-------------------|
| `activated` | `() => void` — Mini App became active |
| `deactivated` | `() => void` — Mini App minimized |
| `fullscreenChanged` | `() => void` — read `tg.isFullscreen` |
| `fullscreenFailed` | `({error: String}) => void` — `"UNSUPPORTED"` or `"ALREADY_FULLSCREEN"` |
| `safeAreaChanged` | `() => void` — read `tg.safeAreaInset` |
| `contentSafeAreaChanged` | `() => void` — read `tg.contentSafeAreaInset` |

### Sensor Events (8.0+)

| Event | Handler Signature |
|-------|-------------------|
| `accelerometerStarted/Stopped/Changed` | `() => void` — read `tg.Accelerometer.x/y/z` |
| `accelerometerFailed` | `({error: "UNSUPPORTED"}) => void` |
| `deviceOrientationStarted/Stopped/Changed` | `() => void` — read alpha/beta/gamma |
| `deviceOrientationFailed` | `({error: "UNSUPPORTED"}) => void` |
| `gyroscopeStarted/Stopped/Changed` | `() => void` — read `tg.Gyroscope.x/y/z` |
| `gyroscopeFailed` | `({error: "UNSUPPORTED"}) => void` |
| `locationManagerUpdated` | `() => void` |
| `locationRequested` | `({status: String}) => void` — `"sent"` or `"cancelled"` |

### Other Events (8.0+)

| Event | Handler Signature |
|-------|-------------------|
| `homeScreenAdded` | `() => void` |
| `homeScreenChecked` | `({status: String}) => void` — `"unsupported"` `"unknown"` `"added"` `"missed"` |
| `shareMessageSent/Failed` | `() => void` |
| `fileDownloadRequested` | `({file_name: String}) => void` |
| `emojiStatusSet/Failed` | `() => void` |
| `emojiStatusAccessRequested` | `({status: String}) => void` — `"allowed"` or `"cancelled"` |

---

## Data Types

### WebAppInitData

| Field | Type | Notes |
|-------|------|-------|
| `query_id` | String? | For `answerWebAppQuery` |
| `user` | WebAppUser? | Current user |
| `receiver` | WebAppUser? | Private chat partner (attachment menu) |
| `chat` | WebAppChat? | Group/channel info (attachment menu) |
| `chat_type` | String? | `"sender"` `"private"` `"group"` `"supergroup"` `"channel"` |
| `chat_instance` | String? | Global chat ID (direct links) |
| `start_param` | String? | `startattach` parameter |
| `can_send_after` | Integer? | Seconds before `answerWebAppQuery` available |
| `auth_date` | Integer | Unix timestamp when Mini App was opened |
| `hash` | String | HMAC-SHA-256 validation hash |
| `signature` | String? | Ed25519 signature (8.0+) for third-party validation |

### WebAppUser

| Field | Type | Notes |
|-------|------|-------|
| `id` | Integer | Unique ID (52-bit safe for JS) |
| `is_bot` | Boolean? | Only in `receiver` field |
| `first_name` | String | |
| `last_name` | String? | |
| `username` | String? | Without @ |
| `language_code` | String? | IETF tag, only in `user` field |
| `is_premium` | Boolean? | |
| `added_to_attachment_menu` | Boolean? | |
| `allows_write_to_pm` | Boolean? | |
| `photo_url` | String? | .jpeg or .svg |

### WebAppChat

| Field | Type | Notes |
|-------|------|-------|
| `id` | Integer | 52-bit safe |
| `type` | String | `"group"` `"supergroup"` `"channel"` |
| `title` | String | |
| `username` | String? | |
| `photo_url` | String? | .jpeg or .svg |

### ThemeParams

All fields optional, `#RRGGBB` format:

| Field | CSS Variable | Version |
|-------|-------------|---------|
| `bg_color` | `--tg-theme-bg-color` | 6.0 |
| `text_color` | `--tg-theme-text-color` | 6.0 |
| `hint_color` | `--tg-theme-hint-color` | 6.0 |
| `link_color` | `--tg-theme-link-color` | 6.0 |
| `button_color` | `--tg-theme-button-color` | 6.0 |
| `button_text_color` | `--tg-theme-button-text-color` | 6.0 |
| `secondary_bg_color` | `--tg-theme-secondary-bg-color` | 6.1 |
| `header_bg_color` | `--tg-theme-header-bg-color` | 7.0 |
| `bottom_bar_bg_color` | `--tg-theme-bottom-bar-bg-color` | 7.10 |
| `accent_text_color` | `--tg-theme-accent-text-color` | 7.0 |
| `section_bg_color` | `--tg-theme-section-bg-color` | 7.0 |
| `section_header_text_color` | `--tg-theme-section-header-text-color` | 7.0 |
| `section_separator_color` | `--tg-theme-section-separator-color` | 7.6 |
| `subtitle_text_color` | `--tg-theme-subtitle-text-color` | 7.0 |
| `destructive_text_color` | `--tg-theme-destructive-text-color` | 7.0 |

### PopupParams

```
{ title?: String (0-64), message: String (1-256), buttons?: PopupButton[] (1-3) }
```

### PopupButton

```
{ id?: String (0-64), type?: "default"|"ok"|"close"|"cancel"|"destructive", text?: String (0-64) }
```
`text` required for `"default"` and `"destructive"` types.

### Other Types

- **ScanQrPopupParams**: `{ text?: String (0-64) }`
- **StoryShareParams**: `{ text?: String (0-200, Premium 0-2048), widget_link?: { url: String, name?: String (0-48) } }`
- **DownloadFileParams**: `{ url: String (HTTPS), file_name: String }`
- **EmojiStatusParams**: `{ duration?: Integer (seconds) }`
- **SafeAreaInset / ContentSafeAreaInset**: `{ top: Integer, bottom: Integer, left: Integer, right: Integer }` (pixels)
