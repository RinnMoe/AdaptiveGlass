# RIN-52 Floating navigation evidence index

Incremental evidence for the Floating layout at `f42064046a7a9c64924d2945e6b4a045feea2002` on top of the reviewed Material baseline `f730e030b4fa1cd5a0d00ab52cdb6daba9a8d020`. The original `docs/evidence/rin-52/` Material artifacts are unchanged.

- APK: `androidApp-debug.apk`, SHA-256 `12ad7bb721dcf7ad7b952b060451c4bb91224f41df7a62e2c30b2941110679ca`, 12768870 bytes
- All four `run.json` files record the same runtime source commit and `trackedDirty=false`; installed APK SHA-256 readback equals the local APK.
- Public evidence has serials, installed paths and host paths redacted or omitted.

## Target matrix

| Evidence directory | Device / API | Mode | Result |
| --- | --- | --- | --- |
| [android-api34-physical](android-api34-physical/run.json) | Physical Redmi K30 Pro Zoom Edition, Android 14 / API 34, arm64 SM8250, `user`, 1080x2400 @ 440 dpi | Floating, AndroidAgsl, gesture (nav bottom 0) | **PASS** |
| [android-api35-emulator](android-api35-emulator/run.json) | sdk_gphone64_x86_64, Android 15 / API 35, x86_64 SwiftShader, 420 dpi | Floating, AndroidAgsl; gesture + three-button; narrow | **PASS** |
| [android-api24-emulator](android-api24-emulator/run.json) | Android SDK built for x86_64, Android 7.0 / API 24, x86_64 SwiftShader, 420 dpi | Floating, AndroidVisualFallback; default three-button; settings rotation; narrow | **PASS** |
| [android-api34-material-regression](android-api34-material-regression/run.json) | Physical Redmi K30 Pro Zoom, Android 14 / API 34 | Original 4-parameter Material entry point, old verifier targeted regression | **PASS** |

## Floating key observations

| Target | Interior shift MAE | Corner shift MAE | Capsule px (initial) | Outer Row px | Padding top/bottom | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `android-api34-physical` | 16.486 | 17.8385 | `[55, 2207, 1025, 2378]` | `[0, 2185, 1080, 2400]` | 87/215 | landscape capsule [55, 887, 2345, 1058] |
| `android-api35-emulator` | 17.248 | 49.021 | `[52, 2153, 1028, 2316]` | `[0, 2132, 1080, 2400]` | 128/268 | three-button mode=0, navBottom 63->126px; landscape capsule [180, 833, 2348, 996]; narrow capsule [52, 1353, 668, 1516] |
| `android-api24-emulator` | 0.624 | 45.3335 | `[52, 2090, 1028, 2253]` | `[0, 2069, 1080, 2400]` | 63/331 | default three-button navBottom=126; landscape capsule [52, 896, 2222, 1059] |

Interior MAE is computed over the capsule interior (excluding the semicircular ends); corner MAE over four 8x8 px patches at the bounding-box corners. AGSL targets change strongly in the interior; the API24 fallback is nearly static inside (<2.0 threshold) while its corner patches change like the backdrop, consistent with a rounded capsule. These are screenshot pixel checks, not GPU/performance measurements.

## What each Floating run passed

- initial capsule/outer row/inset/padding geometry and equal-width item slots; all items >=48dp; 48dp not overlapping;
- four accessible names, selected semantics, role/selected/enabled/focusable and OnClick/disabled semantics through the same-bounds GlassOverlay adapter (glass path) or selectable fallback;
- tap switch, exactly one raw=accepted callback; content scroll behind the bar; reselect increments exactly once and host scrolls back to 0;
- drag commit increments raw=accepted exactly once; upstream lens preview screenshot captured while DOWN/MOVE held (`drag-lens-preview.png`); CANCEL returns without callback;
- system Back restores the host stack; disabled state exposes `enabled=false`, `focusable=false`, no OnClick, all four taps and a drag leave raw and accepted counters unchanged; re-enable restores one tap;
- dark theme, activity recreation (state identical, `host created restored=true`, one callback), 150% font, landscape, rotation;
- host=None and host=UIKitOverlay render a non-glass Floating capsule with same capsule geometry; host=None also verifies disabled semantics and raw counters;
- host=AndroidBackdrop with no backdrop logs the upstream no-LiquidGlassTheme warning, keeps the Floating bottom layout, and accepts a tap; the GlassOverlay semantics adapter is gated off in that misuse path;
- API35 three-button overlay reached navigation_mode=0 with navBottom 63->126 px; API24 default three-button has navBottom 126 px;
- emulator narrow 720x1600: capsule 616x163 px, item slots 146 px wide (>=48dp), one tap works.

## Material targeted regression

The original `verify-navigation-probe.py` passed on physical API34 using the new APK and commits: initial/insets, navigation, scroll/reselect, disabled raw callbacks, recreation, large font, landscape, host mismatches, missing backdrop; failures=`[]`. This is a focused regression of the affected Material path (the old four-parameter entry point is still what the probe calls for Material); earlier four-target Material evidence at `docs/evidence/rin-52/` is reused and not rerun.

## Failures, skipped checks, not tested

**Failures:** none in the four final run.json files. Earlier local debug runs found verifier-only issues (slot-root matching, 350ms emulator swipe too short, narrow tuple comparison, helper name shadowing); fixed before these final runs. None is presented as a pass.

**Skipped by target:** physical target skipped the emulator-only narrow `wm size` override and three-button overlay switch; API24 skipped the three-button overlay switch (no `cmd overlay`; its default is three-button and its navBottom 126 is recorded). All Floating targets ran drag commit and drag CANCEL (API24 input motionevent supported).

**Not tested / not claimed:** real TalkBack traversal, selected-node assistive activation, keyboard focus order; RTL; custom windowInsets; IME/multi-window/split-screen, foldables/tablets, other cutout shapes; dynamic item counts other than four, >4/overflow, zero/multiple selected; fling velocity thresholds or long lens hold; performance/GPU/memory/soak; physical API33+ devices other than the Redmi; API36/37 runtime; API32 Floating; iOS/common navigation. The selected accessible node still shows `clickable=false` in UI Automator (non-selected enabled nodes show `clickable=true`), the same Compose/M3 quirk as Material; real touch reselect still delivers one callback. The missing-backdrop misuse path lacks the extra GlassOverlay semantics adapter. No full accessibility compliance or performance claim is made.

## Provenance and redaction

- `environment.json` per target: model, manufacturer, release/API, fingerprint, build type, ABI/hardware, WM size/density, initial settings and `is_emulator`;
- `run.json`: checks, failures, screenshot/XML hashes, source commit/trackedDirty, geometry, states;
- per-target `inputs.log`, raw `probe-*.log`, UI Automator XML and screenshots (including `initial`, `shift-backdrop`, `disabled`, `dark`, `font-large`, `landscape`, `three-button`, `narrow`, `host-none`, `host-uikit`, `no-backdrop`, `drag-lens-preview`);
- `provenance.json` is the machine-readable summary.

## Reproduction

```sh
python -m unittest discover -s androidApp -p 'test_verify_*.py' -v
./gradlew :androidApp:assembleDebug :sample:testAndroidHostTest :adaptiveglass-core:testAndroidHostTest
python androidApp/verify-navigation-floating.py --serial <dedicated-device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52-floating/<target>
# optional Material targeted regression:
python androidApp/verify-navigation-probe.py --serial <device> --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52-floating/android-api34-material-regression
```

The Floating verifier changes font scale/rotation, emulator `wm size` and the navigation overlay and restores them in finally; use only a dedicated device. Contract, upstream findings and limitations: [docs/glass-navigation-floating.md](../../glass-navigation-floating.md).
