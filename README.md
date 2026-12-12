# AdaptiveGlass

Platform-adaptive glass components for Compose Multiplatform.

AdaptiveGlass is in technical feasibility evaluation for Android and iOS.
Both sample apps retain the shared Compose Material 3 counter and expose
platform-specific glass experiments:

- [Android](docs/spikes/android-liquidglass.md): published LiquidGlass 1.0.0
  artifacts, AGSL rendering on API 33+ and upstream fallback on API 24–32.
  Emulator evidence covers API 24, 32 and 35.
- [iOS](docs/spikes/ios-liquidglass.md): UIKit and SwiftUI native glass
  overlays over Compose on iOS 26+, with native material fallback on older
  supported systems. The deployment target is iOS 17.5. Simulator evidence
  covers 17.5, 18.5 and 26.4.1; physical-device acceptance is still pending.

These are feasibility experiments, not released reusable components or a
guarantee of every supported device/runtime combination.

Build the Android sample with `./gradlew :androidApp:assembleDebug`
(`gradlew.bat` on Windows). See [development](docs/development.md)
for toolchain requirements, tests, and the iOS Simulator build.

The Android host consumes [LiquidGlass by Shayan](https://github.com/shayann07/liquidglass).
The shared Compose source set does not depend on the Android-only artifacts.

Licensed under the [Apache License 2.0](LICENSE).
