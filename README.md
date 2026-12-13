# AdaptiveGlass

Platform-adaptive glass components for Compose Multiplatform.

The development baseline includes platform capability queries, the Android
LiquidGlass backdrop and a UIKit native material factory. Android uses
upstream LiquidGlass on API 24 and later. iOS supports native Liquid Glass on
iOS 26 and native system material back to iOS 17.5.

- `adaptiveglass-core` provides the capability and platform integration APIs.
- `adaptiveglass-material3` provides the experimental icon contract and owns the
  Android upstream Material 3 delegate dependency. Glass controls are under
  development. It also provides a [passive GlassSurface](docs/glass-surface.md).
  Use stock Material 3 directly for ordinary controls.
- Android and iOS samples and the external Maven consumer exercise the platform
  paths with test probes.

[API and architecture](docs/api-foundation.md) ·
[Build and verify](docs/development.md) ·
[Android G0](docs/spikes/android-liquidglass.md) ·
[iOS G0](docs/spikes/ios-liquidglass.md) ·
[Distribution G0](docs/spikes/distribution.md)

Licensed under Apache-2.0. The Android distribution carries upstream
LiquidGlass LICENSE and NOTICE.
