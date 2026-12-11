import AdaptiveGlassSample
import SwiftUI
import UIKit

@main
struct AdaptiveGlassApp: App {
    var body: some Scene {
        WindowGroup {
            ComposeSampleView().ignoresSafeArea()
        }
    }
}

private struct ComposeSampleView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        SampleViewControllerKt.sampleViewController()
    }

    func updateUIViewController(_ uiViewController: UIViewController, context: Context) {}
}
