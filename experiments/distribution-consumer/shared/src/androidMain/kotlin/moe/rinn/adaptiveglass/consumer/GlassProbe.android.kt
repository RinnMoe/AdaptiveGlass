package moe.rinn.adaptiveglass.consumer

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.size
import androidx.compose.material3.LocalContentColor
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.material3.GlassIcon
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor
import com.wexpa.liquidglass.material3.GlassMaterialDefaults
import com.wexpa.liquidglass.material3.Button as UpstreamButton

@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
internal actual fun GlassProbe(icon: GlassIcon, onClick: () -> Unit, modifier: Modifier, enabled: Boolean) {
    val colors = MaterialTheme.colorScheme
    val ink = if (isSystemInDarkTheme() || glassMaterialFor(GlassHost.AndroidBackdrop) == GlassMaterial.AndroidVisualFallback) colors.onPrimary else colors.onSurface
    UpstreamButton(
        onClick = onClick,
        modifier = modifier,
        enabled = enabled,
        shape = RoundedCornerShape(16.dp),
        glass = GlassMaterialDefaults.prominent(),
        contentColor = ink,
    ) {
        val color = LocalContentColor.current
        Canvas(Modifier.size(14.dp)) {
            when (icon) {
                GlassIcon.Add -> {
                    drawLine(color, Offset(0f, center.y), Offset(size.width, center.y), 2.dp.toPx())
                    drawLine(color, Offset(center.x, 0f), Offset(center.x, size.height), 2.dp.toPx())
                }
                GlassIcon.Drop -> drawPath(
                    Path().apply {
                        moveTo(center.x, 0f)
                        cubicTo(0f, center.y, 0f, size.height, center.x, size.height)
                        cubicTo(size.width, size.height, size.width, center.y, center.x, 0f)
                        close()
                    },
                    color,
                )
            }
        }
        Text("Glass +1")
    }
}
