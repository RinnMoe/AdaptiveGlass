# Android Floating glass navigation

RIN-52 · G3.1 incremental delivery. This document covers the **Floating** layout added on
top of the independently reviewed Material baseline at
`f730e030b4fa1cd5a0d00ab52cdb6daba9a8d020`. The original Material contract, its evidence
and its limitations in [Android glass navigation](glass-navigation-android.md) remain
valid; this increment does not replace them or repeat the historical full matrix.

## One component, two layouts

The original four-parameter entry point is unchanged in name, parameters and JVM/Compose
signature, and still defaults to the full-width Material bar:

```kotlin
GlassNavigationBar(host = host, items = items, modifier = modifier, windowInsets = windowInsets)
```

The additive layout overload uses the same [GlassNavigationItem](glass-navigation-android.md)
contract:

```kotlin
@ExperimentalAdaptiveGlassApi
enum class GlassNavigationLayout { Material, Floating }

@ExperimentalAdaptiveGlassApi
@Composable
fun GlassNavigationBar(
    host: GlassHost,
    items: List<GlassNavigationItem>,
    layout: GlassNavigationLayout,
    modifier: Modifier = Modifier,
    windowInsets: WindowInsets = NavigationBarDefaults.windowInsets,
)
```

```kotlin
GlassNavigationBar(
    host = GlassHost.AndroidBackdrop,
    items = destinations,
    layout = GlassNavigationLayout.Floating,
)
```

- **Default compatibility:** an existing caller keeps compiling and resolves to the
  original Material function and the same JVM signature. `layout` is a required parameter
  on the new overload, so calls that omit it are not ambiguous. `GlassNavigationLayout.Material`
  delegates to the reviewed Material implementation. There is no `expect`/`actual`, no
  common-metadata or iOS declaration and no new module dependency.
- **Same state contract:** consumers still supply each item's icon slot, visible `label`,
  accessible `contentDescription`, `selected`, `enabled` and `onClick`. Floating does not
  hold selected state, route, stack or Back; `onClick` still fires once per enabled
  activation and is still delivered when the selected item is activated again. The probe's
  host-owned stack and scroll-to-top-on-reselect policy are unchanged.
- **Floating precondition:** Floating is a lens bar and expects **exactly one selected
  item**. This mirrors upstream: if none is selected the lens visually rests on index 0; if
  several are selected, the first is the lens index. The overlay's `selected` flags are the
  caller's per-item flags. Provide one selected item (as every probe/verification scenario
  does); zero/multiple selection is not a supported Floating state.

## Upstream investigation and the thin adapter

The pinned artifacts were LiquidGlass 1.0.0 (`liquidglass-material3-android` SHA-256
`4db5cda7f130a91aeb85fed81b201be6e27b2d122b54b3e439ca28dc46ac4f26`; `liquidglass-android`
SHA-256 `383adfa5a429f485fe428c5aaf403634ac3235ac4ed2c2339a6cac8bd977fffd`). The relevant
upstream facts are:

- `NavigationBar(layout = GlassLayout.Ios)` is an adapter over `GlassTabBar`. It does not
  expose `motionEnabled`, `interactionSource` or `accessory` to this wrapper, and its
  `containerColor`/`tonalElevation` apply only to `GlassLayout.Material`.
- The Ios adapter's layout is a `Row` filled to the window width, with
  `windowInsetsPadding(windowInsets)` followed by `padding(horizontal = 20.dp, vertical = 8.dp)`,
  containing `GlassTabBar(style = GlassTabBarStyle.Calm(dark).copy(height = 62.dp))`.
  `GlassTabBarStyle.Calm` uses a capsule shape (`RoundedCornerShape(percent = 50)`), content
  padding 6 dp, an inset selection pill at rest and a held glass lens with drag/fling.
- `GlassTabBar`'s per-item `Modifier.selectable` has **no enabled parameter**. Its wrapper
  (`NavigationBar(Ios)` / its `onSelected`) only gates the callback when `slot.enabled` is
  false. Its visual colors do use the disabled colors, but the selectable root advertised
  `enabled=true` for a disabled item in the observed Compose/M3 tree.
- `GlassTabBar` is composed in `LiquidGlassTheme`'s portal/overlay above the call-site
  subtree (via the internal `GlassPortal`). Modifiers applied at the call site do not reach
  that portal content, and Compose's uncovered-semantics tree drops call-site semantics in
  the same area because the portal content is drawn above it.
- Upstream's item content is drawn twice on the shader path (`selected=false` for the bar
  copy and `selected=true` for the lens copy); once with the real selection where AGSL is
  unavailable. The public `GlassOverlay` API is a supported way to add an overlay above
  portal content; `GlassTabBar` itself is a public upstream entry point.

The Floating wrapper therefore calls the public `GlassTabBar` directly with the same
`Row`/insets/62 dp/Calm shape parameters (a small layout adapter, not a shader or
glass-effect copy), so that it can pass `motionEnabled = items.all { it.enabled }`.
It does not reimplement the glass material, lens optics, gesture recognizer or item art.
It does not expose the upstream accessory and does not accept an interaction source.

### Disabled items and gesture gating

The important departure from the naive Ios wrapper is deliberate:

- When **every** item is enabled, `motionEnabled=true`: the real upstream lens is live. A
  tap is the item's clickable once; a horizontal drag previews the tab under the lens and
  commits **once on release**; a gesture that is taken over/cancelled (vertical scroll,
  CANCEL, another pointer/node loss) does not commit and the lens settles back to the host
  selection. This is the upstream `GlassTabBar` contract, source-inspected and exercised
  with real `input swipe` and `input motionevent DOWN/MOVE/CANCEL` on the targets below.
- When **any** item is disabled, the wrapper sets `motionEnabled=false`. Upstream then
  draws no held lens/drag/fling; the resting selection indicator remains. This avoids a
  disabled slot becoming a drag preview or commit target and is the documented thin
  adaptation for upstream's missing per-item enabled target. Taps on disabled slots are
  rejected by the wrapper's `onSelected` gate **before** the consumer callback, and the
  item is drawn in the disabled color; re-enabling all items restores motion immediately.
- The adapter also exposes correct accessibility semantics (next section). A disabled
  Floating item's accessible root is `enabled=false`, `focusable=false`, has no OnClick
  action and no echo in raw or accepted callback counts. This is not merely the consumer
  ignoring an accepted callback: in the probe, `AndroidNavigationProbeState.onItemClicked`
  increments its independent raw counter before any enabled gate, and the verifier asserts
  raw **and** accepted stay unchanged.

The disabled-state tests cover real taps on all four items and a real horizontal drag while
disabled, then re-enable and a normal tap. When enabled, a tap and a reselect each produce
exactly one raw = accepted increment; a drag commit produces exactly one; a CANCEL
produces none. The upstream lens is expected to be present as a real glass surface on
AGSL targets and as the same upstream non-sampling fallback on API 24–32. Finer fling
velocity thresholds and persistent finger previews were not separately measured.

### Accessibility: a same-bounds GlassOverlay layer

Because the upstream `GlassTabBar` selectable receives no `enabled`, and because the
portal content lives above the call-site tree, the Floating path adds a public
`GlassOverlay` layer with four transparent, same-bounds semantic nodes (one per item slot,
no `pointerInput`):

- role Tab, `contentDescription` = the item's accessible name, `selected` from the
  consumer, `focusable(enabled = item.enabled)`, `onClick` for enabled items and
  `disabled()` / no OnClick for disabled items;
- composed **after** `GlassTabBar`, so it is the topmost covering node in Compose's
  covered-semantics calculation. The incomplete upstream selectable nodes are thereby
  hidden from the accessibility tree while the real portal `GlassTabBar` still receives
  all touch and drag input;
- item bounds come from measured call-site geometry and the window position of the
  overlay root. A zero-size guard wraps the `GlassOverlay` call; when there is no
  `LiquidGlassTheme`, `GlassOverlay` composes in place instead of as an overlay, so the
  guard plus a bounds-agreement gate skips the adapter entirely. The missing-backdrop
  warning path therefore retains its layout and upstream in-place fallback semantics
  without mispositioned duplicates (it is a documented misuse path, not the accessible
  Floating contract).

Observed in the UI Automator tree: the four accessible nodes appear as Views with the
expected `content-desc`, bounds equal to item slots, selected/enabled state correct and
`focusable=true` for enabled items. As with the reviewed Material implementation, the
**selected** node shows `selected=true` but `clickable=false` in the UI Automator dump in
this Compose/M3 runtime (non-selected enabled nodes show `clickable=true`); real touch on
the selected slot still delivers one raw callback (reselect). The disabled nodes have no
click and `enabled=false`, `focusable=false`. This is a tree/real-touch observation, not a
TalkBack traversal: TalkBack focus order/double-tap activation and keyboard focus order
remain **not tested**, exactly as for the Material baseline. Do not read this section as
full accessibility compliance.

## Rendering, host and fallback paths

| Situation | Floating result |
| --- | --- |
| `GlassHost.AndroidBackdrop` inside `GlassControlsBackdrop`/`LiquidGlassTheme`, API 33+ | real upstream `GlassTabBar` AGSL path: capsule, resting pill and lens; backdrop sampling measured |
| **`LocalLayoutDirection.Rtl`** (any API/host, Floating only) | **automatic RTL degradation to the existing non-glass `FloatingMaterialFallback`**: same floating capsule geometry, MaterialTheme colors, insets and per-item enabled/Tab semantics; mirrored item order; no upstream `GlassTabBar`, no lens or drag. This is RTL fallback support, **not native upstream glass RTL support** |
| Same host/theme, API 24–32 | the same upstream `GlassTabBar` non-sampling visual fallback; capsule/layout/controls remain, no backdrop read/refract (upstream `GlassStyle.fallbackSurface = 0xF2141416`, ~94.9% alpha, gives a tiny bleed) |
| `GlassHost.None` or `GlassHost.UIKitOverlay` (Android mismatch, `glassMaterialFor(host) == Unavailable`) | non-glass **Floating** Material capsule fallback: same outer Row/insets/62 dp/6 dp content padding, `surface` capsule, capsule `secondaryContainer` selection and `onSurface`/`onSecondaryContainer` content; same item contract and one-callback taps |
| Correct host but no enclosing `GlassControlsBackdrop`/`LiquidGlassTheme` | upstream logs `LiquidGlass: glassEffect has no LiquidGlassTheme above it...` and draws its stand-in in place; the layout stays at the bottom after the zero-size guard, but the GlassOverlay accessibility adapter is skipped and this is **not** real glass. Do not use; add the backdrop |

`glassMaterialFor` is only an eligibility query; first paint can be later than composition.
No performance/first-paint target is claimed for Floating; no first-paint timing was used as
acceptance evidence in this increment.

## Metrics, insets and measured geometry

Floating derives its geometry from the upstream adapter (screen px; `dp` values are
Compose density-rounded, so expected bounds can differ by 1–2 px):

- outer Row: full window width, bottom at window bottom; height = 78 dp + bottom inset
  (62 dp capsule + 8 dp top + 8 dp bottom);
- capsule: left/right = window edge + horizontal inset + 20 dp; top = outer top + 8 dp;
  bottom = window bottom − bottom inset − 8 dp; height = 62 dp; shape capsule
  (`RoundedCornerShape(percent=50)`);
- item row: capsule inset by 6 dp horizontal, full capsule height; four equal slots;
  every item is ≥48 dp in the tested configurations.

`windowInsets` defaults to `NavigationBarDefaults.windowInsets` (horizontal and bottom
system bars) and is applied by the outer Row before the 20/8 dp spacing. The system bottom
inset is below the capsule's 8 dp bottom margin; the capsule never overlaps it. Horizontal
cutout/navigation insets shrink the capsule from the corresponding side. Scaffold content
padding is `bottom == outer Floating height` and `top == status-bar inset`; that is the only
bottom padding the probe adds (the Scaffold `PaddingValues` is passed to the scroll
content). A consuming screen should do the same and not stack another inset/bar-height pad.

Measured snapshots (final run values are in each target's `run.json` / `geometry`):

| Target | Density | Window / insets | Outer Row px | Capsule px | Item slots (first → last) |
| --- | --- | --- | --- | --- | --- |
| Physical Redmi, API 34, gesture | 2.75 | 1080×2400; status 87, nav bottom 0 | `0,2185,1080,2400` | `55,2207,1025,2378` (171 px = 62 dp) | `72…306` → `774…1008`, 234 px wide |
| API 35 AVD, gesture | 2.625 | 1080×2400; status 128, nav bottom 63 | `0,2132,1080,2400` | `52,2153,1028,2316` (163 px) | `69…304` → `775…1011`, 235/236 px |
| API 35 AVD, three-button | 2.625 | nav bottom 126 (gesture 63 → 126) | `0,2069,1080,2400` | `52,2090,1028,2253` | same x slots, bottom 2253 |
| API 35 AVD, landscape | 2.625 | 2400×1080; safeLeft 128, nav bottom 63 | `0,812,2400,1080` | `180,833,2348,996` | `196…730` → `1798…2332` |
| API 35 AVD, narrow 720×1600 | 2.625 | status 85, nav bottom 63 | `0,1332,720,1600` | `52,1353,668,1516` | `69…214` → `505…651`, 146 px (≈55.6 dp) |
| API 24 AVD, default three-button | 2.625 | 1080×2400; status 63, nav bottom 126 | `0,2069,1080,2400` | `52,2090,1028,2253` | `69…214` → `505…651` (narrow); portrait 234/235 px |
| API 24 AVD, landscape | 2.625 | 2400×1080; navRight 126, navBottom 0 | `0,875,2400,1080` | `52,896,2222,1059` | `68…602` → `1672…2206` |

API 35 landscape `padding.start=128`; API 24 landscape `padding.end=126`; both capsules
clear those insets by an additional 20 dp. At `font_scale=1.5` all targets kept four items,
all accessible names, 48 dp targets and one callback; the 62 dp capsule height and
geometry stayed intact (the label is single-line ellipsis). Darkness/theme, recreation and
rotation were checked on every Floating target.

### Sampling and rounded corners

After the probe shifts its striped backdrop by half a stripe (and tapping “Shift backdrop”),
the verifier compares screenshots over the capsule interior (excluding semicircular ends):

| Target | Interior MAE after shift | Corner patch MAE | Interpretation |
| --- | --- | --- | --- |
| Physical API 34 | **16.486** | 17.839 | AGSL samples the shifted backdrop; all four capsule corner patches also reveal the shifted background |
| API 35 AVD | **17.248** | 49.021 | same AGSL path |
| API 24 AVD | **0.624** | 45.334 | non-sampling upstream fallback (interior static, below 2.0 threshold); corner patches change like the background because the capsule has rounded (transparent) corners |

Corner patches are 8×8 px at the four corners of the capsule's bounding box; a 50%-rounded
capsule leaves those pixels to the backdrop. They are a shape check, not a glass shader
inspection. API 24–32 interior changes are small but nonzero due to upstream's
~94.9%-opaque fallback base; this is not sampling. No GPU timing, frame-rate, memory or
long-soak measurement was made or claimed.

## Verification and reproduction

The new verifier lives at
[`androidApp/verify-navigation-floating.py`](../androidApp/verify-navigation-floating.py)
and reuses the reviewed probe/log/UI parsing helpers. It is fail-closed and only changes
the settings it restores in `finally`:

```sh
python -m unittest discover -s androidApp -p 'test_verify_*.py' -v
python androidApp/verify-navigation-floating.py --serial <device-or-emulator> \
  --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
  --evidence docs/evidence/rin-52-floating/<target>
```

It launches `MainActivity --ez navigation-probe true --es navigation-layout floating` (with
optional `--es navigation-host none|uikit` and `--ez navigation-no-backdrop true`). The
Material regression uses the original verifier and omits the layout extra / uses
`--es navigation-layout material`. The probe also accepts `navigation-layout floating` for
manual inspection; its Material branch still calls the original four-argument entry point.

Targets covered in this increment:

| Target | Device / API | Mode | Result |
| --- | --- | --- | --- |
| Physical Redmi K30 Pro Zoom | Android 14 / API 34, arm64 SM8250, user build, 440 dpi | `AndroidAgsl`; gesture nav (nav bottom 0) | **PASS** |
| `rin49-api35` AVD | Android 15 / API 35, x86_64, SwiftShader, 420 dpi | `AndroidAgsl`; gesture + three-button; narrow | **PASS** |
| `rin49-api24` AVD | Android 7.0 / API 24, x86_64, SwiftShader, 420 dpi | `AndroidVisualFallback`; default three-button; settings rotation; narrow | **PASS** |
| Material targeted regression | Physical API 34, same APK | Original four-parameter Material path, old verifier | **PASS** |

The Floating verifier passed all of: initial geometry/semantics; capsule margins/rounded
corner pixel patches; AGSL/fallback sampling; selected semantics after switch; single
callback on tap, reselect and drag commit; drag CANCEL no callback; host Back twice;
disabled roots/raw counters and disabled drag; re-enable recovery; dark theme; activity
recreation (state preserved; one callback after); 150% font; landscape; three-button overlay
on API 35 (and API 24's default three-button inset); narrow 720×1600; host=None and
host=UIKitOverlay falling back to the non-glass Floating capsule (including disabled
semantics); and missing-backdrop warning/layout/tap. API 35's three-button change is from
`navigation_mode=0` with bottom inset 63→126 px. The API 32 AVD was not re-run for
Floating in this increment (API 24–32 is represented by API 24; API 32's earlier evidence
is the reviewed Material baseline only).

Evidence index: [docs/evidence/rin-52-floating/README.md](evidence/rin-52-floating/README.md)
plus its `provenance.json` and per-target `run.json`, `environment.json`, `inputs.log`,
raw probe logs, UI XML and screenshots (including `drag-lens-preview.png` captured while a
finger gesture is held before CANCEL). Additive files only; the earlier
`docs/evidence/rin-52/` Material evidence was not modified.

### Explicit Pass / Fail / Not tested

- **Pass:** the Floating runs and the Material regression table above; there were no final
  `failures` entries. Local `:androidApp:assembleDebug`, `:androidApp:checkDebugAarMetadata`,
  `:sample:testAndroidHostTest`, `:adaptiveglass-core:testAndroidHostTest`, Python helper
  tests (47 discovered: 5 Floating helper tests + 3 P2-revision helper tests; 8 existing
  Kotlin state tests) passed. The automatic GitHub Actions runs for the final commit are
  recorded in the PR
  and Linear delivery record.
- **Fail:** none in the final Floating evidence or the targeted Material regression.
- **Not tested / not claimed:** real TalkBack traversal, selected-node assistive activation,
  keyboard focus order; native upstream glass RTL (RTL uses automatic non-glass
  `FloatingMaterialFallback`, see the RTL policy section below); custom `windowInsets`;
  IME/multi-window/split-screen,
  foldables/tablets, other cutout shapes; dynamic item counts other than four, >4/overflow,
  zero/multiple selected state; fling velocity thresholds or long-duration lens interaction;
  performance, GPU timing, memory or soak; physical API 33+ devices other than the Redmi;
  API 36/37 runtime; API 32 Floating; iOS/common navigation. The selected accessible node
  `clickable=false` / non-selected `clickable=true` Compose/M3 UI Automator quirk remains
  (real touch still works); the missing-backdrop path intentionally lacks the extra overlay
  semantics; no claim of full accessibility compliance or performance is made.
- **Upstream limitations kept visible:** `GlassLayout.Ios`/`GlassTabBar` has no per-item
  enabled target (hence motion disabled when any item is disabled and our overlay semantics),
  no accessory in this API, and cannot forward an `interactionSource` through `NavigationBar`.
  `GlassTabBar`'s portal composition is why the semantics adapter is an overlay layer rather
  than a modifier on the call site.

## P2 revision after independent review (2026-12-22)

The independent review of `d920bcc8aa0ad13c801e0a2344f494472149b09f` recorded two P2 items
and one CI arithmetic correction. This revision only addresses those items on the same
physical API 34 Android 14 AGSL device; it does not rerun the original three-target Floating
matrix or Material regression. The full Floating evidence above stays at its original
commits, and the new targeted evidence is under
`docs/evidence/rin-52-floating-revision/`.

### P2-1 mixed enabled/disabled probe and result

The probe has a verification-only `mixedEnabled` flag (launch with
`--ez navigation-mixed true`). While it is on, destination 0 (Home) is selected, **destination
1 (Discover) is disabled**, and destinations 2 (Reading list) and 3 (Profile) are enabled.
`state.enabled` stays true, so the probe's host-side accepted gate does **not** reject a
leaked disabled callback; the component adapter's own callback gate is what must keep raw
unchanged. The usual enable/disable button is replaced by `Enable all items` / `Restore
mixed items`, which toggles only this probe mode. `mixed=partial`/`restored`/`off` is logged
and shown in the probe status.

The targeted run observed (raw and accepted counters are independent):

| Step | Host state / evidence |
| --- | --- |
| initial `mixed=partial` | selected 0; Home selected/enabled/focusable, Discover `enabled=false/focusable=false/clickable=false`, Reading list + Profile enabled/focusable; raw=accepted `[0,0,0,0]` |
| tap disabled Discover | host state unchanged, raw=accepted `[0,0,0,0]` (no raw callback) |
| tap enabled Reading list | selected 2, history `[0]`, raw=accepted `[0,0,1,0]` |
| tap Reading list again | selected 2, reselect 1, raw=accepted `[0,0,2,0]`, history `[0]` |
| tap enabled Profile | selected 3, history `[0,2]`, raw=accepted `[0,0,2,1]` |
| horizontal drag while mixed | selected 3 and raw=accepted `[0,0,2,1]` unchanged; `motionEnabled=false` path does not navigate |
| tap `Enable all items` | `mixed=restored`; all four roots enabled/focusable; state unchanged (raw=accepted `[0,0,2,1]`, selected 3) |
| drag Profile → Discover after restore | selected 1, history `[0,2,3]`, raw=accepted `[0,1,2,1]` — exactly one commit, lens path is back |
| tap now-enabled Discover again | selected 1, reselect 2, raw=accepted `[0,2,2,1]` |

`GlassNavigationBar.android.kt`'s adapter remains the gate: all-enabled uses the real upstream
`GlassTabBar` motion path; any disabled item passes `motionEnabled=false` and an adapter
`onSelected` gate rejects disabled indices before the consumer's callback. This is not a
host-accepted gate: in the mixed scenario `state.enabled` remains true and a leaked callback
would have incremented both raw and accepted counters.

### P2-2 RTL semantic coordinates: fixed and verified; upstream limitation escalated

`FloatingItemSemantics` used the physical root bounds `rect.left` with direction-aware
`Modifier.offset`, which mirrors again under RTL. It now uses physical `absoluteOffset`.
During the targeted RTL check an additional RTL-sensitive default was found and fixed: the
overlay `Box`'s default `contentAlignment = TopStart` is also direction-aware and aligned
every child to the right edge, adding the physical left offset on top. The transparent
semantic subtree is now measured with an explicit `LocalLayoutDirection.Ltr` provider,
while `absoluteOffset` stays physical; this provider affects only the overlay semantics,
not the real `GlassTabBar` or touch tree.

On the same physical API34 AGSL device with the probe's `--ez navigation-rtl true`
(`CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl)`; system
locale/strings unchanged), all four semantic nodes now equal the actual mirrored item
slots, and tapping each node's physical center selects that node's logical destination:

| Logical destination | Semantic node physical bounds | enabled / selected after tap |
| --- | --- | --- |
| Home (index 0) | `[774,2207][1008,2378]` (rightmost) | enabled; initial selected |
| Discover (index 1) | `[540,2207][774,2378]` | after tap: selected |
| Reading list (index 2) | `[306,2207][540,2378]` | after tap: selected |
| Profile (index 3) | `[72,2207][306,2378]` (leftmost) | after tap: selected |

RTL tap sequence raw counters were Home `[1,0,0,0]` (reselect), then Discover
`[1,1,0,0]`, Reading list `[1,1,1,0]`, Profile `[1,1,1,1]`; selected went 0→1→2→3 with the
matching history. Initial semantics were Home selected at the rightmost slot, all four
enabled/focusable; no mirrored/offscreen duplicates remain. A tap at the physical rightmost
slot reaches Home (index 0), not index 3, which independently confirms the overlay matches
the real item hit targets once the fix is applied.

**Upstream RTL limitation (not caused by the overlay fix; historical evidence retained):**
the pinned LiquidGlass 1.0.0 `GlassTabBar` only uses `LayoutDirection` for its trailing
accessory. Its `GlassTabBarGeometry.centreOf` / `nearestIndex` remain LTR-indexed while its
`ItemRow` `Row` is mirrored by Compose in RTL. On the same run:

- the visual order is correctly mirrored (Home rightmost), and our semantic nodes/taps are
  aligned, but after tapping Discover the state is `Selected: Discover` with the selected
  semantic at `[540,2207][774,2378]`, while the pinned upstream selection ink in the lens
  area shows the wrong item (screenshot `rtl-selected-discover.png`: Reading list ink in the
  Discover slot); and
- a real 800 ms swipe from the rightmost Home slot to the leftmost Profile slot commits
  **index 0 (Home)** instead of the physically targeted index 3 (Profile): after the tap
  sequence, raw/accepted changed from `[1,1,1,1]` to `[2,1,1,1]`, selected returned to 0,
  history `[0,1,2,3]`. This matches `nearestIndex` using unprefixed LTR geometry.

At the time of that P2 revision this pinned upstream limitation was unresolved, so RTL
Floating was not claimed as supported and the matter was submitted for maintainer decision.
The maintainer then approved an **automatic RTL degradation policy** (below). The historical
evidence in `docs/evidence/rin-52-floating-revision/` is retained unchanged: its
`upstreamRtlSupported=false` and wrong-index reproduction remain valid evidence about the
pinned upstream `GlassTabBar`, and must not be read as native glass RTL support. The
semantic-overlay coordinate fix itself remains valid.

### CI summary correction for the reviewed HEAD

The previous delivery comment said 8/9 jobs; that was an arithmetic error. For baseline
`d920bcc8aa0ad13c801e0a2344f494472149b09f`, the automatic runs have exactly **8 jobs:
7 success + 1 failure** — push Build samples 3/3, PR Build samples 2/3 (iOS Simulator
failure), PR External distribution 2/2. ABI baseline/drift steps passed. The revised HEAD's
own automatic CI is recorded in the PR and Linear delivery record; this increment does not
manually rerun the old failed iOS Simulator job.

### RTL automatic fallback — maintainer-approved policy (2026-12-22)

`FloatingGlassNavigationBar` checks `LocalLayoutDirection.current`. When it is
`LayoutDirection.Rtl` it immediately renders the existing `FloatingMaterialFallback`
(the same non-glass floating Material capsule already used for a mismatched host), before the
host-capability check and without composing `GlassTabBar` or `GlassOverlay`. This applies to
every host and API level. The Material layout branch and the normal LTR Floating glass path
are unchanged; no public API/ABI changed.

The fallback keeps the floating outer Row, 20 dp/8 dp spacing, 62 dp capsule, 6 dp content
padding, `windowInsets`/safe area, 48 dp item targets, MaterialTheme surface and
`secondaryContainer` selection pill, per-item `enabled`/`selected`/role Tab semantics through
the standard `selectable` tree, and the same consumer callback contract. It has no lens and
no drag gesture; a horizontal swipe must not commit any index. It is **RTL degradation
support**, not native upstream liquid-glass RTL support: the pinned LiquidGlass 1.0.0
`GlassTabBar` still has the LTR-indexed selection ink and drag geometry documented above and
is not made RTL-aware by this change.

Targeted verification on the same physical API34 AGSL Redmi used for the P2 revision (no
full matrix rerun; earlier evidence reused):

- launch `--ez navigation-rtl true --ez navigation-mixed true`; the host capability state is
  still `actual=AndroidAgsl` but the capsule interior shifts by **MAE 0.0** on a backdrop
  shift (non-sampling threshold 2.0), and the accessibility tree is the fallback shape:
  each destination has exactly one label `TextView` with its `contentDescription` under a
  selectable root, not a GlassOverlay slot View;
- mirrored physical bounds match the actual item order: Home (0, selected) rightmost
  `[774,2207][1008,2378]`, Discover (1, disabled) `[540,2207][774,2378]`, Reading list (2)
  `[306,2207][540,2378]`, Profile (3) `[72,2207][306,2378]` leftmost; the disabled root is
  `enabled=false/focusable=false` and all four entries have a unique accessible node;
- tap disabled Discover leaves raw=accepted `[0,0,0,0]`; enabled Reading list tap gives
  selected 2/history `[0]` and raw=accepted `[0,0,1,0]`; reselect gives `[0,0,2,0]` with
  reselect 1; enabled Profile gives selected 3/history `[0,2]` and `[0,0,2,1]`;
- horizontal drags before and after `Enable all items` commit nothing (state unchanged);
  after restore all four roots are enabled/focusable, Home click and reselect increment
  raw=accepted exactly once each (`[1,0,2,1]`, then `[2,0,2,1]`), and the formerly disabled
  Discover click selects 1 with raw=accepted `[2,1,2,1]`;
- LTR smoke with the same APK: GlassOverlay slot semantics are present, backdrop shift MAE
  is **16.486** (real AGSL sampling), and a real Home→Discover drag commits once:
  selected 1/history `[0]`, raw=accepted `[0,1,0,0]`.

Evidence: `docs/evidence/rin-52-floating-rtl-fallback/` (README/provenance, `rtl-fallback/`
and `ltr-smoke/` run.json, inputs, raw probe logs, UI XML, screenshots). Verifier:
`androidApp/verify-navigation-floating-rtl-fallback.py`. The pre-policy
`verify-navigation-floating-revision.py` is kept as the historical P2 evidence generator;
its rtl-semantics scenario expected the upstream GlassTabBar limitation and is not the
current RTL-policy verifier.

## ABI and integration

- `adaptiveglass-material3/api/android/adaptiveglass-material3.api` gains 9 lines and
  removes none relative to the reviewed `f730e030` baseline: the original
  `GlassNavigationBar(GlassHost, List, Modifier, WindowInsets, Composer, int, int)` row is
  unchanged; a new overload with a `GlassNavigationLayout` parameter is added; the enum has
  `Material`/`Floating` plus generated enum members. The KLIB dump has no change (all new
  declarations are `androidMain`). As before, Windows `updateKotlinAbi` regenerates the
  Android dump from source but writes an empty KLIB because Apple targets are locally
  suppressed; the KLIB baseline was restored unchanged, and the macOS automatic CI baseline
  and drift-rejection steps remain the full gate.
- No core API/ABI, common API, version (`0.0.0-rin67.1`), dependency, Gradle/toolchain or
  workflow change. `sample/build.gradle.kts` is not modified in this increment (the
  activity-compose dependency already existed); `MainActivity.kt` adds parsing of the
  optional `navigation-layout` extra and passes it to the probe; the probe gains
  `floating: Boolean = false`, a `layout=...` log/UI label and continues calling the old
  Material entry point for Material. New production/verifier/tests/docs files are additive.
- Shared-file increments to preserve during later rebases: `GlassNavigationBar.android.kt`,
  `AndroidNavigationProbe.kt`, `MainActivity.kt`, README/docs pointers, and the new verifier
  files. RIN-53's iOS/Xcode files and iOS tests are untouched; RIN-54, MyCHU/RIN-30, CI,
  RIN-95 and RIN-96 are not started. The Draft PR #14 stays Draft; no merge, release or
  production AdaptiveGlass enablement is performed here.
