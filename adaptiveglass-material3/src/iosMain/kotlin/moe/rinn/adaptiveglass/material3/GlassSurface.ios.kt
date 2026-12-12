package moe.rinn.adaptiveglass.material3

import androidx.compose.runtime.Composable
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitView
import kotlinx.cinterop.ExperimentalForeignApi
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView

@OptIn(ExperimentalComposeUiApi::class, ExperimentalForeignApi::class, ExperimentalAdaptiveGlassApi::class)
@Composable
internal actual fun PlatformGlassSurface(modifier: Modifier) {
    UIKitView(
        factory = {
            createUIKitGlassEffectView().apply {
                layer.cornerRadius = GlassSurfaceCornerRadius.toDouble()
                clipsToBounds = true
                userInteractionEnabled = false
                accessibilityElementsHidden = true
            }
        },
        modifier = modifier,
        properties = UIKitInteropProperties(
            interactionMode = null,
            isNativeAccessibilityEnabled = false,
            placedAsOverlay = true,
        ),
    )
}
