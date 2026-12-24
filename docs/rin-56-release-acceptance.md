# RIN-56 G4.2 · `0.1.0` 预览版独立消费者验收与发布门禁

Status: **这是 RIN-56 验收当时的记录。** 报告已合入 `main`（`4bc1314`）。下文的检入版本、Draft 状态和 46 项产物描述的是验收当时的仓库，不是当前发布准备分支。当前检入版本与公开发布准备见 [0.1.0-publication-prep.md](0.1.0-publication-prep.md)。`0.1.0` 仍未 tag、仍未上传。

本票按维护者已确认的 **`0.1.0` 预览版**口径执行，目标不是 `1.0.0` 稳定版。本分支不打正式 git tag、不创建 GitHub Release、不上传 Maven Central、不使用真实签名密钥、不修改 MyCHU、不开启 MyCHU 生产 AdaptiveGlass 开关。

Simulator 与 unsigned Device 编译链接只证明对应构建/模拟器路径，不代表真机运行或生产性能。Debug / host 测试数据不用于判定生产性能。

## 候选与环境

| 项 | 值 |
| --- | --- |
| 仓库 | `RinnMoe/AdaptiveGlass` |
| 起点 `origin/main` | `75bbf5def6999defe2c310c235a8839a2a953b32`（RIN-55 + RIN-95 + RIN-96） |
| 验收分支 | `cursor/rin-56-0.1.0-preview-acceptance-5d90` |
| 签名 dry-run / 独立消费者源 SHA | `75bbf5def6999defe2c310c235a8839a2a953b32` |
| 检入版本 | `0.0.0-rin67.1`（未改；正式发版前由维护者另行决定是否改检入版本） |
| 本轮固定候选版本 | `0.1.0`（`python3 ci/check-release-policy.py classify 0.1.0` → `preview`） |
| 主机 | macOS 26.6.2 (25G83), arm64 |
| Apple 工具链 | 本云端 Mac 仅安装 Xcode 27.2 (27B52)，iOS/Simulator SDK 27.2。仓库文档钉住 Xcode 26.4.1 / SDK 26.4；本 VM 无法下载其他 Xcode，故使用已安装的最接近版本并在此披露 |
| Simulator runtimes | iOS 26.4 (23E244)、iOS 17.5 (21F79)；另有预装 27.2 |
| JDK | OpenJDK 21.0.13.0.2 |
| Android SDK | `platforms;android-37.0`，`build-tools;36.0.0` |
| GnuPG | 2.5.24；仅 dry-run 临时密钥，`keyOrigin=ephemeral-not-for-release`，`upload=none` |

证据目录：[evidence/rin-56/](evidence/rin-56/)。

Xcode 27 命令行 `xcodebuild -downloadPlatform iOS -buildVersion 17.5` 返回 `iOS 17.5 is not available for download`。本轮改为从 Apple 公开 Simulator 索引下载正式 `iOS 17.5 (21F79)` runtime 并安装，随后完成 17.5 独立消费者运行。该步骤只补齐本机缺失 runtime，不改变库实现或公共 API。

## 复用的既有有效证据

未重复全量历史矩阵，也未手动 dispatch/rerun 已通过的 GitHub Actions CI。

| 来源 | 复用内容 | 边界 |
| --- | --- | --- |
| [RIN-55](public-api-freeze.md) / [release-engineering.md](release-engineering.md) | 公共 API/ABI 冻结、SemVer 策略、签名 dry-run 工程、兼容矩阵与凭证清单 | 当时候选版本为 `0.0.0-rin67.1` |
| [RIN-95](rin-95-performance.md) | 物理 API 34 Release 0.85 性能对照 | 单设备、单 API；不是全设备 SLA |
| [RIN-96](rin-96-release-gate.md) | Apple 门禁、延期项处置、维护者对 5 项未测项的 `0.1.0` 书面豁免 | Simulator / Device Build 不是真机 |

RIN-95 物理 API 34 Release 合并 6 轮中位（复用，非本轮重测）：glass janky 5.62%（相对 baseline +4.08 pp）；吞吐 58.88 fps（0.966× baseline）；p50 46.76 ms；p90 69.05 ms。覆盖仅限 Redmi K30 Pro Zoom Edition / Android 14 / API 34 / Adreno。

## `0.1.0` 固定候选产物与可复现验证

在干净工作树、源 SHA `75bbf5d` 上执行：

```sh
python3 ci/check-public-api.py check
python3 ci/check-public-api.py self-test
python3 ci/release-dry-run.py --mode dry-run --targets all --version 0.1.0 \
  --repository /tmp/rin56-release/maven-a --evidence /tmp/rin56-release/evidence-a
python3 ci/release-dry-run.py --mode dry-run --targets all --version 0.1.0 \
  --repository /tmp/rin56-release/maven-b --evidence /tmp/rin56-release/evidence-b
python3 ci/verify-reproducible-publication.py /tmp/rin56-release/maven-a /tmp/rin56-release/maven-b
python3 ci/audit-publication.py /tmp/rin56-release/maven-a "$PWD" apple 0.1.0
```

| 门禁 | 结果 | 证据 |
| --- | --- | --- |
| SemVer `0.1.0` | `channel=preview` | [semver-0.1.0.txt](evidence/rin-56/release/semver-0.1.0.txt) |
| `0.0.0-rin67.1` → `0.1.0`，`--abi none` | 通过：development → preview | [semver-bump.txt](evidence/rin-56/release/semver-bump.txt) |
| `python3 ci/check-public-api.py check` | 通过：4 份已审基线 | [api-check.txt](evidence/rin-56/apple-gates/api-check.txt) |
| `python3 ci/check-public-api.py self-test` | 通过：12 个负向漂移均拒绝 | 同上 |
| `python3 -m unittest discover -s ci -p 'test_*.py'` | 14/14 通过 | [ci-unit-tests.txt](evidence/rin-56/release/ci-unit-tests.txt) |
| `:adaptiveglass-core:checkKotlinAbi` 与 `:adaptiveglass-material3:checkKotlinAbi` | 通过 | 同上 |
| 两次干净 `--targets all --version 0.1.0` dry-run | 两次均为 `PASS signed local publication dry-run: version=0.1.0 targets=all payloads=46 verifiedSignatures=46 keyOrigin=ephemeral-not-for-release manifestSignature=verified upload=none` | [dry-run.log](evidence/rin-56/release/dry-run.log)、[release-manifest-a.json](evidence/rin-56/release/release-manifest-a.json) |
| `verify-reproducible-publication.py` | `PASS reproducibility: 46 published payload files are byte-identical` | [reproducibility.txt](evidence/rin-56/release/reproducibility.txt) |
| `ci/audit-publication.py` | `PASS publication audit: 0.1.0 (apple)` | [audit.txt](evidence/rin-56/release/audit.txt) |

`release-manifest.json` 记录 `mode=dry-run`、`releaseCandidateForProduction=false`、`origin=ephemeral-dry-run-not-for-release`、`privateKeyStoredInEvidence=false`、`commit=75bbf5def6999defe2c310c235a8839a2a953b32`、`version=0.1.0`。证据目录检索无 `PRIVATE KEY`。

公共 API/ABI **零漂移**：本轮未改库源码、未改 `api/` dump、未改 `ci/public-api-freeze.json`。兼容矩阵中的工具链与依赖版本保持不变。

关键产物 SHA-256（完整 46 项见 [payload-sha256.txt](evidence/rin-56/release/payload-sha256.txt)）：

| 产物 | SHA-256 |
| --- | --- |
| `adaptiveglass-core-0.1.0.jar` | `9ffc936b414479e61db4504f37e74eeb99c8d7abcab7ecd203934f0dda4897a3` |
| `adaptiveglass-material3-0.1.0.jar` | `5a6a8b4fc6567d82bafabf0d33ce3cff060891f9915a6fb94a0c01cc8f4fb24b` |
| `adaptiveglass-core-android-0.1.0.aar` | `ce6023a2e4f87f5cb302afdd82631ea4207175f8468d6bcfe574b9c476d88372` |
| `adaptiveglass-material3-android-0.1.0.aar` | `8ca71c0ba4bb46f2bd7cc6e41fe0e1a74ab01e1b2f94d72473b7859f51811d1e` |
| root `-licenses.zip` | `fca75974524c147538759ffd871dfad8cf3c7b2509fc66da710b6f8e3a0c3d58` |
| unsigned sample Device 可执行文件 | `14d72512cc11cb73393ab8151fb8d4a02421da168f9387a552246634f3e15071` |
| 独立 Android 消费者 debug APK | `6911d10ba5b0e2cd3ae5f54843243a718ac17466230f25d6812ffec1a782fef1` |

上述 JAR/AAR 哈希与 RIN-96 在 `0.0.0-rin67.1` 下记录的对应二进制哈希一致，符合本轮未改库实现与公共 ABI。POM / Gradle Module Metadata 因版本号变为 `0.1.0` 而与旧候选不同。

## 双平台独立消费者验收

独立消费者从本次 `0.1.0` 本地文件系统 Maven 仓库解析，不使用 project dependency。仓库内检入的消费者坐标仍为 `0.0.0-rin67.1`，以免在检入版本尚未切换前破坏现有自动 CI；本轮验收在隔离副本中把坐标固定为 `0.1.0`。

### Android

本云端 Mac 没有 Android 真机或模拟器（`adb devices` 为空，未安装 emulator/AVD）。本轮完成解析、构建与 host 测试，不把该结果写成设备运行或降级性能通过。

| 项 | 结果 | 证据 |
| --- | --- | --- |
| 旧坐标 `0.0.0-rin67.1` 对仅含 `0.1.0` 的仓库解析 | 失败：`Could not find moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin67.1` | [old-coordinate-resolve.txt](evidence/rin-56/android-consumer/old-coordinate-resolve.txt) |
| `:shared:testAndroidHostTest` | 9/9 通过，0 failures/errors/skipped | [host-test-summary.txt](evidence/rin-56/android-consumer/host-test-summary.txt) |
| `:androidApp:checkDebugAarMetadata` 与 `:androidApp:assembleDebug` | 成功 | [consumer.txt](evidence/rin-56/android-consumer/consumer.txt) |
| `debugRuntimeClasspath` | `adaptiveglass-material3:0.1.0` → `adaptiveglass-core:0.1.0`；传递 `liquidglass-android:1.0.0` 与 `liquidglass-material3-android:1.0.0`；未解析到 `0.0.0-rin67.1` | [android-dependencies.txt](evidence/rin-56/android-consumer/android-dependencies.txt) |

Android API 24–32 降级**功能**路径沿用 RIN-49/50/51/54/67 的既有 emulator / 外部消费者证据。API 24–32 降级**性能**与 R8/minified Release 仍属维护者豁免的未测项，见下文。

### Apple / iOS

| 项 | 结果 | 证据 |
| --- | --- | --- |
| unsigned `iosArm64` Device 编译链接 | 成功；`platform IOS`，`minos 17.5`，`sdk 27.2`；`UIGlassEffect` 为 weak external；唯一 `AGGlassEffectFactory`。**这不是真机运行** | [ios-device/](evidence/rin-56/apple-gates/ios-device/) |
| 独立消费者解析 | `iosArm64` / `iosSimulatorArm64` 均解析 `adaptiveglass-material3:0.1.0` 与 `adaptiveglass-core:0.1.0` | [consumer/](evidence/rin-56/consumer/) |
| 独立消费者 unsigned Device / Simulator 链接 | 成功；`minos 17.5`，`sdk 27.2`；weak `UIGlassEffect`；唯一 factory | 同上 |
| iOS 26.4 Simulator | light 1/1、dark 1/1、navigation 2/2；运行日志为 `UIGlassEffect`；light 路径记录 probe released | [test-summary.txt](evidence/rin-56/consumer/test-summary.txt) |
| iOS 17.5 Simulator | light 1/1、dark 1/1、navigation 2/2；运行日志为 `UIBlurEffect` | 同上 |

样本 unsigned Device 可执行文件哈希见上表。消费者 Device 构建同样只证明编译链接。

## 支持矩阵（`0.1.0` 预览，不扩大未测范围）

详细矩阵仍以 [compatibility-matrix.md](compatibility-matrix.md) 为准。本轮不升级 Kotlin / CMP / AGP / Gradle / LiquidGlass。

| 平台 | 声明路径 | 本轮 / 复用证据 | 未宣称 |
| --- | --- | --- | --- |
| Android API 33+ | `AndroidAgsl` | 独立消费者解析/构建/host 测试；性能复用 RIN-95 物理 API 34 Release | 多厂商 GPU、API 33 全覆盖、生产 SLA |
| Android API 24–32 | `AndroidVisualFallback` | 复用既有功能证据；本轮未做设备运行 | 降级性能、R8/minified Release |
| Android API &lt; 24 | 不支持 | `minSdk 24` | — |
| iOS 26+ | `UIGlassEffect` | 本轮独立消费者 iOS 26.4 Simulator | 物理 iPhone/iPad |
| iOS 17.5–25 | `UIBlurEffect` | 本轮独立消费者 iOS 17.5 Simulator | iOS 18–25 穷尽覆盖、真机 |
| iOS &lt; 17.5 | 不支持 | `minos 17.5` | — |

## 维护者豁免的 5 项已知限制

以下 5 项在 `0.1.0` 预览版范围内**不构成发布阻塞**，但必须作为已知限制披露。它们**没有**被记为通过，也不得用 Simulator、Device Build 或 Debug 数据冒充真机、完整辅助功能或无泄漏结论。若后续冲刺 `1.0.0`，这些项须重新评估或补测。

1. **Android API 24–32 降级性能与 R8/minified Release** — 受环境限制未测。本轮无 Android 设备；未验证 minify/R8。
2. **iOS Reduce Motion / Reduce Transparency** — 受环境限制未测。本轮未把系统偏好验收记为通过。
3. **真实 TalkBack / VoiceOver 完整遍历** — 受环境限制未测。XCTest / host 测试不是读屏验收，不宣称完整 WCAG。
4. **物理 iPhone / iPad 真机运行与性能** — 受环境限制未测。unsigned `iosArm64` 编译链接不是真机运行。
5. **可靠 GPU 硬件计时、多厂商 / API 33 覆盖、长时 soak / 热稳态 / 内存泄漏验证** — 受环境限制未测。不宣称无泄漏或热稳态达标。

## 从 `0.0.0-rin67.1` 升级到 `0.1.0` 与回滚

`0.0.0-rin67.1` 与 `0.1.0` 目前都**没有**发布到 Maven Central。升级/回滚针对本地试点或未来同一文件系统/私有仓库中的坐标。

### 升级

1. 确认公共 API/ABI 无变化：继续使用现有 `GlassHost` / `GlassMaterial` / `GlassBackdrop` 与 experimental Material 3 控件；`@ExperimentalAdaptiveGlassApi` 仍为 WARNING。
2. 将消费者依赖从  
   `moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin67.1`  
   改为  
   `moe.rinn.adaptiveglass:adaptiveglass-material3:0.1.0`。
3. 保持已验证工具链：Kotlin 2.4.21、Compose Multiplatform 1.12.2、Material 3 1.9.0、AGP 9.3.1、Gradle 9.5.0、JDK 21、Android `compileSdk 37` / `minSdk 24`、iOS 17.5、静态 framework。
4. 使用隔离仓库时，只解析 `0.1.0`；旧坐标不会从仅含 `0.1.0` 的仓库解析成功。
5. 正式对外发布前，维护者需另行决定是否把检入的 `adaptiveglassVersion` 改为 `0.1.0`，并用生产密钥做 staging。本轮 dry-run 覆盖不能代替该步骤。

### 回滚

1. 将消费者坐标改回 `0.0.0-rin67.1`（或本地试点当时固定的开发候选）。
2. 清理消费者 Gradle 缓存中的 `moe.rinn.adaptiveglass` 解析结果后重新构建。
3. 不要把 dry-run 临时签名当作发布签名；回滚不涉及 Maven Central，因为两个版本都尚未上传。
4. 若未来已经公开发布 `0.1.0`，回滚只能改消费者钉扎版本，不能从 Central 删除已发布坐标。

Release Notes 草案见 [release-notes-0.1.0.md](release-notes-0.1.0.md)。

## `docs/release-credentials.md` 外部前置清单

下列项目全部仍待维护者在正式上传前手动完成。本轮未申请、伪造或写入任何真实密钥、口令或 Token。

| 项 | 状态 |
| --- | --- |
| `rinn.moe` 域名控制与 Central Portal TXT / 已验证父命名空间 | **待维护者确认** |
| Maven Central Portal 账户与 `moe.rinn`（或 `moe.rinn.adaptiveglass`）命名空间验证 | **待维护者确认**；仓库不能声称 group 已保留 |
| Central 发布凭证保管（Portal token 或经批准的 publishing credential） | **待维护者提供**；不得进入 Git |
| 生产 OpenPGP 签名密钥、指纹、公钥分发、轮换/撤销责任人 | **待维护者完成**；本轮只用一次性 dry-run 密钥 |
| GitHub protected environment / branch / tag 策略 | **待维护者配置** |
| 对确切 commit、版本、channel、Release Notes 与公开发布的书面批准 | **待维护者授权**；Draft PR 与通过的 CI 不是发版批准 |
| POM 开发者身份与联系数据 | **待维护者确认**；当前未填写邮箱 |
| NOTICE / Apache-2.0 / 上游 LiquidGlass 再分发合规 | **待独立合规/法律确认** |
| 版本/channel 与 ABI 政策签字 | 维护者已确认本轮按 `0.1.0` 预览推进；**正式 tag/上传仍需最终发版授权** |
| 额外消费者工具链 / 真机 / OEM 组合是否纳入声明范围 | **待维护者决定**；本轮不扩大矩阵 |
| 实际上传路径（Portal 手工 bundle 或另行审查的 publishing 集成） | **尚未实现为上传任务**；须发布已校验字节，不得在未受信 PR 上上传 |

RIN-55 已能在无上述输入时验证的项目，本轮对 `0.1.0` 再次做了本地确认：API/ABI 基线、临时密钥签名发布、审计、46/46 可复现、无远端上传。

## 发布结论

本轮完成了固定源 SHA `75bbf5d` 上的 `0.1.0` 全变体签名 dry-run、46/46 字节一致、发布审计、公共 API/ABI 复核、Android 独立消费者解析/构建/host 测试，以及 Apple 独立消费者在 iOS 26.4（`UIGlassEffect`）与 iOS 17.5（`UIBlurEffect`）上的运行和 unsigned `iosArm64` 编译链接。

`0.1.0` 仍未 tag、仍未公开发布、仍未获得维护者最终发版授权。5 项豁免仍是已知限制。检入版本保持 `0.0.0-rin67.1`。签名 dry-run 与独立消费者验收固定在源 SHA `75bbf5d`；本分支随后只增加验收文档与证据，不改库实现、公共 API/ABI、工具链或检入版本。本分支保持 Draft，等待独立验收。

以上结论只描述 RIN-56 验收当时的仓库状态。当前检入版本与发布准备见 [0.1.0-publication-prep.md](0.1.0-publication-prep.md)。
