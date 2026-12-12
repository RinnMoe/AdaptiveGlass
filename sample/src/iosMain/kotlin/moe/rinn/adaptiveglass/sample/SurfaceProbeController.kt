package moe.rinn.adaptiveglass.sample

import androidx.compose.ui.window.ComposeUIViewController
import moe.rinn.adaptiveglass.GlassHost
import platform.UIKit.UIViewController

fun surfaceProbeViewController(inspectNative: () -> String): UIViewController =
    ComposeUIViewController { SurfaceProbe(GlassHost.UIKitOverlay, inspectNative) }
