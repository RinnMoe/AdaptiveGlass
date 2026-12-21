package moe.rinn.adaptiveglass.sample

import kotlin.test.Test
import kotlin.test.assertEquals

class AppleNavigationHostProbeStateTest {
    @Test
    fun mirrorsHostStateAndForwardsOneIntentPerActivation() {
        val openedRoutes = mutableListOf<String>()
        var popRequests = 0
        var themeRequests = 0
        var rebuildRequests = 0
        var inspectRequests = 0
        val state = AppleNavigationHostProbeState(
            onOpenRoute = { openedRoutes += it },
            onPopRequest = { popRequests += 1 },
            onToggleThemeRequest = { themeRequests += 1 },
            onRebuildRequest = { rebuildRequests += 1 },
            onInspectRequest = {
                inspectRequests += 1
                "summary-$inspectRequests"
            },
        )

        state.updateHostState(
            tabId = "home",
            selectedTabId = "home",
            routeId = "home",
            depth = 0,
            dark = false,
            generation = 1,
            safeTop = 59.0,
            safeBottom = 83.0,
        )
        assertEquals("home", state.tabId)
        assertEquals("home", state.selectedTabId)
        assertEquals("home", state.routeId)
        assertEquals(0, state.depth)
        assertEquals(false, state.dark)
        assertEquals(1, state.generation)
        assertEquals(59.0, state.hostSafeTop)
        assertEquals(83.0, state.hostSafeBottom)

        state.openDetail()
        state.openNestedDetail()
        state.requestPop()
        state.requestThemeToggle()
        state.requestRebuild()
        state.inspectHost()

        assertEquals(listOf("detail", "detail"), openedRoutes)
        assertEquals(1, state.pushTaps)
        assertEquals(1, state.nestedTaps)
        assertEquals(1, state.popTaps)
        assertEquals(1, state.themeTaps)
        assertEquals(1, state.rebuildTaps)
        assertEquals(1, state.inspectTaps)
        assertEquals(1, popRequests)
        assertEquals(1, themeRequests)
        assertEquals(1, rebuildRequests)
        assertEquals(1, inspectRequests)
        assertEquals("summary-1", state.lastInspection)

        state.updateHostState(
            tabId = "gallery",
            selectedTabId = "gallery",
            routeId = "detail",
            depth = 2,
            dark = true,
            generation = 2,
            safeTop = 44.0,
            safeBottom = 49.0,
        )
        assertEquals("gallery", state.tabId)
        assertEquals("detail", state.routeId)
        assertEquals(2, state.depth)
        assertEquals(true, state.dark)
        assertEquals(2, state.generation)
        assertEquals(44.0, state.hostSafeTop)
        assertEquals(49.0, state.hostSafeBottom)
    }
}
