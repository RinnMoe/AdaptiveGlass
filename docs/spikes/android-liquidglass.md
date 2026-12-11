# Android LiquidGlass feasibility spike

[RIN-42](https://linear.app/rinncode/issue/RIN-42/g02-android-上游依赖与真实渲染验证) ·
[Draft PR #2](https://github.com/RinnMoe/AdaptiveGlass/pull/2) ·
`codex/rin-42-android-spike`

G0.1 accepted baseline `da6c06ca9d4badfaaf032f167fe03588b0e9498b`.
Runtime source `1f83e6c761e4e0f540fa64c80012885ad3c340bc`.
Local debug APK SHA-256
`6cee8515f9d4cbf7aacb22501a6f4c7c27f8ee2d699541cc67221626230deb3e`.

## Published dependencies

[LiquidGlass v1.0.0](https://github.com/shayann07/liquidglass/releases/tag/v1.0.0)
resolves to upstream source commit `4a71394804dcc39130c6b8386f7e4f2a06d36094`.
The [root core POM and metadata](https://repo.maven.apache.org/maven2/dev/shayxo/liquidglass/liquidglass/1.0.0/)
and [root Material 3 POM and metadata](https://repo.maven.apache.org/maven2/dev/shayxo/liquidglass/liquidglass-material3/1.0.0/)
describe the published multiplatform modules. The app declares both coordinates
at 1.0.0. Gradle Module Metadata forwards the Android runtime variants to
[`liquidglass-android`](https://repo.maven.apache.org/maven2/dev/shayxo/liquidglass/liquidglass-android/1.0.0/)
and [`liquidglass-material3-android`](https://repo.maven.apache.org/maven2/dev/shayxo/liquidglass/liquidglass-material3-android/1.0.0/).
Dependencies are in `:androidApp` only.

Both downloaded AAR manifests declare min SDK 24. Their AAR metadata declares
min compile SDK 37.0, extension 0, min AGP metadata value 1.0.0 and no core
library desugaring requirement. The inspected Android renderer and Material
button classes have Java 11 class-file version 55 and Kotlin metadata
`[2,4,0]`. The project compiled their actual signatures using Kotlin 2.4.21.
The G0.1 compile SDK 37.0, AGP 9.3.1 and Gradle 9.5.0 passed
`:androidApp:checkDebugAarMetadata`.

The runtime graph resolved Kotlin stdlib 2.4.21, CMP runtime, foundation and UI
1.12.2 and JetBrains Material 3 1.9.0, selected on Android as AndroidX Compose
1.12.1 and AndroidX Material 3 1.4.0. The Material 3 adapter also brings
JetBrains NavigationEvent Compose 1.1.0, unified to AndroidX NavigationEvent
Compose 1.1.1 in the host. Its older Compose and Kotlin requests converge on
the host versions. The full `debugRuntimeClasspath` tree is part of the
Android CI artifact and the Linear evidence package. No unresolved
dependencies or extra version overrides were found.

The APK includes the tagged Apache-2.0 LICENSE and upstream NOTICE under
`assets/licenses/liquidglass/`. The NOTICE preserves Shayan's copyright and
the upstream attributions. The production code directly delegates to upstream
components and carries no shader, renderer, gesture or backdrop implementation.

## Sample and reproduction

1. Build and install the APK on a dedicated emulator. Start the Android app.
2. Compare **LiquidGlass** with the stock **Material 3** controls. **Shift** steps
   the same grid across both panels. **Glass** selects the upstream material or
   `Glass.Identity` at the same coordinates. **Motion** drives both canvases
   from a shared animation state. The grid uses drawn Compose content.
3. Switch **Dark theme**. Use **Disable actions** and tap each control. Re-enable,
   tap each glass button five times while the backdrop is moving, then tap each
   stock button once. Hold and release the glass text button.
4. Open **Original counter**, tap **Increment**, back out, send the app home and
   reopen it. Rotate to landscape and back. Verify the glass counters resume.
5. Collect screenshots with `adb shell screencap -p`, accessibility hierarchies
   with `adb shell uiautomator dump`, rotation events with
   `adb logcat -d -b events` and frame stats with `adb shell dumpsys gfxinfo`.
   Pin an emulator serial for all ADB operations.

```powershell
.\gradlew.bat :androidApp:assembleDebug :sample:testAndroidHostTest :androidApp:checkDebugAarMetadata --console=plain
.\gradlew.bat :androidApp:dependencies --configuration debugRuntimeClasspath --console=plain
adb -s <serial> install -r androidApp/build/outputs/apk/debug/androidApp-debug.apk
adb -s <serial> shell am start -W -n moe.rinn.adaptiveglass.sample.android/.MainActivity
```

The tagged Android sample and the published sources use
`LiquidGlassTheme` over both the drawable backdrop and the glass controls.
Its outer region records the Compose content once per frame, keeps each glass
foreground out of the recording, and draws the glass and foreground in an
overlay positioned relative to the root. With no region, upstream
`glassEffect` draws its stand-in. The public Button accepts a
`@Composable RowScope.() -> Unit` slot and IconButton takes
`@Composable () -> Unit`. The spike supplies two Compose Text nodes and a
custom Compose icon respectively.


## Runtime evidence

The same local debug APK was installed on three dedicated Android Emulator
AVDs, all x86_64 with Google APIs images, Pixel 6 hardware profiles,
1080 × 2400 px and 420 dpi. The final runs used the host Intel Arc 140T GPU
through the emulator's OpenGL ES translator on Windows 11 with WHPX. The
OpenGL/Skia pipeline and AVD image details are captured in the evidence.
These are emulator results.

| AVD | System image | Scope |
| --- | --- | --- |
| `RIN42_API35` | Android 15, API 35, `AE3A.240806.043/12960925` | Full interaction, lifecycle and AGSL verification |
| `RIN42_API32` | Android 12L, API 32, `SE1B.240122.005/11418786` | Full interaction, lifecycle and fallback verification |
| `RIN42_API24` | Android 7.0, API 24, `NYC/6696031` | Minimum-version cold boot, visible fallback, enabled and disabled taps |

- **API 35.** A debugger breakpoint on
  `android.graphics.RenderEffect.createRuntimeShaderEffect` stopped on the
  main thread. The stack names upstream `createGlassRenderEffect`
  (`LiquidGlass.android.kt:185`), `GlassEffectCache.panel`, and the overlay
  draw path. This is positive evidence that the app uses the AGSL render
  effect. With the glass on, strips inside the controls are softened and
  displaced near their edges. In the screenshots `shifted.png` and
  `shifted-identity.png`, the surrounding grid is unchanged, while the
  refraction and softening disappear with `Glass.Identity`. Two motion
  frames show the result following the grid. For a 250 × 12 px text-free
  interior crop, mean per-channel absolute change is 16.78 after **Shift**
  and 14.04 between the two motion frames, on an 8-bit scale.
- **API 32.** A breakpoint stopped inside upstream
  `GlassFallbackKt.drawGlassFallback`, called by `liquidGlassCore`. Both
  controls draw the fallback surface and shading, remain visible in both
  themes, and have no sampled refraction. In the same relative crop,
  the mean change is 0.27 after **Shift** and 0.23 between motion frames.
  The corresponding outside crop changes by 45.59 and 42.22 respectively.
  v1.0.0 exposes a platform blur capability on API 31+, but the rendered
  Button and IconButton branch in this scenario uses the fallback and
  does not apply that backdrop blur.
- **API 24.** The same APK cold-started and displayed both fallback controls.
  Each control advanced its counter once. Dark theme and disabled state
  remained visible, and taps on the disabled controls did not advance either
  count. No app crash was recorded during the smoke check.
- **Interaction and lifecycle on API 35 and 32.** Tapping each glass button
  five times during motion produced counts 5 and 5, and tapping each stock
  control once produced counts 1 and 1. A 2.6-second press advanced the
  text button to 6 once on release. Upstream press deformation is visible
  on API 35 in `pressed.png`. Taps on the four disabled controls left all
  counters at 0. The baseline advanced to 1, and returning from it,
  foregrounding after Home, and rotating to landscape and back preserved
  the glass counts. Activity destroy/create events were observed twice on
  each platform. No app crash, persistent black surface, or persistent
  sampling drift was found in these sessions.
- **Frame pacing.** During motion and repeated taps, `dumpsys gfxinfo` on
  API 35 recorded 369 frames, 9.21% janky (legacy metric 82.11%), and
  26 ms median / 48 ms p95. API 32 recorded 344 frames, 16.57% janky
  (legacy metric 82.27%), and 20 ms median / 34 ms p95. The emulator runs
  overlapped, so these are observational results with host contention.
  An earlier API 35 run on SwiftShader had a several-second visual
  startup delay, with an HWUI frame logged at about 12 s. Host GPU
  translation restored interactive operation, while the frame statistics
  still show uneven pacing. These results do not establish a device
  performance budget.

See the `RIN-42 Android runtime evidence` attachment on [Linear](https://linear.app/rinncode/issue/RIN-42/g02-android-上游依赖与真实渲染验证)
for original PNGs, accessibility XML, emulated OS fingerprints, APK hashes,
debugger stacks, frame and lifecycle logs, and the extracted dependency tree.
The final SHA's [Build samples workflow](https://github.com/RinnMoe/AdaptiveGlass/actions/workflows/ci.yml?query=branch%3Acodex%2Frin-42-android-spike)
provides Android APK, test XML and dependency output, and the iOS compile log.

## Capability matrix

| Capability | Status | Scope and limits |
| --- | --- | --- |
| Published Android dependencies | Verified | Both Android AARs resolve, compile and package with the pinned G0.1 toolchain. |
| AGSL on API 33+ | Verified on API 35 | Runtime shader effect, refraction and softened detail behind both controls. API 33 itself and other GPU/driver combinations remain untested. |
| Refraction and blur on API 24–32 | Unsupported for these controls | Android's AGSL branch is API 33+. Verified gradient/rim fallback and usable controls on real API 32 and API 24 system images. Other intermediate versions were not run. |
| Backdrop | Verified | Compose content inside the same outer upstream root is sampled. Source states that the overlay sits over ordinary content and does not inherit ancestor alpha. Separate windows, native views and other surface types were not tested. |
| Dynamic sampling | Verified on API 35 | Shift and motion frames visibly follow the grid. A quantitative latency bound and frame-by-frame synchronization remain unverified. |
| Button and IconButton | Verified | Upstream click/disable behavior and Compose text/count and icon slots. Two theme modes, prominent and regular presets, 16 dp rounded Button and circular IconButton, custom foreground and identity are exercised. Arbitrary paths, custom lens parameters, padding, border and injected interaction source are signature-level only. |
| Recomposition and page lifecycle | Verified for the tested sequences | Click and theme/enable recompositions, disposal by moving to baseline, re-entry, Activity recreation and foreground return. No persistent visual glitches observed in the captured states. |
| Resource ownership | Partial | Upstream uses remembered graphics layers and removes overlay entries in `DisposableEffect.onDispose`. Removal/re-entry behaved correctly. No heap or GPU allocation profiler verified reclamation or long-run leaks. |
| Accessibility | Partial | Live Android hierarchy exposes enabled/disabled on both controls, the text label/count and click target on Button, and a named `android.widget.Button` on IconButton. Both upstream and stock text buttons show clickable `android.view.View` containers with text descendants in these dumps. Screen reader announcement, focus traversal and large-text stress are unverified. |
| Performance and device coverage | Partial | Interactive on host-GPU emulator with the pacing and cold-draw limitation above. Physical Adreno/Mali/other GPU drivers, thermal behavior and production frame budgets are unverified. |

A future common API can evaluate click handling, enabled state, an accessible
name for icon-only actions, composable slots and theme-driven surface
appearance. Treat backdrop registration and platform fallback as separate
capabilities before making cross-platform guarantees.

The shared `sample` layout, Gradle version catalog, CMP configuration and
dual-platform CI workflow were kept at G0.1. The shared development
documentation has a small Android-only launch and NOTICE update, which can
conflict if RIN-43 edits the same lines. All runtime code and dependencies for
this spike live in `androidApp`.
