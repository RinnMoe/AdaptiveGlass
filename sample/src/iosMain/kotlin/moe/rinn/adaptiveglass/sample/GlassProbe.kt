package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.UIKitInteropInteractionMode
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitView
import androidx.compose.ui.viewinterop.UIKitViewController
import androidx.compose.ui.window.ComposeUIViewController
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.ObjCAction
import platform.Foundation.NSLog
import platform.Foundation.NSSelectorFromString
import platform.UIKit.UIControlEventTouchUpInside
import platform.UIKit.UIButton
import platform.UIKit.UIButtonTypeSystem
import platform.UIKit.UIColor
import platform.UIKit.UIImage
import platform.UIKit.UIVisualEffect
import platform.UIKit.UIVisualEffectView
import platform.UIKit.UIViewAutoresizingFlexibleHeight
import platform.UIKit.UIViewAutoresizingFlexibleWidth
import platform.UIKit.UIViewController
import platform.darwin.NSObject

interface SwiftGlassHost {
    fun controller(): UIViewController
    fun update(enabled: Boolean, onTap: GlassProbeAction)
    fun clearCallback()
}

fun interface GlassProbeAction {
    fun invoke()
}

@OptIn(ExperimentalForeignApi::class)
private class UIKitGlassProbe(effect: UIVisualEffect) {
    val view = UIVisualEffectView(effect)
    private val button = UIButton.buttonWithType(UIButtonTypeSystem)
    private val action = ButtonAction()

    private class ButtonAction : NSObject() {
        var callback: (() -> Unit)? = null

        @ObjCAction
        fun tap() {
            callback?.invoke()
        }
    }

    init {
        view.layer.cornerRadius = 22.0
        view.clipsToBounds = true
        button.setFrame(view.contentView.bounds)
        button.autoresizingMask = UIViewAutoresizingFlexibleWidth or UIViewAutoresizingFlexibleHeight
        button.setTitle("UIKit", platform.UIKit.UIControlStateNormal)
        button.setImage(UIImage.systemImageNamed("drop"), platform.UIKit.UIControlStateNormal)
        button.addTarget(action, NSSelectorFromString("tap"), UIControlEventTouchUpInside)
        view.contentView.addSubview(button)
        NSLog("GlassProbe UIKit created")
    }

    fun update(enabled: Boolean, dark: Boolean, onTap: () -> Unit) {
        button.enabled = enabled
        val foreground = if (dark) UIColor.whiteColor else UIColor.blackColor
        button.setTitleColor(foreground, platform.UIKit.UIControlStateNormal)
        button.tintColor = foreground
        action.callback = onTap
    }

    fun releaseCallback() {
        action.callback = null
        NSLog("GlassProbe UIKit callback released")
    }
}

@OptIn(ExperimentalComposeUiApi::class)
fun glassProbeViewController(
    useGlass: Boolean,
    makeUIKitEffect: (() -> UIVisualEffect)?,
    makeSwiftHost: (() -> SwiftGlassHost)?,
): UIViewController = ComposeUIViewController {
    var phase by remember { mutableStateOf(false) }
    var enabled by remember { mutableStateOf(true) }
    var multiplier by remember { mutableStateOf(1) }
    var wide by remember { mutableStateOf(false) }
    var overlay by remember { mutableStateOf(true) }
    var uiKitCount by remember { mutableStateOf(0) }
    var swiftCount by remember { mutableStateOf(0) }
    var materialCount by remember { mutableStateOf(0) }

    val dark = isSystemInDarkTheme()
    val material = if (dark) darkColorScheme() else lightColorScheme()
    MaterialTheme(colorScheme = material) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(12.dp)) {
            Text(if (useGlass) "iOS Liquid Glass" else "Legacy native material", color = material.onBackground)
            Text("UIKit: $uiKitCount | SwiftUI: $swiftCount | Material: $materialCount", color = material.onBackground)
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Button(onClick = { phase = !phase }) { Text("Shift stripes") }
                Button(onClick = { enabled = !enabled }) { Text(if (enabled) "Disable" else "Enable") }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Button(onClick = { wide = !wide }) { Text(if (wide) "Narrow" else "Wide") }
                Button(onClick = { multiplier = if (multiplier == 1) 2 else 1 }) {
                    Text("Step $multiplier")
                }
            }
            Button(onClick = { overlay = !overlay }) {
                Text(if (overlay) "Placement: overlay" else "Placement: underlay")
            }

            val scroll = rememberScrollState()
            val properties = UIKitInteropProperties(
                interactionMode = UIKitInteropInteractionMode.NonCooperative,
                isNativeAccessibilityEnabled = true,
                placedAsOverlay = overlay,
            )
            val buttonWidth = if (wide) 226.dp else 166.dp
            // Compare both hosts over the same scrolling Compose canvas.
            Box(Modifier.fillMaxWidth().height(210.dp)) {
                val ink = if (dark) Color(0xFF171A22) else Color(0xFFF3F5FF)
                Row(Modifier.fillMaxSize().horizontalScroll(scroll)) {
                    Canvas(Modifier.width(900.dp).height(210.dp)) {
                        val stripe = 48.dp.toPx()
                        val colors = listOf(Color(0xFFFF315B), Color(0xFF00E9BA), Color(0xFF254CFF), Color(0xFFFFCB30))
                        val shift = if (phase) 1 else 0
                        for (i in 0..20) {
                            drawRect(colors[(i + shift) % colors.size], Offset(i * stripe, 0f), Size(stripe, size.height))
                            drawRect(ink, Offset(i * stripe, 0f), Size(3.dp.toPx(), size.height))
                        }
                    }
                }
                if (makeUIKitEffect != null) {
                    val probe = remember { UIKitGlassProbe(makeUIKitEffect()) }
                    UIKitView(
                        factory = { probe.view },
                        modifier = Modifier.align(Alignment.TopCenter).offset(y = 28.dp).width(buttonWidth).height(48.dp),
                        update = {
                            val step = multiplier
                            probe.update(enabled, dark) { uiKitCount += step }
                        },
                        onRelease = { probe.releaseCallback() },
                        properties = properties,
                    )
                }
                if (makeSwiftHost != null) {
                    val swiftHost = remember { makeSwiftHost() }
                    UIKitViewController(
                        factory = { swiftHost.controller() },
                        modifier = Modifier.align(Alignment.TopCenter).offset(y = 106.dp).width(buttonWidth).height(48.dp),
                        update = {
                            val step = multiplier
                            swiftHost.update(enabled) { swiftCount += step }
                        },
                        onRelease = { swiftHost.clearCallback() },
                        properties = properties,
                    )
                }
            }
            Button(onClick = { materialCount += multiplier }, enabled = enabled) {
                Text("Material 3")
            }
        }
    }
}
