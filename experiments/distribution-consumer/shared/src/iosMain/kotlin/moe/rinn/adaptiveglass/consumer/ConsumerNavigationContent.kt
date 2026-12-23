package moe.rinn.adaptiveglass.consumer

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
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.ComposeUIViewController
import kotlin.math.roundToInt
import kotlin.native.runtime.GC
import kotlin.native.runtime.NativeRuntimeApi
import platform.UIKit.UIViewController

/**
 * Host-facing wrapper for one Compose screen in the independent Apple consumer.
 *
 * The Swift UIKit host owns tab selection, navigation stacks, transitions and appearance.
 * This holder only mirrors the read-only snapshot and forwards explicit Compose intents.
 */
class ConsumerNavigationContent internal constructor(
    private val state: ConsumerNavigationContentState,
    val viewController: UIViewController,
) {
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
        state.updateHostState(
            tabId = tabId,
            selectedTabId = selectedTabId,
            routeId = routeId,
            depth = depth,
            dark = dark,
            generation = generation,
            safeTop = safeTop,
            safeBottom = safeBottom,
        )
    }
}

fun consumerNavigationContent(
    onOpenRoute: (String) -> Unit,
    onPopRequest: () -> Unit,
    onToggleThemeRequest: () -> Unit,
    onRebuildRequest: () -> Unit,
    onInspectRequest: () -> String,
): ConsumerNavigationContent {
    val state = ConsumerNavigationContentState(
        onOpenRoute = onOpenRoute,
        onPopRequest = onPopRequest,
        onToggleThemeRequest = onToggleThemeRequest,
        onRebuildRequest = onRebuildRequest,
        onInspectRequest = onInspectRequest,
    )
    val controller = ComposeUIViewController { ConsumerNavigationScreen(state) }
    return ConsumerNavigationContent(state, controller)
}

/**
 * Consumer-only diagnostic collection helper. The test calls this before asking the Swift host
 * to reap its weak references; it is not a production cleanup or leak-proof mechanism.
 */
@OptIn(NativeRuntimeApi::class)
fun collectConsumerNavigationProbeGarbageForInspection() {
    GC.collect()
}

internal class ConsumerNavigationContentState(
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

    var openTaps by mutableIntStateOf(0)
        private set
    var nestedTaps by mutableIntStateOf(0)
        private set
    var popTaps by mutableIntStateOf(0)
        private set
    var themeTaps by mutableIntStateOf(0)
        private set
    var rebuildTaps by mutableIntStateOf(0)
        private set
    var inspectTaps by mutableIntStateOf(0)
        private set
    var contentTaps by mutableIntStateOf(0)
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
        openTaps += 1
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

    fun tapComposeContent() {
        contentTaps += 1
    }
}

@Composable
internal fun ConsumerNavigationScreen(state: ConsumerNavigationContentState) {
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
                Text("Consumer native navigation", style = MaterialTheme.typography.titleLarge)
                Text(
                    "Host: tab=${state.tabId} selected=${state.selectedTabId} " +
                        "route=${state.routeId} depth=${state.depth} " +
                        "theme=${if (dark) "dark" else "light"} generation=${state.generation}",
                )
                Text(
                    "Safe area: host top=${state.hostSafeTop.roundToInt()} " +
                        "bottom=${state.hostSafeBottom.roundToInt()} " +
                        "Compose top=$composeTop bottom=$composeBottom",
                )
                Text(
                    "Host intents: open=${state.openTaps} nested=${state.nestedTaps} " +
                        "pop=${state.popTaps} theme=${state.themeTaps} " +
                        "rebuild=${state.rebuildTaps} inspect=${state.inspectTaps}",
                )
                Text("Content taps: ${state.contentTaps}")
                Button(onClick = state::tapComposeContent) { Text("Compose tap") }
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
