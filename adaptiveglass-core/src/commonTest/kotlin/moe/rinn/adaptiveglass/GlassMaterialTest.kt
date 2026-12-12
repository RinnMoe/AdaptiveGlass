package moe.rinn.adaptiveglass

import kotlin.test.Test
import kotlin.test.assertEquals

class GlassMaterialTest {
    @Test
    fun androidVersionBoundaries() {
        assertEquals(GlassMaterial.Unavailable, androidGlassMaterial(23))
        assertEquals(GlassMaterial.AndroidVisualFallback, androidGlassMaterial(24))
        assertEquals(GlassMaterial.AndroidVisualFallback, androidGlassMaterial(32))
        assertEquals(GlassMaterial.AndroidAgsl, androidGlassMaterial(33))
        assertEquals(GlassMaterial.AndroidAgsl, androidGlassMaterial(35))
    }

    @Test
    fun appleVersionBoundaries() {
        assertEquals(GlassMaterial.Unavailable, appleGlassMaterial(16, 7))
        assertEquals(GlassMaterial.Unavailable, appleGlassMaterial(17, 4))
        assertEquals(GlassMaterial.AppleSystemMaterial, appleGlassMaterial(17, 5))
        assertEquals(GlassMaterial.AppleSystemMaterial, appleGlassMaterial(18, 5))
        assertEquals(GlassMaterial.AppleLiquidGlass, appleGlassMaterial(26, 0))
    }

    @Test
    fun requiresTheMatchingHost() {
        for (material in GlassMaterial.entries) {
            val requiredHost = when (material) {
                GlassMaterial.AndroidAgsl, GlassMaterial.AndroidVisualFallback -> GlassHost.AndroidBackdrop
                GlassMaterial.AppleLiquidGlass, GlassMaterial.AppleSystemMaterial -> GlassHost.UIKitOverlay
                GlassMaterial.Unavailable -> GlassHost.None
            }
            for (host in GlassHost.entries) {
                val expected = if (host == requiredHost) material else GlassMaterial.Unavailable
                assertEquals(expected, material.forHost(host), "$material with $host")
            }
        }
    }
}
