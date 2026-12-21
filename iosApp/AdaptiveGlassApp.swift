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
    private let showContainer: Bool
    private let showShowcase: Bool
    private let showToolbarFab: Bool
    private let showG2Regression: Bool
    private let showNativeNavigation: Bool

    private enum Page { case counter, showcase, compose, native }

    init() {
        let arguments = ProcessInfo.processInfo.arguments
        let showUIKit = !arguments.contains("--probe-swiftui-only")
        let showSwiftUI = !arguments.contains("--probe-uikit-only")
        self.showUIKit = showUIKit
        self.showSwiftUI = showSwiftUI
        showSurface = arguments.contains("--surface-probe")
        showContainer = arguments.contains("--container-probe")
        showShowcase = arguments.contains("--showcase")
        showToolbarFab = arguments.contains("--toolbar-fab-probe")
        showG2Regression = arguments.contains("--g2-regression-probe")
        showNativeNavigation = arguments.contains("--native-navigation-probe")
        _page = State(initialValue: showUIKit && showSwiftUI ? .counter : .compose)
    }

    var body: some Scene {
        WindowGroup {
            if showNativeNavigation {
                NativeNavigationProbeView()
            } else if showG2Regression {
                ComposeSampleView {
                    G2RegressionProbeControllerKt.g2RegressionProbeViewController(inspectNative: inspectG2Regression)
                }
            } else if showToolbarFab {
                ComposeSampleView {
                    ToolbarFabProbeControllerKt.toolbarFabProbeViewController(inspectNative: inspectToolbarFab)
                }
            } else if showShowcase {
                ComposeSampleView {
                    ShowcaseControllerKt.showcaseViewController(inspectNative: inspectShowcase)
                }
            } else if showContainer {
                ComposeSampleView {
                    ContainerProbeControllerKt.containerProbeViewController(inspectNative: inspectContainer)
                }
            } else if showSurface {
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
                Button("Showcase") { page = .showcase }
                Spacer()
                Button("CMP glass") { page = .compose }
                Spacer()
                Button("Native control") { page = .native }
            }
            .padding()
            switch page {
            case .counter:
                ComposeSampleView(makeController: SampleViewControllerKt.sampleViewController)
            case .showcase:
                ComposeSampleView {
                    ShowcaseControllerKt.showcaseViewController(inspectNative: inspectShowcase)
                }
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

@MainActor private var inspectedToolbar: WeakRef<UIVisualEffectView> = WeakRef()
@MainActor private var inspectedFab: WeakRef<UIVisualEffectView> = WeakRef()

@MainActor
private func inspectToolbarFab() -> String {
    let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        .flatMap(\.windows).filter(\.isKeyWindow)
    var toolbarView: UIVisualEffectView?
    var fabView: UIVisualEffectView?
    var toolbarButtons: [UIButton] = []
    var fabButton: UIButton?
    var titleLabel: UILabel?

    func visit(_ view: UIView) {
        if let effectView = view as? UIVisualEffectView {
            let buttons = effectView.contentView.subviews.compactMap { $0 as? UIButton }
            if let label = effectView.contentView.subviews.compactMap({ $0 as? UILabel }).first {
                toolbarView = effectView
                titleLabel = label
                toolbarButtons = buttons
            } else if buttons.count == 1, buttons[0].accessibilityLabel == "Create item" {
                fabView = effectView
                fabButton = buttons[0]
            }
        }
        view.subviews.forEach(visit)
    }
    windows.forEach(visit)

    let mounted = [toolbarView, fabView].compactMap { $0 }.count
    if mounted == 0 {
        let toolbarView = inspectedToolbar.value
        let fabView = inspectedFab.value
        let oldFabButton = fabView?.contentView.subviews.compactMap { $0 as? UIButton }.first
        let toolbarReleased = toolbarView == nil || toolbarView?.effect == nil
            || !(toolbarView?.contentView.subviews.compactMap { $0 as? UIButton }.contains { !$0.allTargets.isEmpty } ?? false)
        let fabReleased = fabView == nil || fabView?.effect == nil || (oldFabButton?.allTargets.isEmpty ?? true)
        let summary = "mounted=0 toolbarReleased=\(toolbarReleased) fabReleased=\(fabReleased)"
        probeLog.info("ToolbarFab native: \(summary, privacy: .public)")
        return summary
    }

    guard let tb = toolbarView, let tbEffect = tb.effect,
          let fab = fabView, let fabEffect = fab.effect,
          let label = titleLabel, let title = label.text,
          let fabControl = fabButton, toolbarButtons.count == 3, mounted == 2 else {
        return "mounted=\(mounted) incomplete toolbar=\(toolbarView != nil) fab=\(fabView != nil) buttons=\(toolbarButtons.count)"
    }
    let toolbarLife = inspectedToolbar.value === tb ? "same" : "new"
    let fabLife = inspectedFab.value === fab ? "same" : "new"
    inspectedToolbar.value = tb
    inspectedFab.value = fab
    let tbType = String(describing: Swift.type(of: tbEffect))
    let fabType = String(describing: Swift.type(of: fabEffect))
    let appearance = tb.traitCollection.userInterfaceStyle == .dark ? "dark" : "light"
    let clipped = label.intrinsicContentSize.width > label.bounds.width + 0.5
    let summary = "mounted=2 toolbar=\(tbType) \(Int(tb.bounds.width.rounded()))x\(Int(tb.bounds.height.rounded())) r0 \(appearance) \(toolbarLife) buttons=3 titleClipped=\(clipped) title=\(title) fab=\(fabType) \(Int(fab.bounds.width.rounded()))x\(Int(fab.bounds.height.rounded())) r\(Int(fab.layer.cornerRadius.rounded())) \(appearance) \(fabLife) fabEnabled=\(fabControl.isEnabled)"
    probeLog.info("ToolbarFab native: \(summary, privacy: .public)")
    return summary
}

@MainActor
private func inspectG2Regression() -> String {
    let toolbarFab = inspectToolbarFab()
    let container = inspectContainer()
    let summary = "g2 toolbarFab=(\(toolbarFab)) container=(\(container))"
    probeLog.info("G2 regression native: \(summary, privacy: .public)")
    return summary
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

@MainActor private var inspectedContainer: WeakRef<UIVisualEffectView> = WeakRef()
@MainActor private var inspectedContainerChildren: [WeakRef<UIVisualEffectView>] = []
@MainActor private var containerInspectionCount = 0

@MainActor
private func inspectContainer() -> String {
    containerInspectionCount += 1
    let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        .flatMap(\.windows).filter(\.isKeyWindow)
    var effectViews: [UIVisualEffectView] = []
    func visit(_ view: UIView) {
        if let effectView = view as? UIVisualEffectView {
            effectViews.append(effectView)
        }
        view.subviews.forEach(visit)
    }
    windows.forEach(visit)

    var container: UIVisualEffectView?
    if #available(iOS 26.0, *) {
        container = effectViews.first { $0.effect is UIGlassContainerEffect }
    }
    let children = (container?.contentView.subviews.compactMap { $0 as? UIVisualEffectView } ?? [])
        .sorted {
            if $0.frame.minX != $1.frame.minX { return $0.frame.minX < $1.frame.minX }
            return $0.frame.minY < $1.frame.minY
        }
    let standalone = effectViews.filter { view in
        guard view !== container, !children.contains(where: { $0 === view }) else { return false }
        return Int(view.layer.cornerRadius.rounded()) == 20
    }

    if let container {
        inspectedContainer.value = container
        inspectedContainerChildren = children.map { child in
            let reference = WeakRef<UIVisualEffectView>()
            reference.value = child
            return reference
        }
        var spacing: CGFloat = -1
        if #available(iOS 26.0, *), let effect = container.effect as? UIGlassContainerEffect {
            spacing = effect.spacing
        }
        let sizes = children.map {
            "\(Int($0.bounds.width.rounded()))x\(Int($0.bounds.height.rounded()))"
        }.joined(separator: "+")
        let frames = children.map {
            let frame = $0.frame
            return "\(Int(frame.minX.rounded())),\(Int(frame.minY.rounded())),\(Int(frame.width.rounded()))x\(Int(frame.height.rounded()))"
        }.joined(separator: "+")
        let interaction = container.isUserInteractionEnabled ? 1 : 0
        let clips = container.clipsToBounds ? 1 : 0
        let details = "#\(containerInspectionCount) container=UIGlassContainerEffect spacing=\(Int(spacing.rounded())) children=\(children.count) sizes=\(sizes) frames=\(frames) standalone=\(standalone.count) interact=\(interaction) clips=\(clips)"
        probeLog.info("Container native view: \(details, privacy: .public)")
        return details
    }

    let containerReleased = inspectedContainer.value == nil || inspectedContainer.value?.effect == nil
    let childrenReleased = inspectedContainerChildren.allSatisfy {
        $0.value == nil || $0.value?.effect == nil
    }
    let types = standalone.compactMap { view -> String? in
        guard let effect = view.effect else { return nil }
        return String(describing: Swift.type(of: effect))
    }.joined(separator: "+")
    let details = "#\(containerInspectionCount) container=none standalone=\(standalone.count) standaloneTypes=\(types) containerReleased=\(containerReleased) childrenReleased=\(childrenReleased)"
    probeLog.info("Container native view: \(details, privacy: .public)")
    return details
}

@MainActor private var inspectedShowcaseSurface: WeakRef<UIVisualEffectView> = WeakRef()
@MainActor private var inspectedShowcaseButton: WeakRef<UIVisualEffectView> = WeakRef()
@MainActor private var inspectedShowcaseButtonControl: WeakRef<UIButton> = WeakRef()
@MainActor private var inspectedShowcaseIcon: WeakRef<UIVisualEffectView> = WeakRef()
@MainActor private var inspectedShowcaseIconControl: WeakRef<UIButton> = WeakRef()

private final class WeakRef<T: AnyObject> {
    weak var value: T?
}

@MainActor
private func inspectShowcase() -> String {
    let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        .flatMap(\.windows).filter(\.isKeyWindow)
    var surfaceView: UIVisualEffectView?
    var buttonView: UIVisualEffectView?
    var buttonControl: UIButton?
    var iconView: UIVisualEffectView?
    var iconControl: UIButton?

    func visit(_ view: UIView) {
        if let effectView = view as? UIVisualEffectView {
            if Int(effectView.layer.cornerRadius.rounded()) == 20,
               !effectView.isUserInteractionEnabled,
               effectView.contentView.subviews.isEmpty {
                surfaceView = effectView
            } else {
                for case let btn as UIButton in effectView.contentView.subviews {
                    if btn.accessibilityLabel == "Collect" {
                        buttonView = effectView
                        buttonControl = btn
                    } else if btn.accessibilityLabel == "Quick add" {
                        iconView = effectView
                        iconControl = btn
                    }
                }
            }
        }
        view.subviews.forEach(visit)
    }

    windows.forEach(visit)
    let mounted = [surfaceView, buttonView, iconView].compactMap { $0 }.count
    if mounted == 0 {
        let surfaceReleased = inspectedShowcaseSurface.value == nil || inspectedShowcaseSurface.value?.effect == nil
        let buttonReleased = inspectedShowcaseButtonControl.value == nil || (inspectedShowcaseButtonControl.value?.allTargets.isEmpty ?? true)
        let iconReleased = inspectedShowcaseIconControl.value == nil || (inspectedShowcaseIconControl.value?.allTargets.isEmpty ?? true)
        let summary = "mounted=0 surfaceReleased=\(surfaceReleased) buttonReleased=\(buttonReleased) iconReleased=\(iconReleased)"
        probeLog.info("Showcase native: \(summary, privacy: .public)")
        return summary
    }

    guard let sView = surfaceView, let sEffect = sView.effect,
          let bView = buttonView, let bEffect = bView.effect, let bBtn = buttonControl,
          let iView = iconView, let iEffect = iView.effect, let iBtn = iconControl else {
        let summary = "mounted=\(mounted) incomplete surface=\(surfaceView != nil) button=\(buttonView != nil) icon=\(iconView != nil)"
        probeLog.info("Showcase native: \(summary, privacy: .public)")
        return summary
    }

    func describe(_ view: UIVisualEffectView, _ effect: UIVisualEffect, previous: WeakRef<UIVisualEffectView>, includeRadius: Bool) -> String {
        let life = previous.value === view ? "same" : "new"
        previous.value = view
        let type = String(describing: Swift.type(of: effect))
        let w = Int(view.bounds.width.rounded())
        let h = Int(view.bounds.height.rounded())
        let app = view.traitCollection.userInterfaceStyle == .dark ? "dark" : "light"
        if includeRadius {
            let r = view.clipsToBounds ? Int(view.layer.cornerRadius.rounded()) : 0
            return "\(type) \(w)x\(h) r\(r) \(app) \(life)"
        }
        return "\(type) \(w)x\(h) \(app) \(life)"
    }

    let sDesc = describe(sView, sEffect, previous: inspectedShowcaseSurface, includeRadius: true)
    let bDesc = describe(bView, bEffect, previous: inspectedShowcaseButton, includeRadius: false)
    let iDesc = describe(iView, iEffect, previous: inspectedShowcaseIcon, includeRadius: false)
    inspectedShowcaseButtonControl.value = bBtn
    inspectedShowcaseIconControl.value = iBtn
    let summary = "mounted=3 surface=\(sDesc) button=\(bDesc) icon=\(iDesc)"
    probeLog.info("Showcase native: \(summary, privacy: .public)")
    return summary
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
