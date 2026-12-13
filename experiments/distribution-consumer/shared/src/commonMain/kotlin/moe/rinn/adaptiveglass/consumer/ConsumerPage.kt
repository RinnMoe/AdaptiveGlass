package moe.rinn.adaptiveglass.consumer

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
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
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.material3.GlassButton
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassIcon
import moe.rinn.adaptiveglass.material3.GlassIconButton
import moe.rinn.adaptiveglass.material3.GlassSurface

private val stripes = listOf(Color(0xFFFF315B), Color(0xFF00E9BA), Color(0xFF254CFF), Color(0xFFFFCB30))

@Composable
fun ConsumerPage() {
    var count by remember { mutableIntStateOf(0) }
    var iconCount by remember { mutableIntStateOf(0) }
    var phase by remember { mutableIntStateOf(0) }
    var enabled by remember { mutableStateOf(true) }
    var showProbe by remember { mutableStateOf(true) }
    var alternate by remember { mutableStateOf(false) }
    val increment = if (alternate) 10 else 1
    var darkOverride by remember { mutableStateOf<Boolean?>(null) }
    val dark = darkOverride ?: isSystemInDarkTheme()
    val host = remember {
        when {
            glassMaterialFor(GlassHost.AndroidBackdrop) != GlassMaterial.Unavailable -> GlassHost.AndroidBackdrop
            glassMaterialFor(GlassHost.UIKitOverlay) != GlassMaterial.Unavailable -> GlassHost.UIKitOverlay
            else -> GlassHost.None
        }
    }

    MaterialTheme(colorScheme = if (dark) darkColorScheme() else lightColorScheme()) {
        Surface(Modifier.fillMaxSize()) {
            Column(
                Modifier.safeDrawingPadding().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text("External consumer", style = MaterialTheme.typography.headlineSmall)
                Text("${glassMaterialFor(host)} (${if (dark) "dark" else "light"})", style = MaterialTheme.typography.bodySmall)
                Text("Taps: $count")
                Text("Icon taps: $iconCount")
                Button(onClick = { phase = 1 - phase }) { Text("Shift stripes") }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { alternate = !alternate }) { Text("Change callback") }
                    Button(onClick = { darkOverride = !dark }) { Text(if (dark) "Light theme" else "Dark theme") }
                }
                Button(onClick = { enabled = !enabled }) { Text(if (enabled) "Disable" else "Enable") }
                Button(onClick = { showProbe = !showProbe }) { Text(if (showProbe) "Hide probe" else "Show probe") }

                GlassControlsBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
                    Box(Modifier.fillMaxWidth().height(196.dp)) {
                        Canvas(Modifier.matchParentSize()) {
                            val stripe = 48.dp.toPx()
                            for (i in 0..(size.width / stripe).toInt()) {
                                val location = Offset(i * stripe, 0f)
                                drawRect(stripes[(i + phase) % stripes.size], location, Size(stripe, size.height))
                                drawRect(Color.White, location, Size(3.dp.toPx(), size.height))
                            }
                        }
                        if (showProbe) {
                            GlassSurface(
                                host = host,
                                modifier = Modifier.align(Alignment.TopCenter).padding(top = 12.dp).size(160.dp, 56.dp),
                            )
                            Row(
                                modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = 12.dp),
                                horizontalArrangement = Arrangement.spacedBy(12.dp),
                            ) {
                                GlassButton(
                                    label = "Glass +1",
                                    icon = GlassIcon.Drop,
                                    onClick = { count += increment },
                                    enabled = enabled,
                                )
                                GlassIconButton(
                                    icon = GlassIcon.Add,
                                    contentDescription = "Add drop",
                                    onClick = { iconCount += increment },
                                    enabled = enabled,
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
