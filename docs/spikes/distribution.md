# RIN-44 · 外部消费者与分发实验

## 集成基线

2026-12-12 从 `origin/main` 的 `e3f15bb0c0574015635ae8cf7c35b7ee50b6687e` 建立 `codex/rin-44-distribution-spike`。Linear 上 RIN-41、RIN-42、RIN-43 均为 Done。PR #2 和 PR #3 的实际合并提交分别通过 [#48824647308](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48824647308) 和 [#48909996443](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48909996443)。

- [Android main CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48910194082/job/150441311148) 完成 debug APK、Android host tests 和依赖树输出，checkout 为指定基线。Windows 工作树另外通过 `:androidApp:assembleDebug :sample:testAndroidHostTest :androidApp:checkDebugAarMetadata`，2 项单测通过。
- [Device arm64 main CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48910194082/job/150441380135) 完成 Kotlin/Native framework 与 Swift 宿主链接。[未签名产物](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48910194082/artifacts/16588817389) 的 `vtool` 报告为 `platform IOS`、`minos 17.5`、`sdk 26.4`。符号表报告 `(undefined) weak external _OBJC_CLASS_$_UIGlassEffect (from UIKit)`。独立解析下载的 ZIP 后确认主程序与 debug dylib 均为 17.5，dylib 对该类的 `n_desc=0x0c40`，包含 `N_WEAK_REF`。App 与 UI tests 的 xcconfig 均为 17.5，Kotlin/Native framework 使用 `minVersion.ios=17.5`，CI 还核对 App Info.plist 的 `MinimumOSVersion`。未在实体设备运行。
- [Simulator 首次执行](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48910194082/job/150423284398) 完成 build-for-testing。亮色 invocation 退出 70，当时 Xcode 仅列出通用 Simulator 占位符，未枚举目标 UUID。随后暗色 invocation 识别同一 UUID、arm64、iOS 26.4.1 并通过 2 项测试。这定位到 invocation 的 destination 枚举失败，现有日志无法确定 runner 内部原因。
- Simulator 的 Skiko ICU 数据对象 `libicu.icudtl_dat.o` 标记 `minos 18.5`。链接最终目标 17.5 时，ld 发出 18.5 高于 17.5 的警告。该对象属性与最终 App 的 minimum OS 字段分别取证。历史对象分析和运行记录见 [RIN-43](ios-liquidglass.md#旧系统与-icu)。
- 同一 main SHA 的 [Simulator 重跑](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48910194082/attempts/2)、[17.5 runtime 复验](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48915994103) 和 [18.5 runtime 复验](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48915994107) 均从指定基线重新 checkout。重跑的 iOS 26.4.1 Simulator arm64 亮色 5/5、暗色 2/2，常规运行未安装旧 runtime。Xcode 构建日志的 target triple 是 `arm64-apple-ios17.5-simulator`。

[重跑的 Simulator 证据](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48910194082/artifacts/16591685737) 的亮色 `cmp-phase-a/b` 截图，在 x=430 的 9×9 区域取像素中位数。色带 y=990 从 RGB (37,75,252) 变为 (252,201,47)，UIKit y=1111 从 (174,194,255) 变为 (255,235,154)，SwiftUI y=1345 从 (174,195,255) 变为 (255,235,153)。两种 overlay 在切换 Compose 背景时均发生材质内色彩变化，且颜色与原始色带有可测差异。

[17.5 runtime 证据](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48915994103/artifacts/16592377616) 在 iPhone 13、Simulator arm64 的 17.5 runtime 通过 5 项测试。该次运行也通过 26.4.1 的亮色 5 项、暗色 2 项、Android 和 device arm64 构建。17.5 使用有 ICU 18.5 对象链接警告的同一构建，成功运行样本的旧材质与点击场景。

[18.5 runtime 证据](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48915994107/artifacts/16593071606) 在 iPhone 13、Simulator arm64 的 18.5 runtime 通过 5 项旧材质与交互测试。该次 CI 同时通过常规 26.4.1 明暗测试、Android 和 device arm64 构建。main 的三次复验未复现首次 destination 错误。后续[实验分支样本 CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48921139849/job/150460363028) 再次出现同类亮色 destination 枚举失败，而同一设备的暗色 2 项通过。样本脚本明确选择 arm64、延长枚举等待，并仅在测试尚未开始且错误确为找不到指定 destination 时，记录诊断后对同一 UUID 重试一次。实际测试失败仍返回错误。

## 发布模型

实验坐标为 `moe.rinn.adaptiveglass:distribution-spike:0.0.0-rin44.1`。根 KMP 发布包含 metadata JAR 和 Gradle Module Metadata（GMM），后者用 `available-at` 指向平台坐标。Android 发布为 AAR，两个 iOS 发布分别携带 device arm64 与 Simulator arm64 KLIB。POM 为坐标、许可证和依赖提供 Maven 视图，Gradle 使用 GMM 选择平台。Android 实现直接依赖上游两个 1.0.0 坐标，并只在 Android 的依赖图中发布。公共签名使用 Compose 类型。iOS 共享源仅包含 UIKit interop。 [KMP 发布](https://kotlinlang.org/docs/multiplatform/multiplatform-publish-lib-setup.html) · [Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html)

`compile-factory.sh` 给同一 Swift availability 工厂分别编译 iOS 与 iOS Simulator 的 arm64 对象，最低目标为 17.5。cinterop 通过小型 Objective-C 头调用工厂，`staticLibraries` 将归档放入每个目标的 cinterop KLIB。Kotlin 只操作 UIVisualEffect、UIButton 和 UIKitView。只有 Swift 工厂访问 iOS 26 的 UIGlassEffect。最终 app 的弱引用仍以 Mach-O 符号表为准。独立消费者的 Swift 文件只创建 Compose 控制器。生产者在 macOS 的 Xcode 环境构建原生依赖，消费者使用正常的 Kotlin/Native framework 和 Xcode 直接集成。 [cinterop 定义文件](https://kotlinlang.org/docs/native-definition-file.html) · [Swift/Objective-C 互操作](https://kotlinlang.org/docs/native-objc-interop.html) · [Xcode 直接集成](https://kotlinlang.org/docs/multiplatform/multiplatform-direct-integration.html) · [Apple 弱链接](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPFrameworks/Concepts/WeakLinking.html)

样本和发布模块共用 Swift 工厂与 Kotlin UIKit 按钮适配器。按钮创建一次，Compose 更新时替换回调，脱离 overlay 时清理回调。Android 沿用上游 Material 3 玻璃按钮及 LiquidGlassTheme。普通按钮由消费者直接使用官方 Material 3。

### 复现

在配置了仓库固定工具链的 Apple silicon Mac 上执行完整发布。Windows 或 Linux 可先只发布根和 Android 坐标，执行 Android APK 与依赖检查。临时仓库之外的第三方依赖照常从 Google Maven 和 Maven Central 下载。

```bash
export ORG_GRADLE_PROJECT_distributionRepository="$(mktemp -d)"
export GRADLE_USER_HOME="$(mktemp -d)"
./gradlew :distribution-spike:publishAllPublicationsToDistributionRepository --console=plain
python3 distribution-spike/ci/audit-publication.py "$ORG_GRADLE_PROJECT_distributionRepository" "$PWD" apple

consumer="$(mktemp -d)"
cp -R experiments/distribution-consumer/. "$consumer/"
cd "$consumer"
export GRADLE_USER_HOME="$(mktemp -d)"
./gradlew :androidApp:assembleDebug :androidApp:checkDebugAarMetadata --console=plain
./gradlew :androidApp:dependencies --configuration debugRuntimeClasspath --console=plain
bash iosApp/ci/verify.sh "$(mktemp -d)"
```

Android-only 发布使用 `:distribution-spike:publishKotlinMultiplatformPublicationToDistributionRepository` 和 `:distribution-spike:publishAndroidPublicationToDistributionRepository`，审计最后一个参数用 `android`。消费者的 Android 构建与 Android 依赖检查可用。执行 `:shared:compileCommonMainKotlinMetadata` 会检查 iOS metadata 配置，Windows 实测在只发布 Android 时报告缺少 `distribution-spike-iosarm64`。这项任务放在完整仓库环境执行。消费者使用自己的 wrapper、catalog、settings 和 Android/iOS host。专用 repository 只接受指定 group 的 GMM，移走该 repository 后没有第二条 AdaptiveGlass 解析路径。

Windows 可在已启动的验证 AVD 上调用消费者目录中的 `androidApp/verify-emulator.ps1 -Serial emulator-<port> -Apk <debug-apk> -Evidence <dir>`，保存启动信息、前后二相位截图、交互 XML 和 ART 方法 trace。测试脚本限于 emulator serial。

### 产物与许可证

审计脚本打印 Maven 仓库相对路径与逐文件 SHA-256，检查 Android runtime GMM 和完整发布的两套原生归档，抽查实验工程路径、示例或消费者包名、签名文件与 `local.properties`。同时用独立消费构建验证归档被实际读取。完整证据由 CI 按构建提交保存。根发布的 `-licenses.zip` 包含仓库 Apache-2.0 LICENSE 及原样保留的 LiquidGlass LICENSE 和 NOTICE，POM 声明 Apache-2.0。再分发含上游实现的应用时应随分发保留其 LICENSE 和 NOTICE。签名和正式发布打包不属于此实验。

## Android 独立消费

- 将消费者复制到生产者仓库外后，Windows 通过 `:androidApp:assembleDebug` 和 `:androidApp:checkDebugAarMetadata`。临时发布库置空后，消费者按预期报找不到根实验坐标。Linux CI 在两个独立 Gradle user home 中完成发布与消费。[CI 发布、依赖树及 APK](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48920501031/artifacts/16593650216)
- `debugRuntimeClasspath` 解析根坐标到 `distribution-spike-android:0.0.0-rin44.1`，传递选择 `liquidglass-android:1.0.0` 与 `liquidglass-material3-android:1.0.0`。Gradle 依赖解析与 AAR metadata 检查通过。
- 下载并核验 `0c61078c15899b2a421595aaafa1e0fee02ebdb1` 的 CI APK（SHA-256 `2a067fd64deb4d71e58c71ebf7130b25803bb6d3cb087043061e413cd7209ff6`）。沿用 RIN-42 的 API 35 与 API 32 AVD，两者均冷启动并改变背景，点击计数 0→1、禁用时保持 1、重新启用后点按至 2。API 35 调试器捕获上游 `createGlassRenderEffect` 调用系统 `RenderEffect.createRuntimeShaderEffect`，API 32 捕获上游 `drawGlassFallback`。截图观察到 API 35 按钮内根据背景变色，API 32 的变化远小于原始背景色差。该证据覆盖模拟器路径，实体 GPU 未验证。


## Apple 独立消费

[完整 CI 产物与截图](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48921139879/artifacts/16595480011) 对应 `ecf915768c391b30047f3dee71692bbab65e5739`。Apple silicon runner 用干净的 Gradle user home 完成全量 Maven 发布，随后在另一个目录及独立 Gradle user home 解析共同 metadata，生成两个静态 Kotlin framework。Xcode 26.4.1 链接 Swift 宿主、device arm64 和 Simulator arm64。宿主仅创建 Compose 控制器，Swift 工厂通过 cinterop KLIB 内携带的静态归档进入最终 App。两个最终二进制各定义一次 `_OBJC_CLASS_$_AGDistributionEffectFactory`，`_OBJC_CLASS_$_UIGlassEffect` 均为未定义弱导入。两个 Mach-O 分别标为 `IOS` 和 `IOSSIMULATOR`，均为 arm64、`minos 17.5`、`sdk 26.4`。App 的 Info.plist、App/UI tests 的 xcconfig 和 Kotlin framework 的最小系统版本一致。

| Simulator | App 实际材质 | 运行与视觉证据 |
| --- | --- | --- |
| 26.4.1，iPhone 17 | `UIGlassEffect` | XCTest 1/1，换相后标签可点、禁用、再启用，Compose 计数 0→1→2。两张 PNG 在 x=478 的对应 7×7 区域取中值。背景 y=1167 RGB (36,75,251)→(251,200,47)，玻璃内 y=1284 (204,214,255)→(255,234,184)。相位 A 横跨原始色条边界的 21 像素区域，玻璃外 2 级 RGB 值，玻璃内 21 级，边缘得到平滑处理。运行日志确认创建系统类 |
| 17.5，iPhone 13 | `UIBlurEffect` | XCTest 1/1，重复同一组交互。背景与玻璃内均随换相而变化，x=460 的玻璃内 RGB (223,225,227)→(252,226,200)。运行日志确认回退类，并验证存在 ICU 18.5 警告的 17.5 构建可启动 |

Apple consumer 的 `repository.tar.gz` 含完整本地仓库，`publication.txt` 含每个实际发布文件的目录与 SHA-256。以下是同次构建的核心制品，路径前缀为 `moe/rinn/adaptiveglass/`，每个坐标目录下均有 `0.0.0-rin44.1/`、POM 和 GMM。

| 制品 | SHA-256 |
| --- | --- |
| 根 metadata JAR | `4b9608648c910efd8dfb7521df68c298efb6f12e5dbdaafe3c8974d4e5607b6e` |
| 根 GMM | `78e2d5fe332932723e90f70baf72deb4cea63faa7a25c06dd25b8ddce7009cd6` |
| Android AAR | `9f09a07b3974abe837d5af1d9ad0799390cc6a4e7ee7dde241174cdddd10119c` |
| iosArm64 KLIB | `7da44ee400e07cd2a4b5097ec7f3b0e8080aa1928013c6509f44379a5552ff86` |
| iosArm64 cinterop KLIB | `4a55ae8be34d3e916b21f87fc827acd0a4db9601da6a3ab669fd5202f2cb76ef` |
| iosSimulatorArm64 KLIB | `da225f0e9ad57b86f63ec9ddee65cf7ee0a2bb3a112e4e638af9b307473ac13b` |
| iosSimulatorArm64 cinterop KLIB | `d1b4365d136d86bdc87213bbfffba87e83b27b949e3e7e1b69c192b32e4a300d` |
| 许可证 ZIP | `b82d80567ef54ab8f6a486e2ceb729c484b3fdca1fafc3864ca9a2a5d80f7fd9` |

发布审计曾发现写入 `.def` 的绝对搜索路径被 Kotlin/Native 复制到 cinterop manifest。改为从命令行传入 `-libraryPath` 后，全量发布的路径审计通过，消费者在另一目录使用同一批制品完成链接和运行。Skiko Simulator 的 ICU 数据对象仍标为 18.5，链接 17.5 的 ld 警告继续保留。device arm64 只编译和链接，实体运行未验证。

## 最终实验交付证据（ad99b8b4）

以下结果均对应实验交付提交 `ad99b8b4f1ae870a1d236d95c4516a3e7123d5a6`。上面 Android 的 `0c61078` 运行记录及 Apple 的 `ecf9157` 截图与哈希表是历史验证。最终制品的逐文件 SHA-256 以本节 Artifact 内的 `publication.txt` 为准。

- [样本 CI #48924613630](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48924613630) 的 Android、device arm64 和 Simulator 三个 Job 均通过。样本在 iOS 26.4.1 Simulator 上亮色 5/5、暗色 2/2。
- [独立消费者 CI #48924613534](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48924613534) 的 Android 和 Apple Job 均通过。[Android Artifact](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48924613534/artifacts/16595355805) 包含临时 Maven 仓库、依赖树、APK 和哈希清单。最终 APK 的 SHA-256 为 `bb717727081b799437ef4d3ffbb8ea8a0c843f96802af37fe443ed414258cc5f`。同一 APK 在 API 35 和 32 AVD 上冷启动，验证点按、禁用时计数保持和重新启用。API 35 的 JDB 调用栈命中上游 `createGlassRenderEffect` 调用系统 `createRuntimeShaderEffect`，API 32 命中 `drawGlassFallback`。APK 哈希、截图、UI XML 和 JDB 日志见 [Linear 的最终 Android 运行附件](https://linear.app/rinncode/issue/RIN-44#comment-c681eede-b2e3-4fa7-b9bf-1f079952464d)。
- [Apple Artifact](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48924613534/artifacts/16596382384) 包含完整 Maven 仓库、逐文件 SHA-256、截图、运行日志和 Mach-O 检查。独立消费者在 iOS 26.4.1 与 17.5 Simulator 上各通过 1 项交互测试。运行日志分别确认 `UIGlassEffect` 和 `UIBlurEffect`。26.4.1 换相截图中，x=478 的背景区域 y=1167 的 RGB 中值从 (36,75,251) 变为 (251,200,47)，玻璃内 y=1284 从 (204,214,255) 变为 (255,234,184)。两种 arm64 App 均成功链接，Mach-O 均为 `minos 17.5`，UIKit `UIGlassEffect` 均为弱导入。

## 分发路线对照

| 路线 | 消费者的依赖与接入 | 链接和版本 | 生命周期与维护成本 |
| --- | --- | --- | --- |
| A · Maven-only，KLIB 内携带 Swift 静态归档 | 1 个 Maven 坐标和正常的 CMP/Xcode 集成。无额外 Swift 源文件、SPM、包外原生二进制或注册 | Android 按 GMM 传递两项上游依赖。Apple 原生归档与对应 KLIB 同版，最终 App 检查弱引用和 17.5 降级。静态归档须防止多版本同名符号和意外引入的 Swift 运行时依赖 | 控件实例生命周期随 UIKitView。生产端需要在同一 Apple 工具链构建与验证两个 slice |
| B · Maven 与额外 .a/framework/XCFramework | 1 个 Maven 坐标、1 个原生二进制分发和 Xcode 接入 | 静态方式需验证链接顺序、重复符号与 dead stripping。动态方式需验证嵌入、签名、rpath 和 App 启动。XCFramework 可封装 device 与 Simulator 两切片，两种平台均为 arm64 仍需区分目标平台 | 适合独立升级、独立消费和可替换二进制的需求。增加原生制品发布与版本配对工作 |
| C · Maven + SPM | Maven 与一个 Swift 包，可用源包或二进制包。仍需证实包由 Xcode 还是 KGP 解析及是否需要桥接 | Swift 需暴露 Objective-C 接口。当前文档的 KGP SwiftPM import 为 Alpha，动态 framework 有限制。SwiftPM export 的生成形式和本实验的 Maven 方向不同。部分 Swift export SPM 路线要求 iOS 18+ | 若以后存在真正的 Swift 消费者，可单独评估 Swift API、二进制或 SwiftPM 包生命周期 |
| D · 显式宿主工厂 | 1 个 Maven 坐标和一处 Swift 工厂注入。优先用每个控制器传参 | 工厂用 Swift availability 编译，Kotlin framework 以协议或闭包接收，宿主决定链接。分发仍需在独立消费者复验。漏传由入口在创建前报告或显式降级 | 无全局安装状态，不存在跨控制器重复注册。新控制器使用传入的新实例，页面释放时断开回调。消费者需维护工厂版本 |

B、C、D 在此表列出成本和适用条件。历史 RIN-43 的 Swift closure 注入在样本中成立，D 的独立 Maven 消费需要单独证明。现有 Kotlin/Native cinterop 可以打包静态归档，但消费者不能替换已嵌入的实现。纯 Swift 模块也不能直接作为普通 cinterop 库导入。 [Kotlin 原生依赖兼容说明](https://kotlinlang.org/docs/native-lib-import-stability.html) · [SwiftPM import](https://kotlinlang.org/docs/multiplatform/multiplatform-spm-import.html) · [SwiftPM export / XCFramework](https://kotlinlang.org/docs/multiplatform/multiplatform-spm-export.html) · [Swift export](https://kotlinlang.org/docs/native-swift-export-setup.html)


推荐 A 作为 G1 的默认 Kotlin/CMP 分发候选。这个结论覆盖经验证的静态 Kotlin framework、两个 arm64 target、UIKit overlay 和 17.5 部署目标。它把 Swift 调用限制在一个不持有页面状态的工厂，维持单 Maven 版本，并保留弱引用。若后续公开 Swift API、要求替换嵌入归档、引入 SwiftUI 专属模块，或动态 framework 无法通过同等兼容测试，再用 B/C 验证不同交付形态。D 是需要宿主提供能力时的最小备选，沿用 RIN-43 的实例注入方式。正式方案由统筹 Agent 独立审查确认。

## G0 能力矩阵

| 能力 | Android | Apple |
| --- | --- | --- |
| 玻璃路径 | API 33+ 源码使用上游 AGSL，RIN-42 实测 API 35。准确边界 API 33 和实体 GPU 未验证 | iOS 26+ Swift availability 创建 UIGlassEffect。UIKit overlay 为首选，需 SwiftUI 内容时可用经过样本验证的透明 hosting |
| 降级 | 上游旧系统分支，RIN-42 实测 API 32 与 24。按钮使用渐变降级 | iOS 17.5 到 26 以下用系统 UIBlurEffect，在样本 17.5/18.5 已实测 |
| 采样与前置条件 | LiquidGlassTheme 须同时覆盖可绘制内容与玻璃控件。Compose Canvas 背景换相已验证。原生 Surface、跨窗口未知 | 同窗口、透明宿主和 UIKitView overlay 下已证明对 CMP 动态 Canvas 采样。underlay 不能采样同一画布。任意内容与其他宿主未知 |
| 文本、图标、点击 | 上游 Button 和 IconButton 已有样本证据，当前分发入口使用固定文本 | UIKit 按钮支持文本和系统图标，SwiftUI Label 在 RIN-43 实测。纯图标尺寸和语义待验 |
| Enabled / Disabled、主题 | RIN-42 测试明暗、禁用与回调。跨背景对比度和 TalkBack 待验 | RIN-43 测试明暗、启用、禁用及回调替换。VoiceOver 和字体放大待验 |
| 任意 Compose content slot | 上游 Compose 控件具有 slot。公共跨平台 API 暂不作同等保证 | native view 的内容由 UIKit 或 SwiftUI 管理。跨渲染面的任意 Compose slot 未验证 |
| Modifier、尺寸、裁剪 | 可沿用 Compose 布局和上游背景约束。歧义较大的图形变换和跨窗口采样需单测 | Modifier 只承诺尺寸、外部布局等已测子集。native view 独立合成，UIKit 管理圆角和裁剪。任意 Compose mask 未证实 |
| z-order 与手势 | 上游背景记录与 overlay 分层。原生 Android surface 穿插未知 | 已验 overlay、横向拖动和原生按钮命中。另行验证任意覆盖、可重入手势和多窗口 |
| 生命周期 | 样本见节点解除调用及重进。持续 GPU 留存和压力测试未做 | UIKit 回调在 onRelease 清理。样本有 SwiftUI 控制器析构证据。长时间回归未做 |
| 容器融合、导航 | 上游有 Android 专属能力，当前只验证局部控件，未验证导航与融合 | 独立 UIKit/SwiftUI 宿主不承诺融合。共享 UIGlassContainerEffect 和 SwiftUI 容器另行验证，由平台宿主管理导航 |
| 独立集成 | 共享 Gradle 项目使用 Maven 坐标，平台依赖传递 | Gradle 使用同一坐标，Xcode 直接链接消费者的 Kotlin framework。发布端需要 macOS，两种 arm64 必须分别检查 |
| 其他未验证项 | 实体 GPU、无障碍、长时间资源和性能 | 实体设备、系统辅助设置、无障碍、性能和动态 framework 组合 |

## G1 API 讨论稿

`adaptiveglass-core` 可只处理平台能力查询、当前材质能力与 backdrop/宿主互操作。最小能力状态可为 `GlassMaterialSupport.NativeGlass`、`NativeMaterial`、`Unavailable`，其中 Android 旧系统还需要能表达上游非采样视觉降级的状态，例如 `VisualFallback`。支持状态应描述当前平台操作路径。overlay、backdrop、布局等场景前置条件由文档和平台实现表达，无条件查询无法保证任意内容可采样。

`adaptiveglass-material3` 可提供少量显式的 `GlassButton(label, onClick, modifier, enabled, icon)` 和 `GlassIconButton(icon, contentDescription, onClick, modifier, enabled)`。公共 icon 参数适合先用语义化标识或其他真实可映射的子集，Swift 或 UIKit 自有图标走平台扩展。Modifier 先限定尺寸与布局，内容保持文本、可表达的图标和无障碍标签。优先自动走平台原生材质或已验证上游降级，普通 Material 3 控件仍可独立组合。任意 Compose slot、平台原生容器和导航可作为平台扩展分别试验。若改用可替换 Swift 工厂，宿主接口以实例构造参数表达，旧系统必须保留可用路径。正式 API 和模块划分由 RIN-45 评审。

## Maven Central 命名空间

`moe.rinn.adaptiveglass` 格式有效，可作为 `rinn.moe` 反向命名空间 `moe.rinn` 下的 groupId。公开 DNS 查询确认 `rinn.moe` 有 Cloudflare 权威委派。Central 仓库的 `moe/rinn/` 与 `moe/rinn/adaptiveglass/` 目录均返回 HTTP 404，这只反映该服务的公开制品路径。现有证据无法核实维护者的 DNS 修改权、Central Portal 账户权限、命名空间验证状态及发布资格。具备 `rinn.moe` 控制权的维护者可在 Central Portal 申请或加入已存在的 `moe.rinn`，并按门户分配的 key 在 `rinn.moe` 加 TXT 完成验证。经验证的父命名空间可授权发布子 groupId。此实验没有写 DNS、申请 namespace 或上传正式制品。 [Sonatype namespace 注册](https://central.sonatype.org/register/namespace/) · [父子命名空间](https://central.sonatype.org/faq/namespaces-vs-groupids/) · [发布要求](https://central.sonatype.org/publish/requirements/)
