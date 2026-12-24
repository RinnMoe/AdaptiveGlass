# AdaptiveGlass `0.1.0` Preview Readiness

> **Historical G1 record.** This file is retained as the earlier preview-readiness
> note. Its API inventory and `0.0.0-rin67.1` consumer coordinates are not the
> current publication docs. Use [public API and ABI freeze](public-api-freeze.md),
> [compatibility matrix](compatibility-matrix.md),
> [0.1.0 Release Notes draft](release-notes-0.1.0.md) and
> [0.1.0 publication prep](0.1.0-publication-prep.md) for the current preview
> candidate. No `0.1.0` or `1.0.0` artifact has been released, tagged or
> published.

This document prepares the `0.1.0` preview acceptance package for AdaptiveGlass (RIN-48 / G1.4, updated in RIN-67 / G1.5 hardening).
**Status:** Development candidate `0.0.0-rin67.1` only. `0.1.0` has **not** been released, tagged, or published to Maven Central; publishing requires explicit maintainer authorization and `moe.rinn` namespace verification.

`adaptiveglass-material3` APIs and the iOS-only `createUIKitGlassEffectView()` extension carry `@ExperimentalAdaptiveGlassApi` (`RequiresOptIn.Level.WARNING`). `adaptiveglass-core`'s common capability queries (`GlassHost`, `GlassMaterial`, `platformGlassMaterial`, `glassMaterialFor`) and `GlassBackdrop` are unannotated. **Regardless of annotation, no stable binary or source ABI is promised prior to `1.0.0`.**

---

## 1. Public API Inventory

### `moe.rinn.adaptiveglass:adaptiveglass-core`

- `moe.rinn.adaptiveglass.ExperimentalAdaptiveGlassApi` (`@RequiresOptIn(WARNING)`)
- `moe.rinn.adaptiveglass.GlassHost` (`enum`: `None`, `AndroidBackdrop`, `UIKitOverlay` — unannotated)
- `moe.rinn.adaptiveglass.GlassMaterial` (`enum`: `AndroidAgsl`, `AppleLiquidGlass`, `AppleSystemMaterial`, `AndroidVisualFallback`, `Unavailable` — unannotated)
- `moe.rinn.adaptiveglass.platformGlassMaterial(): GlassMaterial` *(unannotated)*
- `moe.rinn.adaptiveglass.glassMaterialFor(host: GlassHost): GlassMaterial` *(unannotated)*
- `@Composable moe.rinn.adaptiveglass.GlassBackdrop(background: Color, dark: Boolean, content: @Composable () -> Unit)` *(unannotated)*
- *(iOS-only)* `@ExperimentalAdaptiveGlassApi moe.rinn.adaptiveglass.uikit.createUIKitGlassEffectView(): UIVisualEffectView`

### `moe.rinn.adaptiveglass:adaptiveglass-material3`

- `moe.rinn.adaptiveglass.material3.GlassIcon` (`@ExperimentalAdaptiveGlassApi`, `enum`: `Add`, `Drop`)
- `@ExperimentalAdaptiveGlassApi @Composable GlassControlsBackdrop(background: Color, dark: Boolean, content: @Composable () -> Unit)`
- `@ExperimentalAdaptiveGlassApi @Composable GlassButton(label: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, icon: GlassIcon? = null)`
- `@ExperimentalAdaptiveGlassApi @Composable GlassIconButton(icon: GlassIcon, contentDescription: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true)`
- `@ExperimentalAdaptiveGlassApi @Composable GlassSurface(host: GlassHost, modifier: Modifier = Modifier)`

Ordinary UI (`Button`, `Card`, `Text`, `Surface`, etc.) is used directly from official Compose Material 3 (`org.jetbrains.compose.material3:material3`), not wrapped by AdaptiveGlass.

---

## 2. Minimal Integration Example

Add only the `adaptiveglass-material3` coordinate in `commonMain` (it transitively provides `adaptiveglass-core` and Android `liquidglass` dependencies via Gradle Module Metadata).

> **Note on coordinates and repository:** `0.1.0` is **not** published on Maven Central yet. The verified external consumer uses the fixed internal development candidate `0.0.0-rin67.1` resolved from a local filesystem Maven repository (`distributionRepository`, configured via `exclusiveContent` in `experiments/distribution-consumer/settings.gradle.kts`).

```kotlin
// settings.gradle.kts (isolated local verification repository)
// exclusiveContent { forRepository { maven { url = uri(distributionRepository); metadataSources { gradleMetadata() } } }; filter { includeGroup("moe.rinn.adaptiveglass") } }

commonMain.dependencies {
    implementation("moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin67.1")
    implementation(compose.material3)
}
```

Combine stock Material 3 controls with local glass controls and a passive `GlassSurface` inside one `GlassControlsBackdrop`:

```kotlin
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import moe.rinn.adaptiveglass.*
import moe.rinn.adaptiveglass.material3.*

@OptIn(ExperimentalAdaptiveGlassApi::class)
@Composable
fun GlassDemo(host: GlassHost, dark: Boolean) {
    var count by remember { mutableIntStateOf(0) }

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Material: ${glassMaterialFor(host)}")
        GlassControlsBackdrop(background = MaterialTheme.colorScheme.surface, dark = dark) {
            Box(Modifier.fillMaxWidth().height(184.dp)) {
                Canvas(Modifier.matchParentSize()) { /* draw background behind glass */ }
                GlassSurface(
                    host = host,
                    modifier = Modifier.align(Alignment.TopCenter).padding(top = 16.dp).size(168.dp, 64.dp),
                )
                Row(
                    modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = 16.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    GlassButton("Collect", onClick = { count++ }, icon = GlassIcon.Drop)
                    GlassIconButton(GlassIcon.Add, "Quick add", onClick = { count++ })
                }
            }
        }
        Button(onClick = { count++ }) { Text("Stock Material 3 ($count)") }
    }
}
```

Pass `GlassHost.AndroidBackdrop` on Android and `GlassHost.UIKitOverlay` on iOS. Keep `GlassSurface` free of Compose foreground children inside its bounds so iOS UIKit overlay composition does not occlude Compose content.

---

## 3. Platform Support & Degradation Matrix

| Target | OS Range | `glassMaterialFor(host)` | Rendering & Behavior | Verification Status |
|---|---|---|---|---|
| Android (AGSL) | API 33+ | `AndroidAgsl` | Upstream LiquidGlass `RuntimeShader` (`RenderEffect`) over Compose backdrop inside `GlassBackdrop` / `GlassControlsBackdrop`. | Emulator verified on API 33 & API 35 (see RIN-48 evidence); physical devices unverified. |
| Android (Fallback) | API 24–32 | `AndroidVisualFallback` | Upstream non-sampling translucent gradient fallback; preserves touch/semantics and light/dark theme. | Emulator verified on API 24 & API 32; physical devices unverified. |
| Android (Unsupported) | API < 24 | `Unavailable` | Below `minSdk 24`; out of scope. | Out of scope. |
| iOS (Native Glass) | iOS 26+ | `AppleLiquidGlass` | `UIGlassEffect(style: .regular)` with `isInteractive = true` via `AGGlassEffectFactory` in UIKit overlay (`UIKitView` `placedAsOverlay = true`). | Simulator verified on iOS 26.4.1 (`iosSimulatorArm64`); device `iosArm64` linked/checked unsigned only; physical device runtime unverified. |
| iOS (System Material) | iOS 17.5 – pre-26 | `AppleSystemMaterial` | `UIBlurEffect(style: .systemMaterial)` fallback via the same weak-linked `AGGlassEffectFactory`. | Simulator verified on iOS 17.5 (and historical G0/G1.1 on 18.5); physical device runtime unverified. |
| iOS (Unsupported) | iOS < 17.5 | `Unavailable` | `GlassSurface` renders empty `Box(modifier)`; deployment target is `17.5`. | Below minimum deployment target; out of scope. |
| Mismatched / `GlassHost.None` | Any | `Unavailable` | `GlassSurface` renders empty layout box of requested bounds. | Unit-tested in `GlassMaterialTest`. |

---

## 4. Producer & Consumer Compatibility Matrix

### 4.1 Producer Toolchain (Pinned Build Baseline)

| Tool / Library | Selected Version |
|---|---|
| Kotlin / KMP / Compose Compiler | `2.4.21` |
| Compose Multiplatform | `1.12.2` |
| Compose Multiplatform Material 3 | `1.9.0` |
| Android Gradle Plugin (AGP) | `9.3.1` |
| Gradle Wrapper | `9.5.0` |
| JDK | Temurin `21.0.13.1+2` |
| Android compileSdk / targetSdk / minSdk | `37.0` / `37` / `24` (`buildTools 36.0.0`) |
| iOS Deployment Target | `17.5` (`Xcode 26.4.1`, iOS SDK `26.4`) |
| Upstream LiquidGlass | `dev.shayxo.liquidglass:liquidglass*:1.0.0` |

### 4.2 Tested Consumer Combinations

| Consumer Setup | Result | Scope |
|---|---|---|
| `experiments/distribution-consumer` using Kotlin `2.4.21`, CMP `1.12.2`, CMP Material 3 `1.9.0`, AGP `9.3.1`, Gradle `9.5.0`, JDK 21, `compileSdk 37`, `minSdk 24`, `iOS 17.5` (`isStatic = true`) consuming `moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin67.1` from isolated filesystem Maven | **Verified (Android + Apple)** | Resolves `adaptiveglass-core` and upstream Android `liquidglass` / `liquidglass-material3` `1.0.0` transitively; builds debug Android APK and static `iosArm64` / `iosSimulatorArm64` frameworks; passes emulator and iOS 26.4.1 / 17.5 Simulator UI tests. |

### 4.3 Dependency Metadata-Declared Floors (Directly Observed from Generated Artifacts)

- **Android AAR Manifest (`adaptiveglass-core-android`, `adaptiveglass-material3-android`)**: `android:minSdkVersion="24"`.
- **Android AAR Metadata (`META-INF/com/android/build/gradle/aar-metadata.properties`)**:
  - `minCompileSdk=37`, `minCompileMinorSdk=0`, `minCompileSdkExtension=0`
  - `minAndroidGradlePluginVersion=1.0.0` *(metadata field only; AGP 9.x is required in practice by AndroidX Compose `1.12.x` + API 37)*
  - `coreLibraryDesugaringEnabled=false`
- **POM & Gradle Module Metadata (`.pom` / `.module`)**:
  - `adaptiveglass-core`: `org.jetbrains.kotlin:kotlin-stdlib:2.4.21`, `org.jetbrains.compose.runtime:runtime:1.12.2`, `org.jetbrains.compose.ui:ui:1.12.2`; `-android` adds `dev.shayxo.liquidglass:liquidglass:1.0.0`.
  - `adaptiveglass-material3`: `moe.rinn.adaptiveglass:adaptiveglass-core:0.0.0-rin67.1`, `org.jetbrains.kotlin:kotlin-stdlib:2.4.21`, `org.jetbrains.compose.foundation:foundation:1.12.2`; `-android` adds `org.jetbrains.compose.material3:material3:1.9.0`, `dev.shayxo.liquidglass:liquidglass-material3:1.0.0`.
  - Transitive Android resolution on consumer `debugRuntimeClasspath`: `androidx.compose.*:1.12.1`, `androidx.compose.material3:material3:1.4.0`.
- **Apple KLIB & Binary**:
  - `iosArm64` and `iosSimulatorArm64` KLIBs carry `libAdaptiveGlassEffect.a` built with `arm64`, `minos 17.5`, single `_OBJC_CLASS_$_AGGlassEffectFactory` symbol, and `weak external` `_OBJC_CLASS_$_UIGlassEffect`.

### 4.4 Theoretically Compatible but Unverified Combinations

- Newer patch/minor releases of Kotlin (`2.4.x`+ compatible KLIB/JVM metadata), AGP `9.3.2+`, Gradle `9.8.x` (note: upstream LiquidGlass v1.0.0 itself builds with AGP `9.3.2` and Gradle `9.8.1`).
- Consumer apps using higher Android `minSdk` (`> 24`), higher `compileSdk` (`37.1+`), or newer iOS deployment targets (`> 17.5`).
- Consumer apps linking both `adaptiveglass-core` and `adaptiveglass-material3` explicitly at matching versions.

### 4.5 Known Incompatible or Out-of-Scope Combinations

- **Android `compileSdk < 37`**: Rejected directly by AAR metadata (`minCompileSdk=37`).
- **Android `AGP < 9`**: The AAR metadata field `minAndroidGradlePluginVersion=1.0.0` does not itself enforce AGP 9; however, compiling against `compileSdk 37` with AndroidX Compose `1.12.x` requires AGP 9.x in practice, and older AGP versions are unverified.
- **Android `minSdk < 24` without override**: Rejected by manifest merger (`minSdkVersion="24"`).
- **iOS `< 17.5`**: Below `minos 17.5` and deployment target; unsupported.
- **Dynamic Kotlin/Native frameworks (`isStatic = false`), SwiftPM-only consumers, pure Swift consumers without Kotlin framework, and non-Apple/non-Android targets (JVM desktop, JS, Wasm)**: Outside the validated distribution scope (no publications or cinterop verification exist for these targets).
- **Legacy prebuilt Skiko Simulator ICU note**: The Compose Multiplatform `1.12.2` Skiko Simulator `libicu.icudtl_dat.o` carries an `18.5` minimum-version marker producing an `ld` warning when linking for `iOS 17.5`; `17.5` Simulator execution has been verified to pass regardless.

---

## 5. Known Limitations & Unverified Scope

- **No physical device execution**: Neither Android nor iOS physical devices have been run; all runtime measurements are from Android emulators (x86_64 host GPU `gfxstream`) and iOS Simulators. Physical ARM64 GPU shader performance and full TalkBack/VoiceOver accessibility compliance remain pending for `RIN-68` / `RIN-51`.
- **Tested contrast & backdrop contract (RIN-67)**: Enabled `GlassButton` on Android AGSL (API 33/35) and fallback (API 24/32) uses tinted regular glass (`primary` @ `0.86f`) paired with `onPrimary`. On screenshot pixel contrast proxies (`glyph-vs-interior`), enabled `GlassButton` reached `>= 4.65:1` median (`>= 4.64:1` conservative adjacent) across the four tested themes (`default-light`, `default-dark`, `pastel-dark`, `deep-light`) and four static backdrop patterns (`stripes`, `solid-light`, `solid-dark`, `mid-gradient`), plus independent isolated consumer regression verification (details kept in Linear `RIN-67`). These pixel proxies are not full WCAG / TalkBack compliance and do not guarantee arbitrary dynamic backgrounds. Untinted `GlassIconButton` (`regular` glass + `onSurface`) and `GlassSurface` remain backdrop-dependent: dark untinted icon buttons over pure bright `solid-light` backdrops measure ~`1.69:1` on AGSL, so consumers must pair untinted dark glass with dark/mid backdrops.
- **AGSL capability vs first-frame lifecycle (RIN-67)**: `GlassMaterial.AndroidAgsl` reflects OS API level (`>= 33`), not rendered completion. Upstream `GlassRegion` records foreground content into `GlassOverlay` via `DisposableEffect` and compiles `RuntimeShader` on first draw; mount the backdrop host at initial composition. Host-polled `screencap` checks cannot rule out sub-poll transient frames or measure GPU presentation latency; in limited API 33/35 emulator verification (`0.0.0-rin67.1`, `10/10` independent cold starts per API plus recreate/re-entry checks), all polled runs reached validated glass panels (API 33 cold-start capture windows `[2232.5..3227.6, 3298.8..5082.7] ms`, API 35 `[3643.8..6480.5, 4802.0..8192.5] ms`, including host `screencap`/`logcat`/`dumpsys` overhead) without reproducing the earlier external blank-panel report (upstream root cause remains unconfirmed).
- **Deferred G2 scope (RIN-49 / RIN-50 / RIN-51)**:
  - `GlassToolbar`, `GlassFloatingActionButton`, glass containers, and morphing/blending effects are not part of G1/G1.5.
  - Full TalkBack and VoiceOver traversal, dynamic font-scaling stress, animation/gesture stress, real GPU frame pacing, and sustained memory/resource pressure remain for RIN-51.
- **iOS overlay constraint**: `GlassSurface` and controls use `UIKitView(placedAsOverlay = true)`. Arbitrary Compose foreground content inside `GlassSurface` bounds is unsupported; use `createUIKitGlassEffectView()` with UIKit subviews if native foreground children are needed.
- **Historical test observations**: Prior PR CI observed a transient `GlassProbeTests.testGlassInterop` hit-point `{-1, -1}` failure after background/reactivation and an isolated Android API 32 ANR during concurrent `am profile` tracing (tracked for RIN-51 stability review).
- **Maven Central namespace**: `moe.rinn` ownership/TXT verification and Sonatype Central Portal credentials remain a maintainer prerequisite before publishing `0.1.0`.

---

## 6. Fixed-Version Artifact Verification Record

- **Candidate coordinate**: `moe.rinn.adaptiveglass:adaptiveglass-core:0.0.0-rin67.1` and `moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin67.1`.
- **Audit checks (`ci/audit-publication.py`)**: Verifies POM/GMM structure, no leaked upstream dependencies in root/Apple variants, Android AAR `minSdk 24`, upstream `LICENSE`/`NOTICE` embedding, root `-licenses.zip`, `iosArm64` / `iosSimulatorArm64` KLIB `libAdaptiveGlassEffect.a` (`arm64`, `minos 17.5`, single `AGGlassEffectFactory`, weak `UIGlassEffect`), and zero workspace path leaks.
- **Final RIN-48 / RIN-67 commit SHAs, CI artifact URLs, and SHA-256 digests**: Recorded in the RIN-48 / RIN-67 PRs and Linear delivery records after PR CI completion.

---

## 7. `0.1.0` Preview Release Notes Draft & Pre-Release Checklist

### Release Notes Draft (`0.1.0-preview` / `0.1.0`)

> **AdaptiveGlass `0.1.0` (Experimental Preview)**
>
> First preview of AdaptiveGlass for Compose Multiplatform (Android API 24+ and iOS 17.5+):
> - `adaptiveglass-core`: platform capability queries (`platformGlassMaterial`, `glassMaterialFor`), `GlassBackdrop`, and iOS UIKit `createUIKitGlassEffectView()` factory.
> - `adaptiveglass-material3`: experimental `GlassControlsBackdrop`, `GlassButton`, `GlassIconButton`, `GlassIcon`, and passive `GlassSurface` designed to coexist with stock Compose Material 3 UI.
> - Platform paths: upstream LiquidGlass (`RuntimeShader` on API 33+, visual gradient fallback on API 24–32) on Android; weak-linked `UIGlassEffect` (iOS 26+) and `UIBlurEffect(.systemMaterial)` (iOS 17.5–25) on iOS.
> - Experimental API opt-in: all `adaptiveglass-material3` symbols and iOS `createUIKitGlassEffectView()` require `@ExperimentalAdaptiveGlassApi` (`WARNING` level); `adaptiveglass-core` capability/backdrop APIs (`GlassHost`, `GlassMaterial`, `platformGlassMaterial`, `glassMaterialFor`, `GlassBackdrop`) are unannotated. No stable binary or source ABI is promised prior to `1.0.0`.
> - Tested producer/consumer configuration: Kotlin `2.4.21`, Compose Multiplatform `1.12.2`, Compose Material 3 `1.9.0`, AGP `9.3.1`, Gradle `9.5.0`, JDK `21`, Android `compileSdk 37` / `minSdk 24`, iOS deployment target `17.5` (Xcode `26.4.1`, static Kotlin/Native framework).
> - Metadata-declared dependency floors: Android manifest `minSdkVersion=24`, AAR `minCompileSdk=37`, AAR `minAndroidGradlePluginVersion=1.0.0` (AGP 9.x required by Compose `1.12` / API 37 toolchain), `kotlin-stdlib:2.4.21`, `compose.*:1.12.2`, `material3:1.9.0`, `dev.shayxo.liquidglass:liquidglass*:1.0.0`, and Apple `minos 17.5`.
> - Unverified combinations: other Kotlin/AGP/Gradle/CMP versions, dynamic Kotlin/Native frameworks (`isStatic = false`), SwiftPM-only/pure-Swift consumers, and physical Android/iOS devices.

### Pre-Release Checklist (Requires Maintainer Authorization)

- [ ] Verify RIN-48 independent review passed and PR is merged into `main`.
- [ ] Verify `moe.rinn` namespace DNS TXT record and publishing permissions in Sonatype Central Portal.
- [ ] Confirm version decision (`0.1.0` vs `0.1.0-alpha01` / `0.1.0-rc01`) and update `version` in `adaptiveglass-core/build.gradle.kts`, `adaptiveglass-material3/build.gradle.kts`, `ci/audit-publication.py`, and `experiments/distribution-consumer/`.
- [ ] Run full `ci/audit-publication.py` on both Android and Apple publications plus isolated consumer verification with the release version.
- [ ] Verify `LICENSE` and `adaptiveglass-core/src/androidMain/assets/licenses/liquidglass/{LICENSE,NOTICE}` are intact in published jars/AARs/licenses zips.
- [ ] Explicitly disclose physical-device and RIN-51 accessibility/performance boundaries in release notes.
- [ ] Create signed/annotated release tag and publish artifacts only after maintainer sign-off.
