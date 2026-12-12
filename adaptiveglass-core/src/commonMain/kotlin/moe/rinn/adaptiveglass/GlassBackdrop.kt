package moe.rinn.adaptiveglass

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

/**
 * Supplies Android LiquidGlass with its backdrop scope and theme inputs. Use the
 * same [dark] and [background] as the surrounding app theme.
 *
 * On iOS this calls [content] directly. UIKit glass requires a native host and
 * follows UIKit appearance.
 */
@Composable
public expect fun GlassBackdrop(
    background: Color,
    dark: Boolean,
    content: @Composable () -> Unit,
)
