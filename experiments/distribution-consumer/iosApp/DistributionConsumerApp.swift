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
        ConsumerViewControllerKt.consumerViewController()
    }

    func updateUIViewController(_ controller: UIViewController, context: Context) {}
}
