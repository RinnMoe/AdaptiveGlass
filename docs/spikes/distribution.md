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

[18.5 runtime 证据](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/48915994107/artifacts/16593071606) 在 iPhone 13、Simulator arm64 的 18.5 runtime 通过 5 项旧材质与交互测试。该次 CI 同时通过常规 26.4.1 明暗测试、Android 和 device arm64 构建。现有结果支持首次 destination 错误为间歇性环境失败，三个后续运行无复现。
