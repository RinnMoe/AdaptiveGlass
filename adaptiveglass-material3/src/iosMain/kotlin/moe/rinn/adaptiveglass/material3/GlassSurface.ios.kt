package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitView
import kotlinx.cinterop.ExperimentalForeignApi
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView

@OptIn(ExperimentalComposeUiApi::class, ExperimentalForeignApi::class, ExperimentalAdaptiveGlassApi::class)
@Composable
internal actual fun PlatformGlassSurface(modifier: Modifier) {
    val container = LocalGlassContainer.current
    if (container != null) {
        val token = remember { Any() }
        val density = LocalDensity.current.density
        DisposableEffect(container, token) {
            onDispose { container.removeMember(token) }
        }
        Box(
            modifier.onGloballyPositioned { coordinates ->
                container.updateMember(token, coordinates, density)
            },
        )
        return
    }
    UIKitView(
        factory = {
            createUIKitGlassEffectView().apply {
                layer.cornerRadius = GlassSurfaceCornerRadius.toDouble()
                clipsToBounds = true
                userInteractionEnabled = false
            }
        },
        modifier = modifier,
        onRelease = { it.effect = null },
        properties = UIKitInteropProperties(
            interactionMode = null,
            isNativeAccessibilityEnabled = false,
            placedAsOverlay = true,
        ),
    )
}
