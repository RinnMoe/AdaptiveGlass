package moe.rinn.adaptiveglass.sample

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertSame
import kotlin.test.assertTrue

class G2RegressionProbeStateTest {
    @Test
    fun disabledControlsDropCallbacksButBackdropStillReports() {
        val disabled = G2RegressionProbeState(enabled = false)
        assertSame(disabled, disabled.onActionTapped())
        assertSame(disabled, disabled.onIconTapped())
        assertSame(disabled, disabled.onNavigationTapped())
        assertSame(disabled, disabled.onToolbarActionTapped())
        assertSame(disabled, disabled.onFabTapped())
        val tapped = disabled.onBackdropTapped()
        assertEquals(1, tapped.backdropTaps)
        assertEquals("Counts: backdrop=1 action=0 icon=0 nav=0 toolbar=0 fab=0", tapped.countsSummary())
    }

    @Test
    fun eachEnabledActivationIncrementsExactlyOnceAndTogglesPreserveCounts() {
        val tapped = G2RegressionProbeState()
            .onActionTapped()
            .onIconTapped()
            .onNavigationTapped()
            .onToolbarActionTapped()
            .onFabTapped()
            .onBackdropTapped()
        assertEquals("Counts: backdrop=1 action=1 icon=1 nav=1 toolbar=1 fab=1", tapped.countsSummary())
        val dark = tapped.toggleDark()
        assertTrue(dark.dark)
        assertFalse(dark.toggleEnabled().enabled)
        assertTrue(dark.toggleBaseline().baseline)
        assertFalse(dark.toggleGlassVisible().glassVisible)
        assertEquals(tapped.countsSummary(), dark.countsSummary())
        assertEquals(tapped.countsSummary(), dark.toggleEnabled().countsSummary())
    }

    @Test
    fun layoutCyclesAndStressTogglesWithoutResettingCounters() {
        val state = G2RegressionProbeState(backdropTaps = 2)
        assertEquals(G2ContainerLayout.Adjacent, state.layout)
        assertEquals(G2ContainerLayout.Overlap, state.nextLayout().layout)
        assertEquals(G2ContainerLayout.Separated, state.nextLayout().nextLayout().layout)
        assertEquals(G2ContainerLayout.Adjacent, state.nextLayout().nextLayout().nextLayout().layout)
        assertTrue(state.toggleBackdropShift().backdropShift)
        assertTrue(state.toggleStress().stress)
        assertEquals(2, state.toggleStress().nextLayout().backdropTaps)
    }
}
