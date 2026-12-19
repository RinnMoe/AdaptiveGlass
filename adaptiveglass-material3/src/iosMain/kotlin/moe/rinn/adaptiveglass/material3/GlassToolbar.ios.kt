@file:OptIn(ExperimentalForeignApi::class, ExperimentalAdaptiveGlassApi::class)

package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.UIKitInteropInteractionMode
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitView
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.ObjCAction
import kotlinx.cinterop.useContents
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView
import platform.CoreGraphics.CGRectMake
import platform.Foundation.NSSelectorFromString
import platform.UIKit.UIButton
import platform.UIKit.UIButtonConfiguration
import platform.UIKit.UIButtonTypeSystem
import platform.UIKit.UIColor
import platform.UIKit.UIControlEventTouchUpInside
import platform.UIKit.UIFont
import platform.UIKit.UIFontTextStyleHeadline
import platform.UIKit.UILabel
import platform.UIKit.UIVisualEffectView
import platform.UIKit.setAccessibilityLabel
import platform.darwin.NSObject

private const val TOOLBAR_CONTENT_HEIGHT = 64.0
private const val TOOLBAR_BUTTON_SIZE = 48.0
private const val TOOLBAR_BUTTON_PADDING = 4.0
private const val TOOLBAR_BUTTON_TOP = 8.0
private const val TOOLBAR_TITLE_GAP = 8.0
private const val SELECTOR_ACTIVATE = "activate"

@OptIn(ExperimentalComposeUiApi::class)
@Composable
internal actual fun PlatformGlassToolbar(
    title: String,
    navigation: GlassToolbarAction?,
    actions: List<GlassToolbarAction>,
    modifier: Modifier,
    enabled: Boolean,
) {
    val host = remember { ToolbarHost() }
    val density = LocalDensity.current.density
    var size by remember { mutableStateOf(IntSize.Zero) }
    Box(modifier.fillMaxWidth()) {
        Box(
            Modifier
                .fillMaxWidth()
                .onSizeChanged { size = it }
                .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal))
                .height(64.dp),
        )
        UIKitView(
            factory = { host.create() },
            modifier = Modifier.matchParentSize(),
            update = {
                host.update(title, navigation, actions, enabled, size, density)
            },
            onRelease = { host.release() },
            properties = UIKitInteropProperties(
                interactionMode = UIKitInteropInteractionMode.NonCooperative,
                isNativeAccessibilityEnabled = true,
                placedAsOverlay = true,
            ),
        )
    }
}

@OptIn(ExperimentalForeignApi::class)
private class ToolbarActionTarget : NSObject() {
    var callback: (() -> Unit)? = null

    @ObjCAction
    fun activate() {
        callback?.invoke()
    }
}

@OptIn(ExperimentalForeignApi::class)
private class ToolbarButtonSlot {
    val target = ToolbarActionTarget()
    val button = UIButton.buttonWithType(UIButtonTypeSystem)

    init {
        button.addTarget(target, NSSelectorFromString(SELECTOR_ACTIVATE), UIControlEventTouchUpInside)
    }

    fun release() {
        target.callback = null
        button.removeTarget(target, NSSelectorFromString(SELECTOR_ACTIVATE), UIControlEventTouchUpInside)
        button.removeFromSuperview()
    }
}

private class ToolbarHost {
    private val titleLabel = UILabel()
    private var effect: UIVisualEffectView? = null
    private var navigationSlot: ToolbarButtonSlot? = null
    private val actionSlots = mutableListOf<ToolbarButtonSlot>()

    fun create(): UIVisualEffectView {
        val view = createUIKitGlassEffectView()
        view.layer.cornerRadius = 0.0
        view.clipsToBounds = true
        effect = view
        titleLabel.backgroundColor = UIColor.clearColor
        titleLabel.numberOfLines = 1
        titleLabel.adjustsFontForContentSizeCategory = true
        titleLabel.font = UIFont.preferredFontForTextStyle(UIFontTextStyleHeadline)
        view.contentView.addSubview(titleLabel)
        navigationSlot = ToolbarButtonSlot().also { view.contentView.addSubview(it.button) }
        actionSlots.clear()
        return view
    }

    fun update(
        title: String,
        navigation: GlassToolbarAction?,
        actions: List<GlassToolbarAction>,
        enabled: Boolean,
        sizePx: IntSize,
        density: Float,
    ) {
        val view = effect ?: return
        titleLabel.text = title
        titleLabel.setAccessibilityLabel(title)
        titleLabel.textColor = if (enabled) UIColor.labelColor else UIColor.secondaryLabelColor
        val navigationButton = navigationSlot ?: return
        configure(navigationButton, navigation, enabled)
        while (actionSlots.size < actions.size) {
            val slot = ToolbarButtonSlot()
            actionSlots += slot
            view.contentView.addSubview(slot.button)
        }
        while (actionSlots.size > actions.size) {
            actionSlots.removeAt(actionSlots.lastIndex).release()
        }
        actions.forEachIndexed { index, action -> configure(actionSlots[index], action, enabled) }
        layout(view, navigationButton, sizePx, density)
    }

    private fun configure(slot: ToolbarButtonSlot, action: GlassToolbarAction?, enabled: Boolean) {
        if (action == null) {
            slot.button.hidden = true
            slot.target.callback = null
            return
        }
        slot.button.hidden = false
        slot.button.enabled = enabled
        val configuration = UIButtonConfiguration.plainButtonConfiguration()
        configuration.image = action.icon.uiImage()
        slot.button.configuration = configuration
        slot.button.setAccessibilityLabel(action.contentDescription)
        slot.target.callback = if (enabled) action.onClick else null
    }

    private fun layout(view: UIVisualEffectView, navigationButton: ToolbarButtonSlot, sizePx: IntSize, density: Float) {
        if (sizePx.width <= 0 || sizePx.height <= 0 || density <= 0f) return
        val width = sizePx.width / density.toDouble()
        val height = sizePx.height / density.toDouble()
        val top = (height - TOOLBAR_CONTENT_HEIGHT).coerceAtLeast(0.0)
        val (left, right) = view.safeAreaInsets.useContents { left to right }
        val buttonY = top + TOOLBAR_BUTTON_TOP
        val hasNavigation = !navigationButton.button.hidden
        if (hasNavigation) {
            navigationButton.button.setFrame(
                CGRectMake(left + TOOLBAR_BUTTON_PADDING, buttonY, TOOLBAR_BUTTON_SIZE, TOOLBAR_BUTTON_SIZE),
            )
        }
        val titleStart = left + if (hasNavigation) 56.0 else 16.0
        val actionsStart = width - right - TOOLBAR_BUTTON_PADDING - actionSlots.size * TOOLBAR_BUTTON_SIZE
        actionSlots.forEachIndexed { index, slot ->
            slot.button.setFrame(
                CGRectMake(actionsStart + index * TOOLBAR_BUTTON_SIZE, buttonY, TOOLBAR_BUTTON_SIZE, TOOLBAR_BUTTON_SIZE),
            )
        }
        val titleLimit = if (actionSlots.isEmpty()) width - right - 16.0 else actionsStart - TOOLBAR_TITLE_GAP
        val titleWidth = (titleLimit - titleStart).coerceAtLeast(0.0)
        titleLabel.setFrame(CGRectMake(titleStart, top, titleWidth, TOOLBAR_CONTENT_HEIGHT))
    }

    fun release() {
        navigationSlot?.release()
        navigationSlot = null
        actionSlots.forEach { it.release() }
        actionSlots.clear()
        titleLabel.removeFromSuperview()
        effect = null
    }
}
