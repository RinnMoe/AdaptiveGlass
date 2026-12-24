import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).with_name("verify-g2-regression.py")
_SPEC = importlib.util.spec_from_file_location("verify_g2_regression", _PATH)
assert _SPEC is not None and _SPEC.loader is not None
verify_g2 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(verify_g2)


class StateAndMetricTest(unittest.TestCase):
    def test_parse_state_line(self):
        line = (
            "I/AGProbe (42): t=99 g2 state material=AndroidAgsl host=AndroidBackdrop "
            "platform=AndroidAgsl dark=false enabled=true baseline=false visible=true "
            "layout=Adjacent shift=false stress=false fontScale=150 "
            "Counts: backdrop=1 action=2 icon=3 nav=4 toolbar=5 fab=6 "
            "Raw callbacks: action=2 icon=3 nav=4 toolbar=5 fab=6"
        )
        state = verify_g2.parse_state_line(line)
        self.assertEqual(state["material"], "AndroidAgsl")
        self.assertEqual(state["fontScale"], 150)
        self.assertFalse(state["baseline"])
        self.assertEqual(
            state["counts"],
            {"backdrop": 1, "action": 2, "icon": 3, "nav": 4, "toolbar": 5, "fab": 6},
        )
        self.assertIsNone(verify_g2.parse_state_line("not a probe line"))
        self.assertEqual(
            state["raw"],
            {"action": 2, "icon": 3, "nav": 4, "toolbar": 5, "fab": 6},
        )

    def test_parse_focus_only_current_focus_and_scroll_values(self):
        window = (
            "  mCurrentFocus=Window{abc123 u0 moe.rinn.adaptiveglass.sample.android/"
            "moe.rinn.adaptiveglass.sample.android.MainActivity}\n"
            "  mFocusedApp=ActivityRecord{def u0 moe.rinn.adaptiveglass.sample.android/.OldActivity t1}\n"
        )
        self.assertEqual(
            verify_g2.parse_current_focus(window),
            "moe.rinn.adaptiveglass.sample.android/moe.rinn.adaptiveglass.sample.android.MainActivity",
        )
        self.assertEqual(verify_g2.parse_current_focus("mFocusedApp=x/y"), "")
        logs = "\n".join([
            "I/AGProbe: g2 scroll value=0",
            "I/AGProbe: g2 scroll value=128",
            "I/AGProbe: g2 scroll value=45",
        ])
        self.assertEqual(verify_g2.parse_scroll_values(logs), [0, 128, 45])
        self.assertEqual(verify_g2.parse_scroll_values("no scroll lines"), [])

    def test_stage_scroll_swipe_uses_stage_bounds(self):
        self.assertEqual(verify_g2.stage_scroll_swipe((33, 400, 1047, 1600)), (540, 1300, 800))
        self.assertEqual(verify_g2.stage_scroll_swipe((0, 100, 720, 900)), (360, 700, 366))
        with self.assertRaises(AssertionError):
            verify_g2.stage_scroll_swipe((10, 20, 10, 40))

    def test_parse_gfxinfo_filters_invalid_rows_and_keeps_summary(self):
        text = "\n".join([
            "Total frames rendered: 200",
            "Janky frames: 25 (12.50%)",
            "50th percentile: 14ms",
            "90th percentile: 31ms",
            "95th percentile: 57ms",
            "99th percentile: 150ms",
            "Number Missed Vsync: 2",
            "Number Slow UI thread: 3",
            "Number Slow issue draw commands: 4",
            "---PROFILEDATA---",
            "Flags,IntendedVsync,FrameCompleted",
            "0,1000000,11000000",
            "0,0,0",
            "0,2000000,5000000",
            "0,3000000,24000000",
            "0,4000000,0",
            "---PROFILEDATA---",
        ])
        parsed = verify_g2.parse_gfxinfo(text)
        self.assertEqual(parsed["total_frames"], 200)
        self.assertEqual(parsed["janky_frames"], 25)
        self.assertEqual(parsed["janky_percent"], 12.5)
        self.assertEqual(parsed["system_percentiles_ms"], {"p50": 14, "p90": 31, "p95": 57, "p99": 150})
        self.assertEqual(parsed["missed_vsync"], 2)
        self.assertEqual(parsed["framestats"]["rows"], 5)
        self.assertEqual(parsed["framestats"]["valid_rows"], 3)
        self.assertEqual(parsed["framestats"]["p50"], 10.0)
        self.assertEqual(parsed["framestats"]["max"], 21.0)

    def test_perf_validity_fails_closed_and_aggregate_uses_medians(self):
        bad = {
            "round": 1, "mode": "glass", "seconds": 1.0, "total_frames": 5,
            "framestats": {"valid_rows": 5, "p50": 0}, "pss_kb": 0,
        }
        failures = verify_g2.evaluate_perf_validity([bad], 8.0)
        self.assertGreaterEqual(len(failures), 4)
        good = []
        for round_index, baseline_ms, glass_ms in ((1, 10.0, 20.0), (2, 14.0, 26.0), (3, 12.0, 30.0)):
            for mode, value in (("baseline", baseline_ms), ("glass", glass_ms)):
                good.append({
                    "round": round_index, "mode": mode, "seconds": 8.0, "total_frames": 100,
                    "janky_percent": 0.0, "janky_frames": 0, "pss_kb": 1000,
                    "framestats": {"valid_rows": 120, "p50": value, "p90": value + 1},
                })
        self.assertEqual(verify_g2.evaluate_perf_validity(good, 8.0), [])
        aggregate = verify_g2.aggregate_perf(good)
        self.assertEqual(aggregate["baseline"]["median_ms_across_rounds"], [10.0, 14.0, 12.0])
        self.assertEqual(aggregate["comparison"]["baseline_median_of_round_medians_ms"], 12.0)
        self.assertEqual(aggregate["comparison"]["glass_median_of_round_medians_ms"], 26.0)
        self.assertEqual(aggregate["comparison"]["glass_over_baseline_median_ratio"], 2.17)

    def test_meminfo_and_battery_parsers(self):
        self.assertEqual(verify_g2.parse_pss_kb("TOTAL PSS: 12345 TOTAL RSS: 23456"), 12345)
        self.assertEqual(verify_g2.parse_rss_kb("TOTAL PSS: 12345 TOTAL RSS: 23456"), 23456)
        self.assertEqual(verify_g2.parse_battery_temperature("  temperature: 365\n"), 36.5)
        self.assertIsNone(verify_g2.parse_battery_temperature("no temperature"))
        stat = "26838 (.sample.android) R 1111 1111 0 0 -1 4194624 85490 0 0 0 4145 200 0 0 10 -10 26 0 0"
        self.assertEqual(verify_g2.parse_proc_cpu_ticks(stat), 4345)
        with self.assertRaises(ValueError):
            verify_g2.parse_proc_cpu_ticks("missing command terminator")


class UiNodeTest(unittest.TestCase):
    XML = b"""<?xml version="1.0" encoding="UTF-8"?>
    <hierarchy>
      <node class="android.view.View" clickable="true" enabled="false" bounds="[33,1748][473,1880]">
        <node class="android.widget.Button" clickable="false" enabled="true" bounds="[33,1748][473,1880]">
          <node class="android.widget.TextView" text="Collect" content-desc="" clickable="false" enabled="true" bounds="[224,1787][359,1842]" />
        </node>
      </node>
      <node class="android.view.View" text="" content-desc="G2 backdrop" clickable="true" enabled="true" bounds="[33,1198][1047,1737]" />
      <node class="android.widget.TextView" text="Counts: backdrop=0 action=0 icon=0 nav=0 toolbar=0 fab=0" clickable="false" enabled="true" bounds="[33,1891][1047,2001]" />
    </hierarchy>"""

    def test_clickable_ancestor_and_effective_enabled_state(self):
        nodes, parents = verify_g2.parse_ui(self.XML)
        text = verify_g2.find_node(nodes, parents, "Collect")
        self.assertEqual(text.get("text"), "Collect")
        ancestor = verify_g2.clickable_ancestor(text, parents)
        self.assertEqual(ancestor.get("clickable"), "true")
        self.assertFalse(verify_g2.node_enabled(text, parents))
        backdrop = verify_g2.find_node(nodes, parents, "G2 backdrop")
        self.assertTrue(verify_g2.node_enabled(backdrop, parents))
        self.assertEqual(verify_g2.node_bounds(backdrop), (33, 1198, 1047, 1737))
        self.assertTrue(verify_g2.has_text(nodes, "Counts: backdrop=0 action=0 icon=0 nav=0 toolbar=0 fab=0"))
        self.assertIsNone(verify_g2.find_node(nodes, parents, "Missing", required=False))
        with self.assertRaises(AssertionError):
            verify_g2.find_node(nodes, parents, "Missing")

    def test_text_normalization_handles_wrapped_counts(self):
        nodes, _ = verify_g2.parse_ui(b"""<hierarchy><node text="Counts: backdrop=0 action=0&#10; icon=0" /></hierarchy>""")
        self.assertTrue(verify_g2.has_text(nodes, "Counts: backdrop=0 action=0 icon=0"))
        self.assertTrue(verify_g2.has_text_containing(nodes, "backdrop=0 action=0"))


if __name__ == "__main__":
    unittest.main()
