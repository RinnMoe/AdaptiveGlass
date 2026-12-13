package moe.rinn.adaptiveglass.sample.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.core.view.WindowCompat
import moe.rinn.adaptiveglass.GlassHost
import moe.rinn.adaptiveglass.sample.AdaptiveGlassShowcase
import moe.rinn.adaptiveglass.sample.SurfaceProbe

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val bars = WindowCompat.getInsetsController(window, window.decorView)
        val surfaceProbe = intent.getBooleanExtra("surface-probe", false)
        val showcase = intent.getBooleanExtra("showcase", false)
        setContent {
            if (showcase) {
                AdaptiveGlassShowcase(
                    host = GlassHost.AndroidBackdrop,
                    onDarkChanged = { dark ->
                        bars.isAppearanceLightStatusBars = !dark
                        bars.isAppearanceLightNavigationBars = !dark
                    },
                )
            } else if (surfaceProbe) {
                SurfaceProbe(GlassHost.AndroidBackdrop)
            } else AndroidSample { dark ->
                bars.isAppearanceLightStatusBars = !dark
                bars.isAppearanceLightNavigationBars = !dark
            }
        }
    }
}
