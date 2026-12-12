package moe.rinn.adaptiveglass.uikit

import kotlinx.cinterop.ExperimentalForeignApi
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.internal.interop.AGGlassEffectFactory
import platform.UIKit.UIVisualEffectView

/**
 * Creates a native effect view for UIKit content. Call on the UI thread.
 * Place it as an overlay and attach native children to its contentView. The caller owns
 * placement and cleanup of any children or actions it installs.
 */
@ExperimentalAdaptiveGlassApi
@OptIn(ExperimentalForeignApi::class)
public fun createUIKitGlassEffectView(): UIVisualEffectView =
    UIVisualEffectView(AGGlassEffectFactory.makeEffect())
