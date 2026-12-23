# RIN-95 Android AGSL combined-scene performance

Status: **Release baseline recorded; maintainer decision requested before any product-code
optimization.** This branch adds only a time-driven benchmark harness and evidence so far. No
published library behavior, public API/ABI, dependency, version, CI or release configuration is
changed.

- Starting `main`: `1803438b030e4b294f79964a13cfe716cf33ee18` (RIN-54 merged).
- Branch / worktree: `codex/rin-95-agsl-perf` (independent worktree).
- Benchmark harness commit: `4107d4fb601e13e50044e30ef355d2b6d57b7ba4`.
- Release APK under test: `rin95-4107d4f-release-debugsigned.apk`, SHA-256
  `69e234a1d763ef2b40febfd9ff0f2b14d2f213cfb0a44cf8f23c560c55a16b74`.
  The device-side SHA-256 read back from the installed path matched.

## Why a new baseline was needed

RIN-51 measured the combined G2 scene in a **Debug** build with a frame-count stress loop. Over
the same 8 s wall-clock window the two modes therefore performed a different amount of
state-change work, and the Debug build carried Debug overhead. Its `15.12 / 74.53 ms` p50 and
`3.19% / 41.07%` janky diagnostic remains valid for that build, but is not a Release baseline or a
release performance gate.

RIN-95 adds the missing equal-work comparison. The scene is the same G2 combined probe; only the
stress clock changes to a wall-clock schedule.

## Benchmark method

Device: Redmi K30 Pro Zoom Edition (`lmipro`), Android 14 / API 34, arm64 `SM8250`, Adreno
(`ro.hardware.egl=adreno`), `user` build, 1080x2400 @ 440 dpi, 60 Hz-class panel.

Build: `:androidApp:assembleRelease` from the committed source. This is the repository's Release
build type (non-debuggable). R8/minification is not enabled by the existing build configuration
and was **not** changed: CI and release-engineering configuration belong to RIN-55. The Release
APK is unsigned by default; it was signed locally with the standard Android debug key **only for
installation** (`apksigner sign ...`) and the resulting bytes were used for the measurement. No
signing or build configuration was added to the repository.

Harness:

- `G2TimeDrivenBenchmarkProbe` (sample-only) wraps the existing `G2RegressionProbe` and provides
  `LocalG2TimeDrivenStress`; `MainActivity --ez g2-regression-probe true --ez g2-stress true
  --ez g2-time-driven true --ez g2-baseline <true|false>` selects it. The original RIN-51
  frame-driven path is unchanged when the extra is absent.
- The same striped backdrop, `GlassToolbar` (navigation + two actions), `GlassContainer` (two
  passive `GlassSurface` members; Adjacent / Overlap / Separated), standalone `GlassSurface`,
  `GlassButton`, `GlassIconButton` and `GlassFloatingActionButton` are composed as in RIN-51.
  Baseline mode substitutes plain Material 3 controls and plain surfaces and omits the glass
  backdrop, as in RIN-51.
- Time-driven workload (`androidApp/benchmark-g2-release.py`): backdrop phase comes from the
  frame timestamp (`1.08` phase/s, equal to the old `0.018/frame × 60 Hz`); layout steps every
  1.5 s; backdrop shift toggles every 0.8 s. The driver was active in both modes. Every measured
  window logged 5 layout changes and 10–11 shift changes in both modes (table below), confirming
  that the state-change schedule, not the number of rendered frames, sets the workload.
- Sequence: 30 s AGSL precondition (to reach a stable device/GPU load state), then 3 rounds,
  alternating no-glass baseline and AGSL order; each run starts a fresh process, has a 2 s
  warmup and a window of 8 s. Screen awake/unlocked; animator scales 1.0, font scale 1.0,
  brightness mode 0/brightness 45, screen-off timeout 900000. Battery 34.0–34.2 °C during the
  official baseline rounds (no rising thermal trend).
- Metrics: `dumpsys gfxinfo <pkg> framestats` raw rows (`FrameCompleted − IntendedVsync`), the
  system janky percentage, total frames rendered, `totalFrames / windowSeconds`, PSS/RSS from
  `meminfo`, app-process CPU ticks from `/proc/<pid>/stat` over the same window, battery
  temperature. Raw `gfxinfo`, `meminfo` and probe logs are stored beside each run. GPU timing was
  not available on this API 34 user build; no GPU time is asserted.

### Metric caveat: latency p50 is not frame rate

The RIN-51/RIN-95 `p50` is frame-completion **latency** from the intended vsync to
`FrameCompleted`, not the inter-frame interval. On the no-glass baseline, the same scene can
show a p50 of ~15.1 ms or ~31.9 ms depending on the launch's buffer/vsync phase, while still
rendering ~61 fps with ~2% janky frames. This was observed on repeated runs of the same baseline
APK (not on the official 3-round set, whose baseline p50 was 15.10/15.12/15.13 ms). Therefore:

- report all per-round p50 values and do not cherry-pick the lowest baseline;
- use janky percentage and rendered-frame throughput as the primary no-regression signals for
  release decisions (RIN-96 owns the actual thresholds);
- treat the latency-p50 ratio as a directional indicator that needs RIN-96 threshold agreement.

## Official Release baseline (commit `4107d4f`, 3 rounds)

All runs passed the benchmark validity checks (window length, ≥30 valid framestats rows, mode
state, time-driven marker, observed layout transitions). Raw evidence is in
[`docs/evidence/rin-95/release-baseline/`](evidence/rin-95/release-baseline/performance.json).

Per-round values:

| Round | Mode | p50 ms | p90 ms | p95 ms | Janky % | Frames | fps | PSS kB | CPU % one core | Battery °C |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | baseline | 15.10 | 15.22 | 15.81 | 1.64 | 489 | 61.12 | 87,448 | 58.75 | 34.0 |
| 1 | glass AGSL | 74.41 | 90.33 | 91.66 | 36.07 | 366 | 45.75 | 95,716 | 68.12 | 34.0 |
| 2 | glass AGSL | 70.16 | 89.06 | 90.40 | 29.16 | 391 | 48.88 | 95,553 | 62.38 | 34.0 |
| 2 | baseline | 15.12 | 15.38 | 16.31 | 1.62 | 493 | 61.62 | 88,587 | 54.25 | 34.2 |
| 3 | baseline | 15.13 | 15.45 | 31.61 | 2.04 | 491 | 61.38 | 87,692 | 63.50 | 34.2 |
| 3 | glass AGSL | 73.33 | 88.41 | 89.88 | 32.63 | 380 | 47.50 | 95,771 | 67.38 | 34.2 |

Median of the three round values:

| Mode | p50 ms | p90 ms | p95 ms | p99 ms | Janky % | fps | PSS kB | CPU % one core | Battery °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No-glass baseline | 15.12 | 15.38 | 16.31 | 45.31 | 1.64 | 61.38 | 87,692 | 58.75 | 34.2 |
| AGSL glass | 73.33 | 89.06 | 90.40 | 92.22 | 32.63 | 47.50 | 95,716 | 67.38 | 34.0 |

Derived comparison: p50 ratio `4.85×`, p90 `5.79×`, p95 `5.54×`, janky `+30.99` percentage
points, rendered throughput `0.77×` baseline. (RIN-51 Debug report used `4.93×` and
`+37.88 pp`; those are a different build and clock, so do not mix them into a before/after
comparison.)

Workload evidence: every official window logged 5 layout changes; shift changes were
11/11/10 baseline and 11/11/11 glass. The time-driven stress marker was present in every run.

## Where the time goes

Median timestamps from the same official raw framestats rows (ms; 360 rows per mode):

| Stage (timestamp pair) | Baseline | AGSL glass |
| --- | ---: | ---: |
| Total: IntendedVsync → FrameCompleted | 15.12 | 73.15 |
| Vsync → AnimationStart | 0.72 | 7.37 |
| AnimationStart → PerformTraversalsStart | 0.43 | 0.27 |
| DrawStart → SyncQueued | 1.95 | 1.32 |
| SyncQueued → SyncStart | 0.17 | 16.20 |
| SyncStart → IssueDrawCommandsStart | 0.19 | 0.23 |
| IssueDrawCommandsStart → SwapBuffers | 3.52 | 13.31 |
| SwapBuffers → FrameCompleted | 7.45 | 23.53 |

The DrawStart→SyncQueued stage (the Compose/HWUI record portion visible in these timestamps) is
not larger for glass; the glass cost appears in the sync/issue/swap and pre-animation stages,
where the render pipeline is dominated by the AGSL passes and the resulting GPU/RenderThread
backpressure. The app-process CPU is 67.38% of one core for glass vs 58.75% baseline, i.e. the
process is not CPU-saturated. Forty-percent-plus janky at ~48 fps throughput is consistent with
GPU/presentation cost rather than recomposition.

Upstream LiquidGlass 1.0.0 source (Maven Central sources JARs; hashes checked against
[`glass-container-fusion.md`](glass-container-fusion.md)) shows:

- `LiquidGlassTheme` records the backdrop once per frame into one layer; each standalone
  `glassEffect` (or the single container portal) draws in the overlay as a separate AGSL pass.
  Effects/uniforms are cached in `GlassEffectCache`; the wrapper code in AdaptiveGlass adds no
  extra glass pass or per-frame re-creation.
- The combined scene therefore has **six AGSL draws per frame**: toolbar (1), `GlassContainer`
  (1 for its two members), standalone `GlassSurface` (1), `GlassButton` (1),
  `GlassIconButton` (1), `GlassFloatingActionButton` (1).
- `LiquidGlassTheme` exposes `renderScale` (0.25..1, default 1.0): the shader layers are
  recorded at `size × renderScale` and scaled back up. The upstream KDoc calls it "the one knob
  that changes the cost by a large factor rather than a small one". AdaptiveGlass's public
  `GlassBackdrop(background, dark, content)` does not expose it.

No pure-internal fix that preserves the exact full-resolution AGSL visual result was found in the
AdaptiveGlass layer: the cost is in upstream's per-panel render passes, and changing grouping,
resolution or fallback changes the visual contract. Per the RIN-95 gate, those choices need a
maintainer decision before code changes.

## Diagnostic quality/cost lever (not a committed change)

To size the decision, a temporary one-line local change passed upstream `renderScale` from
`GlassBackdrop` (`LiquidGlassTheme(..., renderScale = X)`). The change was reverted and is not in
the branch. Each entry below is **one round** with the same Release build path and 30 s
precondition; it is a diagnostic sweep, not acceptance evidence. The 1.0 control was re-run after
the sweep using the unmodified APK and reproduced the slow result (`77.12 ms`, 34.58%), so the
effect is not just device warm-up. GPU timing is not available; the exact non-linear threshold is
not explained.

| `renderScale` | Glass p50 ms | Glass p90 ms | Janky % | fps | Same-run baseline p50 ms |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1.00 official 3-round | 73.33 | 89.06 | 32.63 | 47.50 | 15.12 |
| 1.00 control, single | 77.12 | 91.71 | 34.58 | 46.62 | 15.12 |
| 0.95 | 47.49 | 69.98 | 8.01 | 57.75 | 15.14 |
| 0.90 | 45.21 | 52.65 | 6.18 | 58.62 | 15.17 |
| 0.85 | 44.50 | 61.13 | 3.52 | 60.38 | 15.14 |
| 0.75 | 45.26 | 63.78 | 4.39 | 59.75 | 31.79 |
| 0.50 | 41.76 | 43.92 | 2.46 | 61.00 | 31.82 |

Reading: moving off full resolution recovers most of the gap on this device; the gain is already
large at 0.95 and most of the remaining benefit is gone by 0.85. The 0.75/0.50 baseline p50
values are the 31.8 ms latency-phase variant described above, not a slower baseline in fps/janky.

Quality trade-off: upstream documents that the result is scaled back up and fine rim detail is
lost when `renderScale` is lowered. That is a visible fidelity change and **was not visually
accepted**. Screenshots and a side-by-side quality review would be required for any chosen value.
The upstream default is 1.0 because a library should not quietly trade away the material's
signature.

## Decision requested from the maintainer (RIN-95 gate)

No optimization change has been made yet. Please decide:

1. **Quality/cost trade-off.** Is an internal Android AGSL `renderScale` reduction acceptable,
   and at what value? A candidate for visual review is **0.90** (single-round diagnostic:
   p50 45.21 ms, p90 52.65 ms, janky 6.18%, 58.62 fps vs baseline 1.84% janky / 61.0 fps).
   0.85 is the better measured point (3.52% janky, 60.38 fps) at a larger fidelity change.
2. **Proposed candidate gate (not adopted; suggestion only).** On this physical API 34 Release
   scene: AGSL glass janky ≤ 10% (from 32.63%) and ≤ 8 percentage points above baseline;
   sustained rendered throughput ≥ 55 fps (≥ 0.90× no-glass baseline); p50 latency ≤ 50 ms and
   p90 ≤ 70 ms; no public API/ABI change; visual quality reviewed; existing Android validation
   suite passes. RIN-96 still owns the actual release gate and any broader device matrix.
3. **Scope of the fix.** If approved, the minimal change is an internal argument on the existing
   `LiquidGlassTheme` call in `GlassBackdrop`; public `GlassBackdrop(background, dark, content)`
   and every public signature stay unchanged. No dependency, shader copy, CI or build-config
   change. If a fixed internal value is unacceptable, the alternatives are: (a) defer the
   optimization and accept the current diagnostic cost; (b) add an opt-in public quality knob —
   this would extend public API/ABI and conflicts with RIN-55's freeze, so it is not done here;
   (c) group interactive controls into one container pass or switch AGSL to the non-sampling
   fallback — both change the visual/component contract and need an explicit product decision.
4. **Degradation policy.** If allowed: lower `renderScale` further for dense AGSL scenes or under
   an explicit user/device preference; the fallback path on API 24–32 must remain unchanged.
   AGSL→fallback switching is not recommended without an explicit semantics decision because it
   removes real backdrop sampling/fusion.

After approval, the next step is: implement the chosen minimal internal change, rerun the same
3-round Release benchmark (before/after, same harness/APK hash), rerun the Android validation
suite (including the adjusted functional verifier if needed), record the drafted diff and results
here and in RIN-95, then open a Draft PR.

## Not established here / deferred to RIN-96

- No GPU hardware counters/timestamps (API 34 `user` build exposes no reliable per-frame GPU
  timing here); the GPU attribution is inferred from framestats stages plus controlled
  `renderScale` diagnostics, not a counter.
- No R8/minified Release build; no userdebug/eng build; one physical device (SM8250/Adreno 650),
  API 34 only. API 33, other Adreno/Mali/PowerVR devices, API 24–32 fallback, emulators and
  thermal throttling/soak are not covered.
- No iOS or other-platform performance claim. No visual-quality acceptance for any renderScale
  candidate; no screenshot diff or perceptual study was done.
- The 8 s windows ×3 and 30 s precondition are short diagnostics, not long-duration soak/memory
  leak proof. PSS is a snapshot; CPU is app-process ticks (one core), not a per-thread profile.
- TalkBack/VoiceOver, real-device iOS, Reduce Transparency/Motion and other RIN-51 deferred items
  remain deferred here and belong to RIN-96; none is marked passed.

## Reproduce

```powershell
git switch --detach 4107d4fb601e13e50044e30ef355d2b6d57b7ba4
.\gradlew.bat :androidApp:assembleRelease --console=plain
# Local install-only signature (keep the keystore out of the repository):
& "$env:ANDROID_HOME\build-tools\36.0.0\apksigner.bat" sign `
  --ks "$env:USERPROFILE\.android\debug.keystore" --ks-pass pass:android `
  --key-pass pass:android --ks-key-alias androiddebugkey `
  --out build\rin95-release.apk androidApp\build\outputs\apk\release\androidApp-release-unsigned.apk
python androidApp\benchmark-g2-release.py --serial <dedicated-physical-device> `
  --apk build\rin95-release.apk --evidence docs\evidence\rin-95\release-baseline `
  --rounds 3 --seconds 8 --precondition-seconds 30 --build-type release
```

The script installs with `adb install -r`, compares the installed APK SHA-256 with the local
file, wakes/unlocks the screen, runs the above sequence, and writes per-run raws plus
`performance.json`. It requests a dedicated, explicitly selected device; it does not alter
animator scales, font scale or display settings. Use `--precondition-seconds 0` only for
exploration; without precondition, first runs measured 83–89 ms glass p50 before settling.
