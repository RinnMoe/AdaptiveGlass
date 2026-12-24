# AdaptiveGlass

Platform-adaptive glass components for Compose Multiplatform.

AdaptiveGlass `0.1.0` is an experimental preview. It includes platform
capability queries, the Android LiquidGlass backdrop and a UIKit native
material factory. Android uses upstream LiquidGlass on API 24 and later. iOS
supports native Liquid Glass on iOS 26 and native system material back to
iOS 17.5. This is not a `1.0.0` stable release.

- `adaptiveglass-core` provides the capability and platform integration APIs.
- `adaptiveglass-material3` provides experimental `GlassButton`, `GlassIconButton`,
  `GlassFloatingActionButton`, [GlassToolbar](docs/glass-toolbar-fab.md),
  `GlassIcon`, [passive GlassSurface](docs/glass-surface.md) and the Android-only
  [GlassNavigationBar](docs/glass-navigation-android.md) APIs (Material default and
  [Floating capsule](docs/glass-navigation-floating.md)). Use stock Material 3 directly
  for ordinary controls.
- Android and iOS samples include the combined dual-platform Showcase alongside
  the earlier test probes, and the external Maven consumer exercises the
  `adaptiveglass-material3` coordinate from a local filesystem repository,
  including independent Android Material/Floating navigation and Apple
  UIKit-hosted navigation demos.

[API and architecture](docs/api-foundation.md) ·
[Toolbar and FAB](docs/glass-toolbar-fab.md) ·
[Android navigation](docs/glass-navigation-android.md) ·
[Floating navigation](docs/glass-navigation-floating.md) ·
[External consumer navigation integration](docs/consumer-navigation-integration.md) ·
[Public API/ABI freeze](docs/public-api-freeze.md) ·
[Compatibility matrix](docs/compatibility-matrix.md) ·
[Release engineering](docs/release-engineering.md) ·
[Build and verify](docs/development.md) ·
[0.1.0 Release Notes draft](docs/release-notes-0.1.0.md) ·
[0.1.0 publication prep](docs/0.1.0-publication-prep.md) ·
[0.1.0 preview acceptance](docs/rin-56-release-acceptance.md) ·
[Historical G1 preview readiness](docs/preview-0.1.0-readiness.md) ·
[Android G0](docs/spikes/android-liquidglass.md) ·
[iOS G0](docs/spikes/ios-liquidglass.md) ·
[Distribution G0](docs/spikes/distribution.md)

Licensed under Apache-2.0. The Android distribution carries upstream
LiquidGlass LICENSE and NOTICE.

## Consume `0.1.0`

`0.1.0` is the checked-in preview candidate. It is **not** on Maven Central.
Until a maintainer tags and uploads it, resolve it from a local filesystem
Maven repository, a composite/source dependency, or a private Maven
repository. Adding only `mavenCentral()` will not find AdaptiveGlass.

```kotlin
repositories {
    maven { url = uri("/path/to/adaptiveglass-maven") }
    google()
    mavenCentral()
}

dependencies {
    implementation("moe.rinn.adaptiveglass:adaptiveglass-material3:0.1.0")
}
```

Most UI entry points remain `@ExperimentalAdaptiveGlassApi`. Opt in at the
call site or with the Kotlin compiler opt-in setting. Pin the exact version
and the toolchain in the [compatibility matrix](docs/compatibility-matrix.md).
Produce the local Maven repository with the commands in
[Build and verify](docs/development.md). Known preview limitations are listed
in the [Release Notes draft](docs/release-notes-0.1.0.md).

See [third-party notices](THIRD_PARTY_NOTICES.md) and the
[release credential checklist](docs/release-credentials.md). `0.1.0` has not
been tagged, released, or uploaded to Maven Central. See the
[0.1.0 publication prep](docs/0.1.0-publication-prep.md) checklist and the
[0.1.0 preview acceptance report](docs/rin-56-release-acceptance.md) for the
fixed candidate evidence and known limitations.
