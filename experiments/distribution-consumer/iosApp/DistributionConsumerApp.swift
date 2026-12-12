import DistributionConsumerShared
import SwiftUI
import UIKit

@main
struct DistributionConsumerApp: App {
    var body: some Scene {
        WindowGroup { ComposePage() }
    }
}

private struct ComposePage: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        let controller = ConsumerViewControllerKt.consumerViewController()
        let arguments = ProcessInfo.processInfo.arguments
        if arguments.contains("--dark-glass") {
            controller.overrideUserInterfaceStyle = .dark
        }
        if arguments.contains("--inspect-glass") {
            context.coordinator.inspect(controller)
        }
        return controller
    }

    func updateUIViewController(_ controller: UIViewController, context: Context) {}

    func makeCoordinator() -> NativeGlassInspection { NativeGlassInspection() }
}

private final class NativeGlassInspection {
    private final class Observation {
        weak var button: UIButton?
        let label: String

        init(_ button: UIButton, label: String) {
            self.button = button
            self.label = label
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
                for case let button as UIButton in glass.contentView.subviews {
                    guard let label = button.accessibilityLabel else { continue }
                    let id = ObjectIdentifier(button)
                    visible[id] = controls[id] ?? Observation(button, label: label)
                    if controls[id] == nil {
                        let appearance = button.traitCollection.userInterfaceStyle == .dark ? "dark" : "light"
                        NSLog("AdaptiveGlass distribution factory: \(type(of: effect)) [\(label)] \(appearance)")
                    }
                }
            }
            view.subviews.forEach(visit)
        }

        visit(root)
        for (id, observation) in controls where visible[id] == nil && (observation.button?.allTargets.isEmpty ?? true) {
            NSLog("AdaptiveGlass distribution probe released [\(observation.label)]")
        }
        for (id, observation) in controls where visible[id] == nil && observation.button?.allTargets.isEmpty == false {
            visible[id] = observation
        }
        controls = visible
    }
}
