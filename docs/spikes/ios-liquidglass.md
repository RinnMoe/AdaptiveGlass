# RIN-43 · iOS 原生玻璃与 CMP

基线 `da6c06ca9d4badfaaf032f167fe03588b0e9498b` 是 G0.1 在 main 上的集成提交。实验在 `codex/rin-43-ios-spike` 进行。原共享计数器可从 iOS 宿主的 **Counter** 入口打开，Android 继续使用原入口。[RIN-43](https://linear.app/rinncode/issue/RIN-43/g03-ios-系统玻璃与-cmp-互操作验证) · [G0.1 CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48803025478)

## 实验

- **CMP glass / UIKit** 由 Kotlin/Native 创建 `UIVisualEffectView`，在 `contentView` 放置 `UIButton`。`UIKitView` 管理布局和交互。Kotlin/Native 可直接调用 `UIGlassEffect`，但实测会留下强符号引用。交付版本把材质创建放在 Swift `#available(iOS 26.0, *)` 工厂中。UIKit 视图和交互仍由 Kotlin 管理，此路径无需 `UIHostingController`。
- **CMP glass / SwiftUI** 通过 Kotlin 静态 framework 导出的工厂创建 `UIHostingController`，以 `UIKitViewController` 建立父子控制器关系。透明宿主中的 SwiftUI 按钮调用 `.glassEffect(.regular.interactive(...))`。工厂作为页面参数传入，按页面生命周期持有，无全局注册。Native control 页面将同一 SwiftUI 按钮直接放进现有 SwiftUI 场景。
- 两个 CMP 控件叠在同一可横向滚动的 Compose Canvas 上。**Shift stripes** 调换高对比色带的颜色，以固定位置取两帧。**Placement** 切换 interop overlay / underlay。**Wide** 改变原生框宽，**Step** 改变点击回调的增量，**Disable** 同时关闭两条原生路径和 Material 3 对照。**Native control** 按相同位置绘制原生背景上的 UIKit 材质和 SwiftUI 控件。
- 评估采样时比较固定玻璃中心内外的色条及边缘，并用原生背景对照。透明显示可能只暴露下层原图，因此需要看到玻璃内随相位变化的着色、模糊或边缘变形，并比较玻璃外的原始色带。

[UIKit UIGlassEffect](https://developer.apple.com/documentation/uikit/uiglasseffect) · [SwiftUI glassEffect](https://developer.apple.com/documentation/SwiftUI/Applying-Liquid-Glass-to-custom-views) · [CMP UIKit interop](https://kotlinlang.org/docs/multiplatform/compose-uikit-integration.html)

## 能力矩阵

| 能力 | UIKit 路径 A | SwiftUI 路径 B |
| --- | --- | --- |
| 原生 API 与必要宿主 | 部分支持。Kotlin 直接路径编译并链接了 device arm64，但带 iOS 26 强符号引用。保留 15.0 部署目标的候选使用 Swift 材质工厂，布局由 `UIKitView` 管理 | 部分支持。实验使用 `UIHostingController` 和实例级工厂。原生背景对照直接位于 SwiftUI 树中 |
| iOS 26+ 系统材质与动态 CMP 背景 | 未验证。待比对同位置、不同色带相位的截图 | 未验证。同样比对 CMP 与原生背景 |
| 合成和 z-order | 部分支持。CMP 1.12.2 源码按 `placedAsOverlay` 分到两个原生容器。underlay 在 Compose 绘制中清除矩形区域 | 部分支持。沿用同一 interop 放置机制，控制器内容另有 SwiftUI 合成 |
| 约束、裁剪、圆角、安全区和旋转 | 未验证。实验传入两组宽度，内部 UIKit 设置 22 pt 圆角 | 未验证。实验传入同样宽度，SwiftUI 通过材质形状定义圆角 |
| 点击、启用状态、回调、重组与无障碍 | 未验证。使用原生按钮语义，Compose 选择 native accessibility 和 non-cooperative 触摸分发 | 未验证。使用 SwiftUI Button，通过实例工厂更新启用状态及回调 |
| 离开、重进、前后台与释放 | 未验证。释放时清掉回调，UIKit action 只捕获回调持有对象 | 未验证。重组复用 controller，退出清回调，析构写入系统日志 |
| 原生 GlassButton / GlassIconButton | 部分支持。实验实现固定文本、SF Symbol 和触发行为。图标独占布局待测 | 部分支持。实验实现固定 SwiftUI Label、Button 和材质。图标独占布局待测 |
| 任意 Compose content slot、通用 Modifier | 未验证。当前互操作单元是预定边界内的原生视图。任意 Compose 内容如何参与原生遮罩、绘制、焦点和命中测试仍待验证 | 未验证。原生 slot 是 SwiftUI View。额外内嵌 Compose 控制器会形成第二渲染面，其裁剪、触摸与合成待验证 |
| 容器融合 | 未验证。Apple 提供 `UIGlassContainerEffect`，需在同一原生容器中做共享布局实验 | 未验证。Apple 提供 `GlassEffectContainer`。跨多个 hosting controller 的融合属于后续实验 |
| 原生导航 | 部分支持。CMP 文档提供 UIKit 容器承载 ComposeVC 的方案，当前实验仅有页面切换 | 部分支持。CMP 文档提供 SwiftUI 导航及 Compose 内容的方案，原生滚动联动与玻璃效果尚未验证 |
| 旧 iOS | 未验证。iOS 26 以下分支安装 `UIBlurEffect(.systemMaterial)` | 未验证。iOS 26 以下分支使用 SwiftUI `.regularMaterial` |
| 实体设备 | 未验证 | 未验证 |

原生导航建议由 UIKit 或 SwiftUI 宿主持有导航容器，Compose 负责页面内容。若 overlay 通过背景测试，下一阶段可先验证固定原生标签、图标和事件的薄适配，保留任意 slot、容器融合和通用 Modifier 为独立设计问题。SwiftUI 路径需要 Swift 实现及宿主入口。RIN-44 需从外部消费者验证 Swift 源文件或二进制的引入方式、静态框架链接、宿主组装与重复符号风险。[Compose 的 Liquid Glass 导航示例](https://kotlinlang.org/docs/multiplatform/ios-liquid-glass.html)

## 旧系统与 ICU

- CMP 1.12.2 的同期官方文档列出最低 iOS 14。Kotlin/Native 2.4 起默认最低版本是 iOS 15.0。Xcode 26.4.1 的 iOS 部署目标和 Simulator 支持表也从 15 起。实验保留项目的 15.0 链接设置，运行兼容范围按实测认定。[CMP 1.12.2 兼容文档存档](https://github.com/JetBrains/kotlin-multiplatform-dev-docs/blob/3ad4b025b32d3d42ded178df50f1cc0964ac64cf/topics/compose/compose-compatibility-and-versioning.md) · [Kotlin 2.4](https://kotlinlang.org/docs/whatsnew24.html) · [Xcode 支持表](https://developer.apple.com/xcode/system-requirements)
- 直接路径提交 `1034cd7894d75c5af4bcb07b322e4b3a669911f8` 在 Xcode 26.4.1（17E202）、iOS SDK 26.4 上成功编译并链接 device arm64。分析产物中的 `AdaptiveGlass.debug.dylib`，`_OBJC_CLASS_$_UIGlassEffect` 的 Mach-O `n_desc` 为 `0x0c00`，没有 `N_WEAK_REF`。Swift 传给 Kotlin 的可用性布尔值无法改变该引用。候选将新类访问移入 Swift，并在 CI 检查 device 产物的符号强弱。这个 dyld 风险与 ICU 的 Simulator 构建版本标记独立。[直接路径 CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48808690354) · [Kotlin/Native strong linking](https://kotlinlang.org/docs/native-objc-interop.html#strong-linking)
- Swift 工厂版 `0357bfda8215e95bcc97cb735de15a2ab731d2d7` 的 device arm64 产物实际链接为 `weak external _OBJC_CLASS_$_UIGlassEffect`，主二进制为 Mach-O arm64，`minos 15.0`、`sdk 26.4`。[device CI](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48811045309/job/150074187438) · [未签名 device 测试产物](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48811045309/artifacts/16538240307)
- CMP UI 1.12.2 的 iOS Simulator 变体声明 Skiko 0.150.2。解析该版本 Maven 发布的 arm64 klib 中 `libicu.a` 的 Mach-O `LC_BUILD_VERSION`，Simulator 两个切片的 `libicu.icudtl_dat.o` 为 18.5，其他 444 个对象为 14.0。device arm64 对应数据对象为 12.0，arm64e 为 14.0。两个 arm64 数据对象均只有 6,296,800 字节的 `__const`、零重定位和 `_icudt_skiko74_dat_skiko` 数据符号，`__text` 长度为零。这与 G0.1 的 Simulator 警告一致。旧系统兼容性仍需真实启动和交互验证。上游在后续 Skiko 版本也报告了同类问题。[CMP 变体元数据](https://repo.maven.apache.org/maven2/org/jetbrains/compose/ui/ui-iossimulatorarm64/1.12.2/ui-iossimulatorarm64-1.12.2.module) · [Skiko Simulator](https://repo.maven.apache.org/maven2/org/jetbrains/skiko/skiko-iossimulatorarm64/0.150.2/) · [Skiko device](https://repo.maven.apache.org/maven2/org/jetbrains/skiko/skiko-iosarm64/0.150.2/) · [SKIKO-1234](https://youtrack.jetbrains.com/issue/SKIKO-1234)
- 常规 CI 使用已安装的 26.4 runtime，并发现可用的旧 runtime 时执行同一套测试。`workflow_dispatch` 的 `legacy_runtime` 可尝试下载 15.5、17.5 或 18.5。先比较实际 15.x 和一台 iOS 18.x，再决定设备部署目标。如果托管环境缺少可安装 runtime，使用能启动该 runtime 的 Apple silicon runner 安装该 Simulator app，或在真实旧设备上启动并测试。若只在旧 Simulator 上复现，先定位 Skiko 依赖和 runtime，避免把 Simulator 专属警告直接变成设备支持限制。[Apple runtime 下载](https://developer.apple.com/documentation/xcode/downloading-and-installing-additional-xcode-components)
- 托管 runner 的 `xcodebuild -downloadPlatform iOS -buildVersion 15.5` 返回 `iOS 15.5 is not available for download.`。15.x 的启动与降级仍需真实环境。[iOS 15.5 下载记录](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48808833689/job/150066448856)

## 执行

在 Xcode 26.4.1 下运行 `bash iosApp/ci/simulator.sh`。脚本执行 `:sample:linkDebugFrameworkIosSimulatorArm64` 和 `xcodebuild build-for-testing`，验证应用包内的 `CADisableMinimumFrameDurationOnPhone` 为布尔真值，然后通过 `xcodebuild -xctestrun ... test-without-building` 跑亮色、暗色和可用的旧系统，导出截图、录屏、测试结果及日志。Device CI 先运行 `:sample:linkDebugFrameworkIosArm64`，再用 `xcodebuild -project iosApp/AdaptiveGlass.xcodeproj -scheme AdaptiveGlass -configuration Debug -destination 'generic/platform=iOS' -derivedDataPath iosApp/build CODE_SIGNING_ALLOWED=NO build`，并保存未签名的 arm64 app 和 Mach-O 信息。

早期 Swift 工厂版进入 CMP glass 发生 SIGSEGV。将 UIKit 宿主改为普通 `UIVisualEffectView` 后，录屏观察到两个原生按钮各自将 Compose 计数从 0 更新到 1。该轮后续发生独立的 SIGABRT，崩溃栈指向 CMP 的 `PlistSanityCheck`。宿主缺少 `CADisableMinimumFrameDurationOnPhone` 布尔项，后续版本补齐并保留 CMP 校验。[SIGSEGV 运行记录](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48811045309/artifacts/16538511266) · [交互录屏和 PlistSanityCheck 堆栈](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48825303100/artifacts/16545278021)

复核时用 **CMP glass** 左右拖过边缘和玻璃区域，再切换 **Placement**。对比 **Native control**，切换系统暗色，旋转并检查安全区和位置。切换 **Wide**、**Step**、**Disable** 后反复点击三个控件，核对计数，再往返 **Counter** 与 **CMP glass**，并做一次前后台切换。VoiceOver 检查焦点顺序、按钮名称和禁用状态。真机记录机型、iOS 版本、构建 SHA、截图或录屏及异常。

## 合并范围

实验局限在 iOS 宿主、`sample/src/iosMain`、Apple CI 与说明文档。共享计数器与 Android 构建步骤沿用基线。当前 main 已包含 RIN-42 的 GitHub 集成提交 `06d99a67054f098940e186015fee61c62af61bfa`。两边都修改了 `docs/development.md` 的不同段落，合成检查可自动合并。[Android 集成 PR](https://github.com/RinnMoe/AdaptiveGlass/pull/2)
