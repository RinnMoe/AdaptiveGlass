package moe.rinn.adaptiveglass.sample

import androidx.compose.ui.window.ComposeUIViewController
import kotlin.native.runtime.GC
import kotlin.native.runtime.NativeRuntimeApi
import platform.UIKit.UIViewController

/**
 * Host-facing wrapper for one Compose Multiplatform screen.
 *
 * The state holder is created in a factory function so that the composition
 * lambda captures only the holder, not this exported wrapper. This keeps the
 * Kotlin/Native object graph free of a controller cycle when a native
 * UINavigationController releases a popped screen.
 */
class AppleNavigationHostContent internal constructor(
    private val state: AppleNavigationHostProbeState,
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

fun appleNavigationHostContent(
    onOpenRoute: (String) -> Unit,
    onPopRequest: () -> Unit,
    onToggleThemeRequest: () -> Unit,
    onRebuildRequest: () -> Unit,
    onInspectRequest: () -> String,
): AppleNavigationHostContent {
    val state = AppleNavigationHostProbeState(
        onOpenRoute = onOpenRoute,
        onPopRequest = onPopRequest,
        onToggleThemeRequest = onToggleThemeRequest,
        onRebuildRequest = onRebuildRequest,
        onInspectRequest = onInspectRequest,
    )
    val controller = ComposeUIViewController { AppleNavigationHostProbeScreen(state) }
    return AppleNavigationHostContent(state, controller)
}

/**
 * Sample-only diagnostic helper. Kotlin/Native objects (including exported
 * ComposeUIViewController instances and their state) are reclaimed only during
 * tracing GC. The inspection action requests a collection before the Swift host
 * reaps its weak route/content references, making release observable in XCTest
 * without claiming that GC timing is a production cleanup mechanism.
 */
@OptIn(NativeRuntimeApi::class)
fun collectAppleNavigationProbeGarbageForInspection() {
    GC.collect()
}
