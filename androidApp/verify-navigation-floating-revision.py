#!/usr/bin/env python3
"""Small targeted verifier for the RIN-52 Floating P2 revision.

Covers only the two review findings on ONE existing AGSL device/AVD:

* mixed-enabled: one item disabled while the other three stay enabled; semantics, raw gate,
  enabled click/reselect, disabled drag, then restore all-enabled and drag commit again.
* rtl-semantic-alignment: RTL composition (probe's LocalLayoutDirection override, no OS
  locale change) must put each GlassOverlay semantic node at the physical bounds of its real
  item; tap mapping is verified through the actual item click path. The pinned upstream
  GlassTabBar has its own RTL limitation (selection ink / drag geometry); that is recorded
  as a maintainer decision and is NOT counted as supported.

HISTORICAL (pre-policy): after the maintainer approved RTL automatic FloatingMaterialFallback,
current HEAD no longer composes the upstream GlassTabBar in RTL. This script is kept only as
the evidence generator for the pre-policy P2 revision; do not run its RTL scenario against
current HEAD. Use androidApp/verify-navigation-floating-rtl-fallback.py for the current
policy (RTL fallback support is not native upstream glass RTL support).

This does not rerun the full Floating/Material matrix. Reuse docs/evidence/rin-52-floating/
and docs/evidence/rin-52/ for the original evidence.

Usage:
    python androidApp/verify-navigation-floating-revision.py --serial <AGSL device> \
      --apk androidApp/build/outputs/apk/debug/androidApp-debug.apk \
      --evidence docs/evidence/rin-52-floating-revision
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


_FLOATING = _load_helper("_verify_navigation_floating_revision_base", "verify-navigation-floating.py")
_NAV = _FLOATING._NAV
PACKAGE = _NAV.PACKAGE
ACTIVITY = _NAV.ACTIVITY
DESTINATIONS = _NAV.DESTINATIONS
MIXED_DISABLED_INDEX = 1  # Discover is disabled while the other three stay enabled.


def mixed_mask(mode: str) -> list[bool]:
    """Return per-item enabled flags for the probe's mixed scenario."""
    if mode == "partial":
        return [index != MIXED_DISABLED_INDEX for index in range(len(DESTINATIONS))]
    if mode == "restored":
        return [True] * len(DESTINATIONS)
    raise ValueError(f"unexpected mixed mode: {mode!r}")


def rtl_expected_slots(slots):
    """Logical index i is drawn in physical slot count-1-i by RTL Row."""
    return list(reversed(list(slots)))


def _mixed_from_log(text: str) -> str | None:
    labels = re.findall(r" mixed=([A-Za-z]+)", text)
    return labels[-1] if labels else None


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
        remote = "/sdcard/rin52-floating-revision.xml"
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

    def capture(folder: Path, label: str) -> None:
        time.sleep(0.45)
        (folder / f"{label}.png").write_bytes(exec_out("screencap", "-p", timeout=30))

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
        if not rec["rects"].get("bar") or not rec["insets"] or not rec["rects"].get("window"):
            raise AssertionError("missing Floating geometry records")
        slots = _FLOATING.floating_slots(
            rec["rects"]["bar"][-1], rec["insets"][-1], density, len(DESTINATIONS)
        )
        return rtl_expected_slots(slots) if rtl else slots

    def describe_items(nodes, expected_slots, selected: int, mask: list[bool]):
        issues: list[str] = []
        items = []
        for index, (label, accessible_name) in enumerate(DESTINATIONS):
            expected = expected_slots[index]
            candidates = [node for node in nodes if node.get("content-desc") == accessible_name]
            matches = []
            for node in candidates:
                b = _NAV.node_bounds(node)
                if all(abs(b[j] - expected[j]) <= 3 for j in range(4)):
                    matches.append(node)
            if not matches:
                issues.append(
                    f"{accessible_name}: no semantic node at expected physical bounds {expected}; "
                    f"candidates={[(n.get('class'), _NAV.node_bounds(n)) for n in candidates]}"
                )
                continue
            node = matches[0]
            item = {
                "index": index,
                "label": label,
                "contentDescription": accessible_name,
                "bounds": _NAV.node_bounds(node),
                "expectedBounds": expected,
                "selected": node.get("selected") == "true",
                "enabled": node.get("enabled") == "true",
                "clickable": node.get("clickable") == "true",
                "focusable": node.get("focusable") == "true",
                "matchingNodes": len(matches),
                "totalNameNodes": len(candidates),
            }
            items.append(item)
            if item["selected"] != (selected == index):
                issues.append(f"{accessible_name}: selected={item['selected']} host selected={selected}")
            if item["enabled"] != mask[index]:
                issues.append(f"{accessible_name}: enabled={item['enabled']} expected={mask[index]}")
            if item["focusable"] != mask[index]:
                issues.append(f"{accessible_name}: focusable={item['focusable']} expected={mask[index]}")
            if not mask[index] and item["clickable"]:
                issues.append(f"{accessible_name}: disabled node still clickable")
        return items, issues

    def mix_ready(nodes, parents) -> bool:
        return all(
            any(node.get("content-desc") == name for node in nodes) for _, name in DESTINATIONS
        )

    evidence.mkdir(parents=True, exist_ok=True)
    mixed_dir = evidence / "mixed-enabled"
    rtl_dir = evidence / "rtl-semantics"
    for folder in (mixed_dir, rtl_dir):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "inputs.log").write_text("", encoding="utf-8")

    metadata = {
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
        "scope": "P2-1 mixed-enabled + P2-2 RTL semantic alignment only; one existing AGSL target",
        "baseline": "d920bcc8aa0ad13c801e0a2344f494472149b09f",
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

        # ---------------------------------------------------------------- P2-1 mixed enabled
        mixed_checks: dict = {}
        name = "mixed-enabled"
        launch(["--ez", "navigation-mixed", "true"])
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
            "mixed-enabled initial state",
            35.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and "window" in r["rects"]
            and r["insets"] and r["padding"] and r["insets"][-1]["statusTop"] > 0,
            "mixed-enabled geometry", 25.0,
        )
        if "AndroidAgsl" != initial["actual"]:
            raise AssertionError("This targeted run requires one existing AGSL target")
        if _mixed_from_log(logcat_probe()) != "partial":
            raise AssertionError("mixed probe did not start in partial mode")
        nodes, parents = wait_ui(mixed_dir, "mixed-initial", mix_ready)
        if not any("mixed=partial" in (node.get("text") or "") for node in nodes):
            failures.append("mixed-initial: UI does not show mixed=partial")
        items, issues = describe_items(nodes, current_slots(False), initial["selected"], mixed_mask("partial"))
        failures.extend(f"mixed-initial: {issue}" for issue in issues)
        mixed_checks["initial"] = {"state": initial, "items": items}
        capture(mixed_dir, "mixed-initial")
        # Disabled item tap: no raw and no accepted callback.
        before = latest_state()
        tap_node(mixed_dir, next(
            node for node in nodes
            if node.get("content-desc") == DESTINATIONS[MIXED_DISABLED_INDEX][1]
            and all(abs(_NAV.node_bounds(node)[j] - current_slots(False)[MIXED_DISABLED_INDEX][j]) <= 3 for j in range(4))
        ), wait_s=0.8)
        time.sleep(0.4)
        after = latest_state()
        if after != before:
            failures.append(f"mixed disabled tap changed state: {before} -> {after}")
        mixed_checks["disabledTap"] = {"stateBefore": before, "stateAfter": after}

        # Single enabled click, select and reselect.
        def tap_logical(index: int, wait_s: float = 0.45) -> None:
            nodes2, _parents2, _xml2 = dump_ui()
            target = next(
                node for node in nodes2
                if node.get("content-desc") == DESTINATIONS[index][1]
                and all(abs(_NAV.node_bounds(node)[j] - current_slots(False)[index][j]) <= 3 for j in range(4))
            )
            tap_node(mixed_dir, target, wait_s=wait_s)

        tap_logical(2)
        after_select = wait_state(
            lambda s: s["selected"] == 2 and s["history"] == [0]
            and s["raw"] == [0, 0, 1, 0] and s["accepted"] == [0, 0, 1, 0],
            "mixed enabled click Reading list", 15.0,
        )
        nodes, parents = wait_ui(
            mixed_dir, "mixed-after-enabled-click",
            lambda n, p: any("Selected: Reading list" == (x.get("text") or "") for x in n),
        )
        items, issues = describe_items(nodes, current_slots(False), after_select["selected"], mixed_mask("partial"))
        failures.extend(f"mixed-after-enabled-click: {issue}" for issue in issues)
        mixed_checks["enabledClick"] = {"state": after_select, "items": items}

        tap_logical(2)
        after_reselect = wait_state(
            lambda s: s["selected"] == 2 and s["history"] == [0]
            and s["raw"] == [0, 0, 2, 0] and s["accepted"] == [0, 0, 2, 0]
            and s["reselect"] == 1,
            "mixed enabled reselect", 15.0,
        )
        mixed_checks["enabledReselect"] = {"state": after_reselect}

        tap_logical(3)
        after_profile = wait_state(
            lambda s: s["selected"] == 3 and s["history"] == [0, 2]
            and s["raw"] == [0, 0, 2, 1] and s["accepted"] == [0, 0, 2, 1],
            "mixed enabled Profile click", 15.0,
        )
        nodes, parents = wait_ui(
            mixed_dir, "mixed-after-profile",
            lambda n, p: any("Selected: Profile" == (x.get("text") or "") for x in n),
        )
        items, issues = describe_items(nodes, current_slots(False), after_profile["selected"], mixed_mask("partial"))
        failures.extend(f"mixed-after-profile: {issue}" for issue in issues)
        mixed_checks["enabledSelectProfile"] = {"state": after_profile, "items": items}

        # Disabled motion: a real horizontal swipe across enabled items must not navigate.
        slots = current_slots(False)
        x1 = (slots[3][0] + slots[3][2]) // 2
        x2 = (slots[0][0] + slots[0][2]) // 2
        y = (slots[0][1] + slots[0][3]) // 2
        note(mixed_dir, f"swipe while mixed disabled: {x1},{y} -> {x2},{y} 800ms")
        shell("input", "swipe", str(x1), str(y), str(x2), str(y), "800")
        time.sleep(1.0)
        after_drag_disabled = latest_state()
        if after_drag_disabled != after_profile:
            failures.append(f"mixed disabled drag changed state: {after_profile} -> {after_drag_disabled}")
        mixed_checks["disabledDrag"] = {"state": after_drag_disabled, "swipedFromIndex": 3, "toIndex": 0}
        capture(mixed_dir, "mixed-disabled-drag")

        # Restore all enabled via the probe button, then verify lens drag again.
        nodes, parents, _xml = dump_ui()
        _NAV.find_text_node(nodes, "Enable all items")
        tap_node(mixed_dir, _NAV.find_text_node(nodes, "Enable all items"), wait_s=0.6)
        wait_records(
            lambda r: _mixed_from_log(logcat_probe()) == "restored",
            "mixed restored log label", 10.0,
        )
        nodes, parents = wait_ui(
            mixed_dir, "mixed-restored",
            lambda n, p: any("mixed=restored" in (x.get("text") or "") for x in n),
        )
        restored_state = wait_state(
            lambda s: s == after_profile, "mixed restored state", 10.0
        )
        items, issues = describe_items(nodes, current_slots(False), restored_state["selected"], mixed_mask("restored"))
        failures.extend(f"mixed-restored: {issue}" for issue in issues)
        mixed_checks["restored"] = {"state": restored_state, "items": items}
        capture(mixed_dir, "mixed-restored")

        # With motionEnabled true again the real upstream lens drag must commit exactly once.
        x1 = (slots[3][0] + slots[3][2]) // 2
        x2 = (slots[1][0] + slots[1][2]) // 2
        note(mixed_dir, f"swipe after restore: {x1},{y} -> {x2},{y} 800ms")
        shell("input", "swipe", str(x1), str(y), str(x2), str(y), "800")
        after_drag_restored = wait_state(
            lambda s: s["selected"] == 1 and s["history"] == [0, 2, 3]
            and s["raw"] == [0, 1, 2, 1] and s["accepted"] == [0, 1, 2, 1]
            and s["reselect"] == 1,
            "mixed restored drag commit to Discover", 18.0,
        )
        nodes, parents = wait_ui(
            mixed_dir, "mixed-after-restored-drag",
            lambda n, p: any("Selected: Discover" == (x.get("text") or "") for x in n),
        )
        items, issues = describe_items(nodes, current_slots(False), after_drag_restored["selected"], mixed_mask("restored"))
        failures.extend(f"mixed-after-restored-drag: {issue}" for issue in issues)
        mixed_checks["restoredDragCommit"] = {"state": after_drag_restored, "items": items}
        capture(mixed_dir, "mixed-after-restored-drag")
        # One more enabled click after restore (also covers the formerly disabled slot).
        tap_logical(1)
        after_restored_reselect = wait_state(
            lambda s: s["selected"] == 1 and s["history"] == [0, 2, 3]
            and s["raw"] == [0, 2, 2, 1] and s["accepted"] == [0, 2, 2, 1]
            and s["reselect"] == 2,
            "mixed restored reselect formerly-disabled Discover", 15.0,
        )
        mixed_checks["restoredReselect"] = {"state": after_restored_reselect}

        scenario_results[name] = {
            "scenario": name,
            "description": "one disabled item (index 1 Discover); others enabled; restore all enabled and drag",
            "enabledMaskPartial": mixed_mask("partial"),
            "checks": mixed_checks,
            "failures": [failure for failure in failures if failure.startswith("mixed")],
            "passed": not any(failure.startswith("mixed") for failure in failures),
        }
        (mixed_dir / "run.json").write_text(
            json.dumps(scenario_results[name], indent=2, ensure_ascii=False), encoding="utf-8"
        )
        (mixed_dir / "environment.json").write_text(
            json.dumps({**metadata, "scenario": name}, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        (mixed_dir / "probe.log").write_text(logcat_probe(), encoding="utf-8")

        # ---------------------------------------------------------------- P2-2 RTL semantics
        rtl_checks: dict = {}
        rtl_failures: list[str] = []
        name = "rtl-semantics"
        launch(["--ez", "navigation-rtl", "true"])
        initial = wait_state(
            lambda s: s["platform"] == "AndroidAgsl"
            and s["actual"] == "AndroidAgsl"
            and s["selected"] == 0
            and s["history"] == []
            and s["raw"] == [0, 0, 0, 0]
            and s["accepted"] == [0, 0, 0, 0]
            and s["reselect"] == 0
            and s["back"] == 0,
            "rtl initial state", 35.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and "window" in r["rects"]
            and r["insets"] and r["padding"] and r["insets"][-1]["statusTop"] > 0,
            "rtl geometry", 25.0,
        )
        nodes, parents = wait_ui(rtl_dir, "rtl-initial", mix_ready)
        if not any("layout=Floating" in (node.get("text") or "") for node in nodes):
            rtl_failures.append("rtl-initial: UI does not show layout=Floating")
        rtl_slots_initial = current_slots(True)
        items, issues = describe_items(nodes, rtl_slots_initial, initial["selected"], [True] * 4)
        rtl_failures.extend(f"rtl-initial: {issue}" for issue in issues)
        rtl_checks["initial"] = {"state": initial, "semanticSlotsLogicalOrder": rtl_slots_initial, "items": items}
        capture(rtl_dir, "rtl-initial")

        def rtl_tap(index: int) -> None:
            dump_nodes, _parents, _xml = dump_ui()
            target = next(
                node for node in dump_nodes
                if node.get("content-desc") == DESTINATIONS[index][1]
                and all(abs(_NAV.node_bounds(node)[j] - rtl_slots_initial[index][j]) <= 3 for j in range(4))
            )
            tap_node(rtl_dir, target, wait_s=0.4)

        rtl_tap(0)
        after_home = wait_state(
            lambda s: s["selected"] == 0 and s["raw"] == [1, 0, 0, 0] and s["accepted"] == [1, 0, 0, 0]
            and s["reselect"] == 1,
            "rtl Home tap (rightmost physical slot)", 15.0,
        )
        rtl_tap(1)
        after_discover = wait_state(
            lambda s: s["selected"] == 1 and s["history"] == [0]
            and s["raw"] == [1, 1, 0, 0] and s["accepted"] == [1, 1, 0, 0],
            "rtl Discover tap (second physical slot from right)", 15.0,
        )
        nodes, parents = wait_ui(
            rtl_dir, "rtl-selected-discover",
            lambda n, p: any("Selected: Discover" == (x.get("text") or "") for x in n),
        )
        items, issues = describe_items(nodes, rtl_slots_initial, after_discover["selected"], [True] * 4)
        rtl_failures.extend(f"rtl-selected-discover: {issue}" for issue in issues)
        rtl_checks["tapDiscover"] = {"state": after_discover, "items": items}
        capture(rtl_dir, "rtl-selected-discover")

        rtl_tap(2)
        after_reading = wait_state(
            lambda s: s["selected"] == 2 and s["history"] == [0, 1]
            and s["raw"] == [1, 1, 1, 0] and s["accepted"] == [1, 1, 1, 0],
            "rtl Reading list tap (second physical slot from left)", 15.0,
        )
        rtl_tap(3)
        after_profile = wait_state(
            lambda s: s["selected"] == 3 and s["history"] == [0, 1, 2]
            and s["raw"] == [1, 1, 1, 1] and s["accepted"] == [1, 1, 1, 1],
            "rtl Profile tap (leftmost physical slot)", 15.0,
        )
        rtl_checks["tapMapping"] = {
            "afterHome": after_home, "afterDiscover": after_discover,
            "afterReadingList": after_reading, "afterProfile": after_profile,
            "note": "Each semantic node's center was tapped; the host selected exactly the node's logical index.",
        }

        # Pinned upstream RTL limitation: its tab-row Row mirrors, but GlassTabBarGeometry
        # centreOf/nearestIndex remains LTR. Drag rightmost Home -> leftmost Profile commits
        # index 0 instead of index 3. This is recorded, not claimed as supported.
        slot = rtl_slots_initial[0]  # Home's actual rightmost slot
        leftslot = rtl_slots_initial[3]  # Profile's actual leftmost slot
        x1, y1 = (slot[0] + slot[2]) // 2, (slot[1] + slot[3]) // 2
        x2 = (leftslot[0] + leftslot[2]) // 2
        note(rtl_dir, f"RTL upstream limitation probe: drag rightmost Home -> leftmost Profile: {x1},{y1} -> {x2},{y1} 800ms")
        before_rtl_drag = latest_state()
        shell("input", "swipe", str(x1), str(y1), str(x2), str(y1), "800")
        time.sleep(1.2)
        after_rtl_drag = latest_state()
        actual_changed = after_rtl_drag != before_rtl_drag
        # Pinned 1.0.0 observed behavior (manual + this run): commit index 0, not Profile index 3.
        upstream_limit_observed = (
            actual_changed
            and after_rtl_drag["selected"] == 0
            and after_rtl_drag["raw"] == [2, 1, 1, 1]
            and after_rtl_drag["accepted"] == [2, 1, 1, 1]
        )
        rtl_checks["upstreamRtlLimitations"] = {
            "selectedBefore": before_rtl_drag["selected"],
            "dragFromPhysical": "rightmost Home",
            "dragToPhysical": "leftmost Profile",
            "expectedIfRtlAware": "select Profile (index 3)",
            "observedState": after_rtl_drag,
            "observedCommittedIndex": (
                next((i for i in range(4) if after_rtl_drag["accepted"][i] > before_rtl_drag["accepted"][i]), None)
            ),
            "observedAsPinnedUpstreamLimit": upstream_limit_observed,
            "limitation": (
                "Pinned LiquidGlass 1.0.0 GlassTabBar mirrors the item Row but its "
                "GlassTabBarGeometry.centreOf/nearestIndex have no RTL conversion. "
                "A rightmost->leftmost drag commits index 0 (Home) rather than the "
                "physically targeted leftmost item (Profile, index 3)."
            ),
            "sourceEvidence": "core GlassTabBar.kt lines 181/192/603/1335-1343 (rtl only used for accessory); "
                              "geometry index stays LTR while ItemRow Row is RTL-mirrored.",
            "note": "P2-2 fixes ONLY our semantic overlay coordinates. RTL is not claimed as supported "
                    "for Floating while this upstream limitation is unresolved; maintainer decision requested.",
        }
        rtl_checks["upstreamLimitationScreenshot"] = "rtl-selected-discover.png"
        rtl_checks["upstreamLimitationScreenshotNote"] = (
            "State is Selected: Discover (index 1, selected semantic at the second physical slot from right), "
            "but the pinned upstream selected ink displays the Reading list item in the lens area."
        )
        capture(rtl_dir, "rtl-after-drag")

        scenario_results[name] = {
            "scenario": name,
            "description": "P2-2 semantic overlay coordinates in RTL composition; same AGSL device",
            "semanticsAlignmentPassed": not rtl_failures,
            "upstreamRtlSupported": not upstream_limit_observed,
            "upstreamRtlDecision": "Maintainer decision requested; RTL is not claimed as supported.",
            "checks": rtl_checks,
            "failures": rtl_failures,
            "passed": not rtl_failures and upstream_limit_observed,
        }
        (rtl_dir / "run.json").write_text(
            json.dumps(scenario_results[name], indent=2, ensure_ascii=False), encoding="utf-8"
        )
        (rtl_dir / "environment.json").write_text(
            json.dumps(
                {**metadata, "scenario": name,
                 "layoutDirection": "Compose LocalLayoutDirection.Rtl via probe --ez navigation-rtl true; OS locale unchanged",
                 "upstreamRtlLimitation": "recorded for maintainer decision; not claimed supported"},
                indent=2, ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (rtl_dir / "probe.log").write_text(logcat_probe(), encoding="utf-8")
        failures.extend(rtl_failures)
        if not upstream_limit_observed:
            failures.append(
                "RTL upstream limitation was not observed as recorded for pinned 1.0.0; "
                "re-check the maintainer decision before claiming RTL support"
            )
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
        "scope": metadata["scope"],
        "baseline": metadata["baseline"],
        "source": metadata["source"],
        "apkSha256": metadata["apk_sha256"],
        "installedApkSha256": metadata.get("installed_apk_sha256"),
        "density": density,
        "device": metadata["device"],
        "scenarios": scenario_results,
        "skipped": skipped,
        "failures": failures,
        "passed": not failures,
        "notClaimed": [
            "No full Floating/Material matrix rerun; original evidence reused.",
            "RTL Floating support is NOT claimed: pinned upstream GlassTabBar selection ink and drag geometry remain RTL-incorrect; maintainer decision requested.",
            "No TalkBack traversal, keyboard focus order, performance or GPU timing claim.",
        ],
        "screenshots": {
            str(path.relative_to(evidence)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(evidence.rglob("*.png"))
        },
        "xml": {
            str(path.relative_to(evidence)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(evidence.rglob("*.xml"))
        },
    }
    (evidence / "run.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    verdict = "PASS" if result["passed"] else "FAIL"
    print(f"{verdict} RIN-52 Floating revision ({metadata['device']['sdk']}): failures={failures}")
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
