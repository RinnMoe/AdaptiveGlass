"""Verify AdaptiveGlass H-01 contrast and H-02 AGSL first-frame behavior on an isolated Android emulator."""

import argparse
import hashlib
import json
import math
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
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def verify_installed_apk_sha256(expected_sha: str, installed_sha: str) -> None:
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
    adb_port: int | None = None,
    run_cmd=subprocess.run,
) -> tuple[str, str, str, str]:
    prefix = [adb] + (["-P", str(adb_port)] if adb_port else []) + ["-s", serial]

    def exec_adb(*args: str, timeout: int = 60):
        return run_cmd([*prefix, *args], check=False, capture_output=True, text=True, timeout=timeout)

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
                root_proc = exec_adb("root", timeout=30)
                exec_adb("wait-for-device", timeout=30)
                if root_proc.returncode != 0:
                    raise RuntimeError(f"adb root failed on {serial}: {root_proc.stderr.strip() or root_proc.stdout.strip()}")
                pull_proc = exec_adb("pull", installed_path, str(local_apk), timeout=120)
                readback_method = "adb-pull-root"
            else:
                raise RuntimeError(f"adb pull failed on {serial}: {pull_proc.stderr.strip() or pull_proc.stdout.strip()}")

        if not pulled_ok(pull_proc):
            raise RuntimeError(f"Failed to read back non-empty APK from {installed_path} on {serial}")
        return sha256_file(local_apk), installed_path, readback_method, build_type


def decode_png_bytes(data: bytes):
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "Invalid PNG signature"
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


def decode_png(path: Path):
    return decode_png_bytes(path.read_bytes())


def pixel_rgb(img, x: int, y: int) -> tuple[int, int, int]:
    width, height, bpp, rows = img
    x = max(0, min(width - 1, x))
    y = max(0, min(height - 1, y))
    off = x * bpp
    row = rows[y]
    return (row[off], row[off + 1], row[off + 2])


def srgb_channel_to_linear(c_255: float) -> float:
    c = c_255 / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple[float, float, float]) -> float:
    return (
        0.2126 * srgb_channel_to_linear(rgb[0])
        + 0.7152 * srgb_channel_to_linear(rgb[1])
        + 0.0722 * srgb_channel_to_linear(rgb[2])
    )


def wcag_contrast(l1: float, l2: float) -> float:
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def rgb_contrast(rgb1: tuple[float, float, float], rgb2: tuple[float, float, float]) -> float:
    return wcag_contrast(relative_luminance(rgb1), relative_luminance(rgb2))


def hex_to_rgb(argb_hex: str) -> tuple[int, int, int]:
    val = int(argb_hex.lstrip("#"), 16)
    return ((val >> 16) & 0xFF, (val >> 8) & 0xFF, val & 0xFF)


def crop_pixels(img, rect: tuple[int, int, int, int]) -> list[tuple[int, int, int]]:
    l, t, r, b = rect
    pixels = []
    for y in range(t, b):
        for x in range(l, r):
            pixels.append(pixel_rgb(img, x, y))
    return pixels


def region_mae(img_a, img_b, rect: tuple[int, int, int, int]) -> float:
    l, t, r, b = rect
    total = 0.0
    count = 0
    for y in range(t, b):
        for x in range(l, r):
            ra, ga, ba = pixel_rgb(img_a, x, y)
            rb, gb, bb = pixel_rgb(img_b, x, y)
            total += abs(ra - rb) + abs(ga - gb) + abs(ba - bb)
            count += 3
    return total / max(1, count)


def measure_extrema_proxy(img, rect: tuple[int, int, int, int], box_w: int = 71, box_h: int = 31) -> dict:
    """Replicate U4's centered bounding-box luminance extrema proxy for direct before/after comparison."""
    l, t, r, b = rect
    cx, cy = (l + r) // 2, (t + b) // 2
    sub = (
        max(l, cx - box_w // 2),
        max(t, cy - box_h // 2),
        min(r, cx + (box_w + 1) // 2),
        min(b, cy + (box_h + 1) // 2),
    )
    lums = [relative_luminance(rgb) for rgb in crop_pixels(img, sub)]
    l_min, l_max = min(lums), max(lums)
    return {
        "luminanceMin": round(l_min, 4),
        "luminanceMax": round(l_max, 4),
        "contrastBound": round(wcag_contrast(l_max, l_min), 2),
    }


def measure_glyph_vs_interior(img, rect: tuple[int, int, int, int]) -> dict:
    """
    Estimate foreground glyph core vs adjacent button interior contrast from screenshot pixels.

    Note: This is a screenshot pixel segmentation metric (excluding edge/rim pixels and selecting
    innermost contrasting glyph core vs upper/lower interior fill band), not a full assistive-tech audit.
    """
    l, t, r, b = rect
    w = r - l
    h = b - t
    # Upper and lower interior fill strips inside the pill, away from rounded ends and label/icon center
    bg_samples: list[tuple[int, int, int]] = []
    strip_x0 = l + max(4, int(w * 0.25))
    strip_x1 = r - max(4, int(w * 0.25))
    for y_frac in (0.18, 0.22, 0.78, 0.82):
        yy = min(b - 1, max(t, t + int(round(h * y_frac))))
        for xx in range(strip_x0, strip_x1):
            bg_samples.append(pixel_rgb(img, xx, yy))
    bg_median = (
        int(statistics.median(p[0] for p in bg_samples)),
        int(statistics.median(p[1] for p in bg_samples)),
        int(statistics.median(p[2] for p in bg_samples)),
    )
    bg_lum = relative_luminance(bg_median)

    # Center glyph region (excludes top/bottom specular rims and left/right caps)
    core_rect = (
        l + max(2, int(w * 0.22)),
        t + max(2, int(h * 0.28)),
        r - max(2, int(w * 0.22)),
        b - max(2, int(h * 0.28)),
    )
    core_pixels = crop_pixels(img, core_rect)
    # Rank pixels by perceptual distance from interior background luminance
    scored = sorted(
        core_pixels,
        key=lambda p: abs(relative_luminance(p) - bg_lum),
        reverse=True,
    )
    # Take the top 4% most contrasting pixels (or >= 12 pixels) as glyph stroke core, avoiding AA fringe
    k = max(12, min(len(scored), max(12, len(scored) // 25)))
    fg_candidates = scored[:k]
    fg_median = (
        int(statistics.median(p[0] for p in fg_candidates)),
        int(statistics.median(p[1] for p in fg_candidates)),
        int(statistics.median(p[2] for p in fg_candidates)),
    )
    fg_lum = relative_luminance(fg_median)

    # Also measure against every pixel in bg_samples (25th/75th percentile worst adjacent interior)
    bg_lums = sorted(relative_luminance(p) for p in bg_samples)
    bg_closest_lum = min(bg_lums, key=lambda bl: wcag_contrast(fg_lum, bl))
    return {
        "bgMedianRgb": list(bg_median),
        "fgCoreMedianRgb": list(fg_median),
        "bgLuminance": round(bg_lum, 4),
        "fgLuminance": round(fg_lum, 4),
        "contrastMedian": round(wcag_contrast(fg_lum, bg_lum), 2),
        "contrastConservativeAdjacent": round(wcag_contrast(fg_lum, bg_closest_lum), 2),
    }


def parse_agprobe_lines(log_text: str) -> tuple[list[dict], dict[str, tuple[int, int, int, int]]]:
    states = []
    rects: dict[str, tuple[int, int, int, int]] = {}
    for line in log_text.splitlines():
        if "AGProbe" not in line:
            continue
        m_state = re.search(r"t=(\d+)\s+state\s+(.*)$", line)
        if m_state:
            kv = dict(item.split("=", 1) for item in m_state.group(2).split() if "=" in item)
            kv["tNs"] = m_state.group(1)
            states.append(kv)
        m_rect = re.search(r"t=(\d+)\s+rect\s+(\S+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)", line)
        if m_rect:
            rects[m_rect.group(2)] = tuple(int(m_rect.group(i)) for i in range(3, 7))
    return states, rects


def parse_gfxinfo_summary(gfx_text: str) -> dict:
    summary: dict = {}
    patterns = {
        "totalFrames": r"Total frames rendered:\s*(\d+)",
        "jankyFrames": r"Janky frames:\s*(\d+)",
        "p50Ms": r"50th percentile:\s*(\d+)ms",
        "p90Ms": r"90th percentile:\s*(\d+)ms",
        "p95Ms": r"95th percentile:\s*(\d+)ms",
        "p99Ms": r"99th percentile:\s*(\d+)ms",
    }
    for key, pat in patterns.items():
        m = re.search(pat, gfx_text)
        if m:
            summary[key] = int(m.group(1))
    prolog = "---PROFILEDATA---"
    parts = gfx_text.split(prolog)
    if len(parts) >= 3:
        rows = [
            ln for ln in parts[1].splitlines()
            if ln.strip() and not ln.startswith("Flags,")
        ]
        summary["framestatsRows"] = len(rows)
    else:
        summary["framestatsRows"] = 0
    return summary


def scan_art_trace_symbols(
    trace_bytes: bytes,
    symbols: tuple[str, ...] = ("createGlassRenderEffect", "RuntimeShader", "RenderEffect"),
) -> dict:
    text_lossy = trace_bytes.decode("utf-8", errors="ignore")
    hits = {sym: text_lossy.count(sym) for sym in symbols}
    return {
        "traceBytes": len(trace_bytes),
        "magicOk": trace_bytes[:4] == b"SLOW",
        "hits": hits,
    }


def verify(
    adb: str,
    serial: str,
    apk: Path,
    evidence: Path,
    expected_avd: str | None = None,
    adb_port: int | None = None,
    cold_runs: int = 10,
    skip_install: bool = False,
):
    prefix = [adb] + (["-P", str(adb_port)] if adb_port else []) + ["-s", serial]

    def run(*args: str, timeout: int = 60, check: bool = True):
        return subprocess.run([*prefix, *args], check=check, capture_output=True, timeout=timeout)

    def shell(*args: str, timeout: int = 40) -> str:
        return run("shell", *args, timeout=timeout).stdout.decode("utf-8", errors="replace").strip()

    def avd_name() -> str:
        out = run("emu", "avd", "name", timeout=15).stdout.decode("utf-8", errors="replace")
        return out.splitlines()[0].strip() if out.splitlines() else ""

    def screencap(path: Path) -> bytes:
        raw = run("exec-out", "screencap", "-p", timeout=25).stdout
        path.write_bytes(raw)
        return raw

    def dump_logcat() -> str:
        return shell("logcat", "-d", "-v", "threadtime", "-s", "AGProbe:I", "ActivityTaskManager:I", "OpenGLRenderer:W", "HWUI:W", "AndroidRuntime:E", timeout=30)

    def tap_rect(rect: tuple[int, int, int, int], wait_s: float = 0.7):
        l, t, r, b = rect
        shell("input", "tap", str((l + r) // 2), str((t + b) // 2))
        time.sleep(wait_s)

    def ui_dump(label: str):
        remote = f"/sdcard/ag-hard-{label}.xml"
        for _ in range(6):
            res = shell("uiautomator", "dump", remote, "2>&1")
            if remote in res:
                xml = run("exec-out", "cat", remote).stdout
                parsed = list(ET.fromstring(xml).iter("node"))
                if len(parsed) > 4:
                    (evidence / f"{label}.xml").write_bytes(xml)
                    return parsed
            time.sleep(0.5)
        raise RuntimeError(f"uiautomator dump failed for {label}")

    def wait_for_probe_ready(theme: str, bg: str, timeout_s: float = 12.0):
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            log_txt = dump_logcat()
            states, rects = parse_agprobe_lines(log_txt)
            if (
                states
                and states[-1].get("theme") == theme
                and states[-1].get("bg") == bg
                and "firstFrameNanos=" in log_txt
                and "surface" in rects
                and "btnEnable" in rects
            ):
                time.sleep(0.4)
                return states, rects
            time.sleep(0.25)
        raise RuntimeError(f"Timed out waiting for AGProbe ready ({theme}/{bg}): {dump_logcat()}")

    def tap_and_wait_state(rect: tuple[int, int, int, int], pred, desc: str, timeout_s: float = 6.0):
        tap_rect(rect, wait_s=0.2)
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            states, rects = parse_agprobe_lines(dump_logcat())
            if states and pred(states[-1]):
                time.sleep(0.35)
                return states, rects
            time.sleep(0.2)
        raise AssertionError(f"Timed out waiting for state '{desc}': {dump_logcat()[-1000:]}")

    def start_probe(theme: str, bg: str, clear_data: bool = False):
        shell("am", "force-stop", PACKAGE)
        if clear_data:
            shell("pm", "clear", PACKAGE)
        shell("logcat", "-c")
        t0 = time.monotonic()
        shell(
            "am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity",
            "--ez", "hardening-probe", "true",
            "--es", "hardening-theme", theme,
            "--es", "hardening-bg", bg,
            timeout=45,
        )
        return t0

    def start_probe_nowait(theme: str, bg: str, clear_data: bool = False):
        shell("am", "force-stop", PACKAGE)
        if clear_data:
            shell("pm", "clear", PACKAGE)
        shell("logcat", "-c")
        t0 = time.monotonic()
        shell(
            "am", "start", "-n", f"{PACKAGE}/.MainActivity",
            "--ez", "hardening-probe", "true",
            "--es", "hardening-theme", theme,
            "--es", "hardening-bg", bg,
            timeout=20,
        )
        return t0

    actual_avd = avd_name()
    if expected_avd and actual_avd != expected_avd:
        raise AssertionError(f"Expected AVD {expected_avd!r} on {serial}, got {actual_avd!r}")

    booted = shell("getprop", "sys.boot_completed")
    if booted != "1":
        raise RuntimeError(f"Emulator {serial} not booted: {booted!r}")

    api = int(shell("getprop", "ro.build.version.sdk"))
    expected_material = "AndroidAgsl" if api >= 33 else "AndroidVisualFallback"
    evidence.mkdir(parents=True, exist_ok=True)
    shell("input", "keyevent", "KEYCODE_WAKEUP")
    shell("wm", "dismiss-keyguard")

    if not skip_install:
        run("install", "-r", str(apk.resolve()), timeout=150)

    expected_sha = sha256_file(apk)
    installed_sha, installed_path, readback_method, build_type = read_installed_apk_sha256(
        adb, serial, PACKAGE, adb_port=adb_port
    )
    verify_installed_apk_sha256(expected_sha, installed_sha)

    # 1. Capture Host=None reference for panel/button presence check
    start_probe("default-light", "stripes", clear_data=False)
    states, rects = wait_for_probe_ready("default-light", "stripes")
    tap_and_wait_state(rects["btnHost"], lambda s: s.get("host") == "None", "host=None")
    none_light_png = evidence / "ref-none-light-stripes.png"
    none_light_img = decode_png_bytes(screencap(none_light_png))

    # Collect H-01 Contrast Matrix
    contrast_matrix = []
    themes = ["default-light", "default-dark", "pastel-dark", "deep-light"]
    backdrops = ["stripes", "solid-light", "solid-dark", "mid-gradient"]

    for theme_key in themes:
        for bg_key in backdrops:
            start_probe(theme_key, bg_key, clear_data=False)
            states, rects = wait_for_probe_ready(theme_key, bg_key)
            st = states[-1]
            assert st["actual"] == expected_material, f"Expected {expected_material}, got {st}"
            png_path = evidence / f"h01-{theme_key}-{bg_key}.png"
            img = decode_png_bytes(screencap(png_path))

            p_rgb = hex_to_rgb(st["primary"])
            op_rgb = hex_to_rgb(st["onPrimary"])
            os_rgb = hex_to_rgb(st["onSurface"])

            count_rect = rects["count"]
            drop_rect = rects["drop"]
            icon_rect = rects["icon"]
            ref_rect = rects["btnRef"]

            entry = {
                "theme": theme_key,
                "backdrop": bg_key,
                "enabled": True,
                "material": st["actual"],
                "theoreticalOnPrimaryVsPrimary": round(rgb_contrast(op_rgb, p_rgb), 2),
                "theoreticalOnSurfaceVsPrimary": round(rgb_contrast(os_rgb, p_rgb), 2),
                "countExtremaProxy": measure_extrema_proxy(img, count_rect),
                "countGlyphVsInterior": measure_glyph_vs_interior(img, count_rect),
                "dropGlyphVsInterior": measure_glyph_vs_interior(img, drop_rect),
                "iconGlyphVsInterior": measure_glyph_vs_interior(img, icon_rect),
                "m3RefGlyphVsInterior": measure_glyph_vs_interior(img, ref_rect),
            }
            contrast_matrix.append(entry)

        # Disabled state check on last backdrop (mid-gradient) and stripes
        start_probe(theme_key, "stripes", clear_data=False)
        _, rects = wait_for_probe_ready(theme_key, "stripes")
        dis_states, dis_rects = tap_and_wait_state(
            rects["btnEnable"], lambda s: s.get("enabled") == "false", "enabled=false"
        )
        dis_png = evidence / f"h01-{theme_key}-stripes-disabled.png"
        dis_img = decode_png_bytes(screencap(dis_png))
        contrast_matrix.append({
            "theme": theme_key,
            "backdrop": "stripes",
            "enabled": False,
            "material": dis_states[-1]["actual"],
            "countExtremaProxy": measure_extrema_proxy(dis_img, dis_rects["count"]),
            "countGlyphVsInterior": measure_glyph_vs_interior(dis_img, dis_rects["count"]),
            "dropGlyphVsInterior": measure_glyph_vs_interior(dis_img, dis_rects["drop"]),
            "iconGlyphVsInterior": measure_glyph_vs_interior(dis_img, dis_rects["icon"]),
            "m3RefGlyphVsInterior": measure_glyph_vs_interior(dis_img, dis_rects["btnRef"]),
        })

    # Verify interaction + semantics + recreate
    start_probe("pastel-dark", "stripes", clear_data=False)
    _, rects = wait_for_probe_ready("pastel-dark", "stripes")
    nodes_active = ui_dump("active")
    tap_and_wait_state(rects["count"], lambda s: s.get("counts", "").startswith("1/"), "count=1")
    tap_and_wait_state(rects["drop"], lambda s: s.get("counts", "").startswith("1/1/"), "drop=1")
    tap_and_wait_state(rects["icon"], lambda s: s.get("counts", "").startswith("1/1/1/"), "icon=1")
    st_after_taps, _ = tap_and_wait_state(rects["btnRef"], lambda s: s.get("counts") == "1/1/1/1", "ref=1")

    tap_and_wait_state(rects["btnEnable"], lambda s: s.get("enabled") == "false", "disabled")
    nodes_disabled = ui_dump("disabled")
    tap_rect(rects["count"], wait_s=0.4)
    tap_rect(rects["icon"], wait_s=0.4)
    st_after_disabled, _ = parse_agprobe_lines(dump_logcat())
    assert st_after_disabled[-1]["enabled"] == "false" and st_after_disabled[-1]["counts"] == st_after_taps[-1]["counts"]

    # Recreate check (also capture frames right after recreate)
    shell("logcat", "-c")
    t_rec = time.monotonic()
    tap_rect(rects["btnRecreate"], wait_s=0.1)
    rec_frames = []
    rec_saw_missing = False
    rec_visible_ms = None
    for s_i in range(25):
        elapsed_ms = round((time.monotonic() - t_rec) * 1000.0, 1)
        f_bytes = run("exec-out", "screencap", "-p", timeout=25).stdout
        f_img = decode_png_bytes(f_bytes)
        r_log = dump_logcat()
        r_states, _ = parse_agprobe_lines(r_log)
        restored_ok = "host created restored=true" in r_log
        p_mae = round(region_mae(f_img, none_light_img, (
            rects["surface"][0] + 16, rects["surface"][1] + 12, rects["surface"][2] - 16, rects["surface"][3] - 12
        )), 2)
        if restored_ok and r_states and p_mae < 8.0:
            rec_saw_missing = True
        if restored_ok and r_states and p_mae >= 8.0 and rec_visible_ms is None:
            rec_visible_ms = elapsed_ms
        rec_frames.append({"step": s_i, "tMs": elapsed_ms, "restored": restored_ok, "panelMaeVsNone": p_mae})
        if rec_visible_ms is not None and s_i >= 3:
            (evidence / "h02-recreate-settled.png").write_bytes(f_bytes)
            break
        time.sleep(0.15)
    recreate_log = dump_logcat()
    assert "host created restored=true" in recreate_log and "disposed" in recreate_log, "Missing recreate/dispose logs"

    # Activity back + re-entry without force-stop (API 24 finishes -> destroyed; API 31+ moves task to back -> stopped)
    shell("logcat", "-c")
    shell("input", "keyevent", "KEYCODE_BACK")
    back_deadline = time.monotonic() + 5.0
    back_event = None
    while time.monotonic() < back_deadline:
        back_log = dump_logcat()
        if "host destroyed" in back_log:
            back_event = "destroyed"
            break
        if "host stopped" in back_log:
            back_event = "stopped"
            break
        time.sleep(0.15)
    assert back_event is not None, "Missing host stopped/destroyed log after KEYCODE_BACK"
    shell("logcat", "-c")
    t_reentry = time.monotonic()
    shell(
        "am", "start", "-n", f"{PACKAGE}/.MainActivity",
        "--ez", "hardening-probe", "true",
        "--es", "hardening-theme", "default-light",
        "--es", "hardening-bg", "stripes",
        timeout=20,
    )
    reentry_frames = []
    reentry_visible_ms = None
    reentry_saw_missing = False
    for s_i in range(30):
        elapsed_ms = round((time.monotonic() - t_reentry) * 1000.0, 1)
        f_bytes = run("exec-out", "screencap", "-p", timeout=25).stdout
        f_img = decode_png_bytes(f_bytes)
        e_log = dump_logcat()
        e_states, _ = parse_agprobe_lines(e_log)
        e_ready = (
            bool(e_states and e_states[-1].get("actual") == expected_material)
            if back_event == "destroyed"
            else ("host started" in e_log or bool(e_states and e_states[-1].get("actual") == expected_material))
        )
        p_mae = round(region_mae(f_img, none_light_img, (
            rects["surface"][0] + 16, rects["surface"][1] + 12, rects["surface"][2] - 16, rects["surface"][3] - 12
        )), 2)
        if e_ready and p_mae < 8.0:
            reentry_saw_missing = True
            (evidence / f"h02-reentry-missing-{s_i:02d}.png").write_bytes(f_bytes)
        if e_ready and p_mae >= 8.0 and reentry_visible_ms is None:
            reentry_visible_ms = elapsed_ms
        reentry_frames.append({"step": s_i, "tMs": elapsed_ms, "enumReady": e_ready, "panelMaeVsNone": p_mae})
        if reentry_visible_ms is not None and s_i >= 3:
            (evidence / "h02-reentry-settled.png").write_bytes(f_bytes)
            break
        time.sleep(0.15)

    # 2. H-02 First-frame independent cold starts (API 33 & API 35, and baseline on 24/32)
    surface_rect = rects["surface"]
    inset_surface = (
        surface_rect[0] + 16,
        surface_rect[1] + 12,
        surface_rect[2] - 16,
        surface_rect[3] - 12,
    )
    count_rect = rects["count"]
    inset_count = (
        count_rect[0] + 20,
        count_rect[1] + 12,
        count_rect[2] - 20,
        count_rect[3] - 12,
    )

    cold_start_samples = []
    if api >= 33 or cold_runs > 0:
        for run_idx in range(cold_runs):
            clear_cache = run_idx < (cold_runs // 2)
            t0 = start_probe_nowait("default-light", "stripes", clear_data=clear_cache)
            frames = []
            saw_agsl_enum_without_panel = False
            first_probe_state_ms = None
            first_visible_panel_ms = None
            first_visible_button_ms = None
            deadline = t0 + 14.0
            step_i = 0
            while time.monotonic() < deadline:
                elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
                frame_bytes = run("exec-out", "screencap", "-p", timeout=25).stdout
                img = decode_png_bytes(frame_bytes)
                log_now = dump_logcat()
                st_now, _ = parse_agprobe_lines(log_now)
                enum_ready = bool(st_now and st_now[-1].get("actual") == expected_material)
                if enum_ready and first_probe_state_ms is None:
                    first_probe_state_ms = elapsed_ms

                # Check whether HardeningProbe is on screen (check title/state area or surface vs Host=None reference)
                p_mae = round(region_mae(img, none_light_img, inset_surface), 2)
                c_mae = round(region_mae(img, none_light_img, inset_count), 2)
                # Panel drawn when MAE vs Host=None backdrop > 8.0 and backdrop itself has settled
                panel_visible = p_mae >= 8.0
                button_visible = c_mae >= 8.0

                if enum_ready and not panel_visible:
                    # Also confirm the backdrop canvas is actually on screen (not still launcher/splash)
                    canvas_rect = rects["canvas"]
                    canvas_edge = (canvas_rect[0] + 4, canvas_rect[1] + 4, canvas_rect[0] + 40, canvas_rect[1] + 40)
                    canvas_mae_vs_none = region_mae(img, none_light_img, canvas_edge)
                    if canvas_mae_vs_none < 5.0:
                        saw_agsl_enum_without_panel = True
                        (evidence / f"h02-run{run_idx:02d}-enum-no-panel-{step_i:02d}.png").write_bytes(frame_bytes)

                if enum_ready and panel_visible and first_visible_panel_ms is None:
                    first_visible_panel_ms = elapsed_ms
                if enum_ready and button_visible and first_visible_button_ms is None:
                    first_visible_button_ms = elapsed_ms

                frames.append({
                    "step": step_i,
                    "tMs": elapsed_ms,
                    "enumReady": enum_ready,
                    "panelMaeVsNone": p_mae,
                    "countMaeVsNone": c_mae,
                    "panelVisible": panel_visible,
                    "buttonVisible": button_visible,
                })
                step_i += 1
                if first_visible_panel_ms is not None and first_visible_button_ms is not None and step_i >= 3:
                    # Capture one more settled frame and stop
                    (evidence / f"h02-run{run_idx:02d}-settled.png").write_bytes(frame_bytes)
                    break
                time.sleep(0.15)

            final_log = dump_logcat()
            davey = [ln for ln in final_log.splitlines() if "Davey" in ln]
            if run_idx == 0:
                gfx_raw = shell("dumpsys", "gfxinfo", PACKAGE, "framestats", timeout=30)
                (evidence / "gfxinfo-cold.txt").write_text(gfx_raw, encoding="utf-8")
            cold_start_samples.append({
                "run": run_idx,
                "mode": "cold-pm-clear" if clear_cache else "cold-force-stop",
                "firstProbeStateMs": first_probe_state_ms,
                "firstVisiblePanelMs": first_visible_panel_ms,
                "firstVisibleButtonMs": first_visible_button_ms,
                "sawEnumReadyWithoutPanel": saw_agsl_enum_without_panel,
                "daveyLines": davey,
                "frames": frames,
            })

    gfx_cold_summary = {}
    gfx_cold_path = evidence / "gfxinfo-cold.txt"
    if gfx_cold_path.exists():
        gfx_cold_summary = parse_gfxinfo_summary(gfx_cold_path.read_text(encoding="utf-8"))

    # Capture ART method trace across cold startup & first-frame AGSL shader creation (API >= 33)
    creation_trace_summary = None
    if api >= 33:
        remote_trace = "/data/local/tmp/ag-creation.trace"
        local_trace = evidence / "ag-creation.trace"
        shell("am", "force-stop", PACKAGE)
        shell("rm", "-f", remote_trace)
        shell("logcat", "-c")
        shell(
            "am", "start",
            "--start-profiler", remote_trace,
            "--streaming",
            "-n", f"{PACKAGE}/.MainActivity",
            "--ez", "hardening-probe", "true",
            "--es", "hardening-theme", "default-light",
            "--es", "hardening-bg", "stripes",
            timeout=25,
        )
        wait_for_probe_ready("default-light", "stripes")
        shell("am", "profile", "stop", PACKAGE, timeout=20)
        trace_deadline = time.monotonic() + 15.0
        prev_size = -1
        while time.monotonic() < trace_deadline:
            time.sleep(0.75)
            stat_res = run("shell", "stat", "-c", "%s", remote_trace, timeout=15, check=False)
            stat_out = stat_res.stdout.decode("utf-8", errors="replace").strip()
            if stat_res.returncode == 0 and stat_out.isdigit():
                cur_size = int(stat_out)
                if cur_size > 0 and cur_size == prev_size:
                    break
                prev_size = cur_size
        pull_ok = False
        last_pull_err = ""
        for _ in range(6):
            pull_res = run("pull", remote_trace, str(local_trace), timeout=45, check=False)
            if pull_res.returncode == 0:
                pull_ok = True
                break
            last_pull_err = pull_res.stderr.decode("utf-8", errors="replace")
            time.sleep(1.5)
        assert pull_ok, f"Failed to pull ART trace {remote_trace}: {last_pull_err}"
        creation_trace_summary = scan_art_trace_symbols(local_trace.read_bytes())

    summary = {
        "api": api,
        "serial": serial,
        "avdName": actual_avd,
        "buildType": build_type,
        "fingerprint": shell("getprop", "ro.build.fingerprint"),
        "gles": shell("dumpsys SurfaceFlinger | grep GLES"),
        "apkSha256": expected_sha,
        "installedApkSha256": installed_sha,
        "installedApkPath": installed_path,
        "installedApkReadbackMethod": readback_method,
        "expectedMaterial": expected_material,
        "rects": {k: list(v) for k, v in rects.items()},
        "contrastMatrix": contrast_matrix,
        "coldStartRuns": cold_runs,
        "coldStartSamples": cold_start_samples,
        "coldRun0Gfxinfo": gfx_cold_summary,
        "creationTrace": creation_trace_summary,
        "recreateSample": {
            "visibleMs": rec_visible_ms,
            "sawMissing": rec_saw_missing,
            "frames": rec_frames,
        },
        "reentrySample": {
            "backLifecycleEvent": back_event,
            "visibleMs": reentry_visible_ms,
            "sawMissing": reentry_saw_missing,
            "frames": reentry_frames,
        },
    }
    (evidence / "hardening-run.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"DONE API {api} ({expected_material}): {len(contrast_matrix)} contrast cases, {len(cold_start_samples)} cold starts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--adb-port", type=int, default=None)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--expected-avd", default=None)
    parser.add_argument("--cold-runs", type=int, default=10)
    parser.add_argument("--skip-install", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"emulator-\d+", args.serial):
        parser.error("select a dedicated Android emulator")
    verify(
        args.adb,
        args.serial,
        args.apk,
        args.evidence,
        expected_avd=args.expected_avd,
        adb_port=args.adb_port,
        cold_runs=args.cold_runs,
        skip_install=args.skip_install,
    )
