package moe.rinn.adaptiveglass.consumer

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassBackdrop
import moe.rinn.adaptiveglass.material3.GlassIcon
import moe.rinn.adaptiveglass.platformGlassMaterial

private val stripes = listOf(Color(0xFFFF315B), Color(0xFF00E9BA), Color(0xFF254CFF), Color(0xFFFFCB30))

@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
fun ConsumerPage() {
    var count by remember { mutableIntStateOf(0) }
    var phase by remember { mutableIntStateOf(0) }
    var enabled by remember { mutableStateOf(true) }
    var showProbe by remember { mutableStateOf(true) }
    val dark = isSystemInDarkTheme()
    MaterialTheme(colorScheme = if (dark) darkColorScheme() else lightColorScheme()) {
        Surface(Modifier.fillMaxSize()) {
            Column(
                Modifier.safeDrawingPadding().padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text("External consumer", style = MaterialTheme.typography.headlineSmall)
                Text("Taps: $count")
                Text("Glass path: ${platformGlassMaterial()}")
                Button(onClick = { phase = 1 - phase }) { Text("Shift stripes") }
                Button(onClick = { enabled = !enabled }) { Text(if (enabled) "Disable" else "Enable") }
                Button(onClick = { showProbe = !showProbe }) {
                    Text(if (showProbe) "Hide probe" else "Show probe")
                }
                GlassBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
                    Box(Modifier.fillMaxWidth().height(208.dp), contentAlignment = Alignment.Center) {
                        Canvas(Modifier.matchParentSize()) {
                            val stripe = 48.dp.toPx()
                            for (i in 0..(size.width / stripe).toInt()) {
                                val location = Offset(i * stripe, 0f)
                                drawRect(stripes[(i + phase) % stripes.size], location, Size(stripe, size.height))
                                drawRect(Color.White, location, Size(3.dp.toPx(), size.height))
                            }
                        }
                        if (showProbe) {
                            GlassProbe(
                                icon = GlassIcon.Drop,
                                onClick = { count++ },
                                modifier = Modifier.size(166.dp, 48.dp),
                                enabled = enabled,
                            )
                        }
                    }
                }
            }
        }
    }
}
