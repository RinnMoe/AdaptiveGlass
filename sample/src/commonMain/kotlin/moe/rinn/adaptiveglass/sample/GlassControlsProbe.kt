package moe.rinn.adaptiveglass.sample

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi
import moe.rinn.adaptiveglass.material3.GlassButton
import moe.rinn.adaptiveglass.material3.GlassControlsBackdrop
import moe.rinn.adaptiveglass.material3.GlassIcon
import moe.rinn.adaptiveglass.material3.GlassIconButton

@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
fun GlassControlsProbe(dark: Boolean, enabled: Boolean) {
    var visible by remember { mutableStateOf(false) }
    var textTaps by remember { mutableIntStateOf(0) }
    var iconTaps by remember { mutableIntStateOf(0) }

    TextButton(onClick = { visible = !visible }) {
        Text(if (visible) "Hide glass controls" else "Try glass controls")
    }
    if (visible) {
        Text("Button: $textTaps | Icon: $iconTaps")
        GlassControlsBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                GlassButton("Add drop", { textTaps++ }, enabled = enabled, icon = GlassIcon.Drop)
                GlassIconButton(GlassIcon.Add, "Add item", { iconTaps++ }, enabled = enabled)
            }
        }
    }
}
