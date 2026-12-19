package moe.rinn.adaptiveglass.sample

public data class ToolbarFabProbeState(
    val dark: Boolean = false,
    val enabled: Boolean = true,
    val narrow: Boolean = false,
    val longTitle: Boolean = false,
    val visible: Boolean = true,
    val navigationTaps: Int = 0,
    val actionTaps: Int = 0,
    val fabTaps: Int = 0,
    val referenceTaps: Int = 0,
) {
    public fun onNavigationTapped(): ToolbarFabProbeState =
        if (enabled) copy(navigationTaps = navigationTaps + 1) else this

    public fun onActionTapped(): ToolbarFabProbeState =
        if (enabled) copy(actionTaps = actionTaps + 1) else this

    public fun onFabTapped(): ToolbarFabProbeState =
        if (enabled) copy(fabTaps = fabTaps + 1) else this

    public fun onReferenceTapped(): ToolbarFabProbeState =
        if (enabled) copy(referenceTaps = referenceTaps + 1) else this

    public fun toggleDark(): ToolbarFabProbeState = copy(dark = !dark)

    public fun toggleEnabled(): ToolbarFabProbeState = copy(enabled = !enabled)

    public fun toggleNarrow(): ToolbarFabProbeState = copy(narrow = !narrow)

    public fun toggleLongTitle(): ToolbarFabProbeState = copy(longTitle = !longTitle)

    public fun toggleVisible(): ToolbarFabProbeState = copy(visible = !visible)

    public fun countsSummary(): String =
        "Counts: nav=$navigationTaps actions=$actionTaps fab=$fabTaps ref=$referenceTaps"
}
