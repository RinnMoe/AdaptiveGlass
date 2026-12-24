# RIN-96 G4 Gate · 性能与延期验证独立发布验收

Status: **验收准备完成，等待独立复核与维护者裁定豁免项**（2026-12-24）。本票不发布版本、不打 tag、不改版本号、不改公共 API/ABI、不启用 MyCHU 生产玻璃。

本报告固定候选源码、产物哈希、工具链与实测环境，复用 [RIN-95](rin-95-performance.md) 可追溯的 Release 性能证据，并逐项处置 [RIN-51](g2-regression.md) / RIN-95 延期项。Simulator 与 unsigned Device 编译链接结果只证明对应构建/模拟器路径，不代表真机运行或生产性能。

## 候选与环境

| 项 | 值 |
| --- | --- |
| 仓库 | `RinnMoe/AdaptiveGlass` |
| 起点 `origin/main` | `b51cf4382891564d58c0b531c7cb857e08d38893`（RIN-55 + RIN-95 + macOS CI 手动触发） |
| 验收分支 | `codex/rin-96-g4-acceptance-gate` |
| Apple 门禁执行 SHA | `b51cf4382891564d58c0b531c7cb857e08d38893`（P2 仅改验证脚本与文档，未改库实现） |
| 签名 dry-run / 外部消费者 SHA | `946813b94646658a56d0dd34c1adfabc53b1707d` |
| 版本 | `0.0.0-rin67.1`（未改） |
| 主机 | macOS 26.6.2 (25G83), arm64, Apple M4 Pro Virtual |
| Apple 工具链 | Xcode 26.6 (17F113)；默认 xcode-select 为 Xcode 27.2，Apple 门禁显式使用 26.6 |
| Simulator runtimes | iOS 26.4 (23E244)、iOS 17.5 (21F79)；另有 26.5 / 27.2 |
| JDK | OpenJDK 21.0.13.0.2 |
| Android SDK | `platforms;android-37.0`，`build-tools;36.0.0` |
| GnuPG | 2.5.24；仅 dry-run 临时密钥，`keyOrigin=ephemeral-not-for-release`，`upload=none` |

证据目录：[evidence/rin-96/](evidence/rin-96/)。

## Apple / 发布门禁矩阵

GitHub Actions `macos-26` 已改为手动触发。下列 Apple 项在本云端 Mac 对最新 `main` 基线补齐。

| 门禁 | 结果 | 证据 |
| --- | --- | --- |
| `python3 ci/check-public-api.py check` | 通过：4 份已审基线 | [api-check.txt](evidence/rin-96/apple-gates/api-check.txt) |
| `python3 ci/check-public-api.py self-test` | 通过：12 个负向漂移均拒绝 | [api-negative.txt](evidence/rin-96/apple-gates/api-negative.txt) |
| `:adaptiveglass-core:checkKotlinAbi` 与 `:adaptiveglass-material3:checkKotlinAbi` | 通过 | 同上目录 ABI 记录 |
| 注入临时公开声明 | 两模块 `checkKotlinAbi` 均失败（`unacceptedGlassAbiDeclaration` / `unacceptedSurfaceAbiDeclaration`）；源码已恢复，随后正向检查再次通过 | [api-negative.txt](evidence/rin-96/apple-gates/api-negative.txt)、[api-check-after-restore.txt](evidence/rin-96/apple-gates/api-check-after-restore.txt) |
| iOS Simulator iOS 26.4 | light 16/16、dark 4/4 通过 | [test-summary.txt](evidence/rin-96/apple-gates/ios-simulator/test-summary.txt) |
| iOS Simulator iOS 17.5 | light 7/7、dark 2/2 通过 | 同上 |
| unsigned `iosArm64` Device 编译链接 | 成功；`minos 17.5`，`sdk 26.5`；`UIGlassEffect` 为 weak external；唯一 `AGGlassEffectFactory` | [ios-device/](evidence/rin-96/apple-gates/ios-device/) |
| Simulator 工厂符号 | 唯一 `AGGlassEffectFactory` | [simulator-factory.txt](evidence/rin-96/apple-gates/ios-simulator/simulator-factory.txt) |
| 两次干净 `--targets all` dry-run | 两次均为 `payloads=46 verifiedSignatures=46 upload=none` | [release/](evidence/rin-96/release/) |
| `verify-reproducible-publication.py` | `PASS reproducibility: 46 published payload files are byte-identical` | [reproducibility.txt](evidence/rin-96/release/reproducibility.txt) |
| 外部消费者 `experiments/distribution-consumer` `iosApp/ci/verify.sh` | Device/Simulator 编译链接通过；iOS 26.4 使用 `UIGlassEffect`，iOS 17.5 使用 `UIBlurEffect`；导航与外观测试全部通过 | [consumer/test-summary.txt](evidence/rin-96/consumer/test-summary.txt) |

关键产物 SHA-256：

| 产物 | SHA-256 |
| --- | --- |
| unsigned Device 可执行文件 | `02a6d573a0183a66a9cc337b116166ca3689c0c54b9c24c2f23e9ba06792653d` |
| Simulator 可执行文件 | `d974e69575a0e35e705b3019ca32f182cf344e6f6f39a2e16cdeed4857a3f904` |
| `adaptiveglass-core-0.0.0-rin67.1.jar` | `9ffc936b414479e61db4504f37e74eeb99c8d7abcab7ecd203934f0dda4897a3` |
| `adaptiveglass-material3-0.0.0-rin67.1.jar` | `5a6a8b4fc6567d82bafabf0d33ce3cff060891f9915a6fb94a0c01cc8f4fb24b` |
| `adaptiveglass-core-android-0.0.0-rin67.1.aar` | `ce6023a2e4f87f5cb302afdd82631ea4207175f8468d6bcfe574b9c476d88372` |
| `adaptiveglass-material3-android-0.0.0-rin67.1.aar` | `8ca71c0ba4bb46f2bd7cc6e41fe0e1a74ab01e1b2f94d72473b7859f51811d1e` |
| 本机 `assembleRelease` unsigned APK（未安装、未 minify） | `1cc4754b4cbfc185c730370055a1db18ba48300cea504efa11380a9e43e7fb7e` |

完整 46 项 payload 哈希见 [payload-sha256.txt](evidence/rin-96/release/payload-sha256.txt)。两次 dry-run 使用独立目录 `/tmp/rin96-release-a` 与 `/tmp/rin96-release-b`，工作树干净，未使用真实发布密钥，未上传。

RIN-95 遗留 P2：

- `androidApp/verify-g2-regression.py` 的 150% 字体滚动改为按 logcat `stage` 边界计算。
- `docs/rin-95-performance.md` 的 ABI 行改为本次已通过记录。
- 后续 G2 回归证据要求干净工作树，并记录 `apk_source_commit`。本环境没有 Android 真机或模拟器，因此没有重跑设备回归。

## 复用的 RIN-95 Release 性能证据

未重复全量历史性能测试。下列数字来自物理 API 34 Release 对照，不是 debug，也不是本云端 Mac 重测。

- 设备：Redmi K30 Pro Zoom Edition，Android 14 / API 34，SM8250 / Adreno，`user` / `release-keys`。
- after APK（`5562fa1`）SHA-256 `6f2999c91d4a71857f17cfcbbe6919ac2b5fc1defaf18dbfa42908983f5c198d`。
- before APK（`4107d4f`）SHA-256 `69e234a1d763ef2b40febfd9ff0f2b14d2f213cfb0a44cf8f23c560c55a16b74`。
- 场景：G2 组合探针，锁定竖屏，Release，预热 30 s，测量 8 s × 多轮，无玻璃 / 有玻璃交替。
- 0.85 合并 6 轮中位：glass janky 5.62%（相对 baseline +4.08 pp）；吞吐 58.88 fps（0.966× baseline）；p50 46.76 ms；p90 69.05 ms。

维护者认可的候选数值目标在**合并 6 轮中位**口径下达到。Set A 单独 p90 中位 70.09 ms，高出建议上限 0.09 ms；Set B 全项通过。这些是 RIN-95 优化目标，不是已发布 SLA。视觉对照见 [rin-95/visual](evidence/rin-95/visual/)：0.85 使独立玻璃边缘/折射细节变软，容器区域 MAE 为 0。本报告复核了归档对照图，仍不是生产 App 视觉验收。

`main` `b51cf43` 相对 RIN-95 after 提交，库实现未再改 `renderScale`。本轮公共 API/ABI 复核通过。

## RIN-51 / RIN-95 延期项逐项处置

每项只使用两种结论：`已实测通过`，或 `受环境限制未测（原因、风险、建议）`。

### 1. Android AGSL（API 34 Release）性能阈值与视觉权衡

**已实测通过（复用 RIN-95 物理 API 34 Release 0.85 证据）。**

覆盖范围仅限上述一台物理 API 34 Adreno 设备、G2 组合探针、Release 构建。合并 6 轮中位满足维护者认可的 janky / 吞吐 / p50 / p90 候选目标。视觉权衡是已记录的细节变软，不是无损。

未覆盖：其他机型、生产 App 页面、独立维护者视觉签字。建议维护者确认“合并 6 轮中位”口径，并单独完成生产视觉验收。本项通过不扩展为全设备 SLA。

### 2. Android API 24–32 降级路径性能与 R8/minified Release

**受环境限制未测。**

原因：本云端 Mac 没有 Android 真机、没有已连接模拟器、没有安装 Android Emulator / AVD / API 24–32 system image。`adb devices` 为空。RIN-51 历史证据只覆盖 emulator 功能与 debug 对照，不能当作本轮 Release 性能复测。

本轮仅完成定向编译：`./gradlew :androidApp:assembleRelease` 成功，产出 unsigned APK。检入的 `androidApp` Release 未启用 `minifyEnabled`，构建未生成 `mapping.txt`，因此 **R8/minified Release 未验证**。该 APK 未安装到任何设备。

风险：API 24–32 走非采样梯度降级，性能与 AGSL 路径不同；未 minify 的 Release 不能代表开启 R8 后的体积、保留规则或运行行为。

建议：维护者在具备 API 24–32 模拟器或真机、并明确是否要求 minified Release 之前，将本项保持未通过。若稳定发布必须覆盖降级性能或 R8，应阻塞；若接受延期，需书面豁免。

### 3. iOS Simulator（iOS 26 / 17.5）功能、Reduce Motion / Reduce Transparency

功能部分 **已实测通过（仅 Simulator）**：

- 样本 `iosApp/ci/simulator.sh`：iOS 26.4 light/dark 与 iOS 17.5 light/dark XCTest 全部通过。
- 外部消费者在 iOS 26.4 记录 `UIGlassEffect`，在 iOS 17.5 记录 `UIBlurEffect`。
- 既有 XCTest 覆盖组合控件、主题、大字体与移除/释放断言。这些是自动 UI 测试，不是 VoiceOver，也不是真机性能。

Reduce Motion / Reduce Transparency **受环境限制未测**。

原因：`xcrun simctl ui` 只支持 `appearance`、`increase_contrast`、`content_size`。本轮在 iOS 26.4 Simulator 写入 `ReduceMotionEnabled` / `ReduceTransparencyEnabled` 后，`defaults read` 显示为 1，但 `notifyutil` 仍报告两项为 0，系统偏好并未真正生效。样本随后能启动到 Counter 页，该启动不能证明减少动态或减少透明度行为。库代码也未读取这两项偏好。

风险：iOS 26 `UIGlassEffect` 与旧系统材质在减少透明度时可能改变外观或对比度；减少动态时动画/高光可能仍按默认运动。未测不能宣称符合这些系统偏好。

建议：在能真实打开系统 Reduce Motion / Reduce Transparency 的 Simulator 或真机上补测后再判定。在此之前保持未通过；稳定发布若把系统偏好列为硬门禁，应阻塞或由维护者书面豁免。

证据：[deferred/](evidence/rin-96/deferred/)。

### 4. 真实 TalkBack / VoiceOver 完整遍历

**受环境限制未测。**

原因：本环境没有 Android 真机/模拟器，无法做 TalkBack。iOS 侧只有 Simulator XCTest 的控件查找与点击，没有启用 VoiceOver，也没有完整焦点顺序、朗读、转子或手势遍历。XCTest 通过不等于辅助功能验收，更不等于完整 WCAG。

风险：名称、角色、状态、焦点顺序或禁用态在真实读屏下可能与自动测试不一致。

建议：稳定发布前由维护者决定补测或书面豁免。未测不得记为通过。

### 5. iOS 实体设备（物理 iPhone/iPad）运行与性能

**受环境限制未测。**

原因：本云端 Mac 没有连接物理 iPhone/iPad。已完成的是 unsigned `iosArm64` Device **编译链接**，以及 Simulator 功能测试。Device Build 不是真机运行，Simulator 帧时也不能代表真机 GPU/热/内存。

风险：真机上的 `UIGlassEffect`、旧系统 `UIBlurEffect`、导航与性能可能与 Simulator 不同。

建议：稳定发布若要求真机运行/性能，应阻塞直至有物理设备证据；否则需维护者书面豁免。

### 6. 可靠 GPU 硬件计时、多厂商/多 API 真机覆盖、长时 soak / 热稳态 / 内存泄漏

**受环境限制未测。**

原因：RIN-95 已记录 API 34 `user` 构建没有可靠逐帧 GPU 计时；本轮没有新的物理 Android/iOS 设备，无法补 GPU counter、API 33、其他 Adreno/Mali/PowerVR，或长时 soak。RIN-95 的 PSS 是短窗口快照，不是泄漏证明。本轮没有做热稳态或长时间运行。

风险：单设备短测不能代表其他 GPU/API；短时内存平稳不能证明无泄漏或热节流后仍达标。

建议：将这些项保持未通过。稳定发布前由维护者决定扩大矩阵/长测，或书面豁免。不得宣称无泄漏。

## 发布结论

本轮完成了最新 `main` 的 Apple 编译期 ABI、Simulator 功能、unsigned Device 链接、两次签名 dry-run 与 46/46 字节一致，以及外部消费者 Apple 验证。Android AGSL API 34 Release 候选数值可复用 RIN-95 物理机证据，但覆盖面仍是单设备、单 API。

下列项目仍未实测通过，**不能视为稳定发布已批准**：

- Android API 24–32 降级性能与 R8/minified Release
- iOS Reduce Motion / Reduce Transparency
- 真实 TalkBack / VoiceOver
- 物理 iPhone/iPad 运行与性能
- GPU 硬件计时、多厂商/多 API、soak / 热稳态 / 泄漏

RIN-56 仍是最终稳定发布验收。维护者需对上述未测项作出豁免或阻塞裁定。本分支保持 Draft，等待独立验收。
