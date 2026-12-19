package moe.rinn.adaptiveglass.material3

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi

/**
 * One action in a [GlassToolbar]. Supply localized [contentDescription] that
 * names the action. [onClick] is invoked at most once per activation and only
 * while the toolbar is enabled.
 */
@ExperimentalAdaptiveGlassApi
public class GlassToolbarAction(
    public val icon: GlassIcon,
    public val contentDescription: String,
    public val onClick: () -> Unit,
)

/**
 * A native glass toolbar with one visible [title], an optional leading
 * [navigation] action and trailing [actions]. The caller owns navigation
 * destinations and back-stack changes.
 *
 * The toolbar fills the available width by default and reserves 64 dp of
 * content height plus top and horizontal safe-area insets. A constrained
 * width truncates the title with an ellipsis; the actions stay available.
 * [enabled] controls every action and mutes the title; a disabled toolbar
 * does not dispatch callbacks. Supply localized title and action descriptions.
 *
 * Use [modifier] for external sizing, padding and placement. Drawing,
 * pointer-input modifiers, custom content slots and container fusion are
 * outside this contract. On Android the whole bar uses the upstream toolbar
 * material. On iOS the native material and UIKit controls use the system
 * appearance, so theme and title metrics can differ from Material 3.
 */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassToolbar(
    title: String,
    modifier: Modifier = Modifier,
    navigation: GlassToolbarAction? = null,
    actions: List<GlassToolbarAction> = emptyList(),
    enabled: Boolean = true,
) {
    PlatformGlassToolbar(title, navigation, actions, modifier, enabled)
}

@ExperimentalAdaptiveGlassApi
@Composable
internal expect fun PlatformGlassToolbar(
    title: String,
    navigation: GlassToolbarAction?,
    actions: List<GlassToolbarAction>,
    modifier: Modifier,
    enabled: Boolean,
)
