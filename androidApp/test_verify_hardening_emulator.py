"""Unit tests for AdaptiveGlass hardening contrast and APK readback helpers."""

import importlib.util
import struct
import unittest
import zlib
from pathlib import Path

_SCRIPT_PATH = Path(__file__).with_name("verify-hardening-emulator.py")
_SPEC = importlib.util.spec_from_file_location("verify_hardening_emulator", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def _make_png(width: int, height: int, fill_fn) -> bytes:
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            r, g, b = fill_fn(x, y)
            raw.extend((r, g, b))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class HardeningMeasurementTest(unittest.TestCase):
    def test_wcag_black_white_contrast(self):
        self.assertAlmostEqual(21.0, _MOD.rgb_contrast((0, 0, 0), (255, 255, 255)), places=2)
        self.assertAlmostEqual(1.0, _MOD.rgb_contrast((128, 128, 128), (128, 128, 128)), places=2)

    def test_glyph_vs_interior_detects_low_vs_high_contrast(self):
        def low_contrast(x, y):
            if 40 <= x <= 140 and 30 <= y <= 50:
                return (225, 230, 235)
            return (160, 185, 215)

        def high_contrast(x, y):
            if 40 <= x <= 140 and 30 <= y <= 50:
                return (0, 48, 99)
            return (160, 185, 215)

        low_img = _MOD.decode_png_bytes(_make_png(180, 80, low_contrast))
        high_img = _MOD.decode_png_bytes(_make_png(180, 80, high_contrast))
        low_res = _MOD.measure_glyph_vs_interior(low_img, (0, 0, 180, 80))
        high_res = _MOD.measure_glyph_vs_interior(high_img, (0, 0, 180, 80))
        self.assertLess(low_res["contrastMedian"], 2.0)
        self.assertGreater(high_res["contrastMedian"], 4.5)

    def test_parse_gfxinfo_and_art_trace_helpers(self):
        gfx = """Total frames rendered: 18
Janky frames: 2 (11.11%)
50th percentile: 11ms
90th percentile: 16ms
95th percentile: 22ms
99th percentile: 41ms
---PROFILEDATA---
Flags,IntendedVsync,Vsync
0,100,101
0,200,201
---PROFILEDATA---"""
        parsed = _MOD.parse_gfxinfo_summary(gfx)
        self.assertEqual(parsed["totalFrames"], 18)
        self.assertEqual(parsed["jankyFrames"], 2)
        self.assertEqual(parsed["p95Ms"], 22)
        self.assertEqual(parsed["framestatsRows"], 2)

        trace = b"SLOW\x03\x00com/wexpa/liquidglass/GlassShaderKt.createGlassRenderEffect android/graphics/RuntimeShader"
        scanned = _MOD.scan_art_trace_symbols(trace)
        self.assertTrue(scanned["magicOk"])
        self.assertEqual(scanned["hits"]["createGlassRenderEffect"], 1)
        self.assertEqual(scanned["hits"]["RuntimeShader"], 1)


def _rect_contains(rect, x, y):
    return rect[0] <= x < rect[2] and rect[1] <= y < rect[3]


def _make_probe_scene(
    *,
    outer_rgb=(245, 245, 250),
    canvas_rgb=(80, 140, 210),
    surface_rgb=(80, 140, 210),
    count_rgb=(80, 140, 210),
):
    rects = {
        "canvas": (30, 100, 330, 340),
        "surface": (110, 120, 250, 180),
        "count": (80, 220, 180, 270),
        "icon": (200, 220, 250, 270),
        "drop": (110, 280, 250, 325),
    }

    def fill(x, y):
        if _rect_contains(rects["surface"], x, y):
            return surface_rgb
        if _rect_contains(rects["count"], x, y):
            return count_rgb
        if _rect_contains(rects["canvas"], x, y):
            return canvas_rgb
        return outer_rgb

    return rects, _MOD.decode_png_bytes(_make_png(360, 400, fill))


def _valid_summary(api=33):
    matrix = []
    for theme in ("default-light", "default-dark", "pastel-dark", "deep-light"):
        for bg in ("stripes", "solid-light", "solid-dark", "mid-gradient"):
            icon_med = 1.69 if ("dark" in theme and bg == "solid-light") else 6.0
            matrix.append({
                "theme": theme,
                "backdrop": bg,
                "enabled": True,
                "material": "AndroidAgsl" if api >= 33 else "AndroidVisualFallback",
                "countGlyphVsInterior": {"contrastMedian": 5.2, "contrastConservativeAdjacent": 4.9},
                "dropGlyphVsInterior": {"contrastMedian": 5.1, "contrastConservativeAdjacent": 4.8},
                "iconGlyphVsInterior": {"contrastMedian": icon_med},
            })
        matrix.append({"theme": theme, "backdrop": "stripes", "enabled": False})

    return {
        "api": api,
        "contrastMatrix": matrix,
        "coldStartSamples": [
            {
                "run": i,
                "validFrameObserved": True,
                "firstValidSampleIntervalMs": [80.0, 110.0],
                "sawEnumReadyWithoutPanel": False,
            }
            for i in range(10 if api >= 33 else 2)
        ],
        "recreateSample": {
            "matchedReference": "pastel-dark/stripes",
            "restoredObserved": True,
            "disposedObserved": True,
            "freshRectsUsed": True,
            "validFrameObserved": True,
            "sawMissing": False,
        },
        "reentrySample": {
            "backLifecycleEvent": "stopped" if api >= 31 else "destroyed",
            "matchedReference": "pastel-dark/stripes",
            "freshRectsUsed": api < 31,
            "uiBoundsVerified": api >= 31,
            "validFrameObserved": True,
            "sawMissing": False,
        },
        "creationTrace": {
            "magicOk": True,
            "hits": {"createGlassRenderEffect": 1, "RuntimeShader": 5, "RenderEffect": 10},
        } if api >= 33 else None,
    }


class FrameIdentityAndGateNegativeTest(unittest.TestCase):
    def test_valid_frame_passes_bracketed_identity_and_backdrop(self):
        rects, none_img = _make_probe_scene()
        _, glass_img = _make_probe_scene(surface_rgb=(170, 195, 235), count_rgb=(25, 95, 190))
        ident = {"host": "AndroidBackdrop", "theme": "default-light", "bg": "stripes", "actual": "AndroidAgsl"}
        ev = _MOD.evaluate_sampled_frame(glass_img, none_img, rects, ident, ident, ident, True, True)
        self.assertTrue(ev["identityOk"])
        self.assertTrue(ev["backdropMatchOk"])
        self.assertTrue(ev["validFrame"])
        self.assertFalse(ev["enumReadyWithoutPanel"])

    def test_splash_or_wrong_theme_high_panel_mae_is_rejected(self):
        rects, none_light = _make_probe_scene()
        _, splash_img = _make_probe_scene(
            outer_rgb=(255, 255, 255),
            canvas_rgb=(255, 255, 255),
            surface_rgb=(255, 255, 255),
            count_rgb=(255, 255, 255),
        )
        ident = {"host": "AndroidBackdrop", "theme": "default-light", "bg": "stripes", "actual": "AndroidAgsl"}
        ev = _MOD.evaluate_sampled_frame(splash_img, none_light, rects, ident, ident, ident, True, True)
        self.assertFalse(ev["backdropMatchOk"])
        self.assertFalse(ev["validFrame"])

        _, wrong_theme_img = _make_probe_scene(
            outer_rgb=(24, 26, 28),
            canvas_rgb=(35, 45, 70),
            surface_rgb=(150, 175, 210),
            count_rgb=(169, 199, 242),
        )
        ev_wrong = _MOD.evaluate_sampled_frame(wrong_theme_img, none_light, rects, ident, ident, ident, True, True)
        self.assertFalse(ev_wrong["backdropMatchOk"])
        self.assertFalse(ev_wrong["validFrame"])

    def test_time_ordering_mismatch_and_unfocused_or_none_host_rejected(self):
        rects, none_img = _make_probe_scene()
        _, glass_img = _make_probe_scene(surface_rgb=(170, 195, 235), count_rgb=(25, 95, 190))
        ident = {"host": "AndroidBackdrop", "theme": "default-light", "bg": "stripes", "actual": "AndroidAgsl"}

        ev_race = _MOD.evaluate_sampled_frame(glass_img, none_img, rects, ident, None, ident, True, True)
        self.assertFalse(ev_race["stateBeforeOk"])
        self.assertFalse(ev_race["identityOk"])
        self.assertFalse(ev_race["validFrame"])

        ev_unfocused = _MOD.evaluate_sampled_frame(glass_img, none_img, rects, ident, ident, ident, False, True)
        self.assertFalse(ev_unfocused["identityOk"])
        self.assertFalse(ev_unfocused["validFrame"])

        wrong_host = dict(ident, host="None", actual="Unavailable")
        ev_host = _MOD.evaluate_sampled_frame(glass_img, none_img, rects, ident, wrong_host, wrong_host, True, True)
        self.assertFalse(ev_host["identityOk"])
        self.assertFalse(ev_host["validFrame"])

    def test_unrendered_glass_flags_enum_ready_without_panel(self):
        rects, none_img = _make_probe_scene()
        ident = {"host": "AndroidBackdrop", "theme": "default-light", "bg": "stripes", "actual": "AndroidAgsl"}
        ev = _MOD.evaluate_sampled_frame(none_img, none_img, rects, ident, ident, ident, True, True)
        self.assertTrue(ev["identityOk"])
        self.assertTrue(ev["backdropMatchOk"])
        self.assertFalse(ev["validFrame"])
        self.assertTrue(ev["enumReadyWithoutPanel"])

    def test_gate_passes_valid_and_records_known_icon_boundary(self):
        summary = _valid_summary(api=33)
        gate = _MOD.evaluate_hardening_gate(summary)
        self.assertTrue(gate["passed"], gate["failures"])
        self.assertEqual(len(gate["knownUntintedIconBoundaries"]), 2)

    def test_gate_fails_closed_on_contrast_cold_recreate_reentry_and_trace(self):
        s_btn = _valid_summary()
        s_btn["contrastMatrix"][0]["countGlyphVsInterior"]["contrastConservativeAdjacent"] = 4.49
        self.assertFalse(_MOD.evaluate_hardening_gate(s_btn)["passed"])

        s_icon = _valid_summary()
        s_icon["contrastMatrix"][0]["iconGlyphVsInterior"]["contrastMedian"] = 2.95
        self.assertFalse(_MOD.evaluate_hardening_gate(s_icon)["passed"])

        s_few = _valid_summary()
        s_few["coldStartSamples"] = s_few["coldStartSamples"][:9]
        self.assertFalse(_MOD.evaluate_hardening_gate(s_few)["passed"])

        s_missing = _valid_summary()
        s_missing["coldStartSamples"][3]["sawEnumReadyWithoutPanel"] = True
        self.assertFalse(_MOD.evaluate_hardening_gate(s_missing)["passed"])

        s_rec = _valid_summary()
        s_rec["recreateSample"]["matchedReference"] = "default-light/stripes"
        self.assertFalse(_MOD.evaluate_hardening_gate(s_rec)["passed"])

        s_re = _valid_summary()
        s_re["reentrySample"]["uiBoundsVerified"] = False
        self.assertFalse(_MOD.evaluate_hardening_gate(s_re)["passed"])

        s_tr = _valid_summary()
        s_tr["creationTrace"]["hits"]["RuntimeShader"] = 0
        self.assertFalse(_MOD.evaluate_hardening_gate(s_tr)["passed"])

    def test_read_installed_apk_sha256_delegates_with_adb_port(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append((cmd, kwargs.get("env", {}).get("ANDROID_ADB_SERVER_PORT")))
            class _Res:
                def __init__(self, rc, out):
                    self.returncode = rc
                    self.stdout = out
                    self.stderr = ""
            if "pm" in cmd:
                return _Res(0, "package:/data/app/base.apk\n")
            if "getprop" in cmd:
                return _Res(0, "userdebug\n")
            if "pull" in cmd:
                Path(cmd[-1]).write_bytes(b"apk-bytes")
                return _Res(0, "")
            return _Res(1, "")

        sha, path, method, btype = _MOD.read_installed_apk_sha256(
            "adb", "emulator-5590", "moe.rinn.adaptiveglass.sample.android", adb_port=5096, run_cmd=fake_run
        )
        self.assertEqual(len(sha), 64)
        self.assertEqual(path, "/data/app/base.apk")
        self.assertEqual(method, "adb-pull")
        self.assertEqual(btype, "userdebug")
        self.assertTrue(all(port == "5096" for _, port in calls))


if __name__ == "__main__":
    unittest.main()
