import DistributionConsumerShared
import SwiftUI
import UIKit
import os

private let consumerNavigationLog = Logger(
    subsystem: "moe.rinn.adaptiveglass.consumer.ios",
    category: "ConsumerNavigationExample"
)
private let consumerNavigationSnapshotKey = "adaptiveglass.consumer.navigationSnapshot.v1"

/// Conforms the Kotlin-exported Compose screen to the UIKit host's content contract.
@MainActor
final class ConsumerNativeNavigationContentAdapter: ConsumerNativeNavigationContent {
    private let content: ConsumerNavigationContent

    init(content: ConsumerNavigationContent) {
        self.content = content
    }

    var viewController: UIViewController {
        content.viewController
    }

    func applyHostState(_ state: ConsumerNativeNavigationContentState) {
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
private func makeConsumerNavigationContent(
    host: ConsumerNativeNavigationHostController
) -> ConsumerNativeNavigationContent {
    let content = ConsumerNavigationContentKt.consumerNavigationContent(
        onOpenRoute: { [weak host] routeId in
            _ = host?.push(routeID: routeId)
        },
        onPopRequest: { [weak host] in
            _ = host?.pop()
        },
        onToggleThemeRequest: { [weak host] in
            guard let host = host else { return }
            host.setDarkInterfaceStyle(!host.isDark)
        },
        onRebuildRequest: { [weak host] in
            host?.rebuild()
        },
        onInspectRequest: { [weak host] in
            ConsumerNavigationContentKt.collectConsumerNavigationProbeGarbageForInspection()
            return host?.inspectionSummary() ?? "host released"
        }
    )
    return ConsumerNativeNavigationContentAdapter(content: content)
}

@MainActor
private func makeConsumerNavigationHost() -> ConsumerNativeNavigationHostController {
    let tabs: [ConsumerNativeNavigationHostController.Tab] = [
        .init(id: "home", title: "Home", systemImage: "house"),
        .init(id: "gallery", title: "Gallery", systemImage: "photo.on.rectangle"),
        .init(id: "settings", title: "Settings", systemImage: "gearshape"),
    ]
    let routes: [ConsumerNativeNavigationHostController.Route] = [
        .init(id: "detail", title: "Detail"),
    ]
    let arguments = ProcessInfo.processInfo.arguments
    let persist = arguments.contains("--consumer-navigation-persist")
    let restore = arguments.contains("--consumer-navigation-restore")
    let configuredReattachDelay: TimeInterval = {
        let prefix = "--consumer-navigation-reattach-delay-ms="
        guard let argument = arguments.first(where: { $0.hasPrefix(prefix) }),
              let milliseconds = Double(argument.dropFirst(prefix.count)),
              milliseconds.isFinite,
              milliseconds > 0
        else {
            return 0.9
        }
        return milliseconds / 1000
    }()
    let storedSnapshot: ConsumerNativeNavigationHostController.Snapshot? = {
        guard restore,
              let data = UserDefaults.standard.data(forKey: consumerNavigationSnapshotKey)
        else {
            return nil
        }
        return try? JSONDecoder().decode(
            ConsumerNativeNavigationHostController.Snapshot.self,
            from: data
        )
    }()
    consumerNavigationLog.info(
        "Consumer navigation created persist=\(persist, privacy: .public) restore=\(restore, privacy: .public) stored=\(storedSnapshot != nil, privacy: .public)"
    )
    let host = ConsumerNativeNavigationHostController(
        tabs: tabs,
        routes: routes,
        restoring: storedSnapshot,
        reattachDelay: configuredReattachDelay
    ) { _, _, _, host in
        makeConsumerNavigationContent(host: host)
    }
    host.onStateChange = { [weak host] snapshot in
        if persist, let data = try? JSONEncoder().encode(snapshot) {
            UserDefaults.standard.set(data, forKey: consumerNavigationSnapshotKey)
            UserDefaults.standard.synchronize()
        }
        host?.view.window?.overrideUserInterfaceStyle = snapshot.isDark ? .dark : .light
    }
    return host
}

/// Optional navigation-demo entry for the independent consumer.
@MainActor
struct ConsumerNativeNavigationHostView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        makeConsumerNavigationHost()
    }

    func updateUIViewController(_ uiViewController: UIViewController, context: Context) {}
}
