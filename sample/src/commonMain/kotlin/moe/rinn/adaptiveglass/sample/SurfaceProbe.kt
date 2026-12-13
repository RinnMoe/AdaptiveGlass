package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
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
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassBackdrop
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.material3.GlassSurface

private val stripeColors = listOf(
    Color(0xFF254CFF), Color(0xFFFFCB30), Color(0xFF00DDB2), Color(0xFFFF315B),
)

@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
public fun SurfaceProbe(host: GlassHost, inspectNative: (() -> String)? = null) {
    var shifted by remember { mutableStateOf(false) }
    var wide by remember { mutableStateOf(false) }
    var visible by remember { mutableStateOf(true) }
    var taps by remember { mutableIntStateOf(0) }
    var nativeDetails by remember { mutableStateOf("") }
    var darkOverride by remember { mutableStateOf<Boolean?>(null) }
    val systemDark = isSystemInDarkTheme()
    val dark = darkOverride ?: systemDark
    MaterialTheme(colorScheme = if (dark) darkColorScheme() else lightColorScheme()) {
        Surface(Modifier.fillMaxSize()) {
            Column(
                Modifier.safeDrawingPadding().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text("Glass surface probe", style = MaterialTheme.typography.titleLarge)
                Text("${glassMaterialFor(host)} / ${if (dark) "dark" else "light"}")
                Row {
                    TextButton(onClick = { shifted = !shifted }) { Text("Shift backdrop") }
                    TextButton(onClick = { wide = !wide }) { Text(if (wide) "Shrink" else "Enlarge") }
                }
                TextButton(onClick = { visible = !visible }) {
                    Text(if (visible) "Remove panel" else "Restore panel")
                }
                GlassBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
                    Box(Modifier.fillMaxWidth().height(180.dp), contentAlignment = Alignment.Center) {
                        Canvas(
                            Modifier.fillMaxSize()
                                .testTag("surface.backdrop")
                                .semantics { contentDescription = "Surface backdrop" }
                                .clickable(role = Role.Button) { taps++ },
                        ) {
                            val stripe = 30.dp.toPx()
                            val half = size.width / 2
                            val shift = if (shifted) 1 else 0
                            for (i in -((half / stripe).toInt() + 1)..((half / stripe).toInt() + 1)) {
                                val color = stripeColors[(i + shift).mod(stripeColors.size)]
                                drawRect(color, Offset(half + i * stripe, 0f), Size(stripe, size.height))
                            }
                        }
                        if (visible) {
                            GlassSurface(
                                host = host,
                                modifier = if (wide) Modifier.size(216.dp, 108.dp) else Modifier.size(160.dp, 76.dp),
                            )
                        }
                    }
                }
                Text("Backdrop taps: $taps")
                TextButton(onClick = { taps++ }) { Text("Adjacent Compose action") }
                if (host == GlassHost.AndroidBackdrop) {
                    TextButton(onClick = { darkOverride = !dark }) { Text("Switch sample theme") }
                }
                if (inspectNative != null) {
                    TextButton(onClick = { nativeDetails = inspectNative() }) { Text("Inspect native surface") }
                    if (nativeDetails.isNotEmpty()) Text(nativeDetails)
                }
            }
        }
    }
}
