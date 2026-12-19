package moe.rinn.adaptiveglass.material3

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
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
import platform.UIKit.UIControlEventTouchUpInside
import platform.UIKit.UIViewAutoresizingFlexibleHeight
import platform.UIKit.UIViewAutoresizingFlexibleWidth
import platform.UIKit.setAccessibilityLabel
import platform.darwin.NSObject

@OptIn(ExperimentalAdaptiveGlassApi::class, ExperimentalComposeUiApi::class, ExperimentalForeignApi::class)
@Composable
internal actual fun PlatformGlassFloatingActionButton(
    icon: GlassIcon,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier,
    enabled: Boolean,
) {
    val action = remember { FabAction() }
    val selector = NSSelectorFromString("activate")
    val density = LocalDensity.current.density
    var minSideDp by remember { mutableStateOf(56f) }
    val sized = modifier.onSizeChanged { size ->
        if (size.width > 0 && size.height > 0 && density > 0f) {
            minSideDp = minOf(size.width, size.height) / density
        }
    }
    UIKitView(
        factory = {
            val effect = createUIKitGlassEffectView()
            effect.layer.cornerRadius = 28.0
            effect.clipsToBounds = true
            val button = UIButton.buttonWithType(UIButtonTypeSystem)
            button.setFrame(effect.contentView.bounds)
            button.autoresizingMask = UIViewAutoresizingFlexibleWidth or UIViewAutoresizingFlexibleHeight
            button.addTarget(action, selector, UIControlEventTouchUpInside)
            effect.contentView.addSubview(button)
            action.button = button
            effect
        },
        modifier = sized,
        update = {
            val button = checkNotNull(action.button)
            it.layer.cornerRadius = minSideDp / 2.0
            it.userInteractionEnabled = enabled
            val configuration = UIButtonConfiguration.plainButtonConfiguration()
            configuration.image = icon.uiImage()
            button.configuration = configuration
            button.setAccessibilityLabel(contentDescription)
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
private class FabAction : NSObject() {
    var button: UIButton? = null
    var callback: (() -> Unit)? = null

    @ObjCAction
    fun activate() {
        callback?.invoke()
    }
}
