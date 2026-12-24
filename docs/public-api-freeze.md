# Public API and ABI freeze (G4.1)

This document records the public surface frozen for the current AdaptiveGlass
development line. The **machine-readable authority** is the reviewed set of
four Kotlin ABI dumps under `adaptiveglass-core/api/` and
`adaptiveglass-material3/api/`; their frozen SHA-256 digests live in
`ci/public-api-freeze.json`. This page is the human-readable inventory and
change procedure.

The freeze means that an accidental public binary change fails CI. It does
**not** turn the current `0.0.0-rin67.1` development candidate into a stable
`1.0.0` API. Most UI entry points remain annotated
`@ExperimentalAdaptiveGlassApi`, and no public release has been made.

## Baseline and toolchain

- Baseline commit: `1803438b030e4b294f79964a13cfe716cf33ee18`.
- Kotlin/KMP/Compose compiler: `2.4.21`; both modules retain
  `explicitApi()` and `abiValidation { keepLocallyUnsupportedTargets = false }`.
- Public API dumps:
  - `adaptiveglass-core`: Android/JVM and combined `iosArm64` +
    `iosSimulatorArm64` KLIB ABI.
  - `adaptiveglass-material3`: Android/JVM and combined `iosArm64` +
    `iosSimulatorArm64` KLIB ABI.
- Frozen files and digests:

| Module | Platform | File | SHA-256 |
| --- | --- | --- | --- |
| core | Android/JVM | `adaptiveglass-core/api/android/adaptiveglass-core.api` | `0769acdc2e0d136a40d3ff6389a79c3858ec33984ddcc39efbabb078859ab49d` |
| core | Apple arm64 KLIB | `adaptiveglass-core/api/adaptiveglass-core.klib.api` | `ca227f66a7bba0b77400bbe91352618a56c54c070b664658c5b93924ff491b1e` |
| material3 | Android/JVM | `adaptiveglass-material3/api/android/adaptiveglass-material3.api` | `e3722fe4cd62cb5970ad707f4081bf86af39a555d8a9c8c992b5c9bb4fea9160` |
| material3 | Apple arm64 KLIB | `adaptiveglass-material3/api/adaptiveglass-material3.klib.api` | `b5cc2c4e8421e5f6167b237fa8fef656fc5e64bbab594fe87527d744cec97642` |

No API dump or library source was changed in RIN-55. The freeze pins the
already reviewed Android/iOS surface after RIN-54.

## Public surface inventory

### `moe.rinn.adaptiveglass:adaptiveglass-core`

Common, unannotated:

- `ExperimentalAdaptiveGlassApi` — `@RequiresOptIn(level = WARNING)` binary
  marker annotation.
- `GlassHost` — `None`, `AndroidBackdrop`, `UIKitOverlay`.
- `GlassMaterial` — `AndroidAgsl`, `AppleLiquidGlass`,
  `AppleSystemMaterial`, `AndroidVisualFallback`, `Unavailable`.
- `platformGlassMaterial(): GlassMaterial`.
- `glassMaterialFor(host: GlassHost): GlassMaterial`.
- `@Composable GlassBackdrop(background: Color, dark: Boolean, content: @Composable () -> Unit)`.

iOS-only (`iosMain`, experimental; present in the arm64 KLIB):

- `moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView(): UIVisualEffectView`.
- `moe.rinn.adaptiveglass.uikit.createUIKitGlassContainerView(spacing: Dp): UIVisualEffectView?`.

### `moe.rinn.adaptiveglass:adaptiveglass-material3`

Common Compose UI (all experimental):

- `GlassButton(label, onClick, modifier, enabled, icon)`.
- `GlassIconButton(icon, contentDescription, onClick, modifier, enabled)`.
- `GlassFloatingActionButton(icon, contentDescription, onClick, modifier, enabled)`.
- `GlassToolbar(title, modifier, navigation, actions, enabled)` and
  `GlassToolbarAction(icon, contentDescription, onClick)`.
- `GlassIcon` — `Add`, `Back`, `Drop`.
- `GlassControlsBackdrop(background, dark, content)`.
- `GlassSurface(host, modifier)`.
- `GlassContainer(host, modifier, spacing, content)`.

Android-only (`androidMain`, all experimental; intentionally absent from the
Apple KLIB and common metadata):

- `GlassNavigationBar(host, items, modifier, windowInsets)` — Material default.
- `GlassNavigationBar(host, items, layout, modifier, windowInsets)` —
  additive `GlassNavigationLayout` overload.
- `GlassNavigationItem(icon, label, contentDescription, selected, enabled, onClick)`.
- `GlassNavigationLayout` — `Material`, `Floating`.

Platform-host navigation (UIKit `UITabBarController`/`UINavigationController`
and `AppleNativeNavigationHost` in the sample/consumer) is not a public
library API. See [Apple native navigation host](apple-native-navigation-host.md)
and [consumer integration](consumer-navigation-integration.md).

Kotlin compiler-generated members (for example `ComposableSingletons`,
`$stable`, synthetic default constructors and `EnumEntries` accessors) are
recorded by the Kotlin ABI dumps because they are part of binary linkage. The
experimental marker remains `WARNING`, even though the ABI itself is checked
exactly.

## Gate and negative evidence

1. **Compiled ABI baseline.** On macOS with the pinned Android SDK:

   ```sh
   ./gradlew :adaptiveglass-core:checkKotlinAbi :adaptiveglass-material3:checkKotlinAbi
   ```

   This runs Kotlin Gradle Plugin ABI validation against all checked-in
   Android and arm64 Apple dumps. It executes in the Simulator job of Build
   samples.
2. **Frozen baseline manifest.** `python ci/check-public-api.py check` scans
   every `*.api` file under both modules' `api/` trees (including any
   `*.klib.api`) and requires the exact four reviewed paths—no missing or
   extra dumps. Each file must be non-empty, use a valid ABI dump format and
   match the reviewed SHA-256 manifest (line endings normalized to LF before
   hashing so checkout autocrlf settings do not change the digest).
3. **Manifest negative tests.** `python ci/check-public-api.py self-test`
   materializes all four valid baselines in a temporary tree, proves the clean
   tree verifies, then mutates one dump at a time in three ways (append,
   remove last declaration, alter trailing text). For all 12 cases it requires
   the failure to name exactly that path with `public ABI drift against frozen
   digest` and no `missing` error, restoring the clean baseline after each
   case. This secondary check does not replace compiled ABI validation.
4. **Compiled negative drift test.** CI injects an unrecorded public function
   into `GlassMaterial.kt` and `GlassSurface.kt`, runs both
   `checkKotlinAbi` tasks with `--continue`, requires a non-zero result and
   checks the module failure text and both fake declaration names, then
   restores the source in a trap. This proves that a real public ABI change
   cannot pass merely by keeping stale baseline files.
5. Local release-engineering tests exercise SemVer policy, freeze mutations
   and reproducibility comparisons.

The baseline is exact-match, not a semantic-versioning "newer library is
backwards compatible" calculator. Compatibility direction and version
increments are governed by [release engineering](release-engineering.md).

## Intentional API change procedure

An intentional change is never made by editing a digest or deleting a gate:

1. Confirm the API is required by an accepted task and supported on each
   target. Keep ordinary Material 3 and native navigation outside the
   wrapper surface.
2. Change source, tests and API documentation together. Record whether the
   binary change is `none`, `compatible` (additive) or `breaking`.
3. Run the appropriate `updateKotlinAbi` tasks on macOS, review the complete
   `.api` and `.klib.api` diffs, and commit those exact generated files. Do not
   hand-edit generated dumps.
4. Update `ci/public-api-freeze.json` digests in a separate, explicit part of
   the same reviewed change; update this inventory and run
   `python ci/check-public-api.py check` plus `self-test`.
5. Apply `python ci/check-release-policy.py bump <base> <candidate> --abi <change>`
   and document migration notes for any break. Under `0.x`, preview minor
   bumps may break with notes; patch/prerelease fixes must not break.
   Breaking changes on a stable line require a major bump; public additions
   on a stable line require at least a minor bump.

There is no in-place binary compatibility guarantee before `1.0.0`. Consumers
of the development candidate should pin the exact version.
