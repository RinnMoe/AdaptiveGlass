package moe.rinn.adaptiveglass.sample

import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import moe.rinn.adaptiveglass.GlassHost

internal val LocalG2TimeDrivenStress = staticCompositionLocalOf { false }

/**
 * RIN-95 Android benchmark entry: the G2 combined probe with a wall-clock stress driver.
 *
 * This is a sample verification harness, not a published library API. The scene and
 * controls are the same as [G2RegressionProbe]; only the stress clock changes, so
 * baseline and AGSL modes receive the same phase and state-transition workload over
 * the same wall-clock window. The original frame-driven stress remains the default
 * for RIN-51 reproduction and functional verification.
 */
@Composable
public fun G2TimeDrivenBenchmarkProbe(
    host: GlassHost,
    initialBaseline: Boolean = false,
    inspectNative: (() -> String)? = null,
    onDarkChanged: ((Boolean) -> Unit)? = null,
    onRequestRecreate: (() -> Unit)? = null,
    onLog: ((String) -> Unit)? = null,
) {
    CompositionLocalProvider(LocalG2TimeDrivenStress provides true) {
        G2RegressionProbe(
            host = host,
            initialBaseline = initialBaseline,
            initialStress = true,
            inspectNative = inspectNative,
            onDarkChanged = onDarkChanged,
            onRequestRecreate = onRequestRecreate,
            onLog = onLog,
        )
    }
}
