package moe.rinn.adaptiveglass.sample

import androidx.compose.ui.window.ComposeUIViewController
import platform.UIKit.UIViewController

fun sampleViewController(): UIViewController = ComposeUIViewController { SampleApp() }
