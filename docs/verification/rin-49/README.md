# RIN-49 runtime verification evidence

This directory contains the selected, committed runtime evidence for
`GlassToolbar` and `GlassFloatingActionButton` on the fixed G2 baseline
`865b3a2d30014b2aee6dde01e417cf736e1bee5f`. Raw trace files, full logs and
reproducible commands are listed in the [self-review report](../../rin-49-self-review.md).

## Android

The same debug APK (`sha256 3f8e4430bc3c9d9f4ab586352381f4faeb0ccca405c7b2e9a141bee4f304db64`)
was installed and hash-verified on three dedicated emulators. Each subdirectory
was produced by:

```sh
python androidApp/verify-toolbar-fab-emulator.py --serial emulator-NNNN \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/verification/rin-49/android-apiNN
```

| Directory | API / actual path | AVD | Cold wait to painted toolbar | Toolbar rect px | FAB rect px | Toolbar / FAB mean abs diff vs uncovered backdrop | ART trace |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `android-api35` | 35 / `AndroidAgsl` | `rin49-api35` (`swiftshader_indirect`, x86_64) | 13534.1 ms | `0,0,1080,296` | `870,2127,1017,2274` | `66.62` / `54.184` | SLOW trace, 83,977,403 bytes, `createGlassRenderEffect=1`, `RuntimeShader=1` |
| `android-api32` | 32 / `AndroidVisualFallback` | `rin49-api32` (`swiftshader_indirect`, x86_64) | 4513.7 ms | `0,0,1080,231` | `870,2148,1017,2295` | `88.841` / `56.52` | Not applicable (pre-API 33 fallback) |
| `android-api24` | 24 / `AndroidVisualFallback` | `rin49-api24` (`swiftshader_indirect`, x86_64) | 1619.4 ms | `0,0,1080,231` | `870,2064,1017,2211` | `89.363` / `56.259` | Not applicable (pre-API 33 fallback) |

- Density is 2.625 on all three (420 dpi). The screen is 1080 x 2400 px.
  Toolbar height is 64 dp (168 px) plus the system top inset: 128 px on API 35
  and 63 px on API 24/32. The toolbar starts at `y=0` and its actions sit below
  that inset. All actions measure 126 x 126 px (48 dp); the FAB measures
  147 x 147 px (56 dp). Detailed node bounds and log state transitions are in
  each `run.json`; selected UIAutomator dumps are beside the screenshots.
- `run.json` is the fail-closed result of the local gate
  (`"passed": true, "failures": []` on API 35/32/24). The script checks:
  cold painted content; title/action/FAB layout and insets; 48 dp and 56 dp
  targets; enabled content descriptions; one callback per activation for the
  back, filter, create-project and FAB actions; disabled semantics
  (`enabled="false"` on those native Button nodes) with count stability during
  coordinate taps; re-enabled dispatch; light/dark theme; narrow width (toolbar
  shrinks) with title width reduction and long-title ellipsis while all actions
  stay reachable; removal clearing the accessibility tree; restoration
  rebuilding working controls; activity recreation resetting counters and
  rebuilding; 1.5x system font keeping targets and accessible text; pixel
  difference against the same regions with the controls removed; and API>=33
  ART trace evidence.
- The API 35 trace was captured with `am start --start-profiler ... --streaming`
  on a cold launch, stopped, pulled and scanned for the upstream
  `createGlassRenderEffect` and Android `RuntimeShader` symbols. Raw trace:
  `evidence/rin49-api35/creation.trace` (`sha256 a5e40701541b315478f4ac9700caf2c47ebc6698cc68356fb0f1da0b1dc71883`,
  83,977,403 bytes, kept only in the local worktree, not committed). The gate
  records only its magic and symbol evidence in `run.json`. Those symbol hits
  support that the upstream AGSL code was present in the ART trace; they are
  not by themselves a reconstructed full call trajectory, and the raw trace
  was not replayed during the documentation review. The rendered glass
  differences below are the separate runtime pixel evidence.
- Actual pixel swaps are visible in the committed screenshots. API 35/AGSL
  shows spatial blur/tint/refraction of the striped backdrop through the
  toolbar and tinted glass on the FAB. API 24 and API 32 show the upstream
  opaque gradient/rim fallback (no sampling) and no AGSL trace gate applies.
  Light/dark stripes, disabled muted state, narrow/long title truncation,
  1.5x font, removed, restored and recreated states are captured for each API.
- Host-polled cold wait includes the slow software-rendered API 35 first AGSL
  frame (consistent with the known G1.5 first-frame limitation) and is not a
  VSYNC/GPU latency measurement. No historical G1.5 contrast matrix,
  `GlassButton`/`GlassSurface` matrix, or performance suite was rerun locally.

### Android helper unit tests

`python -m unittest discover -s androidApp -p 'test_verify_*.py' -v` passes
20 tests (existing hardening/showcase helpers plus four new Toolbar/FAB parser,
pixel-difference and trace-pattern tests). The CI Android job runs this command
and passed it on commit `4a01e35`.

## iOS

The workflow's automatic `macos-26` arm64 jobs use Xcode 26.4.1, iOS/Simulator
SDK 26.4 and the pinned legacy iOS 17.5 runtime.

### Final passing run

[Build samples run 50511525586](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50511525586)
on code/test commit `4e43d265e53268b12db989e86f21a76dd8fd109e` concluded
**success for all three jobs**:

- **Android debug build and tests: success** — includes the 20 Python
  emulator-evidence helper unit tests; artifact `android-build-evidence`.
- **iOS arm64 (Device): success** — Kotlin/Native device framework link,
  unsigned device app build, minimum OS 17.5, arm64 Mach-O, weak
  `UIGlassEffect` import and single core factory symbol checks passed.
- **iOS arm64 (Simulator): success** — `Check the complete public ABI baseline`
  and `Verify that ABI drift is rejected` (negative mutation of public
  declarations) passed. On iOS 26.4 Simulator the complete 9-test suite passed
  with zero failures (386.6 s), including `ToolbarFabTests.testToolbarFab`
  (89.782 s) and `testToolbarFabLargeText` (15.246 s). On the booted iOS 17.5
  legacy runtime the selected 3-test suite passed with zero failures (143.4 s),
  including `ToolbarFabTests.testToolbarFab` (69.375 s).

Later commits in this evidence update change KDoc/comments, documentation and
exported screenshots only; they do not change production behavior or tests.

### Native inspector evidence (final passing run)

| Runtime / simulator | Native effect / geometry | Observed state transitions |
| --- | --- | --- |
| iOS 26.4 / iPhone 17 (402 x 874 pt) | `UIGlassEffect` toolbar `402x126 r0 buttons=3`; FAB `UIGlassEffect 56x56 r28` | `light new` → `light same fabEnabled=false` after Disable → `light same fabEnabled=true` after Enable → `dark same` after Switch theme → narrow toolbar `232x126 titleClipped=true` → long title `titleClipped=true title=Team workspace and recent activity across projects` → `mounted=0 toolbarReleased=true fabReleased=true` after Remove → restored `new` with `buttons=3`. |
| iOS 17.5 / iPhone 13 (390 x 844 pt) | `UIBlurEffect` toolbar `390x111 r0 buttons=3`; FAB `UIBlurEffect 56x56 r28` | `light new` → disabled `same fabEnabled=false` → enabled `same fabEnabled=true` → dark `same` → narrow toolbar `232x111 titleClipped=true` → long title accessible/truncated → `mounted=0 toolbarReleased=true fabReleased=true` → restored `new` with `buttons=3`. Real taps after narrowing and restoration increment the persistent probe callbacks; final counts are `nav=3 actions=3 fab=4 ref=0`. |

### iOS inset evidence scope

Runtime coverage is limited to portrait simulators inside the existing SwiftUI
`ComposeSampleView` (`UIViewControllerRepresentable`) host:

- The native inspector reported the real toolbar bounds including the top safe
  area: `402x126` pt on iPhone 17/iOS 26.4 (64 pt content + 62 pt top inset)
  and `390x111` pt on iPhone 13/iOS 17.5 (64 pt content + 47 pt top inset).
  The screenshots show a separate white status-bar region above the glass
  controls. This verifies the tested host/top-inset positioning only; it is not
  evidence that the controls draw edge-to-edge under the status bar or in
  another SwiftUI/UIKit host.
- Both tested portrait runs have zero horizontal safe inset (the native toolbar
  spans the full 402 pt / 390 pt width and controls start at the left margin).
  Nonzero left/right safe-area behavior, landscape, iPad/split view, Dynamic
  Island side insets and custom hosts were not exercised at runtime.
- The FAB probe applies the sample's bottom/horizontal `safeDrawing` padding
  plus 24 dp and appears above the home indicator in the screenshots. Tests did
  not prescribe a numeric bottom inset or verify arbitrary host insets; callers
  own FAB placement and host inset integration.

The production toolbar uses Compose `safeDrawing` top/horizontal insets and
UIKit's reported `safeAreaInsets` for native child placement. That is the
intended API behavior, not a claim of a tested cross-host edge-to-edge matrix.

### Screenshot provenance

All screenshots committed under `ios26.4/` and `ios17.5/` are exported
attachments from the passing run [50511525586](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50511525586)
artifact [`ios-evidence-Simulator` (id 17320965983)](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50511525586/artifacts/17320965983),
for commit `4e43d265e53268b12db989e86f21a76dd8fd109e`. No test was rerun to
refresh the committed images.

- `ios26.4/`: `toolbar-fab-light.png`, `disabled.png`, `dark.png`,
  `narrow.png`, `narrow-long.png`, `removed.png`, `restored.png`,
  `large-text.png`.
  `toolbar-fab-narrow-long.png` is the artifact's exported
  `B5F1A8B8-4CE6-41EF-AF3B-3D51CAC25EE5.png` (suggested name
  `toolbar-fab-narrow-long_0_5D84A6AA-F6FA-4C3B-A462-D9E7B6617E89.png`). It
  visibly reports `Counts: nav=2 actions=3 fab=3 ref=0` after the Filter tap,
  matching the final test expectation, with `UIGlassEffect 232x126`.
  `toolbar-fab-restored.png` reports `Counts: nav=3 actions=3 fab=4 ref=0` and
  shows the fresh `new` native views. All eight iOS 26.4 images were replaced
  from this final-run artifact during the review revision; the earlier
  discovery run's images are no longer committed.
- `ios17.5/`: `toolbar-fab-light.png`, `disabled.png`, `dark.png`,
  `narrow.png`, `narrow-long.png`, `removed.png`, `restored.png`. The legacy
  narrow/long-title screenshot visibly shows the real system blur and blue
  system tint over the stripes, with the title tail-truncated to `Team…` and
  both trailing actions still available.

The Simulator artifact also contains the `xcresult` bundles, runtime logs,
toolchain report, exported attachments and simulator/device app zips. Obtain
the evidence with `gh run download 50511525586`; no physical device was run.

### Test-only verification history

The discovery run on code/evidence commit
`4a01e351833b1219332d21c6de457d5d09a94638` was
[Build samples run 50462833570](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50462833570):
Android, Device and Simulator ABI checks succeeded; on iOS 17.5 the new UI test
stopped only at `XCTAssertTrue(fab.isHittable)` immediately after the Compose
width change while the FAB was visibly painted in the recorded simulator video.
Commit `6ccf78d883689b04af8b313f062014ddf7ea473a` is a test-only adjustment
that replaces the stale `isHittable` check with a real narrow FAB tap and
callback-count assertion. The successful tap persists `fab=3`; follow-up runs
then exposed that the later Filter assertion still expected the old `fab=2`
while the accessibility hierarchy recorded `Counts: nav=2 actions=3 fab=3` and
the rendered screen/native inspector were correct. Commit
`4e43d265e53268b12db989e86f21a76dd8fd109e` changed only that expected count to
`fab=3` (plus documentation wording). The final passing run above verifies it
on both runtimes. The discovery run's artifacts remain available with
`gh run download 50462833570`. The 64 MB iOS 17.5 runtime download itself is
performed by the existing workflow on a fresh runner and is not a new
dependency or version change.
