# RIN-43 · iOS 原生玻璃与 CMP

基线 `da6c06ca9d4badfaaf032f167fe03588b0e9498b` 是 G0.1 在 main 上的集成提交。实验在 `codex/rin-43-ios-spike` 进行。原共享计数器可从 iOS 宿主的 **Counter** 入口打开，Android 通过其独立玻璃实验页保留 Original counter 入口。[RIN-43](https://linear.app/rinncode/issue/RIN-43/g03-ios-系统玻璃与-cmp-互操作验证) · [G0.1 CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48803025478)

## 实验

- **CMP glass / UIKit** 由 Kotlin/Native 创建 `UIVisualEffectView`，在 `contentView` 放置 `UIButton`。`UIKitView` 管理布局和交互。Kotlin/Native 可直接调用 `UIGlassEffect`，但实测会留下强符号引用。交付版本把材质创建放在 Swift `#available(iOS 26.0, *)` 工厂中。UIKit 视图和交互仍由 Kotlin 管理，此路径无需 `UIHostingController`。
- **CMP glass / SwiftUI** 通过 Kotlin 静态 framework 导出的工厂创建 `UIHostingController`，以 `UIKitViewController` 建立父子控制器关系。透明宿主中的 SwiftUI 按钮调用 `.glassEffect(.regular.interactive(...))`。工厂作为页面参数传入，按页面生命周期持有，无全局注册。Native control 页面将同一 SwiftUI 按钮直接放进现有 SwiftUI 场景。
- 两个 CMP 控件叠在同一可横向滚动的 Compose Canvas 上。**Shift stripes** 调换高对比色带的颜色，以固定位置取两帧。**Placement** 切换 interop overlay / underlay。**Wide** 改变原生框宽，**Step** 改变点击回调的增量，**Disable** 同时关闭两条原生路径和 Material 3 对照。**Native control** 按相同位置绘制原生背景上的 UIKit 材质和 SwiftUI 控件。
- 评估采样时比较固定玻璃中心内外的色条及边缘，并用原生背景对照。透明显示可能只暴露下层原图，因此需要看到玻璃内随相位变化的着色、模糊或边缘变形，并比较玻璃外的原始色带。

[UIKit UIGlassEffect](https://developer.apple.com/documentation/uikit/uiglasseffect) · [SwiftUI glassEffect](https://developer.apple.com/documentation/SwiftUI/Applying-Liquid-Glass-to-custom-views) · [CMP UIKit interop](https://kotlinlang.org/docs/multiplatform/compose-uikit-integration.html)

## 能力矩阵

| 能力 | UIKit 路径 A | SwiftUI 路径 B |
| --- | --- | --- |
| 原生 API 与必要宿主 | 已验证。Kotlin 直接路径编译并链接 device arm64。当前方案使用 Swift 材质工厂和 `UIKitView`，无需 SwiftUI hosting | 已验证。CMP 路径使用透明的 `UIHostingController` 和实例级工厂。原生背景对照直接位于 SwiftUI 树中 |
| iOS 26+ 系统材质与动态 CMP 背景 | 已验证。overlay 随 Compose 色带换相与滚动变化，玻璃内条纹边界发生软化 | 已验证。透明 hosting overlay 得到同类结果。UIKit 和 SwiftUI 都接近原生背景对照 |
| 合成和 z-order | 部分支持。overlay 可采样，当前 underlay 不支持采样同一 Compose Canvas。CMP 源码在 underlay 位置清除矩形区域 | 部分支持。同一 underlay 实验在暗色显示无色条信息的灰阶区域及矩形开口 |
| 约束、裁剪、圆角、安全区和旋转 | 部分支持。初始 `166 × 48 pt`，改宽后的 XCTest 断言通过。横屏仍居中，短视口可纵向滚动。iPad 多窗口待测 | 部分支持。同样通过宽度断言。横屏截屏中短视口裁剪了下方 SwiftUI 按钮。iPad 多窗口和任意 Compose 形状裁剪待测 |
| 点击、启用状态、回调、重组与无障碍 | 部分支持。XCTest 通过原生按钮查找、点击、步长 1→2、重复点击、禁用/重新启用。行内非协作触摸和画布边缘拖动均实测。VoiceOver 焦点顺序待测 | 部分支持。XCTest 通过 SwiftUI Button 查找、点击、禁用状态及回调更新。与 Compose 复杂手势竞争、VoiceOver 实机操作待测 |
| 离开、重进、前后台与释放 | 部分支持。前后台保留交互，重进重置计数。运行日志可见两次创建和两次回调清理。长时泄漏检查待测 | 部分支持。重组和前后台期间复用控制器。运行日志可见回调清理及首个控制器析构。长时重复进入退出的内存趋势待测 |
| 原生 GlassButton / GlassIconButton | 部分支持。已验证固定文本、SF Symbol 和点击行为。图标独占布局与无障碍名称待测 | 部分支持。已验证原生 SwiftUI Label、Button 和材质。图标独占布局待测 |
| 任意 Compose content slot、通用 Modifier | 当前宿主不支持通用 Modifier 或任意 Compose slot。原生视图由 interop 容器单独放置，原生绘制、遮罩及命中范围由 UIKit 管理 | 当前宿主的 slot 是 SwiftUI View。再嵌入一个 Compose 控制器会引入第二个渲染面，任意 Compose slot 的尺寸、语义和遮挡待测 |
| 容器融合 | 当前独立宿主缺少共享 `UIGlassContainerEffect`，因此不提供融合。同一 UIKit 容器内的融合待实测 | 当前跨独立 hosting controller 的融合不支持。同一 SwiftUI 层级内的 `GlassEffectContainer` 待实测 |
| 原生导航 | 部分支持。CMP 文档提供 UIKit 容器承载 ComposeVC 的方案，当前实验仅有页面切换 | 部分支持。CMP 文档提供 SwiftUI 导航及 Compose 内容的方案，原生滚动联动与玻璃效果尚未验证 |
| 旧 iOS | 部分支持。iOS 17.5 和 18.5 Simulator 已验证启动、`UIBlurEffect(.systemMaterial)` 分支以及交互；17.5 以下不在支持范围 | 部分支持。iOS 17.5 和 18.5 Simulator 已验证启动、SwiftUI `.regularMaterial` 分支以及交互；17.5 以下不在支持范围 |
| 实体设备 | 未验证 | 未验证 |

优先沿用 CMP overlay 加 UIKit 原生控件及薄 Swift availability 工厂，先限定文本、图标、状态与事件。需要 SwiftUI 自身内容时使用独立 hosting。共享原生玻璃容器、任意 Compose slot 和通用 Modifier 需要独立验证。原生导航建议由 UIKit 或 SwiftUI 宿主持有导航容器，Compose 负责页面内容。RIN-44 需从外部消费者验证 Swift 源文件或二进制的引入方式、静态框架链接、宿主组装与重复符号风险。[Compose 的 Liquid Glass 导航示例](https://kotlinlang.org/docs/multiplatform/ios-liquid-glass.html)

## Simulator 采样证据

`396fd8ea9a2fa5fe1ebb2189bc93945912d2fef1` 是早期交付构建 SHA。最终 PR head `0bb2b4b0b6c8cc5c8be7244287614796a626da8c` 的 [CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48843272448) 同样通过亮色 5 项、暗色 2 项和 device arm64 编译；[Simulator 证据](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48843272448/artifacts/16557166866) · [device 产物](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48843272448/artifacts/16554764351)。这些是调整部署目标前的证据，不能替代 17.5 目标新构建的复测。iOS 26.4.1 的 5 项亮色测试与 2 项暗色测试均通过，包括分别直接启动 UIKit 和 SwiftUI 页面。Kotlin/Native Simulator arm64、Swift 宿主编译及链接、device arm64 及 Android 构建和主机测试通过。该 device 二进制是 arm64，`UIGlassEffect` 仍为弱引用。[交付 CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48838163885) · [Simulator 截图、测试与日志](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48838163885/artifacts/16555046203) · [未签名 device 产物](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48838163885/artifacts/16552154369)

`f01de597d3d46cb7a76ea8a59859ce7debe189e5` 在 macOS 26.7.2 arm64、Xcode 26.4.1（17E202）、SDK 26.4 上，用 iPhone 17 的 iOS 26.4.1（23E254a）运行。亮色通过 5 项测试，暗色通过 2 项测试。产物包含 PNG、`.xcresult`、编译及启动日志。[运行](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48829211446) · [Simulator 证据](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48829211446/artifacts/16548001101)

- 在亮色 `cmp-phase-a` 和 `cmp-phase-b` 中，固定横坐标 x=430 px 的原始色带从 RGB (37,75,252) 变为 (252,201,47)。UIKit 玻璃内从 (174,194,255) 变为 (255,235,154)，SwiftUI 玻璃内从 (174,195,255) 变为 (255,235,153)。数值取截图中对应区域 9 × 9 像素的中位数。原生背景对照在同样的色带位置得到相同数值。
- 同一相位下，原始白色分隔线两侧在约 x=468–481 px 之间突变。两条玻璃路径在 x=450–490 px 一带呈连续过渡。两相位均有变色和边缘处理，支持当前场景存在跨渲染层背景采样。`cmp-scroll` 显示水平拖动后色带几何变化，同时两个控件位置保持稳定。
- 暗色下同样可看到玻璃内色带变色与边界软化。暗色 `cmp-underlay` 的两条玻璃区域丢失色带内容，仍在前景画布的矩形开口中可见。测试范围为本实验使用的 Canvas、层级和运行环境。真机光学效果、系统辅助功能设置、功耗与复杂 Compose 内容覆盖另待验证。
- `7a6158df773a032784f58a07402be97f0ef8a168` 的复验覆盖亮色 5 项、暗色 2 项及 iOS 18.5 降级 5 项。暗色截图确认标题、计数与 UIKit 标签可读，underlay 截图在切换完成后采集。一轮并行 CI 的 SwiftUI 独立用例停在入口切换，随后将独立用例改为直接启动对应实验页，综合用例继续经过正常入口。[复验证据](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48833192704/artifacts/16554025630)

## 旧系统与 ICU

- CMP 1.12.2 的同期官方文档列出最低 iOS 14。Kotlin/Native 2.4 起默认最低版本是 iOS 15.0。Xcode 26.4.1 的 iOS 部署目标和 Simulator 支持表也从 15 起。早期实验使用 15.0 链接设置。维护者于 2026-12-12 决定将项目最低部署目标提高至 17.5（最低已实测 Simulator 版本）；App、UI tests 与 Kotlin/Native framework 随之调整。17.5 以下不再属于支持范围。此决策不等于所有 17.5+ 设备已实测。[CMP 1.12.2 兼容文档存档](https://github.com/JetBrains/kotlin-multiplatform-dev-docs/blob/3ad4b025b32d3d42ded178df50f1cc0964ac64cf/topics/compose/compose-compatibility-and-versioning.md) · [Kotlin 2.4](https://kotlinlang.org/docs/whatsnew24.html) · [Xcode 支持表](https://developer.apple.com/xcode/system-requirements)
- 直接路径提交 `1034cd7894d75c5af4bcb07b322e4b3a669911f8` 在 Xcode 26.4.1（17E202）、iOS SDK 26.4 上成功编译并链接 device arm64。分析产物中的 `AdaptiveGlass.debug.dylib`，`_OBJC_CLASS_$_UIGlassEffect` 的 Mach-O `n_desc` 为 `0x0c00`，没有 `N_WEAK_REF`。Swift 传给 Kotlin 的可用性布尔值无法改变该引用。候选将新类访问移入 Swift，并在 CI 检查 device 产物的符号强弱。这个 dyld 风险与 ICU 的 Simulator 构建版本标记独立。[直接路径 CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48808690354) · [Kotlin/Native strong linking](https://kotlinlang.org/docs/native-objc-interop.html#strong-linking)
- Swift 工厂版 `0357bfda8215e95bcc97cb735de15a2ab731d2d7` 的 device arm64 产物实际链接为 `weak external _OBJC_CLASS_$_UIGlassEffect`，主二进制为 Mach-O arm64，`minos 15.0`、`sdk 26.4`。[device CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48811045309/job/150074187438) · [未签名 device 测试产物](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48811045309/artifacts/16538240307)
- CMP UI 1.12.2 的 iOS Simulator 变体声明 Skiko 0.150.2。解析该版本 Maven 发布的 arm64 klib 中 `libicu.a` 的 Mach-O `LC_BUILD_VERSION`，Simulator 两个切片的 `libicu.icudtl_dat.o` 为 18.5，其他 444 个对象为 14.0。device arm64 对应数据对象为 12.0，arm64e 为 14.0。两个 arm64 数据对象均只有 6,296,800 字节的 `__const`、零重定位和 `_icudt_skiko74_dat_skiko` 数据符号，`__text` 长度为零。这与 G0.1 的 Simulator 警告一致。旧系统兼容性仍需真实启动和交互验证。上游在后续 Skiko 版本也报告了同类问题。[CMP 变体元数据](https://repo.maven.apache.org/maven2/org/jetbrains/compose/ui/ui-iossimulatorarm64/1.12.2/ui-iossimulatorarm64-1.12.2.module) · [Skiko Simulator](https://repo.maven.apache.org/maven2/org/jetbrains/skiko/skiko-iossimulatorarm64/0.150.2/) · [Skiko device](https://repo.maven.apache.org/maven2/org/jetbrains/skiko/skiko-iosarm64/0.150.2/) · [SKIKO-1234](https://youtrack.jetbrains.com/issue/SKIKO-1234)
- 常规 CI 使用已安装的 26.4 runtime，并发现可用的旧 runtime 时执行同一套测试。`workflow_dispatch` 的 `legacy_runtime` 可尝试下载 17.5 或 18.5；自动选择只考虑 17.5 及以上的旧 runtime。部署目标调整后应以新 SHA 复测两组 runtime。如果托管环境缺少可安装 runtime，使用能启动该 runtime 的 Apple silicon runner 安装该 Simulator app，或在真实旧设备上启动并测试。若只在旧 Simulator 上复现，先定位 Skiko 依赖和 runtime，避免把 Simulator 专属警告直接变成设备支持限制。[Apple runtime 下载](https://developer.apple.com/documentation/xcode/downloading-and-installing-additional-xcode-components)
- 托管 runner 的 `xcodebuild -downloadPlatform iOS -buildVersion 15.5` 返回 `iOS 15.5 is not available for download.`。这是历史环境限制；15.x 已退出项目支持范围，不再作为验收门禁。[iOS 15.5 下载记录](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48808833689/job/150066448856)
- 以 SDK 26.4 构建的 `7a6158d` 在 iPhone 13、arm64 **iOS 18.5（22F77）** 和 **iOS 17.5（21F79）** 上实际安装并启动，每个 runtime 的 5 项 XCTest 都通过，包含原生按钮、状态及旧材质入口。17.5 运行对应的链接日志仍有 ICU 的 18.5 警告。后续调整限于独立测试的启动选项和选择器。这两组旧系统证据对应早期 SHA；新的 17.5 部署目标需要在新 SHA 上复测。iOS 26+ 真机验收仍待完成。[iOS 18.5 启动日志与截图](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48833192704/artifacts/16554025630) · [iOS 17.5 启动日志与截图](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48835242597/artifacts/16552214157)

## 执行

在 Xcode 26.4.1 下运行 `bash iosApp/ci/simulator.sh`。脚本执行 `:sample:linkDebugFrameworkIosSimulatorArm64` 和 `xcodebuild build-for-testing`，验证应用包内的 `CADisableMinimumFrameDurationOnPhone` 为布尔真值，然后通过 `xcodebuild -xctestrun ... test-without-building` 跑亮色、暗色和可用的旧系统，导出截图、测试结果、运行日志及测试生成的附件。Device CI 先运行 `:sample:linkDebugFrameworkIosArm64`，再用 `xcodebuild -project iosApp/AdaptiveGlass.xcodeproj -scheme AdaptiveGlass -configuration Debug -destination 'generic/platform=iOS' -derivedDataPath iosApp/build CODE_SIGNING_ALLOWED=NO build`，并保存未签名的 arm64 app 和 Mach-O 信息。

早期 Swift 工厂版进入 CMP glass 发生 SIGSEGV。将 UIKit 宿主改为普通 `UIVisualEffectView` 后，录屏观察到两个原生按钮各自将 Compose 计数从 0 更新到 1。该轮后续发生独立的 SIGABRT，崩溃栈指向 CMP 的 `PlistSanityCheck`。宿主缺少 `CADisableMinimumFrameDurationOnPhone` 布尔项，后续版本补齐并保留 CMP 校验。[SIGSEGV 运行记录](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48811045309/artifacts/16538511266) · [交互录屏和 PlistSanityCheck 堆栈](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48825303100/artifacts/16545278021)

复核时用 **CMP glass** 左右拖过边缘和玻璃区域，再切换 **Placement**。对比 **Native control**，切换系统暗色，旋转并检查安全区和位置。切换 **Wide**、**Step**、**Disable** 后反复点击三个控件，核对计数，再往返 **Counter** 与 **CMP glass**，并做一次前后台切换。VoiceOver 检查焦点顺序、按钮名称和禁用状态。真机记录机型、iOS 版本、构建 SHA、截图或录屏及异常。

## 合并范围

实验局限在 iOS 宿主、`sample/src/iosMain`、Apple CI 与说明文档。共享计数器与 Android 构建步骤沿用基线。RIN-42 已通过 [PR #2](https://github.com/RinnMoe/AdaptiveGlass/pull/2) 集成至 `06d99a67054f098940e186015fee61c62af61bfa`；RIN-43 已通过 [PR #3](https://github.com/RinnMoe/AdaptiveGlass/pull/3) Squash Merge 至 `67ff1120d6999b47e2f233f0b7498d9698d18e9e`。合并后统一部署目标与文档；实际 main CI 与真机验收状态以 Linear RIN-43 为准。[Android 集成 PR](https://github.com/RinnMoe/AdaptiveGlass/pull/2)
