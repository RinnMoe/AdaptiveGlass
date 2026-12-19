@file:OptIn(ExperimentalAdaptiveGlassApi::class, ExperimentalMaterial3Api::class)

package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import com.wexpa.liquidglass.material3.GlassLayout
import com.wexpa.liquidglass.material3.TopAppBar
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi

@Composable
internal actual fun PlatformGlassToolbar(
    title: String,
    navigation: GlassToolbarAction?,
    actions: List<GlassToolbarAction>,
    modifier: Modifier,
    enabled: Boolean,
) {
    val scheme = MaterialTheme.colorScheme
    val content = scheme.onSurface.copy(alpha = if (enabled) 1f else 0.38f)
    val colors = TopAppBarDefaults.topAppBarColors(
        containerColor = Color.Transparent,
        scrolledContainerColor = Color.Transparent,
        navigationIconContentColor = content,
        titleContentColor = content,
        actionIconContentColor = content,
    )
    TopAppBar(
        title = {
            Text(
                text = title,
                modifier = Modifier.semantics { heading() },
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        },
        modifier = modifier.fillMaxWidth(),
        navigationIcon = navigation?.let { item ->
            {
                ToolbarAction(item, enabled)
            }
        },
        actions = actions.takeIf { it.isNotEmpty() }?.let { items ->
            {
                items.forEach { item ->
                    ToolbarAction(item, enabled)
                }
            }
        },
        colors = colors,
        layout = GlassLayout.Material,
    )
}

@Composable
private fun ToolbarAction(action: GlassToolbarAction, enabled: Boolean) {
    IconButton(
        onClick = { if (enabled) action.onClick() },
        modifier = Modifier.semantics { contentDescription = action.contentDescription },
        enabled = enabled,
    ) {
        GlassGlyph(action.icon)
    }
}
