package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.safeDrawingPadding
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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt

/**
 * Mirrors the Apple-native navigation host state into Compose content.
 *
 * The host (a UITabBarController inside a UINavigationController stack per tab)
 * remains the source of truth. This object only stores a display copy and
 * forwards explicit user intents back through the supplied callback closures.
 */
internal class AppleNavigationHostProbeState(
    private val onOpenRoute: (String) -> Unit,
    private val onPopRequest: () -> Unit,
    private val onToggleThemeRequest: () -> Unit,
    private val onRebuildRequest: () -> Unit,
    private val onInspectRequest: () -> String,
) {
    var tabId by mutableStateOf("pending")
        private set
    var selectedTabId by mutableStateOf("pending")
        private set
    var routeId by mutableStateOf("pending")
        private set
    var depth by mutableStateOf(0)
        private set
    var dark by mutableStateOf(false)
        private set
    var generation by mutableStateOf(0)
        private set
    var hostSafeTop by mutableStateOf(0.0)
        private set
    var hostSafeBottom by mutableStateOf(0.0)
        private set

    var pushTaps by mutableStateOf(0)
        private set
    var nestedTaps by mutableStateOf(0)
        private set
    var popTaps by mutableStateOf(0)
        private set
    var themeTaps by mutableStateOf(0)
        private set
    var rebuildTaps by mutableStateOf(0)
        private set
    var inspectTaps by mutableStateOf(0)
        private set
    var lastInspection by mutableStateOf("not inspected")
        private set

    fun updateHostState(
        tabId: String,
        selectedTabId: String,
        routeId: String,
        depth: Int,
        dark: Boolean,
        generation: Int,
        safeTop: Double,
        safeBottom: Double,
    ) {
        this.tabId = tabId
        this.selectedTabId = selectedTabId
        this.routeId = routeId
        this.depth = depth
        this.dark = dark
        this.generation = generation
        this.hostSafeTop = safeTop
        this.hostSafeBottom = safeBottom
    }

    fun openDetail() {
        pushTaps += 1
        onOpenRoute("detail")
    }

    fun openNestedDetail() {
        nestedTaps += 1
        onOpenRoute("detail")
    }

    fun requestPop() {
        popTaps += 1
        onPopRequest()
    }

    fun requestThemeToggle() {
        themeTaps += 1
        onToggleThemeRequest()
    }

    fun requestRebuild() {
        rebuildTaps += 1
        onRebuildRequest()
    }

    fun inspectHost() {
        inspectTaps += 1
        lastInspection = onInspectRequest()
    }
}

@Composable
internal fun AppleNavigationHostProbeScreen(state: AppleNavigationHostProbeState) {
    val dark = state.dark
    MaterialTheme(colorScheme = if (dark) darkColorScheme() else lightColorScheme()) {
        val safeDrawing = WindowInsets.safeDrawing.asPaddingValues()
        val composeTop = safeDrawing.calculateTopPadding().value.roundToInt()
        val composeBottom = safeDrawing.calculateBottomPadding().value.roundToInt()
        Surface(
            modifier = Modifier.fillMaxSize(),
            color = MaterialTheme.colorScheme.background,
        ) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .safeDrawingPadding()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 14.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Text("Apple native navigation", style = MaterialTheme.typography.titleLarge)
                Text(
                    "Host: tab=${state.tabId} selected=${state.selectedTabId} route=${state.routeId} " +
                        "depth=${state.depth} theme=${if (dark) "dark" else "light"} generation=${state.generation}",
                )
                Text(
                    "Safe area: host top=${state.hostSafeTop.roundToInt()} " +
                        "bottom=${state.hostSafeBottom.roundToInt()} Compose top=$composeTop bottom=$composeBottom",
                )
                Text(
                    "Raw taps: push=${state.pushTaps} nested=${state.nestedTaps} pop=${state.popTaps} " +
                        "theme=${state.themeTaps} rebuild=${state.rebuildTaps} inspect=${state.inspectTaps}",
                )
                Button(onClick = state::openDetail) { Text("Open detail") }
                if (state.depth > 0) {
                    Button(onClick = state::openNestedDetail) { Text("Open nested detail") }
                    Button(onClick = state::requestPop) { Text("Pop via host") }
                }
                Button(onClick = state::requestThemeToggle) { Text("Toggle theme") }
                Button(onClick = state::requestRebuild) { Text("Rebuild host") }
                Button(onClick = state::inspectHost) { Text("Inspect native host") }
                Text("Native: ${state.lastInspection}")
            }
        }
    }
}
