package moe.rinn.adaptiveglass.sample

import androidx.compose.ui.window.ComposeUIViewController
import moe.rinn.adaptiveglass.GlassHost
import platform.UIKit.UIUserInterfaceStyle
import platform.UIKit.UIViewController

fun showcaseViewController(inspectNative: (() -> String)? = null): UIViewController {
    lateinit var controller: UIViewController
    controller = ComposeUIViewController {
        AdaptiveGlassShowcase(
            host = GlassHost.UIKitOverlay,
            onThemeOverride = { dark ->
                controller.overrideUserInterfaceStyle = if (dark) {
                    UIUserInterfaceStyle.UIUserInterfaceStyleDark
                } else {
                    UIUserInterfaceStyle.UIUserInterfaceStyleLight
                }
            },
            inspectNative = inspectNative,
        )
    }
    return controller
}
