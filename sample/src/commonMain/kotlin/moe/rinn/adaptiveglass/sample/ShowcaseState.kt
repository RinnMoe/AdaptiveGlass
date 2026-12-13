package moe.rinn.adaptiveglass.sample

import moe.rinn.adaptiveglass.GlassMaterial

public enum class ShowcaseScene(public val label: String) {
    Ocean("Ocean"),
    Sunset("Sunset"),
    Forest("Forest"),
    ;

    public fun next(): ShowcaseScene = when (this) {
        Ocean -> Sunset
        Sunset -> Forest
        Forest -> Ocean
    }
}

public data class ShowcaseState(
    val scene: ShowcaseScene = ShowcaseScene.Ocean,
    val controlsEnabled: Boolean = true,
    val expandedLayout: Boolean = false,
    val showGlassComponents: Boolean = true,
    val step: Int = 1,
    val materialClicks: Int = 0,
    val glassButtonClicks: Int = 0,
    val glassIconClicks: Int = 0,
    val backdropClicks: Int = 0,
    val lastEvent: String = "Ready",
) {
    public fun nextScene(): ShowcaseState {
        val next = scene.next()
        return copy(scene = next, lastEvent = "Scene -> ${next.label}")
    }

    public fun toggleEnabled(): ShowcaseState {
        val next = !controlsEnabled
        return copy(
            controlsEnabled = next,
            lastEvent = if (next) "Controls enabled" else "Controls disabled",
        )
    }

    public fun toggleStep(): ShowcaseState {
        val next = if (step == 1) 10 else 1
        return copy(step = next, lastEvent = "Step -> +$next")
    }

    public fun toggleLayout(): ShowcaseState {
        val next = !expandedLayout
        return copy(
            expandedLayout = next,
            lastEvent = if (next) "Layout expanded" else "Layout compact",
        )
    }

    public fun toggleGlassComponents(): ShowcaseState {
        val next = !showGlassComponents
        return copy(
            showGlassComponents = next,
            lastEvent = if (next) "Glass restored" else "Glass removed",
        )
    }

    public fun onMaterialTap(): ShowcaseState = if (!controlsEnabled) {
        this
    } else {
        copy(materialClicks = materialClicks + step, lastEvent = "Material +$step")
    }

    public fun onGlassButtonTap(): ShowcaseState = if (!controlsEnabled) {
        this
    } else {
        copy(glassButtonClicks = glassButtonClicks + step, lastEvent = "Glass +$step")
    }

    public fun onGlassIconTap(): ShowcaseState = if (!controlsEnabled) {
        this
    } else {
        copy(glassIconClicks = glassIconClicks + step, lastEvent = "Icon +$step")
    }

    public fun onBackdropTap(): ShowcaseState =
        copy(backdropClicks = backdropClicks + 1, lastEvent = "Backdrop +1")

    public fun resetCounts(): ShowcaseState = copy(
        materialClicks = 0,
        glassButtonClicks = 0,
        glassIconClicks = 0,
        backdropClicks = 0,
        lastEvent = "Counts reset",
    )

    public fun countsSummary(): String =
        "Material: $materialClicks | Glass: $glassButtonClicks | Icon: $glassIconClicks | Backdrop: $backdropClicks"
}

public fun capabilityDescription(material: GlassMaterial): String = when (material) {
    GlassMaterial.AndroidAgsl -> "Android RuntimeShader via upstream LiquidGlass (API 33+)"
    GlassMaterial.AndroidVisualFallback -> "Android non-sampling gradient fallback (API 24–32)"
    GlassMaterial.AppleLiquidGlass -> "Apple native UIGlassEffect via UIKit overlay (iOS 26+)"
    GlassMaterial.AppleSystemMaterial -> "Apple native UIBlurEffect system material fallback (iOS 17.5–25)"
    GlassMaterial.Unavailable -> "Unavailable on current host/OS — empty layout placeholder"
}
