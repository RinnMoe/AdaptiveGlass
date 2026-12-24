package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.material3.GlassButton
import moe.rinn.adaptiveglass.material3.GlassContainer
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassFloatingActionButton
import moe.rinn.adaptiveglass.material3.GlassIcon
import moe.rinn.adaptiveglass.material3.GlassIconButton
import moe.rinn.adaptiveglass.material3.GlassSurface
import moe.rinn.adaptiveglass.material3.GlassToolbar
import moe.rinn.adaptiveglass.material3.GlassToolbarAction
import moe.rinn.adaptiveglass.platformGlassMaterial

private val g2StripeLight = listOf(
    Color(0xFF254CFF), Color(0xFFFFCB30), Color(0xFF00DDB2), Color(0xFFFF315B),
)
private val g2StripeDark = listOf(
    Color(0xFF112C5F), Color(0xFF7A2048), Color(0xFF0F695F), Color(0xFF6B4E0C),
)

private fun g2ContainerPath(material: GlassMaterial): String = when (material) {
    GlassMaterial.AndroidAgsl, GlassMaterial.AppleLiquidGlass -> "native fusion"
    GlassMaterial.AndroidVisualFallback, GlassMaterial.AppleSystemMaterial -> "fallback surfaces, no fusion"
    GlassMaterial.Unavailable -> "unavailable"
}

@OptIn(ExperimentalAdaptiveGlassApi::class, ExperimentalLayoutApi::class)
@Composable
public fun G2RegressionProbe(
    host: GlassHost,
    initialBaseline: Boolean = false,
    initialStress: Boolean = false,
    inspectNative: (() -> String)? = null,
    onDarkChanged: ((Boolean) -> Unit)? = null,
    onRequestRecreate: (() -> Unit)? = null,
    onLog: ((String) -> Unit)? = null,
) {
    var state by remember {
        mutableStateOf(G2RegressionProbeState(baseline = initialBaseline, stress = initialStress))
    }
    var nativeDetails by remember { mutableStateOf("") }
    var stressPhase by remember { mutableFloatStateOf(0f) }
    var rawActionTaps by remember { mutableIntStateOf(0) }
    var rawIconTaps by remember { mutableIntStateOf(0) }
    var rawNavTaps by remember { mutableIntStateOf(0) }
    var rawToolbarActionTaps by remember { mutableIntStateOf(0) }
    var rawFabTaps by remember { mutableIntStateOf(0) }
    val pageScroll = rememberScrollState()
    val scheme = if (state.dark) darkColorScheme() else lightColorScheme()
    val platform = platformGlassMaterial()
    val material = glassMaterialFor(host)
    val layout = state.layout
    val fontScalePercent = (LocalDensity.current.fontScale * 100f).roundToInt()

    fun logRect(name: String, coordinates: LayoutCoordinates) {
        if (!coordinates.isAttached) return
        val bounds = coordinates.boundsInWindow()
        onLog?.invoke(
            "g2 rect $name ${bounds.left.toInt()} ${bounds.top.toInt()} " +
                "${bounds.right.toInt()} ${bounds.bottom.toInt()}",
        )
    }

    LaunchedEffect(state.dark) { onDarkChanged?.invoke(state.dark) }

    val timeDrivenStress = LocalG2TimeDrivenStress.current
    LaunchedEffect(state.stress, timeDrivenStress) {
        if (!state.stress) return@LaunchedEffect
        if (timeDrivenStress) {
            // RIN-95: the same combined scene driven from the frame timestamp instead of
            // counting frames. Both build types and modes see the same phase trajectory and
            // state-change schedule per wall-clock second (nominal 60 Hz frame cadence).
            onLog?.invoke(
                "g2 stress clock=time phaseRate=1.08 layoutPeriodSeconds=1.5 shiftPeriodSeconds=0.8",
            )
            var startNanos = -1L
            var layoutStep = 0
            var shiftStep = 0
            while (true) {
                val now = withFrameNanos { it }
                if (startNanos < 0L) startNanos = now
                val elapsedSeconds = (now - startNanos) / 1_000_000_000.0
                stressPhase = ((elapsedSeconds * 1.08) % 1.0).toFloat()
                val nextLayoutStep = (elapsedSeconds / 1.5).toInt()
                if (nextLayoutStep != layoutStep) {
                    layoutStep = nextLayoutStep
                    state = state.copy(
                        layout = G2ContainerLayout.entries[nextLayoutStep % G2ContainerLayout.entries.size],
                    )
                }
                val nextShiftStep = (elapsedSeconds / 0.8).toInt()
                if (nextShiftStep != shiftStep) {
                    shiftStep = nextShiftStep
                    state = state.copy(backdropShift = nextShiftStep % 2 == 1)
                }
            }
        }
        var frameCount = 0
        while (true) {
            withFrameNanos { }
            stressPhase = (stressPhase + 0.018f) % 1f
            frameCount += 1
            if (frameCount % 90 == 0) state = state.nextLayout()
            if (frameCount % 48 == 0) state = state.toggleBackdropShift()
        }
    }

    val rawCallbacks =
        "Raw callbacks: action=$rawActionTaps icon=$rawIconTaps nav=$rawNavTaps " +
            "toolbar=$rawToolbarActionTaps fab=$rawFabTaps"
    val stateLine =
        "g2 state material=$material host=$host platform=$platform dark=${state.dark} " +
            "enabled=${state.enabled} baseline=${state.baseline} visible=${state.glassVisible} " +
            "layout=${layout.title} shift=${state.backdropShift} stress=${state.stress} " +
            "fontScale=$fontScalePercent ${state.countsSummary()} $rawCallbacks"
    LaunchedEffect(stateLine) { onLog?.invoke(stateLine) }
    LaunchedEffect(pageScroll.value) { onLog?.invoke("g2 scroll value=${pageScroll.value}") }

    MaterialTheme(colorScheme = scheme) {
        Surface(Modifier.fillMaxSize(), color = scheme.surface) {
            val screen: @Composable () -> Unit = {
                Box(Modifier.fillMaxSize()) {
                    Canvas(Modifier.matchParentSize().clipToBounds()) {
                        val palette = if (state.dark) g2StripeDark else g2StripeLight
                        val stripe = 34.dp.toPx()
                        val shift = when {
                            state.stress -> stressPhase * 120.dp.toPx()
                            state.backdropShift -> 56.dp.toPx()
                            else -> 0f
                        }
                        val count = (size.width / stripe).toInt() + 4
                        for (index in -2..count) {
                            val x = index * stripe + shift
                            drawRect(palette[index.mod(palette.size)], Offset(x, 0f), Size(stripe + 1f, size.height))
                            drawRect(
                                Color.White.copy(alpha = if (state.dark) 0.30f else 0.58f),
                                Offset(x, 0f),
                                Size(2.dp.toPx(), size.height),
                            )
                        }
                        val row = 26.dp.toPx()
                        var y = row
                        while (y < size.height) {
                            drawLine(
                                if (state.dark) Color.Black.copy(alpha = 0.28f) else Color.White.copy(alpha = 0.30f),
                                Offset(0f, y),
                                Offset(size.width, y),
                                1.5.dp.toPx(),
                            )
                            y += row
                        }
                    }

                    Column(Modifier.fillMaxSize()) {
                        val showGlass = !state.baseline && state.glassVisible
                        if (showGlass) {
                            GlassToolbar(
                                title = "G2 workspace",
                                modifier = Modifier.fillMaxWidth().onGloballyPositioned { logRect("toolbar", it) },
                                navigation = GlassToolbarAction(
                                    icon = GlassIcon.Back,
                                    contentDescription = "Back to projects",
                                    onClick = {
                                        rawNavTaps += 1
                                        state = state.onNavigationTapped()
                                    },
                                ),
                                actions = listOf(
                                    GlassToolbarAction(
                                        icon = GlassIcon.Drop,
                                        contentDescription = "Filter projects",
                                        onClick = {
                                            rawToolbarActionTaps += 1
                                            state = state.onToolbarActionTapped()
                                        },
                                    ),
                                    GlassToolbarAction(
                                        icon = GlassIcon.Add,
                                        contentDescription = "Create project",
                                        onClick = {
                                            rawToolbarActionTaps += 1
                                            state = state.onToolbarActionTapped()
                                        },
                                    ),
                                ),
                                enabled = state.enabled,
                            )
                        } else if (state.baseline) {
                            Row(
                                Modifier.fillMaxWidth()
                                    .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top))
                                    .height(64.dp)
                                    .padding(horizontal = 4.dp),
                                horizontalArrangement = Arrangement.spacedBy(4.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                TextButton(
                                    onClick = {
                                        rawNavTaps += 1
                                        state = state.onNavigationTapped()
                                    },
                                    enabled = state.enabled,
                                    modifier = Modifier.semantics { contentDescription = "Back to projects" },
                                ) { Text("Back") }
                                TextButton(
                                    onClick = {
                                        rawToolbarActionTaps += 1
                                        state = state.onToolbarActionTapped()
                                    },
                                    enabled = state.enabled,
                                    modifier = Modifier.semantics { contentDescription = "Filter projects" },
                                ) { Text("Filter") }
                                TextButton(
                                    onClick = {
                                        rawToolbarActionTaps += 1
                                        state = state.onToolbarActionTapped()
                                    },
                                    enabled = state.enabled,
                                    modifier = Modifier.semantics { contentDescription = "Create project" },
                                ) { Text("Create") }
                            }
                        } else {
                            Spacer(Modifier.fillMaxWidth().height(16.dp))
                        }

                        Column(
                            Modifier.fillMaxWidth().weight(1f)
                                .verticalScroll(pageScroll)
                                .windowInsetsPadding(
                                    WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom + WindowInsetsSides.Horizontal),
                                )
                                .padding(horizontal = 12.dp, vertical = 4.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            Text("G2 regression probe", style = MaterialTheme.typography.titleLarge)
                            Text("Path: $platform / $material", style = MaterialTheme.typography.bodySmall)
                            Text(
                                "Theme: ${if (state.dark) "dark" else "light"} · " +
                                    "Controls: ${if (state.enabled) "enabled" else "disabled"}",
                                style = MaterialTheme.typography.bodySmall,
                            )
                            Text(
                                "Surfaces: ${if (state.glassVisible) "shown" else "removed"} · " +
                                    "Layout: ${layout.title}",
                                style = MaterialTheme.typography.bodySmall,
                            )
                            Text(
                                "Mode: ${if (state.baseline) "no-glass baseline" else "glass"} · " +
                                    "Stress: ${if (state.stress) "on" else "off"} · Font scale: $fontScalePercent%",
                                style = MaterialTheme.typography.bodySmall,
                            )
                            Text(
                                "Container: ${g2ContainerPath(material)}",
                                style = MaterialTheme.typography.bodySmall,
                            )
                            Text(rawCallbacks, style = MaterialTheme.typography.bodySmall)

                            FlowRow(
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                                verticalArrangement = Arrangement.spacedBy(2.dp),
                            ) {
                                OutlinedButton(onClick = { state = state.toggleDark() }) { Text("Switch theme") }
                                OutlinedButton(onClick = { state = state.toggleEnabled() }) {
                                    Text(if (state.enabled) "Disable controls" else "Enable controls")
                                }
                                OutlinedButton(onClick = { state = state.toggleGlassVisible() }) {
                                    Text(if (state.glassVisible) "Remove glass" else "Restore glass")
                                }
                                OutlinedButton(onClick = { state = state.nextLayout() }) { Text("Next layout") }
                                OutlinedButton(onClick = { state = state.toggleBackdropShift() }) { Text("Shift backdrop") }
                                OutlinedButton(onClick = { state = state.toggleBaseline() }) {
                                    Text(if (state.baseline) "Glass mode" else "Baseline mode")
                                }
                                OutlinedButton(onClick = { state = state.toggleStress() }) {
                                    Text(if (state.stress) "Stop stress" else "Start stress")
                                }
                                if (onRequestRecreate != null) {
                                    OutlinedButton(onClick = onRequestRecreate) { Text("Recreate") }
                                }
                                if (inspectNative != null) {
                                    OutlinedButton(onClick = { nativeDetails = inspectNative() }) { Text("Inspect native") }
                                }
                            }

                            Box(
                                Modifier.fillMaxWidth().height(196.dp).clipToBounds()
                                    .border(1.dp, scheme.outline.copy(alpha = 0.35f), RoundedCornerShape(12.dp))
                                    .onGloballyPositioned { logRect("stage", it) },
                            ) {
                                Box(
                                    Modifier.matchParentSize().testTag("g2.backdrop")
                                        .semantics { contentDescription = "G2 backdrop" }
                                        .clickable(role = Role.Button) { state = state.onBackdropTapped() },
                                )
                                if (state.baseline) {
                                    G2PlainStage(layout, scheme)
                                } else if (state.glassVisible) {
                                    Box(Modifier.align(Alignment.TopCenter).padding(top = 6.dp)) {
                                        GlassContainer(host, spacing = 28.dp) {
                                            Box(
                                                Modifier.size(320.dp, 96.dp)
                                                    .onGloballyPositioned { logRect("container", it) },
                                            ) {
                                                G2Members(host, layout)
                                            }
                                        }
                                    }
                                    GlassSurface(
                                        host,
                                        modifier = Modifier.align(Alignment.BottomCenter)
                                            .padding(bottom = 10.dp)
                                            .size(120.dp, 48.dp)
                                            .onGloballyPositioned { logRect("surface", it) },
                                    )
                                }
                            }

                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(12.dp),
                            ) {
                                if (!state.baseline && state.glassVisible) {
                                    GlassButton(
                                        label = "Collect",
                                        onClick = {
                                            rawActionTaps += 1
                                            state = state.onActionTapped()
                                        },
                                        modifier = Modifier.height(48.dp).onGloballyPositioned { logRect("button", it) },
                                        enabled = state.enabled,
                                        icon = GlassIcon.Drop,
                                    )
                                    GlassIconButton(
                                        icon = GlassIcon.Add,
                                        contentDescription = "Quick add",
                                        onClick = {
                                            rawIconTaps += 1
                                            state = state.onIconTapped()
                                        },
                                        modifier = Modifier.onGloballyPositioned { logRect("icon", it) },
                                        enabled = state.enabled,
                                    )
                                } else if (state.baseline) {
                                    Button(
                                        onClick = {
                                            rawActionTaps += 1
                                            state = state.onActionTapped()
                                        },
                                        enabled = state.enabled,
                                        modifier = Modifier.height(48.dp)
                                            .semantics { contentDescription = "Collect" }
                                            .onGloballyPositioned { logRect("button", it) },
                                        contentPadding = PaddingValues(horizontal = 20.dp, vertical = 8.dp),
                                    ) { Text("Collect") }
                                    FilledTonalButton(
                                        onClick = {
                                            rawIconTaps += 1
                                            state = state.onIconTapped()
                                        },
                                        enabled = state.enabled,
                                        modifier = Modifier.height(48.dp)
                                            .semantics { contentDescription = "Quick add" }
                                            .onGloballyPositioned { logRect("icon", it) },
                                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp),
                                    ) { Text("Quick add") }
                                } else {
                                    Text("Surfaces removed", style = MaterialTheme.typography.bodySmall)
                                }
                            }

                            Text(state.countsSummary(), style = MaterialTheme.typography.bodyMedium)
                            if (nativeDetails.isNotEmpty()) {
                                Text(nativeDetails, style = MaterialTheme.typography.bodySmall)
                            }
                            // Keep enough scrollable overflow for the
                            // stress-time swipe assertion on tall phones.
                            Spacer(Modifier.height(480.dp))
                            Text("Scroll marker: RIN-51 G2 regression probe", style = MaterialTheme.typography.bodySmall)
                        }
                    }

                    if (!state.baseline && state.glassVisible) {
                        Box(
                            Modifier.align(Alignment.BottomEnd)
                                .windowInsetsPadding(
                                    WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom + WindowInsetsSides.Horizontal),
                                )
                                .padding(20.dp),
                        ) {
                            GlassFloatingActionButton(
                                icon = GlassIcon.Add,
                                contentDescription = "Create item",
                                onClick = {
                                    rawFabTaps += 1
                                    state = state.onFabTapped()
                                },
                                modifier = Modifier.onGloballyPositioned { logRect("fab", it) },
                                enabled = state.enabled,
                            )
                        }
                    } else if (state.baseline) {
                        Box(
                            Modifier.align(Alignment.BottomEnd)
                                .windowInsetsPadding(
                                    WindowInsets.safeDrawing.only(WindowInsetsSides.Bottom + WindowInsetsSides.Horizontal),
                                )
                                .padding(20.dp),
                        ) {
                            FloatingActionButton(
                                onClick = {
                                    rawFabTaps += 1
                                    state = state.onFabTapped()
                                },
                                modifier = Modifier.semantics { contentDescription = "Create item" }
                                    .onGloballyPositioned { logRect("fab", it) },
                                containerColor = scheme.primaryContainer,
                            ) { Text("+") }
                        }
                    }
                }
            }

            if (state.baseline) {
                Box(Modifier.fillMaxSize()) { screen() }
            } else {
                GlassControlsBackdrop(background = scheme.surface, dark = state.dark) {
                    Box(Modifier.fillMaxSize()) { screen() }
                }
            }
        }
    }
}

@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
private fun BoxScope.G2Members(host: GlassHost, layout: G2ContainerLayout) {
    GlassSurface(
        host,
        Modifier.align(Alignment.TopStart).offset(x = 24.dp, y = 18.dp).size(96.dp, 60.dp),
    )
    GlassSurface(
        host,
        Modifier.align(Alignment.TopStart).offset(x = layout.rightX.dp, y = 18.dp).size(96.dp, 60.dp),
    )
}

@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
private fun BoxScope.G2PlainStage(
    layout: G2ContainerLayout,
    scheme: androidx.compose.material3.ColorScheme,
) {
    Box(Modifier.align(Alignment.TopCenter).padding(top = 6.dp).size(320.dp, 96.dp)) {
        G2PlainSurface(Modifier.align(Alignment.TopStart).offset(x = 24.dp, y = 18.dp).size(96.dp, 60.dp), scheme)
        G2PlainSurface(
            Modifier.align(Alignment.TopStart).offset(x = layout.rightX.dp, y = 18.dp).size(96.dp, 60.dp),
            scheme,
        )
    }
    G2PlainSurface(
        Modifier.align(Alignment.BottomCenter).padding(bottom = 10.dp).size(120.dp, 48.dp),
        scheme,
    )
}

@Composable
private fun G2PlainSurface(
    modifier: Modifier,
    scheme: androidx.compose.material3.ColorScheme,
) {
    Box(
        modifier.background(
            scheme.primaryContainer.copy(alpha = 0.55f),
            RoundedCornerShape(20.dp),
        ),
    )
}
