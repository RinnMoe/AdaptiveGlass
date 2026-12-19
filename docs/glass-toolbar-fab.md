# GlassToolbar and GlassFloatingActionButton

`adaptiveglass-material3` adds two experimental, minimal glass controls:
`GlassToolbar` and `GlassFloatingActionButton`. Both are opt-in with
`@ExperimentalAdaptiveGlassApi`. Stock Material 3 remains the right choice for
ordinary app bars and buttons.

```kotlin
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassFloatingActionButton
import moe.rinn.adaptiveglass.material3.GlassIcon
import moe.rinn.adaptiveglass.material3.GlassToolbar
import moe.rinn.adaptiveglass.material3.GlassToolbarAction

GlassControlsBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
    Box(Modifier.fillMaxSize()) {
        // Draw visible Compose backdrop content here, behind both controls.
        Column(Modifier.fillMaxSize()) {
            GlassToolbar(
                title = "Project gallery",
                navigation = GlassToolbarAction(
                    icon = GlassIcon.Back,
                    contentDescription = "Back to projects",
                    onClick = ::navigateBack,
                ),
                actions = listOf(
                    GlassToolbarAction(GlassIcon.Drop, "Filter projects", ::filter),
                    GlassToolbarAction(GlassIcon.Add, "Create project", ::create),
                ),
                enabled = controlsEnabled,
            )
            // Remaining screen content.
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

`GlassToolbarAction` holds one semantic `GlassIcon`, a localized
`contentDescription` and the caller's `onClick`. `GlassToolbar` accepts one
visible `title`, an optional leading `navigation` action, a list of trailing
`actions` and a toolbar-wide `enabled`. Navigation destinations and back-stack
changes belong to the caller; neither component opens or mutates navigation.
`GlassIcon.Back` was added to the shared icon vocabulary for the leading
action and is also available to the existing buttons.

## Layout and insets

| Item | Android | iOS |
| --- | --- | --- |
| Toolbar width | Fills the available width by default. An external `Modifier.width` or `padding` constrains it. | Same Compose constraints. |
| Toolbar height | Upstream Material 3 `TopAppBar` content height (64 dp) plus its default top/horizontal window insets. | 64 dp content plus a top/horizontal safe-drawing inset reservation. |
| Inset ownership | Upstream top bar draws its container behind the top system inset and places actions below it. Parent-consumed insets reduce the bar inset. | Compose reserves the inset in layout; the native overlay extends behind the unconsumed top inset and lays out its content below it. Horizontal insets come from UIKit's safe area where the host provides them. |
| Title | Single line, Material `titleLarge`, ellipsized at the end. | Single line, UIKit headline Dynamic Type, tail-truncated. |
| Actions | 48 dp Material `IconButton` targets with `onSurface` content color. | 48 x 48 pt native `UIButton` targets, laid out left-to-right. |
| FAB | At least 56 x 56 dp, upstream Material 3 FAB shape (`CircleShape`). | At least 56 x 56 pt, native effect view clipped to a circle radius of half the smaller measured side. |

The title stays accessible as its full string when visually ellipsized. A
narrow width reduces the title's available width first; the navigation and
action buttons keep their touch targets. The default full-width bar and
action/FAB targets were measured in the Android verification below. On iOS
the host must keep foreground Compose content from overlapping a native
overlay control; the controls themselves occupy their Compose bounds.

Use `Modifier` for ordinary external sizing, padding, alignment and placement.
Arbitrary Compose content slots, shapes, custom colors, drawing modifiers,
pointer-input modifiers, platform-specific styling and container fusion are
outside this contract. Do not place a native overlay under an arbitrary
`UINavigationBar` or assume `GlassLayout.Ios` floating-bar layout: the portable
toolbar is a whole glass bar and a semantic action list.

## Interaction, enabled state and callbacks

- `GlassToolbar` exposes at most one callback per activation of each enabled
  action. `enabled = false` mutes the title, disables every action, publishes
  disabled button semantics and dispatches no callback. The title is static
  content, not a button.
- `GlassFloatingActionButton` exposes `onClick` once per activation. `enabled`
  switches between the prominent interactive style and an untinted, muted
  disabled style on Android. On iOS it disables the native button, clears its
  target callback and disables user interaction on the native effect container.
  Disabled semantics come from UIKit.
- Callbacks are updated across recomposition. On iOS the native action target
  receives the current closure and release removes its target/actions before
  clearing the reference. On Android upstream clickable/ripple and Material 3
  semantics are retained.
- The icons are decorative for the caller-supplied labels: action and FAB
  `contentDescription` values are the localized accessible names. Supply
  localized titles and descriptions. Do not rely on a fixed English string.

## Platform rendering and fallback

| Platform | Toolbar | Floating action button |
| --- | --- | --- |
| Android API 33+ AGSL (`AndroidAgsl`) | Upstream `TopAppBar(layout = GlassLayout.Material)` with `GlassMaterialDefaults.toolbar` and rectangle shape over `GlassControlsBackdrop`. | Upstream `FloatingActionButton` with `GlassMaterialDefaults.regular` tinted with `primary` at `0.86f` and `onPrimary` glyph. |
| Android API 24-32 (`AndroidVisualFallback`) | Upstream toolbar material falls back to its non-sampling gradient/rim. | Upstream FAB glass falls back to its non-sampling prominent gradient/rim. |
| iOS 26+ (`AppleLiquidGlass`) | Core `createUIKitGlassEffectView()` (`UIGlassEffect`) with native `UILabel` and `UIButton` children. | Same native effect factory clipped to a circle with a native `UIButton` child. |
| iOS 17.5 through pre-26 (`AppleSystemMaterial`) | Core factory returns `UIBlurEffect(.systemMaterial)` with the same UIKit controls. | Same factory returns `UIBlurEffect(.systemMaterial)` with the same UIKit button. |

Android delegates drawing and fallback to LiquidGlass 1.0.0. No shader is
copied. The standalone Android FAB uses upstream `FloatingActionButton` when
enabled. Upstream's FAB has no `enabled` parameter and always requests
interactive glass; when disabled this wrapper therefore uses upstream's
clickable `Surface(enabled = false, glass = GlassMaterialDefaults.regular)`
with the same `CircleShape`, which preserves the disabled semantics and
non-interactive material. This is the only fidelity difference from a
hypothetical enabled-only upstream FAB.

iOS intentionally does not wrap Compose content in UIKit or pretend to be an
arbitrary native slot. The title is a native `UILabel`; actions and the FAB are
native `UIButton`s with native SF Symbols (`plus`, `drop`, `chevron.backward`).
The material is the system `UIGlassEffect` or system blur from the existing
core factory, not a custom imitation. Consequences:

- Android colors follow the Material theme (`onSurface` title/actions,
  primary-tinted enabled FAB, disabled regular glass). iOS colors and metrics
  follow UIKit appearance and Dynamic Type; the iOS FAB is untinted system
  glass with the system button tint rather than the Android primary tint.
- Android text is Compose Material `Text`; iOS is a native label with the
  Dynamic Type headline font. Long titles truncate rather than wrap.
- iOS lays out its native toolbar children left-to-right. Automatic RTL mirror
  of the native toolbar composition has not been implemented or verified.
  Callers serving RTL locales should treat that as a known platform limit.
- iOS uses the existing core material factory unchanged. Its
  `UIGlassEffect.isInteractive` value is always true when the factory creates
  the effect; disabling the wrapper clears callbacks and user interaction on
  the effect view. No new Swift/cinterop factory API was added.

### Hosts and first-frame behavior

On Android, place both controls inside `GlassControlsBackdrop` (or a
`GlassBackdrop` / upstream `LiquidGlassTheme`) with visible Compose backdrop
content behind them. Mount the host and controls together on initial
composition. Without a `LiquidGlassTheme`, upstream draws its frosted
stand-in and logs a warning; this is upstream behavior, not a portable no-host
contract.

`platformGlassMaterial()` / `glassMaterialFor(host)` describe capability, not
completed paint. On API 33+ upstream `GlassRegion` registers foreground
entries via `DisposableEffect` and compiles its `RuntimeShader` on first use.
In local API 35 software-rendered emulator runs the new controls took several
seconds (13.5 s in the recorded cold run) before the first painted glass frame
was visible to host polling. API 24 and API 32 fallback runs painted in
1.6 s and 4.5 s respectively. This is a first-frame latency observation, not a
VSYNC or GPU latency measurement. Consumers must not infer "painted" from the
enum. The same known G1.5 first-frame limitation applies to the new path; no
full historical matrix was repeated.

On iOS, present the Compose host in the active UIKit window. The controls use
`UIKitView` overlays with native accessibility enabled and non-cooperative
interaction. The system material samples the Compose canvas; the caller must
provide the visible backdrop behind the controls and align UIKit appearance
(`overrideUserInterfaceStyle` or system appearance) with the Compose theme.
The sample's `onDarkChanged` callback mirrors the probe theme onto system bars
(Android) and interface style (iOS). The components themselves do not change
status-bar appearance.

## Example and verification entry points

The independent sample probe is `ToolbarFabProbe` in `:sample`.

- Android: launch `moe.rinn.adaptiveglass.sample.android/.MainActivity` with
  `--ez toolbar-fab-probe true`; it opens directly instead of the old spike.
  `androidApp/verify-toolbar-fab-emulator.py --serial emulator-NNNN --apk
  androidApp/build/outputs/apk/debug/androidApp-debug.apk --evidence DIR`
  runs the probe only on a dedicated emulator. It verifies cold paint,
  layout/insets, 48 dp/56 dp targets, enabled/disabled semantics and callback
  counts, dark theme, narrow/long-title truncation, large system font (1.5x),
  removal/restoration cleanup, activity recreation, screenshot difference
  against the uncovered backdrop, and on API 33+ an ART method trace containing
  `createGlassRenderEffect` and `RuntimeShader`. It writes screenshots, UI
  dumps, the trace and `run.json`.
- iOS: launch with `--toolbar-fab-probe`. `ToolbarFabTests.testToolbarFab`
  drives light/dark, disabled, narrow/long title, removal/restoration,
  callbacks, 48/56 pt targets and native inspection of `UIGlassEffect` /
  `UIBlurEffect` view class, corner radius, title clipping and release.
  `testToolbarFabLargeText` launches with an accessibility Dynamic Type
  category. `iosApp/ci/simulator.sh` includes `testToolbarFab` in the legacy
  runtime run; `simulator-light` runs both new tests.

Android helper unit tests live in
`androidApp/test_verify_toolbar_fab_emulator.py` and run in the CI Android job.
See [RIN-49 self-review](rin-49-self-review.md) for the actual commit SHA,
evidence digests, API/ABI diff, platform limits and self-review.
