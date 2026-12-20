package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.sizeIn
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi

/**
 * A circular floating action button with one semantic [icon]. Supply a
 * localized [contentDescription] that names the action; it is the button's
 * accessible label. [onClick] is invoked at most once per activation.
 *
 * The button reserves at least 56 dp in both dimensions. [enabled] controls
 * both appearance and interaction: a disabled button exposes disabled
 * semantics and never dispatches [onClick]. Use [modifier] for external size,
 * padding and placement; drawing, pointer-input modifiers and custom content
 * are outside this contract. Place the button over visible Compose backdrop
 * content inside the existing host: [GlassControlsBackdrop] on Android and
 * a Compose host in the UIKit window on iOS.
 */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassFloatingActionButton(
    icon: GlassIcon,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    PlatformGlassFloatingActionButton(
        icon = icon,
        contentDescription = contentDescription,
        onClick = onClick,
        modifier = modifier.sizeIn(minWidth = 56.dp, minHeight = 56.dp),
        enabled = enabled,
    )
}

@ExperimentalAdaptiveGlassApi
@Composable
internal expect fun PlatformGlassFloatingActionButton(
    icon: GlassIcon,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier,
    enabled: Boolean,
)
