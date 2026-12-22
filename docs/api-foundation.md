# AdaptiveGlass G1.1 foundation

`adaptiveglass-core` owns the capability queries, Android backdrop and iOS UIKit
interop. Its Android runtime uses LiquidGlass 1.0.0. The iOS bridge uses the G0
Swift availability factory, built once for each arm64 target and carried inside
that target's cinterop KLIB. Supported consumers link a static Kotlin/Native
framework. SwiftPM, a separate app-side factory and global registration are
unnecessary for this path.

`adaptiveglass-material3` depends on core and owns the portable icon vocabulary
and the Android upstream Material 3 dependency. The first glass controls are
documented below. Stock Material 3 remains available directly from Compose.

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
- `GlassIcon.Add`, `GlassIcon.Drop` and `GlassIcon.Back` are experimental
  semantic icon values. Accessibility labels come from the caller.
  `GlassIcon.Back` is an additive enum entry: it is binary-additive, but an
  exhaustive `when` over `GlassIcon` with no `else` must add a `Back` branch or
  an `else` branch when upgrading source; without it the `when` is no longer
  exhaustive and that source no longer compiles.

Host selection describes eligibility. Actual visibility and sampling depend on
placement, backdrop layout and platform rendering. The evidence is scoped to
the test layouts and simulator or emulator versions recorded in
[G0](spikes/distribution.md). Android API 33 is a version boundary by code.
Physical device and graphics behavior remain unverified.

## UIKit extension

Use the experimental `moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView()`
on the UI thread to create the native view for an overlay. UIKit children go
into its `contentView`. The embedding host owns geometry, accessibility,
interaction and cleanup of callbacks. The existing Sample keeps its UIKit placement
comparison and SwiftUI hosting probe and links the same core factory. Native
factory and cinterop declarations are platform implementation details.

## Glass controls

Use the experimental material3 API from a Compose Material 3 theme. A
single material3 dependency brings core and the Android LiquidGlass runtime.
Opt in to `moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi` at the call
site or with the Kotlin compiler's opt-in setting.

```kotlin
import moe.rinn.adaptiveglass.material3.GlassButton
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassIcon
import moe.rinn.adaptiveglass.material3.GlassIconButton

GlassControlsBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
    Box {
        // Place visible Compose backdrop content behind the controls in this scope.
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            GlassButton("Add drop", onClick = ::addDrop, icon = GlassIcon.Drop)
            GlassIconButton(GlassIcon.Add, "Add item", onClick = ::addItem)
        }
    }
}
```

Supply localized text. For a text button the visible label also names the
action for accessibility, and its optional icon is decorative. For an icon
button, provide the localized description of the action. Both buttons accept
enabled state and dispatch one callback per activation.

Use `Modifier` for external sizing, padding and placement. Both controls reserve
48 dp when constraints allow. Text buttons start at 160 dp wide. Allow extra
width for larger fonts and longer labels, especially on iOS where the wrapper
uses the size allotted by Compose. The native overlay owns drawing and
accessibility on iOS. Custom content slots, drawing or pointer-input modifiers,
and platform-specific styling are outside the portable controls contract.

Android delegates directly to the upstream Material 3 glass controls.
`GlassControlsBackdrop` forwards to the existing `GlassBackdrop`, wrapping the
drawable backdrop and both controls in one scope. For `GlassButton`, Android sets
`contentColor = MaterialTheme.colorScheme.onPrimary` and `glass =
GlassMaterialDefaults.regular.tint(colors.primary.copy(alpha = 0.86f))` when
enabled (`GlassMaterialDefaults.regular` when disabled). Across the four tested
palettes (`default-light`, `default-dark`, `pastel-dark`, `deep-light`) and
four static backdrop patterns (`stripes`, `solid-light`, `solid-dark`,
`mid-gradient`) on Android API 24/32/33/35 emulators, enabled `GlassButton`
measured `>= 4.64:1` on the screenshot pixel contrast proxy (`glyph-vs-interior`)
without consumer theme overrides; this does not constitute full WCAG or
assistive-technology compliance and does not guarantee arbitrary dynamic
backgrounds. `GlassIconButton` uses untinted `GlassMaterialDefaults.regular`
with `onSurface`; its contrast tracks the sampled backdrop behind the host, so
untinted dark-theme icon buttons require mid/dark backdrops (dark
`GlassIconButton` over `solid-light` measures ~`1.69:1` on AGSL, whereas tested
mid/dark and light combinations measure `>= 3.0:1` on the pixel proxy).

On Android API 33+, `platformGlassMaterial()` and `glassMaterialFor()` report
OS AGSL capability, not visible paint completion. Upstream `GlassRegion` records
foreground content and registers `GlassOverlay` via `DisposableEffect` while
`RuntimeShader` compiles on first use; mount `GlassBackdrop` /
`GlassControlsBackdrop` with all sampled content on initial composition and do
not equate enum return values with visible pixel completion. Limited emulator
runs did not reproduce an earlier external report of a blank initial AGSL panel
(the root cause of that transient external report remains unconfirmed), and
host-polled `screencap` checks do not measure per-frame VSYNC or GPU
first-frame latency.

iOS uses its existing UIKit
overlay and material factory, with native button layout, semantic SF Symbols
and system appearance. The sampled area depends on the host and placement.

## Glass toolbar and floating action button

The same `material3` module adds two experimental controls with semantic,
locale-supplied strings and caller-owned actions:

```kotlin
GlassControlsBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize()) {
            GlassToolbar(
                title = "Project gallery",
                navigation = GlassToolbarAction(GlassIcon.Back, "Back to projects", ::navigateBack),
                actions = listOf(
                    GlassToolbarAction(GlassIcon.Drop, "Filter projects", ::filter),
                    GlassToolbarAction(GlassIcon.Add, "Create project", ::create),
                ),
                enabled = controlsEnabled,
            )
        }
        GlassFloatingActionButton(
            icon = GlassIcon.Add,
            contentDescription = "Create item",
            onClick = ::createItem,
            modifier = Modifier.align(Alignment.BottomEnd).padding(24.dp),
            enabled = controlsEnabled,
        )
    }
}
```

`GlassToolbar` reserves 64 dp of content height plus top/horizontal safe insets,
shows one ellipsized title, an optional leading `navigation` action and trailing
`actions`. `GlassToolbarAction(icon, contentDescription, onClick)` is the
single action value type. `enabled` controls all actions and mutes the title.
Only the title is compressible. The caller must fit the optional navigation
action, every trailing 48 dp target, platform spacing and the desired title
width in the available content width after external padding and horizontal
insets. If they do not fit, the caller must pass fewer actions or manage excess
actions in its own overflow menu/other UI outside `GlassToolbar`; there is no
automatic overflow API and undersized layouts are outside the contract (targets
may overlap or be clipped). Navigation destinations and back-stack state
remain the caller's responsibility; arbitrary content slots, custom styling
and container fusion are not part of the API.

`GlassFloatingActionButton(icon, contentDescription, onClick, modifier, enabled)`
reserves at least 56 dp, exposes one localized accessible name and dispatches
at most one callback per activation. Disabled state is both visual and
semantic and never dispatches `onClick`.

Android uses upstream LiquidGlass 1.0.0 `TopAppBar` with
`GlassLayout.Material` / `GlassMaterialDefaults.toolbar` and the upstream
`FloatingActionButton` with regular glass tinted with primary at `0.86f`
(mirroring the hardened `GlassButton` treatment). Because upstream's FAB has no
enabled parameter, the disabled state delegates to its clickable
`Surface(enabled = false, glass = GlassMaterialDefaults.regular)`; API 33+
uses AGSL and API 24-32 uses the upstream visual fallback without copied
shaders. iOS uses native `UILabel`/`UIButton` children inside
`createUIKitGlassEffectView()`: `UIGlassEffect` on iOS 26+, system material
blur on supported older releases. iOS title metrics/colors follow UIKit and
its FAB is untinted system glass; its hand-laid native toolbar is currently
left-to-right. No core public type, Swift factory or cinterop API changed.
See [GlassToolbar and GlassFloatingActionButton](glass-toolbar-fab.md) for the
complete layout, inset, interaction, accessibility and platform-difference
contract, including the per-platform action-budget preconditions and the
limited scope of the iOS inset runtime evidence.

## Android glass navigation bar

`GlassNavigationBar` is an experimental, Android-only API in
`adaptiveglass-material3`'s `androidMain` (not common metadata, iOS or a
cross-platform navigation framework). It delegates to LiquidGlass 1.0.0's
Material 3 `NavigationBar(layout = GlassLayout.Material)` and its
`GlassLayout.Material` item path. A `GlassNavigationItem` carries the consumer's
icon slot, visible label, localized accessible name, selected flag, enabled
flag and `onClick`; the caller owns routing and the back stack. The component
has no back handler and still calls `onClick` for the already-selected item.
`host = GlassHost.AndroidBackdrop` inside `GlassControlsBackdrop` selects the
AGSL path on API 33+ and the upstream non-sampling fallback on API 24–32.
The additive `GlassNavigationLayout` overload keeps that original four-parameter
entry point as the Material default and selects `Floating` for the upstream
`GlassTabBar` capsule with its real lens, or a non-glass Floating capsule for a
mismatched host. Mismatched hosts render the Material items in stock Material 3
without glass. See [Android glass navigation](glass-navigation-android.md) for the
Material contract, and [Floating glass navigation](glass-navigation-floating.md)
for the increment's insets, disabled/accessibility adapter, limits and evidence.

RIN-47 can independently use the capability and host APIs. Its supported
content, placement and shape need component-specific verification.

## Distribution decision

Use Maven filesystem publication and Gradle Module Metadata to select Android,
iosArm64 and iosSimulatorArm64. Upstream Android libraries are target-specific
runtime dependencies. Publish tagged upstream LICENSE and NOTICE with the
root artifacts. The G0 distribution spike is recoverable at its
[accepted source snapshot](https://github.com/RinnMoe/AdaptiveGlass/tree/5cf300e46e63ef947e8766ddc092c454b0a93b43/distribution-spike).
Current probes compile against the formal modules. Pure Swift and dynamic
framework consumers are outside the validated scope. Publishing rights for
the Maven Central namespace are a release prerequisite.
