# RIN-52 Floating RTL automatic fallback evidence

Maintainer-approved 2026-12-22 RTL policy: when Compose `LocalLayoutDirection` is `Rtl`, Android Floating automatically uses the existing non-glass `FloatingMaterialFallback` for all hosts/API levels; LTR Floating glass and the Material layout remain unchanged. This is RTL degradation support, **not native upstream LiquidGlass RTL support**.

- Reviewed baseline: `0e9a44056f571541d9bf6131b21e00f4081bc929`
- Source commit: `e012f6d1fd4f707248c328f5221113b879bee5e2` (`trackedDirty=false`)
- APK: `androidApp-debug.apk`, SHA-256 `40be881f7db23c12784608044e6049a39b8805dc2fbfb2a39d6ed3a43993df74`, 12771806 bytes; installed-APK readback SHA-256 matches
- Target: physical Redmi K30 Pro Zoom Edition, Android 14 / API 34, AndroidAgsl capability, density 2.75 (440 dpi), `user` build, ABI `arm64-v8a`
- One small run of `androidApp/verify-navigation-floating-rtl-fallback.py`; top-level `passed=true`, `failures=[]`, `skipped=[]`. Original evidence is reused and not rerun.

## Why this proves RTL uses the non-glass fallback

- Host capability state is still `platform=AndroidAgsl host=AndroidBackdrop actual=AndroidAgsl` (so LTR would use real glass), but the RTL tree is the fallback shape: each destination has exactly one label `TextView` with `contentDescription` under a selectable root (`enabled`/`selected`/`focusable`), not a GlassOverlay slot View with no text.
- Screenshot backdrop-shift check over the capsule interior: **MAE 0.0** (threshold 2.0) while the same APK in LTR gives **16.486** — RTL capsule is the opaque non-sampling Material fallback; LTR is real AGSL sampling.
- RTL has no lens drag: horizontal drags before and after `Enable all items` leave host state and raw/accepted counters unchanged; no wrong index is committed.
- Mirrored layout: outer capsule and inner slots keep the same floating geometry (20dp/8dp spacing, 62dp height, 6dp content padding, insets), with logical order mirrored by the standard RTL Row.

## RTL fallback observed

Scenario launch: `--ez navigation-probe true --es navigation-layout floating --ez navigation-rtl true --ez navigation-mixed true` (probe-local `CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl)`, OS locale unchanged). See [rtl-fallback/run.json](rtl-fallback/run.json), `inputs.log`, `probe.log`, XML and screenshots.

| Logical destination | Fallback root physical bounds | Initial semantics |
| --- | --- | --- |
| Home (0) | `[774,2207][1008,2378]` rightmost | selected, enabled, focusable |
| Discover (1) | `[540,2207][774,2378]` | disabled: enabled=false/focusable=false (label unique) |
| Reading list (2) | `[306,2207][540,2378]` | enabled, focusable |
| Profile (3) | `[72,2207][306,2378]` leftmost | enabled, focusable |

| Step | Observed host state (raw = accepted unless noted) |
| --- | --- |
| initial `mixed=partial` | selected 0, history none, raw=accepted `[0,0,0,0]`; Discover disabled root |
| tap disabled Discover | state unchanged, raw=accepted `[0,0,0,0]` — zero callback |
| tap enabled Reading list | selected 2, history `[0]`, raw=accepted `[0,0,1,0]` |
| tap Reading list again (reselect) | selected 2, reselect 1, raw=accepted `[0,0,2,0]` |
| tap enabled Profile | selected 3, history `[0,2]`, raw=accepted `[0,0,2,1]` |
| horizontal drag while mixed (rightmost→leftmost) | state unchanged: selected 3, raw=accepted `[0,0,2,1]` |
| tap `Enable all items` | `mixed=restored`; all four roots enabled/focusable; state unchanged |
| after restore tap Home | selected 0, history `[0,2,3]`, raw=accepted `[1,0,2,1]`, reselect 1 |
| tap Home again | selected 0, raw=accepted `[2,0,2,1]`, reselect 2 |
| tap formerly disabled Discover | selected 1, history `[0,2,3,0]`, raw=accepted `[2,1,2,1]` |
| horizontal drag after restore (all enabled) | state unchanged: selected 1, raw=accepted `[2,1,2,1]` — no lens commit |

All four fallback roots kept unique label nodes and correct selected/enabled/focusable semantics after each state; `rtl-after-reading.xml`, `rtl-after-profile.xml`, `rtl-restored.xml`, `rtl-after-home.xml`, `rtl-after-discover.xml` are included. Screenshots: `rtl-initial.png`, `rtl-shift-backdrop.png`, `rtl-after-reading.png`, `rtl-restored.png`, `rtl-after-discover.png`.

## Minimal LTR glass smoke

Plain LTR launch (no RTL/mixed extras) on the same device/APK:

- The UI tree has the single GlassOverlay slot View per destination at logical LTR bounds (Home `[72..306]`, Discover `[306..540]`, Reading list `[540..774]`, Profile `[774..1008]`), not the fallback label/ancestor shape.
- Backdrop shift interior MAE **16.486** (threshold >0.05) — real AGSL sampling.
- One real upstream lens drag Home→Discover 800 ms commits exactly once: selected 1, history `[0]`, raw=accepted `[0,1,0,0]`; after-drag GlassOverlay selected state is Discover.

See [ltr-smoke/run.json](ltr-smoke/run.json), `inputs.log`, `ltr-initial.xml/png`, `ltr-shift-backdrop.png`, `ltr-after-drag.xml/png`. This is only a minimal regression; no full Floating/Material matrix rerun.

## Pass / Fail / Not tested

- **Pass:** RTL automatic FloatingMaterialFallback (non-sampling MAE 0.0, mirrored unique semantics, selected/disabled states, disabled zero raw, enabled click/reselect, two drags no commit, restore + clicks); minimal LTR glass smoke (real GlassOverlay, sampling 16.486, lens drag commit).
- **Fail:** none in this final targeted run (`failures=[]`).
- **Not tested / not claimed:** native upstream LiquidGlass RTL (still unsupported; historical P2 evidence `docs/evidence/rin-52-floating-revision/` unchanged and remains `upstreamRtlSupported=false`); full TalkBack traversal/keyboard focus; full Android/Material matrix rerun; other hosts/APIs for RTL beyond the shared pre-host branch (the branch applies to every host/API); performance/GPU timing; iOS/common navigation. Material layout and LTR glass implementation were not modified; original Material/Floating evidence is reused.

## CI and correction

- The previous deliverable correction stands: reviewed HEAD `d920bcc…` automatic CI was **7/8**, not 8/9 (8 jobs: push Build 3/3, PR Build 2/3, PR External 2/2).
- Baseline `0e9a440…` automatic CI was **8/8** (push Build [51012239612](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51012239612), PR Build [51012250126](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51012250126), PR External [51012249911](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51012249911)).
- The automatic CI for this revision HEAD is recorded in the PR/Linear delivery record; no manual dispatch/rerun was used.

## Reproduce

```sh
python -m unittest discover -s androidApp -p 'test_verify_*.py' -v  # 47 tests
./gradlew :androidApp:assembleDebug :sample:testAndroidHostTest :adaptiveglass-core:testAndroidHostTest
python androidApp/verify-navigation-floating-rtl-fallback.py --serial <one-existing-AGSL-device> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52-floating-rtl-fallback
```

The verifier temporarily raises `screen_off_timeout` if needed and restores it in `finally`; it does not alter locale, rotation, navigation mode or dependencies. Policy/docs: [docs/glass-navigation-floating.md](../../glass-navigation-floating.md).
