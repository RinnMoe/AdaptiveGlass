package moe.rinn.adaptiveglass.material3

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.wexpa.liquidglass.material3.Surface

private val panelShape = RoundedCornerShape(GlassSurfaceCornerRadius.dp)

@Composable
internal actual fun PlatformGlassSurface(modifier: Modifier) {
    Surface(modifier = modifier, shape = panelShape) {}
}
