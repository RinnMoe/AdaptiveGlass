# Compatibility matrix and minimum platform requirements

This is the release-engineering compatibility reference for AdaptiveGlass. It
separates the pinned producer/consumer baseline from combinations that were
not tested; the latter are not claims of support. Detailed feature contracts
and their original evidence remain in the linked component documents and
`docs/evidence/`.

## Coordinates and identity

| Item | Value |
| --- | --- |
| GitHub repository | `RinnMoe/AdaptiveGlass` |
| Maven group / Kotlin root package | `moe.rinn.adaptiveglass` |
| Modules | `adaptiveglass-core`, `adaptiveglass-material3` |
| Current checked-in candidate | `0.1.0` (preview candidate, not published) |
| License | Apache-2.0; upstream notices are preserved verbatim |
| Public release status | Not tagged, not released, not uploaded to Maven Central |
| How to resolve today | Local filesystem Maven, composite/source dependency, or a private Maven repository |

The Maven group is syntactically valid under the `rinn.moe` reverse-domain
namespace. DNS delegation and the Central Portal account are external facts.
Ownership and publishing permission remain a maintainer prerequisite; see
[release credentials and decisions](release-credentials.md).

## Tested producer/consumer baseline

These are pinned—not a range of supported upgrades. The consumer in
`experiments/distribution-consumer` uses its own copy of the same toolchain,
resolves through an isolated filesystem Maven repository and does not use
project dependencies.

| Component | Pinned / tested value |
| --- | --- |
| Kotlin, KMP plugin, Compose compiler | `2.4.21` |
| Compose Multiplatform | `1.12.2` |
| Official Compose Multiplatform Material 3 | `1.9.0` |
| Android Gradle Plugin | `9.3.1` |
| Gradle Wrapper | `9.5.0`, with pinned distribution SHA-256 |
| CI JDK | Temurin `21.0.13.1+2` (`21.0.13+100000002.0.LTS`); JDK 21 toolchain |
| Android compile / target / min SDK | `37` / `37` / `24` |
| Android SDK packages | `platforms;android-37.0`, `build-tools;36.0.0` |
| Android AAR metadata | `minCompileSdk=37`, `minCompileMinorSdk=0`, `minCompileSdkExtension=0`, `coreLibraryDesugaringEnabled=false` |
| Android upstream | `dev.shayxo.liquidglass:liquidglass-android:1.0.0` and `liquidglass-material3-android:1.0.0` |
| Apple CI | `macos-26` arm64, Xcode `26.4.1`, iOS/Simulator SDK `26.4` |
| iOS deployment target and Maven KLIB architecture | `17.5`, `arm64` only (`iosArm64` device and `iosSimulatorArm64`) |
| Apple ABI in the Maven publication | Static Kotlin/Native frameworks; Swift factory archive is embedded in cinterop KLIB |

Android consumers should compile with SDK 37 and AGP 9.x; older AGP is not
validated even though the AAR metadata's legacy AGP floor is 1.0.0. A
consumer with a higher `minSdk` or higher deployment target is expected to be
compatible but is not part of the test matrix. A lower Android
`minSdk`/compile SDK or lower iOS deployment target is unsupported.

## Android runtime matrix

| OS / host | `GlassMaterial` | Runtime path | Evidence scope |
| --- | --- | --- | --- |
| API 24–32 (`AndroidBackdrop`) | `AndroidVisualFallback` | Upstream LiquidGlass non-sampling visual fallback; touch, semantics, enabled/disabled and light/dark remain available | Emulator evidence at API 24/32 in RIN-49/50/51/67; RIN-54 external consumer also ran at API 24 with the same behavior |
| API 33+, including compiled target 37 (`AndroidBackdrop`) | `AndroidAgsl` | Upstream LiquidGlass `RuntimeShader`/`RenderEffect` on the supplied Compose backdrop | Emulator API 33/35 plus physical API 34 external consumer evidence (RIN-54/67); exact per-OEM GPU behavior and performance are not exhaustively verified |
| API < 24 | `Unavailable` | Unsupported; `minSdk 24` rejects installation/merge for lower floors | Out of scope |
| `GlassHost.None` or mismatched host | `Unavailable` or component-defined non-glass fallback | No AGSL/UIGlass sampling claimed; callers must provide matching host | Unit tests and per-component host-mismatch checks |

`GlassHost.AndroidBackdrop` must wrap drawable content and controls in a
`GlassBackdrop`/`GlassControlsBackdrop`/`GlassContainer` host as required by
the component contract. Android API level determines the declared path, not
the completion of the first rendered frame. `GlassNavigationBar` is
`adaptiveglass-material3` Android-only; `Floating` uses upstream
`GlassTabBar` on LTR AGSL and automatically falls back to non-glass Material
on RTL (`FloatingMaterialFallback`). This is not upstream native RTL glass
support. See [Android navigation](glass-navigation-android.md) and
[Floating navigation](glass-navigation-floating.md).

## Apple runtime matrix

| OS / host | `GlassMaterial` | Runtime path | Evidence scope |
| --- | --- | --- | --- |
| iOS 26+ (`UIKitOverlay`) | `AppleLiquidGlass` | `UIGlassEffect(style: .regular)` with interactive behavior through `AGGlassEffectFactory`; weak-linked UIKit class | iOS 26.4.1 arm64 Simulator (iPhone 17 in RIN-54); unsigned arm64 device build compiled/linked only |
| iOS 17.5–25 (`UIKitOverlay`) | `AppleSystemMaterial` | `UIBlurEffect(style: .systemMaterial)` through the same factory | iOS 17.5 arm64 Simulator (iPhone 13 in RIN-54) and historical 18.5 Simulator evidence; iOS 19–25 Simulator/device rows not exhaustively run |
| iOS < 17.5 | `Unavailable` | Unsupported deployment target; `minos 17.5` and app deployment target 17.5 | Out of scope |
| `GlassHost.None` or mismatched host | `Unavailable`/component fallback | No native glass guarantee | Unit tests and per-component host-mismatch checks |

The core cinterop in the Maven publication embeds a static Swift availability factory
(`libAdaptiveGlassEffect.a`) per arm64 target. The shared modules publish
`iosArm64` and `iosSimulatorArm64`; x86_64 Simulator, arm64e-specific slices
and dynamic Kotlin/Native frameworks are not distributed. UIKit owns native
navigation; CMP owns content only. `AppleNativeNavigationHost` and
`ConsumerNativeNavigationHost` are sample/consumer-level integration
contracts, not a stable library API. The CMP `1.12.2` composition-local
`remember` and remount limitations documented in
[consumer navigation integration](consumer-navigation-integration.md) still
apply.

**Explicitly not tested:** physical iPhone/iPad execution, iOS 18–25 runtime
coverage beyond historical 18.5 simulation, Mac Catalyst/visionOS/tvOS,
watchOS, x86_64 Simulator, dynamic frameworks, SwiftPM-only/pure-Swift
consumers, JVM desktop/JS/Wasm targets, arbitrary/unbounded content slots,
full TalkBack/VoiceOver traversal, Reduce Motion/Transparency, long-duration
performance/soak and guaranteed dynamic-background contrast. Android
physical testing is limited to the recorded RIN-54 consumer device and the
RIN-95 API 34 performance device, not every OEM/GPU. The five `0.1.0`
preview waivers remain known limitations; see
[release-notes-0.1.0.md](release-notes-0.1.0.md).
The Simulator ICU `18.5` minimum-version linker warning on the iOS 17.5 build
remains documented in [development](development.md) and the iOS spike.

## Dependency compatibility and metadata floors

The generated Maven POMs and Gradle Module Metadata declare:

- `adaptiveglass-core`: Kotlin stdlib `2.4.21`, Compose runtime `1.12.2`,
  Compose UI `1.12.2`; Android variant adds
  `liquidglass-android:1.0.0` or the equivalent platform selection.
- `adaptiveglass-material3`: `adaptiveglass-core` at the same AdaptiveGlass
  version, Kotlin stdlib `2.4.21`, Compose foundation `1.12.2`; Android
  variant adds Compose Material 3 `1.9.0` and LiquidGlass Material 3 `1.0.0`.
- Android manifests and AAR metadata express `minSdk 24` and `minCompileSdk
  37`; iOS native archives express `minos 17.5`, arm64 and weak
  `UIGlassEffect`.

Transitive Android resolution in the tested consumer selects AndroidX Compose
`1.12.1` and AndroidX Material 3 `1.4.0` through the JetBrains Compose
coordinates; this is resolved dependency evidence, not an invitation to mix
arbitrary Material 3 or Compose versions. Other Kotlin/AGP/Gradle/CMP versions
(for example Kotlin `2.4.x` patches, AGP `9.3.2+`, Gradle `9.8.x`, which
upstream itself uses) are not verified for the tested matrix columns and must
be qualified separately before being added to the matrix.

## Reproducing compatibility checks

Automatic GitHub Actions workflows run the Ubuntu Android jobs on `push` and
`pull_request`; Apple/macOS jobs are run on the maintainer's cloud virtual Mac
(Grok Build) and remain available on GitHub Actions via manual
`workflow_dispatch` only:

- `Build samples` (`ci.yml`): automatic Android build/unit tests on Ubuntu;
  arm64 Simulator/Device builds and compiled public-ABI checks via Grok Build
  Mac (or manual `workflow_dispatch` on `macos-26`).
- `External distribution experiment` (`distribution.yml`): automatic clean
  isolated filesystem Maven publication and Android consumer on Ubuntu; Apple
  consumer and Simulator UI tests via Grok Build Mac (or manual
  `workflow_dispatch`).
- `Signed release dry run` (`release-dry-run.yml`): automatic local-only
  signed publication with throwaway keys, signature/audit checks and byte
  comparison of two clean builds on Ubuntu; macOS all-variants dry-run via
  Grok Build Mac (or manual `workflow_dispatch`). It does not claim cross-OS
  byte identity and never uploads to a remote repository.

See [release engineering](release-engineering.md) for commands, artifact
audits and credential prerequisites.
