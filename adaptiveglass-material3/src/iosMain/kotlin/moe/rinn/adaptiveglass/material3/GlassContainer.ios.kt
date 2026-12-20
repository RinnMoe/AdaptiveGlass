package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitView
import kotlinx.cinterop.ExperimentalForeignApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.uikit.createUIKitGlassContainerView
import moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView
import platform.CoreGraphics.CGRectMake
import platform.UIKit.UIVisualEffectView

internal val LocalGlassContainer = staticCompositionLocalOf<IosGlassContainerState?> { null }

internal data class GlassContainerMemberGeometry(
    val bounds: Rect,
    val density: Float,
)

@OptIn(ExperimentalComposeUiApi::class, ExperimentalForeignApi::class, ExperimentalAdaptiveGlassApi::class)
@Composable
internal actual fun PlatformGlassContainer(
    host: GlassHost,
    modifier: Modifier,
    spacing: Dp,
    content: @Composable () -> Unit,
) {
    if (glassMaterialFor(host) != GlassMaterial.AppleLiquidGlass) {
        Box(modifier) { content() }
        return
    }

    val state = remember { IosGlassContainerState() }
    val controller = remember(spacing) { IosGlassContainerController() }
    val members = state.members.toMap()

    Box(modifier.onGloballyPositioned(state::updateContainer)) {
        CompositionLocalProvider(LocalGlassContainer provides state) {
            content()
        }
        key(spacing) {
            UIKitView(
                factory = { controller.makeRoot(spacing) },
                modifier = Modifier.matchParentSize(),
                update = { controller.sync(members) },
                onRelease = { controller.release(it) },
                properties = UIKitInteropProperties(
                    interactionMode = null,
                    isNativeAccessibilityEnabled = false,
                    placedAsOverlay = true,
                ),
            )
        }
    }
}

internal class IosGlassContainerState {
    private var containerCoordinates: LayoutCoordinates? = null
    private val lastCoordinates = mutableMapOf<Any, Pair<LayoutCoordinates, Float>>()
    internal val members = mutableStateMapOf<Any, GlassContainerMemberGeometry>()

    fun updateContainer(coordinates: LayoutCoordinates) {
        containerCoordinates = coordinates
        lastCoordinates.keys.toList().forEach(::updateMemberBounds)
    }

    fun updateMember(token: Any, coordinates: LayoutCoordinates, density: Float) {
        lastCoordinates[token] = coordinates to density
        updateMemberBounds(token)
    }

    fun removeMember(token: Any) {
        lastCoordinates.remove(token)
        members.remove(token)
    }

    private fun updateMemberBounds(token: Any) {
        val container = containerCoordinates ?: return
        val (coordinates, density) = lastCoordinates[token] ?: return
        if (!container.isAttached || !coordinates.isAttached) return
        val topLeft = container.localPositionOf(coordinates, Offset.Zero)
        val size = coordinates.size
        val geometry = GlassContainerMemberGeometry(
            bounds = Rect(topLeft.x, topLeft.y, topLeft.x + size.width, topLeft.y + size.height),
            density = density,
        )
        if (members[token] != geometry) {
            members[token] = geometry
        }
    }
}

@OptIn(ExperimentalForeignApi::class)
internal class IosGlassContainerController {
    private var root: UIVisualEffectView? = null
    private val children = mutableMapOf<Any, UIVisualEffectView>()

    fun makeRoot(spacing: Dp): UIVisualEffectView {
        val created = requireNotNull(createUIKitGlassContainerView(spacing)) {
            "UIGlassContainerEffect is unavailable on this iOS version"
        }
        created.userInteractionEnabled = false
        created.clipsToBounds = true
        root = created
        children.clear()
        return created
    }

    fun sync(members: Map<Any, GlassContainerMemberGeometry>) {
        val container = root ?: return
        children.keys.filter { it !in members }.forEach { token ->
            detach(children.remove(token))
        }
        for ((token, geometry) in members) {
            val child = children.getOrPut(token) {
                createUIKitGlassEffectView().also { view ->
                    view.userInteractionEnabled = false
                    view.clipsToBounds = true
                    view.layer.cornerRadius = GlassSurfaceCornerRadius.toDouble()
                }
            }
            if (child.superview == null) {
                container.contentView.addSubview(child)
            }
            val density = geometry.density.takeIf { it > 0f } ?: 1f
            val bounds = geometry.bounds
            child.setFrame(
                CGRectMake(
                    (bounds.left / density).toDouble(),
                    (bounds.top / density).toDouble(),
                    (bounds.width / density).toDouble().coerceAtLeast(0.0),
                    (bounds.height / density).toDouble().coerceAtLeast(0.0),
                ),
            )
        }
    }

    fun release(view: UIVisualEffectView) {
        children.values.forEach(::detach)
        children.clear()
        if (root === view) {
            root = null
        }
        view.effect = null
    }

    private fun detach(view: UIVisualEffectView?) {
        if (view == null) return
        view.effect = null
        view.removeFromSuperview()
    }
}
