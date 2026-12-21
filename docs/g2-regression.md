# G2.3 combined regression, animation, accessibility and performance

This round verifies the combined AdaptiveGlass G2 composition on top of main
`064008b20e3cce4d722eb232e3f513dcc9973f0d` (RIN-49 and RIN-50 merged). It reuses
the per-component evidence in [RIN-49](verification/rin-49/README.md),
[glass-container-fusion](glass-container-fusion.md), and the RIN-67 G1.5
hardening record. It adds one combined probe, one failure-closed device
verification path, and the iOS combined XCTest; it does not repeat the full
historical single-component matrix.

## Combined probe

`G2RegressionProbe` in `:sample` mounts all published G2 pieces in one
Composition:

- `GlassToolbar` with navigation plus two actions;
- a `GlassContainer` with two passive `GlassSurface` members (Adjacent / Overlap
  / Separated) and a standalone `GlassSurface` outside the container;
- `GlassButton`, `GlassIconButton`, and `GlassFloatingActionButton`;
- a striped scrollable backdrop, whole-composition remove/restore, baseline
  mode (plain Material 3 controls and plain surfaces, no glass host),
  animated stress mode, a 150% font path, and activity recreation.

Interactive components are never placed inside `GlassContainer`; only passive
`GlassSurface` members are grouped. The combined probe preserves the known
limits: AGSL requires `GlassBackdrop`, native overlays do not inherit ancestor
Compose clipping, the container has two members here, and fallback tiers do not
claim fusion.

Entry points:

- Android: `moe.rinn.adaptiveglass.sample.android/.MainActivity` with
  `--ez g2-regression-probe true`; optional `--ez g2-baseline true` and
  `--ez g2-stress true`.
- iOS: launch argument `--g2-regression-probe`. The native inspection combines
  the existing toolbar/FAB and container inspectors.
- Helper tests: `python3 -m unittest discover -s androidApp -p 'test_verify_*.py' -v`
  (33 tests, including RIN-51 helpers).

## Android results

The same debug APK (`4eca4758ab14d4843a9043f838f34ca074bacd21fd571ccefd5d0c8cdd563079`)
was installed and read back from `pm path` on each target; the pulled APK
SHA-256 matched on every run.
The original full-matrix evidence used that APK. Review remediation used a
new APK (`e4bc7a97b39991bcee967b95a5f27f9defd072959f1ca63a5cc4e465ff9b9d69`)
with unconditional raw callback counters and scroll logging; its targeted
results are in each target's `remediation.json` (see Provenance and
remediation below).

| Target | Environment | Mode | Result |
| --- | --- | --- | --- |
| Physical | Redmi K30 Pro Zoom Edition, Android 14 / API 34, arm64 `SM8250`, build `user`, 1080x2400 @ 440 dpi | AGSL, full combined + perf | PASS |
| Emulator | `sdk_gphone64_x86_64`, API 35, SwiftShader, 1080x2400 @ 420 dpi | AGSL, functional (stress gesture covered on physical) | PASS |
| Emulator | `sdk_gphone64_x86_64`, API 32, SwiftShader, 1080x2400 @ 420 dpi | fallback surfaces, functional | PASS |
| Emulator | `Android SDK built for x86_64`, API 24, SwiftShader, 1080x2400 @ 420 dpi | fallback surfaces, functional + perf | PASS |

Raw evidence is under [docs/evidence/rin-51](evidence/rin-51):
[physical API 34](evidence/rin-51/android-api34-physical/run.json),
[API 35 emulator](evidence/rin-51/android-api35-emulator/run.json),
[API 32 emulator](evidence/rin-51/android-api32-emulator/run.json), and
[API 24 emulator](evidence/rin-51/android-api24-emulator/run.json).

Checks passed on all four targets unless noted:

- initial combined state (`AndroidAgsl` on API 34/35,
  `AndroidVisualFallback` on API 24/32; container text `native fusion` or
  `fallback surfaces, no fusion`);
- each control dispatches exactly one callback; tapping the backdrop through
  the glass-covered centre increments its counter;
- disabled semantics are exposed by every control. Review remediation added
  raw callback counters incremented unconditionally in every component
  `onClick`, independent of the accepted-state gating in
  `G2RegressionProbeState`. With the remediation APK, each enabled control
  increments both accepted counts and raw counters exactly once; tapping all
  disabled controls on physical API 34 and emulators API 35/32/24 leaves both
  accepted counts and raw callback counts unchanged. The original
  `run.json` disabled checks only observed accepted counts and were false
  negatives; `remediation.json` supersedes them. State unit tests cover gating
  logic only, never library callback dispatch;
- light/dark switch; Adjacent → Overlap → Separated → Adjacent layout changes;
  shifted backdrop; counts persist across all transitions;
- removing glass removes toolbar, FAB, buttons, container and standalone
  surface; restoring rebuilds them with counts intact. Stage screenshot MAE
  versus removed state was `18.421` (API 34 physical), `17.515` (API 35),
  `20.83` (API 32), and `21.104` (API 24); restored-vs-initial MAE was `0.0`
  everywhere. Baseline mode differed from glass by MAE `4.481` / `4.093` /
  `9.215` / `9.214`;
- three remove/restore cycles kept counts unchanged and produced PSS samples
  (kB): API 34 `127268 → 117323 → 117423 → 118863`; API 35
  `81860 → 82417 → 82677 → 82729`; API 32
  `71634 → 69230 → 70611 → 69026`; API 24
  `40478 → 40694 → 39903 → 40039`. These short cycles are observations, not a
  no-leak claim; the first sample includes startup and JIT differences;
- `Recreate` rebuilt the probe with reset counts and raw counters; 150% font
  scale kept all required combined nodes reachable and `Collect` dispatched
  once (raw action callback also +1). Under all three Android animator scales
  set to `0`, static controls still worked and `Collect` incremented its raw
  action counter once; however the diagnostic `withFrameNanos` stress loop
  still advanced on physical API 34 (`diagnosticStressLoopAdvanced=true`).
  That loop is a benchmark generator, not user-facing animation, so this is
  **not** a reduced-motion animation compliance result. Settings were
  restored afterwards;
- the original stress interaction evidence only searched the whole
  `dumpsys window` text for the package and did not measure scrolling. Review
  remediation replaced it on physical API 34: during active stress a
  `Collect` tap incremented accepted action and raw action to `1`; a swipe
  changed the probe scroll offset `0 → 170`; and `mCurrentFocus` parsed
  exactly as
  `moe.rinn.adaptiveglass.sample.android/moe.rinn.adaptiveglass.sample.android.MainActivity`.
  Emulators skip that stress-input step (API 35 SwiftShader queued input for
  tens of seconds under continuous AGSL stress; API 24/32 fallback stress
  input was not separately exercised).

### Performance comparison (same device, build, scene, duration and sequence)

Method: alternating baseline/glass rounds; baseline is the same probe with
plain Material 3 controls and plain surfaces and no glass host; stress animates
the backdrop and cycles container layout every 90 frames. Warmup was 2 s
(3 s for the API 24 recollection), each measured window was 8 s, with 3 rounds
per mode. Frame duration is `FrameCompleted - IntendedVsync` from
`dumpsys gfxinfo <pkg> framestats`; gfxinfo retains at most the last 120 raw
frames, so both the system summary and raw-window percentiles are stored.
PSS/RSS come from `dumpsys meminfo <pkg>`. CPU is the app process
`utime + stime` delta from `/proc/<pid>/stat`, expressed as percent of one core.
GPU timing was not measured; no reliable per-frame GPU timing was exposed.
Limitation: the stress loop advances by frame count (`withFrameNanos` state
steps), so over the same 8 s wall-clock window baseline and glass do not
execute exactly the same amount of state-change work. These numbers are a
diagnostic same-scene comparison, not an equal-work benchmark or a
previous-version regression proof. Future release comparisons should use a
fixed time axis and matched workload.

Physical API 34 (debug build, real Adreno/SM8250, `user` build):

| Mode | Frame p50 ms (3 rounds) | Frame p90 ms | Janky % | PSS kB | CPU % one core | Battery temp °C |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | 15.35 / 15.09 / 15.12 | 32.06 / 15.34 / 15.70 | 3.28 / 3.19 / 3.18 | 90802 / 91838 / 90938 | 87.38 / 85.25 / 85.88 | 31.0 / 31.0 / 31.2 |
| Glass AGSL | 74.73 / 74.39 / 74.53 | 102.31 / 83.45 / 95.88 | 41.61 / 38.60 / 41.07 | 101120 / 100577 / 101563 | 97.75 / 98.88 / 100.88 | 31.0 / 31.0 / 31.2 |

Median-of-round-medians: baseline `15.12 ms`, glass `74.53 ms`, ratio `4.93x`.
Total frames per 8 s window: baseline `427/439/440`, glass `310/329/319`.
Full per-run values, raw `-gfxinfo.txt`, and `-meminfo.txt` are in
[performance.json](evidence/rin-51/android-api34-physical/performance.json).

API 24 emulator (debug build, SwiftShader, fallback surfaces):

| Mode | Frame p50 ms (3 rounds) | Frame p90 ms | Janky % | PSS kB | CPU % one core |
| --- | --- | --- | --- | --- | --- |
| Baseline | 18.57 / 18.59 / 18.60 | 19.08 / 19.24 / 19.24 | 100 / 100 / 99.8 | 37027 / 37080 / 36993 | 17.25 / 17.38 / 17.25 |
| Glass fallback | 35.30 / 35.20 / 35.35 | 35.86 / 35.79 / 35.92 | 100 / 100 / 100 | 40181 / 40072 / 39973 | 20.88 / 20.38 / 20.25 |

API 24 median-of-round-medians: baseline `18.59 ms`, glass fallback `35.30 ms`,
ratio `1.90x`; total frames per 8 s were `488/488/488` vs `489/489/489`.
`dumpsys gfxinfo` reports 100% janky on this SwiftShader emulator for both
modes because its software pipeline misses the 60 Hz deadline even without
glass; this is a software-emulator observation, not a hardware result. API 35
and API 32 emulators were not used for performance conclusions (software
rendering and stress input queuing).

Observed risks and acceptance proposal:

- This synthetic 8 s continuous-stress debug scene shows a substantial AGSL
  cost on the physical device (4.93x frame p50, ~+37 percentage points janky)
  and a 1.9x frame cost on the legacy fallback emulator. That is a measured
  diagnostic cost for this scene, not a regression proof against an older
  version; it must not be presented as “production performance passed”. It is
  recorded as a performance risk for follow-up; the mitigation/optimization
  decision (for example release-build profiling, AGSL workload reduction or
  reduced blending area) belongs to an explicit follow-up/owner decision
  rather than an unmeasured claim here.
- Proposed comparison-based gate for any release claim (not claimed as passed
  here): run the same scene on the same physical device/build type with at
  least 2 s warmup, 3 alternating rounds of >= 8 s, and publish frame p50/p90,
  janky delta, PSS/RSS, CPU, temperature and raw files. Require an agreed
  threshold on glass/baseline p50 ratio and janky delta before release; this
  round records the first baseline and does not invent a release-wide SLA.
  The recorded debug-build results above are above any reasonable
  “no-regression” target, so release-performance sign-off remains open.
- iOS Simulator is not used to claim real-device performance; no iOS
  performance numbers are asserted here. Only functional combined behavior is
  exercised by the new XCTest.
- Open maintainer gate: actual TalkBack/VoiceOver traversal, iOS Reduce
  Transparency/Motion, physical iPhone runs, and long-duration soak evidence
  remain unexecuted. Performance sign-off/optimization and acceptance of those
  gaps require an explicit maintainer decision; this round does not waive them
  or start G3/production glass.

## iOS combined verification

`G2RegressionTests` (tests `testG2Regression` and `testG2RegressionLargeText`)
drives the same combined probe through the automatic `Build samples` CI:
`simulator-light` runs all UI tests on iOS 26.4.1; the explicit legacy
selection runs `G2RegressionTests/testG2Regression` on iOS 17.5. The test
checks the combined toolbar/FAB native inspector (`UIGlassEffect` on iOS 26,
`UIBlurEffect` on 17.5; one `UIGlassContainerEffect` with two children on 26),
single callbacks (accepted counts and raw callback counters), disabled
controls (both accepted and raw counters unchanged), dark theme, **one**
container layout transition (Adjacent → Overlap), Shift backdrop, remove/restore
(including `containerReleased=true childrenReleased=true` and toolbar/FAB
release), and the large-text accessibility category. The iOS test does **not**
switch baseline mode, does not exercise Separated layout, and has no
stress-time gesture; those remain Android/remediation evidence only. Actual
run links and outcome are recorded in PR/Linear after the automatic CI
finishes; no iOS physical device, VoiceOver traversal, Reduce
Transparency/Motion Simulator preference, or real-device performance claim is
included.

## Pass / fail / not tested summary

| Area | Status |
| --- | --- |
| Combined composition / controls / tap-through / theme / layout / shift | **Pass** on physical API 34 and emulators API 35/32/24 |
| Disabled callback dispatch (raw counters) | **Pass** in remediation on physical API 34 and API 35/32/24; iOS raw callback assertions via automatic CI |
| Remove/restore + 3 lifecycle cycles + PSS observations | **Pass** on Android targets (short observation only, not leak-free proof); iOS remove/restore + container release assertions via automatic CI |
| Large system font (150% Android; AccessibilityXXXL iOS XCTest) | **Pass** on Android targets; iOS via automatic CI |
| Animator scales 0 static controls/layout | **Pass** on Android; diagnostic stress loop still advanced; no reduced-motion animation compliance claim |
| Stress-time tap/swipe (scroll 0→170, exact current-focus check) | **Pass** on physical API 34 remediation; emulators skip due SwiftShader input queue |
| Combined performance comparison | **Measured** on physical API 34 and API 24 emulator; AGSL debug result is 4.93x baseline p50 and is a recorded risk, not a release pass |
| Physical iOS device, VoiceOver/TalkBack actual traversal, Reduce Transparency on iOS, GPU timing, long-duration/soak memory | **Not tested**; maintainer scope/performance decision remains open |

## Provenance and evidence redaction

- Original full runs (APK SHA-256 `4eca…4758`): built on 2026-12-21 from an
  uncommitted working tree before commit `1a5bf6a…`; the Android-relevant
  files match that snapshot commit (`git diff` for APK inputs from `1a5bf6a`
  through review head `9531eac` is empty). Because no at-build commit was
  captured, this is marked **derived** provenance. A post-hoc Gradle
  `assembleDebug` check at `9531eac` reported 70/73 tasks up-to-date and left
  APK `4eca…4758` unchanged; see
  [`android-provenance-gradle.txt`](evidence/rin-51/android-provenance-gradle.txt).
- Review remediation APK SHA-256 `e4bc…9d69`: built after commit
  `fe261c0…`; only the verification script changed between `fe261c0…` and
  `5a7ccd6…`, and a Gradle up-to-date check at `5a7ccd6…` kept the APK
  unchanged (70/73 tasks up-to-date; see
  [`android-provenance-gradle-remediation.txt`](evidence/rin-51/android-provenance-gradle-remediation.txt)).
  Each `remediation.json` records the source commit and whether the working
  tree was dirty at run time; emulator runs observed only untracked prior
  remediation evidence (no tracked source diffs).
- A machine-readable summary is in
  [`provenance.json`](evidence/rin-51/provenance.json). The original run.jsons
  annotate superseded disabled/reduced-motion/stress checks and point to
  `remediation.json`; original measurements are retained for their valid
  checks.
- P3 redaction: public RIN-51 evidence JSON replaces raw ADB serials with
  `<redacted>`, host APK paths with `androidApp-debug.apk`, and installed
  package paths with `<redacted-installed-base.apk>`. Gradle provenance logs
  replace the repository absolute path with `<repo>`.

## Reproduction

```powershell
.\gradlew.bat :androidApp:assembleDebug :sample:testAndroidHostTest :adaptiveglass-core:testAndroidHostTest --console=plain
python -m unittest discover -s androidApp -p 'test_verify_*.py' -v
python androidApp/verify-g2-regression.py --serial <device> `
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk `
  --evidence docs/evidence/rin-51/<target> --perf-rounds 3 --perf-seconds 8

# Review remediation: disabled raw callbacks, stress focus/scroll, animator scale scope
python androidApp/verify-g2-regression.py --serial <device> `
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk `
  --evidence docs/evidence/rin-51/<target> --remediation-only
```

Use `--skip-perf` for functional-only emulator targets. The script writes one
`run.json`, per-state XML/screenshots, metadata, logs, and (when perf runs)
`performance.json` plus raw gfxinfo/meminfo files. Only run against a
dedicated, explicitly selected device/emulator; it temporarily changes font
scale and animator scales and restores them.
