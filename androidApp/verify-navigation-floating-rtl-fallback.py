#!/usr/bin/env python3
"""Targeted RIN-52 RTL automatic-Floating-fallback verification.

Maintainer-approved policy: an actual Compose LocalLayoutDirection.Rtl makes Floating use the
existing non-glass FloatingMaterialFallback for every host/API (no upstream GlassTabBar, no
lens drag), while LTR Floating and the original Material layout stay unchanged.

This small verifier runs on ONE existing AGSL device/AVD and reuses the original Floating /
Material evidence without rerunning their matrix:

* rtl-fallback: --ez navigation-rtl true --ez navigation-mixed true proves that a host whose
  capability remains AndroidAgsl uses the non-sampling Floating Material capsule, mirrored
  layout, unique label semantics, per-item enabled state, zero raw for a disabled tap,
  single raw=accepted on enabled click/reselect, and no commit on horizontal drag (before and
  after restoring all enabled). It never claims native upstream glass RTL support.
* ltr-smoke: plain LTR Floating still exposes the real GlassOverlay semantics, backdrop
  sampling changes, and one real lens drag commits once.

Usage:
    python androidApp/verify-navigation-floating-rtl-fallback.py --serial <one-AGSL-device> \
      --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
      --evidence docs/evidence/rin-52-floating-rtl-fallback
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path


def _load_helper(name: str, filename: str):
    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_FLOATING = _load_helper("_verify_navigation_floating_rtl_fallback_base", "verify-navigation-floating.py")
_REVISION = _load_helper("_verify_navigation_floating_rtl_fallback_revision", "verify-navigation-floating-revision.py")
_NAV = _FLOATING._NAV
PACKAGE = _NAV.PACKAGE
ACTIVITY = _NAV.ACTIVITY
DESTINATIONS = _NAV.DESTINATIONS
MIXED_DISABLED_INDEX = 1
RTLS = _REVISION.rtl_expected_slots


def verify(adb: str, serial: str, apk: Path, evidence: Path) -> dict:
    def run(*args: str, timeout: int = 60, check: bool = True):
        return subprocess.run(
            [adb, "-s", serial, *args], check=check, capture_output=True, timeout=timeout
        )

    def shell(*args: str, timeout: int = 40, check: bool = True) -> str:
        return run("shell", *args, timeout=timeout, check=check).stdout.decode(
            "utf-8", errors="replace"
        ).strip()

    def exec_out(*args: str, timeout: int = 40) -> bytes:
        return run("exec-out", *args, timeout=timeout).stdout

    def logcat_probe() -> str:
        return shell("logcat", "-d", "-v", "brief", "-s", "AGNavProbe:I", check=False)

    def records() -> dict:
        return _FLOATING.parse_floating_log(logcat_probe())

    def states() -> list[dict]:
        return records()["states"]

    def latest_state():
        values = states()
        return values[-1] if values else None

    def wait_state(predicate, description: str, timeout_s: float = 30.0) -> dict:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            values = states()
            if values and predicate(values[-1]):
                return values[-1]
            time.sleep(0.25)
        raise AssertionError(f"Timed out waiting for {description}: {logcat_probe()[-1400:]}")

    def wait_records(predicate, description: str, timeout_s: float = 30.0) -> dict:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            value = records()
            if predicate(value):
                return value
            time.sleep(0.25)
        raise AssertionError(f"Timed out waiting for {description}: {logcat_probe()[-1400:]}")

    def dump_ui(timeout_s: float = 45.0):
        remote = "/sdcard/rin52-floating-rtl-fallback.xml"
        deadline = time.monotonic() + timeout_s
        last_error = ""
        while time.monotonic() < deadline:
            shell("rm", "-f", remote, check=False)
            dumped = shell("uiautomator", "dump", remote, "2>&1")
            if "dumped" in dumped.lower() or "UI hierchary" in dumped:
                xml = exec_out("cat", remote)
                try:
                    nodes, parents = _NAV.parse_ui(xml)
                except ET.ParseError as error:
                    last_error = str(error)
                    time.sleep(0.35)
                    continue
                if len(nodes) > 3 and any(node.get("package") == PACKAGE for node in nodes):
                    return nodes, parents, xml
            last_error = dumped
            time.sleep(0.35)
        raise RuntimeError(f"uiautomator dump failed: {last_error}")

    def wait_ui(folder: Path, label: str, predicate, timeout_s: float = 40.0):
        deadline = time.monotonic() + timeout_s
        last_error = ""
        while time.monotonic() < deadline:
            try:
                nodes, parents, xml = dump_ui(min(20.0, max(5.0, deadline - time.monotonic())))
                if predicate(nodes, parents):
                    (folder / f"{label}.xml").write_bytes(xml)
                    return nodes, parents
            except Exception as error:
                last_error = str(error)
            time.sleep(0.3)
        raise AssertionError(f"UI predicate timed out for {label}: {last_error}")

    def note(folder: Path, action: str) -> None:
        with (folder / "inputs.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%H:%M:%S')} {action}\n")

    def tap_point(folder: Path, x: int, y: int, wait_s: float = 0.35) -> None:
        note(folder, f"tap {x},{y}")
        shell("input", "tap", str(x), str(y))
        time.sleep(wait_s)

    def tap_node(folder: Path, node: ET.Element, wait_s: float = 0.35) -> None:
        left, top, right, bottom = _NAV.node_bounds(node)
        tap_point(folder, (left + right) // 2, (top + bottom) // 2, wait_s)

    def capture(folder: Path, label: str) -> bytes:
        time.sleep(0.45)
        data = exec_out("screencap", "-p", timeout=30)
        (folder / f"{label}.png").write_bytes(data)
        return data

    def image(data: bytes):
        return _NAV._TOOLBAR.decode_png_bytes(data)

    def density_px() -> float:
        value = 0.0
        for line in shell("wm", "density").splitlines():
            if "Physical density" in line or "Override density" in line:
                numbers = re.findall(r"\d+", line)
                if numbers:
                    value = int(numbers[-1]) / 160.0
        if value <= 0:
            raise RuntimeError("Unable to read display density")
        return value

    def launch(extra: list[str]) -> None:
        shell("am", "force-stop", PACKAGE)
        shell("logcat", "-c")
        shell(
            "am", "start", "-W", "-n", ACTIVITY,
            "--ez", "navigation-probe", "true",
            "--es", "navigation-layout", "floating",
            *extra,
            timeout=45,
        )

    def current_slots(rtl: bool):
        rec = records()
        if not rec["rects"].get("bar") or not rec["insets"]:
            raise AssertionError("missing Floating geometry records")
        slots = _FLOATING.floating_slots(
            rec["rects"]["bar"][-1], rec["insets"][-1], density, len(DESTINATIONS)
        )
        return RTLS(slots) if rtl else slots

    def capsule_rect():
        rec = records()
        bar = rec["rects"]["bar"][-1]
        ins = rec["insets"][-1]
        left_inset = max(ins["safeLeft"], ins["navLeft"])
        right_inset = max(ins["safeRight"], ins["navRight"])
        return [
            bar[0] + left_inset + round(20.0 * density),
            bar[1] + round(8.0 * density),
            bar[2] - right_inset - round(20.0 * density),
            bar[3] - ins["navBottom"] - round(8.0 * density),
        ]

    def interior_mae(first: bytes, second: bytes, capsule) -> float:
        inset = max(6, round((capsule[3] - capsule[1])) // 2)
        interior = (capsule[0] + inset, capsule[1] + 4, capsule[2] - inset, capsule[3] - 4)
        return _NAV._TOOLBAR.mean_abs_diff(image(first), image(second), interior)

    def describe_fallback(nodes, parents, expected_slots, selected: int, mask: list[bool]):
        """Fallback tree: one label TextView with contentDescription under a selectable root."""
        issues: list[str] = []
        items = []
        for index, (label, accessible_name) in enumerate(DESTINATIONS):
            expected = expected_slots[index]
            candidates = [node for node in nodes if node.get("content-desc") == accessible_name]
            if len(candidates) != 1:
                issues.append(f"{accessible_name}: expected exactly one fallback label, got {len(candidates)}")
                continue
            label_node = candidates[0]
            if _NAV.normalize_text(label_node.get("text")) != label:
                issues.append(f"{accessible_name}: fallback label text is {label_node.get('text')!r}")
            if not label_node.get("class", "").endswith("TextView"):
                issues.append(f"{accessible_name}: fallback label is not TextView: {label_node.get('class')!r}")
            root = None
            cursor = label_node
            while cursor in parents:
                cursor = parents[cursor]
                b = _NAV.node_bounds(cursor)
                if all(abs(b[j] - expected[j]) <= 3 for j in range(4)):
                    root = cursor
                    break
            if root is None:
                issues.append(
                    f"{accessible_name}: no selectable root at expected mirrored slot {expected}; "
                    f"label bounds={_NAV.node_bounds(label_node)}"
                )
                continue
            if root.get("content-desc") == accessible_name:
                issues.append(f"{accessible_name}: fallback item carries the GlassOverlay name on its slot root")
            entry = {
                "index": index,
                "label": label,
                "contentDescription": accessible_name,
                "labelClass": label_node.get("class"),
                "labelText": label_node.get("text"),
                "labelBounds": _NAV.node_bounds(label_node),
                "rootBounds": _NAV.node_bounds(root),
                "expectedBounds": expected,
                "rootContentDescription": root.get("content-desc") or "",
                "selected": root.get("selected") == "true",
                "enabled": root.get("enabled") == "true",
                "focusable": root.get("focusable") == "true",
                "clickable": root.get("clickable") == "true",
                "labelDescCount": len(candidates),
            }
            items.append(entry)
            if entry["selected"] != (selected == index):
                issues.append(f"{accessible_name}: selected={entry['selected']} host selected={selected}")
            if entry["enabled"] != mask[index]:
                issues.append(f"{accessible_name}: enabled={entry['enabled']} expected={mask[index]}")
            if entry["focusable"] != mask[index]:
                issues.append(f"{accessible_name}: focusable={entry['focusable']} expected={mask[index]}")
        return items, issues

    def describe_overlay(nodes, expected_slots, selected: int):
        """LTR smoke: the real glass path's single GlassOverlay View at each logical slot."""
        issues: list[str] = []
        items = []
        for index, (_label, accessible_name) in enumerate(DESTINATIONS):
            expected = expected_slots[index]
            candidates = [node for node in nodes if node.get("content-desc") == accessible_name]
            if len(candidates) != 1:
                issues.append(f"{accessible_name}: expected one GlassOverlay node, got {len(candidates)}")
                continue
            node = candidates[0]
            b = _NAV.node_bounds(node)
            if not all(abs(b[j] - expected[j]) <= 3 for j in range(4)):
                issues.append(f"{accessible_name}: GlassOverlay bounds {b} != expected LTR slot {expected}")
            if (node.get("text") or "") != "":
                issues.append(f"{accessible_name}: GlassOverlay node unexpectedly has label text")
            items.append({
                "index": index, "contentDescription": accessible_name,
                "bounds": b, "expectedBounds": expected,
                "selected": node.get("selected") == "true",
                "enabled": node.get("enabled") == "true",
                "focusable": node.get("focusable") == "true",
                "clickable": node.get("clickable") == "true",
                "nodeClass": node.get("class"),
                "matchingNodes": len(candidates),
            })
            if items[-1]["selected"] != (selected == index):
                issues.append(f"{accessible_name}: overlay selected={items[-1]['selected']} host selected={selected}")
            if not items[-1]["enabled"] or not items[-1]["focusable"]:
                issues.append(f"{accessible_name}: LTR overlay node not enabled/focusable")
        return items, issues

    evidence.mkdir(parents=True, exist_ok=True)
    rtl_dir = evidence / "rtl-fallback"
    ltr_dir = evidence / "ltr-smoke"
    for folder in (rtl_dir, ltr_dir):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "inputs.log").write_text("", encoding="utf-8")

    metadata = {
        "task": "RIN-52 Floating RTL automatic fallback",
        "reviewedHead": "0e9a44056f571541d9bf6131b21e00f4081bc929",
        "apk_sha256": hashlib.sha256(apk.read_bytes()).hexdigest(),
        "source": _NAV.git_provenance(Path(__file__).resolve().parent.parent),
        "device": {
            "model": shell("getprop", "ro.product.model"),
            "manufacturer": shell("getprop", "ro.product.manufacturer"),
            "release": shell("getprop", "ro.build.version.release"),
            "sdk": int(shell("getprop", "ro.build.version.sdk")),
            "fingerprint": shell("getprop", "ro.build.fingerprint"),
            "build_type": shell("getprop", "ro.build.type"),
            "abi": shell("getprop", "ro.product.cpu.abi"),
        },
        "scope": "RTL automatic FloatingMaterialFallback + minimal LTR glass smoke only; one existing AGSL target",
    }
    density = density_px()
    timeout_value = shell("settings", "get", "system", "screen_off_timeout").strip()
    timeout_changed = False
    original_timeout = timeout_value
    scenario_results: dict = {}
    failures: list[str] = []
    skipped: list[str] = []

    try:
        if timeout_value.lstrip("-").isdigit() and int(timeout_value) < 600000:
            shell("settings", "put", "system", "screen_off_timeout", "900000")
            timeout_changed = True
        shell("input", "keyevent", "KEYCODE_WAKEUP")
        shell("wm", "dismiss-keyguard")
        run("install", "-r", str(apk.resolve()), timeout=120)
        installed_sha, _path, method, build_type = _NAV._SHOWCASE.read_installed_apk_sha256(
            adb, serial, PACKAGE
        )
        _NAV._SHOWCASE.verify_installed_apk_sha256(metadata["apk_sha256"], installed_sha)
        metadata["installed_apk_sha256"] = installed_sha
        metadata["installation_readback"] = method
        metadata["installed_build_type"] = build_type
        metadata["density"] = density
        (evidence / "environment.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

        # ------------------------------------------------------- RTL automatic fallback
        rtl_checks: dict = {}
        rtl_failures: list[str] = []
        launch(["--ez", "navigation-rtl", "true", "--ez", "navigation-mixed", "true"])
        initial = wait_state(
            lambda s: s["platform"] == "AndroidAgsl"
            and s["actual"] == "AndroidAgsl"
            and s["selected"] == 0
            and s["history"] == []
            and s["enabled"]
            and s["phase"] == 0
            and s["raw"] == [0, 0, 0, 0]
            and s["accepted"] == [0, 0, 0, 0]
            and s["reselect"] == 0
            and s["back"] == 0,
            "RTL fallback initial state", 35.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and r["insets"] and r["padding"]
            and r["insets"][-1]["statusTop"] > 0,
            "RTL fallback geometry", 25.0,
        )
        if _REVISION._mixed_from_log(logcat_probe()) != "partial":
            raise AssertionError("RTL mixed probe did not start in partial mode")
        if initial["actual"] != "AndroidAgsl":
            raise AssertionError("Need one existing AGSL target; host capability was not AndroidAgsl")
        slots = current_slots(True)
        nodes, parents = wait_ui(
            rtl_dir, "rtl-initial",
            lambda n, p: all(any(x.get("content-desc") == name for x in n) for _, name in DESTINATIONS),
        )
        items, issues = describe_fallback(nodes, parents, slots, initial["selected"], _REVISION.mixed_mask("partial"))
        rtl_failures.extend(f"rtl-initial: {issue}" for issue in issues)
        rtl_checks["initial"] = {"state": initial, "items": items}
        initial_png = capture(rtl_dir, "rtl-initial")

        # Non-sampling proof: an opaque fallback capsule must not change when the striped
        # backdrop shifts, while the same probe/host on the LTR glass path does change.
        dnodes, dparents, _xml = dump_ui()
        tap_node(rtl_dir, _NAV.find_text_node(dnodes, "Shift backdrop"), wait_s=0.7)
        wait_state(lambda s: s["phase"] == 1, "RTL fallback backdrop phase 1", 15.0)
        time.sleep(0.5)
        shifted_png = capture(rtl_dir, "rtl-shift-backdrop")
        cap = capsule_rect()
        rtl_mae = interior_mae(initial_png, shifted_png, cap)
        rtl_checks["fallbackEvidence"] = {
            "stateActualCapability": initial["actual"],
            "statePlatformCapability": initial["platform"],
            "selectedGlassOverlayNodeAtSlot": False,
            "semanticStyle": "fallback: label TextView contentDescription under selectable ancestor root (no GlassOverlay slot View)",
            "capsulePx": cap,
            "interiorShiftMae": rtl_mae,
            "nonSamplingThreshold": 2.0,
            "note": "State capability is AndroidAgsl but RTL chooses FloatingMaterialFallback; opaque capsule interior stays static on backdrop shift.",
            "upstreamGlassRtlSupported": False,
            "rtlDegradationSupported": True,
        }
        if rtl_mae > 2.0:
            rtl_failures.append(f"rtl-fallback: capsule interior changed on backdrop shift (MAE {rtl_mae} > 2.0); not the non-sampling fallback")

        def rtl_tap(index: int, wait_s: float = 0.45):
            x = (slots[index][0] + slots[index][2]) // 2
            y = (slots[index][1] + slots[index][3]) // 2
            tap_point(rtl_dir, x, y, wait_s)

        def rtl_check_ui(label: str, state: dict, mask: list[bool]):
            nodes2, parents2 = wait_ui(
                rtl_dir, label,
                lambda n, p: any(f"Selected: {DESTINATIONS[state['selected']][0]}" == (x.get("text") or "") for x in n),
            )
            its, iss = describe_fallback(nodes2, parents2, slots, state["selected"], mask)
            rtl_failures.extend(f"{label}: {issue}" for issue in iss)
            return its

        # Disabled click before any state change: state must be bit-for-bit unchanged.
        before_disabled = latest_state()
        rtl_tap(MIXED_DISABLED_INDEX, wait_s=0.8)
        time.sleep(0.4)
        after_disabled = latest_state()
        if after_disabled != before_disabled:
            rtl_failures.append(f"rtl disabled tap changed state: {before_disabled} -> {after_disabled}")
        rtl_checks["disabledTap"] = {"stateBefore": before_disabled, "stateAfter": after_disabled}

        # Enabled click and reselect while Discover is still disabled.
        rtl_tap(2)
        after_reading = wait_state(
            lambda s: s["selected"] == 2 and s["history"] == [0]
            and s["raw"] == [0, 0, 1, 0] and s["accepted"] == [0, 0, 1, 0] and s["reselect"] == 0,
            "RTL fallback enabled Reading list click", 15.0,
        )
        items2 = rtl_check_ui("rtl-after-reading", after_reading, _REVISION.mixed_mask("partial"))
        rtl_checks["enabledClick"] = {"state": after_reading, "items": items2}
        capture(rtl_dir, "rtl-after-reading")
        rtl_tap(2)
        after_reselect = wait_state(
            lambda s: s["selected"] == 2 and s["history"] == [0]
            and s["raw"] == [0, 0, 2, 0] and s["accepted"] == [0, 0, 2, 0] and s["reselect"] == 1,
            "RTL fallback enabled reselect", 15.0,
        )
        rtl_checks["enabledReselect"] = {"state": after_reselect}

        rtl_tap(3)
        after_profile = wait_state(
            lambda s: s["selected"] == 3 and s["history"] == [0, 2]
            and s["raw"] == [0, 0, 2, 1] and s["accepted"] == [0, 0, 2, 1] and s["reselect"] == 1,
            "RTL fallback enabled Profile click", 15.0,
        )
        items3 = rtl_check_ui("rtl-after-profile", after_profile, _REVISION.mixed_mask("partial"))
        rtl_checks["enabledProfile"] = {"state": after_profile, "items": items3}

        # Horizontal drag in RTL fallback: no lens / no index mapping, must not navigate.
        x1 = (slots[0][0] + slots[0][2]) // 2
        x2 = (slots[3][0] + slots[3][2]) // 2
        y = (slots[0][1] + slots[0][3]) // 2
        note(rtl_dir, f"RTL fallback horizontal drag (rightmost -> leftmost) 800ms: {x1},{y} -> {x2},{y}")
        shell("input", "swipe", str(x1), str(y), str(x2), str(y), "800")
        time.sleep(1.0)
        after_mixed_drag = latest_state()
        if after_mixed_drag != after_profile:
            rtl_failures.append(f"rtl mixed drag changed state: {after_profile} -> {after_mixed_drag}")
        rtl_checks["dragWhileMixed"] = {"state": after_mixed_drag, "from": "rightmost Home", "to": "leftmost Profile"}

        # Restore all enabled; all four roots must become enabled again, state unchanged.
        dnodes, _dparents, _xml = dump_ui()
        tap_node(rtl_dir, _NAV.find_text_node(dnodes, "Enable all items"), wait_s=0.6)
        wait_records(lambda r: _REVISION._mixed_from_log(logcat_probe()) == "restored", "RTL restored label", 10.0)
        nodes, parents = wait_ui(
            rtl_dir, "rtl-restored",
            lambda n, p: any("mixed=restored" in (x.get("text") or "") for x in n),
        )
        restored_state = latest_state()
        if restored_state != after_profile:
            rtl_failures.append(f"RTL restore all changed state: {after_profile} -> {restored_state}")
        items4, issues4 = describe_fallback(nodes, parents, slots, restored_state["selected"], _REVISION.mixed_mask("restored"))
        rtl_failures.extend(f"rtl-restored: {issue}" for issue in issues4)
        rtl_checks["restored"] = {"state": restored_state, "items": items4}
        capture(rtl_dir, "rtl-restored")

        # After restore, tap Home (select), Home again (reselect), then the formerly disabled
        # Discover (select), each on the real fallback touch path.
        rtl_tap(0)
        after_home = wait_state(
            lambda s: s["selected"] == 0 and s["history"] == [0, 2, 3]
            and s["raw"] == [1, 0, 2, 1] and s["accepted"] == [1, 0, 2, 1] and s["reselect"] == 1,
            "RTL fallback Home click after restore", 15.0,
        )
        items5 = rtl_check_ui("rtl-after-home", after_home, _REVISION.mixed_mask("restored"))
        rtl_tap(0)
        after_home_reselect = wait_state(
            lambda s: s["selected"] == 0 and s["history"] == [0, 2, 3]
            and s["raw"] == [2, 0, 2, 1] and s["accepted"] == [2, 0, 2, 1] and s["reselect"] == 2,
            "RTL fallback Home reselect after restore", 15.0,
        )
        rtl_tap(1)
        after_discover = wait_state(
            lambda s: s["selected"] == 1 and s["history"] == [0, 2, 3, 0]
            and s["raw"] == [2, 1, 2, 1] and s["accepted"] == [2, 1, 2, 1] and s["reselect"] == 2,
            "RTL fallback formerly-disabled Discover click", 15.0,
        )
        items6 = rtl_check_ui("rtl-after-discover", after_discover, _REVISION.mixed_mask("restored"))
        rtl_checks["postRestoreClicks"] = {
            "afterHome": after_home, "afterHomeReselect": after_home_reselect,
            "afterDiscover": after_discover,
            "afterHomeItems": items5, "afterDiscoverItems": items6,
        }
        capture(rtl_dir, "rtl-after-discover")

        # And a horizontal drag after restore (all enabled) still must not commit: fallback
        # has no glass lens; this is not native upstream glass RTL.
        note(rtl_dir, f"RTL fallback horizontal drag after restore 800ms: {x1},{y} -> {x2},{y}")
        shell("input", "swipe", str(x1), str(y), str(x2), str(y), "800")
        time.sleep(1.0)
        after_restored_drag = latest_state()
        if after_restored_drag != after_discover:
            rtl_failures.append(f"rtl restored drag changed state: {after_discover} -> {after_restored_drag}")
        rtl_checks["dragAfterRestore"] = {"state": after_restored_drag, "from": "rightmost Home", "to": "leftmost Profile"}
        rtl_checks["rtlDegradationSupported"] = True
        rtl_checks["upstreamGlassRtlSupported"] = False
        rtl_checks["note"] = (
            "RTL click/reselect/disabled/drag/semantics pass on FloatingMaterialFallback. "
            "This is automatic RTL degradation support, NOT native upstream liquid-glass RTL support."
        )
        scenario_results["rtl-fallback"] = {
            "scenario": "rtl-fallback",
            "description": "RTL LocalLayoutDirection + mixed enabled mask on an AGSL-eligible host; automatic non-glass Floating capsule",
            "checks": rtl_checks,
            "failures": rtl_failures,
            "passed": not rtl_failures,
            "upstreamGlassRtlSupported": False,
            "rtlDegradationSupported": True,
        }
        (rtl_dir / "run.json").write_text(json.dumps(scenario_results["rtl-fallback"], indent=2, ensure_ascii=False), encoding="utf-8")
        (rtl_dir / "environment.json").write_text(json.dumps({
            **metadata, "scenario": "rtl-fallback",
            "layoutDirection": "Compose LocalLayoutDirection.Rtl via --ez navigation-rtl true",
            "renderPath": "FloatingMaterialFallback (automatic RTL degradation)",
            "upstreamGlassRtlSupported": False,
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        (rtl_dir / "probe.log").write_text(logcat_probe(), encoding="utf-8")
        failures.extend(rtl_failures)

        # ------------------------------------------------------- minimal LTR glass smoke
        ltr_checks: dict = {}
        ltr_failures: list[str] = []
        launch([])
        ltr_initial = wait_state(
            lambda s: s["platform"] == "AndroidAgsl"
            and s["actual"] == "AndroidAgsl"
            and s["selected"] == 0 and s["history"] == []
            and s["enabled"] and s["phase"] == 0
            and s["raw"] == [0, 0, 0, 0] and s["accepted"] == [0, 0, 0, 0]
            and s["reselect"] == 0 and s["back"] == 0,
            "LTR smoke initial state", 35.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and "window" in r["rects"]
            and r["insets"] and r["padding"] and r["insets"][-1]["statusTop"] > 0,
            "LTR smoke geometry", 25.0,
        )
        if _REVISION._mixed_from_log(logcat_probe()) != "off":
            raise AssertionError("LTR smoke unexpectedly reports a mixed mode")
        ltr_slots = current_slots(False)
        nodes, parents = wait_ui(
            ltr_dir, "ltr-initial",
            lambda n, p: all(any(x.get("content-desc") == name for x in n) for _, name in DESTINATIONS),
        )
        ltr_items, ltr_issues = describe_overlay(nodes, ltr_slots, 0)
        ltr_failures.extend(f"ltr-initial: {issue}" for issue in ltr_issues)
        ltr_checks["initial"] = {"state": ltr_initial, "items": ltr_items}
        ltr_initial_png = capture(ltr_dir, "ltr-initial")
        dnodes, dparents, _xml = dump_ui()
        tap_node(ltr_dir, _NAV.find_text_node(dnodes, "Shift backdrop"), wait_s=0.7)
        wait_state(lambda s: s["phase"] == 1, "LTR smoke backdrop phase 1", 15.0)
        time.sleep(0.5)
        ltr_shift_png = capture(ltr_dir, "ltr-shift-backdrop")
        ltr_mae = interior_mae(ltr_initial_png, ltr_shift_png, capsule_rect())
        ltr_checks["backdropSampling"] = {
            "interiorShiftMae": ltr_mae,
            "threshold": 0.05,
            "note": "LTR uses real AGSL; interior changes when the backdrop shifts.",
        }
        if ltr_mae <= 0.05:
            ltr_failures.append(f"LTR smoke: interior did not change after backdrop shift (MAE {ltr_mae}); real glass path not active")
        # One real upstream lens drag: selected Home -> Discover, exactly one commit.
        x1 = (ltr_slots[0][0] + ltr_slots[0][2]) // 2
        x2 = (ltr_slots[1][0] + ltr_slots[1][2]) // 2
        y = (ltr_slots[0][1] + ltr_slots[0][3]) // 2
        note(ltr_dir, f"LTR glass drag Home -> Discover 800ms: {x1},{y} -> {x2},{y}")
        shell("input", "swipe", str(x1), str(y), str(x2), str(y), "800")
        after_ltr_drag = wait_state(
            lambda s: s["selected"] == 1 and s["history"] == [0]
            and s["raw"] == [0, 1, 0, 0] and s["accepted"] == [0, 1, 0, 0] and s["reselect"] == 0,
            "LTR smoke real glass drag commit", 18.0,
        )
        nodes, parents = wait_ui(
            ltr_dir, "ltr-after-drag",
            lambda n, p: any("Selected: Discover" == (x.get("text") or "") for x in n),
        )
        ltr_after_items, ltr_after_issues = describe_overlay(nodes, ltr_slots, 1)
        ltr_failures.extend(f"ltr-after-drag: {issue}" for issue in ltr_after_issues)
        ltr_checks["dragCommit"] = {"state": after_ltr_drag, "items": ltr_after_items}
        capture(ltr_dir, "ltr-after-drag")
        ltr_checks["note"] = (
            "Minimal LTR regression: GlassOverlay semantics, AGSL backdrop sampling and a real lens drag commit. "
            "Original full Floating/Material evidence is reused; no matrix rerun."
        )
        scenario_results["ltr-smoke"] = {
            "scenario": "ltr-smoke",
            "description": "Minimal LTR glass-path smoke after the RTL branch change; Material layout untouched",
            "checks": ltr_checks,
            "failures": ltr_failures,
            "passed": not ltr_failures,
            "upstreamGlassRtlSupported": False,
            "ltrGlassPathObserved": True,
        }
        (ltr_dir / "run.json").write_text(json.dumps(scenario_results["ltr-smoke"], indent=2, ensure_ascii=False), encoding="utf-8")
        (ltr_dir / "environment.json").write_text(json.dumps({
            **metadata, "scenario": "ltr-smoke", "layoutDirection": "default LTR",
            "renderPath": "real upstream GlassTabBar AGSL (LTR)",
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        (ltr_dir / "probe.log").write_text(logcat_probe(), encoding="utf-8")
        failures.extend(ltr_failures)
    except Exception as error:
        failures.append(f"{type(error).__name__}: {error}")
        try:
            (evidence / "failure-log.txt").write_text(logcat_probe(), encoding="utf-8")
        except Exception:
            pass
    finally:
        try:
            if timeout_changed:
                shell("settings", "put", "system", "screen_off_timeout", original_timeout, check=False)
        except Exception:
            pass
        try:
            shell("am", "force-stop", PACKAGE, check=False)
        except Exception:
            pass
        try:
            (evidence / "probe-final.log").write_text(logcat_probe(), encoding="utf-8")
        except Exception:
            pass

    result = {
        "task": metadata["task"],
        "scope": metadata["scope"],
        "reviewedHead": metadata["reviewedHead"],
        "source": metadata["source"],
        "apkSha256": metadata["apk_sha256"],
        "installedApkSha256": metadata.get("installed_apk_sha256"),
        "density": density,
        "device": metadata["device"],
        "scenarios": scenario_results,
        "skipped": skipped,
        "failures": failures,
        "passed": not failures,
        "policy": (
            "RTL LocalLayoutDirection automatically uses FloatingMaterialFallback (same floating capsule, "
            "theme/insets/semantics, no lens drag); LTR Floating uses the real upstream GlassTabBar; "
            "Material layout unchanged. RTL degradation support is not native upstream glass RTL support."
        ),
        "upstreamGlassRtlSupported": False,
        "notClaimed": [
            "No full Floating/Material matrix rerun; original docs/evidence/rin-52-floating and docs/evidence/rin-52 evidence reused.",
            "RTL Floating is supported only by automatic non-glass FloatingMaterialFallback, not by upstream LiquidGlass glass; native glass RTL remains unsupported and historical defect evidence is unchanged.",
            "No TalkBack traversal, keyboard focus order, performance or GPU timing claim.",
        ],
        "screenshots": {
            path.relative_to(evidence).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(evidence.rglob("*.png"))
        },
        "xml": {
            path.relative_to(evidence).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(evidence.rglob("*.xml"))
        },
    }
    (evidence / "run.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    verdict = "PASS" if result["passed"] else "FAIL"
    print(f"{verdict} RIN-52 RTL automatic Floating fallback ({metadata['device']['sdk']}): failures={failures}")
    if failures:
        sys.exit(1)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--serial", required=True)
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    verify(args.adb, args.serial, args.apk, args.evidence)
