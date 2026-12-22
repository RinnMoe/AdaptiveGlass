"""Focused unit tests for the Android navigation probe verification helpers."""

import importlib.util
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

_SCRIPT_PATH = Path(__file__).with_name("verify-navigation-probe.py")
_SPEC = importlib.util.spec_from_file_location("verify_navigation_probe", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


class NavigationProbeEvidenceTest(unittest.TestCase):
    def test_parse_probe_logs_and_counts_summary(self):
        log = "\n".join(
            [
                "I/AGNavProbe( 42): t=10 state platform=AndroidAgsl host=AndroidBackdrop actual=AndroidAgsl "
                "selected=1 history=0,2 dark=true enabled=false phase=3 Counts: raw=1,2,0,1 accepted=1,1,0,0 reselect=4 back=2",
                "I/AGNavProbe( 42): t=11 rect window 0 0 1080 2400",
                "I/AGNavProbe( 42): t=12 rect bar 0 2180 1080 2400",
                "I/AGNavProbe( 42): t=13 scroll 170",
                "I/AGNavProbe( 42): t=14 insets statusTop=87 navLeft=0 navRight=0 navBottom=0 safeLeft=0 safeTop=87 safeRight=0 safeBottom=0",
                "I/AGNavProbe( 42): t=15 padding start=0 top=87 end=0 bottom=220",
                "I/AGNavProbe( 42): t=16 host created restored=true",
            ]
        )
        parsed = _MOD.parse_probe_log(log)
        self.assertEqual(1, len(parsed["states"]))
        state = parsed["states"][0]
        self.assertEqual("AndroidAgsl", state["platform"])
        self.assertEqual("AndroidBackdrop", state["host"])
        self.assertEqual(1, state["selected"])
        self.assertEqual([0, 2], state["history"])
        self.assertTrue(state["dark"])
        self.assertFalse(state["enabled"])
        self.assertEqual(3, state["phase"])
        self.assertEqual([1, 2, 0, 1], state["raw"])
        self.assertEqual([1, 1, 0, 0], state["accepted"])
        self.assertEqual(4, state["reselect"])
        self.assertEqual(2, state["back"])
        self.assertEqual((0, 2180, 1080, 2400), parsed["rects"]["bar"][-1])
        self.assertEqual(170, parsed["scroll"][-1])
        self.assertEqual(87, parsed["insets"][-1]["statusTop"])
        self.assertEqual(220, parsed["padding"][-1]["bottom"])
        self.assertEqual([True], parsed["host_created"])
        self.assertEqual(
            "Counts: raw=1,2,0,1 accepted=1,1,0,0 reselect=4 back=2",
            _MOD.counts_summary(state),
        )

    def test_none_history_and_malformed_lines_do_not_produce_state(self):
        parsed = _MOD.parse_probe_log(
            "noise state raw=1,2,3\n"
            "x state platform=AndroidVisualFallback host=AndroidBackdrop actual=AndroidVisualFallback "
            "selected=0 history=none dark=false enabled=true phase=0 "
            "Counts: raw=0,0,0,0 accepted=0,0,0,0 reselect=0 back=0\n"
        )
        self.assertEqual([], parsed["states"][0]["history"])
        self.assertEqual(1, len(parsed["states"]))
        self.assertEqual(0, len(_MOD.parse_probe_log("bad state line")["states"]))

    def test_item_root_climbs_from_label_to_selectable_ancestor(self):
        xml = (
            '<hierarchy>'
            '<node text="" content-desc="" clickable="false" bounds="[0,0][1080,2400]">'
            '<node text="" content-desc="" clickable="true" selected="false" enabled="true" '
            'focusable="true" bounds="[275,2180][528,2400]">'
            '<node text="Discover" content-desc="Discover destination" clickable="false" '
            'bounds="[328,2312][474,2356]" />'
            '</node>'
            '</node>'
            '</hierarchy>'
        ).encode("utf-8")
        nodes, parents = _MOD.parse_ui(xml)
        label = _MOD.find_label_node(nodes, "Discover destination")
        self.assertEqual("Discover", label.get("text"))
        root = _MOD.find_item_root(nodes, parents, "Discover destination", 1080, 48.0)
        self.assertEqual((275, 2180, 528, 2400), _MOD.node_bounds(root))
        self.assertEqual("true", root.get("clickable"))
        self.assertEqual("false", root.get("selected"))

    def test_missing_label_and_malformed_bounds_fail_closed(self):
        xml = (
            '<hierarchy><node text="Home" content-desc="Home destination" '
            'clickable="false" bounds="[0,0][10,10]" /></hierarchy>'
        ).encode("utf-8")
        nodes, parents = _MOD.parse_ui(xml)
        with self.assertRaises(AssertionError):
            _MOD.find_label_node(nodes, "Discover destination")
        with self.assertRaises(AssertionError):
            _MOD.find_item_root(nodes, parents, "Home destination", 1080, 132.0)
        with self.assertRaises(AssertionError):
            _MOD.node_bounds(ET.Element("node", {"bounds": "bad"}))
        self.assertEqual(
            "moe.rinn.adaptiveglass.sample.android/moe.rinn.adaptiveglass.sample.android.MainActivity",
            _MOD.parse_current_focus(
                "  mCurrentFocus=Window{123 u0 moe.rinn.adaptiveglass.sample.android/"
                "moe.rinn.adaptiveglass.sample.android.MainActivity}\n"
            ),
        )
        self.assertEqual("", _MOD.parse_current_focus("mCurrentFocus=null"))

    def test_find_text_node_normalizes_whitespace(self):
        nodes = list(
            ET.fromstring('<hierarchy><node text="  Shift   backdrop " bounds="[0,0][10,10]" /></hierarchy>').iter("node")
        )
        nodes = [node for node in nodes if node.get("text")]
        self.assertEqual("  Shift   backdrop ", _MOD.find_text_node(nodes, "Shift backdrop").get("text"))


if __name__ == "__main__":
    unittest.main()
