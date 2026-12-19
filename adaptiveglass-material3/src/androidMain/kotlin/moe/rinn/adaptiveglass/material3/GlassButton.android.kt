package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.wexpa.liquidglass.material3.Button as UpstreamButton
import com.wexpa.liquidglass.material3.GlassMaterialDefaults
import com.wexpa.liquidglass.material3.IconButton as UpstreamIconButton
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi

@ExperimentalAdaptiveGlassApi
@Composable
internal actual fun PlatformGlassButton(
    label: String?,
    icon: GlassIcon?,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier,
    enabled: Boolean,
) {
    if (label == null) {
        UpstreamIconButton(
            onClick = onClick,
            modifier = modifier.semantics { this.contentDescription = contentDescription },
            enabled = enabled,
        ) {
            GlassGlyph(requireNotNull(icon))
        }
    } else {
        val colors = MaterialTheme.colorScheme
        val buttonGlass = if (enabled) {
            GlassMaterialDefaults.regular.tint(colors.primary.copy(alpha = 0.86f))
        } else {
            GlassMaterialDefaults.regular
        }
        UpstreamButton(
            onClick = onClick,
            modifier = modifier,
            enabled = enabled,
            glass = buttonGlass,
            contentColor = colors.onPrimary,
        ) {
            if (icon != null) {
                GlassGlyph(icon)
                Spacer(Modifier.width(8.dp))
            }
            Text(label, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@ExperimentalAdaptiveGlassApi
@Composable
internal fun GlassGlyph(icon: GlassIcon) {
    val color = LocalContentColor.current
    Canvas(Modifier.size(20.dp)) {
        when (icon) {
            GlassIcon.Add -> {
                val inset = 3.dp.toPx()
                val stroke = 2.dp.toPx()
                drawLine(color, Offset(inset, center.y), Offset(size.width - inset, center.y), stroke, StrokeCap.Round)
                drawLine(color, Offset(center.x, inset), Offset(center.x, size.height - inset), stroke, StrokeCap.Round)
            }
            GlassIcon.Drop -> {
                val width = size.width
                val height = size.height
                val drop = Path().apply {
                    moveTo(width * 0.5f, height * 0.06f)
                    cubicTo(width * 0.4f, height * 0.24f, width * 0.15f, height * 0.50f, width * 0.15f, height * 0.64f)
                    cubicTo(width * 0.15f, height * 1.04f, width * 0.85f, height * 1.04f, width * 0.85f, height * 0.64f)
                    cubicTo(width * 0.85f, height * 0.50f, width * 0.60f, height * 0.24f, width * 0.5f, height * 0.06f)
                    close()
                }
                drawPath(drop, color)
            }
            GlassIcon.Back -> {
                val stroke = 2.dp.toPx()
                val tip = Offset(4.dp.toPx(), center.y)
                val tail = Offset(size.width - 4.dp.toPx(), center.y)
                drawLine(color, tail, tip, stroke, StrokeCap.Round)
                drawLine(color, tip, Offset(size.width * 0.48f, size.height * 0.28f), stroke, StrokeCap.Round)
                drawLine(color, tip, Offset(size.width * 0.48f, size.height * 0.72f), stroke, StrokeCap.Round)
            }
        }
    }
}
