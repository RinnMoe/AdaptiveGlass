# AdaptiveGlass `0.1.0` Preview Release Notes (draft)

> **Draft only.** `0.1.0` has not been tagged, released, or uploaded to Maven
> Central. Publication still requires maintainer authorization and the open
> items in [release-credentials.md](release-credentials.md). Do not publish
> these notes as a GitHub Release until that approval exists.

AdaptiveGlass `0.1.0` is an **experimental preview** for Compose Multiplatform
on Android API 24+ and iOS 17.5+. It is not a `1.0.0` stable release. Most UI
entry points remain `@ExperimentalAdaptiveGlassApi` (`WARNING`). No stable
binary or source ABI is promised before `1.0.0`.

## Highlights

- `adaptiveglass-core`: `GlassHost`, `GlassMaterial`, `platformGlassMaterial()`,
  `glassMaterialFor()`, `GlassBackdrop`, and the iOS
  `createUIKitGlassEffectView()` / `createUIKitGlassContainerView()` factories.
- `adaptiveglass-material3`: experimental `GlassButton`, `GlassIconButton`,
  `GlassFloatingActionButton`, `GlassToolbar`, `GlassIcon`, `GlassSurface`,
  `GlassContainer`, `GlassControlsBackdrop`, and Android-only
  `GlassNavigationBar` (`Material` and `Floating`).
- Android API 33+ uses upstream LiquidGlass AGSL over a Compose backdrop.
  Android API 24–32 uses the upstream non-sampling visual fallback.
- iOS 26+ uses weak-linked `UIGlassEffect`. iOS 17.5–25 uses
  `UIBlurEffect(.systemMaterial)` through the same factory.

## Coordinates

```kotlin
implementation("moe.rinn.adaptiveglass:adaptiveglass-material3:0.1.0")
```

`adaptiveglass-material3` transitively provides `adaptiveglass-core`. Android
also resolves `dev.shayxo.liquidglass:liquidglass-android:1.0.0` and
`liquidglass-material3-android:1.0.0`.

These coordinates are **not** available from Maven Central yet. Resolve them
from the repository that actually contains the `0.1.0` publication: a local
filesystem Maven repository, a composite/source dependency, or a private
Maven repository. Adding only `mavenCentral()` will not find AdaptiveGlass
until a maintainer uploads the release. Most UI entry points require
`@OptIn(ExperimentalAdaptiveGlassApi::class)` or the equivalent compiler
setting.

The checked-in repository version is the `0.1.0` preview candidate. This
draft still describes an unpublished release: no tag, GitHub Release, or
Maven Central upload has been made.

## Tested baseline

Pinned producer/consumer baseline: Kotlin 2.4.21, Compose Multiplatform 1.12.2,
Compose Material 3 1.9.0, AGP 9.3.1, Gradle 9.5.0, JDK 21, Android
`compileSdk 37` / `minSdk 24`, iOS deployment target 17.5, static
Kotlin/Native frameworks, arm64 only.

RIN-56 independently consumed the local `0.1.0` Maven publication. After the
checked-in version and consumer pins moved to `0.1.0`, the same independent
consumer was rerun against the preparation artifacts:

- Android: isolated consumer resolved `0.1.0`, host tests 9/9, debug APK built.
  No Android device/emulator was available in that environment.
- iOS: isolated consumer ran on Simulator iOS 26.4 (`UIGlassEffect`) and
  iOS 17.5 (`UIBlurEffect`); unsigned `iosArm64` compile/link succeeded.

Those Apple runs used the installed Xcode 27.2 / SDK 27.2 on the acceptance
Mac. The documented producer pin remains Xcode 26.4.1. Simulator and unsigned
Device results are not physical-device evidence.

See [rin-56-release-acceptance.md](rin-56-release-acceptance.md),
[0.1.0-publication-prep.md](0.1.0-publication-prep.md) and
[compatibility-matrix.md](compatibility-matrix.md).

## Upgrade from `0.0.0-rin67.1`

1. Change the consumer coordinate from `0.0.0-rin67.1` to `0.1.0`.
2. Keep the pinned toolchain above. This preview does not change public API/ABI.
3. Continue opting in to `@ExperimentalAdaptiveGlassApi` where required.
4. Rebuild against the repository that actually contains `0.1.0`. Neither
   `0.0.0-rin67.1` nor `0.1.0` is on Maven Central until a maintainer
   authorizes the upload.

## Rollback

1. Pin the consumer back to `0.0.0-rin67.1` or the previous local pilot
   coordinate.
2. Refresh dependency resolution and rebuild.
3. After a future public upload, rollback means changing the consumer pin.
   Published Central versions are not deleted.

## Known limitations

The maintainer waived the following untested items as **non-blocking for the
`0.1.0` preview only**. They are **not** verified passes. Simulator results,
unsigned Device builds, and Debug data must not be read as physical-device,
full accessibility, or leak-free evidence.

1. Android API 24–32 fallback performance and R8/minified Release were not
   measured.
2. iOS Reduce Motion / Reduce Transparency were not verified.
3. Full TalkBack / VoiceOver traversal was not performed. This is not a WCAG
   claim.
4. Physical iPhone / iPad execution and performance were not tested.
5. Reliable GPU hardware timing, multi-vendor / API 33 coverage, long soak,
   thermal steady state, and leak proof were not done.

Also still outside the claimed matrix: physical Android coverage beyond the
recorded RIN-95 API 34 device, iOS 18–25 exhaustive runtime coverage, Mac
Catalyst / visionOS / tvOS / watchOS, x86_64 Simulator, dynamic frameworks,
and SwiftPM-only consumers.

## Publication gate

Do not treat this draft as authorization to tag or upload. Before any public
release the maintainer must still confirm `moe.rinn` namespace control, a
production signing key, POM/NOTICE compliance, and the remaining
[release credentials](release-credentials.md) checklist.
