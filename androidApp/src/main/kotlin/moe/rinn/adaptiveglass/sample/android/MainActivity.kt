package moe.rinn.adaptiveglass.sample.android

import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.core.view.WindowCompat
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.sample.AdaptiveGlassShowcase
import moe.rinn.adaptiveglass.sample.AndroidNavigationProbe
import moe.rinn.adaptiveglass.sample.G2RegressionProbe
import moe.rinn.adaptiveglass.sample.G2TimeDrivenBenchmarkProbe
import moe.rinn.adaptiveglass.sample.GlassContainerProbe
import moe.rinn.adaptiveglass.sample.HardeningProbe
import moe.rinn.adaptiveglass.sample.SurfaceProbe
import moe.rinn.adaptiveglass.sample.ToolbarFabProbe

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val bars = WindowCompat.getInsetsController(window, window.decorView)
        val surfaceProbe = intent.getBooleanExtra("surface-probe", false)
        val containerProbe = intent.getBooleanExtra("container-probe", false)
        val showcase = intent.getBooleanExtra("showcase", false)
        val hardeningProbe = intent.getBooleanExtra("hardening-probe", false)
        val toolbarFabProbe = intent.getBooleanExtra("toolbar-fab-probe", false)
        val g2RegressionProbe = intent.getBooleanExtra("g2-regression-probe", false)
        val g2Baseline = intent.getBooleanExtra("g2-baseline", false)
        val g2Stress = intent.getBooleanExtra("g2-stress", false)
        val g2TimeDriven = intent.getBooleanExtra("g2-time-driven", false)
        val navigationProbe = intent.getBooleanExtra("navigation-probe", false)
        if (hardeningProbe) {
            Log.i("AGProbe", "t=${SystemClock.elapsedRealtimeNanos()} host created restored=${savedInstanceState != null}")
        } else if (navigationProbe) {
            Log.i("AGNavProbe", "t=${SystemClock.elapsedRealtimeNanos()} host created restored=${savedInstanceState != null}")
        }
        setContent {
            if (navigationProbe) {
                val navigationHost = when (intent.getStringExtra("navigation-host")) {
                    "none" -> GlassHost.None
                    "uikit" -> GlassHost.UIKitOverlay
                    else -> GlassHost.AndroidBackdrop
                }
                AndroidNavigationProbe(
                    host = navigationHost,
                    floating = intent.getStringExtra("navigation-layout") == "floating",
                    mixedEnabled = intent.getBooleanExtra("navigation-mixed", false),
                    rtl = intent.getBooleanExtra("navigation-rtl", false),
                    useBackdrop = !intent.getBooleanExtra("navigation-no-backdrop", false),
                    onDarkChanged = { dark ->
                        bars.isAppearanceLightStatusBars = !dark
                        bars.isAppearanceLightNavigationBars = !dark
                    },
                    onRequestRecreate = { recreate() },
                    onLog = { msg -> Log.i("AGNavProbe", "t=${SystemClock.elapsedRealtimeNanos()} $msg") },
                )
            } else if (g2RegressionProbe) {
                val onDarkChanged: (Boolean) -> Unit = { dark ->
                    bars.isAppearanceLightStatusBars = !dark
                    bars.isAppearanceLightNavigationBars = !dark
                }
                val onLog: (String) -> Unit = { msg ->
                    Log.i("AGProbe", "t=${SystemClock.elapsedRealtimeNanos()} $msg")
                }
                if (g2TimeDriven) {
                    G2TimeDrivenBenchmarkProbe(
                        host = GlassHost.AndroidBackdrop,
                        initialBaseline = g2Baseline,
                        onDarkChanged = onDarkChanged,
                        onRequestRecreate = { recreate() },
                        onLog = onLog,
                    )
                } else {
                    G2RegressionProbe(
                        host = GlassHost.AndroidBackdrop,
                        initialBaseline = g2Baseline,
                        initialStress = g2Stress,
                        onDarkChanged = onDarkChanged,
                        onRequestRecreate = { recreate() },
                        onLog = onLog,
                    )
                }
            } else if (toolbarFabProbe) {
                ToolbarFabProbe(
                    host = GlassHost.AndroidBackdrop,
                    onDarkChanged = { dark ->
                        bars.isAppearanceLightStatusBars = !dark
                        bars.isAppearanceLightNavigationBars = !dark
                    },
                    onRequestRecreate = { recreate() },
                    onLog = { msg -> Log.i("AGProbe", "t=${SystemClock.elapsedRealtimeNanos()} $msg") },
                )
            } else if (hardeningProbe) {
                HardeningProbe(
                    host = GlassHost.AndroidBackdrop,
                    initialThemeKey = intent.getStringExtra("hardening-theme"),
                    initialBackdropKey = intent.getStringExtra("hardening-bg"),
                    initialEnabled = intent.getBooleanExtra("hardening-enabled", true),
                    onDarkChanged = { dark ->
                        bars.isAppearanceLightStatusBars = !dark
                        bars.isAppearanceLightNavigationBars = !dark
                    },
                    onRequestRecreate = { recreate() },
                    onLog = { msg -> Log.i("AGProbe", "t=${SystemClock.elapsedRealtimeNanos()} $msg") },
                )
            } else if (showcase) {
                AdaptiveGlassShowcase(
                    host = GlassHost.AndroidBackdrop,
                    onDarkChanged = { dark ->
                        bars.isAppearanceLightStatusBars = !dark
                        bars.isAppearanceLightNavigationBars = !dark
                    },
                )
            } else if (surfaceProbe) {
                SurfaceProbe(GlassHost.AndroidBackdrop)
            } else if (containerProbe) {
                GlassContainerProbe(GlassHost.AndroidBackdrop)
            } else AndroidSample { dark ->
                bars.isAppearanceLightStatusBars = !dark
                bars.isAppearanceLightNavigationBars = !dark
            }
        }
    }

    override fun onStart() {
        super.onStart()
        if (intent.getBooleanExtra("hardening-probe", false)) {
            Log.i("AGProbe", "t=${SystemClock.elapsedRealtimeNanos()} host started")
        } else if (intent.getBooleanExtra("navigation-probe", false)) {
            Log.i("AGNavProbe", "t=${SystemClock.elapsedRealtimeNanos()} host started")
        }
    }

    override fun onStop() {
        if (intent.getBooleanExtra("hardening-probe", false)) {
            Log.i("AGProbe", "t=${SystemClock.elapsedRealtimeNanos()} host stopped")
        } else if (intent.getBooleanExtra("navigation-probe", false)) {
            Log.i("AGNavProbe", "t=${SystemClock.elapsedRealtimeNanos()} host stopped")
        }
        super.onStop()
    }

    override fun onDestroy() {
        if (intent.getBooleanExtra("hardening-probe", false)) {
            Log.i("AGProbe", "t=${SystemClock.elapsedRealtimeNanos()} host destroyed finishing=$isFinishing")
        } else if (intent.getBooleanExtra("navigation-probe", false)) {
            Log.i("AGNavProbe", "t=${SystemClock.elapsedRealtimeNanos()} host destroyed finishing=$isFinishing")
        }
        super.onDestroy()
    }
}
