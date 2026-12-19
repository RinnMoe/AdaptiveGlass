package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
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
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.GlassBackdrop
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.GlassMaterial
import moe.rinn.adaptiveglass.glassMaterialFor
import moe.rinn.adaptiveglass.material3.GlassContainer
import moe.rinn.adaptiveglass.material3.GlassSurface

private enum class ProbeLayout(val title: String) {
    Adjacent("Adjacent"),
    Overlap("Overlap"),
    Separated("Separated"),
}

private val probeStripeColors = listOf(
    Color(0xFF254CFF), Color(0xFFFFCB30), Color(0xFF00DDB2), Color(0xFFFF315B),
)

private fun containerDescription(material: GlassMaterial): String = when (material) {
    GlassMaterial.AndroidAgsl, GlassMaterial.AppleLiquidGlass -> "native fusion"
    GlassMaterial.AndroidVisualFallback, GlassMaterial.AppleSystemMaterial -> "fallback surfaces, no fusion"
    GlassMaterial.Unavailable -> "unavailable"
}

@OptIn(ExperimentalAdaptiveGlassApi::class, ExperimentalLayoutApi::class)
@Composable
public fun GlassContainerProbe(host: GlassHost, inspectNative: (() -> String)? = null) {
    var phase by remember { mutableStateOf(false) }
    var layout by remember { mutableStateOf(ProbeLayout.Adjacent) }
    var enlarged by remember { mutableStateOf(false) }
    var clipped by remember { mutableStateOf(false) }
    var standalone by remember { mutableStateOf(false) }
    var visible by remember { mutableStateOf(true) }
    var taps by remember { mutableIntStateOf(0) }
    var nativeDetails by remember { mutableStateOf("") }
    var slid by remember { mutableStateOf(false) }
    val backdropScroll = rememberScrollState()
    val coroutineScope = rememberCoroutineScope()
    val slidePixels = with(LocalDensity.current) { 84.dp.roundToPx() }
    val pageScroll = rememberScrollState()
    val dark = isSystemInDarkTheme()
    val material = glassMaterialFor(host)
    val stageHeight = 176.dp
    val itemWidth = if (enlarged) 124.dp else 96.dp
    val itemHeight = if (enlarged) 72.dp else 60.dp
    val leftX = if (enlarged) 16.dp else 24.dp
    val rightX = if (enlarged) {
        when (layout) {
            ProbeLayout.Adjacent -> 146.dp
            ProbeLayout.Overlap -> 106.dp
            ProbeLayout.Separated -> 184.dp
        }
    } else {
        when (layout) {
            ProbeLayout.Adjacent -> 126.dp
            ProbeLayout.Overlap -> 90.dp
            ProbeLayout.Separated -> 176.dp
        }
    }
    val topY = if (enlarged) 12.dp else 18.dp

    MaterialTheme(colorScheme = if (dark) darkColorScheme() else lightColorScheme()) {
        Surface(Modifier.fillMaxSize()) {
            Column(
                Modifier.safeDrawingPadding().verticalScroll(pageScroll).padding(horizontal = 12.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Text("Glass container probe", style = MaterialTheme.typography.titleLarge)
                Text("Path: $material", style = MaterialTheme.typography.bodyMedium)
                Text("Container: ${containerDescription(material)}", style = MaterialTheme.typography.bodyMedium)

                GlassBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
                    Box(Modifier.fillMaxWidth().height(stageHeight).clipToBounds()) {
                        Box(Modifier.matchParentSize().horizontalScroll(backdropScroll)) {
                            Canvas(Modifier.width(900.dp).height(stageHeight)) {
                                val stripe = 36.dp.toPx()
                                val divider = 2.dp.toPx()
                                val count = (size.width / stripe).toInt() + 2
                                for (index in 0..count) {
                                    val colorIndex = (index + if (phase) 1 else 0).mod(probeStripeColors.size)
                                    val x = index * stripe
                                    drawRect(probeStripeColors[colorIndex], Offset(x, 0f), Size(stripe, size.height))
                                    drawRect(Color.White.copy(alpha = 0.88f), Offset(x, 0f), Size(divider, size.height))
                                }
                                val rows = 6
                                for (row in 1 until rows) {
                                    val y = size.height * row / rows
                                    drawLine(
                                        Color.Black.copy(alpha = 0.28f),
                                        Offset(0f, y),
                                        Offset(size.width, y),
                                        1.dp.toPx(),
                                    )
                                }
                            }
                        }
                        Box(
                            Modifier.matchParentSize()
                                .testTag("container.backdrop")
                                .semantics { contentDescription = "Container backdrop" }
                                .clickable(role = Role.Button) { taps++ },
                        )
                        StageViewport(stageHeight, clipped) {
                            if (visible) {
                                if (standalone) {
                                    ContainerItems(host, itemWidth, itemHeight, leftX, rightX, topY)
                                } else {
                                    GlassContainer(host, spacing = 28.dp) {
                                        ContainerItems(host, itemWidth, itemHeight, leftX, rightX, topY)
                                    }
                                }
                            }
                        }
                    }
                }

                FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    TextButton(onClick = { phase = !phase }) { Text("Shift backdrop") }
                    TextButton(onClick = {
                        val next = !slid
                        slid = next
                        coroutineScope.launch {
                            backdropScroll.animateScrollTo(if (next) slidePixels else 0)
                        }
                    }) {
                        Text(if (slid) "Backdrop start" else "Slide backdrop")
                    }
                    if (inspectNative != null) {
                        TextButton(onClick = { nativeDetails = inspectNative() }) { Text("Inspect native container") }
                    }
                }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    for (option in ProbeLayout.entries) {
                        TextButton(onClick = { layout = option }) { Text(option.title) }
                    }
                }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    TextButton(onClick = { enlarged = !enlarged }) { Text(if (enlarged) "Shrink" else "Enlarge") }
                    TextButton(onClick = { clipped = !clipped }) { Text(if (clipped) "Unclip edges" else "Clip edges") }
                    TextButton(onClick = { standalone = !standalone }) {
                        Text(if (standalone) "Grouped" else "Standalone")
                    }
                    TextButton(onClick = { visible = !visible }) { Text(if (visible) "Remove glass" else "Restore glass") }
                }

                Text("Layout: ${layout.title}", style = MaterialTheme.typography.bodySmall)
                Text("Rendering: ${if (standalone) "standalone" else "GlassContainer"}", style = MaterialTheme.typography.bodySmall)
                Text("Glass: ${if (visible) "shown" else "removed"}", style = MaterialTheme.typography.bodySmall)
                Text("Size: ${if (enlarged) "large" else "compact"}", style = MaterialTheme.typography.bodySmall)
                Text("Clip: ${if (clipped) "on" else "off"}", style = MaterialTheme.typography.bodySmall)
                Text("Backdrop taps: $taps", style = MaterialTheme.typography.bodySmall)
                Text("Backdrop scroll: ${backdropScroll.value}", style = MaterialTheme.typography.bodySmall)
                if (nativeDetails.isNotEmpty()) {
                    Text(nativeDetails, style = MaterialTheme.typography.bodySmall)
                }
                Spacer(Modifier.height(360.dp))
                Text("Scroll marker: RIN-50 container probe", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
private fun BoxScope.StageViewport(
    stageHeight: Dp,
    clipped: Boolean,
    content: @Composable () -> Unit,
) {
    val stageHeightPx = with(LocalDensity.current) { stageHeight.roundToPx() }
    Layout(
        content = {
            Box(Modifier.fillMaxWidth().height(stageHeight), contentAlignment = Alignment.Center) {
                content()
            }
        },
        modifier = Modifier.align(Alignment.TopCenter)
            .fillMaxWidth()
            .height(if (clipped) 78.dp else stageHeight)
            .clipToBounds(),
    ) { measurables, constraints ->
        val placeable = measurables.first().measure(Constraints.fixed(constraints.maxWidth, stageHeightPx))
        layout(constraints.maxWidth, constraints.maxHeight) {
            placeable.placeRelative(0, 0)
        }
    }
}

@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
private fun ContainerItems(
    host: GlassHost,
    width: Dp,
    height: Dp,
    leftX: Dp,
    rightX: Dp,
    topY: Dp,
) {
    Box(Modifier.size(320.dp, 96.dp)) {
        GlassSurface(
            host = host,
            modifier = Modifier.align(Alignment.TopStart).offset(x = leftX, y = topY).size(width, height),
        )
        GlassSurface(
            host = host,
            modifier = Modifier.align(Alignment.TopStart).offset(x = rightX, y = topY).size(width, height),
        )
    }
}
