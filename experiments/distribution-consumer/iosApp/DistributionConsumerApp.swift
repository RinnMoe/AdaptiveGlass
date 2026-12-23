import DistributionConsumerShared
import SwiftUI
import UIKit

@main
struct DistributionConsumerApp: App {
    var body: some Scene {
        WindowGroup { ConsumerRootView() }
    }
}

private struct ConsumerRootView: View {
    var body: some View {
        if ProcessInfo.processInfo.arguments.contains("--consumer-navigation") {
            ConsumerNativeNavigationHostView()
        } else {
            ComposePage()
        }
    }
}

private struct ComposePage: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        let controller = ConsumerViewControllerKt.consumerViewController()
        if ProcessInfo.processInfo.arguments.contains("--inspect-glass") {
            context.coordinator.inspect(controller)
        }
        return controller
    }

    func updateUIViewController(_ controller: UIViewController, context: Context) {}

    func makeCoordinator() -> NativeGlassInspection { NativeGlassInspection() }
}

private final class NativeGlassInspection {
    private final class Observation {
        weak var effectView: UIVisualEffectView?
        weak var button: UIButton?
        let isButton: Bool
        let label: String

        init(_ effectView: UIVisualEffectView, button: UIButton? = nil, label: String) {
            self.effectView = effectView
            self.button = button
            self.isButton = button != nil
            self.label = label
        }

        var isReleased: Bool {
            if isButton {
                return button?.allTargets.isEmpty ?? true
            }
            return effectView?.effect == nil
        }
    }

    private var timer: Timer?
    private var controls: [ObjectIdentifier: Observation] = [:]

    func inspect(_ controller: UIViewController) {
        timer = Timer.scheduledTimer(withTimeInterval: 0.15, repeats: true) { [weak self, weak controller] _ in
            MainActor.assumeIsolated {
                guard let view = controller?.viewIfLoaded else { return }
                self?.check(view)
            }
        }
    }

    deinit { timer?.invalidate() }

    @MainActor
    private func check(_ root: UIView) {
        var visible: [ObjectIdentifier: Observation] = [:]

        func visit(_ view: UIView) {
            if let glass = view as? UIVisualEffectView, let effect = glass.effect {
                if Int(glass.layer.cornerRadius.rounded()) == 20,
                   !glass.isUserInteractionEnabled,
                   glass.contentView.subviews.isEmpty {
                    let id = ObjectIdentifier(glass)
                    visible[id] = controls[id] ?? Observation(glass, label: "GlassSurface")
                    if controls[id] == nil {
                        let appearance = glass.traitCollection.userInterfaceStyle == .dark ? "dark" : "light"
                        NSLog("AdaptiveGlass distribution factory: \(type(of: effect)) [GlassSurface] \(appearance)")
                    }
                } else {
                    for case let button as UIButton in glass.contentView.subviews {
                        guard let label = button.accessibilityLabel else { continue }
                        let id = ObjectIdentifier(button)
                        visible[id] = controls[id] ?? Observation(glass, button: button, label: label)
                        if controls[id] == nil {
                            let appearance = button.traitCollection.userInterfaceStyle == .dark ? "dark" : "light"
                            NSLog("AdaptiveGlass distribution factory: \(type(of: effect)) [\(label)] \(appearance)")
                        }
                    }
                }
            }
            view.subviews.forEach(visit)
        }

        visit(root)
        for (id, observation) in controls where visible[id] == nil && observation.isReleased {
            NSLog("AdaptiveGlass distribution probe released [\(observation.label)]")
        }
        for (id, observation) in controls where visible[id] == nil && !observation.isReleased {
            visible[id] = observation
        }
        controls = visible
    }
}
