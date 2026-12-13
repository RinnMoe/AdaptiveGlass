import AdaptiveGlassSample
import SwiftUI
import UIKit
import os

private let probeLog = Logger(subsystem: "moe.rinn.adaptiveglass.sample.ios", category: "GlassProbe")

@main
struct AdaptiveGlassApp: App {
    @State private var page: Page
    private let showUIKit: Bool
    private let showSwiftUI: Bool
    private let showSurface: Bool

    private enum Page { case counter, compose, native }

    init() {
        let arguments = ProcessInfo.processInfo.arguments
        let showUIKit = !arguments.contains("--probe-swiftui-only")
        let showSwiftUI = !arguments.contains("--probe-uikit-only")
        self.showUIKit = showUIKit
        self.showSwiftUI = showSwiftUI
        showSurface = arguments.contains("--surface-probe")
        _page = State(initialValue: showUIKit && showSwiftUI ? .counter : .compose)
    }

    var body: some Scene {
        WindowGroup {
            if showSurface {
                ComposeSampleView {
                    SurfaceProbeControllerKt.surfaceProbeViewController(inspectNative: inspectSurface)
                }
            } else {
                probeNavigation
            }
        }
    }

    private var probeNavigation: some View {
        VStack(spacing: 0) {
            HStack {
                Button("Counter") { page = .counter }
                Spacer()
                Button("CMP glass") { page = .compose }
                Spacer()
                Button("Native control") { page = .native }
            }
            .padding()
            switch page {
            case .counter:
                ComposeSampleView(makeController: SampleViewControllerKt.sampleViewController)
            case .compose:
                ComposeSampleView {
                    GlassProbeKt.glassProbeViewController(
                        useGlass: supportsGlass,
                        showUIKit: showUIKit,
                        makeSwiftHost: showSwiftUI ? { SwiftProbeHost() } : nil
                    )
                }
            case .native:
                NativeReference()
            }
        }
    }
}

@MainActor private weak var inspectedSurface: UIVisualEffectView?

@MainActor
private func inspectSurface() -> String {
    let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        .flatMap(\.windows).filter(\.isKeyWindow)
    func panel(in view: UIView) -> UIVisualEffectView? {
        if let material = view as? UIVisualEffectView, material.layer.cornerRadius == 20 {
            return material
        }
        return view.subviews.lazy.compactMap { panel(in: $0) }.first
    }
    guard let view = windows.lazy.compactMap({ panel(in: $0) }).first else {
        return inspectedSurface?.effect == nil ? "No native surface" : "Detached surface still has an effect"
    }
    guard let effect = view.effect else { return "Native surface has no effect" }
    let lifetime = inspectedSurface === view ? "same" : "new"
    inspectedSurface = view
    let type = String(describing: Swift.type(of: effect))
    let radius = view.clipsToBounds ? Int(view.layer.cornerRadius) : 0
    let appearance = view.traitCollection.userInterfaceStyle == .dark ? "dark" : "light"
    let details = "\(type) \(Int(view.bounds.width.rounded()))x\(Int(view.bounds.height.rounded())) r\(radius) \(appearance) \(lifetime)"
    probeLog.info("Surface native view: \(details, privacy: .public)")
    return details
}

private var supportsGlass: Bool {
    if #available(iOS 26.0, *) { return true }
    return false
}

private struct ComposeSampleView: UIViewControllerRepresentable {
    let makeController: () -> UIViewController

    func makeUIViewController(context: Context) -> UIViewController { makeController() }
    func updateUIViewController(_ uiViewController: UIViewController, context: Context) {}
}

private final class SwiftProbeModel: ObservableObject {
    @Published var enabled = true
    var onTap: (() -> Void)?
}

private struct SwiftProbeButton: View {
    @ObservedObject var model: SwiftProbeModel

    var body: some View {
        Group {
            if #available(iOS 26.0, *) {
                button.glassEffect(.regular.interactive(model.enabled), in: .rect(cornerRadius: 22))
            } else {
                button.background(.regularMaterial, in: RoundedRectangle(cornerRadius: 22))
            }
        }
        .disabled(!model.enabled)
    }

    private var button: some View {
        Button {
            model.onTap?()
        } label: {
            Label("SwiftUI", systemImage: "drop")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("probe.swiftui")
    }
}

private final class ProbeHostingController: UIHostingController<SwiftProbeButton> {
    deinit { probeLog.info("SwiftUI controller deinitialized") }
}

private final class SwiftProbeHost: NSObject, SwiftGlassHost {
    private let model = SwiftProbeModel()
    private lazy var host: UIViewController = {
        let controller = ProbeHostingController(rootView: SwiftProbeButton(model: model))
        controller.view.backgroundColor = .clear
        probeLog.info("SwiftUI controller created")
        return controller
    }()

    func controller() -> UIViewController { host }

    func update(enabled: Bool, onTap: GlassProbeAction) {
        model.onTap = { onTap.invoke() }
        if model.enabled != enabled { model.enabled = enabled }
    }

    func clearCallback() {
        model.onTap = nil
        probeLog.info("SwiftUI callback released")
    }
}

private struct NativeReference: View {
    @State private var phase = false
    @State private var taps = 0
    @StateObject private var model = SwiftProbeModel()
    @Environment(\.colorScheme) private var colorScheme

    private let colors: [Color] = [
        Color(red: 1, green: 49.0 / 255, blue: 91.0 / 255),
        Color(red: 0, green: 233.0 / 255, blue: 186.0 / 255),
        Color(red: 37.0 / 255, green: 76.0 / 255, blue: 1),
        Color(red: 1, green: 203.0 / 255, blue: 48.0 / 255)
    ]

    var body: some View {
        VStack(alignment: .leading) {
            Text("Native background")
            Text("SwiftUI: \(taps)")
            Button("Shift stripes") { phase.toggle() }
            GeometryReader { proxy in
                ZStack(alignment: .top) {
                    HStack(spacing: 0) {
                        ForEach(0..<21) { index in
                            Rectangle()
                                .fill(colors[(index + (phase ? 1 : 0)) % colors.count])
                                .overlay(alignment: .leading) {
                                    Rectangle()
                                        .fill(colorScheme == .dark ? .black : .white)
                                        .frame(width: 3)
                                }
                                .frame(width: 48)
                        }
                    }
                    .frame(width: proxy.size.width, alignment: .leading)
                    .clipped()
                    UIKitReference()
                        .frame(width: 166, height: 48)
                        .padding(.top, 28)
                    SwiftProbeButton(model: model)
                        .frame(width: 166, height: 48)
                        .padding(.top, 106)
                }
            }
            .frame(height: 210)
            Spacer()
        }
        .padding(12)
        .onAppear { model.onTap = { taps += 1 } }
        .onDisappear { model.onTap = nil }
    }
}

private struct UIKitReference: UIViewRepresentable {
    func makeUIView(context: Context) -> UIVisualEffectView {
        let view = GlassProbeKt.makeUIKitReferenceView()
        view.layer.cornerRadius = 22
        view.clipsToBounds = true
        return view
    }

    func updateUIView(_ view: UIVisualEffectView, context: Context) {}
}
