"""Exercise the AdaptiveGlass Showcase on one explicitly selected Android emulator."""

import argparse
import hashlib
import json
import re
import statistics
import struct
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

PACKAGE = "moe.rinn.adaptiveglass.sample.android"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: Path) -> str:
    """Compute lowercase SHA-256 hex digest of a local file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def verify_installed_apk_sha256(expected_sha: str, installed_sha: str) -> None:
    """Fail closed unless both digests are valid 64-hex SHA-256 strings and identical."""
    if not _SHA256_RE.fullmatch(expected_sha):
        raise AssertionError(f"Invalid expected APK SHA-256: {expected_sha!r}")
    if not _SHA256_RE.fullmatch(installed_sha):
        raise AssertionError(f"Missing or invalid installed APK SHA-256: {installed_sha!r}")
    if installed_sha != expected_sha:
        raise AssertionError(f"Installed APK SHA-256 mismatch: {installed_sha} != {expected_sha}")


def read_installed_apk_sha256(
    adb: str,
    serial: str,
    package: str,
    run_cmd=subprocess.run,
) -> tuple[str, str, str, str]:
    """Pull the installed APK onto the host and hash it locally; fail closed on any error."""

    def exec_adb(*args: str, timeout: int = 60):
        return run_cmd(
            [adb, "-s", serial, *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    pm_proc = exec_adb("shell", "pm", "path", package)
    if pm_proc.returncode != 0:
        raise RuntimeError(f"pm path failed on {serial}: {pm_proc.stderr.strip() or pm_proc.stdout.strip()}")
    installed_path = ""
    for line in pm_proc.stdout.splitlines():
        line = line.strip()
        if line.startswith("package:"):
            installed_path = line.removeprefix("package:").strip()
            break
    if not installed_path:
        raise RuntimeError(f"Empty pm path output for {package} on {serial}: {pm_proc.stdout!r}")

    build_type_proc = exec_adb("shell", "getprop", "ro.build.type")
    build_type = build_type_proc.stdout.strip() if build_type_proc.returncode == 0 else ""

    with tempfile.TemporaryDirectory(prefix="ag-apk-readback-") as tmp_dir:
        local_apk = Path(tmp_dir) / "installed.apk"
        readback_method = "adb-pull"
        pull_proc = exec_adb("pull", installed_path, str(local_apk), timeout=120)

        def pulled_ok(proc) -> bool:
            return proc.returncode == 0 and local_apk.is_file() and local_apk.stat().st_size > 0

        if not pulled_ok(pull_proc):
            if re.fullmatch(r"emulator-\d+", serial) and build_type == "userdebug":
                # API 24 userdebug blocks non-root shell read of /data/app/<pkg>/base.apk; elevate only on dedicated emulator.
                root_proc = exec_adb("root", timeout=30)
                exec_adb("wait-for-device", timeout=30)
                if root_proc.returncode != 0:
                    raise RuntimeError(
                        f"adb root failed on {serial} ({build_type}): {root_proc.stderr.strip() or root_proc.stdout.strip()}"
                    )
                pull_proc = exec_adb("pull", installed_path, str(local_apk), timeout=120)
                readback_method = "adb-pull-root"
            else:
                raise RuntimeError(
                    f"adb pull failed on {serial} (build_type={build_type!r}): "
                    f"{pull_proc.stderr.strip() or pull_proc.stdout.strip()}"
                )

        if not pulled_ok(pull_proc):
            raise RuntimeError(
                f"Failed to read back non-empty APK from {installed_path} on {serial} via {readback_method}: "
                f"{pull_proc.stderr.strip() or pull_proc.stdout.strip()}"
            )

        installed_sha = sha256_file(local_apk)
        if not _SHA256_RE.fullmatch(installed_sha):
            raise RuntimeError(f"Computed invalid SHA-256 for pulled APK: {installed_sha!r}")
        return installed_sha, installed_path, readback_method, build_type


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
    idx = 0
    prev = bytearray(stride)
    for _ in range(height):
        ftype = raw[idx]
        idx += 1
        scan = bytearray(raw[idx : idx + stride])
        idx += stride
        if ftype == 1:
            for i in range(bpp, stride):
                scan[i] = (scan[i] + scan[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                scan[i] = (scan[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = scan[i - bpp] if i >= bpp else 0
                scan[i] = (scan[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = scan[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                scan[i] = (scan[i] + pr) & 0xFF
        elif ftype != 0:
            raise ValueError(f"Unsupported PNG filter type {ftype}")
        rows.append(bytes(scan))
        prev = scan
    return width, height, bpp, rows


def pixel_rgb(img, x: int, y: int):
    width, height, bpp, rows = img
    x = max(0, min(width - 1, x))
    y = max(0, min(height - 1, y))
    off = x * bpp
    row = rows[y]
    return (row[off], row[off + 1], row[off + 2])


def row_distinct_rgb(img, x_center: int, y: int, half_span: int = 24) -> int:
    return len({pixel_rgb(img, x, y) for x in range(x_center - half_span, x_center + half_span + 1)})


def median_patch_rgb(img, x_center: int, y_center: int, radius: int = 3):
    rs, gs, bs = [], [], []
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            r, g, b = pixel_rgb(img, x_center + dx, y_center + dy)
            rs.append(r)
            gs.append(g)
            bs.append(b)
    return [int(statistics.median(rs)), int(statistics.median(gs)), int(statistics.median(bs))]


def verify(adb: str, serial: str, apk: Path, evidence: Path):
    def run(*args):
        result = subprocess.run([adb, "-s", serial, *args], check=True, capture_output=True)
        return result.stdout

    def shell(*args):
        return run("shell", *args).decode("utf-8", errors="replace").strip()

    def nodes(label: str):
        remote = f"/sdcard/ag-showcase-{label}.xml"
        result = ""
        for _ in range(8):
            time.sleep(0.35)
            result = shell("uiautomator", "dump", remote, "2>&1")
            if remote in result:
                xml = run("exec-out", "cat", remote)
                parsed = list(ET.fromstring(xml).iter("node"))
                if len(parsed) > 4:
                    (evidence / f"{label}.xml").write_bytes(xml)
                    return parsed
            time.sleep(0.8)
        raise RuntimeError(f"UI dump failed for {label}: {result}")

    def find_node(items, label: str):
        for node in items:
            if label in (node.get("text"), node.get("content-desc")):
                return node
        raise AssertionError(f"Missing accessibility node: {label}")

    def find_clickable(items, label: str):
        for node in items:
            if node.get("clickable") == "true":
                if label in (node.get("text"), node.get("content-desc")):
                    return node
                if any(child.get("text") == label for child in node.iter("node")):
                    return node
        return find_node(items, label)

    def has_label(items, label: str) -> bool:
        return any(label in (node.get("text"), node.get("content-desc")) for node in items)

    def bounds(node):
        return tuple(map(int, re.findall(r"\d+", node.attrib["bounds"])))

    def tap_xy(x: int, y: int):
        shell("input", "tap", str(x), str(y))

    def tap(node):
        left, top, right, bottom = bounds(node)
        tap_xy((left + right) // 2, (top + bottom) // 2)

    def capture(label: str):
        time.sleep(0.8)
        (evidence / f"{label}.png").write_bytes(run("exec-out", "screencap", "-p"))

    def assert_counts(items, m: int, g: int, i: int, b: int):
        expected = f"Material: {m} | Glass: {g} | Icon: {i} | Backdrop: {b}"
        find_node(items, expected)

    def assert_min_size(node, density: float, label: str):
        left, top, right, bottom = bounds(node)
        width = right - left
        height = bottom - top
        if width < 47.5 * density or height < 47.5 * density:
            raise AssertionError(f"{label} smaller than 48 dp: {bounds(node)} at density {density}")

    def launch():
        shell("am", "force-stop", PACKAGE)
        shell("am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity", "--ez", "showcase", "true")
        time.sleep(4)

    booted = shell("getprop", "sys.boot_completed")
    if booted != "1":
        raise RuntimeError(f"Emulator {serial} is not booted (sys.boot_completed={booted!r})")

    api = int(shell("getprop", "ro.build.version.sdk"))
    path = "AndroidAgsl" if api >= 33 else "AndroidVisualFallback"
    density_line = shell("wm", "density").splitlines()[-1]
    density_dpi = int(re.search(r"(\d+)$", density_line).group(1))
    density = density_dpi / 160.0

    evidence.mkdir(parents=True, exist_ok=True)
    shell("input", "keyevent", "KEYCODE_WAKEUP")
    shell("wm", "dismiss-keyguard")
    shell("logcat", "-c")
    run("install", "-r", str(apk.resolve()))
    launch()

    initial = nodes("initial")
    if not has_label(initial, f"{path} · light"):
        find_node(initial, f"{path} · dark")
        tap(find_clickable(initial, "Light theme"))
        initial = nodes("initial-light")

    find_node(initial, f"{path} · light")
    assert_counts(initial, 0, 0, 0, 0)

    backdrop = find_node(initial, "Showcase backdrop")
    collect = find_clickable(initial, "Collect")
    quick_add = find_clickable(initial, "Quick add")
    assert_min_size(collect, density, "Collect")
    assert_min_size(quick_add, density, "Quick add")
    initial_collect_bounds = bounds(collect)
    b_left, b_top, b_right, b_bottom = bounds(backdrop)
    x_mid = (b_left + b_right) // 2
    surface_y_compact = (b_top + b_bottom) // 2
    exposed_y = b_bottom + round(6 * density)
    button_y_compact = (initial_collect_bounds[1] + initial_collect_bounds[3]) // 2

    capture("light-scene0")
    tap(find_clickable(initial, "Next scene"))
    scene1 = nodes("light-scene1")
    find_node(scene1, "Scene: Sunset · Event: Scene -> Sunset")
    capture("light-scene1")

    tap(find_clickable(scene1, "Material action"))
    tap(find_clickable(scene1, "Collect"))
    tap(find_clickable(scene1, "Quick add"))
    after_taps = nodes("after-first-taps")
    assert_counts(after_taps, 1, 1, 1, 0)

    tap_xy(x_mid, surface_y_compact)
    after_surface = nodes("after-surface-pass")
    assert_counts(after_surface, 1, 1, 1, 1)

    tap(find_clickable(after_surface, "Step: +1"))
    stepped = nodes("step-10")
    find_node(stepped, "Step: +10")
    tap(find_clickable(stepped, "Material action"))
    tap(find_clickable(stepped, "Collect"))
    tap(find_clickable(stepped, "Quick add"))
    after_step = nodes("after-step-10")
    assert_counts(after_step, 11, 11, 11, 1)

    tap(find_clickable(after_step, "Disable controls"))
    disabled = nodes("disabled")
    for label in ("Material action", "Collect", "Quick add"):
        node = find_clickable(disabled, label)
        if node.get("enabled") != "false":
            raise AssertionError(f"Expected enabled='false' on {label}, got {node.attrib}")
    tap(find_clickable(disabled, "Material action"))
    tap(find_clickable(disabled, "Collect"))
    tap(find_clickable(disabled, "Quick add"))
    after_disabled = nodes("after-disabled-tap")
    assert_counts(after_disabled, 11, 11, 11, 1)

    tap(find_clickable(after_disabled, "Enable controls"))
    reenabled = nodes("reenabled")
    tap(find_clickable(reenabled, "Collect"))
    tap(find_clickable(reenabled, "Quick add"))
    after_reenabled = nodes("after-reenabled")
    assert_counts(after_reenabled, 11, 21, 21, 1)

    tap(find_clickable(after_reenabled, "Expand layout"))
    expanded = nodes("expanded")
    expanded_collect = find_clickable(expanded, "Collect")
    expanded_bounds = bounds(expanded_collect)
    if (expanded_bounds[2] - expanded_bounds[0]) <= (initial_collect_bounds[2] - initial_collect_bounds[0]):
        raise AssertionError(f"Collect width did not grow: {initial_collect_bounds} -> {expanded_bounds}")
    expanded_backdrop = find_node(expanded, "Showcase backdrop")
    eb_left, eb_top, eb_right, eb_bottom = bounds(expanded_backdrop)
    capture("light-expanded")

    tap(find_clickable(expanded, "Remove glass"))
    removed = nodes("removed")
    if has_label(removed, "Collect") or has_label(removed, "Quick add"):
        raise AssertionError("Glass controls still present after Remove glass")
    capture("light-removed")

    tap(find_clickable(removed, "Restore glass"))
    restored = nodes("restored")
    tap(find_clickable(restored, "Collect"))
    tap(find_clickable(restored, "Quick add"))
    surface_y_expanded = (eb_top + eb_bottom) // 2
    tap_xy((eb_left + eb_right) // 2, surface_y_expanded)
    after_restore = nodes("after-restore")
    assert_counts(after_restore, 11, 31, 31, 2)
    capture("light-restored")

    tap(find_clickable(after_restore, "Dark theme"))
    dark = nodes("dark-scene1")
    find_node(dark, f"{path} · dark")
    capture("dark-scene1")
    tap(find_clickable(dark, "Next scene"))
    dark2 = nodes("dark-scene2")
    find_node(dark2, "Scene: Forest · Event: Scene -> Forest")
    capture("dark-scene2")
    tap(find_clickable(dark2, "Collect"))
    tap(find_clickable(dark2, "Quick add"))
    dark_after = nodes("dark-after-taps")
    assert_counts(dark_after, 11, 41, 41, 2)

    crash_log = shell("logcat", "-d", "-b", "crash")
    (evidence / "crash.txt").write_text(crash_log, encoding="utf-8")
    if PACKAGE in crash_log or "moe.rinn.adaptiveglass" in crash_log:
        raise AssertionError("Process crash detected in logcat crash buffer")

    expected_sha = sha256_file(apk)
    installed_sha, installed_path, readback_method, build_type = read_installed_apk_sha256(adb, serial, PACKAGE)
    verify_installed_apk_sha256(expected_sha, installed_sha)
    (evidence / "apk.sha256").write_text(
        f"{expected_sha}  expected:{apk.name}\n{installed_sha}  installed:{installed_path} ({readback_method})\n",
        encoding="utf-8",
    )

    img_s0 = decode_png(evidence / "light-scene0.png")
    img_s1 = decode_png(evidence / "light-scene1.png")
    img_rm = decode_png(evidence / "light-removed.png")
    img_d1 = decode_png(evidence / "dark-scene1.png")
    sample_x = x_mid + round(10 * density)

    measurements = {
        "lightScene0": {
            "surfaceRowDistinctRgb": row_distinct_rgb(img_s0, x_mid, surface_y_compact),
            "buttonRowDistinctRgb": row_distinct_rgb(img_s0, x_mid, button_y_compact),
            "exposedStripeDistinctRgb": row_distinct_rgb(img_s0, x_mid, exposed_y),
            "surfaceMedianRgb": median_patch_rgb(img_s0, sample_x, surface_y_compact),
        },
        "lightScene1": {
            "surfaceRowDistinctRgb": row_distinct_rgb(img_s1, x_mid, surface_y_compact),
            "surfaceMedianRgb": median_patch_rgb(img_s1, sample_x, surface_y_compact),
        },
        "lightRemoved": {
            "surfaceLocationDistinctRgb": row_distinct_rgb(img_rm, (eb_left + eb_right) // 2, surface_y_expanded),
        },
        "darkScene1": {
            "surfaceRowDistinctRgb": row_distinct_rgb(img_d1, (eb_left + eb_right) // 2, surface_y_expanded),
            "surfaceMedianRgb": median_patch_rgb(img_d1, ((eb_left + eb_right) // 2) + round(10 * density), surface_y_expanded),
        },
    }

    summary = {
        "api": api,
        "serial": serial,
        "avdName": shell("getprop", "ro.boot.qemu.avd_name") or shell("getprop", "ro.kernel.qemu.avd_name"),
        "buildType": build_type,
        "fingerprint": shell("getprop", "ro.build.fingerprint"),
        "gpu": shell("getprop", "ro.hardware.egl"),
        "density": density_line,
        "path": path,
        "apkSha256": expected_sha,
        "installedApkSha256": installed_sha,
        "installedApkPath": installed_path,
        "installedApkReadbackMethod": readback_method,
        "backdropBoundsCompactPx": list(bounds(backdrop)),
        "collectBoundsCompactPx": list(initial_collect_bounds),
        "collectBoundsExpandedPx": list(expanded_bounds),
        "measurements": measurements,
    }
    (evidence / "run.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"PASS Showcase API {api} ({path}): surfaceDistinct={measurements['lightScene0']['surfaceRowDistinctRgb']} removedDistinct={measurements['lightRemoved']['surfaceLocationDistinctRgb']}")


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
