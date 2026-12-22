"""Focused unit tests for the Floating navigation verification helpers."""

import importlib.util
import unittest
from pathlib import Path

_SCRIPT_PATH = Path(__file__).with_name("verify-navigation-floating.py")
_SPEC = importlib.util.spec_from_file_location("verify_navigation_floating", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def _insets(**overrides):
    value = {
        "statusTop": 0, "navLeft": 0, "navRight": 0, "navBottom": 0,
        "safeLeft": 0, "safeTop": 0, "safeRight": 0, "safeBottom": 0,
    }
    value.update(overrides)
    return value


class FloatingNavigationHelperTest(unittest.TestCase):
    def test_parse_floating_layout_from_probe_state(self):
        log = (
            "I/AGNavProbe( 42): t=10 state platform=AndroidAgsl host=AndroidBackdrop actual=AndroidAgsl "
            "selected=1 history=0 dark=true enabled=false phase=2 "
            "Counts: raw=0,1,0,0 accepted=0,1,0,0 reselect=0 back=0 layout=Floating\n"
        )
        parsed = _MOD.parse_floating_log(log)
        self.assertEqual(["Floating"], parsed["layouts"])
        self.assertEqual(1, parsed["states"][0]["selected"])
        self.assertEqual([0, 1, 0, 0], parsed["states"][0]["raw"])

    def test_physical_gesture_slots_match_measured_capsule(self):
        slots = _MOD.floating_slots((0, 2185, 1080, 2400), _insets(statusTop=87), 2.75, 4)
        self.assertEqual((71, 2207, 305, 2378), slots[0])
        self.assertEqual((775, 2207, 1009, 2378), slots[-1])
        self.assertEqual([305, 540, 775], [slot[0] for slot in slots[1:]])
        self.assertTrue(all(slot[3] - slot[1] == 171 for slot in slots))

    def test_api35_gesture_and_three_button_bottom_inset(self):
        gesture = _MOD.floating_slots(
            (0, 2132, 1080, 2400),
            _insets(statusTop=128, navBottom=63, safeTop=128, safeBottom=63),
            2.625, 4,
        )
        three = _MOD.floating_slots(
            (0, 2069, 1080, 2400),
            _insets(statusTop=128, navBottom=126, safeTop=128, safeBottom=126),
            2.625, 4,
        )
        self.assertEqual((68, 2153, 304, 2316), gesture[0])
        self.assertEqual((68, 2090, 304, 2253), three[0])
        self.assertEqual(163, gesture[0][3] - gesture[0][1])
        self.assertLess(three[0][3] + 126, 2400)

    def test_landscape_clears_safe_left_and_nav_right_insets(self):
        cutout = _MOD.floating_slots(
            (0, 812, 2400, 1080),
            _insets(statusTop=63, safeLeft=128, navBottom=63, safeTop=63, safeBottom=63),
            2.625, 4,
        )
        self.assertEqual((196, 833, 730, 996), cutout[0])
        self.assertEqual(2332, cutout[-1][2])
        nav = _MOD.floating_slots(
            (0, 875, 2400, 1080),
            _insets(statusTop=63, navRight=126, safeRight=126, safeTop=63, safeBottom=126),
            2.625, 4,
        )
        self.assertEqual((68, 896, 602, 1059), nav[0])
        self.assertEqual(2206, nav[-1][2])
        self.assertLessEqual(nav[-1][2], 2400 - 126)

    def test_narrow_display_keeps_four_48dp_targets(self):
        slots = _MOD.floating_slots(
            (0, 1332, 720, 1600),
            _insets(statusTop=85, navBottom=63, safeTop=85, safeBottom=63),
            2.625, 4,
        )
        self.assertEqual((68, 1353, 214, 1516), slots[0])
        self.assertEqual((214, 1353, 360, 1516), slots[1])
        self.assertTrue(all(slot[2] - slot[0] >= 48.0 * 2.625 - 1 for slot in slots))
        self.assertEqual(146, slots[0][2] - slots[0][0])


if __name__ == "__main__":
    unittest.main()
