@file:OptIn(ExperimentalAdaptiveGlassApi::class)

package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar as MaterialNavigationBar
import androidx.compose.material3.NavigationBarDefaults
import androidx.compose.material3.NavigationBarItem as MaterialNavigationBarItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.wexpa.liquidglass.material3.GlassLayout
import com.wexpa.liquidglass.material3.NavigationBar as UpstreamNavigationBar
import com.wexpa.liquidglass.material3.NavigationBarItem as UpstreamNavigationBarItem
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor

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
                    label = { NavigationLabel(item.label, item.contentDescription) },
                )
            } else {
                UpstreamNavigationBarItem(
                    selected = item.selected,
                    onClick = item.onClick,
                    icon = item.icon,
                    modifier = Modifier,
                    enabled = item.enabled,
                    label = { NavigationLabel(item.label, item.contentDescription) },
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
private fun NavigationLabel(text: String, accessibleName: String) {
    // The visible label carries the localized accessible name; the enclosing Material 3
    // selectable item owns the role, selected and disabled semantics.
    Text(
        text = text,
        modifier = Modifier.semantics { contentDescription = accessibleName },
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
        textAlign = TextAlign.Center,
    )
}
