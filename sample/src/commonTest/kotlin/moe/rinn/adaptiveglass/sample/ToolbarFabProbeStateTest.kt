package moe.rinn.adaptiveglass.sample

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertSame
import kotlin.test.assertTrue

class ToolbarFabProbeStateTest {
    @Test
    fun disabledStateDropsEveryCallbackWithoutChangingCounters() {
        val disabled = ToolbarFabProbeState(enabled = false, navigationTaps = 2, actionTaps = 3, fabTaps = 4, referenceTaps = 5)
        assertSame(disabled, disabled.onNavigationTapped())
        assertSame(disabled, disabled.onActionTapped())
        assertSame(disabled, disabled.onFabTapped())
        assertSame(disabled, disabled.onReferenceTapped())
        assertEquals("Counts: nav=2 actions=3 fab=4 ref=5", disabled.countsSummary())
    }

    @Test
    fun enabledCallbacksIncrementExactlyOnceAndTogglesPreserveCounters() {
        val start = ToolbarFabProbeState()
        val tapped = start.onNavigationTapped().onActionTapped().onFabTapped().onReferenceTapped()
        assertEquals("Counts: nav=1 actions=1 fab=1 ref=1", tapped.countsSummary())

        val dark = tapped.toggleDark()
        assertTrue(dark.dark)
        assertFalse(dark.toggleEnabled().enabled)
        assertTrue(tapped.toggleNarrow().narrow)
        assertTrue(tapped.toggleLongTitle().longTitle)
        assertFalse(tapped.toggleVisible().visible)
        assertEquals(tapped.countsSummary(), dark.countsSummary())
        assertEquals(tapped.countsSummary(), dark.toggleEnabled().toggleNarrow().toggleLongTitle().toggleVisible().countsSummary())
    }
}
