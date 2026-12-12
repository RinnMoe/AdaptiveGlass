package moe.rinn.adaptiveglass.consumer

import androidx.compose.ui.window.ComposeUIViewController
import platform.UIKit.UIViewController

fun consumerViewController(): UIViewController = ComposeUIViewController { ConsumerPage() }
