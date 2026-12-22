"""Focused unit tests for the RIN-52 P2 Floating revision verifier helpers."""

import importlib.util
import unittest
from pathlib import Path

_SCRIPT_PATH = Path(__file__).with_name("verify-navigation-floating-revision.py")
_SPEC = importlib.util.spec_from_file_location("verify_navigation_floating_revision", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


class FloatingRevisionHelperTest(unittest.TestCase):
    def test_mixed_mask_has_exactly_one_disabled_item(self):
        self.assertEqual([True, False, True, True], _MOD.mixed_mask("partial"))
        self.assertEqual(1, _MOD.mixed_mask("partial").count(False))
        self.assertEqual([True, True, True, True], _MOD.mixed_mask("restored"))
        with self.assertRaises(ValueError):
            _MOD.mixed_mask("off")

    def test_rtl_semantic_slots_are_reversed_physical_slots(self):
        slots = _MOD._FLOATING.floating_slots(
            (0, 2185, 1080, 2400),
            {
                "statusTop": 87, "navLeft": 0, "navRight": 0, "navBottom": 0,
                "safeLeft": 0, "safeTop": 87, "safeRight": 0, "safeBottom": 0,
            },
            2.75,
            4,
        )
        rtl = _MOD.rtl_expected_slots(slots)
        self.assertEqual(list(reversed(slots)), rtl)
        self.assertEqual(slots[3], rtl[0])  # logical Home is physically rightmost in RTL
        self.assertEqual(slots[0], rtl[3])  # logical Profile is physically leftmost in RTL
        self.assertEqual(775, rtl[0][0])
        self.assertEqual(71, rtl[3][0])

    def test_mixed_log_label_parsing(self):
        log = (
            "I/AGNavProbe( 42): t=10 state platform=AndroidAgsl host=AndroidBackdrop actual=AndroidAgsl "
            "selected=0 history=none dark=false enabled=true phase=0 "
            "Counts: raw=0,0,0,0 accepted=0,0,0,0 reselect=0 back=0 layout=Floating mixed=partial\n"
        )
        self.assertEqual("partial", _MOD._mixed_from_log(log))
        self.assertEqual("restored", _MOD._mixed_from_log("... mixed=restored\n"))
        self.assertIsNone(_MOD._mixed_from_log("no mixed label"))


if __name__ == "__main__":
    unittest.main()
