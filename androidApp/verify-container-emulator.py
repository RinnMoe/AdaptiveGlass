"""Exercise the RIN-50 glass container probe on one dedicated Android emulator."""

import argparse
import hashlib
import json
import re
import struct
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

PACKAGE = "moe.rinn.adaptiveglass.sample.android"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_png(path: Path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG signature: {path}"
    pos = 8
    width = height = bit_depth = color_type = 0
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        chunk_type = data[pos + 4 : pos + 8]
        chunk_data = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if chunk_type == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", chunk_data)
            assert bit_depth == 8 and comp == 0 and filt == 0 and interlace == 0
        elif chunk_type == b"IDAT":
            idat.extend(chunk_data)
        elif chunk_type == b"IEND":
            break

    bpp = {2: 3, 6: 4}[color_type]
    raw = zlib.decompress(bytes(idat))
    stride = width * bpp
    rows = []
    offset = 0
    previous = bytearray(stride)
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        scan = bytearray(raw[offset : offset + stride])
        offset += stride
        if filter_type == 1:
            for index in range(bpp, stride):
                scan[index] = (scan[index] + scan[index - bpp]) & 0xFF
        elif filter_type == 2:
            for index in range(stride):
                scan[index] = (scan[index] + previous[index]) & 0xFF
        elif filter_type == 3:
            for index in range(stride):
                left = scan[index - bpp] if index >= bpp else 0
                scan[index] = (scan[index] + ((left + previous[index]) >> 1)) & 0xFF
        elif filter_type == 4:
            for index in range(stride):
                left = scan[index - bpp] if index >= bpp else 0
                above = previous[index]
                upper_left = previous[index - bpp] if index >= bpp else 0
                estimate = left + above - upper_left
                distance_left = abs(estimate - left)
                distance_above = abs(estimate - above)
                distance_upper_left = abs(estimate - upper_left)
                predictor = (
                    left if distance_left <= distance_above and distance_left <= distance_upper_left
                    else above if distance_above <= distance_upper_left
                    else upper_left
                )
                scan[index] = (scan[index] + predictor) & 0xFF
        elif filter_type != 0:
            raise ValueError(f"Unsupported PNG filter type {filter_type}")
        rows.append(bytes(scan))
        previous = scan
    return width, height, bpp, rows


def pixel_rgb(image, x: int, y: int):
    width, height, bpp, rows = image
    x = max(0, min(width - 1, x))
    y = max(0, min(height - 1, y))
    offset = x * bpp
    row = rows[y]
    return row[offset], row[offset + 1], row[offset + 2]


def region_mae(image_a, image_b, rect):
    left, top, right, bottom = rect
    left = max(0, left)
    top = max(0, top)
    right = min(image_a[0], image_b[0], right)
    bottom = min(image_a[1], image_b[1], bottom)
    if right <= left or bottom <= top:
        raise ValueError(f"Empty crop: {rect}")
    total = 0
    count = 0
    for y in range(top, bottom):
        for x in range(left, right):
            pixel_a = pixel_rgb(image_a, x, y)
            pixel_b = pixel_rgb(image_b, x, y)
            total += abs(pixel_a[0] - pixel_b[0]) + abs(pixel_a[1] - pixel_b[1]) + abs(pixel_a[2] - pixel_b[2])
            count += 3
    return round(total / count, 3)


def glass_rects(stage_bounds, density: float, layout: str, enlarged: bool):
    left, top, right, bottom = stage_bounds
    scale = density / 160.0
    box_width = 320 * scale
    box_height = 96 * scale
    box_left = left + ((right - left) - box_width) / 2.0
    box_top = top + ((bottom - top) - box_height) / 2.0
    item_width = (124 if enlarged else 96) * scale
    item_height = (72 if enlarged else 60) * scale
    left_x = (16 if enlarged else 24) * scale
    top_y = (12 if enlarged else 18) * scale
    if enlarged:
        right_by_layout = {"Adjacent": 146, "Overlap": 106, "Separated": 184}
    else:
        right_by_layout = {"Adjacent": 126, "Overlap": 90, "Separated": 176}
    right_x = right_by_layout[layout] * scale
    first = (
        round(box_left + left_x), round(box_top + top_y),
        round(box_left + left_x + item_width), round(box_top + top_y + item_height),
    )
    second = (
        round(box_left + right_x), round(box_top + top_y),
        round(box_left + right_x + item_width), round(box_top + top_y + item_height),
    )
    return first, second


def inset_rect(rect, pixels: int):
    return rect[0] + pixels, rect[1] + pixels, rect[2] - pixels, rect[3] - pixels


def neck_rect(first, second):
    center_x = (first[2] + second[0]) // 2
    center_y = (first[1] + first[3]) // 2
    half_width = max(3, (second[0] - first[2]) // 4)
    half_height = max(8, (first[3] - first[1]) // 8)
    return center_x - half_width, center_y - half_height, center_x + half_width, center_y + half_height


def outside_control_rect(stage_bounds, scale: float):
    left, top, right, _ = stage_bounds
    margin = round(12 * scale)
    return left + margin, top + round(4 * scale), right - margin, top + round(20 * scale)


def below_clip_rect(stage_bounds, scale: float):
    left, top, right, bottom = stage_bounds
    margin = round(10 * scale)
    return left + margin, top + round(82 * scale), right - margin, bottom - margin


def enlarged_new_area(stage_bounds, density: float):
    left, top, right, bottom = stage_bounds
    scale = density / 160.0
    box_width = 320 * scale
    box_height = 96 * scale
    box_left = left + ((right - left) - box_width) / 2.0
    box_top = top + ((bottom - top) - box_height) / 2.0
    return (
        round(box_left + 42 * scale), round(box_top + 13 * scale),
        round(box_left + 108 * scale), round(box_top + 17 * scale),
    )


def union_rect(first, second):
    return min(first[0], second[0]), min(first[1], second[1]), max(first[2], second[2]), max(first[3], second[3])


def parse_bounds(node):
    return tuple(map(int, re.findall(r"\d+", node.attrib["bounds"])))


def find_node(nodes, label):
    for node in nodes:
        if label in (node.get("text"), node.get("content-desc")):
            return node
    visible = [node.get("text") or node.get("content-desc") for node in nodes if node.get("text") or node.get("content-desc")]
    raise AssertionError(f"Missing UI node {label!r}; visible={visible[:30]}")


def read_installed_apk_sha256(adb: str, serial: str, package: str) -> str:
    def run(*args):
        return subprocess.run([adb, "-s", serial, *args], check=True, capture_output=True, text=True)

    path = ""
    for line in run("shell", "pm", "path", package).stdout.splitlines():
        if line.startswith("package:"):
            path = line.removeprefix("package:").strip()
            break
    if not path:
        raise RuntimeError(f"pm path returned no package path for {package}")
    with tempfile.TemporaryDirectory(prefix="ag-container-apk-") as directory:
        local = Path(directory) / "installed.apk"
        pull = subprocess.run([adb, "-s", serial, "pull", path, str(local)], capture_output=True, text=True)
        if pull.returncode != 0 or not local.is_file() or local.stat().st_size == 0:
            build_type = run("shell", "getprop", "ro.build.type").stdout.strip()
            if build_type != "userdebug":
                raise RuntimeError(f"adb pull failed: {pull.stdout} {pull.stderr}")
            run("root")
            run("wait-for-device")
            subprocess.run([adb, "-s", serial, "pull", path, str(local)], check=True, capture_output=True, text=True)
        return sha256_file(local)


def verify(adb: str, serial: str, apk: Path, evidence: Path):
    evidence.mkdir(parents=True, exist_ok=True)

    def run(*args):
        result = subprocess.run([adb, "-s", serial, *args], check=True, capture_output=True)
        return result.stdout

    def shell(*args):
        return run("shell", *args).decode("utf-8", errors="replace").strip()

    def nodes(label=None):
        remote = f"/sdcard/ag-container-{label or 'transient'}.xml"
        last = ""
        for attempt in range(12):
            try:
                result = subprocess.run(
                    [adb, "-s", serial, "shell", "uiautomator", "dump", remote],
                    capture_output=True, text=True, timeout=20,
                )
                last = result.stdout.strip()
                if remote in last:
                    xml = run("exec-out", "cat", remote)
                    items = list(ET.fromstring(xml).iter("node"))
                    packages = {item.get("package") for item in items if item.get("package")}
                    if PACKAGE not in packages:
                        raise RuntimeError(f"Foreground package changed during {label or 'dump'}: {sorted(packages)}")
                    if label:
                        (evidence / f"{label}.xml").write_bytes(xml)
                    return items
            except subprocess.TimeoutExpired:
                last = "uiautomator timeout"
            time.sleep(0.45 + attempt * 0.1)
        raise RuntimeError(f"UI dump failed for {label or 'transient'}: {last}")

    def wait_text(text, timeout=12):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                find_node(nodes(), text)
                return
            except (AssertionError, RuntimeError):
                time.sleep(0.5)
        raise AssertionError(f"Timed out waiting for UI text {text!r}")

    def wait_text_prefix(prefix, timeout=10, not_equal=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                for node in nodes():
                    text = node.get("text", "")
                    if text.startswith(prefix) and text != not_equal:
                        return text
            except RuntimeError:
                pass
            time.sleep(0.5)
        raise AssertionError(f"Timed out waiting for UI text starting with {prefix!r}")

    def tap(node):
        left, top, right, bottom = parse_bounds(node)
        shell("input", "tap", str((left + right) // 2), str((top + bottom) // 2))

    def tap_text(text, wait_label=None):
        tap(find_node(nodes(), text))
        if wait_label is not None:
            wait_text(wait_label)
        time.sleep(0.65)

    def capture(label):
        time.sleep(0.75)
        (evidence / f"{label}.png").write_bytes(run("exec-out", "screencap", "-p"))

    def assert_texts(expected, label=None):
        current = nodes(label)
        for text in expected:
            find_node(current, text)
        return current

    shell("input", "keyevent", "KEYCODE_WAKEUP")
    shell("wm", "dismiss-keyguard")
    installed_sha = None
    run("install", "-r", str(apk.resolve()))
    installed_sha = read_installed_apk_sha256(adb, serial, PACKAGE)
    local_sha = sha256_file(apk)
    if installed_sha != local_sha:
        raise AssertionError(f"Installed APK SHA mismatch: {installed_sha} != {local_sha}")
    shell("am", "force-stop", PACKAGE)
    shell("am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity", "--ez", "container-probe", "true")
    time.sleep(2.5)

    api = int(shell("getprop", "ro.build.version.sdk"))
    path = "AndroidAgsl" if api >= 33 else "AndroidVisualFallback"
    expected_container = "Container: native fusion" if api >= 33 else "Container: fallback surfaces, no fusion"
    initial = assert_texts([
        "Glass container probe",
        f"Path: {path}",
        expected_container,
        "Layout: Adjacent",
        "Rendering: GlassContainer",
        "Glass: shown",
        "Size: compact",
        "Clip: off",
        "Backdrop taps: 0",
        "Backdrop scroll: 0",
    ], "initial")
    stage_bounds = parse_bounds(find_node(initial, "Container backdrop"))
    density_match = re.search(r"(\d+)", shell("wm", "density"))
    density_px = int(density_match.group(1)) if density_match else 420
    scale = density_px / 160.0

    # SwiftShader needs extra time for the first AGSL compilation; UI semantics are already live.
    time.sleep(6.0 if api >= 33 else 2.0)
    capture("phase-a")
    assert_texts(["Backdrop taps: 0"], "initial-rendered")

    tap_text("Shift backdrop")
    time.sleep(0.9)
    assert_texts(["Backdrop taps: 0"], "phase-b-state")
    capture("phase-b")

    tap(find_node(nodes("before-tap"), "Container backdrop"))
    wait_text("Backdrop taps: 1")
    assert_texts(["Layout: Adjacent", "Backdrop taps: 1"], "touch")

    tap_text("Overlap", "Layout: Overlap")
    capture("overlap")
    tap_text("Separated", "Layout: Separated")
    capture("separated")
    tap_text("Adjacent", "Layout: Adjacent")
    tap_text("Enlarge", "Size: large")
    capture("enlarged")
    tap_text("Shrink", "Size: compact")

    tap_text("Slide backdrop")
    wait_text_prefix("Backdrop scroll: ", not_equal="Backdrop scroll: 0")
    capture("backdrop-slid")
    assert_texts(["Backdrop taps: 1"], "backdrop-slid-state")
    tap_text("Backdrop start")
    wait_text("Backdrop scroll: 0")

    tap_text("Clip edges", "Clip: on")
    capture("clipped")
    tap_text("Unclip edges", "Clip: off")

    tap_text("Overlap", "Layout: Overlap")
    tap_text("Standalone", "Rendering: standalone")
    capture("standalone-overlap")
    assert_texts(["Layout: Overlap", "Rendering: standalone"], "standalone-overlap-state")
    tap_text("Grouped", "Rendering: GlassContainer")
    capture("grouped-overlap")
    assert_texts(["Rendering: GlassContainer"], "grouped-overlap-state")
    tap_text("Adjacent", "Layout: Adjacent")

    meminfo_before = shell("dumpsys", "meminfo", PACKAGE)
    (evidence / "meminfo-before-cycles.txt").write_text(meminfo_before, encoding="utf-8")
    tap_text("Remove glass", "Glass: removed")
    capture("removed")
    assert_texts(["Glass: removed"], "removed-state")
    tap_text("Restore glass", "Glass: shown")
    time.sleep(1.0)
    capture("restored")
    assert_texts(["Glass: shown", "Layout: Adjacent", "Backdrop scroll: 0"], "restored-state")

    for cycle in range(2):
        tap_text("Remove glass", "Glass: removed")
        tap_text("Restore glass", "Glass: shown")
        time.sleep(0.5)
    meminfo_after = shell("dumpsys", "meminfo", PACKAGE)
    (evidence / "meminfo-after-cycles.txt").write_text(meminfo_after, encoding="utf-8")
    capture("restored-after-cycles")

    width, height = map(int, re.search(r"Physical size: (\d+)x(\d+)", shell("wm", "size")).groups())
    for _ in range(3):
        if any(node.get("text") == "Scroll marker: RIN-50 container probe" for node in nodes()):
            break
        shell("input", "swipe", str(width // 2), str(int(height * 0.80)), str(width // 2), str(int(height * 0.22)), "350")
        time.sleep(1.0)
    scrolled = nodes("scrolled")
    find_node(scrolled, "Scroll marker: RIN-50 container probe")
    capture("scrolled")

    pid = shell("pidof", PACKAGE)
    logcat = run("logcat", "-d", "-t", "1200")
    (evidence / "logcat.txt").write_bytes(logcat)
    if "FATAL EXCEPTION" in logcat.decode("utf-8", errors="replace") and (not pid or PACKAGE in logcat.decode("utf-8", errors="replace")):
        raise AssertionError("Fatal exception observed in logcat")

    first, second = glass_rects(stage_bounds, density_px, "Adjacent", False)
    separated_first, separated_second = glass_rects(stage_bounds, density_px, "Separated", False)
    overlap_first, overlap_second = glass_rects(stage_bounds, density_px, "Overlap", False)
    phase_a = decode_png(evidence / "phase-a.png")
    phase_b = decode_png(evidence / "phase-b.png")
    slid = decode_png(evidence / "backdrop-slid.png")
    overlap = decode_png(evidence / "overlap.png")
    separated = decode_png(evidence / "separated.png")
    enlarged = decode_png(evidence / "enlarged.png")
    clipped = decode_png(evidence / "clipped.png")
    standalone_overlap = decode_png(evidence / "standalone-overlap.png")
    grouped_overlap = decode_png(evidence / "grouped-overlap.png")
    removed = decode_png(evidence / "removed.png")
    restored = decode_png(evidence / "restored.png")

    inside = inset_rect(first, round(12 * scale))
    outside = outside_control_rect(stage_bounds, scale)
    neck = neck_rect(first, second)
    below_clip = below_clip_rect(stage_bounds, scale)
    metrics = {
        "phaseInsideMae": region_mae(phase_a, phase_b, inside),
        "phaseOutsideMae": region_mae(phase_a, phase_b, outside),
        "slideInsideMae": region_mae(phase_b, slid, inside),
        "slideOutsideMae": region_mae(phase_b, slid, outside),
        "fusionNeckVsRemovedMae": region_mae(phase_b, removed, neck),
        "fusionNeckVsSeparatedMae": region_mae(phase_b, separated, neck),
        "separatedNeckVsRemovedMae": region_mae(separated, removed, neck),
        "clipBelowViewportMae": region_mae(phase_b, clipped, below_clip),
        "restoredGlassMae": region_mae(phase_b, restored, inside),
        "separatedInsideMae": region_mae(phase_b, separated, inset_rect(separated_first, round(12 * scale))),
        "enlargedNewAreaMae": region_mae(phase_b, enlarged, enlarged_new_area(stage_bounds, density_px)),
        "groupedVsStandaloneOverlapMae": region_mae(
            grouped_overlap, standalone_overlap, union_rect(overlap_first, overlap_second)
        ),
    }
    if api >= 33:
        if metrics["phaseInsideMae"] < 2.0:
            raise AssertionError(f"AGSL glass did not follow static backdrop phase: {metrics}")
        if metrics["slideInsideMae"] < 2.0:
            raise AssertionError(f"AGSL glass did not follow slid backdrop: {metrics}")
        if metrics["fusionNeckVsRemovedMae"] < 2.0:
            raise AssertionError(f"AGSL adjacent neck did not differ from raw backdrop: {metrics}")
        if metrics["fusionNeckVsSeparatedMae"] < 2.0:
            raise AssertionError(f"AGSL neck did not change between adjacent and separated layouts: {metrics}")
        if metrics["clipBelowViewportMae"] > 1.0:
            raise AssertionError(f"AGSL container unexpectedly followed an ancestor Compose clip: {metrics}")
        if metrics["groupedVsStandaloneOverlapMae"] < 1.0:
            raise AssertionError(f"Grouped overlap was indistinguishable from standalone overlays: {metrics}")
    else:
        # The upstream fallback is mostly opaque (it retains a small translucent base), so a
        # few percent of the phase change can leak through. Native AGSL measured ~45 here.
        if metrics["phaseInsideMae"] > 5.0 or metrics["phaseInsideMae"] > metrics["phaseOutsideMae"] * 0.1:
            raise AssertionError(f"Non-sampling fallback unexpectedly followed the background phase: {metrics}")
        if metrics["slideInsideMae"] > 5.0 or metrics["slideInsideMae"] > metrics["slideOutsideMae"] * 0.1:
            raise AssertionError(f"Fallback unexpectedly followed the slid backdrop: {metrics}")
        if metrics["fusionNeckVsRemovedMae"] > 1.0:
            raise AssertionError(f"Fallback unexpectedly fused the adjacent gap: {metrics}")
        if metrics["fusionNeckVsSeparatedMae"] > 1.0:
            raise AssertionError(f"Fallback gap changed between adjacent and separated layouts: {metrics}")
        if metrics["restoredGlassMae"] > 1.5:
            raise AssertionError(f"Restored fallback did not match its prior appearance: {metrics}")
        if metrics["clipBelowViewportMae"] < 2.0:
            raise AssertionError(f"Compose fallback was not clipped at the ancestor edge: {metrics}")
        if metrics["groupedVsStandaloneOverlapMae"] > 1.0:
            raise AssertionError(f"Fallback grouped overlap differed from standalone overlays: {metrics}")
    if metrics["restoredGlassMae"] > 1.5:
        raise AssertionError(f"Restored glass did not match its prior appearance: {metrics}")
    if metrics["enlargedNewAreaMae"] < 2.0:
        raise AssertionError(f"Enlarged member did not paint the new area: {metrics}")
    if metrics["phaseOutsideMae"] < 5.0:
        raise AssertionError(f"Backdrop phase control did not change outside the glass: {metrics}")

    run_payload = {
        "api": api,
        "release": shell("getprop", "ro.build.version.release"),
        "serial": serial,
        "fingerprint": shell("getprop", "ro.build.fingerprint"),
        "gpu": shell("getprop", "ro.hardware.egl"),
        "buildType": shell("getprop", "ro.build.type"),
        "qemu": shell("getprop", "ro.kernel.qemu"),
        "path": path,
        "container": expected_container,
        "apkSha256": local_sha,
        "installedApkSha256": installed_sha,
        "stageBoundsPx": list(stage_bounds),
        "densityPx": density_px,
        "screen": {"width": width, "height": height},
        "glassRectsPx": {"adjacentFirst": list(first), "adjacentSecond": list(second)},
        "metrics": metrics,
        "pid": pid,
    }
    (evidence / "run.json").write_text(json.dumps(run_payload, indent=2), encoding="utf-8")
    (evidence / "commands.txt").write_text(
        f"{adb} -s {serial} install -r {apk}\n"
        f"{adb} -s {serial} shell am start -W -n {PACKAGE}/.MainActivity --ez container-probe true\n",
        encoding="utf-8",
    )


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
