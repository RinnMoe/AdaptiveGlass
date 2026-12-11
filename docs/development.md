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
| iOS deployment target | 15.0 |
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

The Xcode sample uses iOS 15.0 to match the deployment version of the
Kotlin/Native objects in the linked framework.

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
Android debug build and counter tests, and builds and links the unsigned iOS
Simulator app. The jobs record runner and toolchain versions. The named runner
images and Android SDK package revisions can change, so use the logs to identify
what a specific run used. Verification covers an Android clean checkout,
host-side counter tests, and a launch and counter tap on an Android 15
(API 35) x86_64 emulator. The iOS job verifies compilation and linking.
Simulator interaction, iOS device behavior, platform glass rendering and
cross-layer sampling, native dependency distribution, and Maven namespace
ownership require separate validation.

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
The G0.1 shared sample has no LiquidGlass dependency. RIN-42 adds it to
the Android host only.

Upstream declares [Apache-2.0](https://github.com/shayann07/liquidglass/blob/v1.0.0/LICENSE)
and its [NOTICE](https://github.com/shayann07/liquidglass/blob/v1.0.0/NOTICE)
contains Shayan's copyright and upstream acknowledgments. The Android APK
includes both upstream files under `assets/licenses/liquidglass/`.
