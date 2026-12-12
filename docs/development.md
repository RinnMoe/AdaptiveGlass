# Building the samples

Use Temurin JDK 21 and the checked-in Gradle Wrapper. Android builds also
need the Android SDK with `platforms;android-37.0` and `build-tools;36.0.0`.
Set `ANDROID_HOME` or let Android Studio create the ignored `local.properties`.
For iOS builds, use an Apple silicon Mac with Xcode 26.4.1 and the iOS 26.4 SDK.

## Toolchain

| Component | Selected version |
| --- | --- |
| Kotlin, KMP plugin, Compose compiler | 2.4.21 |
| Compose Multiplatform | 1.12.2 |
| Official Compose Multiplatform Material 3 | 1.9.0 |
| Android Gradle Plugin | 9.3.1 |
| Gradle Wrapper | 9.5.0, with distribution SHA-256 |
| CI JDK | Temurin 21.0.13.1+2 |
| Android compile / target / min SDK | 37.0 / 37 / 24 |
| Android SDK Build Tools | 36.0.0 |
| iOS deployment target | 17.5 |
| Apple CI | `macos-26` (arm64), Xcode 26.4.1, iOS and Simulator SDK 26.4 |

Kotlin 2.4.21 aligns with the Kotlin version declared by upstream LiquidGlass
while keeping Xcode 26.4 in the supported Kotlin/Native matrix. AGP 9.3.1 is within
that matrix and supports API 37 with Gradle 9.5.0. The Compose compiler matches
Kotlin, and the shared UI uses the stable Material 3 artifact published by
JetBrains. See the [KMP compatibility matrix](https://kotlinlang.org/docs/multiplatform/multiplatform-compatibility-guide.html),
[Compose compatibility guide](https://kotlinlang.org/docs/multiplatform/compose-compatibility-and-versioning.html),
[AGP release notes](https://developer.android.com/build/releases/agp-9-3-0-release-notes),
and [macOS runner image](https://github.com/actions/runner-images/blob/main/images/macos/macos-26-arm64-Readme.md).
The [Ubuntu runner image](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)
supplies both configured Android SDK packages.

`:sample` owns the shared Material 3 UI, counter tests, and arm64 iOS framework.
`:androidApp` owns the Android application and its activity dependency. This
keeps the Android application plugin separate from the
[Android KMP library plugin](https://developer.android.com/kotlin/multiplatform/plugin).
The SwiftUI app uses [KMP direct Xcode integration](https://kotlinlang.org/docs/multiplatform/multiplatform-direct-integration.html)
to link the static sample framework. Gradle resolves plugins from Google,
Maven Central, and the Gradle Plugin Portal, and libraries from Google and
Maven Central.

The app, UI test target and Kotlin/Native sample framework target iOS 17.5.
This is the chosen project minimum, based on the oldest successfully tested
Simulator runtime; iOS versions below 17.5 are out of scope. The prebuilt
Skiko Simulator ICU object still has an 18.5 minimum-version marker. See the
[iOS spike](spikes/ios-liquidglass.md) for historical evidence, the warning
and the distinction between build settings and runtime coverage.

## Android

```sh
./gradlew --version
./gradlew :androidApp:assembleDebug :sample:testAndroidHostTest
./gradlew :androidApp:dependencies --configuration debugRuntimeClasspath
```

On Windows, use `gradlew.bat`. The APK is under
`androidApp/build/outputs/apk/debug/`. To run the sample, open the repository in
Android Studio and run the `androidApp` configuration on an emulator running
API 24 or later. The Android host opens the [glass spike](spikes/android-liquidglass.md).
Choose **Original counter**, then tap **Increment** to exercise the G0.1 baseline.

## iOS

```sh
export DEVELOPER_DIR=/Applications/Xcode_26.4.1.app/Contents/Developer
./gradlew :sample:linkDebugFrameworkIosSimulatorArm64
xcodebuild -project iosApp/AdaptiveGlass.xcodeproj -scheme AdaptiveGlass \
  -configuration Debug -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath iosApp/build CODE_SIGNING_ALLOWED=NO build
```

For interactive development, open the project in Xcode, select the
`AdaptiveGlass` scheme and an arm64 iOS Simulator, then run the app. Configure
an iOS Simulator runtime in Xcode if one is missing.

[GitHub Actions](https://github.com/RinnMoe/AdaptiveGlass/actions) runs the
Android debug build and counter tests. The [Android spike](spikes/android-liquidglass.md)
records emulator coverage on API 24, 32 and 35, upstream shader/fallback
behavior and the limits of emulator evidence.

The Apple jobs build the arm64 Simulator and device apps, run Simulator UI
tests, and collect screenshots, logs, and the unsigned device build. The
Simulator script can also be run with `LEGACY_RUNTIME=17.5` or `18.5` (or
selected using the workflow dispatch input). An explicitly requested runtime
must be available and its tests must pass; routine runs may lack a legacy runtime.
Use the run logs to identify the actual runner, SDK, Simulator runtime and
commit. The [iOS spike](spikes/ios-liquidglass.md) records historical runtime
coverage and the status of device, cross-layer sampling, and compatibility
checks. Physical-device acceptance is still pending. The named runner images
and Android SDK package revisions can change.

## Android upstream

[LiquidGlass v1.0.0](https://github.com/shayann07/liquidglass/releases/tag/v1.0.0)
uses Kotlin 2.4.21, CMP 1.12.2, AGP 9.3.2, Gradle 9.8.1, and Android
compile/target/min SDK 37.1/37/24 in its
[tagged build](https://github.com/shayann07/liquidglass/blob/v1.0.0/gradle/libs.versions.toml).

Maven Central publishes `dev.shayxo.liquidglass:liquidglass:1.0.0` and
`dev.shayxo.liquidglass:liquidglass-material3:1.0.0`. Gradle Module Metadata
selects the corresponding `-android` AAR variants. Both declare Kotlin stdlib
2.4.21 and, on their runtime variants, Compose runtime, foundation, and UI
1.12.2. The Material 3 variant additionally declares the core artifact, CMP
Material 3 1.9.0, and NavigationEvent Compose 1.1.0. See the published
[core POM, module metadata, and AAR](https://repo.maven.apache.org/maven2/dev/shayxo/liquidglass/liquidglass-android/1.0.0/)
and [Material 3 files](https://repo.maven.apache.org/maven2/dev/shayxo/liquidglass/liquidglass-material3-android/1.0.0/).

The AARs declare min SDK 24 in their manifests, use Java 11 class files,
and record a compile SDK floor of 37.0, extension 0, and an AGP metadata
floor of 1.0.0. The latter is a metadata field and does not capture the
transitive toolchain requirements. AndroidX Compose 1.12 requires API 37 at
compile time and AGP 9 per
[Android's Compose setup guide](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler).
In a temporary checkout, adding the Material 3 artifact to the Android host
resolved both published Android variants without unresolved dependencies.
`:androidApp:checkDebugAarMetadata` passed on the selected baseline.
The shared sample has no LiquidGlass dependency; the Android host consumes
the published core and Material 3 artifacts only.

Upstream declares [Apache-2.0](https://github.com/shayann07/liquidglass/blob/v1.0.0/LICENSE)
and its [NOTICE](https://github.com/shayann07/liquidglass/blob/v1.0.0/NOTICE)
contains Shayan's copyright and upstream acknowledgments. The Android APK
includes both upstream files under `assets/licenses/liquidglass/`.
