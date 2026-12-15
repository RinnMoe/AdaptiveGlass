"""Verify AdaptiveGlass H-01 contrast and H-02 AGSL first-frame behavior on an isolated Android emulator."""

import argparse
import importlib.util
import json
import math
import os
import re
import statistics
import struct
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

PACKAGE = "moe.rinn.adaptiveglass.sample.android"

# Reuse APK hashing/readback helpers from verify-showcase-emulator.py without modifying it;
# only inject ANDROID_ADB_SERVER_PORT when an isolated ADB port is requested.
_SHOWCASE_PATH = Path(__file__).with_name("verify-showcase-emulator.py")
_SHOWCASE_SPEC = importlib.util.spec_from_file_location("_verify_showcase_emulator", _SHOWCASE_PATH)
assert _SHOWCASE_SPEC is not None and _SHOWCASE_SPEC.loader is not None
_SHOWCASE_MOD = importlib.util.module_from_spec(_SHOWCASE_SPEC)
_SHOWCASE_SPEC.loader.exec_module(_SHOWCASE_MOD)

sha256_file = _SHOWCASE_MOD.sha256_file
verify_installed_apk_sha256 = _SHOWCASE_MOD.verify_installed_apk_sha256


def read_installed_apk_sha256(
    adb: str,
    serial: str,
    package: str,
    adb_port: int | None = None,
    run_cmd=subprocess.run,
) -> tuple[str, str, str, str]:
    def _run_scoped(cmd, **kwargs):
        if adb_port is not None:
            env = dict(kwargs.pop("env", None) or os.environ)
            env["ANDROID_ADB_SERVER_PORT"] = str(adb_port)
            kwargs["env"] = env
        return run_cmd(cmd, **kwargs)

    return _SHOWCASE_MOD.read_installed_apk_sha256(adb, serial, package, run_cmd=_run_scoped)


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


def _rects_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int], pad: int = 4) -> bool:
    return not (
        a[2] <= b[0] - pad
        or a[0] >= b[2] + pad
        or a[3] <= b[1] - pad
        or a[1] >= b[3] + pad
    )


def compute_backdrop_check_patches(rects: dict) -> list[tuple[int, int, int, int]]:
    """Return unobstructed canvas corner patches strictly outside all glass component bounds."""
    cl, ct, cr, cb = rects["canvas"]
    pw = max(12, min(48, (cr - cl) // 10))
    ph = max(12, min(40, (cb - ct) // 8))
    candidates = [
        (cl + 8, ct + 8, cl + 8 + pw, ct + 8 + ph),
        (cr - 8 - pw, ct + 8, cr - 8, ct + 8 + ph),
        (cl + 8, cb - 8 - ph, cl + 8 + pw, cb - 8),
        (cr - 8 - pw, cb - 8 - ph, cr - 8, cb - 8),
    ]
    occluders = [rects[k] for k in ("surface", "count", "drop", "icon") if k in rects]
    patches = [
        p for p in candidates
        if p[2] > p[0] and p[3] > p[1] and not any(_rects_overlap(p, occ) for occ in occluders)
    ]
    if len(patches) < 2:
        raise ValueError(f"Insufficient unobstructed backdrop corner patches inside {rects['canvas']}: {patches}")
    return patches


def _inset_rect(rect: tuple[int, int, int, int], dx: int, dy: int) -> tuple[int, int, int, int]:
    l, t, r, b = rect
    if (r - l) <= dx * 2 or (b - t) <= dy * 2:
        return rect
    return (l + dx, t + dy, r - dx, b - dy)


def _state_matches_identity(state: dict | None, expected_identity: dict) -> bool:
    if not state:
        return False
    return (
        state.get("host") == expected_identity["host"]
        and state.get("theme") == expected_identity["theme"]
        and state.get("bg") == expected_identity["bg"]
        and state.get("actual") == expected_identity["actual"]
    )


def evaluate_sampled_frame(
    img,
    none_ref_img,
    current_rects: dict,
    expected_identity: dict,
    state_before: dict | None,
    state_after: dict | None,
    focus_before_ok: bool,
    focus_after_ok: bool,
    *,
    first_frame_before_ok: bool = True,
    require_state_match: bool = True,
    lifecycle_ready_before: bool = True,
    t_before_ms: float = 0.0,
    t_after_ms: float = 0.0,
    mae_panel_threshold: float = 8.0,
    backdrop_max_mae: float = 5.0,
) -> dict:
    """
    Validate a host-polled screenshot using bracketed before/after state + window focus,
    unobstructed backdrop + Surface stability against a theme/bg-matched Host=None reference,
    and glass component MAE deltas.
    """
    rects_ok = all(k in current_rects for k in ("canvas", "surface", "count")) and all(
        current_rects[k][2] > current_rects[k][0] and current_rects[k][3] > current_rects[k][1]
        for k in ("canvas", "surface", "count")
    )
    state_before_ok = _state_matches_identity(state_before, expected_identity) if require_state_match else True
    state_after_ok = _state_matches_identity(state_after, expected_identity) if require_state_match else True
    identity_ok = bool(
        rects_ok
        and state_before_ok
        and state_after_ok
        and lifecycle_ready_before
        and first_frame_before_ok
        and focus_before_ok
        and focus_after_ok
    )

    if rects_ok and img[0] == none_ref_img[0] and img[1] == none_ref_img[1]:
        patches = compute_backdrop_check_patches(current_rects)
        corner_maes = [round(region_mae(img, none_ref_img, patch), 2) for patch in patches]
        backdrop_corner_max_mae = max(corner_maes)
        cl, ct, _, cb = current_rects["canvas"]
        if cl >= 24 and (cb - ct) >= 48:
            strip = (max(2, cl - 24), ct + 8, cl - 4, ct + 48)
            surface_strip_mae = round(region_mae(img, none_ref_img, strip), 2)
        else:
            surface_strip_mae = 0.0
        backdrop_match_ok = (backdrop_corner_max_mae < backdrop_max_mae) and (surface_strip_mae < backdrop_max_mae)
        panel_mae = round(region_mae(img, none_ref_img, _inset_rect(current_rects["surface"], 16, 12)), 2)
        count_mae = round(region_mae(img, none_ref_img, _inset_rect(current_rects["count"], 20, 12)), 2)
    else:
        corner_maes = []
        backdrop_corner_max_mae = 999.0
        surface_strip_mae = 999.0
        backdrop_match_ok = False
        panel_mae = 0.0
        count_mae = 0.0

    panel_drawn = bool(identity_ok and backdrop_match_ok and panel_mae >= mae_panel_threshold)
    button_drawn = bool(identity_ok and backdrop_match_ok and count_mae >= mae_panel_threshold)
    valid_frame = bool(identity_ok and backdrop_match_ok and panel_drawn and button_drawn)
    enum_ready_without_panel = bool(identity_ok and backdrop_match_ok and (not panel_drawn or not button_drawn))

    return {
        "tBeforeCaptureMs": round(t_before_ms, 1),
        "tAfterCaptureMs": round(t_after_ms, 1),
        "identityOk": identity_ok,
        "stateBeforeOk": state_before_ok,
        "stateAfterOk": state_after_ok,
        "firstFrameBeforeOk": first_frame_before_ok,
        "lifecycleReadyBefore": lifecycle_ready_before,
        "focusBeforeOk": focus_before_ok,
        "focusAfterOk": focus_after_ok,
        "rectsOk": rects_ok,
        "backdropMatchOk": backdrop_match_ok,
        "backdropCornerMaxMae": backdrop_corner_max_mae,
        "backdropCornerMaes": corner_maes,
        "surfaceStripMae": surface_strip_mae,
        "panelMaeVsNone": panel_mae,
        "countMaeVsNone": count_mae,
        "panelDrawn": panel_drawn,
        "buttonDrawn": button_drawn,
        "validFrame": valid_frame,
        "enumReadyWithoutPanel": enum_ready_without_panel,
        "measurementMethod": "host-polled-screencap-interval (not per-frame VSYNC or GPU presentation timing)",
    }


def _is_known_untinted_icon_boundary(entry: dict) -> bool:
    return (
        entry.get("material") == "AndroidAgsl"
        and entry.get("theme") in ("default-dark", "pastel-dark")
        and entry.get("backdrop") == "solid-light"
    )


def evaluate_hardening_gate(
    summary: dict,
    *,
    min_button_contrast: float = 4.5,
    min_icon_contrast: float = 3.0,
    min_cold_runs: int | None = None,
    require_contrast_matrix: bool = True,
    require_trace: bool = True,
) -> dict:
    """Fail-closed acceptance gate across contrast, cold-start, recreate, reentry, and ART trace evidence."""
    api = int(summary.get("api", 0))
    if min_cold_runs is None:
        min_cold_runs = 10 if api >= 33 else 2

    failures: list[str] = []
    known_boundaries: list[dict] = []
    checks: dict = {}

    if require_contrast_matrix:
        matrix = summary.get("contrastMatrix", [])
        enabled = [c for c in matrix if c.get("enabled") is True]
        disabled = [c for c in matrix if c.get("enabled") is False]
        if len(enabled) != 16 or len(disabled) != 4:
            failures.append(f"contrastMatrix expected 16 enabled + 4 disabled, got {len(enabled)} enabled + {len(disabled)} disabled")
        btn_failures = []
        icon_failures = []
        for entry in enabled:
            tag = f"{entry.get('theme')}/{entry.get('backdrop')}"
            for comp_key, comp_name in (("countGlyphVsInterior", "Count"), ("dropGlyphVsInterior", "Drop")):
                m = entry.get(comp_key, {})
                med = m.get("contrastMedian")
                adj = m.get("contrastConservativeAdjacent")
                if med is None or adj is None or med < min_button_contrast or adj < min_button_contrast:
                    btn_failures.append(f"{tag} {comp_name}: median={med}, adj={adj} (< {min_button_contrast})")
            icon_m = entry.get("iconGlyphVsInterior", {})
            icon_med = icon_m.get("contrastMedian")
            if icon_med is None or icon_med < min_icon_contrast:
                if _is_known_untinted_icon_boundary(entry):
                    known_boundaries.append({
                        "theme": entry.get("theme"),
                        "backdrop": entry.get("backdrop"),
                        "material": entry.get("material"),
                        "contrastMedian": icon_med,
                        "reason": "Untinted GlassIconButton (regular + onSurface) over solid-light in dark theme drops below 3.0:1; documented backdrop contract limit.",
                    })
                else:
                    icon_failures.append(f"{tag} Icon: median={icon_med} (< {min_icon_contrast})")
        failures.extend(btn_failures)
        failures.extend(icon_failures)
        checks["contrast"] = {
            "enabledCases": len(enabled),
            "disabledCases": len(disabled),
            "buttonFailures": len(btn_failures),
            "iconFailures": len(icon_failures),
        }
    else:
        checks["contrast"] = {"skipped": True}

    cold_samples = summary.get("coldStartSamples", [])
    if len(cold_samples) < min_cold_runs:
        failures.append(f"coldStartSamples count {len(cold_samples)} < required {min_cold_runs}")
    cold_bad = []
    for sample in cold_samples:
        rid = sample.get("run")
        if not sample.get("validFrameObserved"):
            cold_bad.append(f"cold run {rid}: validFrameObserved is False")
        if sample.get("firstValidSampleIntervalMs") is None:
            cold_bad.append(f"cold run {rid}: missing firstValidSampleIntervalMs")
        if sample.get("sawEnumReadyWithoutPanel"):
            cold_bad.append(f"cold run {rid}: sawEnumReadyWithoutPanel=True")
    failures.extend(cold_bad)
    checks["coldStarts"] = {
        "samples": len(cold_samples),
        "required": min_cold_runs,
        "validCount": sum(1 for s in cold_samples if s.get("validFrameObserved")),
    }

    rec = summary.get("recreateSample") or {}
    rec_ok = (
        rec.get("restoredObserved") is True
        and rec.get("disposedObserved") is True
        and rec.get("freshRectsUsed") is True
        and rec.get("matchedReference") == "pastel-dark/stripes"
        and rec.get("validFrameObserved") is True
        and rec.get("sawMissing") is False
    )
    if not rec_ok:
        failures.append(
            "recreateSample failed gate: "
            f"restored={rec.get('restoredObserved')} disposed={rec.get('disposedObserved')} "
            f"freshRects={rec.get('freshRectsUsed')} ref={rec.get('matchedReference')} "
            f"valid={rec.get('validFrameObserved')} sawMissing={rec.get('sawMissing')}"
        )
    checks["recreate"] = {"passed": rec_ok}

    reentry = summary.get("reentrySample") or {}
    reentry_ev = reentry.get("backLifecycleEvent")
    reentry_loc_ok = (
        reentry.get("freshRectsUsed") is True
        if reentry_ev == "destroyed"
        else (reentry.get("uiBoundsVerified") is True)
    )
    reentry_ok = (
        reentry_ev in ("stopped", "destroyed")
        and reentry.get("matchedReference") == "pastel-dark/stripes"
        and reentry.get("validFrameObserved") is True
        and reentry.get("sawMissing") is False
        and reentry_loc_ok
    )
    if not reentry_ok:
        failures.append(
            "reentrySample failed gate: "
            f"event={reentry_ev} ref={reentry.get('matchedReference')} "
            f"valid={reentry.get('validFrameObserved')} sawMissing={reentry.get('sawMissing')} "
            f"freshRects={reentry.get('freshRectsUsed')} uiBounds={reentry.get('uiBoundsVerified')}"
        )
    checks["reentry"] = {"passed": reentry_ok, "backLifecycleEvent": reentry_ev}

    if api >= 33 and require_trace:
        tr = summary.get("creationTrace") or {}
        hits = tr.get("hits") or {}
        tr_ok = (
            tr.get("magicOk") is True
            and hits.get("createGlassRenderEffect", 0) >= 1
            and hits.get("RuntimeShader", 0) >= 1
            and hits.get("RenderEffect", 0) >= 1
        )
        if not tr_ok:
            failures.append(f"creationTrace failed gate on API {api}: {tr}")
        checks["creationTrace"] = {"passed": tr_ok}
    else:
        checks["creationTrace"] = {"skipped": True}

    return {
        "passed": len(failures) == 0,
        "failures": failures,
        "knownUntintedIconBoundaries": known_boundaries,
        "checks": checks,
        "measurementCaveat": (
            "Contrast uses screenshot pixel segmentation proxies (not full WCAG/TalkBack compliance); "
            "timing uses host-polled screencap intervals (not per-frame VSYNC or GPU presentation latency)."
        ),
    }


def verify(
    adb: str,
    serial: str,
    apk: Path,
    evidence: Path,
    expected_avd: str | None = None,
    adb_port: int | None = None,
    cold_runs: int = 10,
    min_cold_runs: int | None = None,
    skip_install: bool = False,
    skip_contrast: bool = False,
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

    def is_probe_focused() -> bool:
        win = shell("dumpsys", "window", timeout=20)
        for line in win.splitlines():
            if ("mCurrentFocus" in line or "mFocusedApp" in line) and f"{PACKAGE}/.MainActivity" in line:
                return True
        return False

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

    # 1. Capture Host=None references matching every theme/bg used in recreate, reentry, and cold starts
    none_refs: dict[tuple[str, str], tuple] = {}
    for ref_theme, ref_bg in (("default-light", "stripes"), ("pastel-dark", "stripes")):
        start_probe(ref_theme, ref_bg, clear_data=False)
        _, ref_rects = wait_for_probe_ready(ref_theme, ref_bg)
        tap_and_wait_state(ref_rects["btnHost"], lambda s: s.get("host") == "None", f"host=None ({ref_theme}/{ref_bg})")
        ref_png = evidence / f"ref-none-{ref_theme}-{ref_bg}.png"
        none_refs[(ref_theme, ref_bg)] = decode_png_bytes(screencap(ref_png))

    # Collect H-01 Contrast Matrix (unless --skip-contrast when reusing verified H1 contrast evidence)
    contrast_matrix = []
    themes = ["default-light", "default-dark", "pastel-dark", "deep-light"]
    backdrops = ["stripes", "solid-light", "solid-dark", "mid-gradient"]

    if not skip_contrast:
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

            # Disabled state check on stripes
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

    # Verify interaction + semantics + recreate (starting from pastel-dark/stripes)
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

    # Recreate check: evaluate against matched pastel-dark/stripes Host=None reference with fresh post-recreate rects
    pastel_none_img = none_refs[("pastel-dark", "stripes")]
    rec_expected_id = {
        "host": "AndroidBackdrop",
        "theme": "pastel-dark",
        "bg": "stripes",
        "actual": expected_material,
    }
    shell("logcat", "-c")
    t_rec = time.monotonic()
    tap_rect(rects["btnRecreate"], wait_s=0.1)
    rec_frames = []
    rec_saw_missing = False
    rec_valid_interval_ms = None
    rec_fresh_rects = None
    rec_restored_ok = False
    rec_disposed_ok = False
    for s_i in range(30):
        t_before_ms = round((time.monotonic() - t_rec) * 1000.0, 1)
        r_log_before = dump_logcat()
        r_states_before, r_rects_before = parse_agprobe_lines(r_log_before)
        focus_before = is_probe_focused()
        restored_before = "host created restored=true" in r_log_before
        disposed_before = "disposed" in r_log_before
        ff_before = "firstFrameNanos=" in r_log_before

        f_bytes = run("exec-out", "screencap", "-p", timeout=25).stdout
        f_img = decode_png_bytes(f_bytes)

        t_after_ms = round((time.monotonic() - t_rec) * 1000.0, 1)
        r_log_after = dump_logcat()
        r_states_after, _ = parse_agprobe_lines(r_log_after)
        focus_after = is_probe_focused()

        rec_restored_ok = rec_restored_ok or ("host created restored=true" in r_log_after)
        rec_disposed_ok = rec_disposed_ok or ("disposed" in r_log_after)
        if r_rects_before:
            rec_fresh_rects = r_rects_before

        frame_eval = evaluate_sampled_frame(
            f_img,
            pastel_none_img,
            r_rects_before,
            rec_expected_id,
            r_states_before[-1] if r_states_before else None,
            r_states_after[-1] if r_states_after else None,
            focus_before,
            focus_after,
            first_frame_before_ok=ff_before,
            lifecycle_ready_before=restored_before and disposed_before,
            t_before_ms=t_before_ms,
            t_after_ms=t_after_ms,
        )
        if frame_eval["enumReadyWithoutPanel"]:
            rec_saw_missing = True
            (evidence / f"h02-recreate-missing-{s_i:02d}.png").write_bytes(f_bytes)
        if frame_eval["validFrame"] and rec_valid_interval_ms is None:
            rec_valid_interval_ms = [t_before_ms, t_after_ms]
        rec_frames.append({"step": s_i, **frame_eval})
        if rec_valid_interval_ms is not None and s_i >= 3:
            (evidence / "h02-recreate-settled.png").write_bytes(f_bytes)
            break
        time.sleep(0.15)
    recreate_log = dump_logcat()
    rec_restored_ok = rec_restored_ok or ("host created restored=true" in recreate_log)
    rec_disposed_ok = rec_disposed_ok or ("disposed" in recreate_log)

    # Activity back + re-entry without force-stop in pastel-dark/stripes matching current layout bounds
    pre_back_rects = rec_fresh_rects or rects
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
        "--es", "hardening-theme", "pastel-dark",
        "--es", "hardening-bg", "stripes",
        timeout=20,
    )
    reentry_frames = []
    reentry_valid_interval_ms = None
    reentry_saw_missing = False
    reentry_fresh_rects = None
    reentry_ui_bounds_ok = False
    for s_i in range(30):
        t_before_ms = round((time.monotonic() - t_reentry) * 1000.0, 1)
        e_log_before = dump_logcat()
        e_states_before, e_rects_before = parse_agprobe_lines(e_log_before)
        focus_before = is_probe_focused()

        f_bytes = run("exec-out", "screencap", "-p", timeout=25).stdout
        f_img = decode_png_bytes(f_bytes)

        t_after_ms = round((time.monotonic() - t_reentry) * 1000.0, 1)
        e_log_after = dump_logcat()
        e_states_after, _ = parse_agprobe_lines(e_log_after)
        focus_after = is_probe_focused()

        if back_event == "destroyed":
            if e_rects_before:
                reentry_fresh_rects = e_rects_before
            eval_rects = e_rects_before
            req_state = True
            ff_before = "firstFrameNanos=" in e_log_before
            life_before = "host created" in e_log_before
        else:
            eval_rects = e_rects_before if e_rects_before else pre_back_rects
            req_state = bool(e_states_before or e_states_after)
            ff_before = True
            life_before = ("host started" in e_log_before) or bool(e_states_before)

        frame_eval = evaluate_sampled_frame(
            f_img,
            pastel_none_img,
            eval_rects,
            rec_expected_id,
            e_states_before[-1] if e_states_before else None,
            e_states_after[-1] if e_states_after else None,
            focus_before,
            focus_after,
            first_frame_before_ok=ff_before,
            require_state_match=req_state,
            lifecycle_ready_before=life_before,
            t_before_ms=t_before_ms,
            t_after_ms=t_after_ms,
        )
        if frame_eval["enumReadyWithoutPanel"]:
            reentry_saw_missing = True
            (evidence / f"h02-reentry-missing-{s_i:02d}.png").write_bytes(f_bytes)
        if frame_eval["validFrame"] and reentry_valid_interval_ms is None:
            reentry_valid_interval_ms = [t_before_ms, t_after_ms]
        reentry_frames.append({"step": s_i, **frame_eval})
        if reentry_valid_interval_ms is not None and s_i >= 3:
            (evidence / "h02-reentry-settled.png").write_bytes(f_bytes)
            reentry_nodes = ui_dump("reentry-settled")
            count_nodes = [n for n in reentry_nodes if n.attrib.get("text") == "Count"]
            icon_nodes = [n for n in reentry_nodes if n.attrib.get("content-desc") == "Add item"]
            if count_nodes and icon_nodes:
                c_b = tuple(map(int, re.findall(r"\d+", count_nodes[0].attrib["bounds"])))
                i_b = tuple(map(int, re.findall(r"\d+", icon_nodes[0].attrib["bounds"])))
                cb_rect = eval_rects["count"]
                ib_rect = eval_rects["icon"]
                reentry_ui_bounds_ok = (
                    c_b[0] >= cb_rect[0] - 4 and c_b[1] >= cb_rect[1] - 4 and c_b[2] <= cb_rect[2] + 4 and c_b[3] <= cb_rect[3] + 4
                    and i_b[0] >= ib_rect[0] - 4 and i_b[1] >= ib_rect[1] - 4 and i_b[2] <= ib_rect[2] + 4 and i_b[3] <= ib_rect[3] + 4
                )
            break
        time.sleep(0.15)

    # 2. H-02 Independent cold starts evaluated strictly with bracketed state, focus, and backdrop match
    light_none_img = none_refs[("default-light", "stripes")]
    cold_expected_id = {
        "host": "AndroidBackdrop",
        "theme": "default-light",
        "bg": "stripes",
        "actual": expected_material,
    }
    cold_start_samples = []
    if api >= 33 or cold_runs > 0:
        for run_idx in range(cold_runs):
            clear_cache = run_idx < (cold_runs // 2)
            t0 = start_probe_nowait("default-light", "stripes", clear_data=clear_cache)
            frames = []
            saw_agsl_enum_without_panel = False
            first_probe_state_ms = None
            first_valid_interval_ms = None
            valid_frame_observed = False
            deadline = t0 + 14.0
            step_i = 0
            while time.monotonic() < deadline:
                t_before_ms = round((time.monotonic() - t0) * 1000.0, 1)
                log_before = dump_logcat()
                st_before, rects_before = parse_agprobe_lines(log_before)
                focus_before = is_probe_focused()
                ff_before = "firstFrameNanos=" in log_before

                frame_bytes = run("exec-out", "screencap", "-p", timeout=25).stdout
                img = decode_png_bytes(frame_bytes)

                t_after_ms = round((time.monotonic() - t0) * 1000.0, 1)
                log_after = dump_logcat()
                st_after, _ = parse_agprobe_lines(log_after)
                focus_after = is_probe_focused()

                if st_after and st_after[-1].get("actual") == expected_material and first_probe_state_ms is None:
                    first_probe_state_ms = t_after_ms

                frame_eval = evaluate_sampled_frame(
                    img,
                    light_none_img,
                    rects_before,
                    cold_expected_id,
                    st_before[-1] if st_before else None,
                    st_after[-1] if st_after else None,
                    focus_before,
                    focus_after,
                    first_frame_before_ok=ff_before,
                    t_before_ms=t_before_ms,
                    t_after_ms=t_after_ms,
                )
                if frame_eval["enumReadyWithoutPanel"]:
                    saw_agsl_enum_without_panel = True
                    (evidence / f"h02-run{run_idx:02d}-enum-no-panel-{step_i:02d}.png").write_bytes(frame_bytes)
                if frame_eval["validFrame"]:
                    valid_frame_observed = True
                    if first_valid_interval_ms is None:
                        first_valid_interval_ms = [t_before_ms, t_after_ms]

                frames.append({"step": step_i, **frame_eval})
                step_i += 1
                if valid_frame_observed and step_i >= 3:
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
                "firstValidSampleIntervalMs": first_valid_interval_ms,
                "validFrameObserved": valid_frame_observed,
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
        "contrastMatrixSkipped": skip_contrast,
        "coldStartRuns": cold_runs,
        "coldStartSamples": cold_start_samples,
        "coldRun0Gfxinfo": gfx_cold_summary,
        "creationTrace": creation_trace_summary,
        "recreateSample": {
            "matchedReference": "pastel-dark/stripes",
            "restoredObserved": rec_restored_ok,
            "disposedObserved": rec_disposed_ok,
            "freshRectsUsed": rec_fresh_rects is not None,
            "validFrameObserved": rec_valid_interval_ms is not None,
            "validFrameIntervalMs": rec_valid_interval_ms,
            "sawMissing": rec_saw_missing,
            "frames": rec_frames,
        },
        "reentrySample": {
            "backLifecycleEvent": back_event,
            "matchedReference": "pastel-dark/stripes",
            "freshRectsUsed": reentry_fresh_rects is not None,
            "uiBoundsVerified": reentry_ui_bounds_ok,
            "validFrameObserved": reentry_valid_interval_ms is not None,
            "validFrameIntervalMs": reentry_valid_interval_ms,
            "sawMissing": reentry_saw_missing,
            "frames": reentry_frames,
        },
    }
    gate = evaluate_hardening_gate(
        summary,
        min_cold_runs=min_cold_runs,
        require_contrast_matrix=not skip_contrast,
        require_trace=(api >= 33),
    )
    summary["gate"] = gate
    (evidence / "hardening-run.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    verdict = "PASS" if gate["passed"] else "FAIL"
    print(f"{verdict} API {api} ({expected_material}): {len(contrast_matrix)} contrast cases, {len(cold_start_samples)} cold starts, failures={gate['failures']}")
    if not gate["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--adb-port", type=int, default=None)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--expected-avd", default=None)
    parser.add_argument("--cold-runs", type=int, default=10)
    parser.add_argument("--min-cold-runs", type=int, default=None)
    parser.add_argument("--skip-install", action="store_true")
    parser.add_argument("--skip-contrast", action="store_true")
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
        min_cold_runs=args.min_cold_runs,
        skip_install=args.skip_install,
        skip_contrast=args.skip_contrast,
    )
