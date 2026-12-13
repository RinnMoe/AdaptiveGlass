package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.material3.GlassButton
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassIcon
import moe.rinn.adaptiveglass.material3.GlassIconButton
import moe.rinn.adaptiveglass.material3.GlassSurface

private fun scenePalette(scene: ShowcaseScene, dark: Boolean): List<Color> = when (scene) {
    ShowcaseScene.Ocean -> if (dark) {
        listOf(Color(0xFF0E4D92), Color(0xFF00838F), Color(0xFF283593), Color(0xFF00695C))
    } else {
        listOf(Color(0xFF254CFF), Color(0xFF00DDB2), Color(0xFF536DFE), Color(0xFF00B8D4))
    }

    ShowcaseScene.Sunset -> if (dark) {
        listOf(Color(0xFF8E244D), Color(0xFFB35C00), Color(0xFF6A1B9A), Color(0xFFAD1457))
    } else {
        listOf(Color(0xFFFF315B), Color(0xFFFFCB30), Color(0xFFFF6D00), Color(0xFFD500F9))
    }

    ShowcaseScene.Forest -> if (dark) {
        listOf(Color(0xFF1B5E20), Color(0xFF558B2F), Color(0xFF004D40), Color(0xFF827717))
    } else {
        listOf(Color(0xFF00C853), Color(0xFFFFEA00), Color(0xFF00BFA5), Color(0xFF76FF03))
    }
}

@OptIn(ExperimentalAdaptiveGlassApi::class, ExperimentalLayoutApi::class)
@Composable
public fun AdaptiveGlassShowcase(
    host: GlassHost,
    onDarkChanged: ((Boolean) -> Unit)? = null,
    onThemeOverride: ((Boolean) -> Unit)? = null,
    inspectNative: (() -> String)? = null,
    onBackToProbes: (() -> Unit)? = null,
) {
    var state by remember { mutableStateOf(ShowcaseState()) }
    var darkOverride by remember { mutableStateOf<Boolean?>(null) }
    var nativeDetails by remember { mutableStateOf("") }
    val dark = darkOverride ?: isSystemInDarkTheme()
    val material = glassMaterialFor(host)

    SideEffect { onDarkChanged?.invoke(dark) }

    MaterialTheme(colorScheme = if (dark) darkColorScheme() else lightColorScheme()) {
        Surface(Modifier.fillMaxSize()) {
            Column(
                modifier = Modifier
                    .safeDrawingPadding()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                ElevatedCard(Modifier.fillMaxWidth()) {
                    Column(
                        Modifier.padding(10.dp),
                        verticalArrangement = Arrangement.spacedBy(2.dp),
                    ) {
                        Row(
                            Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text("AdaptiveGlass Showcase", style = MaterialTheme.typography.titleLarge)
                            if (onBackToProbes != null) {
                                TextButton(onClick = onBackToProbes) { Text("Probes") }
                            }
                        }
                        Text(
                            "$material · ${if (dark) "dark" else "light"}",
                            style = MaterialTheme.typography.labelLarge,
                        )
                        Text(
                            "Host: $host · ${capabilityDescription(material)}",
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                }

                val stageHeight = if (state.expandedLayout) 212.dp else 184.dp
                val surfaceWidth = if (state.expandedLayout) 240.dp else 168.dp
                val surfaceHeight = if (state.expandedLayout) 84.dp else 64.dp
                val buttonWidth = if (state.expandedLayout) 216.dp else 168.dp
                val palette = scenePalette(state.scene, dark)
                val dividerColor = if (dark) Color(0xFF10131A) else Color.White

                GlassControlsBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
                    Box(Modifier.fillMaxWidth().height(stageHeight)) {
                        Canvas(Modifier.matchParentSize().clipToBounds()) {
                            val stripe = 30.dp.toPx()
                            val half = size.width / 2f
                            val count = (half / stripe).toInt() + 1
                            for (i in -count..count) {
                                val x = half + i * stripe
                                val color = palette[i.mod(palette.size)]
                                drawRect(color, Offset(x, 0f), Size(stripe, size.height))
                                drawRect(dividerColor, Offset(x, 0f), Size(2.dp.toPx(), size.height))
                            }
                            val barSpacing = 24.dp.toPx()
                            for (j in 1..(size.height / barSpacing).toInt()) {
                                val y = j * barSpacing
                                drawLine(
                                    Color.Black.copy(alpha = if (dark) 0.35f else 0.22f),
                                    Offset(0f, y),
                                    Offset(size.width, y),
                                    1.5.dp.toPx(),
                                )
                            }
                        }
                        Box(
                            Modifier
                                .align(Alignment.TopCenter)
                                .fillMaxWidth()
                                .height(surfaceHeight + 32.dp)
                                .testTag("showcase.backdrop")
                                .semantics { contentDescription = "Showcase backdrop" }
                                .clickable(role = Role.Button) { state = state.onBackdropTap() },
                        )
                        if (state.showGlassComponents) {
                            GlassSurface(
                                host = host,
                                modifier = Modifier
                                    .align(Alignment.TopCenter)
                                    .padding(top = 16.dp)
                                    .size(surfaceWidth, surfaceHeight),
                            )
                            Row(
                                modifier = Modifier
                                    .align(Alignment.BottomCenter)
                                    .padding(bottom = 16.dp),
                                horizontalArrangement = Arrangement.spacedBy(12.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                GlassButton(
                                    label = "Collect",
                                    onClick = { state = state.onGlassButtonTap() },
                                    modifier = Modifier.width(buttonWidth).height(48.dp),
                                    enabled = state.controlsEnabled,
                                    icon = GlassIcon.Drop,
                                )
                                GlassIconButton(
                                    icon = GlassIcon.Add,
                                    contentDescription = "Quick add",
                                    onClick = { state = state.onGlassIconTap() },
                                    enabled = state.controlsEnabled,
                                )
                            }
                        }
                    }
                }

                Card(Modifier.fillMaxWidth()) {
                    Column(
                        Modifier.padding(10.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Text(state.countsSummary(), style = MaterialTheme.typography.bodyMedium)
                        Text(
                            "Scene: ${state.scene.label} · Event: ${state.lastEvent}",
                            style = MaterialTheme.typography.bodySmall,
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(
                                onClick = { state = state.onMaterialTap() },
                                enabled = state.controlsEnabled,
                            ) {
                                Text("Material action")
                            }
                            FilledTonalButton(onClick = { state = state.nextScene() }) {
                                Text("Next scene")
                            }
                        }
                    }
                }

                OutlinedCard(Modifier.fillMaxWidth()) {
                    Column(
                        Modifier.padding(10.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            OutlinedButton(
                                onClick = {
                                    val next = !dark
                                    darkOverride = next
                                    onThemeOverride?.invoke(next)
                                },
                            ) {
                                Text(if (dark) "Light theme" else "Dark theme")
                            }
                            OutlinedButton(onClick = { state = state.toggleEnabled() }) {
                                Text(if (state.controlsEnabled) "Disable controls" else "Enable controls")
                            }
                            TextButton(onClick = { state = state.toggleStep() }) {
                                Text("Step: +${state.step}")
                            }
                            TextButton(onClick = { state = state.toggleLayout() }) {
                                Text(if (state.expandedLayout) "Compact layout" else "Expand layout")
                            }
                            TextButton(onClick = { state = state.toggleGlassComponents() }) {
                                Text(if (state.showGlassComponents) "Remove glass" else "Restore glass")
                            }
                            if (inspectNative != null) {
                                TextButton(onClick = { nativeDetails = inspectNative() }) {
                                    Text("Inspect native")
                                }
                            }
                        }
                        if (nativeDetails.isNotEmpty()) {
                            Text(nativeDetails, style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            }
        }
    }
}
