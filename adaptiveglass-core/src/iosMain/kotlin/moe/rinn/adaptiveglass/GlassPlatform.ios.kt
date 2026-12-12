package moe.rinn.adaptiveglass

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.useContents
import platform.Foundation.NSProcessInfo

@OptIn(ExperimentalForeignApi::class)
internal actual fun currentPlatformGlassMaterial(): GlassMaterial =
    NSProcessInfo.processInfo.operatingSystemVersion.useContents {
        appleGlassMaterial(majorVersion, minorVersion)
    }

@Composable
public actual fun GlassBackdrop(
    background: Color,
    dark: Boolean,
    content: @Composable () -> Unit,
): Unit = content()
