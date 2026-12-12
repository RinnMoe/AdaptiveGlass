package moe.rinn.adaptiveglass.material3

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.UIKitInteropInteractionMode
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitView
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.ObjCAction
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView
import platform.Foundation.NSSelectorFromString
import platform.UIKit.UIButton
import platform.UIKit.UIButtonConfiguration
import platform.UIKit.UIButtonTypeSystem
import platform.UIKit.UIColor
import platform.UIKit.UIControlEventTouchUpInside
import platform.UIKit.UIImage
import platform.UIKit.UIViewAutoresizingFlexibleHeight
import platform.UIKit.UIViewAutoresizingFlexibleWidth
import platform.darwin.NSObject

@ExperimentalAdaptiveGlassApi
@OptIn(ExperimentalComposeUiApi::class, ExperimentalForeignApi::class)
@Composable
internal actual fun PlatformGlassButton(
    label: String?,
    icon: GlassIcon?,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier,
    enabled: Boolean,
) {
    val action = remember { ButtonAction() }
    val selector = NSSelectorFromString("activate")
    UIKitView(
        factory = {
            val effect = createUIKitGlassEffectView()
            effect.layer.cornerRadius = 24.0
            effect.clipsToBounds = true
            val button = UIButton.buttonWithType(UIButtonTypeSystem)
            button.setFrame(effect.contentView.bounds)
            button.autoresizingMask = UIViewAutoresizingFlexibleWidth or UIViewAutoresizingFlexibleHeight
            button.addTarget(action, selector, UIControlEventTouchUpInside)
            effect.contentView.addSubview(button)
            action.button = button
            effect
        },
        modifier = modifier,
        update = {
            val button = checkNotNull(action.button)
            val configuration = UIButtonConfiguration.plainButtonConfiguration()
            configuration.title = label
            configuration.image = when (icon) {
                GlassIcon.Add -> UIImage.systemImageNamed("plus")
                GlassIcon.Drop -> UIImage.systemImageNamed("drop")
                null -> null
            }
            configuration.imagePadding = 8.0
            configuration.baseForegroundColor = UIColor.labelColor
            button.configuration = configuration
            button.accessibilityLabel = contentDescription
            button.enabled = enabled
            action.callback = if (enabled) onClick else null
        },
        onRelease = {
            action.callback = null
            action.button?.removeTarget(action, selector, UIControlEventTouchUpInside)
            action.button = null
        },
        properties = UIKitInteropProperties(
            interactionMode = UIKitInteropInteractionMode.NonCooperative,
            isNativeAccessibilityEnabled = true,
            placedAsOverlay = true,
        ),
    )
}

@OptIn(ExperimentalForeignApi::class)
private class ButtonAction : NSObject() {
    var button: UIButton? = null
    var callback: (() -> Unit)? = null

    @ObjCAction
    fun activate() {
        callback?.invoke()
    }
}
