import UIKit

@objc(AGGlassEffectFactory)
public final class GlassEffectFactory: NSObject {
    @MainActor @objc(makeEffect)
    public static func makeEffect() -> UIVisualEffect {
        if #available(iOS 26.0, *) {
            let effect = UIGlassEffect(style: .regular)
            effect.isInteractive = true
            return effect
        }
        return UIBlurEffect(style: .systemMaterial)
    }

    @MainActor @objc(makeContainerEffectWithSpacing:)
    public static func makeContainerEffect(spacing: CGFloat) -> UIVisualEffect? {
        if #available(iOS 26.0, *) {
            let effect = UIGlassContainerEffect()
            effect.spacing = max(0, spacing)
            return effect
        }
        return nil
    }
}
