package moe.rinn.adaptiveglass.platform.apple

import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.ObjCAction
import platform.Foundation.NSLog
import platform.Foundation.NSSelectorFromString
import platform.UIKit.UIControlEventTouchUpInside
import platform.UIKit.UIButton
import platform.UIKit.UIButtonTypeSystem
import platform.UIKit.UIColor
import platform.UIKit.UIImage
import platform.UIKit.UIVisualEffect
import platform.UIKit.UIVisualEffectView
import platform.UIKit.UIViewAutoresizingFlexibleHeight
import platform.UIKit.UIViewAutoresizingFlexibleWidth
import platform.darwin.NSObject

@OptIn(ExperimentalForeignApi::class)
internal class UIKitGlassProbe(
    effect: UIVisualEffect,
    label: String = "UIKit",
    accessibilityId: String? = null,
) {
    val view = UIVisualEffectView(effect)
    private val button = UIButton.buttonWithType(UIButtonTypeSystem)
    private val action = ButtonAction()

    private class ButtonAction : NSObject() {
        var callback: (() -> Unit)? = null

        @ObjCAction
        fun tap() {
            callback?.invoke()
        }
    }

    init {
        view.layer.cornerRadius = 22.0
        view.clipsToBounds = true
        button.setFrame(view.contentView.bounds)
        button.autoresizingMask = UIViewAutoresizingFlexibleWidth or UIViewAutoresizingFlexibleHeight
        button.accessibilityIdentifier = accessibilityId
        button.setTitle(label, platform.UIKit.UIControlStateNormal)
        button.setImage(UIImage.systemImageNamed("drop"), platform.UIKit.UIControlStateNormal)
        button.addTarget(action, NSSelectorFromString("tap"), UIControlEventTouchUpInside)
        view.contentView.addSubview(button)
        NSLog("GlassProbe UIKit created")
    }

    fun update(enabled: Boolean, dark: Boolean, onTap: () -> Unit) {
        button.enabled = enabled
        val foreground = if (dark) UIColor.whiteColor else UIColor.blackColor
        button.setTitleColor(foreground, platform.UIKit.UIControlStateNormal)
        button.tintColor = foreground
        action.callback = onTap
    }

    fun releaseCallback() {
        action.callback = null
        NSLog("GlassProbe UIKit callback released")
    }
}
