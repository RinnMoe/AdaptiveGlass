# AdaptiveGlass G1.1 foundation

`adaptiveglass-core` owns the capability queries, Android backdrop and iOS UIKit
interop. Its Android runtime uses LiquidGlass 1.0.0. The iOS bridge uses the G0
Swift availability factory, built once for each arm64 target and carried inside
that target's cinterop KLIB. Supported consumers link a static Kotlin/Native
framework. SwiftPM, a separate app-side factory and global registration are
unnecessary for this path.

`adaptiveglass-material3` depends on core and owns the portable icon vocabulary
and the Android upstream Material 3 dependency. The library publishes no glass
controls in G1.1. Stock Material 3 remains available directly from Compose.

## Common API

- `platformGlassMaterial()` reports the OS-selectable path. `glassMaterialFor(host)`
  checks whether the declared arrangement can use that path. The caller supplies
  `GlassHost.AndroidBackdrop`, `GlassHost.UIKitOverlay` or `GlassHost.None`.
- On Android API 33+, `AndroidAgsl` selects upstream RuntimeShader. API 24–32
  selects `AndroidVisualFallback`, which renders a gradient without sampling.
- On iOS 26+, `AppleLiquidGlass` selects `UIGlassEffect`. On iOS 17.5 through
  pre-26 releases, `AppleSystemMaterial` selects `UIBlurEffect(.systemMaterial)`.
  An unsupported version or incompatible declared host yields `Unavailable`.
- `GlassBackdrop(background, dark, content)` provides the upstream Android
  backdrop scope. Pass the app's current background and theme mode. On iOS it
  passes through the Compose content. UIKit appearance controls native material.
- `GlassIcon.Add` and `GlassIcon.Drop` are experimental semantic icon values.
  Accessibility labels come from the caller.

Host selection describes eligibility. Actual visibility and sampling depend on
placement, backdrop layout and platform rendering. The evidence is scoped to
the test layouts and simulator or emulator versions recorded in
[G0](spikes/distribution.md). Android API 33 is a version boundary by code.
Physical device and graphics behavior remain unverified.

## UIKit extension

Use the experimental `moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView()`
on the UI thread to create the native view for an overlay. UIKit children go
into its `contentView`. The embedding host owns geometry, accessibility,
interaction and cleanup of callbacks. The consumer probe detaches its target
and callback on release. The existing Sample keeps its UIKit placement
comparison and SwiftUI hosting probe and links the same core factory. Native
factory and cinterop declarations are platform implementation details.

## Component handoff

RIN-46 can implement buttons with text, an optional semantic `GlassIcon` (a
required icon and localized content description for icon-only buttons), an
`onClick` callback, default-enabled state, and ordinary size and placement
constraints. Map the icon to native artwork per platform and keep the native
callback current across recomposition. The supported layout portion of
`Modifier` should be documented by each component. Test minimum touch size,
disabled semantics, accessibility and callback cleanup before offering
additional parameters.

RIN-47 can independently use the capability and host APIs. Its supported
content, placement and shape need component-specific verification.
Universal Compose slots, drawing modifiers, native shape equivalence, unified
shader parameters, fusion and native navigation are outside this API.

## Distribution decision

Use Maven filesystem publication and Gradle Module Metadata to select Android,
iosArm64 and iosSimulatorArm64. Upstream Android libraries are target-specific
runtime dependencies. Publish tagged upstream LICENSE and NOTICE with the
root artifacts. The G0 distribution spike is recoverable at its
[accepted source snapshot](https://github.com/RinnMoe/AdaptiveGlass/tree/5cf300e46e63ef947e8766ddc092c454b0a93b43/distribution-spike).
Current probes compile against the formal modules. Pure Swift and dynamic
framework consumers are outside the validated scope. Publishing rights for
the Maven Central namespace are a release prerequisite.
