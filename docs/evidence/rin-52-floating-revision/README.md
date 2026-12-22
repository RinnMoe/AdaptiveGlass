# RIN-52 Floating P2 revision evidence

Small targeted evidence for the two P2 items from the independent review of `d920bcc8aa0ad13c801e0a2344f494472149b09f`. Only the existing physical API34 AGSL device was used; no original evidence was changed and no full Floating/Material matrix was rerun.

- Source commit: `b55501566a8c586bb2a880af74ef0335219a6bde` (`trackedDirty=false`)
- APK: `androidApp-debug.apk`, SHA-256 `cf99f88ebe0557795125baaae76edd7e9ff97cd05cc46dcb044f4eab08a76754`, 12771806 bytes; installed-APK readback SHA-256 matches
- Density: 2.75 (440 dpi); device: Xiaomi Redmi K30 Pro Zoom Edition, Android 14 / API 34, `user` build, ABI `arm64-v8a`
- One small verifier run: `androidApp/verify-navigation-floating-revision.py --serial <redacted> --apk ... --evidence docs/evidence/rin-52-floating-revision`; `passed=true`, `failures=[]`, `skipped=[]`

## P2-1 mixed enabled/disabled

Scenario: `--ez navigation-probe true --es navigation-layout floating --ez navigation-mixed true`. Initial mask: Home (0) enabled+selected, **Discover (1) disabled**, Reading list (2) and Profile (3) enabled; `state.enabled=true` throughout, so host accepted gate does not hide a leaked disabled callback. Input log and XML are in [mixed-enabled](mixed-enabled/run.json).

| Step | Observed host state |
| --- | --- |
| initial | selected=0; Home selected/enabled/focusable; Discover enabled=false/focusable=false/clickable=false; Reading list and Profile enabled/focusable; raw=accepted=`[0,0,0,0]` |
| tap disabled Discover | state unchanged: raw=accepted=`[0,0,0,0]` (zero raw) |
| tap enabled Reading list | selected=2, history=`[0]`, raw=accepted=`[0,0,1,0]` |
| tap Reading list again | selected=2, reselect=1, raw=accepted=`[0,0,2,0]` |
| tap enabled Profile | selected=3, history=`[0,2]`, raw=accepted=`[0,0,2,1]` |
| horizontal drag while mixed | selected=3; raw=accepted=`[0,0,2,1]` unchanged (disabled motion path, no navigation) |
| tap `Enable all items` | mixed=restored; all four roots enabled/focusable; state unchanged (raw=accepted `[0,0,2,1]`, selected=3) |
| drag Profile → Discover after restore | selected=1, history=`[0,2,3]`, raw=accepted=`[0,1,2,1]` — one drag commit, lens path restored |
| tap now-enabled Discover | selected=1, reselect=2, raw=accepted=`[0,2,2,1]` |

This verifies the component adapter `onSelected` gate (not merely a host accepted gate): the disabled tap produced no raw callback; the enabled click/reselect and post-restore drag commit each incremented both counters exactly once. `mixed-enabled/` contains `run.json`, `environment.json`, initial/after-click/after-profile/restored XML, screenshots and `inputs.log`.

## P2-2 RTL semantic-overlay alignment

Scenario: `--ez navigation-probe true --es navigation-layout floating --ez navigation-rtl true` (probe-local `CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl)`, OS locale unchanged). `FloatingItemSemantics` now uses physical `absoluteOffset` and composes its transparent overlay subtree under a local LTR layout direction because `Box` default `TopStart` alignment is RTL-aware. See [rtl-semantics](rtl-semantics/run.json).

| Logical destination | Semantic physical bounds in RTL | Tap result |
| --- | --- | --- |
| Home (0) | `[774,2207][1008,2378]` rightmost | initial selected; tap: raw/accepted `[1,0,0,0]`, reselect=1 |
| Discover (1) | `[540,2207][774,2378]` | tap selected=1, history=`[0]`, raw=accepted=`[1,1,0,0]` |
| Reading list (2) | `[306,2207][540,2378]` | tap selected=2, history=`[0,1]`, raw=accepted=`[1,1,1,0]` |
| Profile (3) | `[72,2207][306,2378]` leftmost | tap selected=3, history=`[0,1,2]`, raw=accepted=`[1,1,1,1]` |

Initial semantics had Home selected at the rightmost actual slot and all four enabled/focusable; no extra mirrored/offscreen semantic nodes remained. Tapping each node center selected exactly its logical destination, confirming alignment with actual item hit targets. `rtl-semantics/rtl-initial.xml`, `rtl-selected-discover.xml`, screenshots and `inputs.log` are included.

### Upstream RTL limitation — not claimed supported; maintainer decision requested

Fixed upstream LiquidGlass 1.0.0 `GlassTabBar` uses `LocalLayoutDirection` only for the trailing accessory; `GlassTabBarGeometry.centreOf/nearestIndex` remain LTR-indexed while the `ItemRow` Row is RTL-mirrored. Observed in this same final run (not caused by the overlay fix):

- After selecting Discover (1), `Selected: Discover` and the semantic selected node is at the correct `[540..774]` slot, but the pinned upstream selected ink in the lens area displays the wrong item — [rtl-selected-discover.png](rtl-semantics/rtl-selected-discover.png) / [cropped bar](rtl-semantics/rtl-selected-discover-bar.png) show the Reading-list purple ink in the Discover slot.
- A real 800 ms swipe from the rightmost Home slot to the leftmost Profile slot commits **index 0 (Home)**, not index 3 (Profile): raw/accepted went `[1,1,1,1]` → `[2,1,1,1]`, selected returned to 0 with history `[0,1,2,3]` (see `rtl-semantics/run.json` → `checks.upstreamRtlLimitations`).

So the semantic-coordinate P2 fix is verified, but **RTL Floating is not claimed as supported** while this pinned upstream selection-ink/drag-index limitation is unresolved. The run explicitly records `upstreamRtlSupported=false` and requests a maintainer decision (accept/document an unsupported-RTL boundary or authorize a separate upstream/policy fix). The run passed the targeted objective checks including recording this limitation; do not read `passed=true` as RTL support.

## CI arithmetic correction

For the reviewed HEAD `d920bcc…` the previous delivery comment said 8/9 jobs — wrong. The actual total is **8 jobs = 7 success + 1 failure**: push Build samples [50968530076](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50968530076) 3/3, PR Build samples [50968537570](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50968537570) 2/3, PR External distribution [50968537546](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/50968537546) 2/2. ABI baseline and drift-rejection steps passed. This revision did not manually rerun the old failed iOS Simulator job.

## Reproduce

```sh
python -m unittest discover -s androidApp -p 'test_verify_*.py' -v  # 47 tests
./gradlew :androidApp:assembleDebug :sample:testAndroidHostTest :adaptiveglass-core:testAndroidHostTest
python androidApp/verify-navigation-floating-revision.py --serial <one-existing-AGSL-device> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52-floating-revision
```

The script temporarily raises `screen_off_timeout` if needed and restores it in `finally`. It does not install anything other than the APK under test; it does not change locale, rotation or navigation mode. Original evidence remains at `docs/evidence/rin-52-floating/` and `docs/evidence/rin-52/`; contract docs: [docs/glass-navigation-floating.md](../../glass-navigation-floating.md).
