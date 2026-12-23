@file:OptIn(
    moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi::class,
    androidx.compose.material3.ExperimentalMaterial3Api::class,
)

package moe.rinn.adaptiveglass.consumer

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassNavigationBar
import moe.rinn.adaptiveglass.material3.GlassNavigationItem
import moe.rinn.adaptiveglass.material3.GlassNavigationLayout
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.platformGlassMaterial
import kotlin.math.roundToInt

private val consumerStateSaver: Saver<AndroidConsumerNavigationState, String> = Saver(
    save = { it.encode() },
    restore = { AndroidConsumerNavigationState.decode(it) },
)

private class ConsumerRouteLifecycle(
    private val onLog: (String) -> Unit,
) {
    var created by mutableIntStateOf(0)
        private set
    var disposed by mutableIntStateOf(0)
        private set
    var active by mutableIntStateOf(0)
        private set
    private var nextId = 1

    fun enter(routeKey: String): Int {
        val id = nextId++
        created += 1
        active += 1
        onLog("resource created id=$id route=$routeKey created=$created disposed=$disposed active=$active")
        return id
    }

    fun leave(id: Int, routeKey: String) {
        disposed += 1
        active -= 1
        onLog("resource disposed id=$id route=$routeKey created=$created disposed=$disposed active=$active")
    }
}

@Composable
public fun AndroidConsumerNavigationApp(
    initialLayout: ConsumerNavigationLayout,
    initialUseGlassHost: Boolean,
    initialRtl: Boolean,
    onRequestRecreate: (() -> Unit)?,
    onLog: (String) -> Unit,
) {
    var state by rememberSaveable(stateSaver = consumerStateSaver) {
        mutableStateOf(
            AndroidConsumerNavigationState(
                layout = initialLayout,
                useGlassHost = initialUseGlassHost,
                rtl = initialRtl,
            ),
        )
    }
    val host = if (state.useGlassHost) GlassHost.AndroidBackdrop else GlassHost.None
    val layout = if (state.layout == ConsumerNavigationLayout.Floating) {
        GlassNavigationLayout.Floating
    } else {
        GlassNavigationLayout.Material
    }
    val platform = platformGlassMaterial()
    val material = glassMaterialFor(host)
    val scheme = if (state.dark) darkColorScheme() else lightColorScheme()
    val scrollState = rememberScrollState()
    val lifecycle = remember { ConsumerRouteLifecycle(onLog) }
    val destination = ConsumerDestinations[state.selectedTab]
    val routeKey = "${destination.id}:${state.currentStack.joinToString("/")}"

    SideEffect {
        onLog(
            "state selected=${state.selectedTab} route=${state.currentRoute} depth=${state.depth} " +
                "stacks=${state.stackSummary()} history=${state.historySummary()} dark=${state.dark} " +
                "layout=${state.layout.name} rtl=${state.rtl} host=${host.name} actual=${material.name} " +
                "raw=${state.rawTaps.joinToString(",")} accepted=${state.acceptedTaps.joinToString(",")} " +
                "reselect=${state.reselects} back=${state.backPresses} " +
                "lifecycleCreated=${lifecycle.created} lifecycleDisposed=${lifecycle.disposed} " +
                "lifecycleActive=${lifecycle.active}",
        )
    }
    DisposableEffect(lifecycle, routeKey) {
        val entryId = lifecycle.enter(routeKey)
        onDispose { lifecycle.leave(entryId, routeKey) }
    }
    LaunchedEffect(state.reselectSignal) {
        if (state.reselectSignal > 0) scrollState.scrollTo(0)
    }
    BackHandler(enabled = state.canGoBack) { state = state.onBack() }

    val resolvedDirection = if (state.rtl) LayoutDirection.Rtl else LocalLayoutDirection.current
    CompositionLocalProvider(LocalLayoutDirection provides resolvedDirection) {
        MaterialTheme(colorScheme = scheme) {
            GlassControlsBackdrop(background = scheme.surface, dark = state.dark) {
                Scaffold(
                    modifier = Modifier.fillMaxSize(),
                    containerColor = Color.Transparent,
                    contentColor = MaterialTheme.colorScheme.onSurface,
                    bottomBar = {
                        val items = ConsumerDestinations.mapIndexed { index, destination ->
                            GlassNavigationItem(
                                icon = { ConsumerNavigationGlyph(index) },
                                label = destination.label,
                                contentDescription = destination.accessibleName,
                                selected = state.selectedTab == index,
                                enabled = state.disabledTab != index,
                                onClick = { state = state.onDestinationClicked(index) },
                            )
                        }
                        if (layout == GlassNavigationLayout.Floating) {
                            GlassNavigationBar(
                                host = host,
                                items = items,
                                layout = layout,
                            )
                        } else {
                            GlassNavigationBar(
                                host = host,
                                items = items,
                            )
                        }
                    },
                ) { padding ->
                    ConsumerNavigationContent(
                        state = state,
                        host = host,
                        platform = platform,
                        material = material,
                        layout = layout,
                        lifecycle = lifecycle,
                        padding = padding,
                        scrollState = scrollState,
                        onRequestRecreate = onRequestRecreate,
                        onLog = onLog,
                        onStateChange = { state = it },
                    )
                }
            }
        }
    }
}

@Composable
private fun ConsumerNavigationContent(
    state: AndroidConsumerNavigationState,
    host: GlassHost,
    platform: moe.rinn.adaptiveglass.GlassMaterial,
    material: moe.rinn.adaptiveglass.GlassMaterial,
    layout: GlassNavigationLayout,
    lifecycle: ConsumerRouteLifecycle,
    padding: PaddingValues,
    scrollState: androidx.compose.foundation.ScrollState,
    onRequestRecreate: (() -> Unit)?,
    onLog: (String) -> Unit,
    onStateChange: (AndroidConsumerNavigationState) -> Unit,
) {
    val density = LocalDensity.current
    val direction = LocalLayoutDirection.current
    val statusTop = WindowInsets.statusBars.getTop(density)
    val safeBottom = WindowInsets.safeDrawing.getBottom(density)
    val navigationBottom = WindowInsets.navigationBars.getBottom(density)
    val paddingTop = with(density) { padding.calculateTopPadding().toPx() }.roundToInt()
    val paddingBottom = with(density) { padding.calculateBottomPadding().toPx() }.roundToInt()
    val paddingStart = with(density) {
        padding.calculateLeftPadding(direction).toPx()
    }.roundToInt()
    val paddingEnd = with(density) {
        padding.calculateRightPadding(direction).toPx()
    }.roundToInt()
    val insetsLine = "Layout: statusTop=$statusTop navigationBottom=$navigationBottom safeBottom=$safeBottom " +
        "paddingStart=$paddingStart paddingTop=$paddingTop paddingEnd=$paddingEnd paddingBottom=$paddingBottom"
    LaunchedEffect(insetsLine) { onLog(insetsLine) }
    val destination = ConsumerDestinations[state.selectedTab]
    val routeName = if (state.currentRoute == ConsumerDetailRoute) "detail" else destination.id
    val hostLine = "Host: ${host.name} path=${platform.name} actual=${material.name} " +
        "layout=${state.layout.name} rtl=${state.rtl} theme=${if (state.dark) "dark" else "light"}"
    val routeLine = "Selected: ${destination.label} route=$routeName depth=${state.depth} " +
        "stack=${state.currentStack.joinToString("/")}"
    val stackLine = "Host state: history=${state.historySummary()} stacks=${state.stackSummary()}"
    val countLine = "Counts: ${state.countsSummary()}"
    val lifecycleLine = "Entries: created=${lifecycle.created} disposed=${lifecycle.disposed} " +
        "active=${lifecycle.active}"
    LaunchedEffect(hostLine, routeLine) {
        onLog(hostLine)
        onLog(routeLine)
    }

    Box(Modifier.fillMaxSize()) {
        ConsumerBackdrop(dark = state.dark, detail = state.currentRoute == ConsumerDetailRoute)
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(scrollState)
                .padding(padding)
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                text = if (state.currentRoute == ConsumerDetailRoute) {
                    "Consumer detail · ${destination.label}"
                } else {
                    "Consumer navigation · ${destination.label}"
                },
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.SemiBold,
            )
            Text(hostLine, style = MaterialTheme.typography.bodySmall)
            Text(routeLine, style = MaterialTheme.typography.titleMedium)
            Text(stackLine, style = MaterialTheme.typography.bodySmall)
            Text(countLine, style = MaterialTheme.typography.bodySmall)
            Text(lifecycleLine, style = MaterialTheme.typography.bodySmall)
            Text(insetsLine, style = MaterialTheme.typography.bodySmall)
            Text(
                "Surface: ${if (state.currentRoute == ConsumerDetailRoute) "detail" else "list"}",
                style = MaterialTheme.typography.bodyMedium,
            )
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                OutlinedButton(onClick = { onStateChange(state.pushDetail()) }) {
                    Text("Open detail")
                }
                OutlinedButton(
                    onClick = { onStateChange(state.onBack()) },
                    enabled = state.canGoBack,
                ) {
                    Text("Back")
                }
                OutlinedButton(onClick = { onStateChange(state.toggleDark()) }) {
                    Text("Toggle theme")
                }
                OutlinedButton(onClick = { onStateChange(state.toggleDisabled()) }) {
                    Text(if (state.disabledTab == null) "Disable Library" else "Enable Library")
                }
                OutlinedButton(onClick = { onStateChange(state.toggleLayout()) }) {
                    Text("Switch layout")
                }
                OutlinedButton(onClick = { onStateChange(state.toggleRtl()) }) {
                    Text("Toggle RTL")
                }
                OutlinedButton(onClick = { onStateChange(state.toggleHost()) }) {
                    Text("Toggle host")
                }
                if (onRequestRecreate != null) {
                    OutlinedButton(onClick = onRequestRecreate) {
                        Text("Recreate")
                    }
                }
            }
            if (state.currentRoute == ConsumerDetailRoute) {
                Text(
                    "Detail route on ${destination.label} · depth=${state.depth} · " +
                        "tap Back or system Back to return.",
                    style = MaterialTheme.typography.bodyMedium,
                )
            } else {
                repeat(28) { index ->
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .background(
                                if (state.dark) {
                                    Color.Black.copy(alpha = 0.22f)
                                } else {
                                    Color.White.copy(alpha = 0.30f)
                                },
                                RoundedCornerShape(12.dp),
                            )
                            .padding(horizontal = 12.dp, vertical = 10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            "Content row ${index + 1} · ${destination.label}",
                            style = MaterialTheme.typography.bodyLarge,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ConsumerBackdrop(dark: Boolean, detail: Boolean) {
    Canvas(Modifier.fillMaxSize()) {
        val palette = if (dark) {
            listOf(
                Color(0xFF12355B), Color(0xFF7A2048), Color(0xFF0F695F),
                Color(0xFF6B4E0C), Color(0xFF3A2669), Color(0xFF0E4C6B),
            )
        } else {
            listOf(
                Color(0xFF42A5F5), Color(0xFFEF5350), Color(0xFF66BB6A),
                Color(0xFFFFCA28), Color(0xFFAB47BC), Color(0xFF26C6DA),
            )
        }
        val stripe = 42.dp.toPx()
        var x = 0f
        var band = 0
        while (x < size.width) {
            drawRect(
                color = palette[band.mod(palette.size)],
                topLeft = Offset(x, 0f),
                size = Size(stripe + 1f, size.height),
            )
            x += stripe
            band++
        }
        if (detail) {
            drawRect(
                color = if (dark) Color.Black.copy(alpha = 0.18f) else Color.White.copy(alpha = 0.18f),
                size = size,
            )
        }
    }
}

@Composable
private fun ConsumerNavigationGlyph(index: Int) {
    val color = MaterialTheme.colorScheme.onSurface
    Canvas(Modifier.size(24.dp)) {
        val stroke = 2.dp.toPx()
        val glyphSize = size.minDimension * 0.5f
        val left = (size.width - glyphSize) / 2f
        val top = (size.height - glyphSize) / 2f
        when (index) {
            0 -> {
                drawLine(color, Offset(left, top + glyphSize * 0.45f), Offset(left + glyphSize / 2f, top), stroke)
                drawLine(color, Offset(left + glyphSize / 2f, top), Offset(left + glyphSize, top + glyphSize * 0.45f), stroke)
                drawRect(color, Offset(left + glyphSize * 0.2f, top + glyphSize * 0.45f), Size(glyphSize * 0.6f, glyphSize * 0.55f), style = androidx.compose.ui.graphics.drawscope.Stroke(stroke))
            }
            1 -> {
                drawCircle(color, glyphSize * 0.32f, Offset(left + glyphSize * 0.42f, top + glyphSize * 0.42f), style = androidx.compose.ui.graphics.drawscope.Stroke(stroke))
                drawLine(color, Offset(left + glyphSize * 0.65f, top + glyphSize * 0.65f), Offset(left + glyphSize, top + glyphSize), stroke)
            }
            2 -> {
                repeat(3) { line ->
                    val y = top + glyphSize * (0.2f + line * 0.3f)
                    drawLine(color, Offset(left, y), Offset(left + glyphSize, y), stroke)
                }
            }
            else -> {
                drawCircle(color, glyphSize * 0.25f, Offset(left + glyphSize / 2f, top + glyphSize * 0.28f), style = androidx.compose.ui.graphics.drawscope.Stroke(stroke))
                drawArc(
                    color = color,
                    startAngle = 200f,
                    sweepAngle = 140f,
                    useCenter = false,
                    topLeft = Offset(left, top + glyphSize * 0.45f),
                    size = Size(glyphSize, glyphSize * 0.55f),
                    style = androidx.compose.ui.graphics.drawscope.Stroke(stroke),
                )
            }
        }
    }
}
