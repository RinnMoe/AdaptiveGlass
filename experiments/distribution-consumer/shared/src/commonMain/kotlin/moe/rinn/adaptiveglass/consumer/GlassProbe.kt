package moe.rinn.adaptiveglass.consumer

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.material3.GlassIcon

/** Fixed test fixture for the published platform paths. */
@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
internal expect fun GlassProbe(icon: GlassIcon, onClick: () -> Unit, modifier: Modifier, enabled: Boolean)
