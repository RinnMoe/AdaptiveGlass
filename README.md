# AdaptiveGlass

Platform-adaptive glass components for Compose Multiplatform.

AdaptiveGlass is in technical feasibility evaluation for Android and iOS.
The current sample runs the same Compose Material 3 counter in an Android
activity and a SwiftUI iOS app. Glass rendering, reusable components, and
published artifacts are outside this baseline.

Build the Android sample with `./gradlew :androidApp:assembleDebug`
(`gradlew.bat` on Windows). See [development](docs/development.md)
for toolchain requirements, tests, and the iOS Simulator build.

The planned Android implementation uses the published
[LiquidGlass by Shayan](https://github.com/shayann07/liquidglass)
dependency. This baseline sample has no LiquidGlass dependency.

Licensed under the [Apache License 2.0](LICENSE).
