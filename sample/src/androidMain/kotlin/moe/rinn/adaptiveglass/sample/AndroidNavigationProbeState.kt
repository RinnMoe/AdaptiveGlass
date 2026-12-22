package moe.rinn.adaptiveglass.sample

/** Number of destinations rendered by the standalone Android navigation probe. */
public const val AndroidNavigationProbeDestinationCount: Int = 4

/**
 * Host-owned state for [AndroidNavigationProbe].
 *
 * The probe intentionally keeps a tiny, explicit navigation model instead of a router: the
 * selected destination, a flat back stack of previous destinations, per-item raw callback
 * counters and accepted-state counters all live here. The composable only reads this state and
 * feeds every item click/back event into it.
 *
 * Raw callback counting happens before the enabled gate. That separation is deliberate: a
 * library bug that dispatches `onClick` for a disabled item would still increment the raw
 * counter and fail the verifier.
 */
public data class AndroidNavigationProbeState(
    val selected: Int = 0,
    val history: List<Int> = emptyList(),
    val enabled: Boolean = true,
    val dark: Boolean = false,
    val backdropPhase: Int = 0,
    val rawTaps: List<Int> = List(AndroidNavigationProbeDestinationCount) { 0 },
    val acceptedTaps: List<Int> = List(AndroidNavigationProbeDestinationCount) { 0 },
    val reselects: Int = 0,
    val backPresses: Int = 0,
) {
    /**
     * Count the raw callback first. Only an enabled item is accepted by the host; a click on the
     * already-selected item increments [reselects] and leaves [selected] and [history] unchanged.
     * That repeated-click policy (the probe's host scrolls its content to the top) is owned by
     * the host, not by the component.
     */
    public fun onItemClicked(index: Int): AndroidNavigationProbeState {
        require(index in 0 until AndroidNavigationProbeDestinationCount) { "Unknown destination $index" }
        val nextRaw = rawTaps.incremented(index)
        if (!enabled) return copy(rawTaps = nextRaw)
        val nextAccepted = acceptedTaps.incremented(index)
        if (index == selected) {
            return copy(rawTaps = nextRaw, acceptedTaps = nextAccepted, reselects = reselects + 1)
        }
        return copy(
            selected = index,
            history = history + selected,
            rawTaps = nextRaw,
            acceptedTaps = nextAccepted,
        )
    }

    /** Restore the previous host-owned destination, or do nothing when the host stack is empty. */
    public fun onBackPressed(): AndroidNavigationProbeState {
        if (history.isEmpty()) return this
        return copy(
            selected = history.last(),
            history = history.dropLast(1),
            backPresses = backPresses + 1,
        )
    }

    public fun toggleEnabled(): AndroidNavigationProbeState = copy(enabled = !enabled)

    public fun toggleDark(): AndroidNavigationProbeState = copy(dark = !dark)

    public fun shiftBackdrop(): AndroidNavigationProbeState =
        copy(backdropPhase = (backdropPhase + 1) % 4)

    public fun historySummary(): String = if (history.isEmpty()) "none" else history.joinToString(",")

    public fun countsSummary(): String =
        "Counts: raw=${rawTaps.joinToString(",")} accepted=${acceptedTaps.joinToString(",")} " +
            "reselect=$reselects back=$backPresses"

    /** Single-string saveable form used by `rememberSaveable` across activity recreation. */
    public fun encode(): String = listOf(
        selected.toString(),
        history.joinToString(","),
        enabled.toString(),
        dark.toString(),
        backdropPhase.toString(),
        rawTaps.joinToString(","),
        acceptedTaps.joinToString(","),
        reselects.toString(),
        backPresses.toString(),
    ).joinToString("|")

    public companion object {
        /** Decode [encode] output; malformed or out-of-range state falls back to the initial state. */
        public fun decode(encoded: String): AndroidNavigationProbeState {
            val initial = AndroidNavigationProbeState()
            val parts = encoded.split("|")
            if (parts.size != 9) return initial
            fun ints(value: String): List<Int> =
                if (value.isEmpty()) emptyList() else value.split(",").mapNotNull(String::toIntOrNull)
            val selected = parts[0].toIntOrNull() ?: return initial
            val history = ints(parts[1])
            val enabled = parts[2].toBooleanStrictOrNull() ?: return initial
            val dark = parts[3].toBooleanStrictOrNull() ?: return initial
            val phase = parts[4].toIntOrNull() ?: return initial
            val raw = ints(parts[5])
            val accepted = ints(parts[6])
            val reselects = parts[7].toIntOrNull() ?: return initial
            val backPresses = parts[8].toIntOrNull() ?: return initial
            val validIndex = 0 until AndroidNavigationProbeDestinationCount
            if (selected !in validIndex || history.any { it !in validIndex }) return initial
            if (raw.size != AndroidNavigationProbeDestinationCount ||
                accepted.size != AndroidNavigationProbeDestinationCount
            ) {
                return initial
            }
            if (raw.any { it < 0 } || accepted.any { it < 0 } || reselects < 0 || backPresses < 0) {
                return initial
            }
            return AndroidNavigationProbeState(
                selected = selected,
                history = history,
                enabled = enabled,
                dark = dark,
                backdropPhase = phase.mod(4),
                rawTaps = raw,
                acceptedTaps = accepted,
                reselects = reselects,
                backPresses = backPresses,
            )
        }
    }
}

private fun List<Int>.incremented(index: Int): List<Int> =
    mapIndexed { position, value -> if (position == index) value + 1 else value }
