"""Focused unit tests for the Toolbar/FAB emulator evidence helpers."""

import importlib.util
import struct
import unittest
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

_SCRIPT_PATH = Path(__file__).with_name("verify-toolbar-fab-emulator.py")
_SPEC = importlib.util.spec_from_file_location("verify_toolbar_fab_emulator", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def make_png(width: int, height: int, fill) -> bytes:
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            raw.extend(fill(x, y))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class ToolbarFabEvidenceTest(unittest.TestCase):
    def test_parse_probe_state_counts_and_rects(self):
        log = "\n".join(
            [
                "I/AGProbe( 10): t=1 state platform=AndroidAgsl host=AndroidBackdrop actual=AndroidAgsl dark=false enabled=true narrow=false long=false visible=true Counts: nav=2 actions=3 fab=4 ref=5",
                "I/AGProbe( 10): t=2 rect toolbar 0 0 1080 296",
                "I/AGProbe( 10): t=3 rect fab 870 2127 1017 2274",
                "I/AGProbe( 10): t=4 generic log line ignored",
            ]
        )
        states, rects = _MOD.parse_probe_lines(log)
        self.assertEqual(1, len(states))
        self.assertEqual("AndroidAgsl", states[0]["actual"])
        self.assertEqual("true", states[0]["enabled"])
        self.assertEqual((2, 3, 4, 5), states[0]["counts"])
        self.assertEqual((0, 0, 1080, 296), rects["toolbar"])
        self.assertEqual((870, 2127, 1017, 2274), rects["fab"])

    def test_pixel_helpers_measure_only_the_requested_region(self):
        image_a = _MOD.decode_png_bytes(make_png(16, 12, lambda x, y: (200, 40, 40)))
        image_b = _MOD.decode_png_bytes(
            make_png(16, 12, lambda x, y: (20, 20, 20) if 2 <= x < 6 and 3 <= y < 7 else (200, 40, 40))
        )
        self.assertEqual(0.0, _MOD.mean_abs_diff(image_a, image_a, (0, 0, 16, 12)))
        changed = _MOD.mean_abs_diff(image_a, image_b, (2, 3, 6, 7))
        self.assertGreater(changed, 70.0)
        self.assertEqual(0.0, _MOD.mean_abs_diff(image_a, image_b, (8, 3, 16, 7)))
        self.assertEqual(16, _MOD.dark_pixel_count(image_b, (2, 3, 6, 7)))
        self.assertEqual(0, _MOD.dark_pixel_count(image_b, (8, 3, 16, 7)))

    def test_scan_art_trace_requires_runtime_shader_evidence(self):
        scanned = _MOD.scan_art_trace(
            b"SLOW\x00com/wexpa/liquidglass/LiquidGlassKt.createGlassRenderEffect android/graphics/RuntimeShader"
        )
        self.assertTrue(scanned["magicOk"])
        self.assertEqual(1, scanned["hits"]["createGlassRenderEffect"])
        self.assertEqual(1, scanned["hits"]["RuntimeShader"])
        missing = _MOD.scan_art_trace(b"SLOW\x00unrelated method")
        self.assertTrue(missing["magicOk"])
        self.assertEqual(0, missing["hits"]["createGlassRenderEffect"])
        self.assertEqual(0, missing["hits"]["RuntimeShader"])

    def test_accessibility_node_lookup_and_bounds(self):
        xml = (
            '<hierarchy><node text="" content-desc="Create item" clickable="true" enabled="false" '
            'bounds="[870,2127][1017,2274]" /><node text="Project gallery" content-desc="" '
            'clickable="false" enabled="true" bounds="[148,175][510,249]" /></hierarchy>'
        )
        nodes = list(ET.fromstring(xml).iter("node"))
        fab = _MOD.find_node(nodes, "Create item")
        self.assertEqual((870, 2127, 1017, 2274), _MOD.parse_bounds(fab))
        self.assertFalse(_MOD.node_enabled(fab))
        self.assertTrue(_MOD.has_text(nodes, "Project gallery"))
        with self.assertRaises(AssertionError):
            _MOD.find_node(nodes, "Missing control")


if __name__ == "__main__":
    unittest.main()
