import AdaptiveGlassSample
import SwiftUI
import UIKit
import os

private let nativeNavigationProbeLog = Logger(
    subsystem: "moe.rinn.adaptiveglass.sample.ios",
    category: "NativeNavigationProbe"
)
private let nativeNavigationSnapshotKey = "adaptiveglass.sample.nativeNavigationSnapshot.v1"

/// Conforms the Kotlin-exported Compose screen to the Swift host's content
/// contract. It only forwards a read-only host snapshot into Compose state.
@MainActor
final class NativeNavigationProbeContent: AppleNativeNavigationContent {
    private let content: AppleNavigationHostContent

    init(content: AppleNavigationHostContent) {
        self.content = content
    }

    var viewController: UIViewController {
        content.viewController
    }

    func applyHostState(_ state: AppleNativeNavigationContentState) {
        content.updateHostState(
            tabId: state.tabID,
            selectedTabId: state.selectedTabID,
            routeId: state.routeID,
            depth: Int32(state.depth),
            dark: state.isDark,
            generation: Int32(state.generation),
            safeTop: Double(state.safeAreaInsets.top),
            safeBottom: Double(state.safeAreaInsets.bottom)
        )
    }
}

@MainActor
private func makeNativeNavigationContent(host: AppleNativeNavigationHostController) -> AppleNativeNavigationContent {
    let content = AppleNavigationHostContentKt.appleNavigationHostContent(
        onOpenRoute: { [weak host] routeId in
            _ = host?.push(routeID: routeId)
        },
        onPopRequest: { [weak host] in
            _ = host?.pop()
        },
        onToggleThemeRequest: { [weak host] in
            nativeNavigationProbeLog.notice("toggle request received")
            guard let host = host else { return }
            host.setDarkInterfaceStyle(!host.isDark)
        },
        onRebuildRequest: { [weak host] in
            nativeNavigationProbeLog.notice("rebuild request received")
            host?.rebuild()
        },
        onInspectRequest: { [weak host] in
            nativeNavigationProbeLog.notice("inspect request received")
            AppleNavigationHostContentKt.collectAppleNavigationProbeGarbageForInspection()
            return host?.inspectionSummary() ?? "host released"
        }
    )
    return NativeNavigationProbeContent(content: content)
}

@MainActor
private func makeNativeNavigationHost() -> AppleNativeNavigationHostController {
    let tabs: [AppleNativeNavigationHostController.Tab] = [
        .init(id: "home", title: "Home", systemImage: "house"),
        .init(id: "gallery", title: "Gallery", systemImage: "photo.on.rectangle"),
        .init(id: "settings", title: "Settings", systemImage: "gearshape"),
    ]
    let routes: [AppleNativeNavigationHostController.Route] = [
        .init(id: "detail", title: "Detail"),
    ]
    let arguments = ProcessInfo.processInfo.arguments
    let persist = arguments.contains("--native-navigation-persist")
    let restore = arguments.contains("--native-navigation-restore")
    let storedSnapshot: AppleNativeNavigationHostController.Snapshot? = {
        guard restore,
              let data = UserDefaults.standard.data(forKey: nativeNavigationSnapshotKey)
        else {
            return nil
        }
        return try? JSONDecoder().decode(AppleNativeNavigationHostController.Snapshot.self, from: data)
    }()
    nativeNavigationProbeLog.info(
        "Native navigation probe created persist=\(persist, privacy: .public) restore=\(restore, privacy: .public) stored=\(storedSnapshot != nil, privacy: .public)"
    )
    let host = AppleNativeNavigationHostController(
        tabs: tabs,
        routes: routes,
        restoring: storedSnapshot
    ) { _, _, _, host in
        makeNativeNavigationContent(host: host)
    }
    host.onStateChange = { [weak host] snapshot in
        if persist, let data = try? JSONEncoder().encode(snapshot) {
            UserDefaults.standard.set(data, forKey: nativeNavigationSnapshotKey)
            UserDefaults.standard.synchronize()
        }
        // The sample owns its probe window; keep the system status bar aligned
        // with the host's trait override. The host itself never touches a window.
        host?.view.window?.overrideUserInterfaceStyle = snapshot.isDark ? .dark : .light
    }
    return host
}

/// Independent `--native-navigation-probe` entry used by AppleNavigationHostTests.
@MainActor
struct NativeNavigationProbeView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        makeNativeNavigationHost()
    }

    func updateUIViewController(_ uiViewController: UIViewController, context: Context) {}
}
