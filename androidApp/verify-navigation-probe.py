"""Exercise the standalone Android glass navigation probe on one dedicated device."""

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

PACKAGE = "moe.rinn.adaptiveglass.sample.android"
ACTIVITY = f"{PACKAGE}/.MainActivity"
DESTINATIONS = (
    ("Home", "Home destination"),
    ("Discover", "Discover destination"),
    ("Reading list", "Reading list destination"),
    ("Profile", "Profile destination"),
)
NAV_STATE_MARKER = " navigation probe state "


def _load_helper(name: str, filename: str):
    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_TOOLBAR = _load_helper("_verify_navigation_toolbar", "verify-toolbar-fab-emulator.py")
_SHOWCASE = _load_helper("_verify_navigation_showcase", "verify-showcase-emulator.py")


def normalize_text(value: str | None) -> str:
    return " ".join((value or "").split())


def csv_ints(value: str) -> list[int]:
    if not value:
        return []
    return [int(part) for part in value.split(",") if part != ""]


def parse_probe_log(log_text: str) -> dict:
    """Parse the AGNavProbe log records emitted by AndroidNavigationProbe."""
    result: dict = {
        "states": [],
        "rects": {},
        "insets": [],
        "padding": [],
        "scroll": [],
        "host_created": [],
    }
    for line in log_text.splitlines():
        state = re.search(
            r" state platform=(\S+) host=(\S+) actual=(\S+) selected=(\d+) history=(\S+) "
            r"dark=(true|false) enabled=(true|false) phase=(\d+) "
            r"Counts: raw=([\d,]+) accepted=([\d,]+) reselect=(\d+) back=(\d+)",
            line,
        )
        if state:
            history_text = state.group(5)
            result["states"].append(
                {
                    "platform": state.group(1),
                    "host": state.group(2),
                    "actual": state.group(3),
                    "selected": int(state.group(4)),
                    "history": [] if history_text == "none" else csv_ints(history_text),
                    "dark": state.group(6) == "true",
                    "enabled": state.group(7) == "true",
                    "phase": int(state.group(8)),
                    "raw": csv_ints(state.group(9)),
                    "accepted": csv_ints(state.group(10)),
                    "reselect": int(state.group(11)),
                    "back": int(state.group(12)),
                }
            )
        rect = re.search(r" rect (\w+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)", line)
        if rect:
            result["rects"].setdefault(rect.group(1), []).append(
                tuple(int(rect.group(index)) for index in range(2, 6))
            )
        insets = re.search(
            r" insets statusTop=(-?\d+) navLeft=(-?\d+) navRight=(-?\d+) navBottom=(-?\d+) "
            r"safeLeft=(-?\d+) safeTop=(-?\d+) safeRight=(-?\d+) safeBottom=(-?\d+)",
            line,
        )
        if insets:
            result["insets"].append(
                {
                    "statusTop": int(insets.group(1)),
                    "navLeft": int(insets.group(2)),
                    "navRight": int(insets.group(3)),
                    "navBottom": int(insets.group(4)),
                    "safeLeft": int(insets.group(5)),
                    "safeTop": int(insets.group(6)),
                    "safeRight": int(insets.group(7)),
                    "safeBottom": int(insets.group(8)),
                }
            )
        padding = re.search(r" padding start=(-?\d+) top=(-?\d+) end=(-?\d+) bottom=(-?\d+)", line)
        if padding:
            result["padding"].append(
                {
                    "start": int(padding.group(1)),
                    "top": int(padding.group(2)),
                    "end": int(padding.group(3)),
                    "bottom": int(padding.group(4)),
                }
            )
        scroll = re.search(r" scroll (\d+)\b", line)
        if scroll:
            result["scroll"].append(int(scroll.group(1)))
        created = re.search(r" host created restored=(true|false)", line)
        if created:
            result["host_created"].append(created.group(1) == "true")
    return result


def counts_summary(state: dict) -> str:
    return (
        f"Counts: raw={','.join(map(str, state['raw']))} "
        f"accepted={','.join(map(str, state['accepted']))} "
        f"reselect={state['reselect']} back={state['back']}"
    )


def parse_ui(xml_bytes: bytes):
    root = ET.fromstring(xml_bytes)
    nodes = list(root.iter("node"))
    parents = {child: parent for parent in nodes for child in parent}
    return nodes, parents


def node_bounds(node: ET.Element) -> tuple[int, int, int, int]:
    values = re.findall(r"-?\d+", node.get("bounds") or "")
    if len(values) != 4:
        raise AssertionError(f"Bad bounds: {node.get('bounds')!r}")
    return tuple(int(value) for value in values)


def find_label_node(nodes, accessible_name: str) -> ET.Element:
    matches = [node for node in nodes if normalize_text(node.get("content-desc")) == accessible_name]
    if not matches:
        raise AssertionError(f"Missing destination accessibility node: {accessible_name!r}")
    return matches[0]


def find_text_node(nodes, label: str) -> ET.Element:
    matches = [node for node in nodes if normalize_text(node.get("text")) == normalize_text(label)]
    if not matches:
        raise AssertionError(f"Missing text node: {label!r}")
    return matches[0]


def find_item_root(nodes, parents, accessible_name: str, bar_width: int, min_target_px: float) -> ET.Element:
    """Climb from the label semantics node to the item's selectable/semantics root."""
    current = find_label_node(nodes, accessible_name)
    best = None
    while current is not None:
        left, top, right, bottom = node_bounds(current)
        width, height = right - left, bottom - top
        if min_target_px <= width < bar_width * 0.8 and height >= min_target_px:
            best = current
        current = parents.get(current)
    if best is None:
        raise AssertionError(f"Could not find navigation item root for {accessible_name!r}")
    return best


def parse_current_focus(dumpsys_window: str) -> str:
    match = re.search(r"mCurrentFocus=Window\{[^}]*\s([^\s}]+)\}", dumpsys_window)
    return match.group(1) if match else ""


def git_provenance(repo_root: Path) -> dict:
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", "-C", str(repo_root), *args],
            text=True,
            capture_output=True,
            timeout=20,
        )

    try:
        commit = git("rev-parse", "HEAD").stdout.strip()
        tracked = git("status", "--porcelain", "--untracked-files=no").stdout.strip()
        return {"commit": commit, "trackedDirty": bool(tracked)}
    except Exception as error:  # pragma: no cover - only for an unexpected local tool error
        return {"commit": None, "trackedDirty": None, "error": str(error)}


def verify(adb: str, serial: str, apk: Path, evidence: Path) -> dict:
    def run(*args: str, timeout: int = 60, check: bool = True):
        return subprocess.run(
            [adb, "-s", serial, *args],
            check=check,
            capture_output=True,
            timeout=timeout,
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
        return parse_probe_log(logcat_probe())

    def states() -> list[dict]:
        return records()["states"]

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
        remote = "/sdcard/rin52-nav-probe.xml"
        deadline = time.monotonic() + timeout_s
        last_error = ""
        while time.monotonic() < deadline:
            shell("rm", "-f", remote, check=False)
            dumped = shell("uiautomator", "dump", remote, "2>&1")
            if "dumped" in dumped.lower() or "UI hierchary" in dumped:
                xml = exec_out("cat", remote)
                try:
                    nodes, parents = parse_ui(xml)
                except ET.ParseError as error:
                    last_error = str(error)
                    time.sleep(0.4)
                    continue
                # After scrolling the counts text can be off-screen; the persistent bottom
                # destinations and package identity are the stable dump-validity anchors.
                has_destination = any(node.get("content-desc") == DESTINATIONS[0][1] for node in nodes)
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
                nodes, parents, xml = dump_ui(timeout_s=min(20.0, max(5.0, deadline - time.monotonic())))
                if predicate(nodes, parents):
                    save_ui(label, nodes, parents, xml)
                    return nodes, parents
            except Exception as error:  # retry transient uiautomator dumps
                last_error = str(error)
            time.sleep(0.4)
        raise AssertionError(f"UI predicate timed out for {label}: {last_error}")

    def tap_point(x: int, y: int, wait_s: float = 0.4) -> None:
        note(f"tap {x},{y}")
        shell("input", "tap", str(x), str(y))
        time.sleep(wait_s)

    def tap_node(node: ET.Element, wait_s: float = 0.4) -> None:
        left, top, right, bottom = node_bounds(node)
        tap_point((left + right) // 2, (top + bottom) // 2, wait_s)

    def capture(label: str):
        time.sleep(0.55)
        data = exec_out("screencap", "-p", timeout=30)
        (evidence / f"{label}.png").write_bytes(data)
        return data, _TOOLBAR.decode_png_bytes(data)

    def extent(node: ET.Element) -> tuple[int, int, int, int]:
        return node_bounds(node)

    def note(action: str) -> None:
        with (evidence / "inputs.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%H:%M:%S')} {action}\n")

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
        # The last match is the effective size when an override exists.
        return int(match[-1][0]), int(match[-1][1])

    def launch(host: str | None = None, backdrop: bool = True) -> None:
        shell("am", "force-stop", PACKAGE)
        shell("logcat", "-c")
        args = [
            "am", "start", "-W", "-n", ACTIVITY,
            "--ez", "navigation-probe", "true",
        ]
        if host is not None:
            args += ["--es", "navigation-host", host]
        if not backdrop:
            args += ["--ez", "navigation-no-backdrop", "true"]
        shell(*args, timeout=45)

    def current_focus() -> str:
        return parse_current_focus(shell("dumpsys", "window"))

    def item_checks(nodes, parents, state: dict, density: float, bar_width: int):
        min_target = 48.0 * density
        issues: list[str] = []
        items = []
        previous_right = None
        for index, (label, accessible_name) in enumerate(DESTINATIONS):
            label_node = find_label_node(nodes, accessible_name)
            root = find_item_root(nodes, parents, accessible_name, bar_width, min_target)
            bounds = node_bounds(root)
            attrs = {
                "text": label_node.get("text"),
                "contentDescription": label_node.get("content-desc"),
                "selected": root.get("selected") == "true",
                "enabled": root.get("enabled") == "true",
                "clickable": root.get("clickable") == "true",
                "focusable": root.get("focusable") == "true",
                "bounds": bounds,
                "widthPx": bounds[2] - bounds[0],
                "heightPx": bounds[3] - bounds[1],
            }
            items.append(attrs)
            if normalize_text(label_node.get("text")) != label:
                issues.append(f"{accessible_name}: visible label node text is {label_node.get('text')!r}")
            if attrs["selected"] != (state["selected"] == index):
                issues.append(
                    f"{accessible_name}: selected={attrs['selected']} but host selected={state['selected']}"
                )
            if attrs["enabled"] != state["enabled"]:
                issues.append(
                    f"{accessible_name}: enabled={attrs['enabled']} but host enabled={state['enabled']}"
                )
            if attrs["widthPx"] < min_target - 1 or attrs["heightPx"] < min_target - 1:
                issues.append(f"{accessible_name}: touch target below 48dp: {bounds}")
            if previous_right is not None and bounds[0] < previous_right - 1:
                issues.append(f"{accessible_name}: overlaps previous item: {bounds}")
            previous_right = bounds[2]
        return items, issues

    def geometry_checks(density: float, *, record: dict) -> list[str]:
        rec = records()
        bar = rec["rects"]["bar"][-1]
        window = rec["rects"]["window"][-1]
        insets = rec["insets"][-1]
        padding = rec["padding"][-1]
        issues: list[str] = []
        min_target = 48.0 * density
        bar_width = bar[2] - bar[0]
        bar_height = bar[3] - bar[1]
        content_bottom = bar[3] - insets["navBottom"]
        if window[0] != 0 or window[1] != 0:
            issues.append(f"window origin is not 0,0: {window}")
        if bar[3] != window[3]:
            issues.append(f"glass bar does not reach the window bottom: bar={bar} window={window}")
        if bar[0] > 1 or bar[2] != window[2]:
            issues.append(f"glass bar does not span the window width: bar={bar} window={window}")
        if bar_height - insets["navBottom"] < 80.0 * density - 2:
            issues.append(
                f"bar content height below 80dp: {bar_height}px with bottom inset {insets['navBottom']}px"
            )
        if abs(padding["bottom"] - bar_height) > 2:
            issues.append(f"Scaffold bottom padding {padding['bottom']} != bar height {bar_height}")
        if abs(padding["top"] - insets["statusTop"]) > 2:
            issues.append(f"Scaffold top padding {padding['top']} != status top inset {insets['statusTop']}")
        if padding["start"] < insets["safeLeft"] - 1 or padding["end"] < insets["safeRight"] - 1:
            issues.append(f"Scaffold horizontal padding smaller than safe insets: {padding} {insets}")
        horizontal_left = max(insets["safeLeft"], insets["navLeft"])
        horizontal_right = max(insets["safeRight"], insets["navRight"])
        for item in record.get("items") or []:
            left, top, right, bottom = item["bounds"]
            name = item.get("contentDescription", "item")
            if left < bar[0] + horizontal_left - 1 or right > bar[2] - horizontal_right + 1:
                issues.append(
                    f"{name}: does not clear left/right insets: bounds={item['bounds']} "
                    f"insetsLeft={horizontal_left} insetsRight={horizontal_right}"
                )
            if bottom > content_bottom + 1:
                issues.append(
                    f"{name}: item extends into the bottom system inset region: "
                    f"bottom={bottom} barContentBottom={content_bottom}"
                )
            if top < bar[1] - 1 or bottom > bar[3] + 1:
                issues.append(f"{name}: item is outside the bar bounds {bar}: {item['bounds']}")
        record["geometry"] = {
            "windowPx": window,
            "barPx": bar,
            "insetsPx": insets,
            "paddingPx": padding,
            "density": density,
            "minTargetPx": min_target,
        }
        return issues

    def current_focus_ok(label: str) -> bool:
        focus = current_focus()
        return focus.startswith(f"{PACKAGE}/")

    def item_root_by_name(nodes, parents, name: str, density: float, bar_width: int) -> ET.Element:
        return find_item_root(nodes, parents, name, bar_width, 48.0 * density)

    def state_for_ui(state: dict) -> dict:
        return state

    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / "inputs.log").write_text("", encoding="utf-8")
    checks: dict = {}
    failures: list[str] = []
    skipped: list[str] = []
    original_settings: dict[tuple[str, str], str] = {}
    original_rotation_mode = ""
    previous_size_override: str | None = None
    size_changed = False
    three_button_toggled = False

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

    metadata: dict = {"serial": "<redacted>", "apk": apk.name}
    try:
        shell("input", "keyevent", "KEYCODE_WAKEUP")
        shell("wm", "dismiss-keyguard")
        metadata.update(
            {
                "apk_sha256": _SHOWCASE.sha256_file(apk),
                "source": git_provenance(Path(__file__).resolve().parent.parent),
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
                "animator_duration_scale": get_setting("global", "animator_duration_scale"),
                "window_animation_scale": get_setting("global", "window_animation_scale"),
                "transition_animation_scale": get_setting("global", "transition_animation_scale"),
            }
        )
        metadata["is_emulator"] = (
            metadata["emulator_flag"] == "1" or serial.startswith("emulator-")
        )
        api = metadata["sdk"]
        expected_material = "AndroidAgsl" if api >= 33 else "AndroidVisualFallback"
        metadata["expected_material"] = expected_material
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

        # ---------------------------------------------------------------- main flow
        launch()
        initial_state = wait_state(
            lambda s: s["platform"] == expected_material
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
            and s["back"] == 0,
            "initial main probe state",
            30.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and "window" in r["rects"] and r["insets"] and r["padding"],
            "initial geometry logs",
            30.0,
        )
        paint_started = time.monotonic()
        painted_data = None
        painted_dark = 0
        while time.monotonic() - paint_started < 90.0:
            rec = records()
            if "bar" in rec["rects"] and rec["insets"]:
                bar = rec["rects"]["bar"][-1]
                insets = rec["insets"][-1]
                region = (bar[0], bar[1], bar[2], bar[3] - insets["navBottom"])
                data = exec_out("screencap", "-p", timeout=30)
                image = _TOOLBAR.decode_png_bytes(data)
                painted_dark = _TOOLBAR.dark_pixel_count(image, region)
                if painted_dark > 200:
                    painted_data = data
                    break
            time.sleep(0.5)
        if painted_data is None:
            raise AssertionError("Glass navigation bar foreground never painted on cold launch")
        (evidence / "initial.png").write_bytes(painted_data)
        checks["firstPaintPoll"] = {
            "passed": True,
            "msAfterGeometryWait": round((time.monotonic() - paint_started) * 1000.0, 1),
            "darkTextPixelsInBar": painted_dark,
            "note": "host screencap polling only; not a VSYNC, GPU or performance measurement",
        }

        nodes, parents, xml = dump_ui()
        save_ui("initial", nodes, parents, xml)
        rec = records()
        bar = rec["rects"]["bar"][-1]
        items, item_issues = item_checks(nodes, parents, initial_state, density, bar[2] - bar[0])
        for issue in item_issues:
            failures.append(issue)
        checks["initial"] = {"items": items, "state": initial_state}
        geometry_issues = geometry_checks(density, record=checks["initial"])
        failures.extend(geometry_issues)
        if not any("Selected: Home" in (node.get("text") or "") for node in nodes):
            failures.append("Initial UI does not show Selected: Home")
        if not any(counts_summary(initial_state) == (node.get("text") or "") for node in nodes):
            failures.append("Initial UI counts text does not match host state")
        if not any("History: none" == (node.get("text") or "") for node in nodes):
            failures.append("Initial UI does not show History: none")
        if not any("Host-owned navigation state" in (node.get("text") or "") for node in nodes):
            failures.append("Probe header text missing")
        if not current_focus_ok("initial"):
            failures.append(f"Unexpected current window focus initially: {current_focus()!r}")
        checks["initial"]["focus"] = current_focus()

        # Shift the backdrop: AGSL should sample it, the API 24-32 fallback must not.
        initial_image = _TOOLBAR.decode_png_bytes(painted_data)
        shift_nodes, shift_parents, shift_xml = dump_ui()
        tap_node(find_text_node(shift_nodes, "Shift backdrop"), wait_s=0.7)
        shifted_state = wait_state(lambda s: s["phase"] == 1, "backdrop phase 1", 15.0)
        time.sleep(0.7)
        shifted_data, shifted_image = capture("shift-backdrop")
        bar = records()["rects"]["bar"][-1]
        sampling_mae = _TOOLBAR.mean_abs_diff(initial_image, shifted_image, bar)
        checks["backdropSampling"] = {
            "meanAbsDiffBar": sampling_mae,
            "expected": "sampled (AGSL)" if api >= 33 else "not sampled (visual fallback)",
            "note": (
                "Upstream GlassFallback draws an opaque-looking base at "
                "GlassStyle.fallbackSurface = 0xF2141416 (~94.9% alpha), so a small "
                "non-sampling bleed is expected on API 24-32; it is not backdrop sampling."
                if api < 33
                else "AGSL refracts the recorded Compose backdrop."
            ),
        }
        if api >= 33 and sampling_mae <= 0.05:
            failures.append(f"AGSL bar did not change after backdrop shift: MAE {sampling_mae}")
        if api < 33 and sampling_mae > 2.0:
            failures.append(f"Non-sampling fallback changed after backdrop shift: MAE {sampling_mae}")

        # Switch, history and back are entirely host-state operations.
        nodes, parents, xml = dump_ui()
        bar = records()["rects"]["bar"][-1]
        tap_node(find_item_root(nodes, parents, DESTINATIONS[1][1], bar[2] - bar[0], 48.0 * density))
        after_discover = wait_state(
            lambda s: s["selected"] == 1
            and s["history"] == [0]
            and s["raw"] == [0, 1, 0, 0]
            and s["accepted"] == [0, 1, 0, 0],
            "first destination switch",
            15.0,
        )
        nodes, parents = wait_ui(
            "after-discover",
            lambda n, p: any("Selected: Discover" == (x.get("text") or "") for x in n),
            30.0,
        )
        bar = records()["rects"]["bar"][-1]
        discover_issues = item_checks(nodes, parents, after_discover, density, bar[2] - bar[0])[1]
        failures.extend(discover_issues)
        tap_node(find_item_root(nodes, parents, DESTINATIONS[3][1], bar[2] - bar[0], 48.0 * density))
        after_profile = wait_state(
            lambda s: s["selected"] == 3
            and s["history"] == [0, 1]
            and s["raw"] == [0, 1, 0, 1]
            and s["accepted"] == [0, 1, 0, 1],
            "second destination switch",
            15.0,
        )
        note("press KEYCODE_BACK")
        shell("input", "keyevent", "KEYCODE_BACK")
        after_back_one = wait_state(
            lambda s: s["selected"] == 1 and s["history"] == [0] and s["back"] == 1,
            "first host back",
            15.0,
        )
        note("press KEYCODE_BACK")
        shell("input", "keyevent", "KEYCODE_BACK")
        after_back_two = wait_state(
            lambda s: s["selected"] == 0 and s["history"] == [] and s["back"] == 2,
            "second host back",
            15.0,
        )
        nodes, parents = wait_ui(
            "after-back",
            lambda n, p: any("Selected: Home" == (x.get("text") or "") for x in n),
            30.0,
        )
        if after_back_two["raw"] != [0, 1, 0, 1]:
            failures.append(f"Back changed raw callback counts: {after_back_two['raw']}")
        if not current_focus_ok("after-back"):
            failures.append(f"Unexpected window focus after back: {current_focus()!r}")
        checks["navigation"] = {
            "afterDiscover": after_discover,
            "afterProfile": after_profile,
            "afterFirstBack": after_back_one,
            "afterSecondBack": after_back_two,
        }

        # Scroll content behind the bar, then tap the already-selected destination.
        display_w, display_h = display_size()
        note(
            f"swipe content {display_w // 2},{int(display_h * 0.68)} -> "
            f"{display_w // 2},{int(display_h * 0.30)} 320ms"
        )
        shell(
            "input", "swipe", str(display_w // 2), str(int(display_h * 0.68)),
            str(display_w // 2), str(int(display_h * 0.30)), "320",
        )
        time.sleep(0.5)
        rec_after_swipe = wait_records(
            lambda r: r["scroll"] and r["scroll"][-1] > 0, "scroll offset after swipe", 10.0
        )
        scroll_after_swipe = rec_after_swipe["scroll"][-1]
        if not current_focus_ok("after-swipe"):
            failures.append(f"Unexpected window focus after swipe: {current_focus()!r}")
        nodes, parents, xml = dump_ui()
        bar = rec_after_swipe["rects"]["bar"][-1]
        tap_node(find_item_root(nodes, parents, DESTINATIONS[0][1], bar[2] - bar[0], 48.0 * density), wait_s=0.8)
        reselected = wait_state(
            lambda s: s["selected"] == 0
            and s["history"] == []
            and s["raw"] == [1, 1, 0, 1]
            and s["accepted"] == [1, 1, 0, 1]
            and s["reselect"] == 1,
            "selections after reselect",
            15.0,
        )
        wait_records(lambda r: r["scroll"] and r["scroll"][-1] == 0, "host scroll-to-top on reselect", 10.0)
        nodes, parents = wait_ui(
            "after-reselect",
            lambda n, p: any(counts_summary(reselected) == (x.get("text") or "") for x in n),
            30.0,
        )
        checks["scrollAndReselect"] = {
            "scrollAfterSwipe": scroll_after_swipe,
            "scrollAfterReselect": 0,
            "state": reselected,
        }
        capture("after-reselect")

        # Disabled: all four items expose disabled semantics and do not call raw callbacks.
        nodes, parents, xml = dump_ui()
        before_disable = states()[-1]
        tap_node(find_text_node(nodes, "Disable navigation"), wait_s=0.6)
        disabled_state = wait_state(lambda s: not s["enabled"], "disabled host state", 15.0)
        nodes, parents = wait_ui(
            "disabled",
            lambda n, p: any("Enable navigation" == (x.get("text") or "") for x in n),
            30.0,
        )
        bar = records()["rects"]["bar"][-1]
        disabled_items, disabled_issues = item_checks(
            nodes, parents, disabled_state, density, bar[2] - bar[0]
        )
        failures.extend(disabled_issues)
        for index, (_, accessible_name) in enumerate(DESTINATIONS):
            root = find_item_root(nodes, parents, accessible_name, bar[2] - bar[0], 48.0 * density)
            tap_node(root, wait_s=0.3)
        time.sleep(0.6)
        after_disabled_taps = states()[-1]
        if after_disabled_taps["raw"] != before_disable["raw"]:
            failures.append(
                f"Disabled destination taps dispatched raw callbacks: {before_disable['raw']} -> "
                f"{after_disabled_taps['raw']}"
            )
        if after_disabled_taps["accepted"] != before_disable["accepted"]:
            failures.append(
                f"Disabled destination taps changed accepted counts: {after_disabled_taps['accepted']}"
            )
        if after_disabled_taps["selected"] != before_disable["selected"] or after_disabled_taps["reselect"] != before_disable["reselect"]:
            failures.append("Disabled destination taps changed host selection/reselect state")
        checks["disabledRawCallbacks"] = {
            "before": before_disable,
            "afterDisabledTaps": after_disabled_taps,
            "items": disabled_items,
            "rawCounterSource": "AndroidNavigationProbeState.onItemClicked increments raw before the enabled gate",
        }
        capture("disabled")
        nodes, parents, xml = dump_ui()
        tap_node(find_text_node(nodes, "Enable navigation"), wait_s=0.5)
        enabled_again = wait_state(lambda s: s["enabled"], "re-enabled state", 15.0)
        nodes, parents, xml = dump_ui()
        bar = records()["rects"]["bar"][-1]
        tap_node(find_item_root(nodes, parents, DESTINATIONS[2][1], bar[2] - bar[0], 48.0 * density))
        after_reenabled = wait_state(
            lambda s: s["selected"] == 2
            and s["history"] == [0]
            and s["raw"] == [1, 1, 1, 1]
            and s["accepted"] == [1, 1, 1, 1],
            "post-disabled destination selection",
            15.0,
        )
        if after_reenabled["enabled"] is not True:
            failures.append("Enabled state did not recover after re-enable")
        checks["disabledRawCallbacks"]["afterReenable"] = after_reenabled

        # Dark theme, then activity recreation with state saved by the host.
        nodes, parents, xml = dump_ui()
        tap_node(find_text_node(nodes, "Switch theme"), wait_s=0.7)
        dark_state = wait_state(lambda s: s["dark"], "dark theme", 15.0)
        time.sleep(0.5)
        capture("dark")
        before_recreate = states()[-1]
        nodes, parents, xml = dump_ui()
        state_log_count_before = len(states())
        created_before = len(records()["host_created"])
        tap_node(find_text_node(nodes, "Recreate"), wait_s=0.2)
        note("wait for Activity.recreate host lifecycle")
        deadline = time.monotonic() + 30.0
        recreated_state = None
        while time.monotonic() < deadline:
            rec = records()
            if rec["host_created"] and any(rec["host_created"][created_before:]) and len(rec["states"]) > state_log_count_before:
                recreated_state = rec["states"][-1]
                if recreated_state == before_recreate:
                    break
                # Allow a fresh recomposition to settle on the saved state.
                time.sleep(0.3)
            time.sleep(0.25)
        if recreated_state is None:
            failures.append("Activity recreate did not produce a new host-created record and state")
        else:
            checks["recreation"] = {
                "before": before_recreate,
                "after": recreated_state,
                "hostCreatedRestoredRecorded": any(records()["host_created"][created_before:]),
            }
            if recreated_state != before_recreate:
                failures.append(f"rememberSaveable state changed across recreate: {before_recreate} -> {recreated_state}")
        sleep_nodes, sleep_parents = wait_ui(
            "after-recreate",
            lambda n, p: any(counts_summary(before_recreate) == (x.get("text") or "") for x in n),
            45.0,
        )
        bar = records()["rects"]["bar"][-1]
        tap_node(
            find_item_root(sleep_nodes, sleep_parents, DESTINATIONS[2][1], bar[2] - bar[0], 48.0 * density),
            wait_s=0.6,
        )
        after_recreated_tap = wait_state(
            lambda s: s["raw"] == [1, 1, 2, 1]
            and s["accepted"] == [1, 1, 2, 1]
            and s["reselect"] == before_recreate["reselect"] + 1
            and s["selected"] == 2,
            "single callback after recreate",
            15.0,
        )
        if after_recreated_tap["back"] != before_recreate["back"]:
            failures.append("Recreate tap changed back count")
        if not current_focus_ok("after-recreate-tap"):
            failures.append(f"Unexpected window focus after recreate: {current_focus()!r}")
        note("press KEYCODE_BACK after recreated reselect")
        shell("input", "keyevent", "KEYCODE_BACK")
        after_recreated_back = wait_state(
            lambda s: s["selected"] == 0 and s["history"] == [] and s["back"] == before_recreate["back"] + 1,
            "host back after recreate",
            15.0,
        )
        checks["recreation"]["afterRecreatedTap"] = after_recreated_tap
        checks["recreation"]["afterRecreatedBack"] = after_recreated_back
        (evidence / "probe-main.log").write_text(logcat_probe(), encoding="utf-8")

        # ------------------------------------------------------------- font scale 1.5
        set_setting("system", "font_scale", "1.5")
        time.sleep(0.5)
        launch()
        wait_state(
            lambda s: s["platform"] == expected_material
            and s["actual"] == expected_material
            and s["selected"] == 0
            and s["enabled"]
            and s["raw"] == [0, 0, 0, 0],
            "large-font main state",
            30.0,
        )
        wait_records(
            lambda r: "bar" in r["rects"] and "window" in r["rects"] and r["insets"] and r["padding"],
            "large-font geometry logs",
            30.0,
        )
        font_started = time.monotonic()
        font_paint = None
        while time.monotonic() - font_started < 90.0:
            rec = records()
            if "bar" in rec["rects"] and rec["insets"]:
                bar = rec["rects"]["bar"][-1]
                insets = rec["insets"][-1]
                region = (bar[0], bar[1], bar[2], bar[3] - insets["navBottom"])
                data = exec_out("screencap", "-p", timeout=30)
                image = _TOOLBAR.decode_png_bytes(data)
                if _TOOLBAR.dark_pixel_count(image, region) > 200:
                    font_paint = data
                    break
            time.sleep(0.5)
        if font_paint is None:
            raise AssertionError("Large-font glass bar foreground never painted")
        (evidence / "font-large.png").write_bytes(font_paint)
        font_nodes, font_parents = wait_ui(
            "font-large",
            lambda n, p: any("Selected: Home" == (x.get("text") or "") for x in n),
            45.0,
        )
        font_state = states()[-1]
        bar = records()["rects"]["bar"][-1]
        font_items, font_issues = item_checks(
            font_nodes, font_parents, font_state, density, bar[2] - bar[0]
        )
        failures.extend(font_issues)
        checks["largeFont"] = {"items": font_items, "state": font_state}
        failures.extend(geometry_checks(density, record=checks["largeFont"]))
        tap_node(
            find_item_root(font_nodes, font_parents, DESTINATIONS[1][1], bar[2] - bar[0], 48.0 * density)
        )
        font_tap = wait_state(
            lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0] and s["accepted"] == [0, 1, 0, 0],
            "large-font destination tap",
            15.0,
        )
        checks["largeFont"]["tapState"] = font_tap
        (evidence / "probe-font.log").write_text(logcat_probe(), encoding="utf-8")
        restore_settings()
        time.sleep(0.7)

        # --------------------------------------------------------------- rotation 90
        before_rotation = states()[-1]
        note("lock user rotation to 90 degrees")
        if use_wm_rotation:
            shell("wm", "user-rotation", "lock", "1", check=False)
        else:
            # Android 7 (API 24) has no `wm user-rotation`; its settings-backed rotation is
            # asynchronous, so wait for the probe's rotated window rect below.
            set_setting("system", "accelerometer_rotation", "0")
            set_setting("system", "user_rotation", "1")
        rotated = wait_records(
            lambda r: "window" in r["rects"] and r["rects"]["window"][-1][2] > r["rects"]["window"][-1][3],
            "landscape window rect",
            25.0,
        )
        wait_ui(
            "landscape",
            lambda n, p: any("Selected: Discover" == (x.get("text") or "") for x in n),
            45.0,
        )
        rotated_state = states()[-1]
        if rotated_state != before_rotation:
            failures.append(f"Host state changed across rotation: {before_rotation} -> {rotated_state}")
        l_nodes, l_parents = dump_ui()[:2]
        bar = records()["rects"]["bar"][-1]
        landscape_items, landscape_issues = item_checks(
            l_nodes, l_parents, rotated_state, density, bar[2] - bar[0]
        )
        failures.extend(landscape_issues)
        landscape_record = {"items": landscape_items, "state": rotated_state}
        failures.extend(geometry_checks(density, record=landscape_record))
        checks["landscape"] = landscape_record
        capture("landscape")
        rec = records()
        if rec["insets"]:
            ins = rec["insets"][-1]
            checks["landscape"]["horizontalInsets"] = {
                "navLeft": ins["navLeft"],
                "navRight": ins["navRight"],
                "safeLeft": ins["safeLeft"],
                "safeRight": ins["safeRight"],
            }
            # With nonzero horizontal insets the item content must clear them.
            if ins["safeLeft"] > 0 or ins["safeRight"] > 0:
                for item in landscape_items:
                    left, _, right, _ = item["bounds"]
                    if left < ins["safeLeft"] - 1 or right > (rec["rects"]["window"][-1][2] - ins["safeRight"]) + 1:
                        failures.append(f"Landscape item does not clear horizontal safe insets: {item['bounds']} {ins}")
                        break
        if not current_focus_ok("landscape"):
            failures.append(f"Unexpected window focus in landscape: {current_focus()!r}")
        (evidence / "probe-landscape.log").write_text(logcat_probe(), encoding="utf-8")
        # Leave the device locked upright for the remaining phases. Restoring the original
        # free/lock mode happens in finally: on a physical device "free" depends on the sensor
        # state and may not return to portrait promptly while the phone lies still.
        if use_wm_rotation:
            shell("wm", "user-rotation", "lock", "0", check=False)
        else:
            set_setting("system", "user_rotation", "0")
        wait_records(
            lambda r: "window" in r["rects"] and r["rects"]["window"][-1][2] < r["rects"]["window"][-1][3],
            "portrait window rect after rotation restore",
            25.0,
        )
        time.sleep(0.6)

        # ------------------------------------------------- gesture -> three-button nav
        overlay_lines = shell("cmd", "overlay", "list", check=False).splitlines()
        three_button_overlay = "com.android.internal.systemui.navbar.threebutton"
        three_line = next((line for line in overlay_lines if three_button_overlay in line), None)
        if metadata["is_emulator"] and three_line is not None and metadata["navigation_mode_before"] == "2":
            note("enable three-button navigation overlay")
            shell("cmd", "overlay", "enable", three_button_overlay)
            three_button_toggled = True
            deadline = time.monotonic() + 15.0
            while time.monotonic() < deadline and get_setting("secure", "navigation_mode") != "0":
                time.sleep(0.3)
            launch()
            wait_state(
                lambda s: s["actual"] == expected_material and s["selected"] == 0 and s["raw"] == [0, 0, 0, 0],
                "three-button probe state",
                30.0,
            )
            tb_rec = wait_records(
                lambda r: "bar" in r["rects"] and "window" in r["rects"] and r["insets"] and r["padding"]
                and r["insets"][-1]["navBottom"] > 0,
                "three-button nav bottom inset",
                30.0,
            )
            tb_nodes, tb_parents = wait_ui(
                "three-button",
                lambda n, p: any("Selected: Home" == (x.get("text") or "") for x in n),
                45.0,
            )
            tb_state = states()[-1]
            bar = tb_rec["rects"]["bar"][-1]
            tb_items, tb_issues = item_checks(
                tb_nodes, tb_parents, tb_state, density, bar[2] - bar[0]
            )
            failures.extend(tb_issues)
            tb_record = {
                "items": tb_items,
                "state": tb_state,
                "navigationMode": get_setting("secure", "navigation_mode"),
            }
            failures.extend(geometry_checks(density, record=tb_record))
            capture("three-button")
            tap_node(
                find_item_root(tb_nodes, tb_parents, DESTINATIONS[1][1], bar[2] - bar[0], 48.0 * density)
            )
            tb_record["tapState"] = wait_state(
                lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0] and s["accepted"] == [0, 1, 0, 0],
                "three-button destination tap",
                15.0,
            )
            checks["threeButtonNavigation"] = tb_record
            (evidence / "probe-three-button.log").write_text(logcat_probe(), encoding="utf-8")
            note("restore gesture navigation overlay")
            shell("cmd", "overlay", "disable", three_button_overlay)
            three_button_toggled = False
            deadline = time.monotonic() + 15.0
            while time.monotonic() < deadline and get_setting("secure", "navigation_mode") != metadata["navigation_mode_before"]:
                time.sleep(0.3)
            time.sleep(0.5)
        else:
            skipped.append(
                "three-button overlay switch: emulator with original gesture navigation_mode=2 only; "
                f"this target is is_emulator={metadata['is_emulator']} navigation_mode={metadata['navigation_mode_before']}"
            )

        # ------------------------------------------------------------ host mismatch
        launch(host="none")
        mismatch_state = wait_state(
            lambda s: s["host"] == "None" and s["actual"] == "Unavailable" and s["selected"] == 0,
            "host=None fallback state",
            30.0,
        )
        time.sleep(0.5)
        mismatch_nodes, mismatch_parents = wait_ui(
            "host-mismatch",
            lambda n, p: any("host=None" in (x.get("text") or "") for x in n),
            30.0,
        )
        capture("host-mismatch")
        bar = records()["rects"]["bar"][-1]
        mismatch_items, mismatch_issues = item_checks(
            mismatch_nodes, mismatch_parents, mismatch_state, density, bar[2] - bar[0]
        )
        failures.extend(mismatch_issues)
        mismatch_record = {"items": mismatch_items, "state": mismatch_state}
        failures.extend(geometry_checks(density, record=mismatch_record))
        tap_node(
            find_item_root(mismatch_nodes, mismatch_parents, DESTINATIONS[1][1], bar[2] - bar[0], 48.0 * density)
        )
        mismatch_tap = wait_state(
            lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0] and s["accepted"] == [0, 1, 0, 0],
            "host-mismatch fallback tap",
            15.0,
        )
        mismatch_record["tapState"] = mismatch_tap
        (evidence / "probe-host-mismatch.log").write_text(logcat_probe(), encoding="utf-8")
        mismatch_image = _TOOLBAR.decode_png_bytes((evidence / "host-mismatch.png").read_bytes())
        mismatch_record["meanAbsDiffVsGlassInitial"] = _TOOLBAR.mean_abs_diff(
            initial_image, mismatch_image, records()["rects"]["bar"][-1]
        )
        checks["hostMismatch"] = mismatch_record

        launch(host="uikit")
        uikit_state = wait_state(
            lambda s: s["host"] == "UIKitOverlay" and s["actual"] == "Unavailable",
            "host=UIKitOverlay fallback state",
            30.0,
        )
        checks["hostMismatchUikit"] = {"state": uikit_state}

        # --------------------------------------- matching host but no enclosing backdrop
        launch(backdrop=False)
        no_backdrop_state = wait_state(
            lambda s: s["host"] == "AndroidBackdrop"
            and s["actual"] == expected_material
            and s["selected"] == 0,
            "no-backdrop probe state",
            30.0,
        )
        no_backdrop_nodes, no_backdrop_parents = wait_ui(
            "no-backdrop",
            lambda n, p: any("Selected: Home" == (x.get("text") or "") for x in n),
            45.0,
        )
        capture("no-backdrop")
        full_log = shell("logcat", "-d", "-v", "brief")
        warning_seen = "has no LiquidGlassTheme above it" in full_log
        checks["missingBackdrop"] = {
            "state": no_backdrop_state,
            "upstreamNoThemeWarningSeen": warning_seen,
            "note": "glass host matches but no GlassControlsBackdrop is composed; upstream draws its stand-in",
        }
        if not warning_seen:
            failures.append("Upstream no-LiquidGlassTheme warning was not observed")
        bar = records()["rects"]["bar"][-1]
        tap_node(
            find_item_root(
                no_backdrop_nodes, no_backdrop_parents, DESTINATIONS[1][1], bar[2] - bar[0], 48.0 * density
            )
        )
        no_backdrop_tap = wait_state(
            lambda s: s["selected"] == 1 and s["raw"] == [0, 1, 0, 0] and s["accepted"] == [0, 1, 0, 0],
            "no-backdrop destination tap",
            15.0,
        )
        checks["missingBackdrop"]["tapState"] = no_backdrop_tap
        (evidence / "probe-missing-backdrop.log").write_text(logcat_probe(), encoding="utf-8")

        # ------------------------------------------------------------------ narrow emulator only
        if metadata["is_emulator"]:
            original_size_text = shell("wm", "size")
            note("wm size 720x1600")
            shell("wm", "size", "720x1600")
            size_changed = True
            wait_records(
                lambda r: "window" in r["rects"] and r["rects"]["window"][-1][2] == 720,
                "narrow window rect",
                25.0,
            )
            narrow_nodes, narrow_parents = wait_ui(
                "narrow",
                lambda n, p: any((x.get("text") or "").startswith("Counts: raw=") for x in n),
                45.0,
            )
            narrow_state = states()[-1]
            bar = records()["rects"]["bar"][-1]
            narrow_items, narrow_issues = item_checks(
                narrow_nodes, narrow_parents, narrow_state, density, bar[2] - bar[0]
            )
            failures.extend(narrow_issues)
            narrow_record = {"items": narrow_items, "state": narrow_state, "size": "720x1600 px"}
            failures.extend(geometry_checks(density, record=narrow_record))
            capture("narrow")
            tap_node(
                find_item_root(
                    narrow_nodes, narrow_parents, DESTINATIONS[2][1], bar[2] - bar[0], 48.0 * density
                )
            )
            narrow_record["tapState"] = wait_state(
                lambda s: s["selected"] == 2 and s["raw"] == [0, 1, 1, 0] and s["accepted"] == [0, 1, 1, 0],
                "narrow destination tap",
                15.0,
            )
            checks["narrow"] = narrow_record
            shell("wm", "size", "reset")
            size_changed = False
            if previous_size_override:
                shell("wm", "size", previous_size_override)
                size_changed = True
            time.sleep(0.5)
        else:
            skipped.append("narrow wm-size override: emulator-only (physical display left unchanged)")

        checks["navigationMode"] = {
            "secure_navigation_mode_before": metadata["navigation_mode_before"],
            "note": "gesture vs three-button insets come from the device/emulator configuration; see per-target run notes",
        }
        checks["deviceConfig"] = {
            "is_emulator": metadata["is_emulator"],
            "sdk": api,
            "expectedMaterial": expected_material,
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
    print(f"{verdict} API {metadata.get('sdk')} ({metadata.get('expected_material')}): failures={failures}")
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
