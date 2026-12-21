# RIN-52 Android navigation evidence index

All four Android runs used one debug APK built from the committed RIN-52 source.

- Fixed baseline: `9efe4721c4f9b4bea2c10665019f96a92b262bd9`
- Runtime source commit (all run.json files): `0b2f2018fcc8c5fc2b2eed402fbaed909cc6bc30` (`trackedDirty=false`)
- APK: `androidApp-debug.apk`, SHA-256 `0a748b85705ca7daea97651e36d334f5d0db64c682bd2b236f36dffb3f8478c0`, 12553586 bytes
- Installed APK readback SHA-256 equalled the local SHA-256 on every target (`adb-pull`, plus `adb-pull-root` on API 24).
- Public evidence has serials, installed APK paths and host paths redacted/omitted. Device identities and builds are listed below.

## Target matrix

| Evidence directory | Device / OS | Runtime | Result |
| --- | --- | --- | --- |
| [android-api34-physical](android-api34-physical/run.json) | Redmi K30 Pro Zoom Edition (Xiaomi), Android 14 / API 34, arm64-v8a SM8250, `user` build, 1080×2400 @ 440 dpi | **Physical device**, `AndroidAgsl` | **PASS** |
| [android-api35-emulator](android-api35-emulator/run.json) | sdk_gphone64_x86_64 (Google), Android 15 / API 35, x86_64, `userdebug`, 1080×2400 @ 420 dpi, SwiftShader | Emulator, `AndroidAgsl`; gestural + three-button | **PASS** |
| [android-api32-emulator](android-api32-emulator/run.json) | sdk_gphone64_x86_64 (Google), Android 12 / API 32, x86_64, `userdebug`, 1080×2400 @ 420 dpi, SwiftShader | Emulator, `AndroidVisualFallback` | **PASS** |
| [android-api24-emulator](android-api24-emulator/run.json) | Android SDK built for x86_64, Android 7.0 / API 24, x86_64, `userdebug`, 1080×2400 @ 420 dpi, SwiftShader | Emulator, `AndroidVisualFallback` | **PASS** |

`emulator_flag=1` and `sdk_gphone64`/`Android SDK built for x86_64` are the emulator evidence; only the Redmi entry is a physical device. The API 24 emulator is an old `userdebug` image, not a production device build.

## Per-target observations

| Target | Backdrop-shift bar MAE | Glass vs plain M3 bar MAE | Host-paint poll ms* | Initial nav bottom inset | Notes |
| --- | --- | --- | --- | --- | --- |
| `android-api34-physical` | 12.177 | 35.953 | 1864.8 | 0 px | narrow override skipped (physical display untouched) |
| `android-api35-emulator` | 54.083 | 80.133 | 1270.4 | 63 px | three-button phase: 0 mode, 126px bottom inset; narrow 720×1600 phase |
| `android-api32-emulator` | 0.627 | 64.901 | 1475.1 | 42 px | three-button phase: 0 mode, 42px bottom inset; three-button overlay set navigation_mode=0 but measured bottom inset stayed 42px, so this target is cited only for gesture/fallback; narrow 720×1600 phase |
| `android-api24-emulator` | 0.317 | 46.439 | 1118.5 | 126 px | narrow 720×1600 phase |

\* The host-paint poll is only a coarse `screencap` poll after geometry logs; it is not VSYNC/GPU timing or a performance acceptance number. AGSL sampling is validated by the large bar-pixel change when the backdrop shifts (12.177/54.083); the API 24–32 fallback changes by only 0.317/0.627, consistent with upstream `fallbackSurface` ~94.9% alpha and no sampling (threshold <2.0).

## What passed on all four targets

- initial state (host-owned selected=0, empty history, raw/accepted 0), all four accessible names, selected semantics after switching, 48 dp item targets and non-overlap;
- bar reaches the window bottom; Scaffold top/bottom padding equals the measured status/bar heights (no duplicate inset padding); items clear bottom and applicable horizontal sys/nav insets; API 35 landscape `safeLeft=128` and API 24 landscape `navRight=126`;
- enabled destination callbacks (one raw + one accepted each), host-owned back stack 0→1→3→1→0, system Back; window focus remains on the probe MainActivity;
- scroll behind the bar, reselect of the selected item increments raw+accepted+reselect exactly once and host scroll returns 0;
- disabled taps on all four leave raw and accepted counts unchanged; re-enable recovers one callback; state/unit test uses unconditional raw counting before the enabled gate;
- dark theme; Activity recreation restores identical host state and a subsequent tap increments raw/accepted exactly once; host back after recreation pops the saved stack;
- 150% font scale keeps all four destinations, full accessible names, 48 dp targets and one callback;
- host=None and host=UIKitOverlay (Android mismatches) render stock Material 3 fallback with same four destinations and one callback; `actual=Unavailable`;
- host=AndroidBackdrop without GlassControlsBackdrop emits the upstream no-LiquidGlassTheme warning and still accepts one tap;
- API 35 additionally passed three-button overlay: `navigation_mode=0`, bottom inset 63→126 px, bar/items above the inset;
- emulator-only narrow 720×1600: four items 165 px (~63 dp) wide at 80 dp high, still ≥48 dp and one callback (API 35 + API 32; API 24 also has narrow because all emulators enter that phase).

## Failures, skipped checks and not-tested scope

**Failures:** none in the four committed run.json files (`failures=[]`, `passed=true`). Earlier local debug runs had fixable verifier-only issues (scroll-offscreen UI XML anchor, API 24 rotation/logcat exit code, fallback bleed threshold); no failed result is presented as a pass.

**Skipped by target:** physical target skipped the emulator-only narrow `wm size` override; its display was left unchanged. API 24 skipped the three-button overlay switch because it has no `cmd overlay` and its default is already three-button (nav bottom 126 px). API 32 three-button mode change did not alter its measured 42 px inset and is not used as three-button evidence.

**Not tested / not claimed:** real TalkBack traversal, selected-item accessibility action/double-tap, keyboard focus order; RTL; custom `windowInsets`; IME/multi-window/split-screen, foldables/tablets, other cutout shapes; dynamic item counts other than four, >4 items or overflow; physical API 33+ devices other than the recorded Redmi, API 36/37 runtime, iOS/common API; GPU timing, long-duration soak or any performance acceptance. The selected item root appeared `clickable=false` in UI Automator XML in the Compose/M3 runtime (non-selected roots had `clickable=true`); actual touch reselect still delivered one callback. That is recorded as an accessibility verification limit, not a claim of full accessibility compliance.

## Provenance, redaction and ABI

- `environment.json` per target records model/manufacturer, Android release/API, fingerprint, build type, ABI/hardware, WM size/density, initial font/navigation/rotation settings, and `is_emulator`. `run.json` records checks, failures, screenshot hashes and the source commit/tracked-dirty observation. `provenance.json` is the machine-readable summary.
- Only the four run.json/README/provenance files are claims; raw screenshots, XML dumps, inputs.log and per-phase probe logs are next to them. `probe-main.log` is the main phase; `probe-font.log`, `probe-landscape.log`, `probe-three-button.log`, `probe-host-mismatch.log`, `probe-missing-backdrop.log`, `probe-final.log` cover the later phases.
- ABI: `adaptiveglass-material3/api/android/adaptiveglass-material3.api` gains 16 lines (new `GlassNavigationBar` and `GlassNavigationItem` public Android symbols), no removals; the Apple KLIB dump is unchanged because no common/iOS declaration changed. No version, dependency or toolchain bump.
- Parallel work: RIN-53 iOS files/Xcode/iOS tests were not touched; RIN-54, MyCHU, RIN-30, RIN-95 and RIN-96 were not started. Shared increments are documented in [glass-navigation-android.md](../../glass-navigation-android.md).

## Reproduction

```sh
python -m unittest discover -s androidApp -p 'test_verify_*.py' -v
./gradlew :androidApp:assembleDebug :sample:testAndroidHostTest :adaptiveglass-core:testAndroidHostTest
python androidApp/verify-navigation-probe.py --serial <dedicated-device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52/<target>
```

The verifier changes font scale/rotation (settings-backed on API 24; `wm user-rotation` on later APIs), emulator `wm size` and the navigation overlay; its `finally` restores them. Use only a dedicated device. Full contract, upstream source investigation and caveats: [docs/glass-navigation-android.md](../../glass-navigation-android.md).
