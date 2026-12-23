# RIN-53 revision-2 evidence — P2-1 remount recovery and P2-2 native swipe retry

Independent review: [Linear comment b580f260](https://linear.app/rinncode/issue/RIN-53#comment-b580f260-3588-4cea-9ba2-972615882793),
against base `13d8966414c1ef45fdf6e84b3d3cbd8afb63bcf3`. This revision changes only
`iosApp/AppleNativeNavigationHost.swift`, `iosApp/NativeNavigationProbe.swift`,
`iosApp/UITests/AppleNavigationHostTests.swift` and documentation/evidence. The published
sample API/ABI is unchanged; no dependencies, toolchain or deployment target changed.

Code-tested commit: **`698eebc68baaab687aa324207caa75fb50ccc6c5`** (includes
`55ca146` with the state machine and new regression tests; `698eebc` only fixes the
argument labels in new test helper calls). Evidence is the automatic **pull_request
Build samples** run [51080673737](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51080673737)
(Android 157724664702, iOS Device 157724665164, iOS Simulator 157724665328 — all success);
the PR External distribution experiment [51080673938](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51080673938)
is also success. No workflow was manually dispatched or rerun.

## Results on code-tested commit 698eebc

| Check | Result |
| --- | --- |
| iOS 26.4.1 Simulator light suite | **PASS — 16/16**, including all four `AppleNavigationHostTests` |
| iOS 17.5 Simulator legacy suite | **PASS — 7/7** (the existing two `AppleNavigationHostTests`; new P2-1 tests are in the iOS 26 light suite only) |
| iOS 26.4.1 dark subset / 17.5 legacy dark | **PASS — 4/4 / 2/2** (same run, unchanged selection) |
| Android build/tests, ABI check and negative drift gate | **PASS** (same run; cells unchanged) |
| iOS arm64 unsigned Device build | **PASS** (compile/link only; not installed/run on device) |

P2-1 regressions (both pass on iOS 26.4.1 light; only these two tests use the launch
argument `--native-navigation-reattach-delay-ms=4000`):

- `testAppleNavigationFastTabSwitchDuringPendingRemountRecovers` (107.4 s):
  after the native back to depth 1, Compose text disappears while the route is detached;
  the test taps Gallery and waits 4.5 s, past the old 4 s deadline. On returning Home the
  retained depth-1 route (`stackTokens=1/4`, `created=5`) recovers with `alive=4`,
  `topChildren=1`, `remountsScheduled=2 remountsInstalled=1 remountsCancelled=1
  remountsDeferred=0`, and the real Compose `Toggle theme` callback changes style to dark.
  The host event sequence contains `remountScheduled:#4` → `tab-select:gallery` →
  `remountCancelled:#4` → `tab-select:home` → `remountScheduled:#4` → `remountInstalled:#4`.
- `testAppleNavigationConsecutiveNativeBacksDuringPendingRemountRecover` (99.8 s):
  depth 3 is pushed, then two native back taps happen during the 4 s detach window.
  After the first back `#5` is pending; the second back cancels it and schedules `#4`.
  Final state: `stackTokens=1/4`, `created=6 released=2 alive=4 aliveTokens=1,2,3,4`,
  `topChildren=1`, `remountsScheduled=2 remountsInstalled=1 remountsCancelled=1
  remountsDeferred=0`, and a real Compose `Toggle theme` callback changes to dark.
  Event sequence: `remountScheduled:#5` → `remountCancelled:#5` → `remountScheduled:#4`
  → `remountInstalled:#4`.

Raw action/inspection logs for both tests: [ios26.4-simulator](ios26.4-simulator)
(`11-fast-tab-remount-action-log.txt`, `12-consecutive-back-remount-action-log.txt`, plus
the full teardown action logs). Host events are in
[logs/ios26.4-remount-host-events.txt](logs/ios26.4-remount-host-events.txt) and the full
light-run extract in [logs/ios26.4-host-events.txt](logs/ios26.4-host-events.txt).

P2-2 evidence in the re-run `testAppleNavigationHost` (native navigation-bar title, not
Compose, decides whether to retry):

- iOS 26.4.1: `edge swipe before: native back button label=Detail` → attempt 1 (dx 0.01,
  hold 0.05 s) → `edge swipe attempts=1 nativePopConfirmed=true`.
- iOS 17.5 legacy: `edge swipe before: native back button label=Detail` → attempt 1
  `did not pop the native stack (back button label=Detail); retrying` → attempt 2
  (dx 0.0, hold 0.15 s) → `edge swipe attempts=2 nativePopConfirmed=true`.
  Both then wait for Compose without sending another gesture. Logs:
  [ios26.4 full main action log](ios26.4-simulator/action-logs/full-main-test-action-log.txt)
  and [ios17.5 full main action log](ios17.5-simulator/action-logs/full-main-test-action-log.txt).

## CI note (not hidden)

A push-triggered Build samples run on the same commit, [51080651770](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51080651770),
failed once in the legacy `testAppleNavigationRestoresStateAcrossRelaunch`: after the fresh
launch, the first synthesized Gallery-tab tap did not reach the host (host runtime log has no
tab-select/shouldSelect notice after the tap), so the expected Gallery content never appeared.
The same commit's pull_request run 51080673737 passed 7/7 legacy tests including that test and
16/16 light tests. This is recorded as an unrelated XCUITest interaction flake, not as a P2-1
or P2-2 defect. No manual rerun was performed.

## Files

- [provenance.json](provenance.json) — commits, run/job links, environment, artifact digests,
  per-file SHA-256; [SHA256SUMS.txt](SHA256SUMS.txt) — local checksum list.
- [logs/new-test-summary.txt](logs/new-test-summary.txt) — passed test lines/counts.
- [logs/ios26.4-simulator-light.log](logs/ios26.4-simulator-light.log) and
  [logs/ios17.5-simulator-legacy.log](logs/ios17.5-simulator-legacy.log) — sanitized full logs.
- [logs/toolchain.txt](logs/toolchain.txt) — same toolchain as the original evidence; note
  Kotlin `2.3.20` here is Gradle 9.5.0's embedded Kotlin; the project version directory is
  2.4.21 (no change from baseline).
- Artifact digest `ios-evidence-Simulator` = `sha256:7f19afc0688c9052e6175d692e41866b795bba2514d666cb7fee2f3b4c5fe9ae`;
  `AdaptiveGlass-simulator-arm64.zip` SHA-256 =
  `2a5dc9a671e427574449dc6c5934d122b57187fd5a16515c2632b91136d3005b`.
- Unchanged previous two-runtime screenshots/native trees/action logs remain under the
  [original evidence index](../README.md); this folder is additive for the P2 revision.
