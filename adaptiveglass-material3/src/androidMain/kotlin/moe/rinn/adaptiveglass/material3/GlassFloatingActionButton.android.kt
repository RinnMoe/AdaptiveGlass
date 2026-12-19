@file:OptIn(ExperimentalAdaptiveGlassApi::class)

package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import com.wexpa.liquidglass.material3.FloatingActionButton as UpstreamFloatingActionButton
import com.wexpa.liquidglass.material3.GlassMaterialDefaults
import com.wexpa.liquidglass.material3.Surface as UpstreamSurface
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi

@Composable
internal actual fun PlatformGlassFloatingActionButton(
    icon: GlassIcon,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier,
    enabled: Boolean,
) {
    val colors = MaterialTheme.colorScheme
    if (enabled) {
        val glass = GlassMaterialDefaults.regular.tint(colors.primary.copy(alpha = 0.86f))
        UpstreamFloatingActionButton(
            onClick = onClick,
            modifier = modifier.semantics { this.contentDescription = contentDescription },
            shape = CircleShape,
            containerColor = colors.primary,
            contentColor = colors.onPrimary,
            glass = glass,
        ) {
            GlassGlyph(icon)
        }
    } else {
        // Upstream FloatingActionButton is always interactive and has no enabled
        // parameter. Its clickable Surface supports the disabled contract.
        Box(modifier) {
            UpstreamSurface(
                onClick = {},
                modifier = Modifier.matchParentSize().semantics { this.contentDescription = contentDescription },
                enabled = false,
                shape = CircleShape,
                contentColor = colors.onSurface.copy(alpha = 0.38f),
                glass = GlassMaterialDefaults.regular,
            ) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    GlassGlyph(icon)
                }
            }
        }
    }
}
