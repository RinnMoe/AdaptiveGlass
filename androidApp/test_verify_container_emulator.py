"""Pure helper tests for the RIN-50 container verification script."""

import importlib.util
import unittest
from pathlib import Path

_SCRIPT_PATH = Path(__file__).with_name("verify-container-emulator.py")
_SPEC = importlib.util.spec_from_file_location("verify_container_emulator", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def _solid_image(width, height, color):
    pixel = bytes((*color, 255))
    return width, height, 4, [pixel * width for _ in range(height)]


class GeometryTest(unittest.TestCase):
    def test_adjacent_and_separated_share_the_first_member(self):
        stage = (32, 297, 1048, 759)
        adjacent = _MOD.glass_rects(stage, 420, "Adjacent", False)
        overlap = _MOD.glass_rects(stage, 420, "Overlap", False)
        separated = _MOD.glass_rects(stage, 420, "Separated", False)
        self.assertEqual((183, 449, 435, 607), adjacent[0])
        self.assertEqual(adjacent[0], overlap[0])
        self.assertEqual(adjacent[0], separated[0])
        self.assertEqual(451, adjacent[1][0])
        self.assertLess(overlap[1][0], adjacent[1][0])
        self.assertGreater(separated[1][0], adjacent[1][0])

    def test_enlarged_members_stay_inside_the_stage(self):
        stage = (32, 362, 1048, 824)
        for layout in ("Adjacent", "Overlap", "Separated"):
            first, second = _MOD.glass_rects(stage, 420, layout, True)
            self.assertGreaterEqual(first[0], stage[0])
            self.assertGreaterEqual(first[1], stage[1])
            self.assertLessEqual(first[2], stage[2])
            self.assertLessEqual(first[3], stage[3])
            self.assertLessEqual(second[2], stage[2])
            self.assertLessEqual(second[3], stage[3])

    def test_neck_crop_sits_in_the_adjacent_gap(self):
        stage = (32, 362, 1048, 824)
        first, second = _MOD.glass_rects(stage, 420, "Adjacent", False)
        crop = _MOD.neck_rect(first, second)
        self.assertGreater(crop[0], first[2])
        self.assertLess(crop[2], second[0])
        self.assertGreaterEqual(crop[1], first[1])
        self.assertLessEqual(crop[3], first[3])

    def test_enlarged_new_area_is_outside_the_compact_first_member(self):
        stage = (32, 362, 1048, 824)
        compact_first, _ = _MOD.glass_rects(stage, 420, "Adjacent", False)
        enlarged_first, _ = _MOD.glass_rects(stage, 420, "Adjacent", True)
        area = _MOD.enlarged_new_area(stage, 420)
        self.assertLessEqual(area[3], compact_first[1])
        self.assertGreaterEqual(area[1], enlarged_first[1])
        self.assertLessEqual(area[2], enlarged_first[2])


class PixelMetricTest(unittest.TestCase):
    def test_region_mae_is_zero_for_identical_images(self):
        white = _solid_image(4, 3, (255, 255, 255))
        self.assertEqual(0.0, _MOD.region_mae(white, white, (0, 0, 4, 3)))

    def test_region_mae_reports_per_channel_mean(self):
        white = _solid_image(2, 2, (255, 255, 255))
        black = _solid_image(2, 1, (0, 0, 0))
        # Two pixels differ in all channels; one pixel is shared.
        changed = (2, 2, 4, [bytes([0, 0, 0, 255, 0, 0, 0, 255]), white[3][1]])
        self.assertEqual(127.5, _MOD.region_mae(white, changed, (0, 0, 2, 2)))
        self.assertEqual(0.0, _MOD.region_mae(white, changed, (0, 1, 2, 2)))
        self.assertEqual(255.0, _MOD.region_mae(white, black, (0, 0, 2, 1)))

    def test_region_mae_clips_the_crop_to_both_images(self):
        white = _solid_image(2, 2, (255, 255, 255))
        black = _solid_image(1, 1, (0, 0, 0))
        self.assertEqual(255.0, _MOD.region_mae(white, black, (-5, -5, 50, 50)))


if __name__ == "__main__":
    unittest.main()
