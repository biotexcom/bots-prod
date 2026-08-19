# Mini App SDK components — buttons, storage, sensors, biometrics

## Contents

- [BottomButton](#bottombutton)
- [BackButton](#backbutton)
- [SettingsButton](#settingsbutton)
- [HapticFeedback](#hapticfeedback)
- [CloudStorage](#cloudstorage)
- [DeviceStorage](#devicestorage)
- [SecureStorage](#securestorage)
- [BiometricManager](#biometricmanager)
- [Accelerometer](#accelerometer)
- [DeviceOrientation](#deviceorientation)
- [Gyroscope](#gyroscope)
- [LocationManager](#locationmanager)

## BottomButton

Both `MainButton` and `SecondaryButton` are `BottomButton` instances.

### Properties

| Property | Type | Default (Main) | Default (Secondary) | Version |
|----------|------|-----------------|---------------------|---------|
| `type` | String (readonly) | `"main"` | `"secondary"` | 6.0 |
| `text` | String | `"Continue"` | `"Cancel"` | 6.0 |
| `color` | String | theme `button_color` | theme `bottom_bar_bg_color` | 6.0 |
| `textColor` | String | theme `button_text_color` | theme `button_color` | 6.0 |
| `isVisible` | Boolean | `false` | `false` | 6.0 |
| `isActive` | Boolean | `true` | `true` | 6.0 |
| `isProgressVisible` | Boolean (readonly) | `false` | `false` | 6.0 |
| `hasShineEffect` | Boolean | `false` | `false` | 7.10 |
| `position` | String | N/A | `"left"` | 7.10 |
| `iconCustomEmojiId` | String | `""` | `""` | 9.5 |

SecondaryButton `position`: `"left"` | `"right"` | `"top"` | `"bottom"` — relative to MainButton.

### Methods

All return `BottomButton` (chainable).

| Method | Signature | Notes |
|--------|-----------|-------|
| `setText()` | `(text: String) => BottomButton` | |
| `onClick()` | `(callback: Function) => BottomButton` | ADDS handler. Does NOT replace. Always `offClick` first |
| `offClick()` | `(callback: Function) => BottomButton` | Pass same function reference |
| `show()` | `() => BottomButton` | |
| `hide()` | `() => BottomButton` | |
| `enable()` | `() => BottomButton` | |
| `disable()` | `() => BottomButton` | |
| `showProgress()` | `(leaveActive?: Boolean) => BottomButton` | `leaveActive=false` (default) disables button |
| `hideProgress()` | `() => BottomButton` | |
| `setParams()` | `(params: Object) => BottomButton` | Keys: `text`, `color`, `text_color`, `is_active`, `is_visible`, `has_shine_effect`, `position`, `icon_custom_emoji_id` |

---

## BackButton

| Member | Type/Signature | Version | Notes |
|--------|----------------|---------|-------|
| `isVisible` | Boolean | 6.1 | |
| `onClick()` | `(callback: Function) => BackButton` | 6.1 | |
| `offClick()` | `(callback: Function) => BackButton` | 6.1 | |
| `show()` | `() => BackButton` | 6.1 | |
| `hide()` | `() => BackButton` | 6.1 | |

---

## SettingsButton

| Member | Type/Signature | Version | Notes |
|--------|----------------|---------|-------|
| `isVisible` | Boolean | 7.0 | |
| `onClick()` | `(callback: Function) => SettingsButton` | 7.0 | |
| `offClick()` | `(callback: Function) => SettingsButton` | 7.0 | |
| `show()` | `() => SettingsButton` | 7.0 | |
| `hide()` | `() => SettingsButton` | 7.0 | |

---

## HapticFeedback

All methods return `HapticFeedback` (chainable). Available from Bot API 6.1+.

| Method | Signature | Parameter Values |
|--------|-----------|-----------------|
| `impactOccurred()` | `(style: String) => HapticFeedback` | `"light"` `"medium"` `"heavy"` `"rigid"` `"soft"` |
| `notificationOccurred()` | `(type: String) => HapticFeedback` | `"error"` `"success"` `"warning"` |
| `selectionChanged()` | `() => HapticFeedback` | None — use for continuous selection feedback |

---

## CloudStorage

Available from Bot API 6.9+. All methods return `CloudStorage` (chainable). Callbacks are `(error: String|null, result)`.

**Limits:** 1024 keys max. Key: 1-128 chars `[A-Za-z0-9_-]`. Value: 0-4096 chars.

| Method | Signature |
|--------|-----------|
| `setItem()` | `(key: String, value: String, callback?: (err, ok: Boolean) => void) => CloudStorage` |
| `getItem()` | `(key: String, callback: (err, value: String) => void) => CloudStorage` |
| `getItems()` | `(keys: String[], callback: (err, values: Object) => void) => CloudStorage` |
| `removeItem()` | `(key: String, callback?: (err, ok: Boolean) => void) => CloudStorage` |
| `removeItems()` | `(keys: String[], callback?: (err, ok: Boolean) => void) => CloudStorage` |
| `getKeys()` | `(callback: (err, keys: String[]) => void) => CloudStorage` |

---

## DeviceStorage

Available from Bot API 9.0+. Device-local persistent storage (5MB per bot per user). Same callback pattern as CloudStorage.

| Method | Signature |
|--------|-----------|
| `setItem()` | `(key: String, value: String, callback?: (err, ok: Boolean) => void) => DeviceStorage` |
| `getItem()` | `(key: String, callback: (err, value: String) => void) => DeviceStorage` |
| `removeItem()` | `(key: String, callback?: (err, ok: Boolean) => void) => DeviceStorage` |
| `clear()` | `(callback?: (err, ok: Boolean) => void) => DeviceStorage` |

---

## SecureStorage

Available from Bot API 9.0+. Uses iOS Keychain / Android Keystore. Max 10 items per bot per user.

| Method | Signature | Notes |
|--------|-----------|-------|
| `setItem()` | `(key: String, value: String, callback?: (err, ok: Boolean) => void) => SecureStorage` | Encrypted storage |
| `getItem()` | `(key: String, callback: (err, value: String, canRestore: Boolean) => void) => SecureStorage` | `canRestore` indicates if `restoreItem` can recover |
| `restoreItem()` | `(key: String, callback?: (err, value: String) => void) => SecureStorage` | Prompts user, restores from backup |
| `removeItem()` | `(key: String, callback?: (err, ok: Boolean) => void) => SecureStorage` | |
| `clear()` | `(callback?: (err, ok: Boolean) => void) => SecureStorage` | |

---

## BiometricManager

Initialize with `init()` before using. Available from Bot API 7.2+.

### Properties

| Property | Type | Description |
|----------|------|-------------|
| `isInited` | Boolean | Initialization complete |
| `isBiometricAvailable` | Boolean | Device supports biometrics |
| `biometricType` | String | `"finger"` `"face"` `"unknown"` |
| `isAccessRequested` | Boolean | Permission has been requested |
| `isAccessGranted` | Boolean | Permission was granted |
| `isBiometricTokenSaved` | Boolean | Secure token stored |
| `deviceId` | String | Unique device ID for token matching |

### Methods

| Method | Signature |
|--------|-----------|
| `init()` | `(callback?: () => void) => BiometricManager` |
| `requestAccess()` | `(params: {reason?: String}, callback?: (granted: Boolean) => void) => BiometricManager` |
| `authenticate()` | `(params: {reason?: String}, callback?: (ok: Boolean, token?: String) => void) => BiometricManager` |
| `updateBiometricToken()` | `(token: String, callback?: (ok: Boolean) => void) => BiometricManager` |
| `openSettings()` | `() => BiometricManager` |

`reason`: 0-128 chars. `updateBiometricToken("")` removes the token.

---

## Accelerometer

Available from Bot API 8.0+.

| Member | Type/Signature | Notes |
|--------|----------------|-------|
| `isStarted` | Boolean | |
| `x` | Float | m/s^2 |
| `y` | Float | m/s^2 |
| `z` | Float | m/s^2 |
| `start()` | `(params?: {refresh_rate?: Integer}, callback?: (ok: Boolean) => void) => Accelerometer` | 20-1000ms, default 1000 |
| `stop()` | `(callback?: (ok: Boolean) => void) => Accelerometer` | |

---

## DeviceOrientation

Available from Bot API 8.0+.

| Member | Type/Signature | Notes |
|--------|----------------|-------|
| `isStarted` | Boolean | |
| `absolute` | Boolean | True = absolute orientation |
| `alpha` | Float | Z-axis rotation (radians) |
| `beta` | Float | X-axis rotation (radians) |
| `gamma` | Float | Y-axis rotation (radians) |
| `start()` | `(params?: {refresh_rate?: Integer, need_absolute?: Boolean}, callback?: (ok: Boolean) => void) => DeviceOrientation` | 20-1000ms, default 1000 |
| `stop()` | `(callback?: (ok: Boolean) => void) => DeviceOrientation` | |

---

## Gyroscope

Available from Bot API 8.0+.

| Member | Type/Signature | Notes |
|--------|----------------|-------|
| `isStarted` | Boolean | |
| `x` | Float | rad/s |
| `y` | Float | rad/s |
| `z` | Float | rad/s |
| `start()` | `(params?: {refresh_rate?: Integer}, callback?: (ok: Boolean) => void) => Gyroscope` | 20-1000ms, default 1000 |
| `stop()` | `(callback?: (ok: Boolean) => void) => Gyroscope` | |

---

## LocationManager

Available from Bot API 8.0+. Initialize with `init()` before using.

| Member | Type/Signature | Notes |
|--------|----------------|-------|
| `isInited` | Boolean | |
| `isLocationAvailable` | Boolean | |
| `isAccessRequested` | Boolean | |
| `isAccessGranted` | Boolean | |
| `init()` | `(callback?: () => void) => LocationManager` | |
| `getLocation()` | `(callback: (data: LocationData\|null) => void) => LocationManager` | null if denied |
| `openSettings()` | `() => LocationManager` | User interaction required |

**LocationData:** `{ latitude, longitude, altitude?, course?, speed?, horizontal_accuracy?, vertical_accuracy?, course_accuracy?, speed_accuracy? }` — all Float, nullable except lat/lng.

---
