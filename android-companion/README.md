# VoxVerifyAI LiveCall Shield — Android Companion Prototype

Kotlin + Jetpack Compose companion project implementing the permission-respecting Android side of **VoxVerifyAI LiveCall Shield**.

## Included Components

- `app/src/main/AndroidManifest.xml` — Minimal permissions (`SYSTEM_ALERT_WINDOW`, `FOREGROUND_SERVICE_MEDIA_PROJECTION`, `POST_NOTIFICATIONS`, `INTERNET`), `allowBackup="false"`, `usesCleartextTraffic="false"`.
- `OverlayShieldService.kt` — Foreground service hosting the draggable semi-transparent floating shield icon, compact risk panel (`GREEN` / `YELLOW` / `RED` / `GREY`), persistent notification, and Pause/Resume/Stop controls.
- `VoxVerifyApiClient.kt` — Retrofit/OkHttp HTTPS client connecting to `/api/livecall/sessions/*` with Bearer token auth and ephemeral JPEG crop uploads.

## Honest Platform Limitations

1. WhatsApp does **not** expose internal call audio/video streams to third-party apps.
2. Protected surfaces (`FLAG_SECURE`) return black frames to `MediaProjection`.
3. `AudioPlaybackCapture` blocks VoIP streams (`USAGE_VOICE_COMMUNICATION`).
4. Android 14+ requires per-session user consent for `MediaProjection` and shows system privacy indicators.

## Build Instructions

> Note: Android SDK, `gradle`, `javac`, and `adb` were not installed on the build host during generation, so APK compilation must be verified in Android Studio.

1. Open `android-companion/` in **Android Studio Hedgehog+**.
2. Sync Gradle with `minSdk = 26`, `targetSdk = 34`, Retrofit, OkHttp, and Compose Material 3.
3. Configure your deployed HTTPS backend URL in `BuildConfig.VOXVERIFY_API_URL`.
4. Install onto a physical Android device and grant overlay + per-session screen capture consent.
