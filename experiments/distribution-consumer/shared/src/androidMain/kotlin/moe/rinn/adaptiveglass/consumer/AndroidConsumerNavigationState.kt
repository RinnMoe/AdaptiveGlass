package moe.rinn.adaptiveglass.consumer

/** The two layouts a consumer can select for the Android navigation bar. */
public enum class ConsumerNavigationLayout {
    Material,
    Floating,
}

internal data class ConsumerDestination(
    val id: String,
    val label: String,
    val accessibleName: String,
)

internal val ConsumerDestinations: List<ConsumerDestination> = listOf(
    ConsumerDestination("home", "Home", "Home destination"),
    ConsumerDestination("discover", "Discover", "Discover destination"),
    ConsumerDestination("library", "Library", "Library destination"),
    ConsumerDestination("profile", "Profile", "Profile destination"),
)

internal const val ConsumerDetailRoute: String = "detail"

/**
 * Host-owned navigation state for the independent Android consumer.
 *
 * The published [GlassNavigationBar] is presentational. This consumer keeps the selected
 * destination, a history of previously selected tabs, one route stack per tab and the host
 * policy for repeated selection. Raw counters deliberately increment before the enabled gate so
 * verification can detect a component that dispatches a disabled item's callback.
 */
internal data class AndroidConsumerNavigationState(
    val selectedTab: Int = 0,
    val history: List<Int> = emptyList(),
    val stacks: List<List<String>> = ConsumerDestinations.map { listOf(it.id) },
    val disabledTab: Int? = null,
    val dark: Boolean = false,
    val layout: ConsumerNavigationLayout = ConsumerNavigationLayout.Material,
    val rtl: Boolean = false,
    val useGlassHost: Boolean = true,
    val rawTaps: List<Int> = List(ConsumerDestinations.size) { 0 },
    val acceptedTaps: List<Int> = List(ConsumerDestinations.size) { 0 },
    val reselects: Int = 0,
    val backPresses: Int = 0,
    val reselectSignal: Int = 0,
) {
    val currentStack: List<String> get() = stacks[selectedTab]
    val currentRoute: String get() = currentStack.last()
    val depth: Int get() = currentStack.lastIndex
    val canGoBack: Boolean get() = depth > 0 || history.isNotEmpty()

    fun onDestinationClicked(index: Int): AndroidConsumerNavigationState {
        require(index in ConsumerDestinations.indices) { "Unknown destination $index" }
        val nextRaw = rawTaps.incremented(index)
        if (index == disabledTab) return copy(rawTaps = nextRaw)
        val nextAccepted = acceptedTaps.incremented(index)
        if (index == selectedTab) {
            return copy(
                rawTaps = nextRaw,
                acceptedTaps = nextAccepted,
                reselects = reselects + 1,
                reselectSignal = reselectSignal + 1,
            )
        }
        return copy(
            selectedTab = index,
            history = history + selectedTab,
            rawTaps = nextRaw,
            acceptedTaps = nextAccepted,
        )
    }

    fun pushDetail(): AndroidConsumerNavigationState {
        val nextStacks = stacks.mapIndexed { index, stack ->
            if (index == selectedTab) stack + ConsumerDetailRoute else stack
        }
        return copy(stacks = nextStacks)
    }

    fun onBack(): AndroidConsumerNavigationState {
        if (depth > 0) {
            val nextStacks = stacks.mapIndexed { index, stack ->
                if (index == selectedTab) stack.dropLast(1) else stack
            }
            return copy(stacks = nextStacks, backPresses = backPresses + 1)
        }
        if (history.isEmpty()) return this
        return copy(
            selectedTab = history.last(),
            history = history.dropLast(1),
            backPresses = backPresses + 1,
        )
    }

    fun toggleDark(): AndroidConsumerNavigationState = copy(dark = !dark)

    fun toggleDisabled(): AndroidConsumerNavigationState =
        copy(disabledTab = if (disabledTab == null) 2 else null)

    fun toggleLayout(): AndroidConsumerNavigationState = copy(
        layout = if (layout == ConsumerNavigationLayout.Material) {
            ConsumerNavigationLayout.Floating
        } else {
            ConsumerNavigationLayout.Material
        },
    )

    fun toggleRtl(): AndroidConsumerNavigationState = copy(rtl = !rtl)

    fun toggleHost(): AndroidConsumerNavigationState = copy(useGlassHost = !useGlassHost)

    fun stackSummary(): String = stacks.mapIndexed { index, stack ->
        "${ConsumerDestinations[index].id}=${stack.joinToString("/")}"
    }.joinToString(";")

    fun historySummary(): String =
        if (history.isEmpty()) "none" else history.joinToString(",")

    fun countsSummary(): String =
        "raw=${rawTaps.joinToString(",")} accepted=${acceptedTaps.joinToString(",")} " +
            "reselect=$reselects back=$backPresses"

    fun encode(): String = listOf(
        selectedTab.toString(),
        history.joinToString(","),
        stacks.joinToString(";") { it.joinToString("/") },
        disabledTab?.toString().orEmpty(),
        dark.toString(),
        layout.name,
        rtl.toString(),
        useGlassHost.toString(),
        rawTaps.joinToString(","),
        acceptedTaps.joinToString(","),
        reselects.toString(),
        backPresses.toString(),
        reselectSignal.toString(),
    ).joinToString("|")

    companion object {
        fun decode(encoded: String): AndroidConsumerNavigationState {
            val initial = AndroidConsumerNavigationState()
            val parts = encoded.split("|")
            if (parts.size != 13) return initial
            val selected = parts[0].toIntOrNull() ?: return initial
            val history = parts[1].ints() ?: return initial
            val stacks = parts[2].split(";").map { stack ->
                stack.split("/")
            }
            val disabled = parts[3].takeIf { it.isNotEmpty() }?.toIntOrNull()
                ?: if (parts[3].isEmpty()) null else return initial
            val dark = parts[4].toBooleanStrictOrNull() ?: return initial
            val layout = runCatching { ConsumerNavigationLayout.valueOf(parts[5]) }.getOrNull()
                ?: return initial
            val rtl = parts[6].toBooleanStrictOrNull() ?: return initial
            val useGlassHost = parts[7].toBooleanStrictOrNull() ?: return initial
            val raw = parts[8].ints() ?: return initial
            val accepted = parts[9].ints() ?: return initial
            val reselects = parts[10].toIntOrNull() ?: return initial
            val backPresses = parts[11].toIntOrNull() ?: return initial
            val reselectSignal = parts[12].toIntOrNull() ?: return initial
            if (selected !in ConsumerDestinations.indices) return initial
            if (history.any { it !in ConsumerDestinations.indices }) return initial
            if (stacks.size != ConsumerDestinations.size) return initial
            if (stacks.any { stack ->
                    stack.isEmpty() ||
                        ConsumerDestinations.none { destination -> destination.id == stack.first() } ||
                        stack.drop(1).any { it != ConsumerDetailRoute }
                }
            ) {
                return initial
            }
            if (raw.size != ConsumerDestinations.size ||
                accepted.size != ConsumerDestinations.size ||
                raw.any { it < 0 } || accepted.any { it < 0 } ||
                reselects < 0 || backPresses < 0 || reselectSignal < 0
            ) {
                return initial
            }
            if (disabled != null && disabled !in ConsumerDestinations.indices) return initial
            return AndroidConsumerNavigationState(
                selectedTab = selected,
                history = history,
                stacks = stacks,
                disabledTab = disabled,
                dark = dark,
                layout = layout,
                rtl = rtl,
                useGlassHost = useGlassHost,
                rawTaps = raw,
                acceptedTaps = accepted,
                reselects = reselects,
                backPresses = backPresses,
                reselectSignal = reselectSignal,
            )
        }
    }
}

private fun List<Int>.incremented(index: Int): List<Int> =
    mapIndexed { position, value -> if (position == index) value + 1 else value }

private fun String.ints(): List<Int>? {
    if (isEmpty()) return emptyList()
    return split(",").map { it.toIntOrNull() ?: return null }
}
