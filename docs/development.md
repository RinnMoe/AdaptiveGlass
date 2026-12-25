# Building and verifying AdaptiveGlass

Use Temurin JDK 21 and the checked-in Gradle Wrapper. Android builds also
need the Android SDK with `platforms;android-37.0` and `build-tools;36.0.0`.
Set `ANDROID_HOME` or let Android Studio create the ignored `local.properties`.
For iOS builds, use an Apple silicon Mac with Xcode 26.4.1 and the iOS 26.4 SDK.

## Toolchain

| Component | Selected version |
| --- | --- |
| Kotlin, KMP plugin, Compose compiler | 2.4.21 |
| Compose Multiplatform | 1.12.2 |
| Official Compose Multiplatform Material 3 | 1.9.0 |
| Android Gradle Plugin | 9.3.1 |
| Gradle Wrapper | 9.5.0, with distribution SHA-256 |
| CI JDK | Temurin 21.0.13.1+2 |
| Android compile / target / min SDK | 37.0 / 37 / 24 |
| Android SDK Build Tools | 36.0.0 |
| iOS deployment target | 17.5 |
| Apple CI | `macos-26` (arm64), Xcode 26.4.1, iOS and Simulator SDK 26.4 |

Kotlin 2.4.21 aligns with the Kotlin version declared by upstream LiquidGlass
while keeping Xcode 26.4 in the supported Kotlin/Native matrix. AGP 9.3.1 is within
that matrix and supports API 37 with Gradle 9.5.0. The Compose compiler matches
Kotlin, and the shared UI uses the stable Material 3 artifact published by
JetBrains. See the [KMP compatibility matrix](https://kotlinlang.org/docs/multiplatform/multiplatform-compatibility-guide.html),
[Compose compatibility guide](https://kotlinlang.org/docs/multiplatform/compose-compatibility-and-versioning.html),
[AGP release notes](https://developer.android.com/build/releases/agp-9-3-0-release-notes),
and [macOS runner image](https://github.com/actions/runner-images/blob/main/images/macos/macos-26-arm64-Readme.md).
The [Ubuntu runner image](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md)
supplies both configured Android SDK packages.

`:sample` owns the shared Material 3 UI, counter tests, and arm64 iOS framework.
`:androidApp` owns the Android application and its activity dependency. This
keeps the Android application plugin separate from the
[Android KMP library plugin](https://developer.android.com/kotlin/multiplatform/plugin).
The SwiftUI app uses [KMP direct Xcode integration](https://kotlinlang.org/docs/multiplatform/multiplatform-direct-integration.html)
to link the static sample framework. Gradle resolves plugins from Google,
Maven Central, and the Gradle Plugin Portal, and libraries from Google and
Maven Central.

The app, UI test target and Kotlin/Native sample framework target iOS 17.5.
This is the chosen project minimum, based on the oldest successfully tested
Simulator runtime; iOS versions below 17.5 are out of scope. The prebuilt
Skiko Simulator ICU object still has an 18.5 minimum-version marker. See the
[iOS spike](spikes/ios-liquidglass.md) for historical evidence, the warning
and the distinction between build settings and runtime coverage.

## Android

```sh
./gradlew --version
./gradlew :androidApp:assembleDebug :androidApp:checkDebugAarMetadata :sample:testAndroidHostTest :adaptiveglass-core:testAndroidHostTest
./gradlew :androidApp:dependencies --configuration debugRuntimeClasspath
```

On Windows, use `gradlew.bat`. The APK is under
`androidApp/build/outputs/apk/debug/`. To run the sample, open the repository in
Android Studio and run the `androidApp` configuration on an emulator running
API 24 or later. The Android host opens the [glass spike](spikes/android-liquidglass.md).
Choose **Original counter**, then tap **Increment** to exercise the G0.1 baseline.
Select **Open Showcase** (or launch `MainActivity` with `--ez showcase true`) to
run the combined Material 3 + glass Showcase; `androidApp/verify-showcase-emulator.py`
automates the Showcase verification sequence on a dedicated emulator. Launch
`MainActivity` with `--ez hardening-probe true` (and run
`androidApp/verify-hardening-emulator.py`) to run the fail-closed `PASS`/`FAIL`
verification gate covering screenshot pixel contrast proxies (`glyph-vs-interior`),
host-polled cold-start/recreate/re-entry panel visibility intervals (not VSYNC or
GPU presentation timing), `gfxinfo framestats`, and ART `RuntimeShader` tracing;
host unit tests for both scripts live in `androidApp/test_verify_*.py`.
Select **Try glass controls** in the Android or iOS probe to exercise the two library controls.
Launch `MainActivity` with `--ez toolbar-fab-probe true` to open the independent
`GlassToolbar` / `GlassFloatingActionButton` probe. On a dedicated booted AVD
run:

```sh
python androidApp/verify-toolbar-fab-emulator.py --serial emulator-5556 \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk --evidence ../evidence/rin49-api35
python3 -m unittest discover -s androidApp -p 'test_verify_*.py' -v
```

The probe script is fail-closed and records screenshots, UI dumps, callback and
enabled-state checks, narrow/long-title and large-font checks, removal and
activity-recreation cleanup, and an ART trace containing upstream RuntimeShader
creation on API 33+. Only run it against an explicitly selected dedicated
emulator; it changes the emulator's temporary font scale and restores it.

For the combined G2.3 regression scenario (all G2 controls, passive container
members, remove/restore cycles, baseline comparison and stress performance),
launch `MainActivity` with `--ez g2-regression-probe true` (optional
`--ez g2-baseline true`, `--ez g2-stress true`) and run:

```sh
python androidApp/verify-g2-regression.py --serial <device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence ../evidence/rin-51/<target> --perf-rounds 3 --perf-seconds 8
```

Use `--skip-perf` for functional-only emulator targets. Pass
`--remediation-only` for the targeted post-review checks (unconditional raw
disabled callbacks, precise stress focus/scroll, animator-scale scope) instead
of the full combined run. The probe and script temporarily change font scale
and animator scales and restore them. The combined probe is also selected on
iOS with `--g2-regression-probe`; its `G2RegressionTests` are part of the
Simulator CI selection. See
[G2.3 regression](g2-regression.md) for the evidence and limitations.

For the RIN-95 equal-work Release diagnostics, add `--ez g2-time-driven true`
to the G2 probe launch (and `--ez g2-stress true`); this uses the same scene
with wall-clock-driven phase, layout and backdrop-shift transitions instead
of the RIN-51 frame-count loop. Build `:androidApp:assembleRelease`, sign the
unsigned APK locally for installation only, then run the measurement script
against a dedicated physical device:

```sh
python androidApp/benchmark-g2-release.py --serial <device> \
  --apk <locally-signed-release.apk> --evidence <output-dir> \
  --rounds 3 --seconds 8 --precondition-seconds 30 --build-type release \
  --apk-source-commit <commit-that-built-the-apk>
```

The script locks the dedicated device to portrait for the run, restores its
rotation settings afterwards and verifies that all required glass rects were
placed. See [RIN-95 performance](rin-95-performance.md) for the method, the
recorded physical API 34 Release before/after data, the approved 0.85 internal
AGSL render scale, visual comparison and limitations. Do not compare the
frame-driven Debug RIN-51 numbers directly with these time-driven Release
numbers.

For the Android-only glass navigation bar, launch `MainActivity` with
`--ez navigation-probe true` (optional `--es navigation-layout material|floating`,
`--es navigation-host android|none|uikit` and `--ez navigation-no-backdrop true`) and run:

```sh
python androidApp/verify-navigation-probe.py --serial <device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52/<target>
```

The probe's selected destination, back stack, raw/accepted callback counters
and scroll-to-top-on-reselect policy are host-owned. The fail-closed verifier
checks semantics, insets, layout, disabled raw callbacks, recreation, large
font, rotation, host mismatch and missing-backdrop behavior. On emulators it
temporarily changes `wm size` and the gesture/three-button navigation overlay;
it temporarily changes font scale and rotation on all targets and restores
them in `finally`. See [Android glass navigation](glass-navigation-android.md)
for the contract and evidence limitations.

For the Floating increment use the dedicated verifier (same helper parsers, new
geometry/semantics/drag checks; it still launches the same probe):

```sh
python androidApp/verify-navigation-floating.py --serial <device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52-floating/<target>
```

It temporarily changes the emulator's navigation overlay and `wm size` as well as
font scale/rotation, and restores them in `finally`. The optional Material regression
reuses `verify-navigation-probe.py` without the layout extra. See
[Floating glass navigation](glass-navigation-floating.md).

The historical P2 revision verifier below reuses the same probe helpers on one existing AGSL
target. It launches `--ez navigation-mixed true` and the pre-policy
`--ez navigation-rtl true` upstream-glass scenario; keep it as the P2 evidence generator,
not as the current RTL-policy verifier:

```sh
python androidApp/verify-navigation-floating-revision.py --serial <AGSL-device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52-floating-revision
```

It records the pinned upstream RTL selection-ink/drag limitation separately from the
semantic-overlay alignment check; see the P2 revision section of
[Floating glass navigation](glass-navigation-floating.md).

The current policy verifier checks the maintainer-approved **RTL automatic FloatingMaterialFallback**
on one existing AGSL target plus a minimal LTR glass-path smoke (no full matrix rerun):

```sh
python androidApp/verify-navigation-floating-rtl-fallback.py --serial <AGSL-device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52-floating-rtl-fallback
```

Its RTL scenario launches `--ez navigation-rtl true --ez navigation-mixed true` and asserts
non-sampling fallback semantics/geometry, disabled zero raw, enabled click/reselect and
no-commit horizontal drags; its LTR smoke asserts real GlassOverlay semantics, AGSL backdrop
sampling and one real lens drag commit. It distinguishes RTL fallback support from the still
unsupported native upstream glass RTL.

## iOS

```sh
export DEVELOPER_DIR=/Applications/Xcode_26.4.1.app/Contents/Developer
./gradlew :sample:linkDebugFrameworkIosSimulatorArm64
xcodebuild -project iosApp/AdaptiveGlass.xcodeproj -scheme AdaptiveGlass \
  -configuration Debug -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath iosApp/build CODE_SIGNING_ALLOWED=NO build
```

For interactive development, open the project in Xcode, select the
`AdaptiveGlass` scheme and an arm64 iOS Simulator, then run the app. Configure
an iOS Simulator runtime in Xcode if one is missing.

[GitHub Actions](https://github.com/RinnMoe/AdaptiveGlass/actions) runs the
Android debug build and counter tests. The [Android spike](spikes/android-liquidglass.md)
records emulator coverage on API 24, 32 and 35, upstream shader/fallback
behavior and the limits of emulator evidence.

The Apple jobs build the arm64 Simulator and device apps, run Simulator UI
tests (including `--showcase` via `ShowcaseTests`,
`--toolbar-fab-probe` via `ToolbarFabTests`, and
`--g2-regression-probe` via `G2RegressionTests` on iOS 26.4; the legacy 17.5
runtime runs `ToolbarFabTests.testToolbarFab` and
`G2RegressionTests.testG2Regression`),
and collect screenshots, logs, and the unsigned device build. Routine Apple
builds, complete ABI checks, and Simulator tests now run on the maintainer's
cloud virtual Mac (Grok Build); the GitHub Actions `macos-26` jobs in
`ci.yml`, `distribution.yml`, and `release-dry-run.yml` are gated behind
manual `workflow_dispatch` only, while `push`/`pull_request` automatically
run Ubuntu Android jobs. The Simulator
script defaults to `17.5` in CI when `LEGACY_RUNTIME` is unset, or can be run
with `LEGACY_RUNTIME=17.5`, `18.5`, or `none`. An explicitly requested runtime
must be available and its tests must pass; routine runs may lack a legacy runtime.
Use the run logs to identify the actual runner, SDK, Simulator runtime and
commit. The [iOS spike](spikes/ios-liquidglass.md) records historical runtime
coverage and the status of device, cross-layer sampling, and compatibility
checks. Physical-device acceptance is still pending. The named runner images
and Android SDK package revisions can change.

The independent Apple native navigation probe selects
`--native-navigation-probe` and is covered by
`AppleNavigationHostTests` in the iOS 26 `simulator-light` pass and in the
explicit iOS 17.5 legacy selection. See
[Apple native navigation host](apple-native-navigation-host.md) for the
UIKit-host ownership contract, system-version behavior, limitations and
reproduction steps.

## Android upstream

[LiquidGlass v1.0.0](https://github.com/shayann07/liquidglass/releases/tag/v1.0.0)
uses Kotlin 2.4.21, CMP 1.12.2, AGP 9.3.2, Gradle 9.8.1, and Android
compile/target/min SDK 37.1/37/24 in its
[tagged build](https://github.com/shayann07/liquidglass/blob/v1.0.0/gradle/libs.versions.toml).

Maven Central publishes `dev.shayxo.liquidglass:liquidglass:1.0.0` and
`dev.shayxo.liquidglass:liquidglass-material3:1.0.0`. Gradle Module Metadata
selects the corresponding `-android` AAR variants. Both declare Kotlin stdlib
2.4.21 and, on their runtime variants, Compose runtime, foundation, and UI
1.12.2. The Material 3 variant additionally declares the core artifact, CMP
Material 3 1.9.0, and NavigationEvent Compose 1.1.0. See the published
[core POM, module metadata, and AAR](https://repo.maven.apache.org/maven2/dev/shayxo/liquidglass/liquidglass-android/1.0.0/)
and [Material 3 files](https://repo.maven.apache.org/maven2/dev/shayxo/liquidglass/liquidglass-material3-android/1.0.0/).

The AARs declare min SDK 24 in their manifests, use Java 11 class files,
and record a compile SDK floor of 37.0, extension 0, and an AGP metadata
floor of 1.0.0. The latter is a metadata field and does not capture the
transitive toolchain requirements. AndroidX Compose 1.12 requires API 37 at
compile time and AGP 9 per
[Android's Compose setup guide](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler).
In a temporary checkout, adding the Material 3 artifact to the Android host
resolved both published Android variants without unresolved dependencies.
`:androidApp:checkDebugAarMetadata` passed on the selected baseline.
The formal core and Material 3 modules own their respective Android dependencies.
The Android probe also imports upstream controls directly to preserve G0 comparisons.

Upstream declares [Apache-2.0](https://github.com/shayann07/liquidglass/blob/v1.0.0/LICENSE)
and its [NOTICE](https://github.com/shayann07/liquidglass/blob/v1.0.0/NOTICE)
contains Shayan's copyright and upstream acknowledgments. The Android APK
includes both upstream files from the core AAR under `assets/licenses/liquidglass/`.

## Local Maven and external consumer

The checked-in preview version is `0.1.0` for both formal modules. That
version is published to Maven Central. The commands below still use a
filesystem Maven repository for isolated local verification, with a copied
consumer and a separate Gradle user home. Start with an empty scratch
directory.

```sh
scratch=$(mktemp -d)
export ORG_GRADLE_PROJECT_distributionRepository="$scratch/maven"
export GRADLE_USER_HOME="$scratch/producer-gradle"
./gradlew :adaptiveglass-core:publishKotlinMultiplatformPublicationToDistributionRepository \
  :adaptiveglass-core:publishAndroidPublicationToDistributionRepository \
  :adaptiveglass-material3:publishKotlinMultiplatformPublicationToDistributionRepository \
  :adaptiveglass-material3:publishAndroidPublicationToDistributionRepository
python3 ci/audit-publication.py "$ORG_GRADLE_PROJECT_distributionRepository" "$PWD" android
git archive HEAD experiments/distribution-consumer | tar -x -C "$scratch"
(
  cd "$scratch/experiments/distribution-consumer"
  export GRADLE_USER_HOME="$scratch/consumer-gradle"
  ./gradlew :androidApp:checkDebugAarMetadata :androidApp:assembleDebug
  ./gradlew :androidApp:dependencies --configuration debugRuntimeClasspath
)
```

On Apple silicon use `publishAllPublicationsToDistributionRepository` for both
modules, pass `apple` to the audit script and run
`bash iosApp/ci/verify.sh "$scratch/ios-evidence"` from the copied consumer.
The copied consumer uses only the material3 AdaptiveGlass coordinate. Its retained
`DistributionTests` cover the original glass controls, callback replacement, theme changes
and view recreation; the original `test_on`/`test_runtime` gate and its factory/release
log assertions are preserved in External Distribution CI. The RIN-54 runner **adds**
the targeted `ConsumerNavigationTests` after that original gate on both the iOS 26 and
17.5 Simulators, and still links the unsigned device build. It checks the archive platform,
iOS 17.5 minimum, weak import and
single linked factory symbol. On Windows, use the copied consumer's
`androidApp/verify-emulator.ps1` with its APK and a dedicated booted AVD.
See [G0 distribution](spikes/distribution.md)
for historical evidence and the repository mirror diagnosis.

Both builds accept an optional `-PcentralRepositoryUrl` or
`ORG_GRADLE_PROJECT_centralRepositoryUrl`. The Linux Sample and distribution jobs
use the G0 Google Cloud Maven Central mirror. Direct Central remains the
default elsewhere.

### Independent navigation consumer

The copied consumer also contains RIN-54's dual-platform navigation examples.
Keep the same isolated publication above, then run its Android host tests and
launch the navigation demo with the documented extras; the copied
`androidApp/verify-navigation-emulator.py` is the targeted Android verifier:

```sh
(
  cd "$scratch/experiments/distribution-consumer"
  export GRADLE_USER_HOME="$scratch/consumer-gradle"
  ./gradlew :shared:testAndroidHostTest :androidApp:checkDebugAarMetadata :androidApp:assembleDebug
)
python experiments/distribution-consumer/androidApp/verify-navigation-emulator.py \
  --serial <device-or-emulator> \
  --apk "$scratch/experiments/distribution-consumer/androidApp/build/outputs/apk/debug/androidApp-debug.apk" \
  --evidence docs/evidence/rin-54/<android-target>
```

The existing distribution experiment's Apple verifier keeps the original independent
consumer glass-control gate (`DistributionTests`, including factory/release log checks
and light/dark appearance) and incrementally runs the new `ConsumerNavigationTests`
on the iOS 26.4.1 and 17.5 Simulators; it also keeps the unsigned arm64 device
compile/link checks. The two gates share the same isolated publication/build in one
Apple job. The copied consumer uses `--consumer-navigation` to mount the native UIKit host + Compose
screens, and `--consumer-navigation-persist` / `--consumer-navigation-restore`
only for its sample-level relaunch test. See
[the consumer navigation guide](consumer-navigation-integration.md) for state
ownership, fallback and known CMP 1.12.2 limitations.

## Public ABI

On Apple silicon with the Android SDK installed, run:

```sh
python3 ci/check-public-api.py check
python3 ci/check-public-api.py self-test
./gradlew :adaptiveglass-core:checkKotlinAbi :adaptiveglass-material3:checkKotlinAbi
```

The pinned Kotlin Gradle plugin compares the Android and both arm64 KLIB
public ABI dumps. Use `updateKotlinAbi` on both modules for an intentional API
change, review the resulting `api/` diffs, then update the reviewed digest
manifest and API inventory as described in
[public API and ABI freeze](public-api-freeze.md). CI also adds a temporary
public declaration, requires the ABI check to reject it and restores the
source. These are frozen preview baselines, not a `1.0.0` stability
promise.

## Signed release dry-run and compliance

The checked-in version is the single `adaptiveglassVersion` property in
`gradle.properties` (currently the published `0.1.0` preview).
Local and CI signed-publication rehearsals use only a filesystem Maven
repository and throwaway test keys:

```sh
python3 ci/check-release-policy.py classify 0.1.0
python3 -m unittest discover -s ci -p 'test_*.py' -v
scratch="$(mktemp -d)"
python3 ci/release-dry-run.py --mode dry-run --targets android \
  --repository "$scratch/maven" --evidence "$scratch/evidence"
python3 ci/audit-publication.py "$scratch/maven" "$PWD" android
```

Use `--targets all` on Apple silicon. For two-build payload reproducibility,
publish to two empty directories and run
`python3 ci/verify-reproducible-publication.py maven-a maven-b`. Staging with
a maintainer-supplied real key, SemVer/ABI rules, evidence format and the
strict no-upload boundary are documented in
[release engineering](release-engineering.md). External credentials and
maintainer decisions are listed in
[release credentials](release-credentials.md).
