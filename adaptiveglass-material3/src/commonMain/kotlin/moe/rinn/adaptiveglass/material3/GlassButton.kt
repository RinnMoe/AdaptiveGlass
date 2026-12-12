package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.sizeIn
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi

/**
 * A text button with optional decorative semantic [icon]. [label] also names the
 * button for accessibility. Give long or localized labels additional width.
 *
 * [modifier] supports external layout constraints and placement. Allow at least
 * 48 dp of width and height for the touch target.
 */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    icon: GlassIcon? = null,
) {
    PlatformGlassButton(label, icon, label, onClick, modifier.sizeIn(minWidth = 160.dp, minHeight = 48.dp), enabled)
}

/** An icon-only button. Supply a localized [contentDescription] that names its action. */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassIconButton(
    icon: GlassIcon,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    PlatformGlassButton(
        null, icon, contentDescription, onClick, modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp), enabled,
    )
}

@ExperimentalAdaptiveGlassApi
@Composable
internal expect fun PlatformGlassButton(
    label: String?,
    icon: GlassIcon?,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier,
    enabled: Boolean,
)
