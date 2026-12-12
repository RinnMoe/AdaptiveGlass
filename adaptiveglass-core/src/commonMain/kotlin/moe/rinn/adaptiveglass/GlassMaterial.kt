package moe.rinn.adaptiveglass

/** Rendering paths selected by AdaptiveGlass. See [glassMaterialFor] for host requirements. */
public enum class GlassMaterial {
    /** Android LiquidGlass RuntimeShader path, with a backdrop in a supported layout. */
    AndroidAgsl,

    /** Apple UIKit Liquid Glass on iOS 26 and later. */
    AppleLiquidGlass,

    /** Apple UIKit system material on earlier supported iOS releases. */
    AppleSystemMaterial,

    /** Android LiquidGlass visual fallback without background sampling. */
    AndroidVisualFallback,

    Unavailable,
}

/** Host configuration that the caller is providing for a proposed glass control. */
public enum class GlassHost {
    None,
    AndroidBackdrop,
    UIKitOverlay,
}

/**
 * Returns the rendering path selectable on the current OS version.
 * This query does not inspect the host, GPU, or the content behind a view.
 */
public fun platformGlassMaterial(): GlassMaterial = currentPlatformGlassMaterial()

/**
 * Returns the path eligible for [host], which the caller must actually provide.
 * Host eligibility is not a guarantee that particular content will be sampled.
 */
public fun glassMaterialFor(host: GlassHost): GlassMaterial = platformGlassMaterial().forHost(host)

internal expect fun currentPlatformGlassMaterial(): GlassMaterial

internal fun androidGlassMaterial(sdk: Int): GlassMaterial = when {
    sdk >= 33 -> GlassMaterial.AndroidAgsl
    sdk >= 24 -> GlassMaterial.AndroidVisualFallback
    else -> GlassMaterial.Unavailable
}

internal fun appleGlassMaterial(major: Long, minor: Long): GlassMaterial = when {
    major >= 26 -> GlassMaterial.AppleLiquidGlass
    major > 17 || (major == 17L && minor >= 5) -> GlassMaterial.AppleSystemMaterial
    else -> GlassMaterial.Unavailable
}

internal fun GlassMaterial.forHost(host: GlassHost): GlassMaterial = when (this) {
    GlassMaterial.AndroidAgsl, GlassMaterial.AndroidVisualFallback ->
        if (host == GlassHost.AndroidBackdrop) this else GlassMaterial.Unavailable
    GlassMaterial.AppleLiquidGlass, GlassMaterial.AppleSystemMaterial ->
        if (host == GlassHost.UIKitOverlay) this else GlassMaterial.Unavailable
    GlassMaterial.Unavailable -> GlassMaterial.Unavailable
}
