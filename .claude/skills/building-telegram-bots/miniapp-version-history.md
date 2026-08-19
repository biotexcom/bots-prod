# Mini App SDK version history

## Contents

- [Bot API 6.0 (initial WebApp support)](#bot-api-60-initial-webapp-support)
- [Bot API 6.1](#bot-api-61)
- [Bot API 6.2](#bot-api-62)
- [Bot API 6.4](#bot-api-64)
- [Bot API 6.7](#bot-api-67)
- [Bot API 6.9](#bot-api-69)
- [Bot API 7.0](#bot-api-70)
- [Bot API 7.2](#bot-api-72)
- [Bot API 7.6](#bot-api-76)
- [Bot API 7.7](#bot-api-77)
- [Bot API 7.8](#bot-api-78)
- [Bot API 7.10](#bot-api-710)
- [Bot API 8.0](#bot-api-80)
- [Bot API 9.0 (April 2025)](#bot-api-90-april-2025)
- [Bot API 9.1 (July 2025)](#bot-api-91-july-2025)
- [Bot API 9.5 (March 2026)](#bot-api-95-march-2026)
- [Bot API 9.6 (April 2026)](#bot-api-96-april-2026)
- [Feature detection pattern](#feature-detection-pattern)

## Version History

Features by Bot API version (WebApp-specific additions only):

### Bot API 6.0 (initial WebApp support)
- `Telegram.WebApp` object, `initData`, `initDataUnsafe`
- `ready()`, `expand()`, `close()`, `sendData()`
- `MainButton` (basic: show, hide, click)
- `themeParams`, `colorScheme`, `viewportHeight`, `viewportStableHeight`
- `themeChanged`, `viewportChanged` events
- `isVersionAtLeast()`

### Bot API 6.1
- `BackButton` (show, hide, onClick, offClick)
- `HapticFeedback` (impactOccurred, notificationOccurred, selectionChanged)
- `setHeaderColor()`, `setBackgroundColor()` — keywords only
- `openInvoice()`, `invoiceClosed` event
- `backButtonClicked`, `settingsButtonClicked` events
- `secondary_bg_color` in ThemeParams

### Bot API 6.2
- `showPopup()`, `showAlert()`, `showConfirm()`
- `popupClosed` event
- `enableClosingConfirmation()`, `disableClosingConfirmation()`

### Bot API 6.4
- `showScanQrPopup()`, `closeScanQrPopup()`, `qrTextReceived` event
- `readTextFromClipboard()`, `clipboardTextReceived` event
- `openLink(url, {try_instant_view})` — Instant View option

### Bot API 6.7
- `switchInlineQuery()`

### Bot API 6.9
- `CloudStorage` (setItem, getItem, getItems, removeItem, removeItems, getKeys)
- `requestWriteAccess()`, `requestContact()`
- `writeAccessRequested`, `contactRequested` events
- `setHeaderColor()` accepts any hex color (not just keywords)

### Bot API 7.0
- `SettingsButton` (show, hide, onClick, offClick)
- New ThemeParams: `header_bg_color`, `accent_text_color`, `section_bg_color`, `section_header_text_color`, `subtitle_text_color`, `destructive_text_color`
- `openTelegramLink()` no longer closes the Mini App

### Bot API 7.2
- `BiometricManager` (init, requestAccess, authenticate, updateBiometricToken, openSettings)
- `biometricManagerUpdated`, `biometricAuthRequested`, `biometricTokenUpdated` events

### Bot API 7.6
- `section_separator_color` in ThemeParams

### Bot API 7.7
- `disableVerticalSwipes()`, `enableVerticalSwipes()`
- `isVerticalSwipesEnabled` property
- `scanQrPopupClosed` event

### Bot API 7.8
- `shareToStory(media_url, params)`

### Bot API 7.10
- `SecondaryButton` (BottomButton type with position: left/right/top/bottom)
- `setBottomBarColor()`, `bottom_bar_bg_color` in ThemeParams
- `hasShineEffect` on BottomButton
- `secondaryButtonClicked` event

### Bot API 8.0
- `requestFullscreen()`, `exitFullscreen()`, `isFullscreen`
- `lockOrientation()`, `unlockOrientation()`, `isOrientationLocked`
- `safeAreaInset`, `contentSafeAreaInset` + CSS variables
- `isActive`, `activated`/`deactivated` events
- `Accelerometer`, `DeviceOrientation`, `Gyroscope` + all sensor events
- `LocationManager` (init, getLocation, openSettings) + events
- `addToHomeScreen()`, `checkHomeScreenStatus()` + events
- `shareMessage()`, `downloadFile()` + events
- `setEmojiStatus()`, `requestEmojiStatusAccess()` + events
- `fullscreenChanged`, `fullscreenFailed` events
- Ed25519 `signature` field in initData

### Bot API 9.0 (April 2025)
- `DeviceStorage` (setItem, getItem, removeItem, clear) — 5MB device-local persistent storage
- `SecureStorage` (setItem, getItem, restoreItem, removeItem, clear) — iOS Keychain / Android Keystore, max 10 items

### Bot API 9.1 (July 2025)
- `hideKeyboard()` — hides on-screen keyboard

### Bot API 9.5 (March 2026)
- `iconCustomEmojiId` on BottomButton — custom emoji icon before button text
- `setParams()` updated with `icon_custom_emoji_id` parameter

### Bot API 9.6 (April 2026)
- `requestChat(req_id, callback)` — chat selection/creation dialog
- `PreparedKeyboardButton` for requesting users/chats from Mini Apps

### Feature detection pattern

```javascript
function hasFeature(feature) {
  const FEATURE_VERSIONS = {
    cloudStorage: "6.9",
    backButton: "6.1",
    hapticFeedback: "6.1",
    settingsButton: "7.0",
    biometrics: "7.2",
    verticalSwipes: "7.7",
    secondaryButton: "7.10",
    fullscreen: "8.0",
    sensors: "8.0",
    location: "8.0",
    deviceStorage: "9.0",
    secureStorage: "9.0",
  };
  const version = FEATURE_VERSIONS[feature];
  return version ? tg.isVersionAtLeast(version) : false;
}
```
