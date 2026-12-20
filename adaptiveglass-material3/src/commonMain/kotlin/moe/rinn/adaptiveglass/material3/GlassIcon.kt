package moe.rinn.adaptiveglass.material3

import moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi

/**
 * Semantic icons for explicit glass controls. Supply the accessible label separately.
 *
 * [Back] is an additive enum entry. It is binary-additive, but adding an enum
 * entry is not source-compatible with an exhaustive `when` that has no `else`:
 * after upgrading, that source must add a [Back] branch or an `else` branch.
 * This API remains experimental.
 */
@ExperimentalAdaptiveGlassApi
public enum class GlassIcon {
    /** Add an item or increase a value. */
    Add,

    /** A droplet symbol. */
    Drop,

    /**
     * Return to the previous location. Navigation ownership remains with the caller.
     *
     * Adding this entry can require a source update to an exhaustive `when`;
     * see [GlassIcon].
     */
    Back,
}
