# 双平台导航独立消费者接入指南

本指南对应 RIN-54。目标是用**仓库外的独立消费者**证明：消费者可以通过本地 Maven
候选制品接入 Android 玻璃导航和 Apple 原生导航；不是引入跨平台路由框架或扩大公共 API。

实现位于 [`experiments/distribution-consumer`](../experiments/distribution-consumer)，仍由
原有 External Distribution Experiment 复制到仓库外并用隔离 Maven 仓库构建。消费者依赖的是
`moe.rinn.adaptiveglass:adaptiveglass-material3:0.1.0` 及其传递依赖，没有
`project(":adaptiveglass-*")` 依赖，也没有从源码目录引用实现。`0.1.0` 尚未上传
Maven Central；独立消费者从隔离的文件系统 Maven 仓库解析该坐标。

## 1. 制品、依赖与隔离消费

候选坐标与工具链保持仓库锁定值：

- Kotlin 2.4.21，Compose Multiplatform 1.12.2，Material 3 1.9.0；
- AGP 9.3.1 / Gradle 9.5.0 / JDK 21；
- Android compile/target SDK 37，minSdk 24，Build Tools 36.0.0；
- iOS 最低版本 17.5，Xcode 26.4.1 / iOS SDK 26.4；
- LiquidGlass 1.0.0，候选版本 `0.1.0`。

消费者只发布到临时文件系统 Maven 仓库，不上传正式仓库：

```sh
scratch=$(mktemp -d)
export ORG_GRADLE_PROJECT_distributionRepository="$scratch/maven"
export GRADLE_USER_HOME="$scratch/producer-gradle"
./gradlew :adaptiveglass-core:publishKotlinMultiplatformPublicationToDistributionRepository \
  :adaptiveglass-core:publishAndroidPublicationToDistributionRepository \
  :adaptiveglass-material3:publishKotlinMultiplatformPublicationToDistributionRepository \
  :adaptiveglass-material3:publishAndroidPublicationToDistributionRepository
python ci/audit-publication.py "$ORG_GRADLE_PROJECT_distributionRepository" "$PWD" android

cp -R experiments/distribution-consumer "$scratch/consumer"
cd "$scratch/consumer"
export GRADLE_USER_HOME="$scratch/consumer-gradle"
./gradlew :shared:testAndroidHostTest :androidApp:checkDebugAarMetadata :androidApp:assembleDebug \
  :androidApp:dependencies --configuration debugRuntimeClasspath
```

Linux 构建可使用已有的 Central mirror 参数；macOS 把发布任务换成
`publishAllPublicationsToDistributionRepository` 并给审计脚本传 `apple`。Apple 消费者由
`shared` 生成静态 `DistributionConsumerShared.framework`，经现有 Xcode 直接集成链接；不引入
SwiftPM、动态 framework 或全局 Swift 工厂注册。通用完整流程及历史 G0 证据见
[Build and verify](development.md) 和 [Distribution G0](spikes/distribution.md)。

## 2. Android 消费者接入

### 2.1 消费者持有的状态

`shared/src/androidMain/.../AndroidConsumerNavigationState.kt` 明确由宿主应用持有：

- 当前选中的一级目的地 `selectedTab`；
- 一级目的地切换历史 `history`；
- 每个 Tab 各自的路由栈 `stacks`（根页面和可重复 push 的 `detail`）；
- 逐项禁用状态、主题、Material/Floating 布局、RTL、host 选择；
- raw/accepted 回调和重选/返回计数，仅用于演示宿主策略和验证。

组件本身不持有这些状态、不处理 Back、不导航。`AndroidConsumerNavigation.kt` 只把状态映射
到 `GlassNavigationItem` 并转交点击回调。每次选择/重选都由宿主决定；本示例在重选当前
目的地时滚动到顶部，禁用项的 `raw` 计数也只由宿主负责（用于证明组件没有泄漏已禁用点击）。

### 2.2 Material 与 Floating 布局

两者共用同一组 `GlassNavigationItem`；选择显式传入 `GlassNavigationLayout`：

```kotlin
GlassNavigationBar(
    host = host,
    items = items,
    layout = if (state.layout == ConsumerNavigationLayout.Floating) {
        GlassNavigationLayout.Floating
    } else {
        GlassNavigationLayout.Material
    },
)
```

原来的四参数入口仍是 Material 默认值，已有消费者无需改动。`host` 由消费者选择：
`GlassHost.AndroidBackdrop` 配合外层 `GlassControlsBackdrop(background, dark)` 表示提供
玻璃背景；`GlassHost.None`（或 Android 上错配的 `UIKitOverlay`）会让组件退到非玻璃的
Material/Floating fallback。单独调用 `glassMaterialFor(host)` 只能查询路径，不能证明已经
绘制完成。布局和事件实现均委托给已验收的 RIN-52 API，本消费者不复制 shader、玻璃材质或
上游交互。

推荐始终把导航栏放在 `Scaffold.bottomBar`，把 `Scaffold` 的 `padding` 交给滚动内容：

```kotlin
GlassControlsBackdrop(background = scheme.surface, dark = state.dark) {
    Scaffold(
        containerColor = Color.Transparent,
        bottomBar = {
            GlassNavigationBar(host = host, items = items, layout = layout)
        },
    ) { padding ->
        Column(
            Modifier.fillMaxSize().verticalScroll(scrollState).padding(padding),
        ) { /* content */ }
    }
}
```

不要再次叠加底部 bar 高度或底部系统 inset；示例的屏幕状态行会显示 `statusTop`、
`navigationBottom`、`paddingTop`、`paddingBottom` 便于核对。

### 2.3 生命周期、返回与降级

- `BackHandler(enabled = state.canGoBack)` 由消费者安装；先清当前 Tab 的 `detail` 栈，再
  回到上一个一级目的地。组件不安装 BackHandler。
- 主题由消费者的 `MaterialTheme` 与 `GlassControlsBackdrop(dark=...)` 驱动。
- `LocalLayoutDirection.Rtl` 时 Floating 自动使用现有 `FloatingMaterialFallback`，镜像
  item 顺序和点击目标、保留禁用语义，不提交透镜拖动；这不是上游液态玻璃的原生 RTL 支持。
- API 33+ 且 host 匹配时 `actual=AndroidAgsl`；API 24–32 为上游非采样
  `AndroidVisualFallback`；不支持/错配的 host 为 `Unavailable` 并使用非玻璃布局。
- 示例用 `rememberSaveable` 保存宿主模型；`Recreate` 验证 Activity 重建后的选择、历史、
  每 Tab 栈、主题、禁用和计数恢复。
- 页面切换使用 `DisposableEffect` 观察内容 entry 的进入/销毁，记录 `created/disposed/active`
  和 `AGConsumerNav` 日志。它证明 Compose 内容生命周期回调，**不是**堆泄漏证明或 soak。

### 2.4 启动和定向验证

默认启动仍是原有控件示例；导航示例通过显式 extra 启动：

```sh
adb shell am start -W -n moe.rinn.adaptiveglass.consumer.android/.MainActivity \
  --ez consumer-navigation true \
  --es navigation-layout floating \
  --es navigation-host android
```

可选初始参数：`--es navigation-layout material`、`--es navigation-host none`、
`--ez navigation-rtl true`。运行中可切换主题、禁用/启用 Library、切换布局、切换 RTL、
切换 host、打开/返回 detail、重建 Activity。

Android 定向验证使用独立消费者 APK（传发布候选构建出来的复制消费者产物）：

```sh
python experiments/distribution-consumer/androidApp/verify-navigation-emulator.py \
  --serial <device-or-emulator> \
  --apk <isolated-consumer>/androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-54/<android-target>
```

脚本只驱动公开 UI/launcher，不修改系统设置；记录核验过的本地/安装 APK SHA-256、环境、
UI 树、截图、输入日志和 `AGConsumerNav` 生命周期日志。它覆盖新建消费者路径：Material 与
Floating、AGSL 与低 API/错配 host 降级、RTL 自动降级、选中/重选/禁用、嵌套详情与返回、
Activity 重建、重复进退出和 Compose entry 计数。组件级语义/像素/insets 全矩阵沿用 RIN-52，
不在消费者中重复。

## 3. Apple 消费者接入

### 3.1 UIKit 与 CMP 的所有权边界

Apple 示例是消费者自己的 SwiftUI `@main App`：默认显示原有控件示例；传入
`--consumer-navigation` 时通过 `ConsumerNativeNavigationHostView`（`UIViewControllerRepresentable`）
挂载 Swift UIKit 宿主。宿主位于
`iosApp/ConsumerNativeNavigationHost.swift`，是**消费者示例级代码**，不是
`adaptiveglass-*` 的公共 API：

- `UITabBarController` 持有 tab 栏和 `selectedIndex`，`shouldSelect` 对当前已选 tab 返回
  false，避免重复选中触发 UIKit 默认弹回 root；
- 每个 tab 一个 `UINavigationController`，其 `viewControllers` 是导航栈唯一来源；
  Swift/Compose 只读取快照，通过明确闭包发出 push/pop/theme/rebuild 意图；
- Compose Multiplatform 的 `ComposeUIViewController` 仅提供页面内容，不创建或绘制原生
  `UITabBar`/`UINavigationBar`，不重绘系统栏，不注册全局路由；
- SwiftUI 只做 `UIViewControllerRepresentable` 容器；宿主可嵌入现有应用任意容器 VC。

Kotlin 侧 `shared/src/iosMain/.../ConsumerNavigationContent.kt` 提供
`ConsumerNavigationContent`（持有 Compose 控制器和只读 host 状态镜像）及
`consumerNavigationContent(onOpenRoute, onPopRequest, onToggleThemeRequest, onRebuildRequest, onInspectRequest)`。
Swift 闭包弱引用宿主；内容 StateHolder 与 Swift 控制器对象分离，避免保留环。

### 3.2 页面、主题、安全区和返回

- 演示 Tab：Home、Gallery、Settings；push 路由：`detail`（可嵌套同 route id 的新实例）。
- Compose 页面显示 `Host:`、`Safe area:`、真实 Compose 按钮及 `Native:` 检查摘要；所有导航、
  栈、选中、主题和重建都通过宿主完成。`Compose tap`/`Open detail` 等是真实 Compose 回调。
- 宿主用 `overrideUserInterfaceStyle` 设置原生 bar trait，并镜像到 Compose；iOS 26+ 使用
  系统原生效果，iOS 17.5–25 使用系统原生导航与旧系统材质，不模仿新玻璃外观。
- 宿主在 `viewSafeAreaInsetsDidChange` / `viewDidLayoutSubviews` 把 route view 的安全区发给
  Compose；Compose 显示 `WindowInsets.safeDrawing` 并应用 `safeDrawingPadding()`。顶部数值
  在两代系统上不要求严格相等，底部数值应一致。
- `Pop via host`、系统返回按钮和完整布局的返回路径都由 UIKit 栈管理。消费者示例不实现新的
  手势识别器。

### 3.3 CMP 1.12.2 重新挂载 workaround 与限制

RIN-53 已确认固定 CMP 1.12.2 在原生 push/pop 或 tab 切回后可能出现输入/重绘停滞。消费者示例
沿用其 sample 级 workaround：保留 route VC 和外部 Kotlin state holder，再次显示时分离
Compose 子控制器，等待 0.9 秒后按约束重新加入并重新交付 appearance；延迟任务带 generation、
在离开/销毁时取消，并且只在当前选中 tab 栈顶且过渡结束时安装。

这带来以下**必须保留已知限制**：

- composition-local `remember` 状态不保证在保留路由重新显示后继续存在；需要跨重挂载的状态
  应放在 composition 外（如本示例的 StateHolder）或自己的 saved-state 机制；
- 0.9 秒是固定 CMP 1.12.2 的示例级处理，升级 CMP 必须重新验证；不是稳定版支持声明；
- 宿主类型和状态机属于示例/消费者代码，不晋升为库 API，不修改公共 ABI；
- 恢复仅指宿主自己的快照重建与测试用 `UserDefaults` `--consumer-navigation-persist/restore`
  脚手架，**不是** UIKit `UIStateRestoring` 或完整进程/scene restoration；不保证任意 Compose
  状态、路由参数或深链恢复。

### 3.4 启动、验证与 Device build

消费者 iOS 默认仍是控件示例；导航示例参数：

```sh
# 自动 CI（macOS-26 arm64, Xcode 26.4.1）中 verify.sh 会复制消费者并运行
bash iosApp/ci/verify.sh "$PWD/ios-evidence"
```

`verify.sh` 先从隔离 Maven 仓库链接 `DistributionConsumerShared` 的两个 arm64 静态 slice，
检查 iOS 17.5 最低版本、弱 `UIGlassEffect` 导入和单一工厂符号，再做 unsigned arm64 device
编译链接；它们只是**编译/链接**，不是物理 iPhone 运行。随后它在同一 job、同一次隔离发布与
构建中**先运行原有门禁，再增量运行新增导航门禁**，两类测试都必须在 iOS 26.4.1 与 iOS 17.5
Simulator 通过：

- **保留的原独立消费者玻璃控件门禁**：`DistributionTests.testGlassOverChangingComposeContent`
  与 `testDarkAppearance`（由 `test_on`/`test_runtime` 执行）。它在两代运行时断言
  `UIGlassEffect`/`UIBlurEffect` 的 `Glass +1`、`Add drop`、`GlassSurface` factory 日志、
  浅色释放日志、深色真实运行、各自 `Executed 1 test, with 0 failures`，并导出测试附件与
  `AdaptiveGlass distribution` 日志。这是既有 External Distribution CI 回归门禁，不能以
  Mach-O 符号检查或 sample CI 替代，也未因新增导航测试而退役。
- **新增导航门禁**：`ConsumerNavigationTests` 的
  `testConsumerNavigationIntegration`、`testConsumerNavigationRestoresStateAcrossRelaunch`
  各代运行一次，导出附件并检查 `Executed 2 tests, with 0 failures`。它只增加覆盖，不替换
  原有玻璃控件门禁；原 `DistributionTests` 的断言、两代运行时与 factory/release 日志验证
  保持有效，job timeout 由 55 分钟调整为 90 分钟以容纳两套自动门禁，仍只做一次 producer
  发布与消费者构建。

`--consumer-navigation-persist` 与 `--consumer-navigation-restore` 只用于导航重启恢复场景，
不是公共 API。

## 4. 已知限制与未验证范围

本任务的新增验收证据只针对新增双平台消费者集成路径，复用 RIN-52/RIN-53 已验收组件证据：

- 不以手动重跑组件级完整矩阵、像素/性能测量或 ABI 正负门禁作为新增验收依据；当前无公共
  API/ABI 改动，不更新 dump。**但 External Distribution 中既有的独立消费者 Apple 玻璃
  控件门禁仍保留为自动回归门禁**，会在后续自动 CI 中与新增导航门禁一同执行。
- Android 真机/模拟器证据覆盖代表性 API 34 AGSL 物理设备和 API 24 非采样回退；其他 API
  和设备矩阵沿用 RIN-52。没有新的 TalkBack 遍历、键盘焦点顺序、RTL 上游玻璃支持、性能或
  soak 结论。`DisposableEffect` entry 计数不是泄漏证明。
- iOS Simulator 覆盖 iOS 26.4.1 与 17.5 两代代表运行时；iOS 18–25、iPad、横屏/RTL、Dynamic
  Type、真实 VoiceOver/Reduce Motion/Reduce Transparency、系统动态切换外观、取消的交互式
  drag 等不在本消费者增量验收范围；保留 RIN-53 对应限制。
- 物理 iPhone、真实 TalkBack/VoiceOver、长时 soak、性能/GPU 时间等仍属于
  RIN-95/RIN-96 或后续验证，不是本任务通过条件。未发布正式制品，未启用 MyCHU 生产
  AdaptiveGlass，未实现 RIN-55 的公共 API 冻结。
