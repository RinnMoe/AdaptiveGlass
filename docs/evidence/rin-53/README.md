# RIN-53 evidence — Apple native navigation host

Automatic **Build samples** run [50988797298](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50988797298)
on code-tested commit **`fce44d2c72c8f9576dbab8f5460b1829cfad49cf`**, based on fixed baseline
`9efe4721c4f9b4bea2c10665019f96a92b262bd9`. No workflow was manually dispatched or rerun.
The following docs/diagnostics-only commit removes temporary hit-test notices and a temporary
quick workflow; product behavior is unchanged from `fce44d2`.
A test-stability follow-up after that cleanup only raises the edge-swipe wait timeout from
3 s to 8 s so it cannot race the Compose scene reinitialization (~0.9 s). No product code or
recorded evidence changes with that follow-up.

> **Independent-review revision (P2-1 / P2-2, 2026-12-22/23):** this revision is
> code-tested at `698eebc68baaab687aa324207caa75fb50ccc6c5` on base
> `13d8966414c1ef45fdf6e84b3d3cbd8afb63bcf3`. The revision adds the remount state machine,
> native-stack-based swipe retry decision, and two targeted iOS 26.4.1 regressions. Raw
> evidence from its passing automatic pull_request run (51080673737; 16/16 light, 7/7
> legacy) is in [revision-2/README.md](revision-2/README.md) and
> [revision-2/provenance.json](revision-2/provenance.json). The older fce44d2/13d8966
> evidence below is retained for the unchanged two-runtime matrix and host baseline.

> **Main-integration revision (2026-12-23, current):** after RIN-52 became actual main
> `4017759af71b1af10999e543ec4210b451e0f139`, the branch was rebased (19 commits, no
> conflict) and code-tested at `5d473b1eaf723417e6950edfee064c48f4255974`. RIN-52's 340-file
> delta is preserved exactly; only shared `docs/development.md` differs from main by the
> appended RIN-53 paragraph. The final P2-2 test-only guard refuses to retry on missing or
> unexpected native back-button state and handles a late `Home`; see
> [revision-3/README.md](revision-3/README.md) and
> [revision-3/provenance.json](revision-3/provenance.json). Automatic runs on `5d473b1`:
> push 51250153594 3/3, PR 51250159625 3/3, External distribution 51250159640 success;
> iOS 26.4.1 16/16 light, legacy 7/7, dark 4/4, legacy dark 2/2.

## Result

| Check | Result | Evidence |
| --- | --- | --- |
| iOS 26.4.1 Simulator — light suite (iPhone 17) | **PASS** — 14/14 UI tests, including both `AppleNavigationHostTests` | [ios26.4-simulator-test.log](logs/ios26.4-simulator-test.log), [attachments](ios26.4-simulator) |
| iOS 17.5 Simulator — legacy suite (iPhone 13) | **PASS** — 7/7 UI tests, including both new tests | [ios17.5-simulator-test.log](logs/ios17.5-simulator-test.log), [attachments](ios17.5-simulator) |
| iOS 26.4.1 / 17.5 Simulator — unchanged dark subsets | **PASS** — 4/4 and 2/2 respectively (not rerun separately; in same CI run) | job log / CI run page |
| iOS arm64 unsigned Device build (compile/link) | **PASS** — not installed or run on hardware | [device-build.log](logs/device-build.log), [device-macho.txt](logs/device-macho.txt), [device-glass-import.txt](logs/device-glass-import.txt), [device-factory.txt](logs/device-factory.txt) |
| Android debug build and tests, API baseline and negative drift gate | **PASS** — same automatic run; no public API/ABI change | [api-check.txt](logs/api-check.txt), [api-negative.txt](logs/api-negative.txt), CI job |
| Physical iPhone, VoiceOver traversal, Reduce Motion/Transparency, long soak | **NOT TESTED** — out of this targeted scope, deferred to RIN-95/96 | — |
| iOS 18–25 intermediate runtimes, iPad, landscape/RTL, Dynamic Type matrix | **NOT TESTED** | — |
| `UIStateRestoring` scene restoration | **NOT IMPLEMENTED** — sample-level snapshot rebuild and relaunch restore only | — |

Run jobs (all `success`): [Simulator 157414120127](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50988797298/job/157414120127),
[Device 157414119734](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50988797298/job/157414119734),
[Android 157414120219](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50988797298/job/157414120219).

Environment from [toolchain.txt](logs/toolchain.txt): macOS 26.7.3 (25G342), arm64;
Xcode 26.4.1 (17E202); iOS SDK 26.4; iOS Simulator SDK 26.4; iOS 26.4.1 (23E254a) and
downloaded iOS 17.5 runtimes; Temurin 21.0.13.1+2; Gradle 9.5.0 with its embedded
Kotlin 2.3.20 (the project version catalog remains Kotlin 2.4.21).

## Evidence contents

- [provenance.json](provenance.json) — run/job links, source and toolchain identity,
  artifact digests, per-file SHA-256 and sanitized attachment map.
- [SHA256SUMS.txt](SHA256SUMS.txt) — SHA-256 of every committed evidence file.
- `ios26.4-simulator/` and `ios17.5-simulator/` — attachments exported by
  `xcrun xcresulttool` from each `.xcresult`:
  - `screenshots/01…09` — native tab/nav chrome, Compose content, dark, depth 2,
    after edge swipe, gallery detail, rebuilt dark, final light, restored-after-relaunch.
  - `native-ui-trees/…-native-ui-tree.txt` — XCUITest native accessibility trees.
  - `action-logs/` — the test's own action/inspection logs (including both full
    `full-*-test-action-log.txt` records). These carry the exact inspection summaries.
- `logs/` — sanitized simulator logs (runner repo path replaced with `<repo>`),
  host lifecycle event extracts from the unified runtime logs, Device build logs,
  ABI check logs, toolchain, and device linker/factory checks.
- Source explanation and known limits: [apple-native-navigation-host.md](../../apple-native-navigation-host.md),
  [RIN-53 self-review](../../rin-53-self-review.md).

## Recorded assertions (from action logs)

- `post-pop Compose interaction: Toggle theme dark then light` recorded on both runtimes
  after returning from depth 2 by the native back button; `inspect[after-system-back-button]`
  shows `route=detail depth=1 stack=home/detail` and `created=5 released=1 alive=4`.
- Left-edge interactive pop: iOS 26.4.1 succeeded on attempt 1 (`dx 0.01 -> 0.9`, hold 0.05 s);
  iOS 17.5 attempt 1 did not pop and attempt 2 (`dx 0.0 -> 0.9`, hold 0.15 s) succeeded.
  `inspect[after-edge-swipe]` then shows depth 1, `created=6 released=2 alive=4`, and
  `popReq` unchanged (the host did not perform the pop).
- Repeated tap on the current Gallery tab while a Detail is pushed:
  `inspect[gallery-detail-reselect]` still shows `route=detail depth=1 stack=gallery/detail`
  with the same `stackTokens=2/9`; `created` stays 9 (no pop, no new route). The host
  `shouldSelect` ignores re-selection of the current tab; `selectAsked` still increments.
- In-process rebuild: `inspect[after-rebuild]` shows `gen=2 style=dark`, stack `home/detail`,
  `created=14 released=10 alive=4 aliveTokens=11,12,13,14`; after the following host pop,
  `created=14 released=11 alive=3`. Final light state: `created=14 released=11 alive=3`.
- Relaunch restore: `inspect[after-relaunch]` shows Gallery → Detail, dark, `created=4 alive=4
  released=0`; after host pop `alive=3`. This is sample snapshot persistence, not UIKit
  `UIStateRestoring`.
- The host notice extracts in `logs/*-host-events.txt` record raw delegate/lifecycle events
  (including app relaunch boundaries and `did-show`, `tab-select`, `theme:dark|light`,
  `release:#token`); the action logs are the primary inspection evidence.

## Artifact digests (GitHub artifacts)

- `ios-evidence-Simulator`: `sha256:2d7abeaa038386ffbf9c4072e690eefed000e3d83f038caa317c36ac58a89fa2`
- `ios-evidence-Device`: `sha256:be8314e33d32e2e72c760fa4bc12f0879fd08bb71e377350ac3fa029b7a03cbd`
- `ios-device-arm64`: `sha256:0159be49e918dc4ba1708d53dce135420dbd8fa4a167e2ee5ddb62446722294d`
- `android-build-evidence`: `sha256:ad8423e38227ff5833f9f1345f381abe006a5f00a55fade064836f1413ee2443`
- `AdaptiveGlass-simulator-arm64.zip`:
  `4CF6221D3E21EA41307C3884F3792B06288986F975CF91CEAB9AC60069BFD571`
- `AdaptiveGlass-device-arm64.zip`:
  `2FE33FB0C1C0F79C947EA4F02233130CFABC1E6E41B0A895B7EFAAB1092840D2`

Device proof from `device-macho.txt`, `device-glass-import.txt`, `device-factory.txt`:
`Mach-O 64-bit executable arm64`, `LC_BUILD_VERSION` `minos 17.5`, `sdk 26.4`;
`(undefined) weak external _OBJC_CLASS_$_UIGlassEffect (from UIKit)`;
`0000000001d49688 (__DATA,__objc_data) external _OBJC_CLASS_$_AGGlassEffectFactory`.
This is an unsigned link check, not a physical-device or release validation.

## Notes and limitations

- Evidence was exported from the automatic run for `fce44d2`; the final docs/cleanup commit
  only removes temporary diagnostics and the temporary quick workflow. No product behavior,
  dependencies, deployment targets, ABI dumps or toolchain were changed in that cleanup.
- The simulator screenshots show the native tab bar and navigation bar on both runtimes and
  are not performance or long-duration evidence. All iOS results are Simulator-only except
  the unsigned Device compile/link.
- A PR-triggered duplicate run hit a test-side race: the edge gesture did pop (host log shows
  `willAppear #4 → did-show #4`), but the 3 s wait missed the reinitialized Compose text and the
  next attempt popped again; the wait was raised to 8 s in a test-only follow-up commit.
- Temporary hit-test diagnostics (`visibility:token…`, per-tap notices) are present in the
  recorded `fce44d2` runtime extracts and were removed in the docs cleanup commit.
- Known limitations are documented in the host guide: CMP 1.12.2 reappearance workaround requires
  reinitializing the Compose scene (composition-local state is lost), no VoiceOver/Reduce
  Motion/soak validation, no UIKit scene restoration, and only the two listed Simulator runtimes
  were exercised.
