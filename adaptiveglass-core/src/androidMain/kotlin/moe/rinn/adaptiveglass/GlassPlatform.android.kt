package moe.rinn.adaptiveglass

import android.os.Build
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import com.wexpa.liquidglass.LiquidGlassTheme

internal actual fun currentPlatformGlassMaterial(): GlassMaterial =
    androidGlassMaterial(Build.VERSION.SDK_INT)

@Composable
public actual fun GlassBackdrop(
    background: Color,
    dark: Boolean,
    content: @Composable () -> Unit,
): Unit = LiquidGlassTheme(dark = dark, background = background) { content() }
