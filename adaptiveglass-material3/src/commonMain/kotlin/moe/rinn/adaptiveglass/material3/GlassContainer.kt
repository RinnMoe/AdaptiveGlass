package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor

/**
 * Groups passive [GlassSurface] children so an eligible platform can merge nearby glass shapes.
 *
 * This is an explicit container boundary, not a modifier that turns arbitrary Compose content into
 * glass. Place only passive [GlassSurface] members inside it; do not nest buttons, controls,
 * foreground content or another glass component. Each surface keeps its own layout, size and
 * shape. [spacing] is the distance at which nearby members may grow a fused neck. It must be
 * finite: `NaN` and infinite values throw [IllegalArgumentException]. Negative finite values are
 * treated as zero.
 *
 * On Android API 33+ this delegates to LiquidGlass 1.0.0's `GlassEffectContainer` and its single
 * AGSL pass, so members draw with the container's shared material and up to eight members are
 * supported by that upstream shader (additional members are not painted by that shader). The
 * Android path requires an enclosing [moe.rinn.adaptiveglass.GlassBackdrop]; outside it the
 * upstream portal has no backdrop and paints nothing. On iOS 26+ one native
 * `UIGlassContainerEffect` overlay hosts the member `UIGlassEffect` views. A native container
 * never merges with views outside its own boundary or in another window.
 *
 * On Android API 24–32 and iOS 17.5–25, where the container effect is unavailable, this composes
 * [content] without a container effect. Each [GlassSurface] keeps its standalone platform
 * fallback (upstream non-sampling Android gradient or Apple's older system material); those
 * fallbacks do not fuse. An unavailable [host] or mismatched host composes the content in a plain
 * [Box].
 *
 * Native container overlays do not inherit an ancestor Compose clip on either platform: Android
 * AGSL members and the iOS `UIKitView` overlay keep their full native bounds even when an
 * enclosing Compose `clip` is applied. Keep members inside the container's layout bounds. For
 * UIKit-owned containers the caller can clip its own native hierarchy. Draw modifiers, arbitrary
 * ancestor clipping, transforms and arbitrary foreground composition are outside this contract.
 */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassContainer(
    host: GlassHost,
    modifier: Modifier = Modifier,
    spacing: Dp = 20.dp,
    content: @Composable () -> Unit,
) {
    require(spacing.value.isFinite()) { "GlassContainer spacing must be finite; was $spacing" }
    if (glassMaterialFor(host) == GlassMaterial.Unavailable) {
        Box(modifier) { content() }
    } else {
        PlatformGlassContainer(host, modifier, if (spacing < 0.dp) 0.dp else spacing, content)
    }
}

@Composable
internal expect fun PlatformGlassContainer(
    host: GlassHost,
    modifier: Modifier,
    spacing: Dp,
    content: @Composable () -> Unit,
)
