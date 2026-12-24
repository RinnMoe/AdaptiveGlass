package moe.rinn.adaptiveglass

import android.os.Build
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import com.wexpa.liquidglass.LiquidGlassTheme

// RIN-95: maintainer-approved quality/cost trade-off for the Android AGSL path.
// LiquidGlass renders its shader layers at this fraction of full resolution and
// scales the result back up; fine rim and refraction detail is slightly softer.
private const val AndroidAgslRenderScale = 0.85f

internal actual fun currentPlatformGlassMaterial(): GlassMaterial =
    androidGlassMaterial(Build.VERSION.SDK_INT)

@Composable
public actual fun GlassBackdrop(
    background: Color,
    dark: Boolean,
    content: @Composable () -> Unit,
): Unit = LiquidGlassTheme(
    dark = dark,
    background = background,
    renderScale = AndroidAgslRenderScale,
) { content() }
