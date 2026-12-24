# RIN-95 Android AGSL combined-scene performance

Status: **implemented for independent review** (2026-12-24). Maintainer approved the internal
Android AGSL `renderScale` trade-off: first 0.90, then, after a required portrait correction,
**0.85**. No public API/ABI, dependency, version, CI, release configuration or MyCHU setting is
changed. The branch is not merged and no release is published.

- Starting `main`: `1803438b030e4b294f79964a13cfe716cf33ee18` (RIN-54 merged).
- Branch / independent worktree: `codex/rin-95-agsl-perf`.
- Harness: `4107d4fb601e13e50044e30ef355d2b6d57b7ba4`, later portrait/rect validation in
  `7fef94c` and `c099977`, metadata in `5562fa1`; RIN-51 verifier font fix in `f33c8e1`.
- Implemented quality lever: `5da7b3e` (0.85; an intermediate `d0902da` used 0.90 and is
  superseded). Final code/benchmark tree for the recorded after runs: `5562fa1`.
- Release APK after (`5562fa1`, signed locally for installation only): SHA-256
  `6f2999c91d4a71857f17cfcbbe6919ac2b5fc1defaf18dbfa42908983f5c198d`.
- Release APK before (`4107d4f`, same signing procedure): SHA-256
  `69e234a1d763ef2b40febfd9ff0f2b14d2f213cfb0a44cf8f23c560c55a16b74`.
- Both APK hashes were also read back from the installed path and matched.

Evidence: [release-baseline](evidence/rin-95/release-baseline/performance.json),
[release-after](evidence/rin-95/release-after/performance.json),
[release-after-replication](evidence/rin-95/release-after-replication/performance.json),
[visual comparison](evidence/rin-95/visual/comparison-initial.png),
[G2 regression run.json](evidence/rin-95/g2-regression-after/run.json), and
[superseded 0.90 portrait run](evidence/rin-95/superseded-0.90-portrait/performance.json).
Per-run raw gfxinfo/meminfo/logs are beside each `performance.json`.

## Approved change

`adaptiveglass-core` Android `GlassBackdrop` now calls the existing upstream
`LiquidGlassTheme(renderScale = AndroidAgslRenderScale)` with a private `0.85f` constant. The
public `GlassBackdrop(background, dark, content)` signature is unchanged; only its KDoc now
states the 85% internal AGSL layer scale and the visual trade-off. API 24–32 fallback is
unaffected. No upstream shader is copied/edited; LiquidGlass 1.0.0 is reused.

Why this is the only applicable no-API-change lever (see below): upstream records the backdrop
once and caches effects, and each standalone glass panel is already one minimal AGSL pass. The
only per-panel cost knob exposed by the pinned upstream is `renderScale`; it renders shader
layers smaller and scales the result back up, softening fine rim/refraction detail. That visual
change was explicitly approved.

Note from upstream source: `LiquidGlassContainer` does not use `renderScale`; its shared pass
stays at full resolution. The lever therefore reduces the five standalone `glassEffect` passes
(toolbar, standalone surface, button, icon button, FAB), not the container pass. This matches
the visual diff below (container region MAE exactly 0.0).

## Benchmark method

- Device: Redmi K30 Pro Zoom Edition (`lmipro`), Android 14 / API 34, arm64 `SM8250`, Adreno
  (`ro.hardware.egl=adreno`), `user` build, 1080x2400 @ 440 dpi, 60 Hz-class panel.
- Build: repository Release build type (`:androidApp:assembleRelease`, non-debuggable). R8 /
  minification is not enabled by the existing configuration and was **not** changed (CI/release
  engineering belongs to RIN-55). The unsigned APK was signed locally with the standard Android
  debug key only for installation; no signing/build config was added to the repository.
- Scene: the same RIN-51 combined `G2RegressionProbe` composition — striped animated backdrop,
  `GlassToolbar` (navigation + two actions), `GlassContainer` (two passive `GlassSurface`
  members; Adjacent/Overlap/Separated), standalone `GlassSurface`, `GlassButton`,
  `GlassIconButton`, `GlassFloatingActionButton`. Baseline mode uses plain Material 3 controls
  and plain surfaces with no glass host, as in RIN-51.
- Equal-work driver: `G2TimeDrivenBenchmarkProbe` (sample-only) wraps the existing probe and
  supplies `LocalG2TimeDrivenStress`. Backdrop phase is a function of the frame timestamp
  (`1.08` phase/s, equal to the old `0.018/frame × 60 Hz`); layout steps every 1.5 s and backdrop
  shift toggles every 0.8 s. RIN-51's original frame-driven path is unchanged when the extra is
  absent. Every measured window logged 5 layout changes and 10–11 shift changes in both modes.
- Run sequence: 30 s AGSL precondition, then 3 alternating rounds (fresh process per run, 2 s
  warmup, 8 s window). The after result was repeated as an independent second 3-round set on the
  same APK (`release-after` and `release-after-replication`). Screen awake/unlocked; animator
  scales 1.0, font scale 1.0, brightness mode 0 / brightness 45, screen-off timeout 900000.
  Battery 32.7–34.2 °C across windows; no rising thermal trend.
- Orientation: the harness saves the rotation settings, locks `accelerometer_rotation=0` and
  `user_rotation=0`, waits for `mCurrentOrientation=0` (portrait), and restores the settings
  afterwards (including on failure via `atexit`). Validity requires every glass-mode window to
  show positive probe rects for all six glass components plus the stage, and baseline-mode
  windows to show the positive button/icon/FAB rects; all official runs passed. Every run
  records `displayOrientation=portrait`.
- Metrics: raw `dumpsys gfxinfo <pkg> framestats` rows (`FrameCompleted − IntendedVsync`), the
  system janky percentage, total frames, `totalFrames / windowSeconds`, PSS/RSS from `meminfo`,
  app-process CPU ticks from `/proc/<pid>/stat` over the window, battery temperature. GPU time
  is not available on this API 34 user build and is not asserted.

### Metric caveats

- `p50` is frame-completion **latency**, not frame rate. The no-glass baseline's p50 alternates
  between ~15.1–15.3 ms and ~31.8 ms with the launch's buffer/vsync phase while its throughput
  stays ~61 fps and janky ~1.6%. Several official baseline rounds show the 31.8 ms variant. Use
  janky and rendered throughput as the primary regression signals; RIN-96 owns release
  thresholds. Do not cherry-pick the lowest baseline p50 (a ratio against 15 ms looks worse than
  one against 32 ms for the same work).
- `dumpsys gfxinfo framestats` retains only the last ≤120 frames; raw rows are stored. PSS is a
  single snapshot at the end of each short window, not a leak test. CPU is app-process ticks in
  percent of one core, not a per-thread profile.

### Correction history (kept explicit)

An earlier local baseline/sweep was accidentally collected in **landscape** (2400x1080): the
device's auto-rotate was on and some G2 elements were not laid out, so it described an
incomplete scene and was discarded. The harness now locks portrait and validates rect presence;
a first portrait attempt also failed validity because component rects logged only at process
start were not merged with the measurement-window log (fixed by merging warmup + window logs).
Only the locked-portrait valid runs in this document are used. The initial 0.90 approval used
the discarded numbers; after locked-portrait re-measurement showed 0.90 missed the agreed
targets (p50 66.41 ms, p90 84.12 ms, janky 21.79%, 51.62 fps; see
`superseded-0.90-portrait/`), the maintainer approved 0.85. Earlier Linear comments with
the landscape figures are superseded by the final RIN-95 comment.

## Before (Release, 1.00 render scale, locked portrait)

Baseline APK `69e2…16b74`, built at `4107d4f`, 3 rounds:

| Round | Mode | p50 ms | p90 ms | p95 ms | Janky % | Frames | fps | PSS kB | CPU % 1 core | Battery °C |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | baseline | 15.17 | 15.49 | 33.22 | 1.63 | 491 | 61.38 | 89,009 | 55.00 | 32.7 |
| 1 | glass AGSL | 82.84 | 93.35 | 98.20 | 41.16 | 345 | 43.12 | 99,727 | 68.75 | 32.7 |
| 2 | baseline | 31.89 | 32.07 | 32.14 | 1.65 | 486 | 60.75 | 89,248 | 59.62 | 33.0 |
| 2 | glass AGSL | 82.61 | 104.49 | 110.53 | 40.52 | 348 | 43.50 | 99,789 | 67.50 | 33.0 |
| 3 | baseline | 15.29 | 32.05 | 32.22 | 1.64 | 488 | 61.00 | 89,478 | 57.50 | 33.0 |
| 3 | glass AGSL | 82.75 | 102.44 | 105.66 | 42.57 | 343 | 42.88 | 99,413 | 69.50 | 33.0 |

Medians: baseline `p50 15.29 / p90 32.05 / p95 32.22 / p99 47.20 ms`, janky `1.64%`, `61.00 fps`,
PSS `89,248 kB`, CPU `57.50%`; glass `p50 82.75 / p90 102.44 / p95 105.66 / p99 119.78 ms`,
janky `41.16%`, `43.12 fps`, PSS `99,727 kB`, CPU `68.75%`. Before comparison: p50 `5.41×`,
p90 `3.20×`, p95 `3.28×`, janky `+39.52 pp`, throughput `0.71×` baseline.

## After (Release, approved 0.85 render scale, locked portrait)

### Set A (first 3-round run, same APK `6f29…c198d`)

| Round | Mode | p50 ms | p90 ms | p95 ms | Janky % | Frames | fps | PSS kB | CPU % 1 core | Battery °C |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | baseline | 31.76 | 32.24 | 32.48 | 1.43 | 490 | 61.25 | 89,705 | 57.75 | 33.2 |
| 1 | glass 0.85 | 62.34 | 71.57 | 81.97 | 5.31 | 471 | 58.88 | 99,371 | 78.88 | 33.2 |
| 2 | glass 0.85 | 45.79 | 70.09 | 78.47 | 5.94 | 471 | 58.88 | 99,154 | 79.75 | 33.2 |
| 2 | baseline | 31.89 | 32.15 | 32.30 | 1.44 | 487 | 60.88 | 88,952 | 59.75 | 33.5 |
| 3 | baseline | 15.17 | 15.48 | 29.21 | 2.05 | 487 | 60.88 | 89,693 | 58.63 | 33.5 |
| 3 | glass 0.85 | 48.49 | 62.90 | 77.80 | 5.27 | 474 | 59.25 | 101,867 | 79.62 | 33.5 |

Medians: baseline `p50 31.76 / p90 32.15 / p95 32.30 / p99 44.66 ms`, janky `1.44%`, `60.88 fps`,
PSS `89,693 kB`, CPU `58.63%`; glass `p50 48.49 / p90 70.09 / p95 78.47 / p99 86.31 ms`,
janky `5.31%`, `58.88 fps`, PSS `99,371 kB`, CPU `79.62%`.

### Set B (independent replication, same APK)

| Round | Mode | p50 ms | p90 ms | p95 ms | Janky % | Frames | fps | PSS kB | CPU % 1 core | Battery °C |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | baseline | 15.29 | 31.99 | 32.33 | 1.64 | 488 | 61.00 | 89,330 | 58.00 | 33.7 |
| 1 | glass 0.85 | 45.91 | 68.37 | 82.23 | 6.17 | 470 | 58.75 | 99,735 | 79.50 | 33.7 |
| 2 | glass 0.85 | 46.07 | 65.03 | 67.04 | 4.17 | 480 | 60.00 | 99,798 | 79.62 | 33.7 |
| 2 | baseline | 15.24 | 15.63 | 28.74 | 2.06 | 486 | 60.75 | 89,280 | 56.25 | 34.0 |
| 3 | baseline | 15.18 | 32.00 | 32.39 | 1.22 | 490 | 61.25 | 89,444 | 57.63 | 34.0 |
| 3 | glass 0.85 | 47.45 | 69.73 | 78.00 | 7.07 | 467 | 58.38 | 99,558 | 80.75 | 34.0 |

Medians: baseline `p50 15.24 / p90 31.99 / p95 32.33 / p99 46.18 ms`, janky `1.64%`, `61.00 fps`,
PSS `89,330 kB`, CPU `57.63%`; glass `p50 46.07 / p90 68.37 / p95 78.00 / p99 84.77 ms`,
janky `6.17%`, `58.75 fps`, PSS `99,735 kB`, CPU `79.62%`.

### Summary (median of the listed rounds)

| Series | p50 ms | p90 ms | p95 ms | p99 ms | Janky % | fps | PSS kB | CPU % 1 core | Battery °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| No-glass baseline, 6 paired runs (A+B) | 15.27 | 31.99 | 32.31 | 45.18 | 1.54 | 60.94 | 89,387 | 57.88 | 33.6 |
| Glass before, 1.00, 3 rounds | 82.75 | 102.44 | 105.66 | 119.78 | 41.16 | 43.12 | 99,727 | 68.75 | 33.0 |
| Glass after, 0.85, set A (3) | 48.49 | 70.09 | 78.47 | 86.31 | 5.31 | 58.88 | 99,371 | 79.62 | 33.2 |
| Glass after, 0.85, set B (3) | 46.07 | 68.37 | 78.00 | 84.77 | 6.17 | 58.75 | 99,735 | 79.62 | 33.7 |
| Glass after, 0.85, pooled A+B (6) | 46.76 | 69.05 | 78.23 | 85.54 | 5.62 | 58.88 | 99,647 | 79.62 | 33.6 |

Before → after (pooled medians): p50 `82.75 → 46.76 ms` (−43.5%); p90 `102.44 → 69.05 ms`
(−32.6%); p95 `105.66 → 78.23 ms` (−26.0%); janky `41.16% → 5.62%` (−35.54 pp, −86.3%
relative); rendered throughput `43.12 → 58.88 fps` (+36.6%, ×1.37). PSS is effectively
unchanged (`99.7 → 99.6 MB`); CPU increased (`68.75 → 79.62%` of one core) while delivering
36% more frames per second and remains below one core. After vs no-glass baseline (pooled):
p50 ratio `3.06×`, janky delta `+4.08 pp`, throughput `0.966×`.

### Candidate target check (maintainer-approved targets, RIN-96 still owns the release gate)

| Criterion | Target | Pooled 0.85 result (6 rounds) | Assessment |
| --- | --- | --- | --- |
| Glass janky | ≤10% and ≤+8 pp vs baseline | 5.62%; +4.08 pp | met |
| Rendered throughput | ≥55 fps and ≥0.90× baseline | 58.88 fps; 0.966× | met |
| Glass p50 latency | ≤50 ms | 46.76 ms | met |
| Glass p90 latency | ≤70 ms | 69.05 ms | met |
| Public API/ABI | unchanged | no public signature changed; library diff is one private constant + KDoc. RIN-96 re-ran `ci/check-public-api.py check`/`self-test` and `:adaptiveglass-core:checkKotlinAbi` / `:adaptiveglass-material3:checkKotlinAbi` on `main` `b51cf43`; injected public declarations were rejected and sources restored | met |
| Visual | reviewed | self-review + pixel diff recorded; **independent visual acceptance pending** | open |
| Existing Android validation | pass | helper tests + full G2 verifier on physical API 34 passed | met |

Caveats on the margin: set A alone had p90 median `70.09 ms` (0.09 ms above the suggested 70 ms
limit) and its first round had p50 `62.34 ms` (above 50 ms); set B passed every numeric limit,
and the pooled six-round medians meet all of them. The candidate gate did not pre-define how
rounds are aggregated; the independent reviewer should confirm the pooled-median reading. The
targets are RIN-95 optimization targets, not a released SLA; RIN-96 remains the release gate.

## Bottleneck analysis

The combined scene has six AGSL draws per frame: toolbar (1), `GlassContainer` (1 for its two
members), standalone `GlassSurface` (1), `GlassButton` (1), `GlassIconButton` (1),
`GlassFloatingActionButton` (1). Upstream LiquidGlass 1.0.0 (Maven sources jars, hashes match
[`glass-container-fusion.md`](glass-container-fusion.md)) records the backdrop once per frame
into one layer, caches effects/uniforms in `GlassEffectCache`, and draws each standalone panel
as its own overlay; AdaptiveGlass adds no extra glass pass or per-frame re-creation. No
pure-internal fix preserving full-resolution AGSL output was found.

Median framestats stages (ms, same official raw rows):

| Stage | Before baseline | Before glass 1.00 | After glass 0.85 (set A) |
| --- | ---: | ---: | ---: |
| IntendedVsync → FrameCompleted | 15.41 | 82.76 | 55.06 |
| Vsync → AnimationStart | 0.74 | 5.67 | 0.87 |
| DrawStart → SyncQueued (record) | 1.76 | 0.97 | 0.95 |
| SyncQueued → SyncStart | 0.41 | 18.58 | 11.31 |
| IssueDrawCommandsStart → SwapBuffers | 4.89 | 15.34 | 15.05 |
| SwapBuffers → FrameCompleted | 7.38 | 25.28 | 17.83 |

The Compose/HWUI record portion (`DrawStart → SyncQueued`) was not the bottleneck. Glass cost
appears in the sync/issue/swap and pre-animation stages, consistent with AGSL render-pass and
GPU/RenderThread backpressure; app CPU was not saturated before or after. `renderScale`
reduces the five standalone-pass layer pixel counts (the upstream container pass ignores it),
which cuts the pre-animation stall, sync wait and swap completion; `Issue → SwapBuffers` is
nearly unchanged. GPU time is inferred from framestats plus the controlled lever, not a hardware
counter.

## Visual comparison (self-review, independent review pending)

[`evidence/rin-95/visual/`](evidence/rin-95/visual/) contains full-resolution before/after
screenshots for light Adjacent, Overlap, Separated and dark Adjacent states, a
`comparison-initial.png` / `comparison-dark.png` sheet, and `visual-diff.json`. Same locked
portrait device, same probe state and fresh launch per APK; glass-rect coordinates are identical
for both APKs. Region mean absolute error (0–255 scale, before 1.00 vs after 0.85):

| Region | Initial state MAE | Range over 4 states |
| --- | ---: | ---: |
| Toolbar | 4.067 | 3.952–4.067 |
| Container (2 members) | 0.000 | 0.000–0.000 |
| Standalone surface | 0.930 | 0.727–0.930 |
| Collect button | 0.552 | 0.552–0.732 |
| Icon button | 1.254 | 0.945–1.254 |
| FAB | 0.619 | 0.619–0.981 |

Full-screen MAE is 0.49–0.51 (includes changed status-bar clock/network icons outside glass).
The side-by-side sheet shows no obvious artifact at normal viewing; the expected effect is the
documented slight softening of fine rim/refraction detail. The container is pixel-identical
because upstream does not apply `renderScale` to its pass. This is a self-check, not a claim of
independent visual acceptance; screenshots are the G2 probe, not a production app.

## Regression validation

- `.\gradlew.bat :androidApp:assembleDebug :androidApp:assembleRelease :sample:testAndroidHostTest
  :adaptiveglass-core:testAndroidHostTest --console=plain` — `BUILD SUCCESSFUL` (also run from
  the final tree). No library `api/` dump file or dependency/version file changed.
- `python -m unittest discover -s androidApp -p 'test_verify_*.py' -v` — **51 tests passed**
  (including four new RIN-95 benchmark helper tests).
- Full existing `androidApp/verify-g2-regression.py` on the physical API 34 device, locked
  portrait, with the after APK (`6f29…c198d`): **PASS** — `"G2 regression PASS: Redmi K30 Pro
  Zoom Edition API 34 (AndroidAgsl)"`, `failures=[]`. It covered initial state, single
  callbacks, disabled semantics/raw callbacks, theme + Adjacent/Overlap/Separated, shifted
  backdrop, removal/restore, three lifecycle cycles, baseline mode, recreate, stress interaction
  (Collect tap + swipe 0→239 px, exact focus kept), 150% font, animator scales zero, and its
  legacy frame-driven performance sub-check. Its performance sub-check reported a baseline
  median 22.57 ms vs glass median 47.94 ms (2.12×) under the old frame-driven mix; use the
  RIN-95 time-driven numbers above for the RIN-95 conclusion. `run.json` and `performance.json`
  are in `evidence/rin-95/g2-regression-after/`.
- Verifier-only correction (`f33c8e1`): at 150% font the RIN-51 `Raw callbacks` line makes the
  action row fall below the fold in portrait, so the old `ui_nodes` wait for an off-screen
  `Counts:` node timed out. The verifier now validates the top labels with `require_counts=False`,
  scrolls the probe's own scroll container, then validates Collect / Quick add / Create item,
  captures the action state and taps Collect. Reachability assertions are not weakened; no
  production code changed for this test fix. The failing first run's evidence is not used.

## Decision history

1. Initial baseline/sweep was measured while the device auto-rotated to landscape; that
   incomplete-scene data was discarded (see Correction history). The first Linear proposal
   (0.90) was based on it.
2. Locked-portrait 0.90 result: baseline p50 15.19 ms / janky 1.43% / 61.0 fps; glass p50
   66.41 ms / p90 84.12 ms / janky 21.79% / 51.62 fps — clearly missed the candidate targets.
   Evidence: `evidence/rin-95/superseded-0.90-portrait/`.
3. Maintainer then approved switching to 0.85. The final 3-round + 3-round replication results
   above are the accepted implementation evidence. `0.90` remains only as a superseded commit in
   the branch history; the tree diff versus `main` implements `0.85`.

## Not established here / deferred to RIN-96

- No GPU hardware counters or per-frame GPU timestamps (API 34 `user` build exposes none
  reliably); GPU attribution is inferred from framestats stages and the controlled renderScale
  lever. No R8/minified Release build; no userdebug/eng build. One physical device
  (SM8250/Adreno 650), API 34 only; no API 33, other Adreno/Mali/PowerVR devices, API 24–32
  fallback rerun, emulator performance, iOS/other platforms, thermal-throttle/soak or long-run
  memory-leak proof. No production-app visual/screenshot acceptance; independent visual review
  of the G2 probe comparison is still pending. TalkBack/VoiceOver, real iPhone, iOS Reduce
  Transparency/Motion and other RIN-51 deferrals remain deferred and unpassed.
- RIN-96 still owns the agreed release thresholds, broader matrix, and any stable-release
  performance sign-off. No merge, version bump, publication, MyCHU production switch or
  RIN-55-owned CI/API/ABI configuration was touched.

## Reproduce

The baseline APK was built from `4107d4f`; the after APK from `5562fa1`. The benchmark script at
the final tree locks portrait, runs the time-driven probe, checks installed APK SHA-256 and
glass-rect validity, and writes raws + `performance.json`.

```powershell
# After (current branch): build and local install-only signing
.\gradlew.bat :androidApp:assembleRelease --console=plain
& "$env:ANDROID_HOME\build-tools\36.0.0\apksigner.bat" sign `
  --ks "$env:USERPROFILE\.android\debug.keystore" --ks-pass pass:android `
  --key-pass pass:android --ks-key-alias androiddebugkey `
  --out build\rin95-after.apk androidApp\build\outputs\apk\release\androidApp-release-unsigned.apk
python androidApp\benchmark-g2-release.py --serial <dedicated-physical-device> `
  --apk build\rin95-after.apk --evidence <output-dir> --rounds 3 --seconds 8 `
  --precondition-seconds 30 --build-type release `
  --apk-source-commit 5562fa1b0a017f9b6f1d6cd1f83dd0b28ebf8c88

# Before: check out 4107d4f in another worktree, build assembleRelease the same way,
# sign with the same local-only key, then run the final benchmark script with that APK
# (the script reads the artifact commit from --apk-source-commit for the report).
```

The script restores rotation settings and force-stops the probe in `finally`/`atexit`; it does
not alter animator scales, font scale or display settings. It requires an explicitly selected
dedicated device.
