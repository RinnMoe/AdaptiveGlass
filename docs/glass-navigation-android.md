# Android glass navigation bar

RIN-52 · G3.1. The fixed baseline is
`9efe4721c4f9b4bea2c10665019f96a92b262bd9`; the development branch is
`codex/rin-52-android-glass-navigation`. This is an experimental, additive,
**Android-only** component in `adaptiveglass-material3`. It does not add a
common API, an iOS component, a navigation framework or a router.

> **Floating increment (2026-12-22):** a second, floating capsule layout is now available
> through `GlassNavigationBar(host, items, layout = GlassNavigationLayout.Floating)`.
> The original four-parameter entry point and the Material implementation described below
> are unchanged and remain the default. See [Floating glass navigation](glass-navigation-floating.md)
> for the additive API, upstream `GlassTabBar` investigation, disabled/accessibility
> adaptation, geometry and evidence. The Material evidence under `docs/evidence/rin-52/`
> is retained unchanged; the increment's evidence is under `docs/evidence/rin-52-floating/`.

## Scope and public contract

`GlassNavigationBar` is a Material 3 bottom navigation bar with LiquidGlass
material. It is declared in `androidMain`, so it is absent from common
metadata and from the iOS targets.

```kotlin
@ExperimentalAdaptiveGlassApi
public class GlassNavigationItem(
    public val icon: @Composable () -> Unit,
    public val label: String,
    public val contentDescription: String,
    public val selected: Boolean,
    public val onClick: () -> Unit,
    public val enabled: Boolean = true,
)

@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassNavigationBar(
    host: GlassHost,
    items: List<GlassNavigationItem>,
    modifier: Modifier = Modifier,
    windowInsets: WindowInsets = NavigationBarDefaults.windowInsets,
)
```

The caller supplies everything stateful and semantic:

- each destination's decorative `icon` slot (for example a Material icon with
  `contentDescription = null`), visible single-line `label` and localized
  accessible `contentDescription`;
- each destination's `selected` and `enabled` state on every composition;
- the `onClick` intended by that destination.

`selected` is not component state. The bar never changes which item is
selected, never pushes or pops a back stack, never installs a `BackHandler`,
never opens a route and never calls a navigation library. `onClick` is delivered
once per activation for an enabled item, including when that item is already
selected. The probe's host decides that a repeated activation scrolls its own
content to the top; another host may ignore it, repeat an action or do
something else. No automatic routing is hidden behind this component.

The icon slot is decorative. The visible label uses the Material 3
`NavigationBarItem` label style, is limited to one line with end ellipsis and
keeps the full supplied `contentDescription` as its accessibility label. The
item role (tab), selected state, disabled state and focusability come from
Material 3. Disabled items report disabled semantics and do not invoke the
callback. Four destinations were exercised; every item takes an equal share of
the available width. There is no automatic overflow, scrolling, wrapping or
maximum count. Material 3 recommends three to five destinations; pass only as
many as fit. A very narrow bar or very long labels are outside an overflow
guarantee (the tested 720 px wide, four-item emulator layout still kept every
item wider than 48 dp). Use `modifier` for external sizing and placement only;
custom slots, colors, indicator shapes, drawing or pointer-input modifiers and
container fusion are outside this contract.

### Usage sketch (host-owned state)

```kotlin
@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
fun ProjectNavigation(
    current: Destination,
    onChoose: (Destination) -> Unit,
    dark: Boolean,
) {
    val scheme = if (dark) darkColorScheme() else lightColorScheme()
    MaterialTheme(colorScheme = scheme) {
        GlassControlsBackdrop(background = scheme.surface, dark = dark) {
            Scaffold(
                containerColor = Color.Transparent,
                bottomBar = {
                    GlassNavigationBar(
                        host = GlassHost.AndroidBackdrop,
                        items = Destination.entries.map { destination ->
                            GlassNavigationItem(
                                icon = { Icon(destination.icon, contentDescription = null) },
                                label = stringResource(destination.label),
                                contentDescription = stringResource(destination.description),
                                selected = destination == current,
                                onClick = { onChoose(destination) },
                            )
                        },
                    )
                },
            ) { padding ->
                // Pass the Scaffold padding to the scrolling content so content
                // scrolls under the bar without adding a second bottom inset.
                LazyColumn(contentPadding = padding) { /* rows */ }
            }
        }
    }
}
```

`ProjectNavigation` is only a presentation sketch. `onChoose` is the host's
own state decision (for example, a real app's `NavController`, a saved
destination stack, a repository, etc.). The probe's tiny stack in
[AndroidNavigationProbe](../sample/src/androidMain/kotlin/moe/rinn/adaptiveglass/sample/AndroidNavigationProbe.kt)
is test-host state, not a router implementation or a routing API.

```kotlin
// Inside the probe host only: a deliberate reselect policy.
if (next == current) scrollState.scrollTo(0) else {
    history += current
    current = next
}
```

## Upstream investigation (LiquidGlass 1.0.0)

The investigation used the pinned Maven Central artifacts and their published
sources (not a newer branch):

| Source | SHA-256 |
| --- | --- |
| `liquidglass-material3-android-1.0.0-sources.jar` | `4db5cda7f130a91aeb85fed81b201be6e27b2d122b54b3e439ca28dc46ac4f26` |
| `liquidglass-android-1.0.0-sources.jar` | `383adfa5a429f485fe428c5aaf403634ac3235ac4ed2c2339a6cac8bd977fffd` |
| cached `liquidglass-material3.aar` | `fdfeff912471f4e1faee5343fb799c1477e63b4ad74c050feecb2d6c591c27a3` |

The tagged v1.0.0 snapshot resolves to upstream commit
`4a71394804dcc39130c6b8386f7e4f2a06d36094`. The relevant public signatures are:

```kotlin
@Composable
fun NavigationBar(
    modifier: Modifier = Modifier,
    containerColor: Color = NavigationBarDefaults.containerColor,
    contentColor: Color = MaterialTheme.colorScheme.contentColorFor(containerColor),
    tonalElevation: Dp = NavigationBarDefaults.Elevation,
    windowInsets: WindowInsets = NavigationBarDefaults.windowInsets,
    layout: GlassLayout = GlassLayout.Ios,
    accessory: (@Composable () -> Unit)? = null,
    onAccessoryClick: () -> Unit = {},
    content: @Composable RowScope.() -> Unit,
)

@Composable
fun RowScope.NavigationBarItem(
    selected: Boolean,
    onClick: () -> Unit,
    icon: @Composable () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    label: (@Composable () -> Unit)? = null,
    alwaysShowLabel: Boolean = true,
    colors: NavigationBarItemColors = GlassNavigationDefaults.itemColors(),
    interactionSource: MutableInteractionSource? = null,
)
```

`GlassLayout.Material` delegates to the Material 3 `NavigationBar` with
`glassEffect(GlassMaterialDefaults.forContainer(Color.Transparent), RectangleShape)`;
its item branch delegates directly to Material 3's `NavigationBarItem`. The
upstream default `GlassLayout.Ios` is a different floating capsule tab bar
built on `GlassTabBar` (lens, hold/drag/fling). Source inspection shows that
layout collects its items with composition locals, ignores the Material
`containerColor`/`tonalElevation` for the capsule, does not forward
`interactionSource`, and its per-tab `selectable` in `GlassTabBar` has no
`enabled` parameter (the upstream wrapper only gates the selection callback).
This round therefore wraps only the Material layout, matching the Android
Material 3 behaviour and the earlier `GlassToolbar(layout = GlassLayout.Material)`
decision; the iOS-style `GlassTabBar` layout is not part of this API or its
verification.

`GlassMaterialDefaults.forContainer(Color.Transparent)` resolves to upstream
regular glass. On API 33+ `glassEffect` uses the AGSL recording of the
`GlassBackdrop`/`LiquidGlassTheme` scope; on API 24–32
`LiquidGlassSupport.hasShaders` is false and upstream's `drawGlassFallback`
draws its rim-lit tinted surface without reading the backdrop. No shader,
gradient, refraction or fallback is copied or reimplemented here. One
detail matters for the sampling check: upstream's fallback base
`GlassStyle.fallbackSurface = 0xF2141416` is about 95% opaque, not 100%.
Shifting the backdrop changed the API 24–32 bar pixels by only 0.3–1.1 mean
absolute difference (8-bit channel scale, compared with 12.2–54.1 on AGSL),
consistent with that alpha and with no sampling; it is not a second glass
renderer.

## Host, backdrop and fallback behavior

`host` is one of the existing `GlassHost` values (see
[api-foundation](api-foundation.md)):

| `host` | Placement | Actual path |
| --- | --- | --- |
| `GlassHost.AndroidBackdrop` | below `GlassControlsBackdrop`/`GlassBackdrop` with visible Compose content behind the bar | API 33+: upstream `NavigationBar(layout = GlassLayout.Material)` on AGSL; API 24–32: the same upstream component's non-sampling visual fallback |
| `GlassHost.None` or a mismatched `GlassHost.UIKitOverlay` on Android | `glassMaterialFor(host) == GlassMaterial.Unavailable` | the same items render in the stock Material 3 `NavigationBar` (surface/onSurface, no glass), preserving selection, disabled semantics, callbacks, insets and layout |
| `GlassHost.AndroidBackdrop` but no enclosing `GlassControlsBackdrop`/`GlassBackdrop` | `glassMaterialFor` still reports AGSL on API 33+ because it is only a capability query | upstream `glassEffect` logs `LiquidGlass: glassEffect has no LiquidGlassTheme above it...` once and draws its frosted stand-in. This misuse was observed on all four targets; it is not the supported glass contract |

The misspelled-host fallback was verified with `host = GlassHost.None` and
`host = GlassHost.UIKitOverlay`: both report `actual = Unavailable`, render the
same four destinations, keep 48 dp targets and dispatch one accepted callback
per tap. The matching `AndroidBackdrop` case with the glass theme omitted
reported `platform = AndroidAgsl` on API 33+ but logged the upstream warning
and still accepted taps. `glassMaterialFor(host)` is eligibility, never a
promise that a frame has painted; the probe waited for host `screencap`
polling to show the first painted bar foreground, which is not VSYNC, GPU or
performance timing.

## Insets, layout and display limits

The bar uses the Material 3 layout and consumes the Material 3 default
`NavigationBarDefaults.windowInsets` (horizontal and bottom system bars). It
reserves an 80 dp content height plus the bottom inset, draws its glass
container behind the bottom inset (the bar reaches the window bottom) and
places the items above that inset. `windowInsets` can be overridden by a host
that owns different inset consumption. This round exercised the default.

Use the `PaddingValues` from a stock Material 3 `Scaffold` with the bar in its
`bottomBar` slot, passed into the scrollable content (`contentPadding` or an
inner padding after the scroll modifier). In the probe the Scaffold's bottom
padding equalled the measured bar height (including the bottom inset) and its
top padding equalled the status-bar inset; no extra `navigationBarsPadding()`
or `safeDrawingPadding()` was added around the bar or content. Do not stack a
second bottom inset or bar-height padding: that is the duplicate-padding trap.
With the default `windowInsets`, do not add a separate horizontal-inset pad to
the bar either.

Measured geometry (all four targets use a 1080×2400 portrait display, except
the emulator-only 720×1600 narrow check; px/dp values come from each target's
`run.json`):

| Target | Density | Status top / nav bottom | Bar px (portrait) | Notes |
| --- | --- | --- | --- | --- |
| Physical Redmi K30 Pro Zoom, API 34 | 440 dpi (2.75×) | 87 / 0 px (MIUI gesture, `navigation_mode=2`) | `0,2180,1080,2400` | 220 px = 80 dp content; bottom inset 0 on this device |
| Emulator API 35 (gesture) | 420 dpi (2.625×) | 128 / 63 px | `0,2127,1080,2400` | 210 px = 80 dp + 63 px inset; landscape safeLeft = 128 px |
| Emulator API 35 (three-button overlay) | 420 dpi | 128 / 126 px | `0,2064,1080,2400` | item bottom 2274 = 126 px above window bottom |
| Emulator API 32 | 420 dpi | 63 / 42 px | `0,2148,1080,2400` | landscape has no cutout (horizontal insets 0) |
| Emulator API 24 | 420 dpi | 63 / 126 px (three-button default) | `0,2064,1080,2400` | landscape navRight = 126 px; last item right = 2274 |

The API 35 landscape run (window 2400×1080, `safeLeft=128`, `safeRight=0`)
placed the first item at x=128 and the last at x=2400, clearing the cutout.
The API 24 landscape run placed the last item at x=2274 with `navRight=126`.
The 720×1600 narrow emulator run gave four items 165 px wide (≈63 dp) at 80 dp
high; all remained at least 48 dp wide and high with no overlapping bounds.
At `font_scale=1.5` on all targets the four labels stayed single-line
(ellipsis when needed), the full `contentDescription` remained the accessible
name, and all four item targets stayed at least 48 dp. Rotation is a
configuration change: the probe's host state (selected destination, its
history, counters, theme and backdrop phase) survived via `rememberSaveable`
and a single tap after recreation still incremented raw and accepted counts
exactly once.

The windowInsets override, RTL layout direction, split-screen/multi-window,
IME-overlapping windows, foldables/tablets and displays with different cutout
shapes were not exercised. Those are outside this round's evidence.

## Interaction, state and accessibility checks

- Selecting Discover, then Profile, then pressing system Back twice moved the
  host-owned selection `0 → 1 → 3 → 1 → 0` and restored the host stack
  `[0,1] → [0] → []`. The component did not receive a Back callback or own
  the stack; the window's `mCurrentFocus` stayed on the probe Activity
  throughout those and the other tested interactions.
- Swiping the content moved the host's scroll offset from 0 to a positive
  value. Tapping the already-selected destination then produced exactly one
  raw callback and one accepted callback, incremented the host's `reselect`
  counter, kept the selection/history unchanged, and the host's scroll-to-top
  policy returned the offset to 0. This is the probe host's policy, not
  component behaviour. The selected item's semantics remained selected.
- With navigation disabled by the host, all four items report
  `enabled=false` in the item root, taps on all four leave **both** accepted
  counters and the independent raw counters unchanged, and selection/reselect
  state is unchanged. Re-enabling and tapping Reading list then incremented
  raw and accepted by exactly one. Raw counting happens unconditionally at
  the start of `AndroidNavigationProbeState.onItemClicked`, before the enabled
  gate; the state unit test explicitly asserts that a disabled call increments
  raw only. The Android verifier asserts the actual raw log counters after
  real taps, so the check cannot pass merely because the host rejected a
  state update.
- Recreation: tapping the probe's `Recreate` uses `Activity.recreate()`; the
  probe recorded `host created restored=true`, restored identical state
  (selected, history, theme, phase, raw/accepted/reselect/back counters) and a
  single tap on the selected item added exactly one raw and accepted count.
  A following Back restored the saved host stack and advanced its back count.
- UIAutomator exposes each destination's accessible name on its label node
  (`text=Home`, `content-desc=Home destination`) and the item root with
  `selected`, `enabled` and `focusable` attributes. Non-selected enabled item
  roots showed `clickable=true`; in these runs the **selected** item root
  showed `selected=true`, `focusable=true` but `clickable=false`. Real touch
  input on that selected root still invoked one raw callback (see reselect
  above). This was also true in the `host=None` stock Material 3 fallback path
  and when using a plain Material 3 label, so it is a Compose/M3 1.4
  accessibility-tree observation, not a wrapper click handler; an explicit
  extra semantics `onClick` made the tree worse and was not kept. This round
  inspected the accessibility tree only: it did **not** run a TalkBack
  traversal, double-tap activation, accessibility-action invocation or
  keyboard focus-order traversal. Treat selected-item assistive activation
  and focus order as not verified.
- Disabled items in the accessibility tree showed their root `enabled=false`
  and `focusable=false`; the inner label node's own `enabled` can remain true,
  as with other Compose clickable controls, so tests must read the item root
  rather than a label child.

## Verification

Helper tests (run without a device):

```sh
python -m unittest discover -s androidApp -p 'test_verify_*.py' -v
./gradlew :sample:testAndroidHostTest :adaptiveglass-core:testAndroidHostTest
```

The new `AndroidNavigationProbeStateTest` has 8 tests (selection, history,
reselect, disabled raw-only counting, back, toggles, saveable round-trip,
malformed saved state); the new Python helper test file adds 5 tests for log
parsing, counts summary, XML item-root climbing, fail-closed malformed inputs
and current-focus parsing. Existing helper tests remain part of the discover
count.

On a dedicated device or booted AVD:

```sh
python androidApp/verify-navigation-probe.py --serial <device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52/<target>
```

The verifier is fail-closed and writes per-step `run.json`, `environment.json`,
`inputs.log`, raw `AGNavProbe` phase logs, UIAutomator XML and screenshots.
It temporarily changes system font scale and rotation on every target and
`wm size` plus the gesture/three-button navigation overlay on emulators; a
`finally` block restores them (the API 24 settings rotation path and the
`wm user-rotation` path for later APIs are both handled). Do not run it on a
shared/unlocked device. Android 7 has no `wm user-rotation`/`cmd overlay`;
the script uses settings-backed rotation there. The helper tests cover the
parsers, not the device operations.

Target matrix (see the committed evidence index for exact raw results):

| Target | Environment | Mode | Result |
| --- | --- | --- | --- |
| Physical | Redmi K30 Pro Zoom Edition, Android 14 / API 34, arm64 `SM8250`, `user` build, 1080×2400 @ 440 dpi, `navigation_mode=2` | `AndroidAgsl`, AGSL | **PASS** |
| Emulator | `sdk_gphone64_x86_64`, Android 15 / API 35, x86_64, SwiftShader, 1080×2400 @ 420 dpi, gestural and three-button overlays | `AndroidAgsl`, AGSL | **PASS** |
| Emulator | `sdk_gphone64_x86_64`, Android 12 / API 32, x86_64, SwiftShader, 1080×2400 @ 420 dpi, gestural | `AndroidVisualFallback`, upstream non-sampling fallback | **PASS** |
| Emulator | `Android SDK built for x86_64`, Android 7.0 / API 24, x86_64, SwiftShader, 1080×2400 @ 420 dpi, three-button | `AndroidVisualFallback`, upstream non-sampling fallback | **PASS** |

All targets passed: initial selected state, all four accessible names/roles,
selected semantics after switch, 48 dp touch-target and non-overlap geometry,
item bounds clearing bottom and applicable horizontal safe/nav insets, bar
reaching the window bottom, no duplicate Scaffold padding, enabled taps,
host-owned back, scroll + reselect + scroll-to-top, disabled raw and accepted
counts unchanged, re-enable recovery, dark theme, recreation state/callback,
1.5× font, landscape, host=None / UIKitOverlay fallback and missing-backdrop
warning. The API 35 emulator additionally passed the three-button overlay
phase; the physical API 34 target used its gesture navigation. API 32/24
showed the fallback's small translucent-base bleed on the backdrop shift
(expected, <2.0 MAE threshold) and were not claimed as sampling.

Explicitly **not tested / not claimed**: real TalkBack traversal and
selected-item assistive activation; RTL; custom `windowInsets`; dynamic item
counts other than four; more than four items or non-fitting widths; IME,
multi-window/split-screen, foldables/tablets, other cutout shapes; physical
API 33+ devices other than the recorded Redmi; API 36/37 runtime; iOS/common
API (out of scope); actual performance, GPU timing or long-duration soak.
The host-polled first paint timings recorded by the verifier are not a
performance measurement; no performance acceptance is asserted. Upstream's
own known limitations (AGSL debug cost, first-frame latency, backdrop
footprint) remain those recorded by RIN-49/RIN-51/RIN-67; this round does not
repeat their combined matrix or start RIN-95/96.

## ABI, dependencies and parallel-work notes

- Public Android ABI (generated with the repository's `updateKotlinAbi` on
  Windows): `adaptiveglass-material3/api/android/adaptiveglass-material3.api`
  gains 16 lines and removes none — `GlassNavigationBar_androidKt.GlassNavigationBar`
  and `GlassNavigationItem` with its constructor and property getters. The
  Apple KLIB dump is unchanged: all new declarations are in `androidMain`;
  no common/iOS public declaration changed. (On Windows `updateKotlinAbi`
  regenerates an empty KLIB dump because Apple targets are suppressed locally;
  the unchanged baseline was restored rather than hand-edited. The complete
  macOS `checkKotlinAbi` run remains the CI gate.)
- No core API/ABI, common API, toolchain, Gradle wrapper, module version
  (`0.0.0-rin67.1`), dependency version or iOS deployment minimum changed. The
  only dependency-list increment is `androidx.activity:activity-compose`
  (already in the version catalog for `androidApp`) in `:sample`'s
  `androidMain` for the probe's host `BackHandler`. `adaptiveglass-material3`
  runtime dependencies are unchanged.
- Shared-file increments for integration are `sample/build.gradle.kts` (the
  `androidMain` activity-compose dependency), `androidApp/.../MainActivity.kt`
  (the `navigation-probe` branch, optional host/no-backdrop extras and
  `AGNavProbe` lifecycle logs), and short links/commands in `README.md`,
  `docs/api-foundation.md` and `docs/development.md`. New implementation,
  probe, state, tests, verifier and this document are independent files.
  RIN-53's iOS files, Xcode project and iOS tests were not touched; RIN-54
  consumer integration was not implemented; MyCHU/RIN-30, CI, RIN-95 and
  RIN-96 were not touched. A rebase after this branch merges should preserve
  RIN-53's independent files and re-check these shared doc/Android sample
  increments.

See `docs/evidence/rin-52/README.md` for the raw evidence index, hashes and
per-target details.
