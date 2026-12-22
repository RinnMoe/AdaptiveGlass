package moe.rinn.adaptiveglass.sample

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertSame
import kotlin.test.assertTrue

class AndroidNavigationProbeStateTest {
    @Test
    fun initialProbeStateIsEmptyAndEnabled() {
        val initial = AndroidNavigationProbeState()
        assertEquals(0, initial.selected)
        assertTrue(initial.history.isEmpty())
        assertTrue(initial.enabled)
        assertFalse(initial.dark)
        assertEquals(List(AndroidNavigationProbeDestinationCount) { 0 }, initial.rawTaps)
        assertEquals(List(AndroidNavigationProbeDestinationCount) { 0 }, initial.acceptedTaps)
        assertEquals("none", initial.historySummary())
        assertEquals("Counts: raw=0,0,0,0 accepted=0,0,0,0 reselect=0 back=0", initial.countsSummary())
    }

    @Test
    fun enabledSelectionCountsRawAndAcceptedAndPushesHostHistory() {
        val moved = AndroidNavigationProbeState().onItemClicked(1).onItemClicked(3)
        assertEquals(3, moved.selected)
        assertEquals(listOf(0, 1), moved.history)
        assertEquals(listOf(0, 1, 0, 1), moved.rawTaps)
        assertEquals(listOf(0, 1, 0, 1), moved.acceptedTaps)
        assertEquals(0, moved.reselects)
        assertEquals(0, moved.backPresses)
    }

    @Test
    fun clickingTheSelectedItemIsAcceptedByTheHostAsReselect() {
        val once = AndroidNavigationProbeState().onItemClicked(2)
        val reselected = once.onItemClicked(2)
        assertEquals(2, reselected.selected)
        assertEquals(listOf(0), reselected.history)
        assertEquals(listOf(0, 0, 2, 0), reselected.rawTaps)
        assertEquals(listOf(0, 0, 2, 0), reselected.acceptedTaps)
        assertEquals(1, reselected.reselects)
    }

    @Test
    fun disabledClickIncrementsOnlyRawCallbackCounter() {
        val before = AndroidNavigationProbeState().onItemClicked(1).toggleEnabled()
        val after = before.onItemClicked(2)
        assertEquals(before.selected, after.selected)
        assertEquals(before.history, after.history)
        assertEquals(before.acceptedTaps, after.acceptedTaps)
        assertEquals(before.reselects, after.reselects)
        assertEquals(before.rawTaps.toMutableList().also { it[2] = it[2] + 1 }, after.rawTaps)
        assertEquals(false, after.enabled)
    }

    @Test
    fun backRestoresOnlyHostOwnedHistoryAndDoesNothingWhenEmpty() {
        val start = AndroidNavigationProbeState()
        assertSame(start, start.onBackPressed())
        val walked = start.onItemClicked(1).onItemClicked(3)
        val firstBack = walked.onBackPressed()
        assertEquals(1, firstBack.selected)
        assertEquals(listOf(0), firstBack.history)
        assertEquals(1, firstBack.backPresses)
        val secondBack = firstBack.onBackPressed()
        assertEquals(0, secondBack.selected)
        assertEquals(emptyList(), secondBack.history)
        assertEquals(2, secondBack.backPresses)
        assertEquals(walked.rawTaps, secondBack.rawTaps)
        assertEquals(walked.acceptedTaps, secondBack.acceptedTaps)
        assertEquals("none", secondBack.historySummary())
    }

    @Test
    fun togglesAndBackdropShiftKeepCountersAndSelection() {
        val start = AndroidNavigationProbeState().onItemClicked(1)
        val toggled = start.toggleDark().toggleEnabled().shiftBackdrop().shiftBackdrop()
        assertTrue(toggled.dark)
        assertFalse(toggled.enabled)
        assertEquals(2, toggled.backdropPhase)
        assertEquals(start.selected, toggled.selected)
        assertEquals(start.history, toggled.history)
        assertEquals(start.rawTaps, toggled.rawTaps)
        assertEquals(start.acceptedTaps, toggled.acceptedTaps)
        assertEquals(0, toggled.shiftBackdrop().shiftBackdrop().backdropPhase)
    }

    @Test
    fun savedStateRoundTripPreservesHostStateAndCounters() {
        val original = AndroidNavigationProbeState()
            .onItemClicked(1)
            .onItemClicked(1)
            .onItemClicked(3)
            .toggleDark()
            .shiftBackdrop()
            .toggleEnabled()
        val restored = AndroidNavigationProbeState.decode(original.encode())
        assertEquals(original, restored)
        val resumed = restored.toggleEnabled().onItemClicked(0)
        assertEquals(0, resumed.selected)
        assertEquals(listOf(0, 1, 3), resumed.history)
        assertEquals(listOf(1, 2, 0, 1), resumed.rawTaps)
        assertEquals(listOf(1, 2, 0, 1), resumed.acceptedTaps)
    }

    @Test
    fun malformedSavedStateFallsBackToInitialState() {
        for (bad in listOf("", "1|2", "9|none|true|false|0|0,0,0,0|0,0,0,0|0|0", "x")) {
            assertEquals(AndroidNavigationProbeState(), AndroidNavigationProbeState.decode(bad))
        }
    }
}
