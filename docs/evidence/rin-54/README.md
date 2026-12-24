# RIN-54 双平台导航独立消费者证据

本目录保存 RIN-54 当时的消费者集成证据。该次运行使用的坐标是
`0.0.0-rin67.1`；当前检入版本是 `0.1.0`，当前独立消费者证据见
[0.1.0-prep](../0.1.0-prep/README.md)。固定基线为实际 main
`bedaefe5ebd96ebaed1548dee5bca9e296a63da9`，最终代码与测试提交为
`b6951e2d9f61c2d09aab44b4ffdb4afebb886ba2`。证据只覆盖新增消费者路径；RIN-52/RIN-53
已验收的组件级矩阵、ABI 正负门禁及历史截图/日志未修改、未重复执行。

## 1. 制品来源、依赖与哈希

- 候选坐标：`moe.rinn.adaptiveglass:adaptiveglass-material3:0.0.0-rin67.1`（GMM 解析到
  Android AAR 或对应 Apple KLIB；传递 `adaptiveglass-core` 和 LiquidGlass 1.0.0）。
- 隔离发布：文件系统临时 Maven 仓库 + 独立 producer/consumer Gradle User Home；
  `logs/publish-android.txt`、`logs/publication.txt` 与 `candidate-artifacts.json` 记录
  逐文件 SHA-256。完整 Apple CI 发布审计在 `logs/ios-publication.txt`。
- 本地 Android 候选核心哈希：
  - `adaptiveglass-material3-0.0.0-rin67.1.jar`：`827589ac05354edc759d08a90eea1571897dc5f1fd1ad732a60b458a266cc8b7`
  - `adaptiveglass-material3-android-0.0.0-rin67.1.aar`：`8ca71c0ba4bb46f2bd7cc6e41fe0e1a74ab01e1b2f94d72473b7859f51811d1e`
  - `adaptiveglass-core-0.0.0-rin67.1.jar`：`167cefef942c0a0e07215838f62ede4f555283d72ef06ae0cc0dbfff21752ec2`
  - `adaptiveglass-core-android-0.0.0-rin67.1.aar`：`203dc30ae2acca8b176355f79def2e24e8b329bfc1c45a72787d577cfae912fc`
- 本地发布在 commit `0504996…` 执行，Android 消费者从独立复制目录构建；最终代码提交
  `b6951e2…` 相对该构建仅改动 Apple UI test 断言、verifier 日志路径脱敏与文档。相同源码
  重新构建的消费者 APK 哈希一致：
  `208a27c0b82860b75011e1efe28e40e67d0ffed6de3bd4b442284be3ef51d2b1`（12,373,250 bytes）。
  两次 Android 目标运行的本地/安装 APK 读回哈希均相同。
- Apple External Distribution CI（run `51335960917`）的 `apple-distribution` artifact
  digest 为 `sha256:9b1e170e391018109168fe4a8ce6cbccca07201b2d930ec8832962cfdaf9ce8f`
  （16,442,484 bytes）；`android-distribution` artifact digest 为
  `sha256:fef5e2e60866d58998e12b620ceb554f4464882e51d1d560a48607e2bbd4203c`
  （12,113,745 bytes）。逐项 manifest 与哈希见 `provenance.json`。

> pull_request 工作流的 `actions/checkout` 使用 PR 合成 merge checkout；该次 Apple artifact
> 的 `toolchain.txt` 记录为 `5a5aa8578cf2a179ad10be6b2da12979fbdab819`，其 PR head 是
> `b6951e2d9f61c2d09aab44b4ffdb4afebb886ba2`，两者均记录在 provenance 中。

## 2. Android 定向验证 — Pass

验收命令：

```sh
python experiments/distribution-consumer/androidApp/verify-navigation-emulator.py \
  --serial <dedicated-device-or-emulator> --apk <isolated-consumer-apk> \
  --evidence docs/evidence/rin-54/<target>
```

脚本只驱动独立消费者 APK 的公开 launcher/UI，不修改系统设置；记录 UI Automator XML、截图、
输入日志、`AGConsumerNav` 生命周期日志、环境和 APK 哈希。每目标 519 条 checkpoint，
`run.json` 均为 `passed=true, failures=[]`。

| 目标 | 环境 | 实际路径 | 结果 |
| --- | --- | --- | --- |
| [`android-api34-physical`](android-api34-physical/run.json) | **物理** Redmi K30 Pro Zoom Edition，Android 14 / API 34，arm64-v8a，user build，1080×2400 @440dpi | `AndroidAgsl` | **Pass**，519 checks |
| [`android-api24-emulator`](android-api24-emulator/run.json) | 专用 AVD `rin49-api24`，Android 7.0 / API 24，x86_64 userdebug，1080×2400 @420dpi | `AndroidVisualFallback` | **Pass**，519 checks |

两目标均实际检查：

- Floating 初始玻璃/非采样降级渲染可进入、4 项可访问名/selected/enabled/focusable 正确、
  48dp 目标、capsule 横向留白与非重叠；`Scaffold` 顶部 padding 等于 status inset、底部
  padding 等于 bar 高度一次（Floating 78dp + nav inset，Material 80dp + nav inset）。
- 切换 Discover→Library→重复 Library→Home 的选中/历史/raw 与 accepted 计数；重复选择不重建
  当前 Compose entry，并触发消费者自己的 scroll-to-top 信号。
- 消费者持有的 `home/detail`、`home/detail/detail` 栈；系统 Back 两次、UI Back、
  `DisposableEffect` entry 的 `created/disposed/active`（两轮 enter/exit 后 +4/+4、active=1）。
- Library 禁用时点击零 raw/accepted、状态不变；点击可用 Profile 正常；恢复 Library 后
  enabled 点击恢复。
- 明暗主题切换；**Floating RTL 自动降级**后四项物理位置镜像（Profile 最左、Home 最右），
  逻辑点击命中 Discover，横跨 fallback 的拖动不提交、不改变状态（不宣称上游玻璃 RTL 支持）。
- 不支持 host（`None`→`Unavailable`）的 Floating/Material 非玻璃 fallback，以及 Material
  的 AGSL/旧 API fallback；glass 可用性与 fallback 控件可操作性均实测。
- `Recreate` 后恢复 host/layout/rtl/theme/selected/route/depth/stacks/history/raw/accepted/
  reselect/back；日志记录 `activity created restored=true`，重建后一次点击仅 +1。
- 两轮 `force-stop`/重新启动后回到干净初始 host 状态；`logs/crash.txt` 均为空。

`android-host-tests/…xml` 为独立消费者 `:shared:testAndroidHostTest` 的 9/9 测试结果。
证据目录中 `run.json` 保存逐 checkpoint，`environment.json` 保存脱敏设备指纹/分辨率/密度，
`inputs.log` 仅记录动作（不含 serial、本机绝对路径）。

## 3. Apple 定向验证 — Pass

工作流：External Distribution Experiment pull_request
[51335960917](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51335960917)，
PR head `b6951e2d9f61c2d09aab44b4ffdb4afebb886ba2`，两个 job 均 success：

- Android job `158594809510`：Clean Maven publication and Android consumer。
- Apple job `158594809877`：Clean Maven publication and iOS consumer。

Apple job 在两代 Simulator 上各运行 2 条 `ConsumerNavigationTests`，均
`Executed 2 tests, with 0 failures (0 unexpected)`：

| 运行时 | 测试 | 结果 | Safe Area（host / Compose） |
| --- | --- | --- | --- |
| iOS 26.4.1 Simulator（iPhone 17，arm64） | `testConsumerNavigationIntegration` + `testConsumerNavigationRestoresStateAcrossRelaunch` | **Pass 2/2**，229.443s | top 64/64，bottom 83/83 |
| iOS 17.5 Simulator（iPhone 13，arm64） | 同上 | **Pass 2/2**，173.129s | top 44/47，bottom 49/49 |

`ios26.4.1-simulator/` 与 `ios17.5-simulator/` 保存从 xcresult 按可读名称导出的 7 张截图、
4 份 native UI tree、4 份 action log 与 test summary/runtime host-event 日志。可核对的关键事实：

- 原生 `UITabBarController` + 每 Tab `UINavigationController` 存在；初始 `created=3`、
  `alive=3`、`released=0`，`navBar=UINavigationBar`、`tabBar=UITabBar`、`popGesture=true`、
  `topChildren=1`。
- Compose 真实回调：初始 `Compose tap` 0→1；经系统 Back 返回已保留 detail 页面后再次点击
  独立 detail 的 Compose 回调成功；切换 Home/Gallery tab 后保留栈与 Compose state 仍在。
- 重复选择当前 Tab：`selectAsked` 2→3，`tabSelected` 保持 2，
  `stackTokens=1/4`、`route=detail depth=1`、`created` 不变；`tab-reselect-ignored:home`。
- 系统返回按钮从 depth 2→1 后，`remountScheduled=1/remountInstalled=1`、`created=5`、
  `released=1`、`alive=4`、`topChildren=1`，随后 Compose 回调仍响应。
- 两轮 push/pop 后 `created=8 released=5 alive=3 liveControllers=3 liveContents=3 topChildren=1`。
- 深色主题下重建宿主：`gen=2 style=dark navStyle=dark tabStyle=dark stack=gallery/detail
  stackTokens=11/12 rebuilds=1 created=13 released=9 alive=4`；旧 token 1/2/3/9 释放，新
  token 10–13 存活；随后 host pop 后 `alive=3 released=10`。
- 重启恢复：`--consumer-navigation-persist` 保存 Gallery/Detail/dark，`--consumer-navigation-restore`
  后 `tab=gallery route=detail depth=1 stack=gallery/detail style=dark`、`created=4 alive=4`；
  恢复后 Compose tap 成功、主题切回 light、Pop via host 后 `alive=3 released=1`。
- iOS 17.5 的 Safe Area 顶部 host/Compose 为 44/47，底部均为 49；iOS 26 为 64/64 与 83/83。
  这与 RIN-53 已记录的运行时差异一致，不作两边顶部数值严格相等的断言。

**Device（Pass 仅编译/链接，不是真机运行）**：同一 CI job 完成 unsigned arm64 iPhoneOS
编译链接；`logs/ios-device-macho.txt` 为 `platform IOS`、`minos 17.5`、`sdk 26.4`；
`logs/ios-device-glass-import.txt` 为 weak external `_OBJC_CLASS_$_UIGlassEffect`；
`logs/ios-device-swift-factory.txt` 为 self factory `AGGlassEffectFactory` 单符号。
未安装、未在物理 iPhone 运行。

## 4. CI、失败记录与审查范围

代码与测试提交 `b6951e2` 的自动 push [Build samples 51335952497](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51335952497)
3/3 success（Android、iOS Device、iOS Simulator）；同一提交的 pull_request
[External distribution 51335960917](https://github.com/RinnMoe/AdaptiveGlass/actions/runs/51335960917)
2/2 success。上述验证均复用原 RIN-52/RIN-53 组件矩阵；未手动 dispatch/rerun。

透明记录：

- 初始 `1711a25` 的 Apple 外部消费者 job 编译失败于缺少
  `platform.UIKit.UIViewController` import，已由 `9ef04a6` 修复。
- `90c6b96` 的 Apple 外部消费者 job 第一条 UI test 失败于测试期望把不同 route 的
  Compose tap 计数混在一起；`b6951e2` 修正 per-route 期望后两代 Simulator 2/2 均通过。
- `b6951e2` 的 pull_request Build samples（run `51335960711`）在未改动的 sample 测试
  `AppleNavigationHostTests.testAppleNavigationConsecutiveNativeBacksDuringPendingRemountRecover`
  上失败 1 次；同 commit 的 push Build samples 3/3 与 Apple 外部消费者测试通过，未将该既有
  sample 测试计作 RIN-54 失败，也没有手动 rerun 或为它改动 RIN-54 代码。
- 被新提交取代的旧推送/PR 运行已发起取消以释放 runner；没有被用于最终结论。

最终 docs/evidence 提交之后的自动 CI 结果记录在 Draft PR #16 与 Linear RIN-54 的交付评论中；
evidence 目录以测试过的代码提交 `b6951e2` 对应的事实为准。接入说明与已知限制见
[consumer-navigation-integration.md](../../consumer-navigation-integration.md)。
