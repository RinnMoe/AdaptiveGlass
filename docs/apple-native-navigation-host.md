# Apple native navigation host

This document covers the G3.2 Apple host integration: a real UIKit
`UITabBarController` with one `UINavigationController` per tab, hosting Compose
Multiplatform content through the existing
`ComposeUIViewController`/`AdaptiveGlassSample` static framework path. The
sample is an independent `--native-navigation-probe` route. It is not a
cross-platform router and does not become the consumer application's root
navigation.

## Decision: UIKit host, Compose content

The existing Apple sample is a SwiftUI `@main App` whose probe routes create
controllers with `ComposeUIViewController` and mount them through a small
`UIViewControllerRepresentable`. The navigation example keeps that outer
integration and adds a self-contained UIKit host inside it:

- `UITabBarController` owns the tab bar and the selected tab.
- Each tab has its own `UINavigationController`, which owns its stack, native
  navigation bar, back item, interactive pop gesture and transition.
- `AppleNativeNavigationHostController` is a normal container view controller.
  The sample embeds it as the probe screen; a consumer can embed it anywhere it
  hosts child view controllers. It does not replace the application's scene
  delegate, install a global router or register a global factory.
- A route's content is a `UIViewController` returned by the consumer's content
  factory. The sample's factory creates a `ComposeUIViewController` wrapping a
  Compose Material 3 screen. The host wraps it in
  `AppleNativeNavigationRouteController` and adds it as a child. Compose draws
  the content only; it never creates `UITabBarController` or
  `UINavigationController` objects and never draws imitation tab or navigation
  bars.

UIKit is the smaller, more directly verifiable choice for this repository. The
sample already bridges Swift and a static Kotlin/Native framework at
`UIViewController` boundaries. A SwiftUI `TabView`/`NavigationStack` host would
also be system-native, but would put controller ownership behind SwiftUI
internals and make the raw UIKit delegate callbacks, weak-reference release
observation and transition state harder to account for. The UIKit host uses
only APIs available at the existing iOS 17.5 deployment target and leaves
appearance entirely to the system. It is confined to the sample's Swift files
and the new `:sample` Kotlin entry; the published `adaptiveglass-core` and
`adaptiveglass-material3` sources and ABI dumps are unchanged.

## Ownership and state contract

| Concern | Owner | Evidence/contract |
| --- | --- | --- |
| Tab selection | `UITabBarController.selectedIndex` inside the host | The selected tab is read back from UIKit for every snapshot. The host implements `UITabBarControllerDelegate.shouldSelect`/`didSelect`; the sample does not keep a second selected-tab state. `shouldSelect` counts the ask and returns `false` when the requested controller is already selected, so repeated taps on the current tab do not make UIKit pop that tab's stack to root. `didSelect`/`tabSelected` records only real selection changes. |
| Navigation stack | Each tab's `UINavigationController.viewControllers` | Push adds a new `AppleNativeNavigationRouteController`; pop removes it. Snapshot stacks are read from `viewControllers`, never from Compose. |
| Push/pop requests | Compose content emits an intent through a closure; the host performs the UIKit call | Content receives callbacks such as `onOpenRoute`/`onPopRequest`; it cannot access the navigation controllers. Unknown routes, a pop at the stack root and requests while that navigation controller has a non-nil `transitionCoordinator` are rejected. |
| Native back item and gesture | UIKit | The host installs no custom back item and does not change or disable `interactivePopGestureRecognizer`. Tapping the system back button or completing an edge swipe changes UIKit's stack; `UINavigationControllerDelegate.willShow`/`didShow` then refreshes the mirror. The UI test records a bounded set of edge-swipe starts/hold durations because iOS 17.5 needed a different attempt than iOS 26.4.1. |
| System transitions | UIKit default navigation/tab transitions | The host does not install custom animators, transitions or coordinator animations. |
| Appearance / theme | Host's `overrideUserInterfaceStyle` and inherited traits | `setDarkInterfaceStyle(_:)` changes the host trait; native bars resolve their own trait style from UIKit. The mirror tells Compose the effective dark state. The sample also mirrors the same value to its window for the status bar; the host itself never touches `UIWindow`. |
| Content state | Compose Multiplatform | Compose owns its content state and counters. The host provides a read-only `AppleNativeNavigationContentState` snapshot (tab id, selected tab id, route id, depth, generation, dark flag, safe area insets) through `applyHostState(_:)`. |
| Content lifecycle | UIKit containment + Compose 1.12.2 reappearance workaround | A route's `AppleNativeNavigationRouteController` owns the `ComposeUIViewController` child. A push creates a new controller and Compose composition; a pop releases the stack entry. No content controller is reused for a later push of the same route. A retained route whose Compose child reappears gets a fresh Compose scene built from the same route controller and external state holder (see Lifecycle below). |

`AppleNativeNavigationContentState` contains only mirrored values. Compose
writing its own `lastInspection` text, tap counters or Material state does not
change host navigation. User actions travel back only through the explicit
intent closures; tab selection happens through the real tab bar (or the host's
`selectTab(id:)` convenience).

### Public sample-facing interface

The following types are sample code in `iosApp/AppleNativeNavigationHost.swift`
and `iosApp/NativeNavigationProbe.swift`. They are deliberately not a new
library API or an ABI promise.

- `AppleNativeNavigationHostController(tabs:routes:restoring:contentFactory:)`
  takes `Tab(id:title:systemImage:)` definitions and pushed-route
  `Route(id:title:)` definitions. A tab's root route id is the tab id; its root
  title is the tab title so the native navigation item and tab item agree.
- `contentFactory` receives `(Tab, Route, depth, host)` and returns an
  `AppleNativeNavigationContent`. That protocol exposes `viewController` and
  `applyHostState(_:)`. All host operations are called on the main thread.
- `push(routeID:animated:) -> Bool` and `pop(animated:) -> Bool` perform
  host-owned navigation. They return `false` for an unknown route, an empty
  stack or an in-flight transition without changing the stack.
- `snapshot` is a `Codable` value of `selectedTabID`, per-tab route ids
  including each root, and `isDark`. `onStateChange` is called on the main
  thread whenever that value changes (and when the host appears), allowing the
  consumer to persist it without the host knowing about storage.
- `rebuild(restoring:)` creates a new tab controller, navigation controllers
  and content controllers from the snapshot (default: the current snapshot) in
  the same host. The old subtree is removed. This is an **in-process**
  rebuild/restore, not UIKit scene state restoration.
- `selectTab(id:)` mirrors a programmatic selection into the native controller;
  `setDarkInterfaceStyle(_:)` installs the host trait override;
  `inspectionSummary()` is sample-only diagnostics for directed XCTest
  assertions and is not a product contract.

The sample's `--native-navigation-probe` arguments are:

- `--native-navigation-probe`: mount the independent probe.
- `--native-navigation-persist`: encode host snapshots to the sample's
  `UserDefaults` key when they change.
- `--native-navigation-restore`: at launch, decode that snapshot and pass it
  to the host's initializer. Without this flag the host starts at the Home root
  in the current system appearance.

This persistence is sample scaffolding for reproducing state restoration in an
XCTest launch cycle. It is not part of a consumer routing or deep-linking
contract. Restoring a snapshot validates the root and known pushed routes;
invalid stacks fall back to that tab's root.

### Threading and callback rules

The host's mutating methods and delegate callbacks call
`precondition(Thread.isMainThread, ...)`. The content factory is called on the
main thread. `applyHostState(_:)` is called synchronously on the main thread
from host state changes and route layout/inset changes. The sample mutates
Kotlin Compose snapshot state only on that main path. Kotlin callbacks are
invoked from Compose UI actions on the same thread; they weakly capture the
host. The content wrapper holds the Kotlin `AppleNavigationHostContent`; the
Kotlin composition lambda captures a separate state holder rather than the
exported wrapper, avoiding a controller/state retain cycle.

## System versions and materials

The app, UI tests and Kotlin/Native framework keep the iOS 17.5 deployment
target. The host uses UIKit APIs available on that target, including
`UITabBarController`, `UINavigationController`, its delegates,
`overrideUserInterfaceStyle` and `safeAreaInsets`. No new SDK-only API is
called or weak-linked by this change: UIKit itself selects the native bar
appearance for the running iOS version.

- **iOS 26+**: the sample is built with Xcode 26.4.1 and the iOS 26.4 SDK and
  does not opt out of the system's current design. Native tab and navigation
  bars therefore use the system's current material and native transitions.
  The host sets no custom bar background, image, font, tint or appearance
  object and does not copy glass rendering. The tests check the real controller
  classes, bar traits and screenshots; they do not claim a private internal
  class name as proof of a material.
- **iOS 17.5–25**: the same UIKit controllers and delegate path use the
  pre-26 system navigation/tab bar appearance and system material. Nothing is
  reimplemented to look like the new glass. AdaptiveGlass surfaces elsewhere
  keep their existing documented `UIBlurEffect(.systemMaterial)` fallback;
  this host does not change those components.

The existing static framework distribution path is unchanged: `:sample` still
produces `AdaptiveGlassSample.framework`, linked statically through the existing
Xcode integration. There is no new SwiftPM package, dynamic framework, global
bridge registration or app-side Swift factory target. The existing
`check-factory-symbol.sh` check and unsigned device build continue to apply.

## Lifecycle, cleanup and evidence hooks

`AppleNativeNavigationRouteController` adds the Compose controller with
`addChild`, constrained edges and `didMove(toParent:)`. It reports
`viewWillAppear`/`viewDidAppear`/`viewWillDisappear`/`viewDidDisappear`
counts/events to the host and turns off UIKit's automatic appearance forwarding
for its Compose child.

Compose Multiplatform 1.12.2 has a reappearance problem in this nested
container: after a `UINavigationController` push or tab change covered a
previously visible `ComposeUIViewController` and the route returned to the
top, either Compose pointer input or later recomposition/redraw stopped. A
diagnostic run confirmed that the window hit-test reached the correct route's
`OverlayInputView` while the visible Compose label did not refresh. The host
therefore owns the child's appearance sequence:

- On a route's first appearance it forwards the initial transition with
  `beginAppearanceTransition`/`endAppearanceTransition`.
- On each later appearance of that retained route it removes the Compose
  child from the route (the route still retains it through its content
  holder), waits 0.9 s, then adds it with constraints again and delivers a
  fresh appearance transition. Removing the child from its parent lets CMP's
  own periodic window-hierarchy check see the route as stopped, dispose the
  old scene, and build a fresh scene on the current window when it is added
  back. The native route controller, token, stack entry, and the sample's
  external Kotlin state holder stay the same.

The delayed remount is a small explicit state machine, not a fire-and-forget
closure. The route's mount state is `attached`, `pendingReattach` or
`detachedAwaitingAppearance`; a pending job has a generation and there is at
most one `DispatchWorkItem` for a route. A pending job only installs the child
when the route is the selected tab's top view controller, its view is in a
window, and the navigation controller has no active `transitionCoordinator`.
If a transition is still running, the job defers and retries briefly; if the
route is no longer visible it moves to `detachedAwaitingAppearance`. A new
`viewWillAppear` always re-arms a detached route, `viewWillDisappear` cancels
pending work and invalidates its generation, and `deinit` cancels a leftover
item. This covers leaving the tab, a second native back, or a cancelled
interactive pop during the 0.9 s window: a stale timer cannot install a child
into a hidden route, and a retained route that becomes visible again gets a
fresh scheduling. The child is installed at most once (`addChild` guards
against a duplicate attachment); inspection exposes `topChildren` plus
`remountsScheduled`/`remountsInstalled`/`remountsCancelled`/
`remountsDeferred` counters for the targeted regression tests.

The default delay remains 0.9 s. The sample-only host initializer has a
defaulted `reattachDelay` parameter and the probe accepts
`--native-navigation-reattach-delay-ms=<milliseconds>` (used only by the two
P2-1 regression tests) so the pending window can be made deterministic without
changing the production-compatible default flow.

This is a sample-level workaround for the pinned CMP 1.12.2 runtime, not a
claim that CMP generally behaves this way. A consequence is that
composition-local state (for example plain `remember`) is lost when a retained
route is shown again; state that must survive reappearance lives outside
composition (as the sample's state holder does) or in its own saved-state
mechanism, which this probe does not attempt. The host does not own any
`UIWindow` and only contains a `UITabBarController` child.

Every created route controller gets a monotonically increasing token. The host
stores a tracked record with **weak** references to the native route controller
and its Compose content controller. `inspectionSummary()` reaps records whose
two weak references are both `nil`, exposing `created`, `released`, `alive`,
`aliveTokens` and the current `stackTokens`. This lets the test assert both
callbacks and observable release after native back, `popViewController`, the
interactive pop gesture, repeated cycles and a rebuild. It is a short-lived
sample observation, not a memory-leak proof or soak measurement.

Kotlin/Native uses a tracing garbage collector, so objects crossing the
Swift/Objective-C boundary are reclaimed only during a collection. The
sample's `Inspect native host` action therefore calls the sample-only
`collectAppleNavigationProbeGarbageForInspection()` helper (which calls
`kotlin.native.runtime.GC.collect()`), and only then asks the host to reap weak
references and compute its summary. Without that diagnostic collection a
popped Kotlin-created content controller can remain in the weak table until a
later GC cycle. This is a sample evidence aid, not a host cleanup mechanism,
not a timing guarantee for consumers and not proof of absence of leaks.

Push creates a new route token and Compose controller even when the same route
id is already in the stack. A duplicate tap on the already-selected tab is
rejected in `shouldSelect`: the stack and its Compose content do not change
(`selectAsked` still records the ask; `didSelect`/`tabSelected` does not fire).
A tab switch only changes `selectedIndex`; each tab keeps its own
`viewControllers` stack, so returning to a tab restores its parked screen.
`rebuild(restoring:)` replaces all tab/navigation/route controllers from the
snapshot; all old tokens should be released and new tokens should exist.

The route layout callbacks (`viewDidLayoutSubviews`,
`viewSafeAreaInsetsDidChange`) call back into the host, which recomputes
`UIEdgeInsets` and sends them in the next content state. Compose displays both
the host's `safeAreaInsets` and its own `WindowInsets.safeDrawing` values, and
applies `Modifier.safeDrawingPadding()` to its scroll content. The probe is a
plain Material 3 surface: no AdaptiveGlass control or overlay is used in the
navigation probe, so navigation and safe-area observations are not masked by
system overlay ordering.

The two numeric top values are not asserted to be identical across runtimes:
on the iOS 26.4.1 run both were 64 pt, while on iOS 17.5 the host route view
reported top 44 pt and Compose reported top 47 pt for the same valid layout.
The test instead asserts that each side is non-zero, that the real content
heading frame starts below the native navigation bar, and that the bottom
insets agree (83 pt on iOS 26 and 49 pt on iOS 17.5 in the recorded runs).

## Sample and targeted verification

`--native-navigation-probe` shows a real UIKit tab bar with **Home**,
**Gallery** and **Settings**, a native navigation bar, and Compose content with
buttons that only emit host intents:

- `Open detail` / `Open nested detail` push the `detail` route (its title is
  `Detail`) on the selected tab's native stack.
- `Pop via host` asks the host to call `popViewController(animated:)`.
- `Toggle theme` asks the host to toggle its interface style override.
- `Rebuild host` asks the host to snapshot and rebuild its native tree.
- `Inspect native host` asks the host for diagnostics and shows them in the
  Compose content; this is the only way the UI test reads host evidence.

The Compose screen displays `Host: tab=... selected=... route=... depth=...
theme=... generation=...`, safe-area values, raw intent tap counts and the
latest host inspection string.

`iosApp/UITests/AppleNavigationHostTests.swift` adds four tests:

1. `testAppleNavigationHost` covers real tab switching, selected state,
   per-tab stack retention, idempotent duplicate tab selection, native push and
   pop, the system navigation back button, and a left-edge interactive pop
   gesture. The gesture tries at most four recorded start-offset/hold-duration
   combinations; whether to retry is decided from UIKit's native navigation
   bar back-button title (the previous stack item: `Detail` at depth 2, `Home`
   at depth 1), never from whether Compose's label has rendered. `Home` at any
   point (including just after the timeout) stops the gesture loop. A retry is
   allowed only after observing an explicitly `Detail` back-button title that
   stays stable; after a would-be retry the test settles briefly and reads the
   native title again, treating a late `Home` as success and a non-`Detail`
   result as a failure without another gesture. A missing or unexpected title
   gets a short confirmation
   window and then fails without sending another gesture. Once the native stack
   shows depth 1 the test only waits for Compose and never sends another swipe.
   In the original recorded runs iOS 26.4.1 succeeded on
   attempt 1 (dx 0.01, hold 0.05 s) and iOS 17.5 succeeded on attempt 2 after
   starting exactly at the edge with a 0.15 s hold. It also covers a Compose
   theme-button interaction after returning to an already-created route,
   duplicate-route pushes, the host-pop
   intent, two repeated push/pop cycles, light/dark host and bar traits,
   non-zero host/Compose safe-area values with content laid out below the
   native navigation bar and matching bottom insets, labels/selected
   accessibility state, raw delegate and lifecycle counters, weak-reference
   release after the diagnostic GC and an in-process rebuild restoring
   selected tab, stack and dark style. It attaches screenshots, the XCUITest
   native accessibility tree and action/inspection logs at the listed states.
2. `testAppleNavigationRestoresStateAcrossRelaunch` persists a non-default
   selection (Gallery → Detail, dark), terminates and relaunches the sample
   with `--native-navigation-restore`, verifies the tab, native stack and
   appearance come back, and then exercises host pop on the restored stack.
3. `testAppleNavigationFastTabSwitchDuringPendingRemountRecovers` (iOS 26.4.1
   only, part of the light suite) uses the probe's 4 s reattach-delay launch
   argument, confirms the retained depth-1 route is detached while pending,
   switches to Gallery before the old deadline, waits beyond it, returns to
   Home, and verifies the same `stackTokens`/`created` count, a single mounted
   Compose child (`topChildren=1`), a real `Toggle theme` callback/refresh and
   `remountsCancelled`/`remountsInstalled` counters.
4. `testAppleNavigationConsecutiveNativeBacksDuringPendingRemountRecover`
   (same representative iOS 26.4.1 light suite) pushes to depth 3, sends a
   native back, then a second native back while depth 2 is still in its 4 s
   detach window, and verifies the retained depth-1 token recovers with
   `alive=4`, one mounted child and a working Compose theme callback. The
   17.5 legacy selection stays at its original two AppleNavigationHostTests
   methods and reuses the earlier two-runtime matrix evidence.

The tests run automatically through the existing `Build samples` workflow:

- Simulator job (`macos-26`, Xcode 26.4.1, iPhone 17 simulator, iOS 26.4.1):
  `iosApp/ci/simulator.sh` runs all UI tests in `simulator-light`, including
  both tests above. The script's explicit dark subset is unchanged.
- Simulator job legacy runtime (iPhone 13, iOS 17.5): the selection adds both
  `AppleNavigationHostTests` methods to the existing pre-iOS-26 list.
- Device job: existing unsigned `iphoneos` arm64 compile/link step; it does not
  install or run on a physical device.

No historical test was rerun locally or manually dispatched. `:sample:`'s
common Kotlin sources also compile in the Android host test task used by the
Android CI job and by local development.

### Pass / fail / not tested

| Area | Status |
| --- | --- |
| iOS 26.4.1 Simulator UI tests, light + dark host override, safe area, rebuild, relaunch restore | **Pass** — post-RIN-52 main rebase `5d473b1` run [51250159625](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51250159625): 16/16 light UI tests (all four `AppleNavigationHostTests`, including the two P2-1 regressions); dark 4/4. Earlier `698eebc` run: 16/16; initial `fce44d2`: 14/14. See [revision-3 evidence](evidence/rin-53/revision-3/README.md), [revision-2](evidence/rin-53/revision-2/README.md) and [original](evidence/rin-53/README.md). |
| iOS 17.5 Simulator same targeted tests | **Pass** — post-rebase run 51250159625: 7/7 legacy UI tests including both `AppleNavigationHostTests` (original selection, no new tests added there); legacy dark 2/2. Native-state retry recorded: attempt 1 confirmed not popped with stable `Detail`, attempt 2 did. See [revision-3 evidence](evidence/rin-53/revision-3/README.md) and [revision-2](evidence/rin-53/revision-2/README.md). |
| iOS arm64 unsigned Device compile/link | **Pass** — unsigned arm64 build finished (also success in the revision run); minimum OS 17.5, weak `UIGlassEffect` import, factory symbol present. Not installed or run. |
| Physical iPhone run, actual VoiceOver traversal, Reduce Motion/Transparency, long-duration soak | **Not tested** — outside this targeted G3.2 scope; deferred items remain under RIN-95/96 |
| iOS 18–25 intermediate runtimes, iPad, landscape/RTL, Dynamic Type matrix | **Not tested** |
| UIKit scene state restoration across termination using `UIStateRestoring` | **Not implemented** — the sample demonstrates host snapshot rebuild and a sample-level persisted snapshot relaunch, not scene restoration |
| Material class name of system bars | Not asserted; UIKit owns the default native material (no custom appearance or copied glass) |

## Integration boundaries and residual risks

- This is sample-level host adapter code. Reusable public library API would
  require its own ABI and consumer-distribution decision; none was added here.
  The only published-module ABI-sensitive files are untouched, so the existing
  Android/KLIB ABI dumps and negative drift gate do not change.
- RIN-52 independently adds Android glass navigation from the same fixed
  baseline. This task does not edit Android navigation, shared routing or
  RIN-54 consumer integration. Potential shared-file conflicts are limited to
  additive edits in `iosApp/AdaptiveGlassApp.swift`, the Xcode project file,
  `iosApp/ci/simulator.sh` and `docs/development.md`; all new Swift/Kotlin
  files are separate. No common public ABI file is modified.
- The host assumes a consumer supplies stable tab ids, unique route ids (which
  do not collide with tab ids), and a content factory that returns a fresh
  content controller for each call. Tab bar items are UITabBarItems with
  localized strings supplied by the caller; the sample uses English labels.
  The host does not implement tab badges, overflow, programmatic deep links or
  per-tab navigation state caches beyond UIKit's own stack retention.
- Navigation requests during an active transition are rejected. The sample
  checks this through `busy` in host diagnostics; it does not attempt to
  coalesce or queue rapid requests. A consumer that wants queued navigation
  should drive its own intent flow around the host's return values.
- System interactive pop is left to UIKit. The test covers a left-edge drag in
  portrait on the two selected simulator runtimes only; custom gesture
  recognizers, landscape, iPad and physical-device gesture behavior are not
  covered.
- The host's state restore is intentionally bounded to its own snapshot. It
  does not restore arbitrary UIKit scene state, route arguments, Compose
  content state or consumer persistence. Unknown/invalid saved routes fall
  back to the root. The sample's `UserDefaults` persistence is scaffolding and
  writes only when launched with its explicit argument.
- The sample toggles the host override and mirrors it to the probe window.
  System appearance changes while the probe is open, system Reduce Motion,
  Reduce Transparency, actual VoiceOver and true device status-bar behavior are
  not verified.
- Screenshots on Simulator demonstrate native UIKit bars on both runtimes but
  are not performance, GPU-timing or long-duration evidence. The unsigned
  device build is not a real-device test.

## Reproducing

Local Kotlin host compile/test (Windows/Linux or macOS):

```powershell
.\gradlew.bat :sample:testAndroidHostTest --console=plain
```

Apple automatic CI is the only current iOS build/UI-test path in this
environment. The existing `Build samples` workflow is triggered by a branch
push or pull request; do not dispatch or rerun it manually. On an Apple silicon
Mac with Xcode 26.4.1 and an arm64 Simulator runtime, the same scenario can be
built and run by `iosApp/ci/simulator.sh`; the UI test launch argument is
`--native-navigation-probe` (with the optional restore flags above). The
targeted tests are `AdaptiveGlassUITests/AppleNavigationHostTests`.

Raw sanitized evidence from this task's automatic runs is under
[docs/evidence/rin-53](evidence/rin-53). CI's per-test attachments (screenshots,
native UI tree text and action logs) are exported by `simulator.sh` from each
`.xcresult`; the evidence index records the exact final source SHA, toolchain,
artifact hashes and result links.
