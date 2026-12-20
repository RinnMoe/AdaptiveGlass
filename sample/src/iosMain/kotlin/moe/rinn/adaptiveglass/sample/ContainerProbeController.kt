package moe.rinn.adaptiveglass.sample

import androidx.compose.ui.window.ComposeUIViewController
import moe.rinn.adaptiveglass.GlassHost
import platform.UIKit.UIViewController

fun containerProbeViewController(inspectNative: () -> String): UIViewController =
    ComposeUIViewController { GlassContainerProbe(GlassHost.UIKitOverlay, inspectNative) }
