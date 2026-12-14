package moe.rinn.adaptiveglass.sample

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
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
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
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
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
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
import moe.rinn.adaptiveglass.platformGlassMaterial

public enum class ProbeTheme(
    public val key: String,
    public val label: String,
    public val isDark: Boolean,
) {
    DefaultLight("default-light", "Default Light", false),
    DefaultDark("default-dark", "Default Dark", true),
    PastelPrimaryDark("pastel-dark", "Pastel Primary Dark", true),
    DeepPrimaryLight("deep-light", "Deep Primary Light", false),
    ;

    public fun next(): ProbeTheme = entries[(ordinal + 1) % entries.size]

    public fun colorScheme(): ColorScheme = when (this) {
        DefaultLight -> lightColorScheme()
        DefaultDark -> darkColorScheme()
        PastelPrimaryDark -> darkColorScheme(
            primary = Color(0xFFA9C7F2),
            onPrimary = Color(0xFF003063),
            primaryContainer = Color(0xFF1F477A),
            onPrimaryContainer = Color(0xFFD6E3FF),
            tertiaryContainer = Color(0xFF4F3E5D),
            errorContainer = Color(0xFF93000A),
            surface = Color(0xFF181A1C),
            onSurface = Color(0xFFE3E2E6),
        )
        DeepPrimaryLight -> lightColorScheme(
            primary = Color(0xFF0A5CAD),
            onPrimary = Color(0xFFFFFFFF),
            primaryContainer = Color(0xFFD6E3FF),
            onPrimaryContainer = Color(0xFF001B3E),
            tertiaryContainer = Color(0xFFEBDDF7),
            errorContainer = Color(0xFFFFDAD6),
            surface = Color(0xFFF7F6FA),
            onSurface = Color(0xFF1A1C1E),
        )
    }

    public companion object {
        public fun fromKey(key: String?): ProbeTheme =
            entries.firstOrNull { it.key == key } ?: DefaultLight
    }
}

public enum class ProbeBackdropMode(
    public val key: String,
    public val label: String,
) {
    Stripes("stripes", "Stripes"),
    SolidLight("solid-light", "Solid Light"),
    SolidDark("solid-dark", "Solid Dark"),
    MidGradient("mid-gradient", "Mid Gradient"),
    Animated("animated", "Animated"),
    ;

    public fun next(): ProbeBackdropMode = entries[(ordinal + 1) % entries.size]

    public companion object {
        public fun fromKey(key: String?): ProbeBackdropMode =
            entries.firstOrNull { it.key == key } ?: Stripes
    }
}

@OptIn(ExperimentalAdaptiveGlassApi::class, ExperimentalLayoutApi::class)
@Composable
public fun HardeningProbe(
    host: GlassHost,
    initialThemeKey: String? = null,
    initialBackdropKey: String? = null,
    initialEnabled: Boolean = true,
    onDarkChanged: ((Boolean) -> Unit)? = null,
    onRequestRecreate: (() -> Unit)? = null,
    onLog: ((String) -> Unit)? = null,
) {
    var theme by remember { mutableStateOf(ProbeTheme.fromKey(initialThemeKey)) }
    var backdropMode by remember { mutableStateOf(ProbeBackdropMode.fromKey(initialBackdropKey)) }
    var enabled by remember { mutableStateOf(initialEnabled) }
    var useNoneHost by remember { mutableStateOf(false) }
    var count by remember { mutableIntStateOf(0) }
    var dropCount by remember { mutableIntStateOf(0) }
    var iconCount by remember { mutableIntStateOf(0) }
    var refCount by remember { mutableIntStateOf(0) }
    var shiftPhase by remember { mutableIntStateOf(0) }

    val activeHost = if (useNoneHost) GlassHost.None else host
    val platformMaterial = platformGlassMaterial()
    val actualMaterial = glassMaterialFor(activeHost)
    val scheme = theme.colorScheme()

    val animProgress = if (backdropMode == ProbeBackdropMode.Animated) {
        val transition = rememberInfiniteTransition(label = "probe-backdrop")
        transition.animateFloat(
            initialValue = 0f,
            targetValue = 1f,
            animationSpec = infiniteRepeatable(tween(1800, easing = LinearEasing), RepeatMode.Reverse),
            label = "probe-shift",
        ).value
    } else {
        shiftPhase * 0.5f
    }

    fun emit(msg: String) {
        onLog?.invoke(msg)
    }

    fun logRect(name: String, coordinates: LayoutCoordinates) {
        val r = coordinates.boundsInWindow()
        emit("rect $name ${r.left.toInt()} ${r.top.toInt()} ${r.right.toInt()} ${r.bottom.toInt()}")
    }

    val primaryHex = scheme.primary.toArgb().toUInt().toString(16).padStart(8, '0')
    val onPrimaryHex = scheme.onPrimary.toArgb().toUInt().toString(16).padStart(8, '0')
    val surfaceHex = scheme.surface.toArgb().toUInt().toString(16).padStart(8, '0')
    val onSurfaceHex = scheme.onSurface.toArgb().toUInt().toString(16).padStart(8, '0')
    val stateLine =
        "state platform=$platformMaterial host=$activeHost actual=$actualMaterial " +
            "theme=${theme.key} dark=${theme.isDark} bg=${backdropMode.key} " +
            "enabled=$enabled counts=$count/$dropCount/$iconCount/$refCount " +
            "primary=$primaryHex onPrimary=$onPrimaryHex surface=$surfaceHex onSurface=$onSurfaceHex"

    SideEffect {
        onDarkChanged?.invoke(theme.isDark)
        emit(stateLine)
    }

    LaunchedEffect(Unit) {
        withFrameNanos { frameNanos ->
            emit("firstFrameNanos=$frameNanos")
        }
    }

    DisposableEffect(Unit) {
        onDispose { emit("disposed") }
    }

    MaterialTheme(colorScheme = scheme) {
        Surface(Modifier.fillMaxSize(), color = scheme.surface) {
            Column(
                modifier = Modifier
                    .safeDrawingPadding()
                    .padding(horizontal = 12.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    "Hardening Probe · ${theme.label}",
                    style = MaterialTheme.typography.titleMedium,
                )
                Card(Modifier.fillMaxWidth()) {
                    Column(
                        Modifier.padding(10.dp),
                        verticalArrangement = Arrangement.spacedBy(2.dp),
                    ) {
                        Text(
                            "$platformMaterial / $actualMaterial · ${backdropMode.label}",
                            style = MaterialTheme.typography.labelMedium,
                        )
                        Text(
                            "Count:$count Drop:$dropCount Icon:$iconCount Ref:$refCount · ${if (enabled) "On" else "Off"}",
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                }

                GlassControlsBackdrop(background = scheme.surface, dark = theme.isDark) {
                    Box(
                        Modifier
                            .fillMaxWidth()
                            .height(264.dp)
                            .onGloballyPositioned { logRect("backdrop", it) },
                    ) {
                        ProbeBackdropCanvas(
                            mode = backdropMode,
                            scheme = scheme,
                            isDark = theme.isDark,
                            shiftFraction = animProgress,
                            modifier = Modifier
                                .matchParentSize()
                                .clipToBounds()
                                .onGloballyPositioned { logRect("canvas", it) },
                        )
                        GlassSurface(
                            host = activeHost,
                            modifier = Modifier
                                .align(Alignment.TopCenter)
                                .padding(top = 12.dp)
                                .size(200.dp, 64.dp)
                                .onGloballyPositioned { logRect("surface", it) },
                        )
                        if (!useNoneHost) {
                            Column(
                                modifier = Modifier
                                    .align(Alignment.BottomCenter)
                                    .padding(bottom = 12.dp),
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                Row(
                                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    GlassButton(
                                        label = "Count",
                                        onClick = { count++ },
                                        modifier = Modifier
                                            .onGloballyPositioned { logRect("count", it) },
                                        enabled = enabled,
                                    )
                                    GlassIconButton(
                                        icon = GlassIcon.Add,
                                        contentDescription = "Add item",
                                        onClick = { iconCount++ },
                                        modifier = Modifier
                                            .onGloballyPositioned { logRect("icon", it) },
                                        enabled = enabled,
                                    )
                                }
                                GlassButton(
                                    label = "Drop",
                                    onClick = { dropCount++ },
                                    modifier = Modifier
                                        .onGloballyPositioned { logRect("drop", it) },
                                    enabled = enabled,
                                    icon = GlassIcon.Drop,
                                )
                            }
                        }
                    }
                }

                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    OutlinedButton(
                        onClick = { theme = theme.next() },
                        modifier = Modifier.onGloballyPositioned { logRect("btnTheme", it) },
                    ) { Text("Theme") }
                    OutlinedButton(
                        onClick = { backdropMode = backdropMode.next() },
                        modifier = Modifier.onGloballyPositioned { logRect("btnBackdrop", it) },
                    ) { Text("Backdrop") }
                    OutlinedButton(
                        onClick = { enabled = !enabled },
                        modifier = Modifier.onGloballyPositioned { logRect("btnEnable", it) },
                    ) { Text("Enable") }
                    OutlinedButton(
                        onClick = { useNoneHost = !useNoneHost },
                        modifier = Modifier.onGloballyPositioned { logRect("btnHost", it) },
                    ) { Text("Host") }
                    OutlinedButton(
                        onClick = { shiftPhase = 1 - shiftPhase },
                        modifier = Modifier.onGloballyPositioned { logRect("btnShift", it) },
                    ) { Text("Shift") }
                    Button(
                        onClick = { refCount++ },
                        enabled = enabled,
                        modifier = Modifier
                            .semantics { contentDescription = "M3 Ref" }
                            .onGloballyPositioned { logRect("btnRef", it) },
                    ) { Text("M3 Ref") }
                    if (onRequestRecreate != null) {
                        OutlinedButton(
                            onClick = onRequestRecreate,
                            modifier = Modifier.onGloballyPositioned { logRect("btnRecreate", it) },
                        ) { Text("Recreate") }
                    }
                }
            }
        }
    }
}

@Composable
private fun ProbeBackdropCanvas(
    mode: ProbeBackdropMode,
    scheme: ColorScheme,
    isDark: Boolean,
    shiftFraction: Float,
    modifier: Modifier,
) {
    Canvas(modifier) {
        when (mode) {
            ProbeBackdropMode.Stripes, ProbeBackdropMode.Animated -> {
                drawRect(scheme.primaryContainer)
                val stripeW = 16.dp.toPx()
                val count = (size.width / stripeW).toInt() + 4
                for (k in -2..count) {
                    val x = stripeW * (k + shiftFraction)
                    drawRect(
                        color = if (k % 2 == 0) scheme.primary else scheme.tertiaryContainer,
                        topLeft = Offset(x, 0f),
                        size = Size(stripeW, size.height),
                    )
                }
                drawCircle(
                    color = scheme.errorContainer,
                    radius = 56.dp.toPx(),
                    center = Offset(size.width * (0.32f + 0.36f * shiftFraction), size.height * 0.52f),
                )
            }
            ProbeBackdropMode.SolidLight -> {
                drawRect(Color.White)
            }
            ProbeBackdropMode.SolidDark -> {
                drawRect(Color(0xFF101214))
            }
            ProbeBackdropMode.MidGradient -> {
                val left = if (isDark) Color(0xFF283548) else Color(0xFF7B8FA6)
                val right = if (isDark) Color(0xFF4A353D) else Color(0xFFB5989E)
                drawRect(Brush.horizontalGradient(listOf(left, right)))
            }
        }
    }
}
