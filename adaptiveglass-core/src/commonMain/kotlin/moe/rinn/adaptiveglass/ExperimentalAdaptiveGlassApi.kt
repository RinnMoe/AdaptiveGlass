package moe.rinn.adaptiveglass

/** Marks an extension API whose signature or behavior may change during development. */
@RequiresOptIn(level = RequiresOptIn.Level.WARNING)
@Retention(AnnotationRetention.BINARY)
public annotation class ExperimentalAdaptiveGlassApi
