package moe.rinn.adaptiveglass.sample.android

import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.IconButton
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.wexpa.liquidglass.Glass
import moe.rinn.adaptiveglass.GlassBackdrop
import com.wexpa.liquidglass.material3.GlassMaterialDefaults
import com.wexpa.liquidglass.material3.Button as UpstreamButton
import com.wexpa.liquidglass.material3.IconButton as UpstreamIconButton
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.sample.AdaptiveGlassShowcase
import moe.rinn.adaptiveglass.sample.SampleApp
import moe.rinn.adaptiveglass.sample.GlassControlsProbe

@Composable
internal fun AndroidSample(onDarkChanged: (Boolean) -> Unit) {
    var mode by rememberSaveable { mutableStateOf("glass") }
    val stateHolder = rememberSaveableStateHolder()

    BackHandler(mode != "glass") { mode = "glass" }
    when (mode) {
        "baseline" -> {
            val dark = isSystemInDarkTheme()
            SideEffect { onDarkChanged(dark) }
            stateHolder.SaveableStateProvider("baseline") { SampleApp() }
        }

        "showcase" -> {
            stateHolder.SaveableStateProvider("showcase") {
                AdaptiveGlassShowcase(
                    host = GlassHost.AndroidBackdrop,
                    onDarkChanged = onDarkChanged,
                    onBackToProbes = { mode = "glass" },
                )
            }
        }

        else -> {
            stateHolder.SaveableStateProvider("glass") {
                GlassSpike(
                    openBaseline = { mode = "baseline" },
                    openShowcase = { mode = "showcase" },
                    onDarkChanged = onDarkChanged,
                )
            }
        }
    }
}

@Composable
private fun GlassSpike(
    openBaseline: () -> Unit,
    openShowcase: () -> Unit,
    onDarkChanged: (Boolean) -> Unit,
) {
    var dark by rememberSaveable { mutableStateOf<Boolean?>(null) }
    var enabled by rememberSaveable { mutableStateOf(true) }
    var moving by rememberSaveable { mutableStateOf(false) }
    var optics by rememberSaveable { mutableStateOf(true) }
    var phase by rememberSaveable { mutableIntStateOf(0) }
    var glassButtonCount by rememberSaveable { mutableIntStateOf(0) }
    var glassIconCount by rememberSaveable { mutableIntStateOf(0) }
    var buttonCount by rememberSaveable { mutableIntStateOf(0) }
    var iconCount by rememberSaveable { mutableIntStateOf(0) }
    val useDark = dark ?: isSystemInDarkTheme()
    val travel = rememberBackdropTravel(moving)
    SideEffect { onDarkChanged(useDark) }

    MaterialTheme(colorScheme = if (useDark) darkColorScheme() else lightColorScheme()) {
        Surface(Modifier.fillMaxSize()) {
            Column(
                Modifier.safeDrawingPadding().verticalScroll(rememberScrollState()).padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text("Android glass spike", style = MaterialTheme.typography.headlineSmall)
                Text("Android API ${Build.VERSION.SDK_INT}", style = MaterialTheme.typography.bodyMedium)
                Button(onClick = openShowcase) { Text("Open Showcase") }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(useDark, { dark = !useDark }, { Text("Dark theme") })
                    FilterChip(!enabled, { enabled = !enabled }, { Text("Disable actions") })
                }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), itemVerticalAlignment = Alignment.CenterVertically) {
                    FilterChip(moving, { moving = !moving }, { Text("Motion") })
                    FilterChip(optics, { optics = !optics }, { Text("Glass") })
                    TextButton(onClick = { phase = (phase + 1) % 3 }, enabled = !moving) { Text("Shift") }
                }

                Text("LiquidGlass", style = MaterialTheme.typography.titleMedium)
                GlassBackdrop(dark = useDark, background = MaterialTheme.colorScheme.surface) {
                    Box(Modifier.fillMaxWidth().height(146.dp), contentAlignment = Alignment.Center) {
                        SpikeBackdrop(travel, phase, useDark, Modifier.matchParentSize())
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(16.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            val scheme = MaterialTheme.colorScheme
                            val buttonInk = if (optics && (useDark || Build.VERSION.SDK_INT < 33)) {
                                scheme.onPrimary
                            } else {
                                scheme.onSurface
                            }
                            UpstreamButton(
                                onClick = { glassButtonCount++ },
                                enabled = enabled,
                                shape = RoundedCornerShape(16.dp),
                                glass = if (optics) GlassMaterialDefaults.prominent() else Glass.Identity,
                                contentColor = buttonInk,
                            ) {
                                Text("Glass +1")
                                Text(" · $glassButtonCount")
                            }
                            UpstreamIconButton(
                                onClick = { glassIconCount++ },
                                modifier = Modifier.size(48.dp).semantics { contentDescription = "Glass icon add" },
                                enabled = enabled,
                                glass = if (optics) GlassMaterialDefaults.regular else Glass.Identity,
                                contentColor = scheme.onSurface,
                            ) { AddMark() }
                        }
                    }
                }
                Text("Glass icon count: $glassIconCount", style = MaterialTheme.typography.bodyMedium)

                Text("Material 3", style = MaterialTheme.typography.titleMedium)
                Box(Modifier.fillMaxWidth().height(146.dp), contentAlignment = Alignment.Center) {
                    SpikeBackdrop(travel, phase, useDark, Modifier.matchParentSize())
                    Row(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) {
                        Button(onClick = { buttonCount++ }, enabled = enabled) {
                            Text("Material +1 · $buttonCount")
                        }
                        IconButton(
                            onClick = { iconCount++ },
                            modifier = Modifier.size(48.dp).semantics { contentDescription = "Material icon add" },
                            enabled = enabled,
                            colors = IconButtonDefaults.filledIconButtonColors(),
                        ) { AddMark() }
                    }
                }
                Text("Material icon count: $iconCount", style = MaterialTheme.typography.bodyMedium)
                TextButton(onClick = openBaseline) { Text("Original counter") }
                GlassControlsProbe(useDark, enabled)
            }
        }
    }
}

@Composable
private fun AddMark() {
    val ink = LocalContentColor.current
    Canvas(Modifier.size(20.dp)) {
        val width = 2.dp.toPx()
        drawLine(ink, Offset(0f, center.y), Offset(size.width, center.y), width)
        drawLine(ink, Offset(center.x, 0f), Offset(center.x, size.height), width)
    }
}

private val lightBands = listOf(Color(0xFFF2A459), Color(0xFF70D9EB), Color(0xFFFFE094), Color(0xFFF29EBC))
private val darkBands = listOf(Color(0xFF853D37), Color(0xFF16536F), Color(0xFF385257), Color(0xFF723D63))

@Composable
private fun rememberBackdropTravel(moving: Boolean): State<Float>? =
    if (moving) {
        rememberInfiniteTransition(label = "Backdrop").animateFloat(
            initialValue = 0f,
            targetValue = 1f,
            animationSpec = infiniteRepeatable(tween(2100, easing = LinearEasing), RepeatMode.Reverse),
            label = "Backdrop offset",
        )
    } else {
        null
    }

@Composable
private fun SpikeBackdrop(travel: State<Float>?, phase: Int, dark: Boolean, modifier: Modifier) {
    val bands = if (dark) darkBands else lightBands
    Canvas(modifier.clipToBounds()) {
        val band = size.width / 4
        val offset = band * (travel?.value ?: phase / 2f)
        for (index in -1..3) {
            val x = index * band + offset
            drawRect(bands[(index + bands.size) % bands.size], Offset(x, 0f), Size(band, size.height))
            drawLine(Color.White, Offset(x, 0f), Offset(x, size.height), 2.dp.toPx())
        }
        val lineSpacing = 8.dp.toPx()
        for (index in 0..(size.height / lineSpacing).toInt()) {
            val y = index * lineSpacing
            drawLine(Color.Black.copy(alpha = 0.36f), Offset(0f, y), Offset(size.width, y), 1.dp.toPx())
        }
    }
}
