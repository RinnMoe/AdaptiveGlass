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
 * glass. Only [GlassSurface] calls of the matching [host] within this container participate;
 * ordinary Compose content keeps its normal appearance and semantics. Each surface keeps its own
 * layout, size and shape. [spacing] is the distance at which nearby members may grow a fused neck;
 * negative values are treated as zero.
 *
 * On Android API 33+ this delegates to LiquidGlass 1.0.0's `GlassEffectContainer` and its single
 * AGSL pass, so members draw with the container's shared material and up to eight members are
 * supported by that upstream shader. On iOS 26+ one native `UIGlassContainerEffect` overlay hosts
 * the member `UIGlassEffect` views. A native container never merges with views outside its own
 * boundary or in another window.
 *
 * On Android API 24–32 and iOS 17.5–25, where the container effect is unavailable, this composes
 * [content] without a container effect. Each [GlassSurface] keeps its standalone platform
 * fallback (upstream non-sampling Android gradient or Apple's older system material); those
 * fallbacks do not fuse. An unavailable [host] or mismatched host composes the content in a
 * plain [Box].
 */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassContainer(
    host: GlassHost,
    modifier: Modifier = Modifier,
    spacing: Dp = 20.dp,
    content: @Composable () -> Unit,
) {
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
