package moe.rinn.adaptiveglass.consumer

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.material3.GlassIcon
import androidx.compose.ui.viewinterop.UIKitInteropInteractionMode
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitView
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.ObjCAction
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView
import platform.Foundation.NSLog
import platform.Foundation.NSSelectorFromString
import platform.UIKit.UIBlurEffect
import platform.UIKit.UIButton
import platform.UIKit.UIButtonTypeSystem
import platform.UIKit.UIColor
import platform.UIKit.UIControlEventTouchUpInside
import platform.UIKit.UIControlStateNormal
import platform.UIKit.UIImage
import platform.UIKit.UIViewAutoresizingFlexibleHeight
import platform.UIKit.UIViewAutoresizingFlexibleWidth
import platform.darwin.NSObject

@OptIn(ExperimentalComposeUiApi::class, ExperimentalForeignApi::class, ExperimentalAdaptiveGlassApi::class)
@Composable
internal actual fun GlassProbe(icon: GlassIcon, onClick: () -> Unit, modifier: Modifier, enabled: Boolean) {
    val dark = isSystemInDarkTheme()
    val action = remember { ProbeAction() }
    val selector = NSSelectorFromString("tap")
    UIKitView(
        factory = {
            val view = createUIKitGlassEffectView()
            val blur = view.effect is UIBlurEffect
            val expected = if (blur) GlassMaterial.AppleSystemMaterial else GlassMaterial.AppleLiquidGlass
            check(glassMaterialFor(GlassHost.UIKitOverlay) == expected)
            val material = if (blur) "UIBlurEffect" else "UIGlassEffect"
            NSLog("AdaptiveGlass distribution factory: " + material)
            view.layer.cornerRadius = 22.0
            view.clipsToBounds = true
            val button = UIButton.buttonWithType(UIButtonTypeSystem)
            button.setFrame(view.contentView.bounds)
            button.autoresizingMask = UIViewAutoresizingFlexibleWidth or UIViewAutoresizingFlexibleHeight
            button.setTitle("Glass +1", UIControlStateNormal)
            val symbol = when (icon) {
                GlassIcon.Add -> "plus"
                GlassIcon.Drop -> "drop"
            }
            button.setImage(UIImage.systemImageNamed(symbol), UIControlStateNormal)
            button.addTarget(action, selector, UIControlEventTouchUpInside)
            view.contentView.addSubview(button)
            action.button = button
            view
        },
        modifier = modifier,
        update = {
            val button = checkNotNull(action.button)
            button.enabled = enabled
            val foreground = if (dark) UIColor.whiteColor else UIColor.blackColor
            button.setTitleColor(foreground, UIControlStateNormal)
            button.tintColor = foreground
            action.callback = onClick
        },
        onRelease = {
            action.callback = null
            action.button?.removeTarget(action, selector, UIControlEventTouchUpInside)
            action.button = null
            NSLog("AdaptiveGlass distribution probe released")
        },
        properties = UIKitInteropProperties(
            interactionMode = UIKitInteropInteractionMode.NonCooperative,
            isNativeAccessibilityEnabled = true,
            placedAsOverlay = true,
        ),
    )
}

@OptIn(ExperimentalForeignApi::class)
private class ProbeAction : NSObject() {
    var button: UIButton? = null
    var callback: (() -> Unit)? = null

    @ObjCAction
    fun tap() {
        callback?.invoke()
    }
}
