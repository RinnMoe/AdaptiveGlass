package moe.rinn.adaptiveglass

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

/**
 * Supplies Android LiquidGlass with its backdrop scope and theme inputs. Use the
 * same [dark] and [background] as the surrounding app theme.
 *
 * On Android API 33+ the upstream AGSL layers are rendered at 90% of full
 * resolution and scaled back up (RIN-95); this slightly softens fine rim and
 * refraction detail in exchange for a large reduction in shader cost. The
 * API 24–32 visual fallback is unaffected.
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
