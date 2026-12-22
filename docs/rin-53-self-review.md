# RIN-53 self-review — Apple native navigation host adaptation (G3.2)

**Task:** RIN-53 · G3.2 Apple native navigation host adaptation  
**Branch:** `codex/rin-53-apple-native-navigation`  
**Fixed baseline:** `9efe4721c4f9b4bea2c10665019f96a92b262bd9`  
**Code-tested commit:** `fce44d2c72c8f9576dbab8f5460b1829cfad49cf`  
**Gate:** Draft PR; RIN-53 moves to **In Review** — no merge, no release, independent review pending.

A docs/evidence cleanup commit (`40ce058730cce76331e9f2743885709a355f85af`) follows the
code-tested commit, then a test-stability follow-up raises the edge-swipe wait timeout from
3 s to 8 s. It changes no product code. The 3 s wait was a test race: a PR-triggered duplicate
run recorded a successful gesture pop (`willAppear #4 → did-show #4`) but missed the
reinitialized Compose text, so the next gesture attempt popped again. See the evidence README.

## Scope and boundaries

- New independent UIKit host plus a sample-only Compose probe and XCUITest coverage for
  RIN-53. `AppleNativeNavigationHostController` is a `UITabBarController` with one
  `UINavigationController` per tab; each tab owns its own native stack and native back item.
- Compose remains content-only. The host provides an immutable
  `AppleNativeNavigationContentState` mirror; content sends user intents through closures.
- No changes to `adaptiveglass-core`, `adaptiveglass-material3`, published API/ABI dumps,
  dependency versions, deployment targets, Gradle toolchain or CI gates.
- RIN-52 (Android glass navigation), RIN-54 consumer integration, RIN-95/96 and MyCHU/RIN-30
  are untouched. No release or merge was performed.
- Shared files changed additively: `iosApp/AdaptiveGlassApp.swift` (probe flag/branch),
  `iosApp/AdaptiveGlass.xcodeproj/project.pbxproj` (three file references),
  `iosApp/ci/simulator.sh` (two explicit legacy `-only-testing` selectors) and
  `docs/development.md` (link paragraph). All new Swift/Kotlin files are separate.

## What was implemented

| File | Purpose |
| --- | --- |
| `iosApp/AppleNativeNavigationHost.swift` | Tab/nav host controller, route controller, snapshot/state models, delegates, push/pop/select/tab trait APIs, rebuild/restore, inspections, weak token tracking. |
| `iosApp/NativeNavigationProbe.swift` | SwiftUI `UIViewControllerRepresentable` entry for `--native-navigation-probe`, Kotlin content adapter, `--native-navigation-persist`/`--native-navigation-restore` sample persistence. |
| `iosApp/UITests/AppleNavigationHostTests.swift` | Two XCUITests: `testAppleNavigationHost` and `testAppleNavigationRestoresStateAcrossRelaunch`. |
| `sample/src/commonMain/kotlin/moe/rinn/adaptiveglass/sample/AppleNavigationHostProbe.kt` | Material 3 probe screen and `AppleNavigationHostProbeState` (raw tap counts, mirrored host state, last inspection). |
| `sample/src/commonTest/kotlin/moe/rinn/adaptiveglass/sample/AppleNavigationHostProbeStateTest.kt` | Local state-holder tests. |
| `sample/src/iosMain/kotlin/moe/rinn/adaptiveglass/sample/AppleNavigationHostContent.kt` | Exported content wrapper, Compose controller factory, sample-only diagnostic GC helper. |
| `docs/apple-native-navigation-host.md` | Architecture, ownership, lifecycle workaround, verification, limits, reproduction. |
| `docs/evidence/rin-53/…` | Sanitized evidence from automatic run 50988797298 (see evidence README). |

Key contract as delivered:

- Navigation stack/source of truth is `UINavigationController.viewControllers`; selected tab is
  `UITabBarController.selectedIndex`. Snapshots are read from UIKit, never from Compose.
- Unknown route, root pop, or navigation requests while `transitionCoordinator != nil` are
  rejected and counted. Push accepts duplicate route ids (new token/controller). Native back
  button, interactive edge-pop and host `popViewController` update the same stack.
- `shouldSelect` counts the ask and returns false when the requested tab is already selected:
  a repeated tap on the current tab does not pop that tab's stack to root (iOS 26 default
  behavior that we intentionally override). `didSelect`/`tabSelected` only records real
  selection changes. Switching tabs preserves each tab's stack and its Compose state holder.
- Rebuild snapshots current native state (selected tab, per-tab route ids, dark override) and
  installs a new tab controller/nav controllers/route tokens; old route and content references
  are released after K/N GC. Snapshot persistence/relaunch is sample scaffolding, not UIKit
  `UIStateRestoring`.
- Weak tab/route tracking exposes `created`, `released`, `alive`, `aliveTokens`, `stackTokens`,
  `liveControllers`, `liveContents`, lifecycle/delegate counters and an event log suffix.
- Safe area is read from the route view's `safeAreaInsets` and sent to Compose. Cross-runtime
  top-inset equality is not asserted (verified: iOS 26 both 64; iOS 17.5 host 44 / Compose 47
  with heading below nav bar); the test asserts both sides are non-zero, content begins below
  the real navigation bar frame, and bottom insets agree (83 / 83 on iOS 26; 49 / 49 on iOS 17.5).

## Important findings and fixes during implementation (self-review not just a rubber stamp)

1. **Optional UIKit trait style** — initial Swift code read `styleName(...)` as a non-optional;
   CI compilation required handling the optional; fixed before green.
2. **Swift test formatting** — missing space around `=` in a `let detail=…` line broke UI-test
   compilation; fixed.
3. **Stale inspection read** — after a push/pop, an immediate XCUITest read could see the old
   Compose inspection label. `inspectionSummary()` now includes an ever-increasing
   `inspectCount`; `inspectHost` polls until the label changes and retries a tap up to three
   times if needed. The final evidence shows no retry was needed.
4. **Kotlin/Native tracing GC** — weak Swift refs to popped Kotlin-created controllers remained
   alive until a GC cycle. The sample's `Inspect native host` action calls a sample-only
   `GC.collect()` helper before reaping weak records. This is evidence scaffolding, not a host
   cleanup mechanism; `created/released/alive` assertions are only meaningful in that context.
5. **Compose 1.12.2 reappearance stall (largest finding)** — after a native pop back to a
   previously visible route, Compose could lose either pointer input or subsequent
   recomposition/redraw. A diagnostic run showed window hit-testing landing on the correct
   route's `OverlayInputView` (so no stale UIKit overlay). Forwarding appearance manually,
   only forwarding first appearance, keeping the scene alive and calling appearance methods
   directly were all tested and did not solve both input and redraw. Final workaround in
   `AppleNativeNavigationRouteController`: on every later appearance of a retained route,
   detach the Compose child from its parent for 0.9 s (CMP's 0.5 s hierarchy check then
   disposes the old scene), add it back with constraints and deliver a fresh initial
   appearance transition. The route token/controller and the external Kotlin state holder
   persist; the Compose scene is rebuilt. This is documented in the guide and self-review as a
   CMP 1.12.2-specific sample workaround and a limitation (composition-local `remember` state
   is lost on re-show; compensation: keep state outside composition or in saved state).
6. **Legacy safe-area values** — actual iOS 17.5 host/Compose top values differ by 3 pt while
   the frame is valid; switched to the layout-based assertions listed above rather than
   demanding numeric equality.
7. **Repeated tab selection** — on iOS 26 the default `UITabBarController` behavior popped a
   pushed tab stack to root on re-tap. `shouldSelect` now rejects selection of the already
   selected tab; verified `stackTokens`/`created` unchanged and `route=detail depth=1`.
8. **Edge-swipe gesture** — recorded a bounded list of start-offset/hold combinations. On
   iOS 26.4.1 the first attempt (dx 0.01, 0.05 s hold) succeeded; on iOS 17.5 attempt 1 did
   not pop and attempt 2 (dx 0.0, 0.15 s hold) succeeded. This is reported honestly rather
   than claiming a first-attempt gesture on all runtimes.

## Validation summary

- Local Windows: `.\gradlew.bat :sample:testAndroidHostTest` green after code changes
  (12 tests total including `AppleNavigationHostProbeStateTest`); Android host compile green.
  Swift files parsed with tree-sitter (no Xcode locally; syntax check only).
- Automatic `Build samples` run [50988797298](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50988797298)
  at `fce44d2`: all three jobs success.
  - iOS 26.4.1 Simulator: 14/14 light tests pass, including both new tests; dark subset 4/4.
  - iOS 17.5 legacy Simulator: 7/7 tests pass, including both new tests; legacy dark 2/2.
  - iOS arm64 unsigned Device compile/link succeeded; Mach-O `minos 17.5`, SDK 26.4,
    weak `_OBJC_CLASS_$_UIGlassEffect` import and `AGGlassEffectFactory` symbol verified.
  - Android debug build/tests, existing API baseline check and negative ABI drift gate pass;
    no public API/ABI change and no ABI dump refresh.
- No manual workflow dispatch or rerun was used for the final run. A temporary quick iOS 26
  workflow used during diagnosis was removed before final delivery.
- Full evidence index with artifact digests, screenshots, native UI trees, action logs, host
  event extracts and build logs: [`docs/evidence/rin-53/README.md`](evidence/rin-53/README.md).

## Self-review checklist

| Check | Result |
| --- | --- |
| Scope limited to RIN-53; no core/material/API/ABI scope leak | Yes — diff against baseline touches only iOS host/probe/test, sample Kotlin probe, docs. |
| Public API/ABI impact | None; ABI check and negative gate passed in CI; no dump refresh. |
| Main-thread APIs guarded | `precondition(Thread.isMainThread)` on host operations; UI hosts/delegates are `@MainActor` where needed. |
| No stale route/tab state after native interaction | Snapshot reads UIKit directly; didShow/didSelect reapply state. |
| Repeated tab selection idempotent | Verified by action-log inspection (route/depth/stackTokens/created unchanged). |
| Back operations (system button, edge gesture, host pop) | Verified on both Simulator runtimes; edge gesture uses bounded recorded attempts. |
| Callback updates | Compose theme toggle after pop works; `onStateChange` mirrors snapshot; `inspect` after pop sees updated counters. |
| Ownership/release | Weak route/content refs + diagnostic GC show created/released/alive and token sets; rebuild releases old tokens; restored pop alive 3. |
| Test quality | New focused tests, explicit assertions, screenshots/UI trees/action logs exported; local common state-holder test. |
| Honest validation boundaries | Simulator only; Device is unsigned compile/link; physical device/VoiceOver/Reduce Motion/Transparency/soak not tested. |
| CI selection left intact | `Build samples` untouched in final diff; temporary quick workflow removed. |
| Documentation matches behavior | Host guide updated for explicit appearance/reinit workaround, reselect reject, gesture attempts, and evidence links. |

## Residual risks / explicit limitations

- **CMP 1.12.2 reappearance workaround is timing-based** (0.9 s detach against CMP's 0.5 s
  hierarchy check) and rebuilds the Compose scene. It would need revalidation on a CMP upgrade;
  composition-local state does not survive re-showing a retained route. The external sample
  state holder and all counters do survive. Long-run/animation-edge behavior was not exhaustively
  tested.
- **No physical-device run.** Device CI only compiles/links unsigned arm64; UIKit glass/effect
  availability is checked statically (weak import) but status-bar/device performance is unknown.
- **Accessibility features, reduce motion/transparency, VoiceOver and long soak** are deferred
  (RIN-95/96); only the two Simulator runtimes (iOS 26.4.1 and 17.5) are covered. iOS 18–25,
  iPad, landscape/RTL and Dynamic Type matrices are untested. Dark appearance was exercised
  via host override and trait refresh, not system appearance changes during the probe.
- **Gesture evidence is bounded retry:** on iOS 17.5 the first drag did not pop; a second exact-
  edge/0.15 s hold gesture did. This is recorded in the action log and should be considered a
  reliability caveat, not a deterministic first-try guarantee. The gesture wait after a pop
  was raised from 3 s to 8 s because the Compose scene reinit needs ~0.9 s and a 3 s wait
  raced it in a PR-triggered duplicate run (the gesture itself had popped correctly).
- **State restoration** is sample-level snapshot persistence, not `UIStateRestoring`; route
  arguments, deeper stacks and arbitrary Compose state are not restored.
- **Shared-file integration:** additive edits to `AdaptiveGlassApp.swift`, Xcode project,
  `simulator.sh` and `docs/development.md` may collide with other parallel tasks (e.g. RIN-52);
  this worktree was based on the fixed baseline and does not merge/rebase RIN-52.
- Temporary diagnostic-only code from the code-tested commit (hit-test visibility notices,
  per-tap notices, quick workflow) is removed by the final docs/cleanup commit; no behavioral
  changes follow `fce44d2`.

## Review gate

Ready for independent review as a **Draft PR**; do not merge until review is complete. The
evidence was collected from an automatic CI run on `fce44d2`; the commits after it contain
docs/evidence, removal of temporary diagnostics/workflow, and the test-only gesture wait
timeout fix described above.
