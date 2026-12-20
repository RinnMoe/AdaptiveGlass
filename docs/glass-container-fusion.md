# GlassContainer and platform fusion

RIN-50 · G2.2, branch `codex/rin-50-glass-container-fusion`, fixed baseline
`865b3a2d30014b2aee6dde01e417cf736e1bee5f`.

This is an experimental, additive component. It does not change the passive
`GlassSurface` contract, does not promote glass to stable API, and does not
enable glass in MyCHU. Long-duration performance and combined-component stress
remain with RIN-51.

## Decision

`GlassContainer` groups sibling `GlassSurface` members of the matching
`GlassHost`. It is an explicit boundary, not a modifier or a promise that an
arbitrary Compose subtree becomes glass. The container keeps each surface's
layout, size and shape. Place only passive `GlassSurface` members inside it:
buttons, foreground content and other glass-effect composables are outside this
contract because upstream Android gives the whole subtree its membership scope
and shared material.

- **Android API 33+** delegates to the published LiquidGlass 1.0.0
  `GlassEffectContainer`. The single container shader draws the members'
  smooth-min distance field, grows a neck when they come within `spacing`, and
  samples the recorded Compose backdrop from the existing `GlassBackdrop`.
  `GlassContainer` must therefore be composed below `GlassBackdrop`; without
  the theme the upstream portal has no recorded source and paints nothing.
- **iOS 26+** uses one native `UIGlassContainerEffect` overlay and nests the
  individual `UIGlassEffect` views in its `contentView`. This is Apple's
  container API, not a blurred approximation.
- **Android API 24–32** and **iOS 17.5–25** do not create a container effect.
  Each `GlassSurface` keeps its standalone platform fallback (upstream
  non-sampling gradient on Android; Apple's older `UIBlurEffect` system material
  on iOS). Those fallbacks do not fuse.
- An unavailable or mismatched `host` composes the children in a plain `Box`.

Only passive `GlassSurface`s of the same host inside one active container and
window can participate. Fusion does not cross container boundaries, windows or
native surfaces, and does not apply to arbitrary Compose foreground content.
Android's upstream container shader handles at most eight members; this round
verifies two members. Native container overlays do not inherit an enclosing
Compose clip; keep members within the container bounds.

## Upstream evidence (LiquidGlass 1.0.0)

Source inspection used the Maven Central `1.0.0` source JARs, not a newer branch:

| Artifact | SHA-256 |
| --- | --- |
| `liquidglass-1.0.0-sources.jar` | `9efd5ecdf6aa7a8aa139656736f397588fe79110c65e8254944b7dbc2d687fef` |
| `liquidglass-material3-1.0.0-sources.jar` | `4db5cda7f130a91aeb85fed81b201be6e27b2d122b54b3e439ca28dc46ac4f26` |
| `liquidglass-android-1.0.0-sources.jar` | `383adfa5a429f485fe428c5aaf403634ac3235ac4ed2c2339a6cac8bd977fffd` |

The published tag resolves to upstream commit
`4a71394804dcc39130c6b8386f7e4f2a06d36094`.

- [`GlassEffectContainer`](https://github.com/shayann07/liquidglass/blob/v1.0.0/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassEffectContainer.kt#L65-L87)
  places its content in the `LiquidGlassTheme` overlay through `GlassPortal`. The
  portal is not part of the recorded backdrop.
- [`LiquidGlassContainer`](https://github.com/shayann07/liquidglass/blob/v1.0.0/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/LiquidGlassContainer.kt#L63-L234)
  registers member bounds, reads the shared recorded source, and installs one
  `createGlassContainerRenderEffect`. The members do not draw independent
  materials; the container draws with its shared style, so member-specific
  material variants are not mixed.
- [`GlassContainerShaderSource`](https://github.com/shayann07/liquidglass/blob/v1.0.0/liquidglass/src/commonMain/kotlin/com/wexpa/liquidglass/GlassContainerShaderSource.kt#L4-L114)
  uses `MAX_GLASS_MEMBERS = 8`, per-member rounded rectangles, a smooth-min
  union and `uMerge` from the requested spacing. It samples the real backdrop
  layer. Geometry, not a cross-fade animation, produces the neck.
- [`LiquidGlassSupport.hasShaders`](https://github.com/shayann07/liquidglass/blob/v1.0.0/liquidglass/src/androidMain/com/wexpa/liquidglass/LiquidGlass.android.kt#L18-L23)
  is API 33+. In the 1.0.0 `LiquidGlassContainer` body, the shader draw is the
  only path that paints members when members register through `glassMember`;
  without shaders the container does not paint a per-member fallback. The
  AdaptiveGlass Android implementation therefore does **not** use the upstream
  container on `AndroidVisualFallback`; it keeps the surfaces standalone so the
  published non-sampling gradient still renders and can be verified.
- `GlassRegion` records content once per frame, publishes `GlassOverlayEntry`
  layers in composition order, and clips overlay drawing to an ancestor's
  visible bounds when present. Glass outside a container remains an
  independent overlay layer.

The project does not copy or edit any upstream shader or renderer. The Android
implementation is a delegation to the existing dependency.

## iOS 26 native evidence

- Apple documents `UIGlassContainerEffect` as iOS 26.0+ (also iPadOS, Mac
  Catalyst and tvOS): adding `UIVisualEffectView` children configured with
  `UIGlassEffect` to the container's `contentView` renders the glass elements
  in one combined view behind its content. `spacing` sets the distance at which
  elements begin to merge. See
  [UIGlassContainerEffect](https://developer.apple.com/documentation/uikit/uiglasscontainereffect)
  and [UIGlassEffect](https://developer.apple.com/documentation/uikit/uiglasseffect).
- The only new native reference is an additive
  `AGGlassEffectFactory.makeContainerEffectWithSpacing:` method in the existing
  Swift availability factory. It creates `UIGlassContainerEffect` only inside
  `if #available(iOS 26.0, *)`; older systems receive `nil` and the existing
  `UIBlurEffect(.systemMaterial)` path remains in use. The existing factory
  class and `makeEffect` method are unchanged.
- `GlassContainer` on iOS 26+ owns one transparent native container overlay.
  Member positions come from Compose `LayoutCoordinates`, converted from pixels
  to points with the current density. Each child has the same 20 dp corner
  radius as `GlassSurface`. The overlay is non-interactive and is not a native
  accessibility element. On removal the controller clears every child effect,
  detaches the child views and clears the container effect.

## Public API increment

Added in `adaptiveglass-material3` commonMain:

```kotlin
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassContainer(
    host: GlassHost,
    modifier: Modifier = Modifier,
    spacing: Dp = 20.dp,
    content: @Composable () -> Unit,
)
```

`spacing` is the merge-distance hint in dp. It is a finite-value contract:
`NaN`, positive infinity and negative infinity fail with
`IllegalArgumentException` before any platform call, including when the host
is unavailable; negative finite values are treated as zero. `modifier` is for
sizing and placement, as with `GlassSurface`. The
container adds no actions, native/public accessibility nodes or content slot.
Use `glassMaterialFor(host)` to choose an eligible path. Only
`AndroidAgsl` and `AppleLiquidGlass` enable fusion. The public KDoc also states
that iOS `UIKitView` overlays (`placedAsOverlay = true`) do not inherit an
ancestor Compose clip, matching the measured Android AGSL limitation.

Added in `adaptiveglass-core` iosMain only:

```kotlin
@ExperimentalAdaptiveGlassApi
public fun createUIKitGlassContainerView(spacing: Dp): UIVisualEffectView?
```

Returns a `UIVisualEffectView` configured with `UIGlassContainerEffect` on
iOS 26+, or `null` on earlier iOS releases. `spacing` follows the same finite
contract (non-finite values fail with `IllegalArgumentException`, negative
finite values become zero). The caller adds
`createUIKitGlassEffectView()` children directly to its `contentView` and owns
their frames, clipping, native content, accessibility and cleanup. This keeps
iOS-only UIKit composition in a platform extension.

No existing public type, enum, function signature, Gradle dependency,
version-catalog entry or module version changed. API/ABI dumps are generated
from this branch and reviewed as an additive delta; see the ABI section below.

### Combined API/ABI delta (after RIN-49 integration)

After rebasing onto actual main
`b3a2e7b477d29bcc57062366908238f7a5a9a955` (RIN-49), the baseline was
regenerated from the integrated source with `updateKotlinAbi` on the macOS
arm64 complete target set (Android, `iosArm64` and `iosSimulatorArm64`).
The failed-comparison collection step of
[Build samples run `50591287684`](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50591287684)
generated all four dumps; the downloaded artifact matches the committed files
byte-for-byte. The combined KLIB and Android dumps retain main's RIN-49
entries (`GlassToolbar`, `GlassFloatingActionButton`, `GlassToolbarAction`,
`GlassIcon.Back` and generated accessors) plus the additive RIN-50 entries
below:

| Dump | RIN-50 delta on the combined baseline |
| --- | --- |
| [`adaptiveglass-core.klib.api`](../adaptiveglass-core/api/adaptiveglass-core.klib.api) | additive `createUIKitGlassContainerView(androidx.compose.ui.unit.Dp): platform.UIKit.UIVisualEffectView?` |
| [`adaptiveglass-material3.klib.api`](../adaptiveglass-material3/api/adaptiveglass-material3.klib.api) | additive `GlassContainer(GlassHost, Modifier?, Dp, Function2…, Composer?, Int, Int)` |
| [`adaptiveglass-material3.api`](../adaptiveglass-material3/api/android/adaptiveglass-material3.api) | additive `GlassContainerKt.GlassContainer-942rkJo(GlassHost, Modifier, float, Function2, Composer, int, int)` |
| [`adaptiveglass-core.api`](../adaptiveglass-core/api/android/adaptiveglass-core.api) | unchanged |

There are no removals or signature changes in the generated dumps. Existing
`GlassSurface`, backdrop, controls, toolbar/FAB and capability symbols are
unchanged. The iOS extension is represented only in the shared KLIB dump;
Android's core API dump stays identical. Pre-integration logs are retained at
[`api-check.txt`](evidence/rin-50/abi/api-check.txt) and
[`api-negative.txt`](evidence/rin-50/abi/api-negative.txt).

## Capability matrix

| Environment | `glassMaterialFor` | Container path | Background sampling | Fusion | Fallback behavior |
| --- | --- | --- | --- | --- | --- |
| Android API 33+ (run on API 35) | `AndroidAgsl` | upstream `GlassEffectContainer` + one AGSL pass | real, follows phase and slidable backdrop | upstream smooth-min neck; separation removes neck | n/a on shader path |
| Android API 24–32 (run on API 32 and 24) | `AndroidVisualFallback` | no upstream container; independent `GlassSurface`s | upstream non-sampling gradient; a small translucent base only | none | visible non-sampling gradient; taps/semantics remain Compose |
| iOS 26+ (Simulator) | `AppleLiquidGlass` | one `UIGlassContainerEffect` + nested `UIGlassEffect`s | system native material over Compose backdrop | system native container merge | n/a |
| iOS 17.5–25 (Simulator) | `AppleSystemMaterial` | no native container; independent `UIBlurEffect` views | older system material blur | none (not Liquid Glass fusion) | independent `UIBlurEffect(.systemMaterial)`; no simulated merge |
| iOS < 17.5 / Android < 24 / mismatched or `None` host | `Unavailable` | plain `Box` | none | none | reserves requested layout only |

Physical devices, GPUs other than the emulator/SwiftShader setup, iOS versions
between the tested Simulator runtimes, and API 33–34 were not re-run in this
round; prior G0 evidence still covers the underlying GlassSurface/AGSL
boundaries. API 33+ behavior is verified here on API 35 only.

## Runtime evidence

### Android

Commands and per-run metadata are in
[`android-api35/`](evidence/rin-50/android-api35/),
[`android-api32/`](evidence/rin-50/android-api32/) and
[`android-api24/`](evidence/rin-50/android-api24/). Each run records the local
and installed APK SHA-256, fingerprint, emulator flag, density, accessibility
XML, logcat and screenshots. APK SHA-256 for all three runs:
`cf0ac39cf999aac3724921b432f030c30d192d858af7be7d2aebac245d6c4e1c`.

```powershell
python androidApp/verify-container-emulator.py --serial emulator-5660 `
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk `
  --evidence <evidence-dir>
```

The script fails closed on wrong foreground package, missing nodes, mismatched
APK readback, missing screenshots or unexpected pixel behavior. Dedicated AVDs:
`RIN50_API35` on `emulator-5660`, `RIN50_API32` on `emulator-5662`, and
`RIN50_API24` on `emulator-5664` (`x86_64`, 1080×2400, 420 dpi, SwiftShader
`emulation`). Each run records its serial, emulator flag and distinct
`ro.build.fingerprint`; the AVD name was checked before the run where the
image exposes it. Ports 5556–5560 belong to the parallel RIN-49 work and were
not used for this evidence.

Pure helper tests: `python -m unittest androidApp.test_verify_container_emulator -v`
(7 tests, passing).

#### Android metrics (per-channel mean absolute error, 0–255 scale)

| Metric | API 35 AGSL | API 32 fallback | API 24 fallback |
| --- | ---: | ---: | ---: |
| Static backdrop phase, inside glass | 44.68 | 1.93 | 1.91 |
| Static backdrop phase, outside glass | 148.79 | 148.79 | 148.80 |
| Slid backdrop, inside glass | 33.98 | 1.36 | 1.35 |
| Slid backdrop, outside glass | 101.82 | 101.82 | 101.99 |
| Adjacent neck vs removed raw backdrop | 53.43 | 0.00 | 0.00 |
| Adjacent vs separated at the former neck | 53.43 | 0.00 | 0.00 |
| Former neck in separated state vs removed | 0.00 | 0.00 | 0.00 |
| Below the 78 dp clip edge (unclipped vs clipped) | 0.00 | 18.38 | 18.48 |
| Enlarged member's newly covered area vs compact | 78.87 | 118.01 | 117.86 |
| Grouped vs standalone overlap (union bounds) | 4.52 | 0.00 | 0.00 |
| Restored glass vs pre-removal glass | 0.00 | 0.00 | 0.00 |

These measurements separate the paths rather than relying on appearance:
the AGSL glass follows static phase and backdrop sliding strongly, paints the
neck region between adjacent members and stops painting it when separated. It
does **not** change below the overflow clip edge (MAE 0.00), while the fallback
surfaces do clip (18.38/18.48): native AGSL container members ignore an ancestor
Compose clip in this layout. Grouped and standalone overlap differ on AGSL
(4.52) and are identical on fallback (0.00), consistent with the platform
container only existing on AGSL. The fallback's interior moves only ~1.3% of
the outside change (the visibly opaque gradient's translucent base); its neck
region does not change at all, so there is no fusion. The script's fallback
gate is deliberately wider than native AGSL but still rejects sampling-like
follow-through.

Actual Android screenshots (all paired in their evidence folders):

| State | API 35 (AGSL) | API 32 (fallback) |
| --- | --- | --- |
| Adjacent, glass container | [phase-b.png](evidence/rin-50/android-api35/phase-b.png) | [phase-b.png](evidence/rin-50/android-api32/phase-b.png) |
| Overlap | [overlap.png](evidence/rin-50/android-api35/overlap.png) | [overlap.png](evidence/rin-50/android-api32/overlap.png) |
| Separated | [separated.png](evidence/rin-50/android-api35/separated.png) | [separated.png](evidence/rin-50/android-api32/separated.png) |
| Enlarged | [enlarged.png](evidence/rin-50/android-api35/enlarged.png) | [enlarged.png](evidence/rin-50/android-api32/enlarged.png) |
| Clipped | [clipped.png](evidence/rin-50/android-api35/clipped.png) | [clipped.png](evidence/rin-50/android-api32/clipped.png) |
| Standalone overlap | [standalone-overlap.png](evidence/rin-50/android-api35/standalone-overlap.png) | [standalone-overlap.png](evidence/rin-50/android-api32/standalone-overlap.png) |
| Removed | [removed.png](evidence/rin-50/android-api35/removed.png) | [removed.png](evidence/rin-50/android-api32/removed.png) |
| Restored | [restored.png](evidence/rin-50/android-api35/restored.png) | [restored.png](evidence/rin-50/android-api32/restored.png) |
| Page scrolled | [scrolled.png](evidence/rin-50/android-api35/scrolled.png) | [scrolled.png](evidence/rin-50/android-api32/scrolled.png) |

- **Adjacent / merge / separation.** API 35 shows a continuous glass neck between
  the two members at 6 dp gap with `spacing = 28.dp`; overlap becomes one smooth
  body; separation at a 56 dp gap restores two independent rounded outlines and
  the former neck region matches the raw backdrop.
- **Container boundary.** The probe's `Standalone` mode renders two separate
  `GlassSurface` overlays in the same overlap positions. API 35 shows distinct
  overlapping outlines/seams rather than the single body in `Grouped` overlap.
  The Android composition-order overlay is the z-order; inside one container
  overlapping members are one merged body and have no per-member z-order.
- **Sampling and scrolling.** The static phase toggle changes the glass interior
  on API 35; sliding the 84 dp backdrop under the stationary container changes
  it again. Outside-glass controls change by the expected larger amount. The
  page-level vertical swipe moves the container and the outer marker into view
  with the glass still rendered (`scrolled.png`).
- **Clipping / edges (negative result).** The probe now measures a 176 dp child
  at the top of a real 78 dp clipped viewport, so the glass genuinely straddles
  the clip edge. The AGSL container members remain fully painted below the
  edge (MAE 0.00 vs unclipped): the upstream container portal is not clipped by
  the ancestor Compose clip. The fallback `GlassSurface`s, drawn as ordinary
  Compose, are clipped (18.38/18.48). Keep native container members inside
  the container bounds; ancestor clipping is not supported on the AGSL
  container path. Rounded corners and in-bounds edges still render in both.
- **Input and accessibility.** Tapping the backdrop at the glass-covered center
  increments its Compose counter on every API (reported `Backdrop taps: 1`);
  the buttons and backdrop remain readable in the saved `uiautomator` XML.
  `GlassSurface` and the upstream container add no Compose semantics/actions of
  their own. TalkBack traversal/announcements are outside this round.
- **Removal, rebuild and repeated cycles.** Removing the container removes the
  glass and its text-free stage leaves raw backdrop; restoring reproduces the
  prior glass pixels (MAE 0.00). Two additional remove/restore cycles completed
  without crash or stuck overlay. `meminfo` PSS moved from 77,141 kB to
  86,218 kB on the API 35 debug process after those two immediate cycles; this
  is a raw observation, not a leak claim or long-duration memory measurement
  (RIN-51).
- **Fallback separation.** On API 32/24 `Container: fallback surfaces, no fusion`
  is shown, painted surfaces are the upstream non-sampling gradient, the gap
  never shows a neck, and the interior does not follow the phase/slide beyond
  the small translucent-base leakage. No shader or visual imitation of fusion
  is used.

### iOS (macOS CI, Simulator + unsigned arm64 device build)

Final `Build samples` run
[`50467435692`](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50467435692)
at head `fe3e21fe89b8a94ae055c643d465bc44c4fd8071` passed all three jobs
(Android, iOS arm64 Device and iOS arm64 Simulator). The macOS toolchain was
Xcode 26.4.1 with the iOS 26.4 SDK. Simulator tests ran on **iOS 26.4.1** and
on the **iOS 17.5** runtime. The Device job compiled and linked an unsigned
arm64 app (`MinimumOSVersion 17.5`); no physical device was available.
Artifacts: `ios-evidence-Simulator` (screenshots, XCTest logs, ABI check logs)
and `ios-device-arm64` (compiled app; SHA-256
`e4422bc5be2ffeeaba6aabeb560e36aefd355ea875b98537450d99de33c713f8`).

`GlassContainerTests.testContainerFusion` passed on both Simulator runtimes.
The light suites executed 8 tests (iOS 26.4.1) and 3 tests (iOS 17.5) with
zero failures; the existing dark/secondary selections also passed (4 and 2
tests). Logs are in [`ios-26/`](evidence/rin-50/ios-26/) and
[`ios-17.5/`](evidence/rin-50/ios-17.5/).

Observed native tree and behavior:

- **iOS 26.4.1, grouped:** the inspector reported
  `container=UIGlassContainerEffect spacing=28 children=2 sizes=96x60+96x60
  frames=24,18,96x60+126,18,96x60 standalone=0 interact=0 clips=1`; enlarged
  members reported the expected `124x72` size and `16,12`/`146,12` frame origins.
  The spacing equals the 28 dp request, the child count is two, and the
  container's `userInteractionEnabled` is false.
- **iOS 26.4.1, screenshots:** `container-phase-a.png` → `phase-b.png` and
  `backdrop-slid.png` show the system glass responding to the static backdrop
  and the slid background; adjacent members form a native merged body with a
  neck at the 6 dp gap, overlap is one continuous body, and `separated.png`
  shows two independent rounded Liquid Glass shapes. `grouped-overlap.png`
  is one merged body; `standalone-overlap.png` shows two separate native
  surfaces with a visible seam, so passing siblings do not fuse by accident.
- **iOS 17.5 fallback:** the same test passed with
  `container=none standalone=2 standaloneTypes=UIBlurEffect` at every
  inspection. Its screenshots show two independent `UIBlurEffect(.systemMaterial)`
  panels: there is a hard gap at the adjacent layout and no merge. This is old
  system material, not Liquid Glass and not a simulated container.
- **Input, accessibility and lifecycle:** tapping the Compose backdrop through
  the glass incremented the counter; Compose buttons remained tappable; native
  accessibility was disabled for the overlay. Immediately before removal the
  active grouped container was inspected; after `Remove glass` the inspector
  reported `container=none standalone=0` plus
  `containerReleased=true childrenReleased=true`. `Restore glass` recreated a
  container with two children and the original frames. `scrolled.png` shows
  the page-scrolled probe with the container still rendered.
- **iOS clipping is negative for ancestor Compose clips too:** the final probe
  places a 176 dp child in a real 78 dp clipped viewport. On both iOS 26.4.1
  and 17.5, `container-clipped.png` still shows the full capsule surfaces at
  their former size and position while `Clip: on` is reported. `UIKitView`
  overlays (`placedAsOverlay = true`) are not clipped by the ancestor Compose
  clip. Keep surfaces within container bounds; for UIKit-owned containers the
  caller can clip its own native hierarchy.

Screenshot pair links:

| State | iOS 26.4.1 | iOS 17.5 fallback |
| --- | --- | --- |
| Phase A / adjacent | [container-phase-a.png](evidence/rin-50/ios-26/container-phase-a.png) | [container-phase-a.png](evidence/rin-50/ios-17.5/container-phase-a.png) |
| Phase B | [container-phase-b.png](evidence/rin-50/ios-26/container-phase-b.png) | [container-phase-b.png](evidence/rin-50/ios-17.5/container-phase-b.png) |
| Overlap, grouped | [container-grouped-overlap.png](evidence/rin-50/ios-26/container-grouped-overlap.png) | [container-grouped-overlap.png](evidence/rin-50/ios-17.5/container-grouped-overlap.png) |
| Separated | [container-separated.png](evidence/rin-50/ios-26/container-separated.png) | [container-separated.png](evidence/rin-50/ios-17.5/container-separated.png) |
| Overlap, standalone | [container-standalone-overlap.png](evidence/rin-50/ios-26/container-standalone-overlap.png) | [container-standalone-overlap.png](evidence/rin-50/ios-17.5/container-standalone-overlap.png) |
| Removed / restored | [removed](evidence/rin-50/ios-26/container-removed.png) / [restored](evidence/rin-50/ios-26/container-restored.png) | [removed](evidence/rin-50/ios-17.5/container-removed.png) / [restored](evidence/rin-50/ios-17.5/container-restored.png) |

The exact per-inspection values are in
[`ios-26/native-view-tree.txt`](evidence/rin-50/ios-26/native-view-tree.txt)
and
[`ios-17.5/native-view-tree.txt`](evidence/rin-50/ios-17.5/native-view-tree.txt).
The Device Mach-O shows `minos 17.5`, `sdk 26.4`; the arm64 debug dylib has
`UIGlassEffect` and `UIGlassContainerEffect` as `(undefined) weak external`
imports of UIKit, preserving the older-system launch path. See
[`ios-device/device-weak-glass-imports.txt`](evidence/rin-50/ios-device/device-weak-glass-imports.txt).

## Unsupported and untested

- Arbitrary Compose subtrees, arbitrary `Modifier` glassification, Compose
  foreground content inside a glass member, custom member shapes/materials, and
  morph/ID animation are not exposed by this additive API. Use a dedicated
  platform view/host when those semantics are needed.
- Android `GlassContainer` on API 33+ must sit below `GlassBackdrop`, and both
  platforms support only passive `GlassSurface` children (not `GlassButton`,
  `GlassIconButton` or other `glassEffect` content). More than eight members
  in one Android container (additional members are not painted), members whose
  bounds leave the container, an enclosing Compose clip on native overlays,
  cross-window/cross-Surface sampling, ancestor alpha and changing native
  surfaces are unsupported. Use one container per group and keep members in
  bounds.
- iOS cross-container/window merging and arbitrary Compose foreground
  composition inside native glass are unsupported. `GlassContainer` is a
  grouping of passive surfaces, not a native content slot. Platform-owned
  UIKit content must use `createUIKitGlassContainerView` directly and manage
  interaction/accessibility itself.
- Physical devices, real GPU drivers, Android API 33–34, iOS releases other than
  the available Simulator runtimes, screen-reader traversal, animation/gesture
  stress, sustained memory, and combined component performance are not
  established here; they remain RIN-51 or release follow-up.

## Integration boundaries with RIN-49

RIN-49 owns the shared `MainActivity`, `AdaptiveGlassApp.swift`/Xcode project,
sample public entry, CI configuration and public architecture docs. RIN-50
kept implementation, probe, controller, tests, evidence and this document in
independent files, with only these minimal shared-file additions:

- `androidApp/.../MainActivity.kt`: one `container-probe` boolean extra and one
  `GlassContainerProbe` branch.
- `iosApp/AdaptiveGlassApp.swift`: one `--container-probe` branch and a private
  native-container inspector for tests; existing probes unchanged.
- `iosApp/AdaptiveGlass.xcodeproj/project.pbxproj`: one new UI test file reference
  and source membership, using IDs `…0040`/`…0041`; no target or build-setting
  change.
- `iosApp/ci/simulator.sh`: adds the new test name to the legacy runtime
  selection only; no workflow YAML change and no new CI job.
- `adaptiveglass-core/src/native/GlassEffectFactory.{swift,h}`: additive factory
  method only; existing method/class contract unchanged. cinterop KLIB ABI
  gains only the new public extension function.
- Shared API/ABI dumps and new files under `adaptiveglass-*`/`docs/evidence/`.

### Integration adaptation record (2026-12-20)

RIN-49 was merged to actual main at
`b3a2e7b477d29bcc57062366908238f7a5a9a955` (#12). RIN-50's six commits were
rebased onto that commit; the shared-file conflicts and follow-up are:

- `iosApp/AdaptiveGlass.xcodeproj/project.pbxproj`: the `PBXGroup` children
  list and the UI test `PBXSourcesBuildPhase` files list conflicted. Both
  RIN-49 `ToolbarFabTests` (`…0033` build file / `…0034` file reference) and
  RIN-50 `GlassContainerTests` (`…0040` / `…0041`) are kept in the group and
  the source phase.
- `iosApp/ci/simulator.sh`: the legacy-light `run_tests` selection conflicted.
  Both `AdaptiveGlassUITests/ToolbarFabTests/testToolbarFab` and
  `AdaptiveGlassUITests/GlassContainerTests/testContainerFusion` are selected,
  with the shared `|| result=$?` trailer.
- Auto-merged shared files were reviewed and keep both sides:
  `MainActivity.kt` has both `toolbar-fab-probe` and `container-probe`
  extras/branches; `AdaptiveGlassApp.swift` has both `--toolbar-fab-probe`
  and `--container-probe` routes plus both private native inspectors;
  `GlassEffectFactory.{swift,h}` keep RIN-50's additive container factory
  method; main's CI helper discovery (`test_verify_*.py`) picks up both
  branches' helper tests. `GlassSurface` common contract, version catalog,
  dependencies and versions remain untouched.
- Combined ABI: regenerated on macOS with `updateKotlinAbi` (run
  `50591287684` collection artifact; files byte-identical to the committed
  combined dumps). Nothing was concatenated by hand.
- P3 review follow-up: the public KDoc states that iOS `UIKitView` overlays do
  not inherit an ancestor Compose clip, matching the measured Android AGSL
  limit. Both `GlassContainer` and `createUIKitGlassContainerView` require a
  finite `spacing` (non-finite `Dp` throws `IllegalArgumentException`), while
  negative finite values are treated as zero.
- Evidence reuse: RIN-49 and RIN-50 ran their own component matrices already;
  this integration verifies only the rebased build, preserved probes/tests,
  regenerated ABI and automatic CI (Android debug/host tests/helper tests,
  iOS Simulator including the legacy runtime selection, and unsigned arm64
  Device build).

## Self-review

An independent review of an earlier branch head found three blocking gaps that
were corrected before this branch was marked ready for review:

- The first clipping probe constrained its child to 78 dp, so it measured a
  layout move rather than clipping. The probe now measures a 176 dp child at
  the top of a real 78 dp clipped viewport. The corrected result is a
  **negative** finding for native AGSL ancestor clipping and is documented
  above instead of claiming support. Only the Android Compose fallback
  surfaces clip; the iOS UIKit overlays also ignore the ancestor Compose clip.
- The first iOS removal assertion inspected weak references left from the
  earlier standalone switch. The test now inspects the active grouped
  container immediately before removal, and reports the inspector's frame
  origins as well as sizes. `inspectContainer` asserts two children only after
  each expected state and checks `containerReleased`/`childrenReleased` after
  removal.
- API/ABI dumps were generated from the macOS CI run and added to the branch;
  the additive delta is recorded above. The earlier unsupported claims about
  clipping, arbitrary children and ancestor-clip support were removed from the
  public KDoc and this document. The Android `GlassBackdrop` requirement and
  the shared-material/`glassSurface`-only membership restriction are now
  explicit.

### Requirements checked

- [x] Upstream LiquidGlass 1.0.0 container/sampler/fusion behavior inspected in
  published source JARs; Android implementation delegates to upstream
  `GlassEffectContainer`, with a deliberate bypass on the no-shader fallback.
- [x] iOS 26 native `UIGlassContainerEffect` capability investigated from Apple
  docs and exercised through the existing Swift availability factory; no
  shader reimplementation or cross-platform visual imitation.
- [x] Minimal public addition: common `GlassContainer` plus iOS-only
  `createUIKitGlassContainerView`. Existing `GlassSurface` and capability
  contracts are unchanged; no version, dependency, catalog or release change.
- [x] Adjacent merge/overlap/separation, static and slid backdrop sampling,
  page scroll, real ancestor clipping (negative results documented), container
  boundary/z-order, resize, Compose input/accessibility and removal/rebuild
  cycles exercised with screenshots, XML/view-tree inspection and logs.
- [x] Android low-version fallback is non-sampling and non-fusing; iOS 17.5
  fallback is independent old system material with no container effect.
- [x] RIN-49 integration boundary and shared-file edits are listed; RIN-49
  components and MyCHU are not used or modified.

### Residual risks

- The Android evidence comes from dedicated SwiftShader x86_64 emulators
  (API 35/32/24); physical devices, other GPUs, API 33–34, frame pacing and
  sustained GPU allocation are not measured. RIN-51 owns those long-duration
  and combined-component checks.
- iOS rendering/touch/release is verified on Simulator runtimes and an unsigned
  arm64 device build, not on physical devices. The device artifact confirms
  weak imports for both `UIGlassEffect` and `UIGlassContainerEffect`; runtime
  checks on a physical iPhone remain outstanding.
- Android container members are an upstream portal overlay: they require
  `GlassBackdrop`, share its material and ignore ancestor Compose clipping.
  Only passive `GlassSurface` children are supported; a misuse (missing
  backdrop, a button inside the container, out-of-bounds members, more than
  eight members) is not automatically repaired and is documented as
  unsupported rather than silently simulated.
- iOS `GlassContainer` implements only the passive-surface subset. Its single
  native overlay does not provide a Composable foreground slot or morph/ID
  animation. Native animations between shapes, interactive UIKit content and
  VoiceOver/TalkBack traversal are outside this round.
- Removal/recreation restores pixels and clears native effects; the Android
  `meminfo` PSS observation is short and noisy, and the iOS weak-reference
  check is object-level, not a heap/GPU profiler. Neither proves leak-free
  long-duration behavior.
- API/ABI dumps were generated from the final source signature set and verified
  by the macOS ABI check plus its intentional-drift negative check. A combined
  RIN-49 + RIN-50 ABI must be regenerated after rebasing onto the merged RIN-49
  branch; neither branch's dump should be copied over the other.

### Merge and handoff

Keep this PR Draft until independent review. After RIN-49 is reviewed and
authorized for merge, rebase this branch on that result, preserve both probes
and tests, regenerate combined ABI and rerun only the affected checks. Do not
merge, publish a version, enable MyCHU production glass, modify RIN-30 or start
G3 from this branch.
