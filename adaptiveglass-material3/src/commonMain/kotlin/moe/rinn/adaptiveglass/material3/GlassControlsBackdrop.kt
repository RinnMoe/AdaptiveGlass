package moe.rinn.adaptiveglass.material3

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassBackdrop

/** Hosts the drawable backdrop and glass controls together. Uses UIKit appearance on iOS. */
@ExperimentalAdaptiveGlassApi
@Composable
public fun GlassControlsBackdrop(background: Color, dark: Boolean, content: @Composable () -> Unit): Unit =
    GlassBackdrop(background, dark, content)
