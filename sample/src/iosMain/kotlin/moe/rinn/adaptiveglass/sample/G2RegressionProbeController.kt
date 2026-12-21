package moe.rinn.adaptiveglass.sample

import androidx.compose.ui.window.ComposeUIViewController
import moe.rinn.adaptiveglass.GlassHost
import platform.UIKit.UIUserInterfaceStyle
import platform.UIKit.UIViewController

fun g2RegressionProbeViewController(inspectNative: (() -> String)? = null): UIViewController {
    lateinit var controller: UIViewController
    controller = ComposeUIViewController {
        G2RegressionProbe(
            host = GlassHost.UIKitOverlay,
            inspectNative = inspectNative,
            onDarkChanged = { dark ->
                val style = if (dark) {
                    UIUserInterfaceStyle.UIUserInterfaceStyleDark
                } else {
                    UIUserInterfaceStyle.UIUserInterfaceStyleLight
                }
                controller.overrideUserInterfaceStyle = style
                controller.view?.overrideUserInterfaceStyle = style
                controller.view?.window?.overrideUserInterfaceStyle = style
            },
        )
    }
    return controller
}
