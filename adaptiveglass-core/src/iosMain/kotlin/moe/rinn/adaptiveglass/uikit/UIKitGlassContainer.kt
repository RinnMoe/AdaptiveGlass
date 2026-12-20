package moe.rinn.adaptiveglass.uikit

import androidx.compose.ui.unit.Dp
import kotlinx.cinterop.ExperimentalForeignApi
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.internal.interop.AGGlassEffectFactory
import platform.UIKit.UIVisualEffectView

/**
 * Creates an iOS 26+ native glass container for UIKit-owned content, or returns `null` on earlier
 * iOS releases. Call on the UI thread. [spacing] is the distance at which child glass shapes start
 * to merge, in points. It must be finite: `NaN` and infinite values throw [IllegalArgumentException].
 * Negative finite values are treated as zero.
 *
 * Add `UIVisualEffectView` children created by [createUIKitGlassEffectView] directly to the
 * returned view's `contentView`. The caller owns each child's frame, clipping, native content,
 * accessibility and cleanup. On earlier iOS releases use individual [createUIKitGlassEffectView]
 * views (system material) instead; they do not fuse. Reuse does not cross containers or windows.
 */
@ExperimentalAdaptiveGlassApi
@OptIn(ExperimentalForeignApi::class)
public fun createUIKitGlassContainerView(spacing: Dp): UIVisualEffectView? {
    require(spacing.value.isFinite()) { "Glass container spacing must be finite; was $spacing" }
    val resolved = if (spacing.value < 0f) 0f else spacing.value
    val effect = AGGlassEffectFactory.makeContainerEffectWithSpacing(resolved.toDouble()) ?: return null
    return UIVisualEffectView(effect)
}
