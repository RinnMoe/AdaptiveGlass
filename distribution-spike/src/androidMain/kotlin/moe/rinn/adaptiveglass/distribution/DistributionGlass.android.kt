package moe.rinn.adaptiveglass.distribution

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import android.os.Build
import com.wexpa.liquidglass.material3.GlassMaterialDefaults
import com.wexpa.liquidglass.LiquidGlassTheme
import com.wexpa.liquidglass.material3.Button as UpstreamButton

@Composable
actual fun DistributionBackdrop(content: @Composable () -> Unit) {
    LiquidGlassTheme(dark = isSystemInDarkTheme(), background = MaterialTheme.colorScheme.surface) {
        content()
    }
}

@Composable
actual fun DistributionGlassButton(onClick: () -> Unit, modifier: Modifier, enabled: Boolean) {
    val colors = MaterialTheme.colorScheme
    val ink = if (isSystemInDarkTheme() || Build.VERSION.SDK_INT < 33) colors.onPrimary else colors.onSurface
    UpstreamButton(
        onClick = onClick,
        modifier = modifier,
        enabled = enabled,
        shape = RoundedCornerShape(16.dp),
        glass = GlassMaterialDefaults.prominent(),
        contentColor = ink,
    ) {
        Text("Glass +1")
    }
}
