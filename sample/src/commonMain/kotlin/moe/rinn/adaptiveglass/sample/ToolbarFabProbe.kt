package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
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
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassFloatingActionButton
import moe.rinn.adaptiveglass.material3.GlassIcon
import moe.rinn.adaptiveglass.material3.GlassToolbar
import moe.rinn.adaptiveglass.material3.GlassToolbarAction
import moe.rinn.adaptiveglass.platformGlassMaterial

@OptIn(ExperimentalAdaptiveGlassApi::class, ExperimentalLayoutApi::class)
@Composable
public fun ToolbarFabProbe(
    host: GlassHost,
    inspectNative: (() -> String)? = null,
    onDarkChanged: ((Boolean) -> Unit)? = null,
    onRequestRecreate: (() -> Unit)? = null,
    onLog: ((String) -> Unit)? = null,
) {
    var state by remember { mutableStateOf(ToolbarFabProbeState()) }
    var nativeDetails by remember { mutableStateOf("") }
    val scheme = if (state.dark) darkColorScheme() else lightColorScheme()
    val platform = platformGlassMaterial()
    val material = glassMaterialFor(host)
    val title = if (state.longTitle) {
        "Team workspace and recent activity across projects"
    } else {
        "Project gallery"
    }

    fun logRect(name: String, coordinates: LayoutCoordinates) {
        val bounds = coordinates.boundsInWindow()
        onLog?.invoke("rect $name ${bounds.left.toInt()} ${bounds.top.toInt()} ${bounds.right.toInt()} ${bounds.bottom.toInt()}")
    }

    SideEffect {
        onDarkChanged?.invoke(state.dark)
        onLog?.invoke(
            "state platform=$platform host=$host actual=$material dark=${state.dark} " +
                "enabled=${state.enabled} narrow=${state.narrow} long=${state.longTitle} " +
                "visible=${state.visible} ${state.countsSummary()}",
        )
    }

    MaterialTheme(colorScheme = scheme) {
        Surface(Modifier.fillMaxSize(), color = scheme.surface) {
            GlassControlsBackdrop(background = scheme.surface, dark = state.dark) {
                Box(Modifier.fillMaxSize()) {
                    Canvas(Modifier.matchParentSize().clipToBounds()) {
                        val palette = if (state.dark) {
                            listOf(Color(0xFF112C5F), Color(0xFF7A2048), Color(0xFF0F695F), Color(0xFF6B4E0C))
                        } else {
                            listOf(Color(0xFF1E88E5), Color(0xFFE53935), Color(0xFF2E9D6F), Color(0xFFFDD835))
                        }
                        val stripe = 34.dp.toPx()
                        val count = (size.width / stripe).toInt() + 2
                        for (i in 0..count) {
                            drawRect(
                                color = palette[i.mod(palette.size)],
                                topLeft = Offset(i * stripe, 0f),
                                size = Size(stripe + 1f, size.height),
                            )
                        }
                        val line = 24.dp.toPx()
                        var y = line
                        while (y < size.height) {
                            drawLine(
                                color = if (state.dark) Color.Black.copy(alpha = 0.30f) else Color.White.copy(alpha = 0.35f),
                                start = Offset(0f, y),
                                end = Offset(size.width, y),
                                strokeWidth = 2.dp.toPx(),
                            )
                            y += line
                        }
                    }

                    Column(Modifier.fillMaxSize()) {
                        if (state.visible) {
                            val toolbarModifier = if (state.narrow) {
                                Modifier.width(232.dp)
                            } else {
                                Modifier.fillMaxWidth()
                            }.onGloballyPositioned { logRect("toolbar", it) }
                            GlassToolbar(
                                title = title,
                                modifier = toolbarModifier,
                                navigation = GlassToolbarAction(
                                    icon = GlassIcon.Back,
                                    contentDescription = "Back to projects",
                                    onClick = { state = state.onNavigationTapped() },
                                ),
                                actions = listOf(
                                    GlassToolbarAction(
                                        icon = GlassIcon.Drop,
                                        contentDescription = "Filter projects",
                                        onClick = { state = state.onActionTapped() },
                                    ),
                                    GlassToolbarAction(
                                        icon = GlassIcon.Add,
                                        contentDescription = "Create project",
                                        onClick = { state = state.onActionTapped() },
                                    ),
                                ),
                                enabled = state.enabled,
                            )
                        } else {
                            Spacer(Modifier.fillMaxWidth().height(64.dp))
                        }

                        Box(
                            Modifier
                                .fillMaxWidth()
                                .weight(1f)
                                .windowInsetsPadding(
                                    WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom + WindowInsetsSides.Horizontal),
                                ),
                        ) {
                            Column(
                                Modifier
                                    .fillMaxSize()
                                    .verticalScroll(rememberScrollState())
                                    .padding(start = 12.dp, end = 12.dp, top = 10.dp, bottom = 96.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                Card(Modifier.fillMaxWidth()) {
                                    Column(
                                        Modifier.padding(10.dp),
                                        verticalArrangement = Arrangement.spacedBy(2.dp),
                                    ) {
                                        Text(
                                            "$platform / $material · ${if (state.dark) "dark" else "light"}",
                                            style = MaterialTheme.typography.labelLarge,
                                        )
                                        Text(state.countsSummary(), style = MaterialTheme.typography.bodyMedium)
                                        Text(
                                            if (state.enabled) "Controls enabled" else "Controls disabled",
                                            style = MaterialTheme.typography.bodySmall,
                                        )
                                    }
                                }

                                FlowRow(
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    verticalArrangement = Arrangement.spacedBy(4.dp),
                                ) {
                                    OutlinedButton(onClick = { state = state.toggleDark() }) {
                                        Text("Switch theme")
                                    }
                                    OutlinedButton(onClick = { state = state.toggleEnabled() }) {
                                        Text(if (state.enabled) "Disable controls" else "Enable controls")
                                    }
                                    OutlinedButton(onClick = { state = state.toggleNarrow() }) {
                                        Text(if (state.narrow) "Full width" else "Narrow width")
                                    }
                                    OutlinedButton(onClick = { state = state.toggleLongTitle() }) {
                                        Text(if (state.longTitle) "Short title" else "Long title")
                                    }
                                    OutlinedButton(onClick = { state = state.toggleVisible() }) {
                                        Text(if (state.visible) "Remove controls" else "Restore controls")
                                    }
                                    Button(
                                        onClick = { state = state.onReferenceTapped() },
                                        enabled = state.enabled,
                                    ) {
                                        Text("MD3 Ref")
                                    }
                                    if (onRequestRecreate != null) {
                                        OutlinedButton(onClick = onRequestRecreate) {
                                            Text("Recreate")
                                        }
                                    }
                                    if (inspectNative != null) {
                                        OutlinedButton(onClick = { nativeDetails = inspectNative() }) {
                                            Text("Inspect native")
                                        }
                                    }
                                }

                                if (nativeDetails.isNotEmpty()) {
                                    Card(Modifier.fillMaxWidth()) {
                                        Text(
                                            nativeDetails,
                                            modifier = Modifier.padding(10.dp),
                                            style = MaterialTheme.typography.bodySmall,
                                        )
                                    }
                                }
                            }
                        }
                    }

                    if (state.visible) {
                        Box(
                            Modifier
                                .align(Alignment.BottomEnd)
                                .windowInsetsPadding(
                                    WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom + WindowInsetsSides.Horizontal),
                                )
                                .padding(24.dp),
                        ) {
                            GlassFloatingActionButton(
                                icon = GlassIcon.Add,
                                contentDescription = "Create item",
                                onClick = { state = state.onFabTapped() },
                                modifier = Modifier.onGloballyPositioned { logRect("fab", it) },
                                enabled = state.enabled,
                            )
                        }
                    }
                }
            }
        }
    }
}
