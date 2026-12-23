package moe.rinn.adaptiveglass.consumer

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class AndroidConsumerNavigationStateTest {
    @Test
    fun selectionRecordsHistoryAndRawAcceptedCallbacks() {
        val initial = AndroidConsumerNavigationState()
        val discover = initial.onDestinationClicked(1)
        assertEquals(1, discover.selectedTab)
        assertEquals(listOf(0), discover.history)
        assertEquals(listOf(0, 1, 0, 0), discover.rawTaps)
        assertEquals(listOf(0, 1, 0, 0), discover.acceptedTaps)

        val library = discover.onDestinationClicked(2)
        assertEquals(2, library.selectedTab)
        assertEquals(listOf(0, 1), library.history)
        assertEquals(listOf(0, 1, 1, 0), library.acceptedTaps)
    }

    @Test
    fun repeatedSelectionKeepsSelectionAndHistoryAndRequestsScroll() {
        val selected = AndroidConsumerNavigationState().onDestinationClicked(1)
        val repeated = selected.onDestinationClicked(1)
        assertEquals(1, repeated.selectedTab)
        assertEquals(selected.history, repeated.history)
        assertEquals(1, repeated.reselects)
        assertEquals(1, repeated.reselectSignal)
        assertEquals(listOf(0, 2, 0, 0), repeated.acceptedTaps)
    }

    @Test
    fun disabledDestinationIncrementsOnlyRawCounter() {
        val disabled = AndroidConsumerNavigationState().toggleDisabled()
        assertEquals(2, disabled.disabledTab)
        val clicked = disabled.onDestinationClicked(2)
        assertEquals(disabled.selectedTab, clicked.selectedTab)
        assertEquals(disabled.acceptedTaps, clicked.acceptedTaps)
        assertEquals(disabled.rawTaps.incremented(2), clicked.rawTaps)
        val enabled = clicked.toggleDisabled()
        val recovered = enabled.onDestinationClicked(2)
        assertEquals(2, recovered.selectedTab)
        assertEquals(listOf(0, 0, 1, 0), recovered.acceptedTaps)
    }

    @Test
    fun detailStackIsOwnedPerTabAndSwitchingTabsPreservesIt() {
        val detail = AndroidConsumerNavigationState().pushDetail().pushDetail()
        assertEquals(listOf("home", "detail", "detail"), detail.currentStack)
        assertEquals(2, detail.depth)
        val gallery = detail.onDestinationClicked(1)
        assertEquals(listOf("home", "detail", "detail"), gallery.stacks[0])
        assertEquals(listOf("discover"), gallery.stacks[1])
        val home = gallery.onDestinationClicked(0)
        assertEquals(2, home.depth)
        assertEquals(listOf("home", "detail", "detail"), home.currentStack)
    }

    @Test
    fun backPopsDetailThenReturnsToPreviousTab() {
        val pushed = AndroidConsumerNavigationState()
            .onDestinationClicked(1)
            .pushDetail()
            .onDestinationClicked(2)
        val restoredDiscover = pushed.onBack()
        assertEquals(1, restoredDiscover.selectedTab)
        assertEquals(1, restoredDiscover.depth)
        assertEquals(listOf(0), restoredDiscover.history)
        assertEquals(1, restoredDiscover.backPresses)
        val popped = restoredDiscover.onBack()
        assertEquals(1, popped.selectedTab)
        assertEquals(0, popped.depth)
        assertEquals(2, popped.backPresses)
        val restoredTab = popped.onBack()
        assertEquals(0, restoredTab.selectedTab)
        assertEquals(0, restoredTab.depth)
        assertEquals(
            listOf(listOf("home"), listOf("discover", "detail"), listOf("library"), listOf("profile")),
            restoredDiscover.stacks,
        )
        assertEquals(emptyList(), restoredTab.history)
        assertEquals(3, restoredTab.backPresses)
    }

    @Test
    fun rootBackWithEmptyHistoryIsNoOp() {
        val initial = AndroidConsumerNavigationState()
        assertFalse(initial.canGoBack)
        assertEquals(initial, initial.onBack())
    }

    @Test
    fun togglesChangeConsumerOwnedConfiguration() {
        val toggled = AndroidConsumerNavigationState()
            .toggleDark()
            .toggleLayout()
            .toggleRtl()
            .toggleHost()
        assertTrue(toggled.dark)
        assertEquals(ConsumerNavigationLayout.Floating, toggled.layout)
        assertTrue(toggled.rtl)
        assertFalse(toggled.useGlassHost)
    }

    @Test
    fun saveableEncodingRoundTripsCompleteHostState() {
        val state = AndroidConsumerNavigationState()
            .onDestinationClicked(1)
            .pushDetail()
            .toggleDark()
            .toggleDisabled()
            .toggleLayout()
            .toggleRtl()
            .toggleHost()
            .onDestinationClicked(2)
            .onDestinationClicked(2)
        val decoded = AndroidConsumerNavigationState.decode(state.encode())
        assertEquals(state, decoded)
        assertEquals(state.countsSummary(), decoded.countsSummary())
        assertEquals(state.stackSummary(), decoded.stackSummary())
    }

    @Test
    fun malformedSavedStateFallsBackToInitialState() {
        val initial = AndroidConsumerNavigationState()
        for (value in listOf(
            "",
            "not|enough",
            "9|,|home/discover/;discover;library;profile||false|Material|false|true|0,0,0,0|0,0,0,0|0|0|0",
            "0|0|invalid;discover;library;profile||false|Material|false|true|0,0,0,0|0,0,0,0|0|0|0",
            "0||home/detail;discover;library;profile|9|false|Material|false|true|0,0,0,0|0,0,0,0|0|0|0",
            "0||home;discover;library;profile|2|false|Material|false|true|0,0,0|0,0,0,0|0|0|0",
        )) {
            assertEquals(initial, AndroidConsumerNavigationState.decode(value), value)
        }
    }
}

private fun List<Int>.incremented(index: Int): List<Int> =
    mapIndexed { position, value -> if (position == index) value + 1 else value }
