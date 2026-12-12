import UIKit

@objc(AGDistributionEffectFactory)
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
}
