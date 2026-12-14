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


if __name__ == "__main__":
    unittest.main()
