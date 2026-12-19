package moe.rinn.adaptiveglass.sample

import androidx.compose.ui.window.ComposeUIViewController
import moe.rinn.adaptiveglass.GlassHost
import platform.UIKit.UIUserInterfaceStyle
import platform.UIKit.UIViewController

fun toolbarFabProbeViewController(inspectNative: (() -> String)? = null): UIViewController {
    lateinit var controller: UIViewController
    controller = ComposeUIViewController {
        ToolbarFabProbe(
            host = GlassHost.UIKitOverlay,
            inspectNative = inspectNative,
            onDarkChanged = { dark ->
                controller.overrideUserInterfaceStyle = if (dark) {
                    UIUserInterfaceStyle.UIUserInterfaceStyleDark
                } else {
                    UIUserInterfaceStyle.UIUserInterfaceStyleLight
                }
            },
        )
    }
    return controller
}
