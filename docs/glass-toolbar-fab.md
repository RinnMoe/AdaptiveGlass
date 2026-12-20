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

**Source compatibility of `GlassIcon.Back`:** the new enum entry is
binary-additive, but it is not source-compatible with an exhaustive `when`
over `GlassIcon` that has no `else`. After upgrading, that `when` is no longer
exhaustive and fails to compile because `Back` is not covered; add a `Back`
branch or an `else` branch when updating that source. This does not change
the API's experimental status.

## Layout and insets

| Item | Android | iOS |
| --- | --- | --- |
| Toolbar width | Fills the available width by default. An external `Modifier.width` or `padding` constrains it. | Same Compose constraints. |
| Toolbar height | Upstream Material 3 `TopAppBar` content height (64 dp) plus its default top/horizontal window insets. | 64 dp content plus a top/horizontal safe-drawing inset reservation. |
| Inset ownership | Upstream top bar draws its container behind the top system inset and places actions below it. Parent-consumed insets reduce the bar inset. | Compose reserves the inset in layout; the native overlay extends behind the unconsumed top inset and lays out its content below it. Horizontal insets come from UIKit's safe area where the host provides them. |
| Title | Single line, Material `titleLarge`, ellipsized at the end. | Single line, UIKit headline Dynamic Type, tail-truncated. |
| Actions | 48 dp Material `IconButton` targets with `onSurface` content color. | 48 x 48 pt native `UIButton` targets, laid out left-to-right. |
| FAB | At least 56 x 56 dp, upstream Material 3 FAB shape (`CircleShape`). | At least 56 x 56 pt, native effect view clipped to a circle radius of half the smaller measured side. |

The title stays accessible as its full string when visually ellipsized. Only
the title is compressible: it uses the width left after the actions and may
collapse to zero. Action targets do not automatically collapse, scroll, wrap
or move into an overflow menu.

### Action budget and caller-managed overflow

The caller must provide enough width for the optional `navigation` action and
every entry in `actions`, and must manage overflow outside this component.
There is no generic overflow API.

- Let `W` be the width left for toolbar content after the caller's external
  size/padding constraints and the platform's horizontal safe-area insets,
  `N = actions.size`, and `T >= 0` the desired title area in logical points
  (dp on Android, pt on iOS). The optional navigation action and every
  trailing action require a 48 dp/pt target; they are never removed
  implicitly.
- **iOS, current native layout:** for `N >= 1`, title width is
  `max(0, W - 48*N - 68)` pt with navigation and
  `max(0, W - 48*N - 28)` pt without it. With no trailing actions (`N == 0`),
  the corresponding width is `max(0, W - 72)` or `max(0, W - 32)` pt because
  the action-row gap does not apply. A uniform sufficient budget for any `N`
  is `W >= 48*N + (72 if navigation != null else 32) + T`; for `N >= 1`, the
  slightly tighter `W >= 48*N + (68 if navigation != null else 28) + T` also
  guarantees non-overlapping 48 pt controls and at least the requested `T`
  title width. These constants cover the 4 pt outer trailing margin, 48 pt
  action slots, and title start/gap. For `N >= 1`, the raw button slots alone
  fit from `W >= 48*N + 56` with navigation (or `48*N + 4` without), but those
  tighter bounds leave no title area; below the raw target-fit bound native
  buttons can overlap navigation or be clipped. For example, the tested
  232 pt narrow toolbar with navigation and two actions leaves 68 pt for the
  ellipsized title; with four actions the same 232 pt width would put the
  first trailing target 16 pt inside the navigation target.
- **Android:** layout delegates to upstream Material 3 `TopAppBar`, which owns
  its internal spacing. Budget one 48 dp target per optional navigation action
  and per trailing action, plus upstream spacing/padding and the desired
  title width. This wrapper adds no independent no-overlap numeric guarantee
  below that budget; upstream layout is authoritative.
- These are per-platform width budgets, not a fixed maximum action count. If
  the requested width does not fit the optional navigation action, all
  trailing actions and the desired title area, pass fewer actions or surface
  excess commands through the caller's own overflow menu or other UI outside
  `GlassToolbar`. An undersized toolbar or oversized action list is outside
  this contract: touch targets may overlap, clip or compress and no hit-test
  or accessibility guarantee applies. Evidence covers one navigation action
  plus two trailing actions at the tested widths, not arbitrary lists.

**iOS inset evidence scope:** runtime checks covered portrait layout in the
existing SwiftUI `ComposeSampleView` host on iPhone 17 (402 x 874 pt, iOS
26.4) and iPhone 13 (390 x 844 pt, iOS 17.5). On those runs the native toolbar
reported 402 x 126 pt and 390 x 111 pt respectively: 64 pt content plus the
62 pt or 47 pt top safe inset. The screenshots show the status-bar region as a
separate white system/host area and the glass controls below it; they do not
establish edge-to-edge drawing under the status bar or across other hosts.
Horizontal safe insets were zero in these portrait runs, so nonzero
left/right safe-area handling, landscape, iPad/split view, Dynamic Island side
insets and custom container hosts were not exercised at runtime. The FAB
probe applies the sample's bottom/horizontal `safeDrawing` padding plus 24 dp
and renders above the home indicator; arbitrary host insets are the caller's
responsibility. Nonzero inset behavior therefore follows the Compose/UIKit
inset APIs by construction, not a tested cross-host matrix.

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
