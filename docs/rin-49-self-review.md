# RIN-49 self-review — GlassToolbar and GlassFloatingActionButton

**Linear:** RIN-49 · G2.1  
**Branch:** `codex/rin-49-glass-toolbar-fab`  
**Fixed baseline:** `865b3a2d30014b2aee6dde01e417cf736e1bee5f`  
**Code/evidence commit reviewed:** `4a01e351833b1219332d21c6de457d5d09a94638`  
**Status:** independent review received (one P2 contract issue and P3 evidence/documentation notes); minimal contract/evidence revision applied, awaiting re-review. No merge, release, version bump or MyCHU production-glass change is included.

## Scope and parallel boundary

This branch implements only the two minimal semantic controls and their
integration surface:

- `GlassToolbar(title, modifier, navigation, actions, enabled)` with the
  `GlassToolbarAction(icon, contentDescription, onClick)` value.
- `GlassFloatingActionButton(icon, contentDescription, onClick, modifier, enabled)`.
- Additive `GlassIcon.Back` for the toolbar's leading action (also usable by the
  existing experimental buttons).
- Independent `ToolbarFabProbe` sample entry on Android (`--ez toolbar-fab-probe
  true`) and iOS (`--toolbar-fab-probe`), plus targeted runtime gates, helper
  tests, UI tests, CI wiring and documentation.

No container fusion, morphing, shader copy or RIN-50 API was used. There are
no changes to `adaptiveglass-core` public types, the Swift/cinterop material
factory, `GlassBackdrop`/core host, dependency versions, Gradle build files,
minSdk 24, iOS 17.5 minimum, LiquidGlass 1.0.0, or the published version
`0.0.0-rin67.1`. RIN-50's independent worktree/branch was not modified or
depended on. Existing `GlassControlsBackdrop`, `GlassButton`,
`GlassIconButton` and `GlassSurface` behavior/API remain intact; the only
touch to existing button files is extracting the same internal glyph mapping
so the new components reuse it and adding the additive `Back` case. The sample
host/system-bar integration lives in the shared MainActivity,
`AdaptiveGlassApp.swift`/Xcode project and `sample` entry points, as assigned
to RIN-49.

## Upstream investigation (LiquidGlass 1.0.0)

Investigated the published Maven Central artifacts
`dev.shayxo.liquidglass:liquidglass-material3:1.0.0` and its core AAR (already
the pinned dependency) and the tagged source snapshot
`shayann07/liquidglass@v1.0.0` (annotated tag peeled commit
`4a71394804dcc39130c6b8386f7e4f2a06d36094`).

- Upstream `material3` provides `TopAppBar`, `CenterAlignedTopAppBar`, etc.
  `TopAppBar(layout = GlassLayout.Material)` applies
  `GlassMaterialDefaults.toolbar` with rectangle shape to the Material 3 top
  bar; it accepts Compose slots. Its default `GlassLayout.Ios` layout has no
  whole-bar container and arbitrary slots. This wrapper uses only semantic
  `title`/navigation/action data, delegates to upstream `TopAppBar` with
  `GlassLayout.Material`, and does not expose Compose slots on iOS.
- Upstream provides `FloatingActionButton`, `SmallFloatingActionButton`,
  `LargeFloatingActionButton`, `ExtendedFloatingActionButton`. The standard FAB
  takes icon/text slots and has **no `enabled` parameter**; it always calls
  `.interactive()` and `.clickable`. The wrapper reuses upstream
  `FloatingActionButton` for enabled state with the same primary-tinted glass
  treatment proven for `GlassButton` (`regular.tint(primary@0.86f)`,
  `onPrimary`). For disabled state it uses upstream clickable
  `Surface(enabled = false, glass = GlassMaterialDefaults.regular)` inside the
  same 56 dp circular bounds; this is upstream's supported enabled-aware
  material path and keeps disabled semantics without copying a shader.
- Upstream `Glass.Toolbar` / `GlassMaterialDefaults.toolbar` supplies Android's
  toolbar material; `Glass.Fallback`/`drawGlassFallback` supplies the API
  24-32 non-sampling gradient. No shader, optical parameter or fallback was
  reimplemented.
- iOS reuse is the existing core `createUIKitGlassEffectView()` factory:
  `UIGlassEffect` on iOS 26+, `UIBlurEffect(.systemMaterial)` on 17.5 through
  pre-26. The new iOS code adds only native `UILabel`/`UIButton` children and
  layout inside the effect view; no Swift factory or cinterop contract was
  changed.

## Public contract (implemented and documented)

The full contract is in [GlassToolbar and GlassFloatingActionButton](../glass-toolbar-fab.md).
Summary:

| Area | Toolbar | Floating action button |
| --- | --- | --- |
| Public API | `GlassToolbar(title, modifier = Modifier, navigation = null, actions = emptyList(), enabled = true)`; `GlassToolbarAction(icon, contentDescription, onClick)` | `GlassFloatingActionButton(icon, contentDescription, onClick, modifier = Modifier, enabled = true)` |
| Layout | Fills available width by default; 64 dp content height + top/horizontal insets; single-line ellipsized title; 48 dp action targets. Caller must fit optional navigation, every trailing action, platform spacing and desired title width; no automatic overflow; undersized widths or oversized action lists are outside the contract. Android upstream `TopAppBar`; iOS native label + 48 x 48 pt buttons. | At least 56 x 56 dp/pt circle; Android upstream FAB/CircleShape; iOS native effect view radius = min side / 2 and native button. |
| Insets | Android upstream top bar window insets (draws behind top inset, content below); iOS Compose reserves safe-drawing top/horizontal inset and native overlay content sits below derived top inset. Caller still controls system-bar icon appearance. | Caller positions via `Modifier` and safe-drawing/window-inset modifiers; sample places it above the bottom navigation inset with 24 dp padding. |
| Touch / callbacks | Navigation and action buttons each deliver at most one callback per activation. Callback closures refresh across recomposition; iOS removes targets on release. Disabled buttons do not dispatch and have disabled native/Compose semantics. | FAB delivers one callback per activation, reuse of upstream semantics/ripple on Android and native UIButton target on iOS. Disabled clears callback, disables button/user interaction and exposes disabled semantics. |
| Enabled | Toolbar-wide `enabled` dims title and disables all actions; static title remains text, actions report disabled. | `enabled` switches Android between primary-tinted FAB and untinted muted regular Surface; iOS disables UIButton and effect-view interaction. |
| Modifier | External sizing/padding/placement supported; arbitrary slots, drawing/pointer/input modifiers, custom shapes/colors, fusion not supported. | External sizing/padding/placement supported; no content slot/custom styling/pointer modifiers/fusion. |
| Accessibility/localization | Visible `title` names header (Android heading semantics; iOS native label). Caller supplies localized title and action content descriptions; icons decorative. Icon semantics map per platform. | Caller-supplied localized `contentDescription` is accessible name; icon decorative. |
| Platform differences | Android Material colors/typography + upstream whole-bar `Glass.toolbar` material. iOS UIKit system material, native font/appearance and LTR manual layout; no Material tint/metric parity claimed. | Android primary-tinted prominent glass; iOS untinted system glass with system button tint and native SF Symbols. |

## API/ABI increment (actual generated dumps)

Generated from source against the fixed baseline dumps, not hand-written:

- Android JVM API: `adaptiveglass-material3/api/android/adaptiveglass-material3.api`
  — **17 lines added, 0 removed**: new `GlassFloatingActionButtonKt`,
  `GlassToolbarKt`, `GlassToolbarAction` class (constructor/properties),
  `GlassIcon.Back` enum field.
- Apple arm64 KLIB ABI: `adaptiveglass-material3/api/adaptiveglass-material3.klib.api`
  — **17 lines added, 0 removed**: new `GlassToolbarAction` class declaration,
  `GlassFloatingActionButton` and `GlassToolbar` functions, `GlassIcon.Back`
  enum entry and Compose-generated stable-property accessors for the public
  action class.
- `adaptiveglass-core` API/KLIB files are unchanged. The KLIB dump was produced
  by the macOS CI `updateKotlinAbi` failure-collection step on the complete
  Apple target set; Windows' local `updateKotlinAbi` only produced the Android
  dump and an empty KLIB file, so the empty local file was discarded and never
  committed. The CI `checkKotlinAbi` gate then passed with the committed dumps.
- **Source compatibility:** `GlassIcon.Back` is an additive enum entry and the
  generated API/KLIB dumps have no removals or changed declarations. Existing
  compiled consumers remain binary-compatible through the additive ABI, but
  source containing an exhaustive `when` over `GlassIcon` without an `else` is
  not source-compatible: after upgrading, that `when` is no longer exhaustive
  and fails to compile until a `Back` branch or `else` branch is added. The API remains
  experimental. This source-level impact is distinct from the additive ABI
  dump and is documented in the public API and component docs.
- ABI and build verification history:
  - Discovery run on code/evidence commit `4a01e35`:
    [Build samples run 50462833570](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50462833570)
    — Android success, Device success, Simulator ABI baseline and negative drift
    gate success. Its Simulator test step exposed test-only failures on the
    legacy runtime (see iOS below), fixed without production changes.
  - Passing code/test run on commit `4e43d265e53268b12db989e86f21a76dd8fd109e`:
    [Build samples run 50511525586](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50511525586)
    — **all three jobs succeeded**: Android debug build and tests (including the
    20 Python helper tests), iOS arm64 Device, and iOS arm64 Simulator (both ABI
    gates, the full 9-test iOS 26.4 suite and 3 legacy 17.5 tests). Later commits
    in this report only add documentation evidence and do not change code/tests.
- Public ABI negative test (`unacceptedGlassAbiDeclaration` / `unacceptedSurfaceAbiDeclaration`)
  passed in the Simulator ABI job (`Verify that ABI drift is rejected` succeeded).

## Verification evidence

Evidence files and per-API hashes are in
[`docs/verification/rin-49`](verification/rin-49/README.md). Raw Android
evidence remains in the local worktree `evidence/rin49-*` (outside git); the
committed copies include `run.json`, logs, selected screenshots and UI dumps.
Large raw traces are not committed; their SHA-256 and scan hits are recorded.

### Android targeted runtime gates (local dedicated emulators)

APK tested: `androidApp/build/outputs/apk/debug/androidApp-debug.apk`,
SHA-256 `3f8e4430bc3c9d9f4ab586352381f4faeb0ccca405c7b2e9a141bee4f304db64`.
All three runs passed with no failures:

- **API 35 / `AndroidAgsl`** (`rin49-api35`, x86_64, `swiftshader_indirect`):
  cold painted toolbar 13.534 s after launch wait (software-rendered first
  AGSL frame; host-polled, not a GPU/VSYNC metric); toolbar `0,0,1080,296`;
  top inset 128 px; actions 126 x 126 px; FAB 147 x 147 px; screenshot mean
  absolute pixel difference vs uncovered backdrop 66.62 (toolbar) / 54.184
  (FAB). Cold ART trace has `SLOW` magic and hits `createGlassRenderEffect=1`,
  `RuntimeShader=1` (raw trace 83,977,403 bytes, sha256 `a5e40701…1dc71883`).
  These symbol hits are supporting evidence that the upstream AGSL code was
  present, not a reconstructed full call trajectory by themselves; the actual
  screenshot sampling differences above provide the separate runtime visual
  evidence. The raw trace was not replayed during review.
- **API 32 / `AndroidVisualFallback`** (`rin49-api32`, x86_64): cold painted
  toolbar 4.514 s; toolbar `0,0,1080,231`, top inset 63 px; screenshot
  differences 88.841 / 56.52; no AGSL trace gate (pre-33 path).
- **API 24 / `AndroidVisualFallback`** (`rin49-api24`, x86_64 under E: AVD home
  due C: free space): cold painted 1.619 s; toolbar `0,0,1080,231`, top inset
  63 px; differences 89.363 / 56.259; no AGSL trace gate.
- Every API: enabled action/FAB content-desc nodes (`Back to projects`,
  `Filter projects`, `Create project`, `Create item`) are native Buttons;
  enabled callbacks increment exactly once; `Disable controls` yields
  `enabled="false"` and coordinate taps do not increment; re-enable resumes;
  dark theme changes the material palette; narrow width shrinks toolbar/title
  bounds with actions still inside and long title tail-truncated; large font
  1.5x keeps 48/56 targets and accessible text; Remove controls clears the
  accessibility tree and screenshot; Restore rebuilds; Recreate resets counts
  and renders again. Visual inspection of committed screenshots confirms
  spatial blurred/tinted stripes on API 35 vs opaque gradient on API 24/32.
- Host tests: `:androidApp:assembleDebug :androidApp:checkDebugAarMetadata
  :sample:testAndroidHostTest :adaptiveglass-core:testAndroidHostTest` passed
  locally; CI Android job passed with new emulator-helper unit tests
  (`python3 -m unittest discover -s androidApp -p 'test_verify_*.py' -v`, 20
  tests). `ToolbarFabProbeStateTest` covers disabled gating and single
  increments/toggle preservation.
- Local API 33 AVD was not available (system-image directory only had an
  installer); API 35 supplies verified AGSL evidence and API 24/32 cover both
  sides of the documented fallback range. No physical Android device or
  TalkBack traversal audit is claimed.

### iOS Simulator and device (macOS CI)

CI runs on `macos-26` arm64 with Xcode 26.4.1 and the existing iOS 17.5 legacy
runtime. Full run/evidence notes are in
[`docs/verification/rin-49/README.md`](verification/rin-49/README.md).

- On the discovery commit `4a01e35`, the Android job, arm64 Device job
  (framework link, unsigned device app, min OS 17.5, weak `UIGlassEffect`
  import, single factory symbol) and both ABI jobs (`checkKotlinAbi` plus the
  negative mutation test rejecting unrecorded declarations) passed. The
  passing run [50511525586](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50511525586)
  repeated all three jobs green on code/test commit `4e43d265e53268b12db989e86f21a76dd8fd109e`.
- On iOS 26.4 Simulator, the complete 9-test suite passed in the final run
  (386.6 s total), including `ToolbarFabTests.testToolbarFab` (89.782 s) and
  `testToolbarFabLargeText` (15.246 s); the earlier per-method times were
  84.5 s and 18.2 s. Native inspector logs prove the real effect class and
  geometry: `UIGlassEffect` toolbar `402x126 r0 buttons=3`, FAB `56x56 r28`;
  light new → disabled `same fabEnabled=false` → enabled same → dark `same`
  (title/metrics follow UIKit appearance after the probe host applies the
  selected style to controller/view/window) → narrow
  `232x126 titleClipped=true` → long title accessible/truncated →
  `mounted=0 toolbarReleased=true fabReleased=true` on removal → restored
  fresh views (`new`) and working callbacks. Committed screenshots are under
  `docs/verification/rin-49/ios26.4/`.
- On the iOS 17.5 legacy runtime, the actual effect was verified as
  `UIBlurEffect` toolbar `390x111 r0 buttons=3` and FAB `56x56 r28`, with
  light/disabled/dark native view states retained (`same`) and real blur
  screenshots under `docs/verification/rin-49/ios17.5/`. In the passing final
  run, `ToolbarFabTests.testToolbarFab` passed in 69.375 s (3 legacy tests,
  143.4 s total, zero failures). Its native log records the full transition:
  light `new` → disabled `same fabEnabled=false` → enabled `same` with
  `fabEnabled=true` → dark `same` → narrow `232x111 titleClipped=true` → long
  title accessible/truncated → `mounted=0 toolbarReleased=true fabReleased=true`
  → restored `new buttons=3`, with enabled callback counts ending at
  `nav=3 actions=3 fab=4 ref=0`, including real taps after narrowing and
  restoration. All seven toolbar/FAB legacy screenshots (light, disabled,
  dark, narrow, narrow-long, removed, restored) are committed there.
- **iOS inset evidence scope:** runtime checks cover only portrait simulators
  in the existing SwiftUI `ComposeSampleView` host (iPhone 17 / iOS 26.4 and
  iPhone 13 / iOS 17.5). The native inspector reported outer toolbar bounds of
  `402x126` and `390x111` pt, i.e. 64 pt content plus 62 pt or 47 pt top safe
  inset. Screenshots show the status-bar region as a separate white host/system
  area above the glass controls. This verifies top-inset positioning in that
  host only; it is not evidence of cross-host edge-to-edge drawing. Horizontal
  safe insets were zero in both portrait runs, so nonzero left/right insets,
  landscape, iPad/split view, Dynamic Island side insets and custom hosts were
  not runtime-verified. The FAB sample applies bottom/horizontal `safeDrawing`
  padding plus 24 dp and renders above the home indicator, but no numeric
  bottom-inset assertion or arbitrary-host test is claimed. These are intended
  Compose/UIKit inset behaviors, not a tested cross-host matrix.
- **Screenshot provenance:** after independent review, all eight committed
  `ios26.4/` images and all seven `ios17.5/` images were confirmed to be the
  exported attachments from the same passing run
  [50511525586](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50511525586)
  artifact `ios-evidence-Simulator` (id `17320965983`) for commit `4e43d26`.
  Specifically `ios26.4/toolbar-fab-narrow-long.png` is the final-run export
  `B5F1A8B8-4CE6-41EF-AF3B-3D51CAC25EE5.png` and visibly reports
  `Counts: nav=2 actions=3 fab=3 ref=0`; `ios26.4/toolbar-fab-restored.png`
  reports `nav=3 actions=3 fab=4 ref=0`. The earlier discovery-run images were
  replaced from this existing artifact; no test was rerun for the evidence
  revision.
- **Test-only follow-ups, no product defect found:** the first legacy run
  stopped at `XCTAssertTrue(fab.isHittable)` after the Compose narrow-width
  change even though the FAB was visibly painted (checked in the recorded
  simulator video) and worked before/after on iOS 26.4. Commit `6ccf78d`
  removed that XCUITest `isHittable` race and replaced it with a real FAB tap
  plus a callback-count assertion. That added tap persists `fab=3`; two runs
  then failed because the later Filter assertion still expected the old
  `fab=2` while the accessibility hierarchy showed the correct product state
  `nav=2 actions=3 fab=3` and the native inspector output was correct. Commit
  `4e43d26` corrected only that expected count to `fab=3`. Run `50511525586`
  then passed every job and test, including the narrow-FAB and Filter
  callbacks in both iOS 26.4 and legacy 17.5 suites.
- Physical iOS devices were not run (explicitly outside this stage's CI
  requirement). Device compilation/link and the weak-link check are covered;
  no physical-device material or performance claim is made.

## Known platform limits and residual risks

1. **iOS manual native layout** is left-to-right for toolbar child order;
   automatic RTL mirroring is not implemented or verified. Title uses native
   tail truncation; localized strings are caller-provided. This is documented
   in the component contract and should be handled/reviewed before a stable
   release.
2. **iOS appearance is UIKit appearance**, not MaterialTheme. The probe host
   explicitly applies the selected light/dark style to the controller/view/
   window. A consumer that changes only Compose colors without updating UIKit
   appearance will keep system material/appearance at the host's UIKit style.
   This matches the existing iOS glass controls contract and is a real platform
   difference, not an automatic night-mode switch.
3. **iOS FAB styling differs**: it uses untinted native system glass with SF
   Symbol and native button tint, while Android uses primary-tinted prominent
   glass; native title metrics/Dynamic Type differ from Material titleLarge.
   No pixel-equivalence across platforms is claimed.
4. **Disabled FAB on Android** uses upstream clickable `Surface` because
   upstream FAB lacks `enabled`; shape/56 dp target and disabled semantics are
   verified, but disabled tint uses untinted regular glass/muted `onSurface`
   rather than a faded prominent color. On iOS the shared Swift factory still
   creates `UIGlassEffect(isInteractive: true)`; the wrapper disables
   `userInteractionEnabled`, button enabled state and clears the callback, but
   no new non-interactive factory was added (core factory unchanged by scope).
5. **First-frame AGSL latency** is material on the software-rendered API 35 AVD
   (13.5 s cold host-poll wait) and is consistent with the known G1.5 upstream
   first-frame rendering/compilation behavior. It is not an enum guarantee;
   the verification gate waits for painted pixels before screenshotting.
   API 24/32 fallback painted much sooner. No full historical G1.5 matrix or
   performance benchmark was repeated.
6. **No physical device or full assistive-technology traversal**: tests verify
   native/Compose semantics, labels, enabled state and target bounds via
   UIAutomator/XCUITest and screenshots, not full TalkBack/VoiceOver gestures,
   contrast certification, sustained performance or animation stress
   (RIN-51 remains Backlog/deferred).
7. **Host contract**: Android requires the existing `GlassControlsBackdrop`/
   `GlassBackdrop` (`LiquidGlassTheme`) scope with visible Compose backdrop;
   without it upstream logs a warning and draws its stand-in. iOS requires the
   Compose host/window and visible backdrop under the native overlay. The
   portable components intentionally do not expose arbitrary slots, custom
   styling, shapes, fusion or navigation-stack management.
8. **Gradle ABI generation platform nuance** is handled as described above:
   KLIB dump is from the macOS CI compiler; Android dump generated locally and
   also matched the macOS CI generated Android dump. No hand editing of API
   baselines was used.
9. **Toolbar action budget is a caller precondition:** neither platform gets an
   overflow menu, auto-collapse, scrolling or wrapping from this component.
   The optional navigation action and every trailing action remain 48 dp/pt
   targets. Callers must fit them plus platform spacing and desired title
   width; otherwise they pass fewer actions or manage overflow/menu outside
   `GlassToolbar`. Only one navigation + two trailing actions at the tested
   widths are runtime-verified; undersized widths or longer lists are outside
   the contract and can overlap or clip native targets. The public KDoc and
   component docs now state the iOS width formula and the Android upstream
   budgeting responsibility explicitly.

## Self-review checklist

- [x] Read the updated Linear RIN-49 scope and G2 parallel constraints.
- [x] Independent worktree from fixed baseline; branch name exact; no RIN-50
      dependency or merge, no RIN-30/MyCHU edits, no release/version bump.
- [x] Upstream 1.0.0 source/artifact review before implementation; no shader
      duplication; existing core/host/bridge reused.
- [x] Minimal documented API; explicit platform differences and unsupported
      parameters; navigation caller-owned; no arbitrary Compose slot in UIKit.
- [x] Layout/insets/touch/callback/enabled/Modifier/accessibility contract
      documented and checked by targeted runtime tests.
- [x] Android API 35 AGSL + API 24/32 fallback evidence and actual effects.
- [x] iOS 26 native glass vs 17.5 legacy material evidence (details above).
- [x] Actual Android + arm64 KLIB ABI deltas generated from baseline; additive
      only; no core API changes; ABI negative gate remains in CI.
- [x] Source, reproducible commands, raw JSON/UI dumps/screenshots, limits and
      this self-review prepared; Draft PR created; Linear moved to In Review.
- [x] Independent review received; P2 action-budget contract and P3 evidence
      provenance/compatibility/inset-scope documentation revised minimally.
- [ ] Re-review and any authorized merge — deliberately not performed.

## Delivery state

Draft PR: created from this branch for independent review (linked in Linear RIN-49).  
Linear RIN-49: updated to **In Review** for independent review. RIN-50 remains
parallel/untouched; RIN-51/G3 not started; MyCHU/RIN-30 untouched.

Independent-review follow-up (2026-12-20): the only changes are public KDoc
and documentation clarifications for the action-fit precondition, `GlassIcon.Back`
source compatibility and iOS inset evidence scope, plus replacement of the
committed simulator PNGs from the already-existing final passing artifact
`17320965983` of run `50511525586`. Production behavior, tests, API/ABI dumps,
workflows, dependencies and version are unchanged. No full simulator matrix
was rerun and no CI run was manually dispatched. PR #12 remains Draft and
RIN-49 remains In Review awaiting re-review; no merge or release was performed.
