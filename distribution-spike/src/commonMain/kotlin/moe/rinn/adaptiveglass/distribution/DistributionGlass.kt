package moe.rinn.adaptiveglass.distribution

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

/** Experimental backdrop used by this distribution probe. */
@Composable
expect fun DistributionBackdrop(content: @Composable () -> Unit)

/** Fixed-label experimental control used to exercise the published native implementation. */
@Composable
expect fun DistributionGlassButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
)
