package moe.rinn.adaptiveglass.sample

public enum class G2ContainerLayout(public val title: String, public val rightX: Int) {
    Adjacent("Adjacent", 126),
    Overlap("Overlap", 90),
    Separated("Separated", 176),
    ;

    public fun next(): G2ContainerLayout = entries[(ordinal + 1) % entries.size]
}

public data class G2RegressionProbeState(
    val dark: Boolean = false,
    val enabled: Boolean = true,
    val baseline: Boolean = false,
    val glassVisible: Boolean = true,
    val layout: G2ContainerLayout = G2ContainerLayout.Adjacent,
    val backdropShift: Boolean = false,
    val stress: Boolean = false,
    val backdropTaps: Int = 0,
    val actionTaps: Int = 0,
    val iconTaps: Int = 0,
    val navigationTaps: Int = 0,
    val toolbarActionTaps: Int = 0,
    val fabTaps: Int = 0,
) {
    public fun onBackdropTapped(): G2RegressionProbeState =
        copy(backdropTaps = backdropTaps + 1)

    public fun onActionTapped(): G2RegressionProbeState =
        if (enabled) copy(actionTaps = actionTaps + 1) else this

    public fun onIconTapped(): G2RegressionProbeState =
        if (enabled) copy(iconTaps = iconTaps + 1) else this

    public fun onNavigationTapped(): G2RegressionProbeState =
        if (enabled) copy(navigationTaps = navigationTaps + 1) else this

    public fun onToolbarActionTapped(): G2RegressionProbeState =
        if (enabled) copy(toolbarActionTaps = toolbarActionTaps + 1) else this

    public fun onFabTapped(): G2RegressionProbeState =
        if (enabled) copy(fabTaps = fabTaps + 1) else this

    public fun toggleDark(): G2RegressionProbeState = copy(dark = !dark)

    public fun toggleEnabled(): G2RegressionProbeState = copy(enabled = !enabled)

    public fun toggleBaseline(): G2RegressionProbeState = copy(baseline = !baseline)

    public fun toggleGlassVisible(): G2RegressionProbeState = copy(glassVisible = !glassVisible)

    public fun nextLayout(): G2RegressionProbeState = copy(layout = layout.next())

    public fun toggleBackdropShift(): G2RegressionProbeState = copy(backdropShift = !backdropShift)

    public fun toggleStress(): G2RegressionProbeState = copy(stress = !stress)

    public fun countsSummary(): String =
        "Counts: backdrop=$backdropTaps action=$actionTaps icon=$iconTaps " +
            "nav=$navigationTaps toolbar=$toolbarActionTaps fab=$fabTaps"
}
