package moe.rinn.adaptiveglass.material3

import platform.UIKit.UIImage

internal fun GlassIcon.uiImage(): UIImage? = when (this) {
    GlassIcon.Add -> UIImage.systemImageNamed("plus")
    GlassIcon.Drop -> UIImage.systemImageNamed("drop")
    GlassIcon.Back -> UIImage.systemImageNamed("chevron.backward")
}
