package moe.rinn.adaptiveglass.distribution

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.UIKitInteropInteractionMode
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitView
import kotlinx.cinterop.ExperimentalForeignApi
import moe.rinn.adaptiveglass.distribution.interop.AGDistributionEffectFactory
import moe.rinn.adaptiveglass.platform.apple.UIKitGlassProbe
import platform.Foundation.NSLog
import platform.UIKit.UIBlurEffect

@Composable
actual fun DistributionBackdrop(content: @Composable () -> Unit) = content()

@Composable
@OptIn(ExperimentalComposeUiApi::class, ExperimentalForeignApi::class)
actual fun DistributionGlassButton(onClick: () -> Unit, modifier: Modifier, enabled: Boolean) {
    val dark = isSystemInDarkTheme()
    val probe = remember {
        val effect = AGDistributionEffectFactory.makeEffect()
        val material = if (effect is UIBlurEffect) "UIBlurEffect" else "UIGlassEffect"
        NSLog("AdaptiveGlass distribution factory: " + material)
        UIKitGlassProbe(effect, label = "Glass +1", accessibilityId = "distribution.glass")
    }
    UIKitView(
        factory = { probe.view },
        modifier = modifier,
        update = { probe.update(enabled, dark, onClick) },
        onRelease = { probe.releaseCallback() },
        properties = UIKitInteropProperties(
            interactionMode = UIKitInteropInteractionMode.NonCooperative,
            isNativeAccessibilityEnabled = true,
            placedAsOverlay = true,
        ),
    )
}
