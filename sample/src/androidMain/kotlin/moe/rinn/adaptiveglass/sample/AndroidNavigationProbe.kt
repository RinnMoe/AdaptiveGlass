@file:OptIn(
    ExperimentalAdaptiveGlassApi::class,
    ExperimentalLayoutApi::class,
)
@file:Suppress("DEPRECATION")

package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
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
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.only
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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.activity.compose.BackHandler
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.LayoutDirection
import kotlinx.coroutines.launch
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassNavigationBar
import moe.rinn.adaptiveglass.material3.GlassNavigationItem
import moe.rinn.adaptiveglass.material3.GlassNavigationLayout
import moe.rinn.adaptiveglass.platformGlassMaterial
import kotlin.math.roundToInt

private data class NavigationProbeDestination(val label: String, val accessibleName: String)

private val probeDestinations = listOf(
    NavigationProbeDestination("Home", "Home destination"),
    NavigationProbeDestination("Discover", "Discover destination"),
    NavigationProbeDestination("Reading list", "Reading list destination"),
    NavigationProbeDestination("Profile", "Profile destination"),
)

private val navigationProbeStateSaver: Saver<AndroidNavigationProbeState, String> = Saver(
    save = { it.encode() },
    restore = { AndroidNavigationProbeState.decode(it) },
)

/**
 * Standalone Android-only navigation probe.
 *
 * It is deliberately not a router: [AndroidNavigationProbeState] is the host's tiny navigation
 * model, including a flat back stack and separate raw/settled callback counters. Selecting a
 * destination is a host state change; selecting the current destination again is accepted by
 * the host and scrolls this probe's content to the top; system Back pops the host's own stack.
 *
 * [useBackdrop] lets a caller omit [GlassControlsBackdrop] to observe the upstream no-theme
 * behavior with a matching [GlassHost.AndroidBackdrop]. Pass [GlassHost.None] or
 * [GlassHost.UIKitOverlay] to exercise the component's non-glass Material 3 host fallback.
 * [floating] selects the floating capsule instead of the original bottom Material bar for the
 * same host state and raw/accepted callback counters.
 * [mixedEnabled] is a minimal adapter-contract probe: while its local "mixed" switch is on,
 * only destination 1 is disabled and the ordinary enable toggle becomes an
 * "Enable all items"/"Restore mixed items" switch. [rtl] overrides this probe's composition
 * layout direction to RTL for targeted mirrored-coordinate verification without changing the
 * device locale. Both are verification-only flags, not production navigation features.
 */
@Composable
public fun AndroidNavigationProbe(
    host: GlassHost,
    useBackdrop: Boolean = true,
    onDarkChanged: ((Boolean) -> Unit)? = null,
    onRequestRecreate: (() -> Unit)? = null,
    onLog: ((String) -> Unit)? = null,
    floating: Boolean = false,
    mixedEnabled: Boolean = false,
    rtl: Boolean = false,
) {
    var state by rememberSaveable(stateSaver = navigationProbeStateSaver) {
        mutableStateOf(AndroidNavigationProbeState())
    }
    var mixedDisabled by rememberSaveable(mixedEnabled) { mutableStateOf(mixedEnabled) }
    val mixedLabel = when {
        !mixedEnabled -> "off"
        mixedDisabled -> "partial"
        else -> "restored"
    }
    val scrollState = rememberScrollState()
    val scope = rememberCoroutineScope()
    val scheme = if (state.dark) darkColorScheme() else lightColorScheme()
    val platform = platformGlassMaterial()
    val material = glassMaterialFor(host)
    val layout = if (floating) GlassNavigationLayout.Floating else GlassNavigationLayout.Material

    SideEffect {
        onDarkChanged?.invoke(state.dark)
        onLog?.invoke(
            "state platform=$platform host=${host.name} actual=${material.name} " +
                "selected=${state.selected} history=${state.historySummary()} dark=${state.dark} " +
                "enabled=${state.enabled} phase=${state.backdropPhase} ${state.countsSummary()} " +
                "layout=${layout.name} mixed=$mixedLabel",
        )
    }
    LaunchedEffect(scrollState, onLog) {
        snapshotFlow { scrollState.value }.collect { value -> onLog?.invoke("scroll $value") }
    }
    BackHandler(enabled = state.history.isNotEmpty()) { state = state.onBackPressed() }

    val selectDestination: (Int) -> Unit = { index ->
        val accepted = state.enabled
        state = state.onItemClicked(index)
        if (accepted) scope.launch { scrollState.scrollTo(0) }
    }

    val resolvedLayoutDirection = if (rtl) LayoutDirection.Rtl else LocalLayoutDirection.current
    CompositionLocalProvider(LocalLayoutDirection provides resolvedLayoutDirection) {
        MaterialTheme(colorScheme = scheme) {
            val probeContent: @Composable () -> Unit = {
                NavigationProbeScaffold(
                    state = state,
                    host = host,
                    platform = platform,
                    material = material,
                    layout = layout,
                    onSelect = selectDestination,
                    onToggleEnabled = { state = state.toggleEnabled() },
                    mixedEnabled = mixedEnabled,
                    mixedDisabled = mixedDisabled,
                    onToggleMixed = { mixedDisabled = !mixedDisabled },
                    onToggleDark = { state = state.toggleDark() },
                    onShiftBackdrop = { state = state.shiftBackdrop() },
                    onBack = { state = state.onBackPressed() },
                    onRecreate = onRequestRecreate,
                    scrollState = scrollState,
                    onLog = onLog,
                )
            }
            if (useBackdrop) {
                GlassControlsBackdrop(background = scheme.surface, dark = state.dark) {
                    probeContent()
                }
            } else {
                probeContent()
            }
        }
    }
}

@Composable
private fun NavigationProbeScaffold(
    state: AndroidNavigationProbeState,
    host: GlassHost,
    platform: moe.rinn.adaptiveglass.GlassMaterial,
    material: moe.rinn.adaptiveglass.GlassMaterial,
    layout: GlassNavigationLayout,
    onSelect: (Int) -> Unit,
    onToggleEnabled: () -> Unit,
    mixedEnabled: Boolean,
    mixedDisabled: Boolean,
    onToggleMixed: () -> Unit,
    onToggleDark: () -> Unit,
    onShiftBackdrop: () -> Unit,
    onBack: () -> Unit,
    onRecreate: (() -> Unit)?,
    scrollState: androidx.compose.foundation.ScrollState,
    onLog: ((String) -> Unit)?,
) {
    val density = LocalDensity.current
    val layoutDirection = LocalLayoutDirection.current
    val statusTop = WindowInsets.statusBars.getTop(density)
    val navigation = WindowInsets.navigationBars
    val safe = WindowInsets.safeDrawing
    val insetsDescription = "insets statusTop=$statusTop " +
        "navLeft=${navigation.getLeft(density, layoutDirection)} navRight=${navigation.getRight(density, layoutDirection)} " +
        "navBottom=${navigation.getBottom(density)} " +
        "safeLeft=${safe.getLeft(density, layoutDirection)} safeTop=${safe.getTop(density)} " +
        "safeRight=${safe.getRight(density, layoutDirection)} safeBottom=${safe.getBottom(density)}"
    LaunchedEffect(insetsDescription, onLog) { onLog?.invoke(insetsDescription) }

    Box(Modifier.fillMaxSize().logWindowRect("window", onLog)) {
        ProbeBackdrop(dark = state.dark, phase = state.backdropPhase)
        Scaffold(
            modifier = Modifier.fillMaxSize(),
            containerColor = Color.Transparent,
            contentColor = MaterialTheme.colorScheme.onSurface,
            bottomBar = {
                val items = probeDestinations.mapIndexed { index, destination ->
                    GlassNavigationItem(
                        icon = { ProbeDestinationIcon(index) },
                        label = destination.label,
                        contentDescription = destination.accessibleName,
                        selected = state.selected == index,
                        enabled = if (mixedEnabled && mixedDisabled) index != 1 else state.enabled,
                        onClick = { onSelect(index) },
                    )
                }
                if (layout == GlassNavigationLayout.Floating) {
                    GlassNavigationBar(
                        host = host,
                        items = items,
                        layout = layout,
                        modifier = Modifier.logWindowRect("bar", onLog),
                    )
                } else {
                    GlassNavigationBar(
                        host = host,
                        items = items,
                        modifier = Modifier.logWindowRect("bar", onLog),
                    )
                }
            },
        ) { padding ->
            LogPadding(padding, onLog)
            ProbeContent(
                state = state,
                host = host,
                platform = platform,
                material = material,
                layout = layout,
                padding = padding,
                scrollState = scrollState,
                onToggleEnabled = onToggleEnabled,
                mixedEnabled = mixedEnabled,
                mixedDisabled = mixedDisabled,
                onToggleMixed = onToggleMixed,
                onToggleDark = onToggleDark,
                onShiftBackdrop = onShiftBackdrop,
                onBack = onBack,
                onRecreate = onRecreate,
            )
        }
    }
}

@Composable
private fun LogPadding(padding: PaddingValues, onLog: ((String) -> Unit)?) {
    val density = LocalDensity.current
    val layoutDirection = LocalLayoutDirection.current
    val start = with(density) { padding.calculateLeftPadding(layoutDirection).toPx() }
    val top = with(density) { padding.calculateTopPadding().toPx() }
    val end = with(density) { padding.calculateRightPadding(layoutDirection).toPx() }
    val bottom = with(density) { padding.calculateBottomPadding().toPx() }
    val description = "padding start=${start.roundToInt()} top=${top.roundToInt()} " +
        "end=${end.roundToInt()} bottom=${bottom.roundToInt()}"
    LaunchedEffect(description, onLog) { onLog?.invoke(description) }
}

@Composable
private fun ProbeContent(
    state: AndroidNavigationProbeState,
    host: GlassHost,
    platform: moe.rinn.adaptiveglass.GlassMaterial,
    material: moe.rinn.adaptiveglass.GlassMaterial,
    layout: GlassNavigationLayout,
    padding: PaddingValues,
    scrollState: androidx.compose.foundation.ScrollState,
    onToggleEnabled: () -> Unit,
    mixedEnabled: Boolean,
    mixedDisabled: Boolean,
    onToggleMixed: () -> Unit,
    onToggleDark: () -> Unit,
    onShiftBackdrop: () -> Unit,
    onBack: () -> Unit,
    onRecreate: (() -> Unit)?,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(scrollState)
            .padding(padding)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(
            text = "Android navigation probe",
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.SemiBold,
        )
        Text("Host-owned navigation state · no router", style = MaterialTheme.typography.bodyMedium)
        Text("Selected: ${probeDestinations[state.selected].label}", style = MaterialTheme.typography.titleMedium)
        Text("History: ${state.historySummary()}", style = MaterialTheme.typography.bodyMedium)
        Text(state.countsSummary(), style = MaterialTheme.typography.bodyMedium)
        Text(
            "host=${host.name} · actual=${material.name} · platform=${platform.name}" +
                " · phase=${state.backdropPhase} · enabled=${state.enabled} · layout=${layout.name}" +
                if (mixedEnabled) " · mixed=${if (mixedDisabled) "partial" else "restored"}" else "",
            style = MaterialTheme.typography.bodySmall,
        )
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            OutlinedButton(onClick = onToggleDark) { Text("Switch theme") }
            if (mixedEnabled) {
                OutlinedButton(onClick = onToggleMixed) {
                    Text(if (mixedDisabled) "Enable all items" else "Restore mixed items")
                }
            } else {
                OutlinedButton(onClick = onToggleEnabled) {
                    Text(if (state.enabled) "Disable navigation" else "Enable navigation")
                }
            }
            OutlinedButton(onClick = onShiftBackdrop) { Text("Shift backdrop") }
            OutlinedButton(onClick = onBack, enabled = state.history.isNotEmpty()) { Text("Back") }
            if (onRecreate != null) {
                OutlinedButton(onClick = onRecreate) { Text("Recreate") }
            }
        }
        Spacer(Modifier.height(4.dp))
        repeat(28) { index ->
            Row(
                Modifier
                    .fillMaxWidth()
                    .background(
                        if (state.dark) Color.Black.copy(alpha = 0.22f) else Color.White.copy(alpha = 0.30f),
                        RoundedCornerShape(12.dp),
                    )
                    .padding(horizontal = 12.dp, vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Content row ${index + 1} · ${probeDestinations[state.selected].label}",
                    style = MaterialTheme.typography.bodyLarge,
                    maxLines = 2,
                    textAlign = TextAlign.Start,
                )
            }
        }
    }
}

@Composable
private fun ProbeBackdrop(dark: Boolean, phase: Int) {
    Canvas(Modifier.fillMaxSize().clipToBounds()) {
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
        val shift = (phase.mod(4)) * stripe / 2f
        var x = -stripe * 2 + shift
        var band = 0
        while (x < size.width + stripe) {
            drawRect(
                color = palette[band.mod(palette.size)],
                topLeft = Offset(x, 0f),
                size = Size(stripe + 1f, size.height),
            )
            x += stripe
            band++
        }
        val line = 26.dp.toPx()
        var y = line / 2f
        while (y < size.height) {
            drawLine(
                color = if (dark) Color.Black.copy(alpha = 0.32f) else Color.White.copy(alpha = 0.42f),
                start = Offset(0f, y),
                end = Offset(size.width, y),
                strokeWidth = 2.dp.toPx(),
            )
            y += line
        }
    }
}

@Composable
private fun ProbeDestinationIcon(index: Int) {
    val color = MaterialTheme.colorScheme.onSurface
    val iconColor = androidx.compose.material3.LocalContentColor.current
    Canvas(Modifier.size(24.dp)) {
        val stroke = 2.dp.toPx()
        val ink = if (iconColor == Color.Unspecified) color else iconColor
        when (index) {
            0 -> {
                drawLine(ink, Offset(size.width * 0.12f, size.height * 0.48f), Offset(size.width * 0.5f, size.height * 0.14f), stroke, StrokeCap.Round)
                drawLine(ink, Offset(size.width * 0.5f, size.height * 0.14f), Offset(size.width * 0.88f, size.height * 0.48f), stroke, StrokeCap.Round)
                drawLine(ink, Offset(size.width * 0.25f, size.height * 0.46f), Offset(size.width * 0.25f, size.height * 0.86f), stroke, StrokeCap.Round)
                drawLine(ink, Offset(size.width * 0.75f, size.height * 0.46f), Offset(size.width * 0.75f, size.height * 0.86f), stroke, StrokeCap.Round)
                drawLine(ink, Offset(size.width * 0.25f, size.height * 0.86f), Offset(size.width * 0.75f, size.height * 0.86f), stroke, StrokeCap.Round)
            }
            1 -> {
                drawCircle(ink, radius = size.minDimension * 0.28f, center = Offset(size.width * 0.43f, size.height * 0.43f), style = Stroke(stroke))
                drawLine(ink, Offset(size.width * 0.63f, size.height * 0.63f), Offset(size.width * 0.86f, size.height * 0.86f), stroke, StrokeCap.Round)
            }
            2 -> {
                repeat(3) { line ->
                    val y = size.height * (0.25f + line * 0.25f)
                    drawLine(ink, Offset(size.width * 0.18f, y), Offset(size.width * 0.82f, y), stroke, StrokeCap.Round)
                }
            }
            else -> {
                drawCircle(ink, radius = size.minDimension * 0.21f, center = Offset(size.width * 0.5f, size.height * 0.3f), style = Stroke(stroke))
                drawArc(
                    color = ink,
                    startAngle = 200f,
                    sweepAngle = 140f,
                    useCenter = false,
                    topLeft = Offset(size.width * 0.18f, size.height * 0.5f),
                    size = Size(size.width * 0.64f, size.height * 0.55f),
                    style = Stroke(stroke, cap = StrokeCap.Round),
                )
            }
        }
    }
}

private fun Modifier.logWindowRect(name: String, onLog: ((String) -> Unit)?): Modifier =
    onGloballyPositioned { coordinates: LayoutCoordinates ->
        val bounds = coordinates.boundsInWindow()
        onLog?.invoke(
            "rect $name ${bounds.left.roundToInt()} ${bounds.top.roundToInt()} " +
                "${bounds.right.roundToInt()} ${bounds.bottom.roundToInt()}",
        )
    }
