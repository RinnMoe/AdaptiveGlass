"""Exercise GlassToolbar and GlassFloatingActionButton on one dedicated Android emulator."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

PACKAGE = "moe.rinn.adaptiveglass.sample.android"
TOOLBAR_HEIGHT_DP = 64.0
MIN_ACTION_DP = 48.0
MIN_FAB_DP = 56.0


def installed_apk_sha256(adb: str, serial: str) -> tuple[str, str, str]:
    script = Path(__file__).with_name("verify-showcase-emulator.py")
    spec = importlib.util.spec_from_file_location("verify_showcase_emulator", script)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load the shared APK readback helper")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    digest, path, method, _ = module.read_installed_apk_sha256(adb, serial, PACKAGE)
    return digest, path, method


def decode_png_bytes(data: bytes):
    """Decode the 8-bit RGB/RGBA PNG screenshots emitted by Android screencap."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG signature")
    pos = 8
    width = height = color_type = 0
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        chunk_type = data[pos + 4 : pos + 8]
        chunk_data = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if chunk_type == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", chunk_data
            )
            if bit_depth != 8 or comp != 0 or filt != 0 or interlace != 0:
                raise ValueError("Unsupported PNG header")
        elif chunk_type == b"IDAT":
            idat.extend(chunk_data)
        elif chunk_type == b"IEND":
            break
    bpp = {2: 3, 6: 4}[color_type]
    raw = zlib.decompress(bytes(idat))
    stride = width * bpp
    rows = []
    index = 0
    previous = bytearray(stride)
    for _ in range(height):
        filter_type = raw[index]
        index += 1
        scan = bytearray(raw[index : index + stride])
        index += stride
        if filter_type == 1:
            for i in range(bpp, stride):
                scan[i] = (scan[i] + scan[i - bpp]) & 0xFF
        elif filter_type == 2:
            for i in range(stride):
                scan[i] = (scan[i] + previous[i]) & 0xFF
        elif filter_type == 3:
            for i in range(stride):
                left = scan[i - bpp] if i >= bpp else 0
                scan[i] = (scan[i] + ((left + previous[i]) >> 1)) & 0xFF
        elif filter_type == 4:
            for i in range(stride):
                a = scan[i - bpp] if i >= bpp else 0
                b = previous[i]
                c = previous[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                predictor = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                scan[i] = (scan[i] + predictor) & 0xFF
        elif filter_type != 0:
            raise ValueError(f"Unsupported PNG filter {filter_type}")
        rows.append(bytes(scan))
        previous = scan
    return width, height, bpp, rows


def parse_probe_lines(log_text: str) -> tuple[list[dict], dict[str, tuple[int, int, int, int]]]:
    states: list[dict] = []
    rects: dict[str, tuple[int, int, int, int]] = {}
    for line in log_text.splitlines():
        if "AGProbe" not in line:
            continue
        match = re.search(r" state (.*?) Counts: nav=", line)
        if match:
            state: dict = {}
            for token in match.group(1).split():
                key, _, value = token.partition("=")
                if key:
                    state[key] = value
            counts = re.search(r"Counts: nav=(\d+) actions=(\d+) fab=(\d+) ref=(\d+)", line)
            if counts:
                state["counts"] = tuple(int(value) for value in counts.groups())
            states.append(state)
        match = re.search(r" rect (\w+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)", line)
        if match:
            rects[match.group(1)] = tuple(int(match.group(i)) for i in range(2, 6))
    return states, rects


def scan_art_trace(trace_bytes: bytes) -> dict:
    text = trace_bytes.decode("utf-8", errors="ignore")
    symbols = ("createGlassRenderEffect", "RuntimeShader", "GlassShaderKt")
    hits = {name: (1 if name in text else 0) for name in symbols}
    return {"traceBytes": len(trace_bytes), "magicOk": trace_bytes[:4] == b"SLOW", "hits": hits}


def dark_pixel_count(image, rect: tuple[int, int, int, int], y_offset: int = 0) -> int:
    width, height, bpp, rows = image
    left, top, right, bottom = rect
    left, right = max(0, left), min(width, right)
    top, bottom = max(0, top + y_offset), min(height, bottom)
    count = 0
    for y in range(top, bottom):
        row = rows[y]
        for x in range(left, right):
            offset = x * bpp
            r, g, b = row[offset], row[offset + 1], row[offset + 2]
            if (54 * r + 183 * g + 19 * b) // 256 < 64:
                count += 1
    return count


def mean_abs_diff(image_a, image_b, rect: tuple[int, int, int, int]) -> float:
    width, height, bpp_a, rows_a = image_a
    width_b, height_b, bpp_b, rows_b = image_b
    if (width, height) != (width_b, height_b):
        raise ValueError("Screenshot dimensions differ")
    left, top, right, bottom = rect
    left, right = max(0, left), min(width, right)
    top, bottom = max(0, top), min(height, bottom)
    total = 0
    samples = 0
    for y in range(top, bottom, 2):
        row_a, row_b = rows_a[y], rows_b[y]
        for x in range(left, right, 2):
            offset_a, offset_b = x * bpp_a, x * bpp_b
            for channel in range(3):
                total += abs(row_a[offset_a + channel] - row_b[offset_b + channel])
                samples += 1
    return round(total / samples, 3) if samples else 0.0


def parse_bounds(node: ET.Element) -> tuple[int, int, int, int]:
    return tuple(int(value) for value in re.findall(r"\d+", node.attrib["bounds"]))


def find_node(nodes: list[ET.Element], label: str) -> ET.Element:
    matches = [node for node in nodes if label in (node.get("text"), node.get("content-desc"))]
    if not matches:
        raise AssertionError(f"Missing accessibility node: {label}")
    return next((node for node in matches if node.get("clickable") == "true"), matches[0])


def node_enabled(node: ET.Element) -> bool:
    return node.get("enabled") == "true"


def has_text(nodes: list[ET.Element], value: str) -> bool:
    return any(node.get("text") == value for node in nodes)


def verify(adb: str, serial: str, apk: Path, evidence: Path):
    def run(*args: str, timeout: int = 60, check: bool = True):
        return subprocess.run(
            [adb, "-s", serial, *args], check=check, capture_output=True, timeout=timeout
        )

    def shell(*args: str, timeout: int = 40, check: bool = True) -> str:
        return run("shell", *args, timeout=timeout, check=check).stdout.decode("utf-8", errors="replace").strip()

    def logcat() -> str:
        return shell("logcat", "-d", "-v", "brief", "-s", "AGProbe:I")

    def ui_nodes(label: str, timeout_s: float = 12.0) -> list[ET.Element]:
        remote = f"/sdcard/rin49-{label}.xml"
        last_error = ""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            shell("rm", "-f", remote, check=False)
            dumped = shell("uiautomator", "dump", remote, "2>&1")
            if "dumped" in dumped:
                xml = run("exec-out", "cat", remote).stdout
                try:
                    parsed = list(ET.fromstring(xml).iter("node"))
                except ET.ParseError as error:
                    last_error = str(error)
                    continue
                if len(parsed) > 3:
                    (evidence / f"{label}.xml").write_bytes(xml)
                    return parsed
            last_error = dumped
            time.sleep(0.5)
        raise RuntimeError(f"uiautomator dump failed for {label}: {last_error}")

    def capture(label: str) -> tuple[bytes, object]:
        time.sleep(0.5)
        data = run("exec-out", "screencap", "-p", timeout=30).stdout
        (evidence / f"{label}.png").write_bytes(data)
        return data, decode_png_bytes(data)

    def tap_node(node: ET.Element, wait_s: float = 0.35) -> None:
        left, top, right, bottom = parse_bounds(node)
        shell("input", "tap", str((left + right) // 2), str((top + bottom) // 2))
        time.sleep(wait_s)

    def wait_for(predicate, description: str, timeout_s: float = 12.0):
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            states, rects = parse_probe_lines(logcat())
            if states and predicate(states[-1]):
                return states[-1]
            time.sleep(0.25)
        raise AssertionError(f"Timed out waiting for {description}: {logcat()[-1200:]}")

    def wait_counts(app_label: str, expected: tuple[int, int, int, int], timeout_s: float = 8.0):
        summary = f"Counts: nav={expected[0]} actions={expected[1]} fab={expected[2]} ref={expected[3]}"
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            states, _ = parse_probe_lines(logcat())
            if states and states[-1].get("counts") == expected:
                nodes = ui_nodes(app_label)
                if has_text(nodes, summary):
                    return states[-1], nodes
            time.sleep(0.35)
        raise AssertionError(f"Counts did not reach {expected}: {logcat()[-800:]}")

    def launch(extra: list[str] | None = None):
        shell("am", "force-stop", PACKAGE)
        shell("logcat", "-c")
        shell("am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity", "--ez", "toolbar-fab-probe", "true", *(extra or []), timeout=45)

    api = int(shell("getprop", "ro.build.version.sdk"))
    density = 0.0
    for line in shell("wm", "density").splitlines():
        if "Physical density" in line or "Override density" in line:
            density = int(re.findall(r"\d+", line)[-1]) / 160.0
    if density <= 0:
        raise RuntimeError("Unable to read display density")
    expected_material = "AndroidAgsl" if api >= 33 else "AndroidVisualFallback"
    failures: list[str] = []
    checks: dict = {}
    evidence.mkdir(parents=True, exist_ok=True)
    shell("input", "keyevent", "KEYCODE_WAKEUP")
    shell("wm", "dismiss-keyguard")
    run("install", "-r", str(apk.resolve()), timeout=120)
    expected_sha = hashlib.sha256(apk.read_bytes()).hexdigest()
    installed_sha, installed_path, installed_method = installed_apk_sha256(adb, serial)
    if expected_sha != installed_sha:
        raise AssertionError("Installed APK hash differs from supplied APK")

    launch()
    started = time.monotonic()
    initial_state = wait_for(
        lambda state: state.get("actual") == expected_material
        and state.get("dark") == "false"
        and state.get("enabled") == "true"
        and state.get("narrow") == "false"
        and state.get("long") == "false"
        and state.get("visible") == "true",
        "initial probe state",
    )
    visible_deadline = time.monotonic() + 50.0
    _, rects = parse_probe_lines(logcat())
    glass_visible = False
    visible_frame_ms = None
    while time.monotonic() < visible_deadline:
        states, rects = parse_probe_lines(logcat())
        if "toolbar" in rects and "fab" in rects:
            data = run("exec-out", "screencap", "-p", timeout=30).stdout
            image = decode_png_bytes(data)
            toolbar = rects["toolbar"]
            content_top = toolbar[1] + max(0, round(toolbar[3] - toolbar[1] - TOOLBAR_HEIGHT_DP * density))
            if dark_pixel_count(image, (toolbar[0], content_top, toolbar[2], toolbar[3])) > 120:
                glass_visible = True
                visible_frame_ms = round((time.monotonic() - started) * 1000.0, 1)
                (evidence / "initial-visible.png").write_bytes(data)
                break
        time.sleep(0.4)
    if not glass_visible:
        raise AssertionError("Toolbar glass title never painted on cold launch")
    checks["coldVisible"] = {"passed": True, "msAfterLaunchWait": visible_frame_ms}

    initial_nodes = ui_nodes("light-enabled")
    title_node = find_node(initial_nodes, "Project gallery")
    title_width_full = parse_bounds(title_node)[2] - parse_bounds(title_node)[0]
    action_labels = ("Back to projects", "Filter projects", "Create project")
    initial_buttons = {}
    for label in action_labels:
        node = find_node(initial_nodes, label)
        bounds = parse_bounds(node)
        initial_buttons[label] = bounds
        if not node_enabled(node):
            failures.append(f"{label} is not enabled initially")
        if bounds[2] - bounds[0] < MIN_ACTION_DP * density - 1 or bounds[3] - bounds[1] < MIN_ACTION_DP * density - 1:
            failures.append(f"{label} touch target below 48dp: {bounds}")
    fab_node = find_node(initial_nodes, "Create item")
    initial_fab = parse_bounds(fab_node)
    if initial_fab[2] - initial_fab[0] < MIN_FAB_DP * density - 1 or initial_fab[3] - initial_fab[1] < MIN_FAB_DP * density - 1:
        failures.append(f"FAB touch target below 56dp: {initial_fab}")
    if not node_enabled(fab_node):
        failures.append("FAB is not enabled initially")
    toolbar = rects["toolbar"]
    if toolbar[1] != 0:
        failures.append(f"Toolbar does not start at window top: {toolbar}")
    top_inset_expected = toolbar[3] - toolbar[1] - TOOLBAR_HEIGHT_DP * density
    if top_inset_expected < -2:
        failures.append(f"Toolbar height below 64dp: {toolbar}")
    for label, bounds in initial_buttons.items():
        if bounds[1] < top_inset_expected - 2 or bounds[3] > toolbar[3] + 1:
            failures.append(f"{label} is not inside inset-aware toolbar content: {bounds}")
    if not (toolbar[0] <= initial_buttons["Back to projects"][0] < initial_buttons["Back to projects"][2] <= toolbar[2]):
        failures.append("Back action outside toolbar bounds")
    if not (toolbar[0] <= initial_buttons["Create project"][0] < initial_buttons["Create project"][2] <= toolbar[2]):
        failures.append("Create action outside toolbar bounds")
    if title_width_full <= 20:
        failures.append("Title has no readable width")
    checks["layout"] = {
        "density": density,
        "toolbarPx": toolbar,
        "topInsetPx": round(top_inset_expected, 1),
        "titleWidthPx": title_width_full,
        "actionsPx": initial_buttons,
        "fabPx": initial_fab,
        "minActionPx": MIN_ACTION_DP * density,
        "minFabPx": MIN_FAB_DP * density,
    }
    light_image_bytes, light_image = capture("light-enabled")
    shell("logcat", "-c")

    # Enabled callbacks: one activation, one increment each.
    tap_node(find_node(initial_nodes, "Back to projects"))
    wait_counts("counts-1", (1, 0, 0, 0))
    nodes = ui_nodes("after-back")
    tap_node(find_node(nodes, "Filter projects"))
    wait_counts("counts-2", (1, 1, 0, 0))
    nodes = ui_nodes("after-filter")
    tap_node(find_node(nodes, "Create project"))
    wait_counts("counts-3", (1, 2, 0, 0))
    nodes = ui_nodes("after-create")
    tap_node(find_node(nodes, "Create item"))
    wait_counts("counts-4", (1, 2, 1, 0))

    # Disabled state: every callback is gated and semantics report disabled.
    nodes = ui_nodes("before-disable")
    tap_node(find_node(nodes, "Disable controls"))
    wait_for(lambda state: state.get("enabled") == "false", "disabled state")
    time.sleep(0.3)
    disabled_nodes = ui_nodes("disabled")
    if not has_text(disabled_nodes, "Controls disabled"):
        failures.append("Disabled indicator text missing")
    for label in (*action_labels, "Create item"):
        node = find_node(disabled_nodes, label)
        if node_enabled(node):
            failures.append(f"{label} still exposes enabled semantics")
        tap_node(node)
    time.sleep(0.5)
    disabled_state, _ = parse_probe_lines(logcat())
    if disabled_state[-1].get("counts") != (1, 2, 1, 0):
        failures.append(f"Disabled controls dispatched callbacks: {disabled_state[-1].get('counts')}")
    capture("disabled")

    # Re-enabled state resumes callbacks.
    nodes = ui_nodes("after-disabled-taps")
    tap_node(find_node(nodes, "Enable controls"))
    wait_for(lambda state: state.get("enabled") == "true", "re-enabled state")
    time.sleep(0.3)
    enabled_nodes = ui_nodes("re-enabled")
    for label in (*action_labels, "Create item"):
        if not node_enabled(find_node(enabled_nodes, label)):
            failures.append(f"{label} did not become enabled")
    tap_node(find_node(enabled_nodes, "Back to projects"))
    wait_counts("counts-5", (2, 2, 1, 0))
    nodes = ui_nodes("after-reenabled-back")
    tap_node(find_node(nodes, "Create item"))
    wait_counts("counts-6", (2, 2, 2, 0))

    # Dark theme keeps the same live native material views.
    nodes = ui_nodes("before-dark")
    tap_node(find_node(nodes, "Switch theme"))
    wait_for(lambda state: state.get("dark") == "true", "dark state")
    dark_nodes = ui_nodes("dark")
    if not any("dark" in (node.get("text") or "") for node in dark_nodes):
        failures.append("Dark theme label missing")
    capture("dark")
    nodes = ui_nodes("after-dark")
    tap_node(find_node(nodes, "Switch theme"))
    wait_for(lambda state: state.get("dark") == "false", "light state after dark")

    # Narrow width + long title: actions remain reachable and title truncates.
    nodes = ui_nodes("before-narrow")
    tap_node(find_node(nodes, "Narrow width"))
    wait_for(lambda state: state.get("narrow") == "true", "narrow state")
    time.sleep(0.4)
    narrow_states, narrow_rects = parse_probe_lines(logcat())
    narrow_toolbar = narrow_rects["toolbar"]
    if narrow_toolbar[2] - narrow_toolbar[0] >= toolbar[2] - toolbar[0]:
        failures.append(f"Narrow toolbar did not shrink: {narrow_toolbar}")
    narrow_nodes = ui_nodes("narrow")
    title_narrow = find_node(narrow_nodes, "Project gallery")
    narrow_title_width = parse_bounds(title_narrow)[2] - parse_bounds(title_narrow)[0]
    if narrow_title_width >= title_width_full:
        failures.append(f"Title width did not shrink: {title_width_full} -> {narrow_title_width}")
    for label in action_labels:
        bounds = parse_bounds(find_node(narrow_nodes, label))
        if not (narrow_toolbar[0] <= bounds[0] < bounds[2] <= narrow_toolbar[2]):
            failures.append(f"Narrow toolbar action outside bounds: {label} {bounds} vs {narrow_toolbar}")
    capture("narrow")

    nodes = ui_nodes("after-narrow")
    tap_node(find_node(nodes, "Long title"))
    wait_for(lambda state: state.get("long") == "true", "long title state")
    long_nodes = ui_nodes("narrow-long")
    find_node(long_nodes, "Team workspace and recent activity across projects")
    capture("narrow-long")
    nodes = ui_nodes("after-long")
    tap_node(find_node(nodes, "Filter projects"))
    wait_counts("counts-7", (2, 3, 2, 0))

    # Back to default layout before removal/restoration.
    nodes = ui_nodes("before-full")
    tap_node(find_node(nodes, "Full width"))
    wait_for(lambda state: state.get("narrow") == "false", "full width")
    nodes = ui_nodes("before-short")
    tap_node(find_node(nodes, "Short title"))
    wait_for(lambda state: state.get("long") == "false", "short title")

    nodes = ui_nodes("before-remove")
    tap_node(find_node(nodes, "Remove controls"))
    wait_for(lambda state: state.get("visible") == "false", "removed controls")
    time.sleep(0.5)
    removed_nodes = ui_nodes("removed")
    for label in (*action_labels, "Create item", "Project gallery"):
        if any(label in (node.get("text"), node.get("content-desc")) for node in removed_nodes):
            failures.append(f"{label} still present after removal")
    removed_image_bytes, removed_image = capture("removed")

    nodes = ui_nodes("after-remove")
    tap_node(find_node(nodes, "Restore controls"))
    wait_for(lambda state: state.get("visible") == "true", "restored controls")
    restored_deadline = time.monotonic() + 15.0
    restored_nodes = []
    while time.monotonic() < restored_deadline:
        restored_nodes = ui_nodes("after-restore")
        try:
            if node_enabled(find_node(restored_nodes, "Create item")):
                break
        except AssertionError:
            pass
        time.sleep(0.4)
    for label in (*action_labels, "Create item"):
        node = find_node(restored_nodes, label)
        bounds = parse_bounds(node)
        if not node_enabled(node):
            failures.append(f"{label} not enabled after restore")
        if label == "Create item":
            if bounds[2] - bounds[0] < MIN_FAB_DP * density - 1 or bounds[3] - bounds[1] < MIN_FAB_DP * density - 1:
                failures.append(f"Restored FAB target below 56dp: {bounds}")
        elif bounds[2] - bounds[0] < MIN_ACTION_DP * density - 1 or bounds[3] - bounds[1] < MIN_ACTION_DP * density - 1:
            failures.append(f"Restored action target below 48dp: {label} {bounds}")
        if not node_enabled(node):
            failures.append(f"Restored control not enabled: {label}")
    restored_image_bytes, restored_image = capture("restored")
    nodes = ui_nodes("after-restore")
    tap_node(find_node(nodes, "Back to projects"))
    wait_counts("counts-8", (3, 3, 2, 0))
    nodes = ui_nodes("after-restored-back")
    tap_node(find_node(nodes, "Create item"))
    wait_counts("counts-9", (3, 3, 3, 0))

    # Actual pixels differ from the same regions with the glass controls removed.
    toolbar_effect = mean_abs_diff(light_image, removed_image, toolbar)
    fab_effect = mean_abs_diff(light_image, removed_image, initial_fab)
    if toolbar_effect < 4.0:
        failures.append(f"Toolbar pixels barely differ from uncovered backdrop: {toolbar_effect}")
    if fab_effect < 4.0:
        failures.append(f"FAB pixels barely differ from uncovered backdrop: {fab_effect}")
    checks["pixels"] = {
        "toolbarMeanAbsDiffVsUncovered": toolbar_effect,
        "fabMeanAbsDiffVsUncovered": fab_effect,
    }

    # Activity recreation rebuilds both native trees and clears remembered counters.
    states_before = len(parse_probe_lines(logcat())[0])
    nodes = ui_nodes("before-recreate")
    tap_node(find_node(nodes, "Recreate"), wait_s=0.2)
    start_recreate = time.monotonic()
    recreated = None
    while time.monotonic() - start_recreate < 20.0:
        states_now, rects_now = parse_probe_lines(logcat())
        if len(states_now) > states_before:
            candidate = states_now[-1]
            if candidate.get("visible") == "true" and candidate.get("counts") == (0, 0, 0, 0) and "fab" in rects_now:
                recreated = candidate
                break
        time.sleep(0.3)
    if recreated is None:
        failures.append("Activity recreation did not produce a fresh probe state")
    time.sleep(1.0)
    recreated_nodes = ui_nodes("recreated")
    if not has_text(recreated_nodes, "Counts: nav=0 actions=0 fab=0 ref=0"):
        failures.append("Counters did not reset after recreation")
    if find_node(recreated_nodes, "Project gallery") is None:
        failures.append("Toolbar title missing after recreation")
    if not node_enabled(find_node(recreated_nodes, "Create item")):
        failures.append("FAB not enabled after recreation")
    capture("recreated")
    nodes = ui_nodes("after-recreate")
    tap_node(find_node(nodes, "Back to projects"))
    wait_counts("counts-recreated-1", (1, 0, 0, 0))
    nodes = ui_nodes("after-recreate-back")
    tap_node(find_node(nodes, "Create item"))
    wait_counts("counts-recreated-2", (1, 0, 1, 0))
    checks["recreation"] = {"passed": recreated is not None}

    # Large system font: touch targets and accessibility remain available.
    old_font_scale = shell("settings", "get", "system", "font_scale").strip()
    try:
        shell("settings", "put", "system", "font_scale", "1.5")
        launch()
        wait_for(
            lambda state: state.get("actual") == expected_material
            and state.get("enabled") == "true"
            and state.get("counts") == (0, 0, 0, 0),
            "large-font launch",
        )
        font_deadline = time.monotonic() + 35.0
        font_nodes = []
        font_image_data = None
        while time.monotonic() < font_deadline:
            try:
                font_nodes = ui_nodes("font-large")
                title_font = find_node(font_nodes, "Project gallery")
                _, font_rects = parse_probe_lines(logcat())
                title_bounds_font = parse_bounds(title_font)
                if title_bounds_font[2] > title_bounds_font[0] and "toolbar" in font_rects:
                    data = run("exec-out", "screencap", "-p", timeout=30).stdout
                    image = decode_png_bytes(data)
                    bounds_font = font_rects["toolbar"]
                    content_top_font = bounds_font[1] + max(
                        0, round(bounds_font[3] - bounds_font[1] - TOOLBAR_HEIGHT_DP * density)
                    )
                    if dark_pixel_count(
                        image, (bounds_font[0], content_top_font, bounds_font[2], bounds_font[3])
                    ) > 120:
                        font_image_data = data
                        break
            except (AssertionError, RuntimeError):
                pass
            time.sleep(0.5)
        if font_image_data is not None:
            (evidence / "font-large.png").write_bytes(font_image_data)
        else:
            failures.append("Large-font screenshot never showed painted glass content")
            capture("font-large")
        font_title_bounds = parse_bounds(find_node(font_nodes, "Project gallery"))
        if font_title_bounds[2] - font_title_bounds[0] < 10:
            failures.append("Large-font title disappeared")
        for label in (*action_labels, "Create item"):
            bounds = parse_bounds(find_node(font_nodes, label))
            minimum = MIN_FAB_DP if label == "Create item" else MIN_ACTION_DP
            if bounds[2] - bounds[0] < minimum * density - 1 or bounds[3] - bounds[1] < minimum * density - 1:
                failures.append(f"Large-font target too small for {label}: {bounds}")
        checks["largeFont"] = {"passed": True, "titlePx": font_title_bounds, "fontScale": 1.5}
    finally:
        if old_font_scale and old_font_scale != "null":
            shell("settings", "put", "system", "font_scale", old_font_scale, check=False)
        else:
            shell("settings", "delete", "system", "font_scale", check=False)

    # API 33+: prove RuntimeShader was actually constructed during a cold launch.
    trace_summary = None
    if api >= 33:
        remote_trace = "/data/local/tmp/rin49-creation.trace"
        local_trace = evidence / "creation.trace"
        shell("am", "force-stop", PACKAGE)
        shell("rm", "-f", remote_trace)
        shell("logcat", "-c")
        shell(
            "am", "start", "--start-profiler", remote_trace, "--streaming",
            "-n", f"{PACKAGE}/.MainActivity", "--ez", "toolbar-fab-probe", "true",
            timeout=30,
        )
        wait_for(lambda state: state.get("actual") == expected_material, "trace launch")
        time.sleep(15)
        shell("am", "profile", "stop", PACKAGE, timeout=25)
        deadline = time.monotonic() + 15
        previous_size = -1
        while time.monotonic() < deadline:
            time.sleep(0.75)
            stat = shell("stat", "-c", "%s", remote_trace, check=False)
            if stat.isdigit():
                size = int(stat)
                if size > 0 and size == previous_size:
                    break
                previous_size = size
        run("pull", remote_trace, str(local_trace), timeout=60, check=False)
        if not local_trace.exists():
            failures.append("ART trace file was not pulled")
        else:
            trace_summary = scan_art_trace(local_trace.read_bytes())
            if not trace_summary["magicOk"]:
                failures.append("ART trace magic mismatch")
            if trace_summary["hits"].get("createGlassRenderEffect", 0) < 1 or trace_summary["hits"].get("RuntimeShader", 0) < 1:
                failures.append(f"AGSL shader creation not observed in ART trace: {trace_summary}")
    checks["agslTrace"] = trace_summary or {"applicable": False, "api": api}

    gfx = shell("dumpsys", "gfxinfo", PACKAGE, check=False)
    gfx_summary = {}
    for key, pattern in (
        ("totalFrames", r"Total frames rendered:\s*(\d+)"),
        ("jankyFrames", r"Janky frames:\s*(\d+)"),
        ("p95Ms", r"95th percentile:\s*(\d+)ms"),
    ):
        match = re.search(pattern, gfx)
        if match:
            gfx_summary[key] = int(match.group(1))
    result = {
        "api": api,
        "serial": serial,
        "avdName": run("emu", "avd", "name").stdout.decode("utf-8", errors="replace").splitlines()[0].strip(),
        "fingerprint": shell("getprop", "ro.build.fingerprint"),
        "hardwareEgl": shell("getprop", "ro.hardware.egl"),
        "density": density,
        "apkSha256": expected_sha,
        "installedApkSha256": installed_sha,
        "installedApkPath": installed_path,
        "installedApkReadbackMethod": installed_method,
        "expectedMaterial": expected_material,
        "platformState": initial_state.get("platform"),
        "host": initial_state.get("host"),
        "rects": rects,
        "checks": checks,
        "gfxinfo": gfx_summary,
        "failures": failures,
        "passed": not failures,
        "screenshots": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(evidence.glob("*.png"))
        },
    }
    (evidence / "run.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    verdict = "PASS" if result["passed"] else "FAIL"
    print(f"{verdict} API {api} ({expected_material}): failures={failures}")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--serial", required=True)
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"emulator-\d+", args.serial):
        parser.error("select a dedicated Android emulator")
    verify(args.adb, args.serial, args.apk, args.evidence)
