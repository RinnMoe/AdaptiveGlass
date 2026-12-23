# RIN-54 self-review — dual-platform navigation consumer integration (G3.3)

**Task:** RIN-54 · G3.3 双平台导航示例与消费者集成  
**Branch:** `codex/rin-54-dual-platform-navigation-consumer`  
**Fixed baseline:** `bedaefe5ebd96ebaed1548dee5bca9e296a63da9`  
**Tested code commit:** `b6951e2d9f61c2d09aab44b4ffdb4afebb886ba2`  
**Draft PR:** https://github.com/RinnMoe/AdaptiveGlass/pull/16  
**Gate:** Draft / OPEN; Linear RIN-54 → **In Review**. No merge, close, release, G4 or MyCHU production change.

## P1-01 remediation — restore the original Apple consumer glass-control gate

The independent review of `6653969e1b2fb235b1e6ea70572907505072873d` blocked merge on
**P1-01**: the first RIN-54 revision replaced the existing External Distribution Apple
consumer gate (`DistributionTests.testGlassOverChangingComposeContent` and
`testDarkAppearance`, run by `test_on`/`test_runtime`) with `ConsumerNavigationTests`.
Although the old test source stayed in the repository, CI no longer ran its native-material
factory logs, light/dark appearance checks, or light-mode release logs. Historical pass
evidence does not authorize removing the continuing regression gate.

This revision is **CI/documentation-only**:

- `experiments/distribution-consumer/iosApp/ci/verify.sh` restores the original
  `test_on`/`test_runtime` block and its assertions from the baseline (factory logs for
  `Glass +1`, `Add drop`, `GlassSurface`; `UIGlassEffect` on iOS 26 and `UIBlurEffect` on
  iOS 17.5; dark appearance; light-mode release log; attachment/runtime-log export and
  `Executed 1 test, with 0 failures`). After that original gate it incrementally runs the
  new `ConsumerNavigationTests` (`Executed 2 tests, with 0 failures`) on both runtimes.
  Relative to baseline, the verifier diff is exactly **27 insertions / 0 deletions**: only
  the new `run_consumer_navigation_tests` helper and its two invocations were added; every
  original `test_on`/`test_runtime` line is byte-identical to the baseline gate.
- Both gates run in the same External Distribution Apple job and share its single isolated
  producer publication and copied-consumer build. No duplicate producer job or build chain
  was added. The Apple job timeout is raised from 55 to 90 minutes to fit both suites.
- No Android or Apple consumer product source/test implementation was changed by this
  remediation. Existing RIN-54 Android runs (519 + 519 checks, 9/9 host tests) and the
  historical Apple navigation-only runs (`51335960917`, `51349144780`) are reused as the
  navigation evidence; those historical Apple runs are explicitly **navigation-only** and
  are not cited as proof of the restored legacy gate. The remediation HEAD's automatic
  CI result is recorded in Draft PR #16 and Linear RIN-54.

## 1. S0 audit and minimum implementation plan

The repository already had one independent consumer at `experiments/distribution-consumer`,
consuming `moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin67.1` through a restricted
filesystem Maven repository and building an Apple static framework. Its existing Android and
Apple pages only exercised glass controls; there was no host-owned navigation state, no
Material/Floating selection, no disabled navigation scenario, no UIKit native tab/nav host in
the consumer, no consumer navigation tests and no integration guide.

RIN-54 therefore extended that existing consumer and its External Distribution Experiment
instead of creating a second build chain:

1. Add consumer-owned Android navigation state/UI and targeted emulator verifier.
2. Add a consumer-owned UIKit host around Compose content using the existing static framework,
   plus targeted XCUITest coverage of stack, selection, restore, safe area, theme and release.
3. Reuse the existing isolated publication and apply only the minimal CI changes needed to run
   the new consumer tests; document the contracts, commands, fallback and limits.
4. Do not touch published library code/consumers other than this experiment; do not change
   public API/ABI, dependency/toolchain versions or the candidate coordinate.

## 2. Scope and ownership review

`git diff bedaefe..b6951e2` changes 17 non-evidence files under
`experiments/distribution-consumer`, `.github/workflows/distribution.yml`, `README.md` and
`docs/`. No files under `adaptiveglass-core/`, `adaptiveglass-material3/`, `sample/`, `androidApp/`,
`iosApp/`, Gradle wrapper/version catalog or `api/` differ from the baseline. No public ABI dump
was refreshed, and no ABI/version/dependency upgrade was made. The producer's candidate version
remains `0.0.0-rin67.1`; the Android consumer resolves the material3 coordinate via Gradle
Module Metadata to the published Android artifact and upstream LiquidGlass 1.0.0.

### Android contract

- `AndroidConsumerNavigationState` is the sole owner of selected destination, tab history, one
  stack per tab (root + repeated `detail`), per-item disabled state, theme, layout selection,
  RTL/host switches and raw/accepted/reselect/back counters. The library `GlassNavigationBar`
  receives `selected`, `enabled`, accessible names and `onClick` on every recomposition and
  never owns or changes them.
- `AndroidConsumerNavigationApp` renders both reviewed layouts via the single public
  `GlassNavigationBar` overload (`Material` and `Floating`), passes Scaffold padding to content
  only, wraps it in `GlassControlsBackdrop(background, dark)` and does not add a second inset.
- The consumer installs `BackHandler`; back first pops its detail stack and then returns to the
  previous tab. Repeated selection is explicitly a host policy (increments counters and scrolls
  to top) rather than component state. Disabling Library is per-item host state; raw counting
  happens before the host gate so actual component leakage would be observable.
- `rememberSaveable` state holds host data across `Activity.recreate()`. The entry lifecycle
  `DisposableEffect` records Compose content entry/disposal; it is a lifecycle observation, not a
  heap-leak proof.
- The consumer directly passes the actual `LocalLayoutDirection` to the component. In RTL
  Floating it therefore exercises the RIN-52 automatic `FloatingMaterialFallback`, not a new
  RTL renderer. Unsupported host `None` routes to the non-glass Material/Floating fallback.

### Apple contract

- `ConsumerNativeNavigationHost.swift` is consumer-app-level UIKit code adapted from the
  validated RIN-53 sample host (types/logger renamed, comments adjusted). It is deliberately not
  a new library API or public ABI. `UITabBarController` owns tab selection;
  each tab has its own `UINavigationController` owning its stack, native bars, transitions and
  back path. Compose only supplies `ComposeUIViewController` content through the existing
  `DistributionConsumerShared` static Kotlin/Native framework.
- SwiftUI is only the outer `UIViewControllerRepresentable` entry. `ConsumerNavigationContent`
  and its state holder mirror read-only host state and send intents through closures; weak host
  captures avoid cycles.
- The consumer retains RIN-53's CMP 1.12.2 0.9-second detach/re-add workaround and its
  state-machine behaviour for a retained route. It is still sample-level workaround code, so
  composition-local `remember` is not guaranteed to survive reappearance; the external Kotlin
  state holder demonstrates where durable route content state should live.
- Host rebuild is in-process snapshot reconstruction, and the relaunch test's
  `UserDefaults` `--consumer-navigation-persist/restore` path is scaffolding. Neither is UIKit
  `UIStateRestoring`, a production persistence API or a stable contract.

## 3. Implementation findings and corrections (self-review is not a rubber stamp)

1. **Android fallback layout defect found by the consumer verifier and fixed before evidence.**
   The initial consumer glyph used `Canvas(Modifier.fillMaxSize())` in the navigation icon slot.
   It worked in the Floating lens slot but in the stock Material 3 NavigationBar fallback it
   expanded the bottom bar to full-screen height (`paddingBottom=2400px`) and pushed content off.
   The glyph was changed to `Canvas(Modifier.size(24.dp))`; the final two-target runs show
   `paddingBottom=215px` on API34 and Material bottom padding matching 80dp+inset. This was a
   consumer example bug, not a published component change. The verifier caught it because it
   asserts Scaffold padding against measured density/bar height instead of only checking labels.
2. **Independent publication rather than project dependency.** The final copied consumer was
   produced from a `git archive` of the branch and a separate Gradle user home, resolving only
   the local Maven coordinate. The dependency tree contains `adaptiveglass-material3` →
   `adaptiveglass-material3-android` → LiquidGlass 1.0.0; no project dependency path exists.
   The APK built from the final source copy has the same SHA-256 as the one driven on both
   Android targets.
3. **Apple compile failure corrected from real CI.** The first Apple consumer CI run failed at
   Kotlin/Native compile because the wrong `platform.UIViewController` import was used
   (`9ef04a6` changed it to `platform.UIKit.UIViewController`). No product code/AI inference
   was used in its place; the final run compiled both static slices and Xcode for both device
   and Simulator.
4. **Apple UI test expectation corrections from real CI.** The first full Apple UI run compiled
   and passed the relaunch test, but the integration test failed because Compose tap counters
   are per retained route/content holder, not global: after returning to the Home detail route,
   its first tap is 1 (not 2), and after a tab round-trip its next tap is 2 (not 3). An earlier
   correction also aligned two-cycle route creation accounting (+2, not +4). The final
   `b6951e2` run passed both tests on iOS 26.4.1 and iOS 17.5. These were test expectation
   corrections; no host state machine was rewritten to satisfy a test.
5. **Existing sample CI failure reported transparently.** On `b6951e2`, the automatic push
   Build samples run is 3/3 success; the pull_request Build samples run failed one job in the
   unchanged sample-app UI test
   `AppleNavigationHostTests.testAppleNavigationConsecutiveNativeBacksDuringPendingRemountRecover`
   (`Missing content fragment: Host: tab=home selected=home route=detail depth=1...`). That path
   is not touched by RIN-54; the same commit's consumer Apple CI run passed both runtimes. Per
   instructions it was not manually rerun and no historical sample state machine was changed.
   The final docs/evidence push gets its own automatic CI result, reported in the PR/Linear
   delivery comment.
6. **Evidence sanitization.** The local verifier originally recorded the absolute workspace APK
   path in `inputs.log`; this was removed in the verifier (placeholder path), existing evidence
   logs were sanitized, absolute local JDK/host name paths were sanitized, and only sanitized
   Apple attachments/logs were copied. No device serials, user paths or secrets are included.
7. **Isolation and environment resilience.** A local Gradle daemon OOM was encountered during a
   clean rebuild while multiple producer/consumer daemons and an emulator were active; it was
   not a code/test failure. Stopping unused daemons and rebuilding with `--no-daemon` and a
   bounded heap succeeded (35 s), then the clean archive rebuild from the final source gave
   the same APK hash. This does not change the checked-in toolchain.

## 4. Targeted verification results

| Area | Result | Evidence |
| --- | --- | --- |
| Isolated local Android publication/audit | **Pass** — only filesystem Maven; candidate coordinates unchanged; 22 audited files | `docs/evidence/rin-54/logs/publication.txt`, `candidate-artifacts.json` |
| Independent Android consumer host tests | **Pass** — 9/9 tests, 0 failures | `android-host-tests/TEST-…xml` |
| Android API34 physical (Redmi, AGSL) | **Pass** — 519 checks; Floating/Material, disabled, Back, theme, RTL fallback, host fallback, recreation, cycles | `docs/evidence/rin-54/android-api34-physical/run.json` |
| Android API24 emulator (visual fallback) | **Pass** — 519 checks; same consumer paths on non-sampling fallback | `docs/evidence/rin-54/android-api24-emulator/run.json` |
| Apple consumer iOS 26.4.1 Simulator | **Pass** — 2/2 tests, 0 failures (229.443s) | External run `51335960917`, `ios26.4.1-simulator/` |
| Apple consumer iOS 17.5 Simulator | **Pass** — 2/2 tests, 0 failures (173.129s) | External run `51335960917`, `ios17.5-simulator/` |
| P1-01: preserved existing Apple glass-control gate | **Restored in `verify.sh`** — original `test_on`/`test_runtime`, light/dark runs, `UIGlassEffect`/`UIBlurEffect`, factory/release logs and both runtimes retained; automatically executed alongside navigation in the remediation HEAD CI | `experiments/distribution-consumer/iosApp/ci/verify.sh`; remediation result in PR #16 / Linear |
| Apple unsigned arm64 Device compile/link | **Pass** — minos 17.5, sdk 26.4, weak UIGlassEffect import, single factory symbol; **not a physical device run** | `logs/ios-device-*.txt` |
| Apple consumer CI (prompt macro: both jobs) | **Pass** — External distribution 2/2 jobs success; Android host tests also pass in CI | [run 51335960917](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51335960917) |
| Automatic Build samples on tested code commit (push) | **Pass 3/3** — Android, Device, Simulator | [run 51335952497](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51335952497) |
| Automatic Build samples on tested code commit (pull_request) | **1 unrelated existing sample-test failure** — see correction #5; same-code push run passed | [run 51335960711](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51335960711) |
| Public API/ABI change | **None** — no dump refresh, no library module diff, baseline ABI files untouched | `git diff` scope check |

Pass/fail table excludes historical RIN-52/53 component matrices: RIN-52's four-target Material
matrix, Floating/AGSL/fallback/RTL matrix, and RIN-53's full sample host tests are reused as
accepted evidence. RIN-54 re-executed no manual full matrix and no manually dispatched CI.
The original independent-consumer glass-control gate is a **preserved automatic regression
gate** in External Distribution, not a manual historical rerun; after P1-01 it runs together
with the incremental navigation gate rather than being replaced by it.

### Explicitly Not tested / not claimed

- Physical iPhone run, real VoiceOver/TalkBack traversal and keyboard focus order;
  Reduce Motion/Transparency, long-duration soak, GPU timing, frame rate, memory leak proof or
  performance acceptance (RIN-95/RIN-96 or later).
- iOS 18–25 intermediate runtimes, iPad, landscape/RTL/Dynamic Type matrix, custom insets and
  arbitrary OS accessibility sizes; Android devices outside API34 physical and API24
  emulator; API 33–37 devices/other OEMs other than API34 physical.
- Upstream LiquidGlass native glass RTL support. RIN-54 demonstrates the already approved
  automatic non-glass RTL fallback and no drag commit, not native glass RTL.
- A standalone consumer XCUITest for an interactive cancelled drag, UIKit scene
  `UIStateRestoring`, true cross-process Compose state restoration, or arbitrary deep links.
  RIN-53's cancelled-drag-evidence boundary and snapshot scaffolding limitation remain.
- No stable public navigation host API: Apple host code is consumer/sample-level. No public
  API freeze, release publication, MyCHU production integration or G4 work was performed.

## 5. Residual risks and review conclusion

1. The consumer Apple host is a vendored internal adaptation of the RIN-53 sample host
   (~800 lines). It is isolated to the experiment and clearly documented as non-public, but a
   future CMP upgrade or host fix must be manually mirrored/revalidated. It does not change
   published libraries or claim a stable Swift API.
2. The CMP 1.12.2 reappearance workaround depends on a 0.9-second wait and recreates the scene;
   composition-local `remember` is not preserved after a retained route returns. Consumers
   needing such state must lift it out of composition or use saved state; CMP upgrades require
   fresh validation.
3. Android per-entry disposal counters are observational; they do not prove the underlying
   Compose runtime releases every allocation, and there is no soak/memory claim. Android RTL
   fallback intentionally disables lens drag; native glass RTL remains unsupported upstream.
4. The evidence uses simulated iOS runtimes and one physical Android device; the CI device job
   is compile/link only. Accessibility/assistive technology, performance and long-duration
   behavior remain unverified.
5. The unrelated existing sample `AppleNavigationHostTests` failure in one PR copy run is an
   outstanding flake/regression signal for the existing RIN-53 test suite, not evidence of a
   RIN-54 consumer failure. It is recorded, not hidden or fixed in scope.

**Self-review conclusion (after P1-01 remediation):** all RIN-54 acceptance-targeted new consumer
paths are implemented and verified, the original independent-consumer Apple glass-control CI
gate has been restored as an additive regression gate, no public API/ABI or library behavior
was changed, and no consumer product source was changed by the remediation. The remediation
HEAD is a CI/documentation-only revision awaiting the independent review's incremental check.
Keep PR #16 **Draft**; stop at the independent review gate. RIN-54 remains **In Review**;
no merge, close, release or G4.

## 6. Reproduction pointers

- Full guide: [consumer-navigation-integration.md](consumer-navigation-integration.md)
- Evidence index/provenance: [evidence/rin-54/README.md](evidence/rin-54/README.md),
  [evidence/rin-54/provenance.json](evidence/rin-54/provenance.json)
- Android host tests: `cd experiments/distribution-consumer && ./gradlew :shared:testAndroidHostTest`
- Android emulator verifier: `python experiments/distribution-consumer/androidApp/verify-navigation-emulator.py --serial <serial> --apk <isolated-consumer-apk> --evidence <dir>`
- Apple: let the existing External Distribution Experiment run `iosApp/ci/verify.sh`; local
  macOS reproduction is in the guide (`bash iosApp/ci/verify.sh "$evidence"` after publication).
- Reused component authorities: [RIN-52 evidence](evidence/rin-52/README.md) /
  [Floating RTL evidence](evidence/rin-52-floating-rtl-fallback/README.md) and
  [RIN-53 evidence](evidence/rin-53/revision-3/README.md) /
  [Apple host guide](apple-native-navigation-host.md).
