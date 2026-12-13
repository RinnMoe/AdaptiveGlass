package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor

/**
 * Draws a passive glass panel with 20 dp rounded corners.
 *
 * Supply the actual [host] and bounds through layout modifiers such as size,
 * alignment and padding. Place the panel over Compose-drawn background in the
 * same host: inside GlassBackdrop on Android, or as a UIKit overlay on iOS.
 * Keep foreground Compose content outside the panel bounds on iOS because the
 * native view is composited above the Compose canvas.
 *
 * The surface owns no actions, semantics or content. If the host is unavailable,
 * it reserves the layout space without painting. See [glassMaterialFor] to query
 * eligibility for the declared host.
 */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassSurface(host: GlassHost, modifier: Modifier = Modifier) {
    if (glassMaterialFor(host) == GlassMaterial.Unavailable) {
        Box(modifier)
    } else {
        PlatformGlassSurface(modifier)
    }
}

internal const val GlassSurfaceCornerRadius = 20

@Composable
internal expect fun PlatformGlassSurface(modifier: Modifier)
