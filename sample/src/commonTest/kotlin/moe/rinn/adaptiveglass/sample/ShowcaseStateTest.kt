package moe.rinn.adaptiveglass.sample

import moe.rinn.adaptiveglass.GlassMaterial
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class ShowcaseStateTest {
    @Test
    fun cyclesScenesInOrder() {
        val initial = ShowcaseState()
        assertEquals(ShowcaseScene.Ocean, initial.scene)
        val second = initial.nextScene()
        assertEquals(ShowcaseScene.Sunset, second.scene)
        assertEquals("Scene -> Sunset", second.lastEvent)
        val third = second.nextScene()
        assertEquals(ShowcaseScene.Forest, third.scene)
        assertEquals(ShowcaseScene.Ocean, third.nextScene().scene)
    }

    @Test
    fun gatesControlClicksWhenDisabledButAllowsBackdropPassThrough() {
        val disabled = ShowcaseState().toggleEnabled()
        assertFalse(disabled.controlsEnabled)

        val afterControls = disabled.onMaterialTap().onGlassButtonTap().onGlassIconTap()
        assertEquals(0, afterControls.materialClicks)
        assertEquals(0, afterControls.glassButtonClicks)
        assertEquals(0, afterControls.glassIconClicks)

        val afterBackdrop = afterControls.onBackdropTap()
        assertEquals(1, afterBackdrop.backdropClicks)
    }

    @Test
    fun appliesStepMultiplierAndTracksLayoutAndMountToggles() {
        val stepped = ShowcaseState()
            .onMaterialTap()
            .onGlassButtonTap()
            .onGlassIconTap()
            .toggleStep()
            .onMaterialTap()
            .onGlassButtonTap()
            .onGlassIconTap()

        assertEquals(11, stepped.materialClicks)
        assertEquals(11, stepped.glassButtonClicks)
        assertEquals(11, stepped.glassIconClicks)
        assertEquals("Material: 11 | Glass: 11 | Icon: 11 | Backdrop: 0", stepped.countsSummary())

        val toggled = stepped.toggleLayout().toggleGlassComponents()
        assertTrue(toggled.expandedLayout)
        assertFalse(toggled.showGlassComponents)
        val restored = toggled.toggleLayout().toggleGlassComponents().resetCounts()
        assertFalse(restored.expandedLayout)
        assertTrue(restored.showGlassComponents)
        assertEquals("Material: 0 | Glass: 0 | Icon: 0 | Backdrop: 0", restored.countsSummary())
    }

    @Test
    fun describesEveryGlassMaterialPath() {
        for (material in GlassMaterial.entries) {
            assertTrue(capabilityDescription(material).isNotBlank(), "Empty description for $material")
        }
    }
}
