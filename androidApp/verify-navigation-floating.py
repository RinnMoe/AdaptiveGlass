#!/usr/bin/env python3
"""Targeted RIN-52 Floating glass navigation verifier.

This verifies the Android-only Floating layout, its Material capsule host fallback and the
matching host-owned state/callback contract. It does not repeat the complete historical
Material navigation matrix; run verify-navigation-probe.py separately for the optional
targeted Material regression.

Usage:
    python androidApp/verify-navigation-floating.py --serial <serial> --apk <apk> --evidence <dir>

The verifier temporarily changes font scale, rotation and (on emulators) wm size and the
gesture/three-button overlay; it restores them in finally. Use only a dedicated device.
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


_NAV = _load_helper("_verify_navigation_floating_base", "verify-navigation-probe.py")
PACKAGE = _NAV.PACKAGE
ACTIVITY = _NAV.ACTIVITY
DESTINATIONS = _NAV.DESTINATIONS
_TOOLBAR = _NAV._TOOLBAR
_SHOWCASE = _NAV._SHOWCASE


def parse_floating_log(text: str) -> dict:
    parsed = _NAV.parse_probe_log(text)
    parsed["layouts"] = [m.group(1) for m in re.finditer(r" layout=([A-Za-z]+)", text)]
    return parsed


def floating_slots(bar, insets, density: float, count: int):
    """Derive the four item slots from the upstream Row/insets/62dp Calm geometry."""
    left_inset = max(insets["safeLeft"], insets["navLeft"])
    right_inset = max(insets["safeRight"], insets["navRight"])
    margin = round(20.0 * density)
    vertical = round(8.0 * density)
    content_padding = round(6.0 * density)
    capsule_left = bar[0] + left_inset + margin
    capsule_right = bar[2] - right_inset - margin
    top = bar[1] + vertical
    bottom = bar[3] - insets["navBottom"] - vertical
    row_left = capsule_left + content_padding
    row_right = capsule_right - content_padding
    return [
        (
            row_left + round((row_right - row_left) * index / count),
            top,
            row_left + round((row_right - row_left) * (index + 1) / count),
            bottom,
        )
        for index in range(count)
    ]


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
        # Android 7's logcat exits 1 when a cleared buffer or filter yields no lines.
        return shell("logcat", "-d", "-v", "brief", "-s", "AGNavProbe:I", check=False)

    def records() -> dict:
        return parse_floating_log(logcat_probe())

    def states() -> list[dict]:
        return records()["states"]

    def latest_state():
        parsed = states()
        return parsed[-1] if parsed else None

    def wait_state(predicate, description: str, timeout_s: float = 30.0) -> dict:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            parsed = states()
            if parsed and predicate(parsed[-1]):
                return parsed[-1]
            time.sleep(0.25)
        raise AssertionError(f"Timed out waiting for {description}: {logcat_probe()[-1400:]}")

    def wait_records(predicate, description: str, timeout_s: float = 30.0) -> dict:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            parsed = records()
            if predicate(parsed):
                return parsed
            time.sleep(0.25)
        raise AssertionError(f"Timed out waiting for {description}: {logcat_probe()[-1400:]}")

    def dump_ui(timeout_s: float = 60.0):
        remote = "/sdcard/rin52-floating-probe.xml"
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
                    time.sleep(0.4)
                    continue
                has_destination = any(
                    node.get("content-desc") == DESTINATIONS[0][1] for node in nodes
                )
                has_package = any(node.get("package") == PACKAGE for node in nodes)
                if len(nodes) > 3 and has_destination and has_package:
                    return nodes, parents, xml
            last_error = dumped
            time.sleep(0.4)
        raise RuntimeError(f"uiautomator dump failed: {last_error}")

    def save_ui(label: str, nodes, parents, xml: bytes) -> None:
        (evidence / f"{label}.xml").write_bytes(xml)

    def wait_ui(label: str, predicate, timeout_s: float = 45.0):
        deadline = time.monotonic() + timeout_s
        last_error = ""
        while time.monotonic() < deadline:
            try:
                nodes, parents, xml = dump_ui(
                    timeout_s=min(20.0, max(5.0, deadline - time.monotonic()))
                )
                if predicate(nodes, parents):
                    save_ui(label, nodes, parents, xml)
                    return nodes, parents
            except Exception as error:  # retry transient uiautomator dumps
                last_error = str(error)
            time.sleep(0.4)
        raise AssertionError(f"UI predicate timed out for {label}: {last_error}")

    def note(action: str) -> None:
        with (evidence / "inputs.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%H:%M:%S')} {action}\n")

    def tap_point(x: int, y: int, wait_s: float = 0.4) -> None:
        note(f"tap {x},{y}")
        shell("input", "tap", str(x), str(y))
        time.sleep(wait_s)

    def tap_node(node: ET.Element, wait_s: float = 0.4) -> None:
        left, top, right, bottom = _NAV.node_bounds(node)
        tap_point((left + right) // 2, (top + bottom) // 2, wait_s)

    def capture(label: str):
        time.sleep(0.45)
        data = exec_out("screencap", "-p", timeout=30)
        (evidence / f"{label}.png").write_bytes(data)
        return data, _TOOLBAR.decode_png_bytes(data)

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

    def display_size() -> tuple[int, int]:
        match = re.findall(r"(?:Override|Physical) size: (\d+)x(\d+)", shell("wm", "size"))
        if not match:
            raise RuntimeError(f"Unable to read wm size: {shell('wm', 'size')!r}")
        return int(match[-1][0]), int(match[-1][1])

    def launch(host: str | None = None, backdrop: bool = True) -> None:
        shell("am", "force-stop", PACKAGE)
        shell("logcat", "-c")
        args = [
            "am", "start", "-W", "-n", ACTIVITY,
            "--ez", "navigation-probe", "true",
            "--es", "navigation-layout", "floating",
        ]
        if host is not None:
            args += ["--es", "navigation-host", host]
        if not backdrop:
            args += ["--ez", "navigation-no-backdrop", "true"]
        shell(*args, timeout=45)

    def current_focus() -> str:
        return _NAV.parse_current_focus(shell("dumpsys", "window"))

    def focus_ok() -> bool:
        return current_focus().startswith(f"{PACKAGE}/")

    def current_floating_slots(density: float, count: int):
        rec = records()
        if not rec["rects"].get("bar") or not rec["rects"].get("window") or not rec["insets"]:
            return None
        bar = rec["rects"]["bar"][-1]
        insets = rec["insets"][-1]
        return floating_slots(bar, insets, density, count)

    def find_root(
        nodes,
        parents,
        accessible_name: str,
        min_target_px: float,
        expected_bounds: tuple[int, int, int, int] | None,
    ):
        """Return (root, label_or_None, style).

        Glass Floating exposes an explicit accessible View with the name directly (the
        GlassOverlay adapter). Material fallback / missing-backdrop upstream fallback expose a
        selectable ancestor with a label TextView carrying the name.
        """
        matches = [n for n in nodes if n.get("content-desc") == accessible_name]
        if not matches:
            raise AssertionError(f"No node with content-desc {accessible_name!r}")

        def is_expected(node) -> bool:
            if expected_bounds is None:
                return False
            b = _NAV.node_bounds(node)
            return (
                abs(b[0] - expected_bounds[0]) <= 3
                and abs(b[1] - expected_bounds[1]) <= 3
                and abs(b[2] - expected_bounds[2]) <= 3
                and abs(b[3] - expected_bounds[3]) <= 3
            )

        for node in matches:
            # The GlassOverlay adapter puts the accessible name directly on the item slot.
            if is_expected(node):
                return node, None, "accessible-overlay"
        label = next((n for n in matches if n.get("text")), matches[0])
        node = label
        while node in parents:
            node = parents[node]
            if is_expected(node):
                return node, label, "selectable-ancestor"
        bounds_debug = [
            (_NAV.node_bounds(n), n.get("text"), n.get("selected"), n.get("enabled"))
            for n in matches
        ]
        raise AssertionError(
            f"No item root at expected slot {expected_bounds} for {accessible_name!r}; matches={bounds_debug}"
        )

    def item_checks(nodes, parents, state: dict, density: float):
        min_target = 48.0 * density
        issues: list[str] = []
        items = []
        previous_right = None
        slots = current_floating_slots(density, len(DESTINATIONS))
        for index, (label, accessible_name) in enumerate(DESTINATIONS):
            expected_bounds = slots[index] if slots else None
            root, label_node, style = find_root(
                nodes, parents, accessible_name, min_target, expected_bounds
            )
            bounds = _NAV.node_bounds(root)
            label_text = None
            label_desc = None
            if label_node is not None:
                label_text = label_node.get("text")
                label_desc = label_node.get("content-desc")
            root_desc = root.get("content-desc") or ""
            accessible = root_desc or label_desc or ""
            attrs = {
                "label": label,
                "contentDescription": accessible_name,
                "accessibleName": accessible,
                "text": label_text,
                "semanticStyle": style,
                "selected": root.get("selected") == "true",
                "enabled": root.get("enabled") == "true",
                "clickable": root.get("clickable") == "true",
                "focusable": root.get("focusable") == "true",
                "bounds": bounds,
                "widthPx": bounds[2] - bounds[0],
                "heightPx": bounds[3] - bounds[1],
            }
            items.append(attrs)
            if accessible != accessible_name:
                issues.append(f"{accessible_name}: accessible name is {accessible!r}")
            if label_node is not None and _NAV.normalize_text(label_text) != label:
                issues.append(f"{accessible_name}: visible label text is {label_text!r}")
            if label_node is not None and label_desc != accessible_name:
                issues.append(f"{accessible_name}: label content-desc is {label_desc!r}")
            if attrs["selected"] != (state["selected"] == index):
                issues.append(
                    f"{accessible_name}: selected={attrs['selected']} but host selected={state['selected']}"
                )
            if attrs["enabled"] != state["enabled"]:
                issues.append(
                    f"{accessible_name}: enabled={attrs['enabled']} but host enabled={state['enabled']}"
                )
            if style == "accessible-overlay" and state["enabled"] and not attrs["focusable"]:
                issues.append(f"{accessible_name}: enabled overlay semantic node is not focusable")
            if not state["enabled"] and (attrs["enabled"] or attrs["focusable"]):
                issues.append(f"{accessible_name}: disabled item still advertises enabled/click/focus")
            if attrs["widthPx"] < min_target - 1 or attrs["heightPx"] < min_target - 1:
                issues.append(f"{accessible_name}: touch target below 48dp: {bounds}")
            if previous_right is not None and bounds[0] < previous_right - 1:
                issues.append(f"{accessible_name}: overlaps previous item: {bounds}")
            previous_right = bounds[2]
        if len({tuple(item["bounds"]) for item in items}) != len(items):
            issues.append("Floating item bounds are not distinct")
        widths = [item["widthPx"] for item in items]
        if max(widths) - min(widths) > 2:
            issues.append(f"Floating item widths are not equal shares: {widths}")
        return items, issues

    def geometry_checks(density: float, *, record: dict) -> list[str]:
        rec = records()
        bar = rec["rects"]["bar"][-1]
        window = rec["rects"]["window"][-1]
        insets = rec["insets"][-1]
        padding = rec["padding"][-1]
        issues: list[str] = []
        min_target = 48.0 * density
        if window[0] != 0 or window[1] != 0:
            issues.append(f"window origin is not 0,0: {window}")
        if bar[0] != window[0] or bar[2] != window[2]:
            issues.append(f"Floating outer row does not span the window width: bar={bar} window={window}")
        if bar[3] != window[3]:
            issues.append(f"Floating outer row does not reach the window bottom: bar={bar} window={window}")
        if abs(padding["bottom"] - (bar[3] - bar[1])) > 2:
            issues.append(
                f"Scaffold bottom padding {padding['bottom']} != outer Floating height {bar[3] - bar[1]}"
            )
        if abs(padding["top"] - insets["statusTop"]) > 2:
            issues.append(f"Scaffold top padding {padding['top']} != status top inset {insets['statusTop']}")

        left_inset = max(insets["safeLeft"], insets["navLeft"])
        right_inset = max(insets["safeRight"], insets["navRight"])
        margin = round(20.0 * density)
        vertical = round(8.0 * density)
        capsule_height = round(62.0 * density)
        outer_height = round(78.0 * density)
        capsule = [
            bar[0] + left_inset + margin,
            bar[1] + vertical,
            bar[2] - right_inset - margin,
            bar[3] - insets["navBottom"] - vertical,
        ]
        if bar[3] - bar[1] - insets["navBottom"] < outer_height - 2:
            issues.append(
                f"Floating outer content height below 78dp: {bar[3] - bar[1]}px with bottom inset {insets['navBottom']}px"
            )
        if abs((capsule[3] - capsule[1]) - capsule_height) > 2:
            issues.append(f"capsule height {capsule[3] - capsule[1]} != 62dp ({capsule_height}px)")
        if capsule[0] - (bar[0] + left_inset) != margin:
            issues.append(f"capsule left margin != 20dp: {capsule[0] - bar[0] - left_inset} vs {margin}")
        if (bar[2] - right_inset) - capsule[2] != margin:
            issues.append(f"capsule right margin != 20dp: {bar[2] - right_inset - capsule[2]} vs {margin}")
        if capsule[1] - bar[1] != vertical:
            issues.append(f"capsule top margin != 8dp: {capsule[1] - bar[1]} vs {vertical}")
        if bar[3] - insets["navBottom"] - capsule[3] != vertical:
            issues.append(f"capsule bottom margin above nav inset != 8dp: {bar[3] - insets['navBottom'] - capsule[3]} vs {vertical}")
        if capsule[3] > window[3] - insets["navBottom"]:
            issues.append(f"capsule overlaps bottom system inset: capsule={capsule} insets={insets}")

        content_padding = round(6.0 * density)
        row_bounds = [
            capsule[0] + content_padding,
            capsule[1],
            capsule[2] - content_padding,
            capsule[3],
        ]
        items = record.get("items") or []
        for index, item in enumerate(items):
            left, top, right, bottom = item["bounds"]
            expected_left = row_bounds[0] + round((row_bounds[2] - row_bounds[0]) * index / max(1, len(items)))
            expected_right = row_bounds[0] + round((row_bounds[2] - row_bounds[0]) * (index + 1) / max(1, len(items)))
            if abs(left - expected_left) > 2 or abs(right - expected_right) > 2 or abs(top - row_bounds[1]) > 2 or abs(bottom - row_bounds[3]) > 2:
                issues.append(
                    f"{item['contentDescription']}: bounds {item['bounds']} do not match Floating slot "
                    f"[{expected_left},{row_bounds[1]},{expected_right},{row_bounds[3]}]"
                )
            if left < capsule[0] or right > capsule[2]:
                issues.append(f"{item['contentDescription']}: item outside capsule {capsule}: {item['bounds']}")
            if bottom > window[3] - insets["navBottom"]:
                issues.append(f"{item['contentDescription']}: item enters bottom inset region: {item['bounds']}")
            if item["widthPx"] < min_target - 1 or item["heightPx"] < min_target - 1:
                issues.append(f"{item['contentDescription']}: item touch target below 48dp")

        record["geometry"] = {
            "windowPx": window,
            "outerBarPx": bar,
            "capsulePx": capsule,
            "capsuleHeightPx": capsule[3] - capsule[1],
            "capsuleCornerShape": "RoundedCornerShape(percent = 50); radius = capsule height / 2",
            "itemRowPx": row_bounds,
            "insetsPx": insets,
            "paddingPx": padding,
            "density": density,
            "minTargetPx": min_target,
        }
        return issues

    def item_bounds(items, index: int) -> tuple[int, int, int, int]:
        return items[index]["bounds"]

    def tap_item(items, index: int, wait_s: float = 0.35) -> None:
        left, top, right, bottom = item_bounds(items, index)
        tap_point((left + right) // 2, (top + bottom) // 2, wait_s)

    def swipe_items(items, first: int, second: int, ms: int = 800) -> None:
        a = item_bounds(items, first)
        b = item_bounds(items, second)
        x1, y1 = (a[0] + a[2]) // 2, (a[1] + a[3]) // 2
        x2, y2 = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
        note(f"swipe {x1},{y1} -> {x2},{y2} {ms}ms")
        shell("input", "swipe", str(x1), str(y1), str(x2), str(y2), str(ms))

    def cancel_drag(items, first: int, second: int, preview_label: str | None = None) -> bool:
        a = item_bounds(items, first)
        b = item_bounds(items, second)
        x1, y1 = (a[0] + a[2]) // 2, (a[1] + a[3]) // 2
        x2, y2 = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
        note(f"drag DOWN {x1},{y1} MOVE {x2},{y2} CANCEL")
        for event, x, y in (
            ("DOWN", x1, y1),
            ("MOVE", (x1 + x2) // 2, y1),
            ("MOVE", x2, y2),
        ):
            result = run(
                "shell", "input", "motionevent", event, str(x), str(y), check=False, timeout=20
            )
            if result.returncode != 0:
                return False
            time.sleep(0.16)
        if preview_label is not None:
            # Capture the held upstream lens while the finger is still down; this is a
            # transient preview and must not commit any callback yet.
            time.sleep(0.12)
            capture(preview_label)
        result = run(
            "shell", "input", "motionevent", "CANCEL", str(x2), str(y2),
            check=False, timeout=20,
        )
        if result.returncode != 0:
            return False
        return True

    def snapshot_log(name: str) -> None:
        (evidence / name).write_text(logcat_probe(), encoding="utf-8")

    def tap_text(text: str) -> None:
        nodes, parents, _ = dump_ui()
        tap_node(_NAV.find_text_node(nodes, text), wait_s=0.45)

    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / "inputs.log").write_text("", encoding="utf-8")
    checks: dict = {}
    failures: list[str] = []
    skipped: list[str] = []
    original_settings: dict[tuple[str, str], str] = {}
    size_changed = False
    three_button_toggled = False
    original_rotation_mode = ""
    use_wm_rotation = False
    previous_size_override: str | None = None
    metadata: dict = {"serial": "<redacted>", "apk": apk.name, "layout": "Floating"}

    def get_setting(namespace: str, key: str) -> str:
        return shell("settings", "get", namespace, key)

    def set_setting(namespace: str, key: str, value: str) -> None:
        if (namespace, key) not in original_settings:
            original_settings[(namespace, key)] = get_setting(namespace, key)
        shell("settings", "put", namespace, key, value)

    def restore_settings() -> None:
        for (namespace, key), value in list(original_settings.items()):
            if not value or value == "null":
                shell("settings", "delete", namespace, key, check=False)
            else:
                shell("settings", "put", namespace, key, value, check=False)
        original_settings.clear()

    try:
        shell("input", "keyevent", "KEYCODE_WAKEUP")
        shell("wm", "dismiss-keyguard")
        metadata.update(
            {
                "apk_sha256": _SHOWCASE.sha256_file(apk),
                "source": _NAV.git_provenance(Path(__file__).resolve().parent.parent),
                "model": shell("getprop", "ro.product.model"),
                "manufacturer": shell("getprop", "ro.product.manufacturer"),
                "android_release": shell("getprop", "ro.build.version.release"),
                "sdk": int(shell("getprop", "ro.build.version.sdk")),
                "fingerprint": shell("getprop", "ro.build.fingerprint"),
                "build_type": shell("getprop", "ro.build.type"),
                "abi": shell("getprop", "ro.product.cpu.abi"),
                "hardware": shell("getprop", "ro.hardware"),
                "soc_model": shell("getprop", "ro.soc.model"),
                "emulator_flag": shell("getprop", "ro.kernel.qemu"),
                "wm_size_before": shell("wm", "size"),
                "wm_density_before": shell("wm", "density"),
                "font_scale_before": get_setting("system", "font_scale"),
                "navigation_mode_before": get_setting("secure", "navigation_mode"),
                "accelerometer_rotation_before": get_setting("system", "accelerometer_rotation"),
                "user_rotation_before": get_setting("system", "user_rotation"),
                "rotation_mode_before": shell("wm", "user-rotation", check=False),
            }
        )
        metadata["is_emulator"] = (
            metadata["emulator_flag"] == "1" or serial.startswith("emulator-")
        )
        api = metadata["sdk"]
        expected_material = "AndroidAgsl" if api >= 33 else "AndroidVisualFallback"
        metadata["expected_material"] = expected_material
        metadata["expected_fallback"] = "unavailable host -> non-glass Floating capsule"
        original_rotation_mode = metadata["rotation_mode_before"]
        use_wm_rotation = (
            original_rotation_mode.strip() == "free"
            or original_rotation_mode.strip().startswith("lock ")
        )
        size_match = re.search(r"Override size: (\d+x\d+)", metadata["wm_size_before"])
        previous_size_override = size_match.group(1) if size_match else None

        timeout = get_setting("system", "screen_off_timeout").strip()
        if timeout.lstrip("-").isdigit() and int(timeout) < 600000:
            set_setting("system", "screen_off_timeout", "900000")

        run("install", "-r", str(apk.resolve()), timeout=120)
        installed_sha, installed_path, readback_method, build_type = (
            _SHOWCASE.read_installed_apk_sha256(adb, serial, PACKAGE)
        )
        _SHOWCASE.verify_installed_apk_sha256(metadata["apk_sha256"], installed_sha)
        metadata.update(
            {
                "installed_apk_sha256": installed_sha,
                "installed_apk_path": "<redacted-installed-base.apk>",
                "readback_method": readback_method,
                "installed_build_type": build_type,
            }
        )
        (evidence / "environment.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        density = density_px()

        def initial_predicate(s: dict) -> bool:
            return (
                s["platform"] == expected_material
                and s["host"] == "AndroidBackdrop"
                and s["actual"] == expected_material
                and s["selected"] == 0
                and s["history"] == []
                and not s["dark"]
                and s["enabled"]
                and s["phase"] == 0
                and s["raw"] == [0, 0, 0, 0]
                and s["accepted"] == [0, 0, 0, 0]
                and s["reselect"] == 0
                and s["back"] == 0
            )

        def wait_floating_ui(label: str, state: dict, timeout_s: float = 45.0):
            result = wait_ui(
                label,
                lambda n, p: all(
                    any(x.get("content-desc") == name for x in n) for _, name in DESTINATIONS
                ),
                timeout_s,
            )
            nodes, parents = result
            items, issues = item_checks(nodes, parents, state, density)
            failures.extend(issues)
            return nodes, parents, items

        def set_layout_check(record: dict, label: str) -> None:
            rec = records()
            if rec.get("layouts") and rec["layouts"][-1] != "Floating":
                failures.append(f"{label}: AGNavProbe state does not report layout=Floating")
        # ------------------------------------------------------------ initial Floating
        launch()
        initial_state = wait_state(initial_predicate, "initial Floating probe state", 35.0)
        wait_records(
            lambda r: "bar" in r["rects"] and "window" in r["rects"] and r["insets"] and r["padding"],
            "initial Floating geometry logs",
            30.0,
        )
        set_layout_check(checks, "initial")
        nodes, parents, items = wait_floating_ui("initial", initial_state)
        checks["initial"] = {"items": items, "state": initial_state}
        failures.extend(geometry_checks(density, record=checks["initial"]))
        if not any("Selected: Home" == (node.get("text") or "") for node in nodes):
            failures.append("Initial Floating UI does not show Selected: Home")
        if not any("layout=Floating" in (node.get("text") or "") for node in nodes):
            failures.append("Initial Floating UI does not display layout=Floating")
        if not focus_ok():
            failures.append(f"Unexpected window focus initially: {current_focus()!r}")
        initial_data, initial_image = capture("initial")
        nodes, parents, _ = dump_ui()
        tap_node(_NAV.find_text_node(nodes, "Shift backdrop"), wait_s=0.7)
        shifted_state = wait_state(lambda s: s["phase"] == 1, "Floating backdrop phase 1", 15.0)
        time.sleep(0.5)
        _, shifted_image = capture("shift-backdrop")
        checks["backdropSampling"] = {"expected": "sampled (AGSL)" if api >= 33 else "not sampled (visual fallback)"}
        capsule_rect = checks["initial"]["geometry"]["capsulePx"]
        inset = max(6, round(capsule_rect[3] - capsule_rect[1]) // 2)
        interior = (
            capsule_rect[0] + inset,
            capsule_rect[1] + 4,
            capsule_rect[2] - inset,
            capsule_rect[3] - 4,
        )
        # Sample the very corners of the capsule bounding box (8px squares). A capsule is
        # rounded, so the backdrop is visible there and a backdrop shift changes it.
        corner = 8
        corner_regions = (
            (capsule_rect[0], capsule_rect[1], capsule_rect[0] + corner, capsule_rect[1] + corner),
            (capsule_rect[2] - corner, capsule_rect[1], capsule_rect[2], capsule_rect[1] + corner),
            (capsule_rect[0], capsule_rect[3] - corner, capsule_rect[0] + corner, capsule_rect[3]),
            (capsule_rect[2] - corner, capsule_rect[3] - corner, capsule_rect[2], capsule_rect[3]),
        )
        corner_mae = sum(
            _TOOLBAR.mean_abs_diff(initial_image, shifted_image, region) for region in corner_regions
        ) / len(corner_regions)
        sampling_mae = _TOOLBAR.mean_abs_diff(initial_image, shifted_image, interior)
        checks["backdropSampling"].update(
            {
                "meanAbsDiffInterior": sampling_mae,
                "cornerShiftMae": corner_mae,
                "interiorPx": interior,
                "cornerSquaresPx": corner_regions,
                "note": (
                    "Capsule rounded corners show backdrop shift; the interior changes with AGSL sampling."
                    if api >= 33
                    else "API 24-32 upstream fallback does not sample: interior change is small; "
                    "rounded corners still show the shifted backdrop."
                ),
            }
        )
        if api >= 33 and sampling_mae <= 0.05:
            failures.append(f"AGSL Floating capsule did not change after backdrop shift: MAE {sampling_mae}")
        if api < 33 and sampling_mae > 2.0:
            failures.append(f"Non-sampling Floating fallback changed after backdrop shift: MAE {sampling_mae}")
        if api < 33 and corner_mae <= 0.5:
            failures.append(f"Floating capsule corner patches did not reveal the backdrop: MAE {corner_mae}")
        if not focus_ok():
            failures.append(f"Unexpected window focus after shift: {current_focus()!r}")

        # Tap, scroll, duplicate activation.
        nodes, parents, _ = dump_ui()
        tap_item(items, 1)
        after_discover = wait_state(
            lambda s: s["selected"] == 1
            and s["history"] == [0]
            and s["raw"] == [0, 1, 0, 0]
            and s["accepted"] == [0, 1, 0, 0],
            "Floating Discover tap",
            15.0,
        )
        nodes, parents, items = wait_floating_ui("after-discover", after_discover)
        display_w, display_h = display_size()
        note(f"swipe content {display_w // 2},{int(display_h * 0.66)} -> {display_w // 2},{int(display_h * 0.31)} 300ms")
        shell(
            "input", "swipe", str(display_w // 2), str(int(display_h * 0.66)),
            str(display_w // 2), str(int(display_h * 0.31)), "300",
        )
        time.sleep(0.4)
        swipe_rec = wait_records(
            lambda r: r["scroll"] and r["scroll"][-1] > 0, "Floating scroll after content swipe", 10.0
        )
        if not focus_ok():
            failures.append(f"Unexpected window focus after content swipe: {current_focus()!r}")
        nodes, parents, _ = dump_ui()
        tap_item(items, 1, wait_s=0.8)
        after_reselect = wait_state(
            lambda s: s["selected"] == 1
            and s["history"] == [0]
            and s["raw"] == [0, 2, 0, 0]
            and s["accepted"] == [0, 2, 0, 0]
            and s["reselect"] == 1,
            "Floating reselect Discover",
            15.0,
        )
        reselect_rec = records()
        checks["navigation"] = {
            "afterDiscover": after_discover,
            "afterReselect": after_reselect,
            "scrollAfterSwipe": swipe_rec["scroll"][-1],
            "scrollAfterReselect": reselect_rec["scroll"][-1] if reselect_rec["scroll"] else None,
            "afterBack1": None,
            "afterBack2": None,
        }
        if not reselect_rec["scroll"] or reselect_rec["scroll"][-1] != 0:
            failures.append("Host did not scroll to top after Floating reselect")
        nodes, parents, _ = dump_ui()

        # Release-drag commit (upstream GlassTabBar lens).
        swipe_items(items, 1, 2, 800)
        after_drag = wait_state(
            lambda s: s["selected"] == 2
            and s["history"] == [0, 1]
            and s["raw"] == [0, 2, 1, 0]
            and s["accepted"] == [0, 2, 1, 0]
            and s["reselect"] == 1,
            "Floating drag commit to Reading list",
            18.0,
        )
        nodes, parents, items = wait_floating_ui("after-drag", after_drag)
        checks["dragCommit"] = {"state": after_drag, "items": items}

        # Drag cancellation: DOWN -> MOVE -> CANCEL must not commit.
        cancel_supported = cancel_drag(items, 2, 3, preview_label="drag-lens-preview")
        if not cancel_supported:
            skipped.append("drag cancellation: input motionevent unavailable")
        else:
            time.sleep(1.1)
            after_cancel = latest_state()
            if after_cancel != after_drag:
                failures.append(f"Drag CANCEL changed host state: {after_drag} -> {after_cancel}")
            nodes, parents = wait_ui(
                "after-drag-cancel",
                lambda n, p: any("Selected: Reading list" == (x.get("text") or "") for x in n),
                25.0,
            )
            checks["dragCancel"] = {
                "state": after_cancel,
                "supported": True,
                "previewScreenshot": "drag-lens-preview.png",
            }
        snapshot_log("probe-main.log")

        # System Back is host-owned.
        note("press KEYCODE_BACK")
        shell("input", "keyevent", "KEYCODE_BACK")
        after_back1 = wait_state(
            lambda s: s["selected"] == 1 and s["history"] == [0] and s["back"] == 1,
            "Floating first host back",
            15.0,
        )
        note("press KEYCODE_BACK")
        shell("input", "keyevent", "KEYCODE_BACK")
        after_back2 = wait_state(
            lambda s: s["selected"] == 0 and s["history"] == [] and s["back"] == 2,
            "Floating second host back",
            15.0,
        )
        if after_back2["raw"] != after_drag["raw"]:
            failures.append(f"Back changed raw callback counts: {after_back2['raw']}")
        checks["navigation"]["afterBack1"] = after_back1
        checks["navigation"]["afterBack2"] = after_back2
        if not focus_ok():
            failures.append(f"Unexpected window focus after back: {current_focus()!r}")
        nodes, parents, items = wait_floating_ui("after-back", after_back2)

        # Disabled: disabled semantics + raw & accepted unchanged; motion/drag disabled.
        nodes, parents, _ = dump_ui()
        tap_node(_NAV.find_text_node(nodes, "Disable navigation"), wait_s=0.5)
        disabled_state = wait_state(lambda s: not s["enabled"], "Floating disabled state", 15.0)
        nodes, parents, items = wait_floating_ui("disabled", disabled_state)
        checks["disabled"] = {"state": disabled_state, "items": items}
        disabled_center_checks: list[dict] = []
        for index in range(4):
            before = latest_state()
            tap_item(items, index, wait_s=0.25)
            time.sleep(0.2)
            after = latest_state()
            if after != before:
                failures.append(f"Disabled item tap {index} changed state: {before} -> {after}")
            disabled_center_checks.append({"index": index, "state": after})
        checks["disabled"]["rawAfterTaps"] = latest_state()
        # A drag while disabled must not be committed through any hidden lens target.
        swipe_items(items, 0, 3, 800)
        time.sleep(0.6)
        if latest_state() != disabled_state:
            failures.append(f"Drag while disabled changed state: {disabled_state} -> {latest_state()}")
        checks["disabled"]["dragState"] = latest_state()
        capture("disabled")

        # Re-enable via UI, then tap Reading list.
        nodes, parents = wait_ui(
            "reenabled-button",
            lambda n, p: any((x.get("text") or "") == "Enable navigation" for x in n),
            25.0,
        )
        tap_node(_NAV.find_text_node(nodes, "Enable navigation"), wait_s=0.5)
        reenabled_state = wait_state(lambda s: s["enabled"], "Floating re-enabled state", 15.0)
        nodes, parents, items = wait_floating_ui("after-reenable", reenabled_state)
        tap_item(items, 2, wait_s=0.5)
        after_reenable_tap = wait_state(
            lambda s: s["selected"] == 2
            and s["history"] == [0]
            and s["raw"] == [0, 2, 2, 0]
            and s["accepted"] == [0, 2, 2, 0],
            "Floating tap after re-enable",
            15.0,
        )
        checks["reenabled"] = {"state": after_reenable_tap, "items": items}

        # Dark theme.
        nodes, parents, _ = dump_ui()
        tap_node(_NAV.find_text_node(nodes, "Switch theme"), wait_s=0.5)
        dark_state = wait_state(lambda s: s["dark"], "Floating dark theme", 15.0)
        nodes, parents, items = wait_floating_ui("dark", dark_state)
        capture("dark")
        checks["dark"] = {"state": dark_state, "items": items}

        # Activity recreation: host state saved, exactly one callback after.
        nodes, parents, _ = dump_ui()
        tap_node(_NAV.find_text_node(nodes, "Recreate"), wait_s=0.5)
        recreated_state = wait_state(
            lambda s: s == dark_state, "Floating recreated host state", 25.0
        )
        recreated_log = logcat_probe()
        if "host created restored=true" not in recreated_log:
            failures.append("Floating recreation did not log host created restored=true")
        nodes, parents, items = wait_floating_ui("after-recreate", recreated_state)
        tap_item(items, 2, wait_s=0.5)
        after_recreate_tap = wait_state(
            lambda s: s["raw"] == [0, 2, 3, 0]
            and s["accepted"] == [0, 2, 3, 0]
            and s["reselect"] == 2
            and s["selected"] == 2,
            "Floating after-recreate tap once",
            15.0,
        )
        note("press KEYCODE_BACK")
        shell("input", "keyevent", "KEYCODE_BACK")
        after_recreate_back = wait_state(
            lambda s: s["selected"] == 0 and s["history"] == [] and s["back"] == 3,
            "Floating back after recreate",
            15.0,
        )
        checks["recreation"] = {
            "state": recreated_state,
            "afterTap": after_recreate_tap,
            "afterBack": after_recreate_back,
            "hostCreatedRestored": True,
        }

        # 150% font: fresh launch, semantics, targets, one tap.
        set_setting("system", "font_scale", "1.5")
        launch()
        font_state = wait_state(initial_predicate, "Floating large-font state", 30.0)
        wait_records(
            lambda r: "bar" in r["rects"] and r["insets"] and r["padding"],
            "Floating large-font geometry", 30.0,
        )
        nodes, parents, items = wait_floating_ui("font-large", font_state)
        checks["largeFont"] = {"state": font_state, "items": items}
        failures.extend(geometry_checks(density, record=checks["largeFont"]))
        capture("font-large")
        tap_item(items, 1, wait_s=0.5)
        font_tap = wait_state(
            lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0] and s["accepted"] == [0, 1, 0, 0],
            "Floating large-font destination tap", 15.0,
        )
        checks["largeFont"]["tapState"] = font_tap
        snapshot_log("probe-font.log")
        restore_settings()
        time.sleep(0.5)

        # Rotation 90: host state survives and capsule clears horizontal insets.
        before_rotation = latest_state()
        note("lock user rotation to 90 degrees")
        if use_wm_rotation:
            shell("wm", "user-rotation", "lock", "1", check=False)
        else:
            # Android 7 has no wm user-rotation.
            set_setting("system", "accelerometer_rotation", "0")
            set_setting("system", "user_rotation", "1")
        wait_records(
            lambda r: "window" in r["rects"] and r["rects"]["window"][-1][2] > r["rects"]["window"][-1][3],
            "Floating landscape window rect", 25.0,
        )
        nodes, parents, items = wait_floating_ui("landscape", before_rotation)
        rotated_state = latest_state()
        if rotated_state != before_rotation:
            failures.append(f"Floating host state changed across rotation: {before_rotation} -> {rotated_state}")
        checks["landscape"] = {"state": rotated_state, "items": items}
        failures.extend(geometry_checks(density, record=checks["landscape"]))
        rec = records()
        if rec["insets"]:
            ins = rec["insets"][-1]
            checks["landscape"]["horizontalInsets"] = {
                "navLeft": ins["navLeft"], "navRight": ins["navRight"],
                "safeLeft": ins["safeLeft"], "safeRight": ins["safeRight"],
            }
        capture("landscape")
        if not focus_ok():
            failures.append(f"Unexpected window focus in Floating landscape: {current_focus()!r}")
        snapshot_log("probe-landscape.log")
        if use_wm_rotation:
            shell("wm", "user-rotation", "lock", "0", check=False)
        else:
            set_setting("system", "user_rotation", "0")
        wait_records(
            lambda r: "window" in r["rects"] and r["rects"]["window"][-1][2] < r["rects"]["window"][-1][3],
            "Floating portrait window rect after rotation", 25.0,
        )
        time.sleep(0.5)

        # Gesture -> three-button overlay (emulator with original gesture mode).
        overlay_lines = shell("cmd", "overlay", "list", check=False).splitlines()
        three_button_overlay = "com.android.internal.systemui.navbar.threebutton"
        three_line = next((line for line in overlay_lines if three_button_overlay in line), None)
        gesture_bottom_before = None
        nav_records_before = records()["insets"]
        if nav_records_before:
            gesture_bottom_before = nav_records_before[-1]["navBottom"]
        if metadata["is_emulator"] and three_line is not None and metadata["navigation_mode_before"] == "2":
            note("enable three-button navigation overlay")
            shell("cmd", "overlay", "enable", three_button_overlay)
            three_button_toggled = True
            deadline = time.monotonic() + 15.0
            while time.monotonic() < deadline and get_setting("secure", "navigation_mode") != "0":
                time.sleep(0.3)
            launch()
            tb_state = wait_state(initial_predicate, "Floating three-button state", 30.0)
            tb_rec = wait_records(
                lambda r: "bar" in r["rects"]
                and r["insets"]
                and r["padding"]
                and r["rects"]["bar"]
                and r["insets"][-1]["navBottom"] > 0,
                "Floating three-button insets", 25.0,
            )
            tb_nodes, tb_parents, tb_items = wait_floating_ui("three-button", tb_state)
            checks["threeButton"] = {
                "state": tb_state,
                "items": tb_items,
                "navigationMode": get_setting("secure", "navigation_mode"),
                "navBottomBefore": gesture_bottom_before,
                "navBottomAfter": tb_rec["insets"][-1]["navBottom"],
            }
            if checks["threeButton"]["navigationMode"] != "0":
                failures.append("Floating three-button overlay did not reach navigation_mode=0")
            if checks["threeButton"]["navBottomAfter"] <= 0:
                failures.append("Floating three-button bottom inset was not positive")
            failures.extend(geometry_checks(density, record=checks["threeButton"]))
            capture("three-button")
            tap_item(tb_items, 1, wait_s=0.5)
            tb_tap = wait_state(
                lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0],
                "Floating three-button tap", 15.0,
            )
            checks["threeButton"]["tapState"] = tb_tap
            snapshot_log("probe-three-button.log")
            note("restore gesture navigation overlay")
            shell("cmd", "overlay", "disable", three_button_overlay)
            three_button_toggled = False
            deadline = time.monotonic() + 15.0
            while time.monotonic() < deadline and get_setting("secure", "navigation_mode") != metadata["navigation_mode_before"]:
                time.sleep(0.3)
            time.sleep(0.4)
        else:
            skipped.append(
                "three-button overlay switch: emulator with original gesture navigation_mode=2 only; "
                f"is_emulator={metadata['is_emulator']} navigation_mode={metadata['navigation_mode_before']}"
            )

        # Narrow display (emulator only).
        if metadata["is_emulator"]:
            note("wm size 720x1600")
            shell("wm", "size", "720x1600")
            size_changed = True
            wait_records(
                lambda r: "window" in r["rects"] and tuple(r["rects"]["window"][-1][2:]) == (720, 1600),
                "Floating narrow window rect", 20.0,
            )
            launch()
            narrow_state = wait_state(initial_predicate, "Floating narrow state", 30.0)
            narrow_rec = wait_records(
                lambda r: "bar" in r["rects"] and r["insets"] and r["padding"],
                "Floating narrow geometry", 30.0,
            )
            narrow_nodes, narrow_parents, narrow_items = wait_floating_ui("narrow", narrow_state)
            checks["narrow"] = {"state": narrow_state, "items": narrow_items}
            failures.extend(geometry_checks(density, record=checks["narrow"]))
            capture("narrow")
            tap_item(narrow_items, 1, wait_s=0.5)
            narrow_tap = wait_state(
                lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0],
                "Floating narrow destination tap", 15.0,
            )
            checks["narrow"]["tapState"] = narrow_tap
            shell("wm", "size", "reset")
            size_changed = False
            if previous_size_override:
                shell("wm", "size", previous_size_override)
                size_changed = True
            time.sleep(0.5)
        else:
            skipped.append("narrow wm-size override: emulator-only (physical display left unchanged)")

        # Host mismatch None: non-glass Floating capsule, same geometry/accessibility.
        launch(host="none")
        none_state = wait_state(
            lambda s: s["actual"] == "Unavailable"
            and s["selected"] == 0
            and s["raw"] == [0, 0, 0, 0]
            and s["history"] == [],
            "Floating host=None initial state", 30.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and r["insets"] and r["padding"],
            "Floating host=None geometry", 30.0,
        )
        none_nodes, none_parents, none_items = wait_floating_ui("host-none", none_state)
        checks["hostNone"] = {"state": none_state, "items": none_items}
        failures.extend(geometry_checks(density, record=checks["hostNone"]))
        capture("host-none")
        tap_item(none_items, 1, wait_s=0.5)
        none_tap = wait_state(
            lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0],
            "Floating host=None destination tap", 15.0,
        )
        checks["hostNone"]["tapState"] = none_tap
        # Disabled semantics in the non-glass fallback (Root selectable enabled flag).
        none_nodes, none_parents, _ = dump_ui()
        tap_node(_NAV.find_text_node(none_nodes, "Disable navigation"), wait_s=0.5)
        none_disabled = wait_state(lambda s: not s["enabled"], "Floating host=None disabled", 15.0)
        none_nodes, none_parents, none_disabled_items = wait_floating_ui("host-none-disabled", none_disabled)
        checks["hostNone"]["disabled"] = {"state": none_disabled, "items": none_disabled_items}
        for index in range(4):
            tap_item(none_disabled_items, index, wait_s=0.25)
            time.sleep(0.2)
        if latest_state() != none_disabled:
            failures.append("Floating host=None disabled tap changed state")

        # Host mismatch UIKitOverlay: same non-glass fallback.
        launch(host="uikit")
        uikit_state = wait_state(
            lambda s: s["actual"] == "Unavailable"
            and s["selected"] == 0
            and s["raw"] == [0, 0, 0, 0]
            and s["history"] == [],
            "Floating host=UIKitOverlay initial state", 30.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and r["insets"] and r["padding"],
            "Floating host=UIKitOverlay geometry", 30.0,
        )
        uikit_nodes, uikit_parents, uikit_items = wait_floating_ui("host-uikit", uikit_state)
        checks["hostUikit"] = {"state": uikit_state, "items": uikit_items}
        failures.extend(geometry_checks(density, record=checks["hostUikit"]))
        capture("host-uikit")
        tap_item(uikit_items, 1, wait_s=0.5)
        uikit_tap = wait_state(
            lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0],
            "Floating host=UIKitOverlay destination tap", 15.0,
        )
        checks["hostUikit"]["tapState"] = uikit_tap

        # Missing backdrop: upstream warning + frosted stand-in. The companion GlassOverlay
        # semantics adapter is gated off when it is composed in place (zero-size guard); the
        # upstream in-place selectable/label semantics remain. Layout must stay at the bottom.
        launch(backdrop=False)
        no_backdrop_state = wait_state(
            lambda s: s["platform"] == expected_material
            and s["host"] == "AndroidBackdrop"
            and s["actual"] == expected_material
            and s["selected"] == 0
            and s["raw"] == [0, 0, 0, 0],
            "Floating missing-backdrop state", 30.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and r["insets"] and r["padding"],
            "Floating missing-backdrop geometry", 30.0,
        )
        no_backdrop_nodes, no_backdrop_parents, no_backdrop_items = wait_floating_ui("no-backdrop", no_backdrop_state)
        checks["missingBackdrop"] = {"state": no_backdrop_state, "items": no_backdrop_items}
        failures.extend(geometry_checks(density, record=checks["missingBackdrop"]))
        warning_text = shell("logcat", "-d", "-v", "brief", check=False)
        warning_seen = "glassEffect has no LiquidGlassTheme" in warning_text
        checks["missingBackdrop"]["upstreamNoThemeWarningSeen"] = warning_seen
        checks["missingBackdrop"]["note"] = (
            "Matching host without GlassControlsBackdrop: upstream logs the no-theme warning and "
            "draws its stand-in; the GlassOverlay semantic adapter is intentionally gated off in this misuse."
        )
        if not warning_seen:
            failures.append("Floating missing-backdrop run did not log upstream no-LiquidGlassTheme warning")
        capture("no-backdrop")
        tap_item(no_backdrop_items, 1, wait_s=0.5)
        no_backdrop_tap = wait_state(
            lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0],
            "Floating missing-backdrop tap", 15.0,
        )
        checks["missingBackdrop"]["tapState"] = no_backdrop_tap
        snapshot_log("probe-missing-backdrop.log")
        checks["deviceConfig"] = {
            "is_emulator": metadata["is_emulator"],
            "sdk": api,
            "expectedMaterial": expected_material,
            "layout": "Floating",
        }
    except Exception as error:
        failures.append(f"{type(error).__name__}: {error}")
        try:
            (evidence / "failure-log.txt").write_text(logcat_probe(), encoding="utf-8")
        except Exception:
            pass
    finally:
        try:
            restore_settings()
        except Exception:
            pass
        try:
            if original_rotation_mode.strip() == "free":
                shell("wm", "user-rotation", "free", check=False)
            elif original_rotation_mode.strip().startswith("lock "):
                shell("wm", "user-rotation", "lock", original_rotation_mode.split()[1], check=False)
        except Exception:
            pass
        try:
            if three_button_toggled:
                shell(
                    "cmd", "overlay", "disable",
                    "com.android.internal.systemui.navbar.threebutton", check=False,
                )
        except Exception:
            pass
        try:
            if size_changed or previous_size_override:
                if previous_size_override:
                    shell("wm", "size", previous_size_override, check=False)
                else:
                    shell("wm", "size", "reset", check=False)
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
        "layout": "Floating",
        "api": metadata.get("sdk"),
        "deviceModel": metadata.get("model"),
        "isEmulator": metadata.get("is_emulator"),
        "expectedMaterial": metadata.get("expected_material"),
        "source": metadata.get("source"),
        "apkSha256": metadata.get("apk_sha256"),
        "installedApkSha256": metadata.get("installed_apk_sha256"),
        "checks": checks,
        "failures": failures,
        "skipped": skipped,
        "passed": not failures,
        "screenshots": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(evidence.glob("*.png"))
        },
        "xml": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(evidence.glob("*.xml"))
        },
    }
    (evidence / "run.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    verdict = "PASS" if result["passed"] else "FAIL"
    print(f"{verdict} API {metadata.get('sdk')} Floating ({metadata.get('expected_material')}): failures={failures}")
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
