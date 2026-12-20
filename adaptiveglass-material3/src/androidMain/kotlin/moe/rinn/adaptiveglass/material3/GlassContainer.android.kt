package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Dp
import com.wexpa.liquidglass.GlassEffectContainer
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor

@Composable
internal actual fun PlatformGlassContainer(
    host: GlassHost,
    modifier: Modifier,
    spacing: Dp,
    content: @Composable () -> Unit,
) {
    if (glassMaterialFor(host) == GlassMaterial.AndroidAgsl) {
        // Callers must place this below GlassBackdrop; without LiquidGlassTheme the upstream
        // portal has no recorded source and paints no member glass.
        GlassEffectContainer(modifier = modifier, spacing = spacing) { content() }
    } else {
        // LiquidGlass 1.0.0 container members draw only through its shader pass. Keep the
        // upstream non-sampling fallback by letting each GlassSurface render standalone.
        Box(modifier) { content() }
    }
}
