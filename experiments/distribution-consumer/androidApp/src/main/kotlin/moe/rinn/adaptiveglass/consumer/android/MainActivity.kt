package moe.rinn.adaptiveglass.consumer.android

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import moe.rinn.adaptiveglass.consumer.ConsumerPage
import moe.rinn.adaptiveglass.consumer.AndroidConsumerNavigationApp
import moe.rinn.adaptiveglass.consumer.ConsumerNavigationLayout

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val navigation = intent.getBooleanExtra("consumer-navigation", false)
        val initialLayout = if (intent.getStringExtra("navigation-layout") == "floating") {
            ConsumerNavigationLayout.Floating
        } else {
            ConsumerNavigationLayout.Material
        }
        val useGlassHost = intent.getStringExtra("navigation-host") != "none"
        val rtl = intent.getBooleanExtra("navigation-rtl", false)
        if (navigation) {
            Log.i("AGConsumerNav", "activity created restored=${savedInstanceState != null}")
        }
        setContent {
            if (navigation) {
                AndroidConsumerNavigationApp(
                    initialLayout = initialLayout,
                    initialUseGlassHost = useGlassHost,
                    initialRtl = rtl,
                    onRequestRecreate = { recreate() },
                    onLog = { message -> Log.i("AGConsumerNav", message) },
                )
            } else {
                ConsumerPage()
            }
        }
    }
}
