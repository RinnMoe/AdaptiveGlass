@file:OptIn(ExperimentalAdaptiveGlassApi::class)

package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.absoluteOffset
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar as MaterialNavigationBar
import androidx.compose.material3.NavigationBarDefaults
import androidx.compose.material3.NavigationBarItem as MaterialNavigationBarItem
import androidx.compose.material3.ProvideTextStyle
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.disabled
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.wexpa.liquidglass.GlassOverlay
import com.wexpa.liquidglass.GlassTabBar
import com.wexpa.liquidglass.GlassTabBarStyle
import com.wexpa.liquidglass.material3.GlassLayout
import com.wexpa.liquidglass.material3.NavigationBar as UpstreamNavigationBar
import com.wexpa.liquidglass.material3.NavigationBarItem as UpstreamNavigationBarItem
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor
import kotlin.math.roundToInt

/**
 * Layout of a [GlassNavigationBar].
 *
 * [Material] is the default: the full-width bottom bar that delegates to Material 3's layout
 * and keeps the API and behaviour of the original `GlassNavigationBar` entry point.
 * [Floating] is the upstream iOS-style capsule: a rounded, horizontally inset bar with a
 * draggable glass selection lens and a tap, hold, drag and fling interaction.
 */
@ExperimentalAdaptiveGlassApi
public enum class GlassNavigationLayout {
    Material,
    Floating,
}

/**
 * One destination of a [GlassNavigationBar].
 *
 * [icon] is decorative; supply a null-content-description glyph or any composable you need.
 * [label] is the visible single-line text and [contentDescription] is the localized accessible
 * name. Both [selected] and [enabled] are supplied by the consumer on every composition.
 * [onClick] is dispatched once per activation, including activation of the already-selected
 * item; the consumer decides whether a repeated activation does nothing, repeats a command,
 * scrolls its own content to the top or does something else. This component never changes
 * [selected] itself and owns no navigation, route or back-stack state.
 */
@ExperimentalAdaptiveGlassApi
public class GlassNavigationItem(
    public val icon: @Composable () -> Unit,
    public val label: String,
    public val contentDescription: String,
    public val selected: Boolean,
    public val onClick: () -> Unit,
    public val enabled: Boolean = true,
)

/**
 * An experimental Android-only Material 3 glass navigation bar.
 *
 * This four-parameter entry point is the original default and always selects the
 * [GlassNavigationLayout.Material] layout. Use the overload that takes a
 * [GlassNavigationLayout] to select [GlassNavigationLayout.Floating] explicitly without
 * changing this function's JVM/Compose signature.
 *
 * This is a Material 3 bottom navigation bar, not a cross-platform navigation framework or a
 * router. The caller owns destinations, selected state, the back stack, routing and every
 * callback. [GlassNavigationBar] has no back handler and never navigates by itself. Pass each
 * destination's [GlassNavigationItem.selected] and handle its [GlassNavigationItem.onClick].
 * A click on the already-selected item is still delivered to the caller unchanged.
 *
 * On Android API 33+ the bar delegates its material to LiquidGlass 1.0.0's
 * `NavigationBar(layout = GlassLayout.Material)` and its AGSL path; API 24-32 uses the same
 * upstream component's non-sampling visual fallback. No shader or fallback is reimplemented.
 * Place the bar below [GlassControlsBackdrop] (or `GlassBackdrop` / `LiquidGlassTheme`) with
 * visible Compose backdrop content, and pass [GlassHost.AndroidBackdrop]. If [host] does not
 * select a supported Android glass path (`GlassHost.None` or a mismatched host), the same
 * items render in the stock Material 3 navigation bar instead, without glass. With the correct
 * [host] but no enclosing backdrop, upstream logs a warning and paints its frosted stand-in;
 * this component cannot inspect the enclosing theme. As with the other glass controls, a host
 * capability query is not a guarantee that a frame has already painted.
 *
 * Layout and insets follow Material 3: the container reserves 80 dp for its items and applies
 * [windowInsets], which defaults to [NavigationBarDefaults.windowInsets] (horizontal and
 * bottom system bars). The bar fills the available width and draws its glass container behind
 * the bottom inset; the items sit above that inset. Supply the Scaffold content padding to
 * scrollable content so it scrolls under the bar, and do not add another bottom inset padding
 * for the bar. Callers may override [windowInsets] for their own layout or consume insets above
 * this component as usual.
 *
 * Every item receives an equal share of the width. Icons are decorative and each label is a
 * single line with end ellipsis; the supplied [GlassNavigationItem.contentDescription] remains
 * the accessible name. The item role, selected state and disabled state come from Material 3.
 * Disabled items expose disabled semantics and do not invoke [GlassNavigationItem.onClick].
 * There is no automatic overflow, scrolling, wrapping or maximum item count: provide only as
 * many destinations as fit the available width (Material 3 recommends three to five). A very
 * narrow bar or very long labels are constrained to single-line ellipsis and remain outside
 * the overflow contract. Use [modifier] for external sizing and placement only; this component
 * does not support custom content slots, colors, indicator shapes or container fusion.
 *
 * On Android API 33+ and on the non-sampling fallback, first paint may arrive later than the
 * first composition; `platformGlassMaterial()` only reports capability. See the repository's
 * Android navigation documentation for the tested layouts and limitations.
 */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassNavigationBar(
    host: GlassHost,
    items: List<GlassNavigationItem>,
    modifier: Modifier = Modifier,
    windowInsets: WindowInsets = NavigationBarDefaults.windowInsets,
) {
    GlassNavigationBar(
        host = host,
        items = items,
        layout = GlassNavigationLayout.Material,
        modifier = modifier,
        windowInsets = windowInsets,
    )
}

/**
 * Selects the [GlassNavigationLayout] explicitly without changing the original default entry
 * point's JVM/Compose signature.
 *
 * [GlassNavigationLayout.Material] is exactly the [GlassNavigationBar] default above.
 * [GlassNavigationLayout.Floating] delegates to LiquidGlass 1.0.0's `GlassTabBar`, using the
 * same row, insets, 62 dp height and Calm style as its `NavigationBar(layout = GlassLayout.Ios)`
 * adapter: a floating glass capsule
 * with horizontal/bottom safe spacing, a resting selection pill, and the upstream tap, hold,
 * drag and fling lens. The lens is real upstream glass on API 33+ and the same non-sampling
 * fallback on API 24-32; the capsule layout and interactions remain available there. With an
 * unsupported or mismatched [host] the Floating layout renders a non-glass Material capsule
 * with the same geometry and item contract.
 * Under an RTL [LocalLayoutDirection] Floating automatically uses that same non-glass
 * Floating Material capsule and does not compose the pinned upstream `GlassTabBar` (whose
 * lens geometry is LTR-indexed and would mis-map selection ink and drags). The fallback keeps
 * the floating capsule geometry, MaterialTheme colors, insets and per-item Tab semantics,
 * with lens dragging disabled. This is RTL degradation support, not upstream glass RTL
 * support. The Material layout is unchanged in both directions, and LTR Floating continues
 * to use the real upstream glass path.
 *
 * Floating has the same consumer-owned state contract as Material: per-item [selected],
 * [enabled] and [onClick] are supplied by the caller, one enabled activation is delivered
 * once, an already-selected item is still delivered, and this component never changes state,
 * handles back or navigates. Floating uses the upstream lens for selection when every item is
 * enabled. Upstream's `GlassTabBar` has no per-item `enabled` for its selectable or drag
 * target; this wrapper disables the motion/drag path while any item is disabled
 * (`motionEnabled = false`) and disables the visual and semantic item state, rather than
 * letting a disabled destination become a drag preview target. Re-enabling every item
 * restores the upstream lens. Floating is presentational: it expects exactly one selected
 * item (none falls back to upstream index 0; multiple use the first). It has the same
 * single-line label, no-overflow and caller-fits width contract as Material.
 * Because the real upstream tab bar is composed in LiquidGlassTheme's portal above the call
 * site, a same-bounds public `GlassOverlay` layer supplies the Floating accessibility nodes
 * (role, selected, enabled, focus and OnClick). That layer has no pointer input, so touch and
 * lens gestures stay with the upstream `GlassTabBar`; it is withheld when there is no theme
 * (the upstream missing-backdrop fallback remains in place with a warning).
 * [windowInsets] is applied by the upstream outer row before its 20 dp horizontal / 8 dp
 * vertical capsule spacing, so the capsule clears the system bars and keeps the same safe
 * margins. See the repository documentation for the measured geometry and limitations.
 */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassNavigationBar(
    host: GlassHost,
    items: List<GlassNavigationItem>,
    layout: GlassNavigationLayout,
    modifier: Modifier = Modifier,
    windowInsets: WindowInsets = NavigationBarDefaults.windowInsets,
) {
    when (layout) {
        GlassNavigationLayout.Material -> MaterialGlassNavigationBar(host, items, modifier, windowInsets)
        GlassNavigationLayout.Floating -> FloatingGlassNavigationBar(host, items, modifier, windowInsets)
    }
}

@Composable
private fun MaterialGlassNavigationBar(
    host: GlassHost,
    items: List<GlassNavigationItem>,
    modifier: Modifier,
    windowInsets: WindowInsets,
) {
    val material = glassMaterialFor(host)
    val contentColor = MaterialTheme.colorScheme.onSurface
    val content: @Composable RowScope.() -> Unit = {
        items.forEach { item ->
            if (material == GlassMaterial.Unavailable) {
                MaterialNavigationBarItem(
                    selected = item.selected,
                    onClick = item.onClick,
                    icon = item.icon,
                    modifier = Modifier,
                    enabled = item.enabled,
                    label = { NavigationLabel(item.label, item.contentDescription, item.enabled) },
                )
            } else {
                UpstreamNavigationBarItem(
                    selected = item.selected,
                    onClick = item.onClick,
                    icon = item.icon,
                    modifier = Modifier,
                    enabled = item.enabled,
                    label = { NavigationLabel(item.label, item.contentDescription, item.enabled) },
                )
            }
        }
    }
    if (material == GlassMaterial.Unavailable) {
        // A mismatched host still gets the same destinations and Material 3 behaviour rather
        // than an invisible navigation bar.
        MaterialNavigationBar(
            modifier = modifier,
            containerColor = MaterialTheme.colorScheme.surface,
            contentColor = contentColor,
            tonalElevation = 0.dp,
            windowInsets = windowInsets,
            content = content,
        )
    } else {
        UpstreamNavigationBar(
            modifier = modifier,
            containerColor = Color.Transparent,
            contentColor = contentColor,
            tonalElevation = 0.dp,
            windowInsets = windowInsets,
            layout = GlassLayout.Material,
            content = content,
        )
    }
}

@Composable
private fun FloatingGlassNavigationBar(
    host: GlassHost,
    items: List<GlassNavigationItem>,
    modifier: Modifier,
    windowInsets: WindowInsets,
) {
    if (LocalLayoutDirection.current == LayoutDirection.Rtl ||
        glassMaterialFor(host) == GlassMaterial.Unavailable
    ) {
        FloatingMaterialFallback(items, modifier, windowInsets)
        return
    }
    if (items.isEmpty()) return
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    val selectedIndex = items.indexOfFirst { it.selected }.coerceAtLeast(0)
    val allEnabled = items.all { it.enabled }
    val itemBounds = remember(items.size) { mutableStateMapOf<Int, Rect>() }
    Row(
        modifier = modifier
            .fillMaxWidth()
            .windowInsetsPadding(windowInsets)
            .padding(horizontal = 20.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.weight(1f).height(62.dp)) {
            GlassTabBar(
                itemCount = items.size,
                selectedIndex = selectedIndex,
                // GlassTabBar has no per-item enabled target. Gate the callback at this adapter
                // and disable the motion/drag path while any item is disabled below.
                onSelected = { index ->
                    items.getOrNull(index)?.let { item -> if (item.enabled) item.onClick() }
                },
                modifier = Modifier.fillMaxSize(),
                style = GlassTabBarStyle.Calm(dark).copy(height = 62.dp),
                motionEnabled = allEnabled,
            ) { index, isSelected ->
                items.getOrNull(index)?.let { item -> FloatingItemContent(item, isSelected) }
            }
            FloatingItemGeometry(
                items = items,
                modifier = Modifier.matchParentSize().padding(horizontal = 6.dp),
            ) { index, rect -> itemBounds[index] = rect }
        }
    }
    if (itemBounds.size == items.size) {
        FloatingItemSemantics(items, itemBounds)
    }
}

@Composable
private fun FloatingItemGeometry(
    items: List<GlassNavigationItem>,
    modifier: Modifier,
    onBounds: (Int, Rect) -> Unit,
) {
    Row(modifier = modifier) {
        items.forEachIndexed { index, _ ->
            Box(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight()
                    .onGloballyPositioned { onBounds(index, it.boundsInRoot()) },
            )
        }
    }
}

@Composable
private fun FloatingItemSemantics(
    items: List<GlassNavigationItem>,
    bounds: Map<Int, Rect>,
) {
    // Upstream GlassTabBar's internal selectable does not receive per-item enabled. Compose's
    // accessibility tree also drops semantics from the call-site subtree because GlassTabBar
    // draws its real, portal-composed content above it. This public GlassOverlay layer is
    // composed above that portal content and mirrors the item slots with correct Tab semantics.
    // It has no pointerInput: touch, drag and the upstream lens remain owned by GlassTabBar.
    Box(Modifier.size(0.dp)) {
        GlassOverlay {
            var overlayBounds by remember { mutableStateOf(Rect.Zero) }
            val density = LocalDensity.current
            // absoluteOffset is physical, but Box's default TopStart content alignment is
            // direction-aware; without Ltr here RTL aligns every overlay child to the right
            // edge and adds the physical left offset on top of it. This provider affects only
            // the transparent semantic boxes, not the real GlassTabBar/touch tree.
            CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .onGloballyPositioned { overlayBounds = it.boundsInRoot() },
                ) {
                    items.forEachIndexed { index, item ->
                        val rect = bounds[index] ?: return@forEachIndexed
                        // Without a theme GlassOverlay composes in place inside the zero-size guard
                        // above. Its root then does not cover the real item rects: skip the overlay
                        // semantics rather than adding mispositioned duplicate accessibility nodes.
                        if (rect.left < overlayBounds.left || rect.top < overlayBounds.top ||
                            rect.right > overlayBounds.right || rect.bottom > overlayBounds.bottom
                        ) {
                            return@forEachIndexed
                        }
                        val left = (rect.left - overlayBounds.left).roundToInt()
                        val top = (rect.top - overlayBounds.top).roundToInt()
                        val width = with(density) { rect.width.toDp() }
                        val height = with(density) { rect.height.toDp() }
                        Box(
                            modifier = Modifier
                                // rect bounds are physical root pixels. The direction-aware
                                // offset() would mirror these again in RTL and put the semantic
                                // node on a different tab; absoluteOffset stays physical.
                                .absoluteOffset { IntOffset(left, top) }
                                .size(width, height)
                                .focusable(enabled = item.enabled)
                                .semantics {
                                    role = Role.Tab
                                    selected = item.selected
                                    contentDescription = item.contentDescription
                                    if (item.enabled) {
                                        onClick(label = item.label) {
                                            item.onClick()
                                            true
                                        }
                                    } else {
                                        disabled()
                                    }
                                },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun FloatingMaterialFallback(
    items: List<GlassNavigationItem>,
    modifier: Modifier,
    windowInsets: WindowInsets,
) {
    if (items.isEmpty()) return
    val colors = MaterialTheme.colorScheme
    val capsule = RoundedCornerShape(percent = 50)
    Row(
        modifier = modifier
            .fillMaxWidth()
            .windowInsetsPadding(windowInsets)
            .padding(horizontal = 20.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Row(
            modifier = Modifier
                .weight(1f)
                .height(62.dp)
                .clip(capsule)
                .background(colors.surface)
                .selectableGroup()
                .padding(horizontal = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            items.forEach { item ->
                val iconColor = when {
                    !item.enabled -> colors.onSurface.copy(alpha = 0.38f)
                    item.selected -> colors.onSecondaryContainer
                    else -> colors.onSurface
                }
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxHeight()
                        .background(
                            if (item.selected) colors.secondaryContainer else Color.Transparent,
                            capsule,
                        )
                        .selectable(
                            selected = item.selected,
                            enabled = item.enabled,
                            role = Role.Tab,
                            onClick = item.onClick,
                        ),
                    contentAlignment = Alignment.Center,
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center,
                    ) {
                        CompositionLocalProvider(LocalContentColor provides iconColor) {
                            Box(Modifier.size(24.dp), contentAlignment = Alignment.Center) {
                                item.icon()
                            }
                        }
                        Spacer(Modifier.height(2.dp))
                        CompositionLocalProvider(LocalContentColor provides iconColor) {
                            ProvideTextStyle(MaterialTheme.typography.labelSmall) {
                                NavigationLabel(item.label, item.contentDescription, item.enabled)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun FloatingItemContent(item: GlassNavigationItem, selected: Boolean) {
    val colors = MaterialTheme.colorScheme
    val contentColor = when {
        !item.enabled -> colors.onSurface.copy(alpha = 0.38f)
        selected -> colors.primary
        else -> colors.onSurface
    }
    Column(
        modifier = Modifier.semantics { if (!item.enabled) disabled() },
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        CompositionLocalProvider(LocalContentColor provides contentColor) {
            Box(Modifier.size(24.dp), contentAlignment = Alignment.Center) { item.icon() }
        }
        Spacer(Modifier.height(2.dp))
        CompositionLocalProvider(LocalContentColor provides contentColor) {
            ProvideTextStyle(MaterialTheme.typography.labelSmall) {
                NavigationLabel(item.label, item.contentDescription, item.enabled)
            }
        }
    }
}

@Composable
private fun NavigationLabel(text: String, accessibleName: String, enabled: Boolean) {
    // The visible label carries the localized accessible name; the enclosing Material 3
    // selectable item owns the role, selected and disabled semantics.
    Text(
        text = text,
        modifier = Modifier.semantics {
            contentDescription = accessibleName
            if (!enabled) disabled()
        },
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
        textAlign = TextAlign.Center,
    )
}
