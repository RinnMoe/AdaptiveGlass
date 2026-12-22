import Foundation
import UIKit
import os

private let appleNativeNavigationLog = Logger(
    subsystem: "moe.rinn.adaptiveglass.sample.ios",
    category: "AppleNativeNavigationHost"
)

/// State mirrored from the UIKit host into one Compose Multiplatform screen.
/// The host remains the owner of tab selection, the navigation stack and the
/// effective interface style.
struct AppleNativeNavigationContentState {
    let generation: Int
    let tabID: String
    let selectedTabID: String
    let routeID: String
    let depth: Int
    let isDark: Bool
    let safeAreaInsets: UIEdgeInsets
}

/// Compose content installed by the host. `viewController` is created by the
/// consumer (the sample uses `ComposeUIViewController`); the host wraps it in a
/// native route controller and calls `applyHostState` on the main thread.
@MainActor
protocol AppleNativeNavigationContent: AnyObject {
    var viewController: UIViewController { get }
    func applyHostState(_ state: AppleNativeNavigationContentState)
}

/// One entry in a UINavigationController stack. This is the host's boundary
/// between native containment and the consumer's content view controller.
@MainActor
final class AppleNativeNavigationRouteController: UIViewController {
    let token: Int
    let tabID: String
    let routeID: String
    let routeTitle: String
    let content: AppleNativeNavigationContent
    private let onLifecycle: @MainActor (String, Int) -> Void
    private let onLayout: @MainActor () -> Void
    private var hasCompletedInitialAppearance = false
    private var initialAppearancePending = false
    private var reattachWorkItem: DispatchWorkItem?

    init(
        token: Int,
        tabID: String,
        routeID: String,
        routeTitle: String,
        content: AppleNativeNavigationContent,
        onLifecycle: @escaping @MainActor (String, Int) -> Void,
        onLayout: @escaping @MainActor () -> Void
    ) {
        self.token = token
        self.tabID = tabID
        self.routeID = routeID
        self.routeTitle = routeTitle
        self.content = content
        self.onLifecycle = onLifecycle
        self.onLayout = onLayout
        super.init(nibName: nil, bundle: nil)
        self.title = routeTitle
    }

    required init?(coder: NSCoder) {
        fatalError("Use init(token:tabID:routeID:routeTitle:content:onLifecycle:onLayout:)")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        installComposeChild(content.viewController)
    }

    private func installComposeChild(_ child: UIViewController) {
        addChild(child)
        child.view.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(child.view)
        NSLayoutConstraint.activate([
            child.view.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            child.view.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            child.view.topAnchor.constraint(equalTo: view.topAnchor),
            child.view.bottomAnchor.constraint(equalTo: view.bottomAnchor),
        ])
        child.didMove(toParent: self)
    }

    /// Compose Multiplatform 1.12.2 does not reliably resume a scene that was
    /// hidden by a native navigation transition: after returning, either input
    /// or later recomposition can stall. Detach the retained Compose child long
    /// enough for CMP's hierarchy check to dispose its scene, then reinstall it.
    /// The external content/state holder survives and the fresh scene is built
    /// against the route's current window and state.
    private func detachComposeChildForReattach() {
        let child = content.viewController
        guard child.parent === self else { return }
        reattachWorkItem?.cancel()
        child.view.removeFromSuperview()
        child.willMove(toParent: nil)
        child.removeFromParent()
        let item = DispatchWorkItem { [weak self, weak child] in
            guard let self = self, let child = child, self.isViewLoaded, self.view.window != nil else {
                return
            }
            self.installComposeChild(child)
            child.beginAppearanceTransition(true, animated: false)
            child.endAppearanceTransition()
            self.reattachWorkItem = nil
        }
        reattachWorkItem = item
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.9, execute: item)
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        if hasCompletedInitialAppearance {
            detachComposeChildForReattach()
        } else if !initialAppearancePending {
            initialAppearancePending = true
            content.viewController.beginAppearanceTransition(true, animated: animated)
        }
        onLifecycle("willAppear", token)
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        if initialAppearancePending {
            initialAppearancePending = false
            content.viewController.endAppearanceTransition()
            hasCompletedInitialAppearance = true
        }
        onLifecycle("didAppear", token)
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        onLifecycle("willDisappear", token)
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        onLifecycle("didDisappear", token)
    }

    // The route controller owns the Compose child's containment: appearance
    // callbacks are delivered explicitly only through the composition lifecycle
    // described above, never through UIKit's automatic forwarding.
    override var shouldAutomaticallyForwardAppearanceMethods: Bool {
        false
    }

    override func viewSafeAreaInsetsDidChange() {
        super.viewSafeAreaInsetsDidChange()
        onLayout()
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        onLayout()
    }
}

/// UIKit native navigation host.
///
/// A `UITabBarController` owns one `UINavigationController` per tab. The host
/// lets UIKit own the tab bar, navigation bars, back item, interactive pop
/// gesture and transitions. Compose Multiplatform content only supplies a
/// `UIViewController` per route and receives a read-only mirror of host state.
///
/// All members must be used on the main thread. The host does not configure
/// custom bar backgrounds: the system uses its native material on both current
/// and older iOS releases (no copied glass or fallback imitation).
@MainActor
final class AppleNativeNavigationHostController: UIViewController,
    UITabBarControllerDelegate,
    UINavigationControllerDelegate
{
    struct Tab: Equatable {
        let id: String
        let title: String
        let systemImage: String
    }

    struct Route: Equatable {
        let id: String
        let title: String
    }

    /// Codable host state for in-process rebuilds and sample-level persistence.
    /// It stores native selection and per-tab route ids, not Compose state.
    struct Snapshot: Codable, Equatable {
        var selectedTabID: String
        var stacks: [String: [String]]
        var isDark: Bool
    }

    /// Called on the main thread whenever native selection, stack or appearance
    /// changes. The host remains the source of truth.
    var onStateChange: (@MainActor (Snapshot) -> Void)?

    private let tabs: [Tab]
    private let routes: [String: Route]
    private let contentFactory: @MainActor (Tab, Route, Int, AppleNativeNavigationHostController) -> AppleNativeNavigationContent

    private var pendingSnapshot: Snapshot?
    private var tabController: UITabBarController?
    private var navigations: [String: UINavigationController] = [:]
    private var generation = 0

    private final class TrackedRoute {
        let token: Int
        let tabID: String
        let routeID: String
        weak var controller: AppleNativeNavigationRouteController?
        weak var content: UIViewController?
        var released = false

        init(token: Int, tabID: String, routeID: String) {
            self.token = token
            self.tabID = tabID
            self.routeID = routeID
        }
    }

    private var trackedRoutes: [Int: TrackedRoute] = [:]
    private var nextToken = 1
    private var createdCount = 0
    private var releasedCount = 0

    private var selectAskedCount = 0
    private var tabDidSelectCount = 0
    private var navWillShowCount = 0
    private var navDidShowCount = 0
    private var pushRequestCount = 0
    private var pushAcceptedCount = 0
    private var pushRejectedCount = 0
    private var popRequestCount = 0
    private var popAcceptedCount = 0
    private var popRejectedCount = 0
    private var themeSetCount = 0
    private var rebuildCount = 0
    private var inspectionCount = 0
    private var willAppearCount = 0
    private var didAppearCount = 0
    private var willDisappearCount = 0
    private var didDisappearCount = 0
    private var eventLog: [String] = []
    private var lastNotifiedSnapshot: Snapshot?

    init(
        tabs: [Tab],
        routes: [Route],
        restoring snapshot: Snapshot? = nil,
        contentFactory: @escaping @MainActor (Tab, Route, Int, AppleNativeNavigationHostController) -> AppleNativeNavigationContent
    ) {
        precondition(!tabs.isEmpty, "The navigation host requires at least one tab.")
        var tabIDs = Set<String>()
        for tab in tabs {
            precondition(tabIDs.insert(tab.id).inserted, "Duplicate tab id: \(tab.id)")
        }
        var routeMap: [String: Route] = [:]
        for route in routes {
            precondition(!tabIDs.contains(route.id), "Route id collides with a tab root: \(route.id)")
            precondition(routeMap[route.id] == nil, "Duplicate route id: \(route.id)")
            routeMap[route.id] = route
        }
        self.tabs = tabs
        self.routes = routeMap
        self.contentFactory = contentFactory
        self.pendingSnapshot = snapshot
        super.init(nibName: nil, bundle: nil)
        if let snapshot = snapshot {
            overrideUserInterfaceStyle = snapshot.isDark ? .dark : .light
        }
    }

    required init?(coder: NSCoder) {
        fatalError("Use init(tabs:routes:restoring:contentFactory:)")
    }

    // MARK: - State exposed to content and observers

    private var currentTabIndex: Int {
        guard let tabController = tabController,
              tabs.indices.contains(tabController.selectedIndex)
        else {
            return 0
        }
        return tabController.selectedIndex
    }

    private var currentTab: Tab {
        tabs[currentTabIndex]
    }

    var isDark: Bool {
        switch overrideUserInterfaceStyle {
        case .dark:
            return true
        case .light:
            return false
        default:
            return traitCollection.userInterfaceStyle == .dark
        }
    }

    /// Native state snapshot derived from UIKit, never from Compose state.
    var snapshot: Snapshot {
        var stacks: [String: [String]] = [:]
        for tab in tabs {
            let stack = (navigations[tab.id]?.viewControllers ?? []).compactMap {
                ($0 as? AppleNativeNavigationRouteController)?.routeID
            }
            if !stack.isEmpty {
                stacks[tab.id] = stack
            }
        }
        return Snapshot(selectedTabID: currentTab.id, stacks: stacks, isDark: isDark)
    }

    // MARK: - Lifecycle

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        installTabController(restoring: pendingSnapshot)
        pendingSnapshot = nil
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        applyState()
        notifyStateChange(force: true)
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        applyState()
    }

    override func viewSafeAreaInsetsDidChange() {
        super.viewSafeAreaInsetsDidChange()
        applyState()
    }

    override func traitCollectionDidChange(_ previousTraitCollection: UITraitCollection?) {
        super.traitCollectionDidChange(previousTraitCollection)
        if previousTraitCollection?.userInterfaceStyle != traitCollection.userInterfaceStyle {
            applyState()
            notifyStateChange()
        }
    }

    // MARK: - Host-owned navigation operations

    @discardableResult
    func push(routeID: String, animated: Bool = true) -> Bool {
        precondition(Thread.isMainThread, "AppleNativeNavigationHostController must be used on the main thread")
        pushRequestCount += 1
        guard routes[routeID] != nil, let navigation = navigations[currentTab.id] else {
            pushRejectedCount += 1
            logEvent("push-reject:unknown:\(routeID)")
            return false
        }
        guard navigation.transitionCoordinator == nil else {
            pushRejectedCount += 1
            logEvent("push-reject:busy:\(routeID)")
            return false
        }
        let depth = navigation.viewControllers.count
        let controller = makeRouteController(tab: currentTab, routeID: routeID, depth: depth)
        navigation.pushViewController(controller, animated: animated)
        pushAcceptedCount += 1
        logEvent("push:\(routeID):depth:\(depth)")
        applyState()
        notifyStateChange()
        return true
    }

    @discardableResult
    func pop(animated: Bool = true) -> Bool {
        precondition(Thread.isMainThread, "AppleNativeNavigationHostController must be used on the main thread")
        popRequestCount += 1
        guard let navigation = navigations[currentTab.id], navigation.viewControllers.count > 1 else {
            popRejectedCount += 1
            logEvent("pop-reject:root")
            return false
        }
        guard navigation.transitionCoordinator == nil else {
            popRejectedCount += 1
            logEvent("pop-reject:busy")
            return false
        }
        let popped = navigation.popViewController(animated: animated) != nil
        if popped {
            popAcceptedCount += 1
            logEvent("pop:\(currentTab.id)")
            applyState()
            notifyStateChange()
        } else {
            popRejectedCount += 1
        }
        return popped
    }

    /// Programmatic tab selection for consumers. UIKit's tab bar remains the
    /// user-facing selection control; the host mirrors its selectedIndex.
    @discardableResult
    func selectTab(id: String) -> Bool {
        precondition(Thread.isMainThread, "AppleNativeNavigationHostController must be used on the main thread")
        guard let index = tabs.firstIndex(where: { $0.id == id }), let tabController = tabController else {
            return false
        }
        if tabController.selectedIndex != index {
            tabController.selectedIndex = index
            applyState()
            notifyStateChange()
        }
        return true
    }

    /// Updates the host override. UIKit resolves the native bar appearance from
    /// the trait collection; this method installs no custom material.
    func setDarkInterfaceStyle(_ dark: Bool) {
        precondition(Thread.isMainThread, "AppleNativeNavigationHostController must be used on the main thread")
        themeSetCount += 1
        overrideUserInterfaceStyle = dark ? .dark : .light
        logEvent("theme:\(dark ? "dark" : "light")")
        applyState()
        notifyStateChange()
    }

    /// Rebuilds the native tab and navigation controller tree from a snapshot.
    /// The default snapshot is the host's current state. New native controllers
    /// and new Compose content are created; all previous route controllers are
    /// released. This is an in-process restore, not UIKit scene state restoration.
    func rebuild(restoring snapshot: Snapshot? = nil) {
        precondition(Thread.isMainThread, "AppleNativeNavigationHostController must be used on the main thread")
        rebuildCount += 1
        let target = snapshot ?? self.snapshot
        overrideUserInterfaceStyle = target.isDark ? .dark : .light
        installTabController(restoring: target)
        logEvent("rebuild:gen:\(generation)")
        notifyStateChange(force: true)
        applyState()
    }

    // MARK: - Native delegate callbacks (raw evidence)

    func tabBarController(
        _ tabBarController: UITabBarController,
        shouldSelect viewController: UIViewController?
    ) -> Bool {
        selectAskedCount += 1
        if let viewController = viewController, viewController === tabBarController.selectedViewController {
            // Re-selecting the current tab must not make UIKit pop its
            // navigation stack to root. Keep the route stack (and its content)
            // untouched; the didSelect callback is not delivered for this tap.
            logEvent("tab-reselect-ignored:\(currentTab.id)")
            return false
        }
        return true
    }

    func tabBarController(
        _ tabBarController: UITabBarController,
        didSelect viewController: UIViewController
    ) {
        tabDidSelectCount += 1
        logEvent("tab-select:\(currentTab.id)")
        applyState()
        notifyStateChange()
    }

    func navigationController(
        _ navigationController: UINavigationController,
        willShow viewController: UIViewController,
        animated: Bool
    ) {
        navWillShowCount += 1
    }

    func navigationController(
        _ navigationController: UINavigationController,
        didShow viewController: UIViewController,
        animated: Bool
    ) {
        navDidShowCount += 1
        let route = viewController as? AppleNativeNavigationRouteController
        logEvent("did-show:#\(route?.token ?? 0):\(route?.routeID ?? "unknown")")
        applyState()
        notifyStateChange()
        scheduleVisibilityDiagnostic()
    }

    // MARK: - Inspection for the sample's targeted verification

    func inspectionSummary() -> String {
        precondition(Thread.isMainThread, "AppleNativeNavigationHostController must be used on the main thread")
        inspectionCount += 1
        reapReleasedRoutes()
        logEvent("inspect-request:#\(inspectionCount)")
        let tab = currentTab
        let selectedIndex = currentTabIndex
        let navigation = navigations[tab.id]
        let stackControllers = (navigation?.viewControllers ?? []).compactMap {
            $0 as? AppleNativeNavigationRouteController
        }
        let stack = stackControllers.map(\.routeID).joined(separator: "/")
        let stackTokens = stackControllers.map { String($0.token) }.joined(separator: "/")
        let top = stackControllers.last
        let style = isDark ? "dark" : "light"
        let navStyle = styleName(navigation?.navigationBar.traitCollection.userInterfaceStyle)
        let tabStyle = styleName(tabController?.tabBar.traitCollection.userInterfaceStyle)
        let navBarType = navigation.map { String(describing: type(of: $0.navigationBar)) } ?? "none"
        let tabBarType = tabController.map { String(describing: type(of: $0.tabBar)) } ?? "none"
        let navHidden = navigation?.isNavigationBarHidden ?? true
        let tabHidden = tabController?.tabBar.isHidden ?? true
        let popEnabled = navigation?.interactivePopGestureRecognizer?.isEnabled ?? false
        let busy = navigation?.transitionCoordinator != nil
        let aliveTracks = trackedRoutes.values
            .filter { !$0.released }
            .sorted { $0.token < $1.token }
        let aliveTokens = aliveTracks.isEmpty
            ? "none"
            : aliveTracks.map { String($0.token) }.joined(separator: ",")
        let liveControllers = trackedRoutes.values.filter { !$0.released && $0.controller != nil }.count
        let liveContents = trackedRoutes.values.filter { !$0.released && $0.content != nil }.count
        let events = eventLog.suffix(96).joined(separator: "|")
        return [
            "gen=\(generation) style=\(style) tab=\(tab.id) tabIndex=\(selectedIndex) route=\(top?.routeID ?? "none") depth=\(max(0, stackControllers.count - 1)) stack=\(stack) stackTokens=\(stackTokens) tabs=\(tabs.count)",
            "navStyle=\(navStyle) tabStyle=\(tabStyle) navBar=\(navBarType) tabBar=\(tabBarType) navHidden=\(navHidden) tabHidden=\(tabHidden) popGesture=\(popEnabled) busy=\(busy)",
            "created=\(createdCount) released=\(releasedCount) alive=\(aliveTracks.count) aliveTokens=\(aliveTokens) liveControllers=\(liveControllers) liveContents=\(liveContents) inspectCount=\(inspectionCount) willAppear=\(willAppearCount) didAppear=\(didAppearCount) willDisappear=\(willDisappearCount) didDisappear=\(didDisappearCount)",
            "selectAsked=\(selectAskedCount) tabSelected=\(tabDidSelectCount) navWillShow=\(navWillShowCount) navDidShow=\(navDidShowCount) pushReq=\(pushRequestCount) pushOk=\(pushAcceptedCount) pushRejected=\(pushRejectedCount) popReq=\(popRequestCount) popOk=\(popAcceptedCount) popRejected=\(popRejectedCount) themeSet=\(themeSetCount) rebuilds=\(rebuildCount)",
            "events=\(events.isEmpty ? "none" : events)",
        ].joined(separator: " ")
    }

    // MARK: - Private helpers

    private func installTabController(restoring snapshot: Snapshot?) {
        if let old = tabController {
            old.willMove(toParent: nil)
            old.view.removeFromSuperview()
            old.removeFromParent()
        }
        tabController = nil
        navigations.removeAll()
        generation += 1

        let newTabController = UITabBarController()
        newTabController.delegate = self
        var controllers: [UIViewController] = []
        for (index, tab) in tabs.enumerated() {
            let navigation = UINavigationController()
            navigation.delegate = self
            navigation.tabBarItem = UITabBarItem(
                title: tab.title,
                image: UIImage(systemName: tab.systemImage),
                tag: index
            )
            let requestedStack = snapshot?.stacks[tab.id] ?? [tab.id]
            let stack = validatedStack(requestedStack, for: tab)
            let routeControllers = stack.enumerated().map { position, routeID in
                makeRouteController(tab: tab, routeID: routeID, depth: position)
            }
            navigation.setViewControllers(routeControllers, animated: false)
            navigations[tab.id] = navigation
            controllers.append(navigation)
        }
        newTabController.viewControllers = controllers
        if let requestedTabID = snapshot?.selectedTabID,
           let index = tabs.firstIndex(where: { $0.id == requestedTabID })
        {
            newTabController.selectedIndex = index
        } else {
            newTabController.selectedIndex = 0
        }
        addChild(newTabController)
        newTabController.view.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(newTabController.view)
        NSLayoutConstraint.activate([
            newTabController.view.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            newTabController.view.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            newTabController.view.topAnchor.constraint(equalTo: view.topAnchor),
            newTabController.view.bottomAnchor.constraint(equalTo: view.bottomAnchor),
        ])
        newTabController.didMove(toParent: self)
        tabController = newTabController
        logEvent("install:gen:\(generation):tabs:\(tabs.count)")
        applyState()
        notifyStateChange()
    }

    private func validatedStack(_ stack: [String], for tab: Tab) -> [String] {
        guard stack.first == tab.id, stack.dropFirst().allSatisfy({ routes[$0] != nil }) else {
            return [tab.id]
        }
        return stack
    }

    private func makeRouteController(
        tab: Tab,
        routeID: String,
        depth: Int
    ) -> AppleNativeNavigationRouteController {
        let title = routeID == tab.id ? tab.title : (routes[routeID]?.title ?? routeID)
        let routeSpec = Route(id: routeID, title: title)
        let content = contentFactory(tab, routeSpec, depth, self)
        let token = nextToken
        nextToken += 1
        createdCount += 1
        let route = AppleNativeNavigationRouteController(
            token: token,
            tabID: tab.id,
            routeID: routeID,
            routeTitle: title,
            content: content,
            onLifecycle: { [weak self] event, token in
                self?.recordLifecycle(event, token: token)
            },
            onLayout: { [weak self] in
                self?.applyState()
            }
        )
        let tracked = TrackedRoute(token: token, tabID: tab.id, routeID: routeID)
        tracked.controller = route
        tracked.content = content.viewController
        trackedRoutes[token] = tracked
        logEvent("create:#\(token):\(tab.id)/\(routeID)")
        return route
    }

    private func applyState() {
        guard isViewLoaded, let tabController = tabController else { return }
        let selectedIndex = tabController.selectedIndex
        let selectedTab = tabs.indices.contains(selectedIndex) ? tabs[selectedIndex] : tabs[0]
        let dark = isDark
        for tab in tabs {
            guard let navigation = navigations[tab.id] else { continue }
            for (position, controller) in navigation.viewControllers.enumerated() {
                guard let route = controller as? AppleNativeNavigationRouteController else { continue }
                let insets = route.isViewLoaded ? route.view.safeAreaInsets : .zero
                let state = AppleNativeNavigationContentState(
                    generation: generation,
                    tabID: tab.id,
                    selectedTabID: selectedTab.id,
                    routeID: route.routeID,
                    depth: position,
                    isDark: dark,
                    safeAreaInsets: insets
                )
                route.content.applyHostState(state)
            }
        }
    }

    private func notifyStateChange(force: Bool = false) {
        let snapshot = self.snapshot
        if force || snapshot != lastNotifiedSnapshot {
            lastNotifiedSnapshot = snapshot
            onStateChange?(snapshot)
        }
    }

    private func recordLifecycle(_ event: String, token: Int) {
        switch event {
        case "willAppear":
            willAppearCount += 1
        case "didAppear":
            didAppearCount += 1
        case "willDisappear":
            willDisappearCount += 1
        case "didDisappear":
            didDisappearCount += 1
        default:
            break
        }
        logEvent("lifecycle:\(event):#\(token)")
    }

    private func reapReleasedRoutes() {
        for token in trackedRoutes.keys.sorted() {
            guard let tracked = trackedRoutes[token], !tracked.released else { continue }
            if tracked.controller == nil && tracked.content == nil {
                tracked.released = true
                releasedCount += 1
                logEvent("release:#\(token):\(tracked.tabID)/\(tracked.routeID)")
            }
        }
    }

    private func styleName(_ style: UIUserInterfaceStyle?) -> String {
        guard let style = style else { return "unspecified" }
        switch style {
        case .dark:
            return "dark"
        case .light:
            return "light"
        default:
            return "unspecified"
        }
    }

    private func logEvent(_ line: String) {
        eventLog.append(line)
        appleNativeNavigationLog.notice("\(line, privacy: .public)")
    }

    /// Sample diagnostics for the post-pop interaction check. Logged as a
    /// notice so CI's unified log shows where a hit test lands.
    private func scheduleVisibilityDiagnostic() {
        Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 800_000_000)
            self?.logVisibilityDiagnostic()
        }
    }

    private func logVisibilityDiagnostic() {
        guard let navigation = navigations[currentTab.id],
              let route = navigation.topViewController as? AppleNativeNavigationRouteController
        else {
            return
        }
        let content = route.content.viewController
        let contentInWindow = content.isViewLoaded && content.view.window != nil
        var hitChain: [String] = []
        var hitRoute = "none"
        if let window = route.view.window {
            var hit: UIView? = window.hitTest(CGPoint(x: 103, y: 624), with: nil)
            var responder: UIResponder? = hit
            while let current = responder {
                if let hitRouteController = current as? AppleNativeNavigationRouteController {
                    hitRoute = "#\(hitRouteController.token)"
                    break
                }
                responder = current.next
            }
            while let view = hit {
                hitChain.append(String(describing: type(of: view)))
                hit = view.superview
            }
        }
        logEvent(
            "visibility:token:\(route.token):routeWindow:\(route.view.window != nil):contentWindow:\(contentInWindow):navSubviews:\(navigation.view.subviews.count):hitRoute:\(hitRoute):hit:\(hitChain.joined(separator: "<"))"
        )
    }
}
