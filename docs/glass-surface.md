# GlassSurface

`adaptiveglass-material3` provides an experimental, passive `GlassSurface`.
It draws a fixed 20 dp rounded panel and accepts placement and size through
a Compose `Modifier`. The surface has no content slot, click action or
accessibility node of its own. Give adjacent Compose content its own semantics.

## Decision

The upstream Android Surface can host Compose content and use Compose
shapes. Apple samples the Compose canvas when the effect view is installed
as a UIKit overlay. That native view is composited above the Compose canvas,
so Compose content at the same coordinates would be behind the material.
G0 demonstrated native UIKit children in `contentView`. Its underlay
comparison did not sample the same Compose canvas.

The common API is a bounded panel. Support for modifiers covers ordinary
placement and size, such as alignment and padding. Each platform clips its
own material to the corners. Draw modifiers, masks, graphics transforms,
arbitrary shapes, stacked native overlays and foreground content slots fall
outside the contract. System material appearance varies with the OS, theme
and background.

## Rendering and host requirements

| Platform | Rendering | Required arrangement |
| --- | --- | --- |
| Android API 33+ | LiquidGlass Material 3 1.0.0 non-interactive Surface using upstream AGSL | Place the Compose-drawn background and panel under one `GlassBackdrop`, with the panel after the background. |
| Android API 24–32 | Upstream non-sampling gradient fallback | Use the same backdrop and pass the current dark mode. |
| iOS 26+ | System `UIGlassEffect` via the core UIKit factory | Place the panel over Compose-drawn background in the same Compose host and window. The native view is installed as an overlay. UIKit appearance controls the material. |
| iOS 17.5 through pre-26 | `UIBlurEffect(.systemMaterial)` via the same factory | Use the same overlay layout and appearance rules. |
| Unavailable | Empty Compose layout with the requested bounds | `GlassHost.None`, a host for the other platform, or an unsupported OS. Query `glassMaterialFor(host)` to choose alternate UI. |

Host selection declares eligibility. The API cannot verify the arrangement
or determine whether the renderer can sample a particular layer. Multiple
windows, Android native surfaces and Apple underlay sampling are outside
the verified layout. The Apple overlay opts out of interaction and native
accessibility. Compose removes the interop view when the panel leaves
composition and the release callback clears the native effect. The component
attaches no actions or delegates.

For UIKit-owned foreground content, the iOS-only core extension
`createUIKitGlassEffectView()` exposes an effect view with a native
`contentView`. The caller manages geometry, actions, accessibility and
cleanup. The common Surface has no platform-specific tuning parameters.

## Example

Pass `GlassHost.AndroidBackdrop` from Android and `GlassHost.UIKitOverlay`
from iOS.

```kotlin
@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
fun PreviewPanel(host: GlassHost, dark: Boolean, background: Color) {
    Column {
        GlassBackdrop(background = background, dark = dark) {
            Box(Modifier.fillMaxWidth().height(160.dp), contentAlignment = Alignment.Center) {
                Canvas(Modifier.matchParentSize()) {
                    drawRect(Color(0xFF254CFF))
                    drawRect(Color(0xFFFFCB30), size = Size(size.width / 2, size.height))
                }
                GlassSurface(host, Modifier.size(160.dp, 76.dp))
            }
        }
        Text("Preview")
    }
}
```

## Verification entry points

- Android. Launch the Sample activity with the boolean intent extra
  `surface-probe`. Run `androidApp/verify-surface-emulator.py` with the
  serial of a dedicated emulator, the Sample APK and an evidence directory.
  The script records the APK hash, OS, accessible nodes, interaction results,
  and paired screenshots.
- iOS. Launch with `--surface-probe`. `GlassSurfaceTests` captures the
  backdrop phases, verifies the real effect class and clipping configuration
  in the UIKit view hierarchy, and exercises resize, effect release,
  panel restoration and touch. The Simulator workflow includes the Surface test in its dark
  run. Select `legacy_runtime=17.5` to run both appearances on the legacy
  runtime.
- Compare rows through a stripe edge inside and outside the panel, and
  compare the same positions after removal. A fixed translucent tint over a
  sharp edge preserves two flat colors at the original boundary. A smooth
  transition across many panel pixels demonstrates spatial processing.

See the [Android spike](spikes/android-liquidglass.md),
[iOS spike](spikes/ios-liquidglass.md) and [G0 matrix](spikes/distribution.md#g0-能力矩阵)
for the earlier evidence. `GlassHost.AndroidBackdrop` reports AGSL capability
rather than visible paint completion (upstream `GlassRegion` records child
content into `GlassOverlay` via `DisposableEffect` and compiles `RuntimeShader`
on first use; any transient initial-frame race in external reports remains
unconfirmed), and untinted `GlassSurface` contrast depends on the underlying
backdrop luminance. Physical devices and GPUs, sustained memory behavior,
TalkBack and VoiceOver traversal require separate testing.
