import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).with_name("benchmark-g2-release.py")
_SPEC = importlib.util.spec_from_file_location("benchmark_g2_release", _PATH)
assert _SPEC is not None and _SPEC.loader is not None
benchmark = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(benchmark)


def _state(layout: str, shift: bool, baseline: bool) -> dict:
    return {"layout": layout, "shift": shift, "baseline": baseline, "stress": True}


class G2ReleaseBenchmarkHelperTest(unittest.TestCase):
    def test_summarize_state_transitions_counts_observed_workload(self):
        states = [
            _state("Adjacent", False, False),
            _state("Adjacent", True, False),
            _state("Overlap", True, False),
            _state("Overlap", False, False),
            _state("Overlap", True, False),
        ]
        summary = benchmark.summarize_state_transitions(states)
        self.assertEqual(summary["stateLogs"], 5)
        self.assertEqual(summary["layoutSequence"], ["Adjacent", "Overlap"])
        self.assertEqual(summary["layoutChanges"], 1)
        self.assertEqual(summary["shiftChanges"], 3)
        self.assertEqual(benchmark.summarize_state_transitions([]), {
            "stateLogs": 0,
            "layoutSequence": [],
            "layoutChanges": 0,
            "shiftChanges": 0,
        })

    def test_parse_last_rects_and_display_orientation(self):
        log = "\n".join([
            "I/AGProbe: g2 rect toolbar 0 0 1080 263",
            "I/AGProbe: g2 rect button 0 0 0 0",
            "I/AGProbe: g2 rect toolbar 0 0 1080 260",
            "I/AGProbe: g2 rect button 80 1560 300 1690",
        ])
        rects = benchmark.parse_last_rects(log)
        self.assertEqual(rects["toolbar"], [0, 0, 1080, 260])
        self.assertEqual(rects["button"], [80, 1560, 300, 1690])
        self.assertEqual(benchmark.parse_display_orientation("mCurrentOrientation=0"), 0)
        self.assertEqual(benchmark.parse_display_orientation("mCurrentOrientation=1"), 1)
        self.assertIsNone(benchmark.parse_display_orientation("no orientation"))

    def test_aggregate_perf_uses_round_medians_and_reports_ratio(self):
        def run(mode: str, p50: float, p90: float, janky: float) -> dict:
            return {
                "mode": mode,
                "framestats": {"p50": p50, "p90": p90, "p95": p90 + 1.0, "p99": p90 + 2.0},
                "janky_percent": janky,
                "total_frames": 100,
                "frames_per_second": 30.0,
                "pss_kb": 1000,
                "process_cpu_percent_one_core": 50.0,
                "battery_temperature_c": 31.0,
            }

        aggregate = benchmark.aggregate_perf([
            run("baseline", 15.0, 20.0, 2.0),
            run("glass", 60.0, 70.0, 30.0),
            run("glass", 50.0, 60.0, 20.0),
            run("baseline", 31.0, 40.0, 4.0),
        ])
        self.assertEqual(aggregate["baseline"]["median"]["p50Ms"], 23.0)
        self.assertEqual(aggregate["glass"]["median"]["p50Ms"], 55.0)
        self.assertEqual(aggregate["comparison"]["p50RatioGlassOverBaseline"], 2.39)
        self.assertEqual(aggregate["comparison"]["jankyDeltaPercentagePoints"], 22.0)
        self.assertEqual(aggregate["glass"]["perRound"]["p50Ms"], [60.0, 50.0])

    def test_validate_runs_rejects_missing_time_driven_marker_and_mode_mismatch(self):
        good = {
            "mode": "glass",
            "round": 1,
            "seconds": 8.0,
            "total_frames": 200,
            "framestats": {"valid_rows": 120, "p50": 60.0},
            "pss_kb": 1000,
            "time_driven_marker": True,
            "displayOrientation": "portrait",
            "state": {"baseline": False, "stress": True},
            "workload": {
                "layoutChanges": 1,
                "glassRects": {
                    "toolbar": [0, 0, 1080, 260],
                    "container": [300, 600, 780, 1000],
                    "surface": [400, 1100, 680, 1250],
                    "button": [80, 1300, 300, 1430],
                    "icon": [320, 1300, 420, 1400],
                    "fab": [950, 2000, 1050, 2100],
                },
            },
        }
        self.assertEqual(benchmark.validate_runs([good], 8.0), [])
        bad = dict(good)
        bad["time_driven_marker"] = False
        bad["state"] = {"baseline": True, "stress": False}
        bad["workload"] = {"layoutChanges": 0}
        failures = benchmark.validate_runs([bad], 8.0)
        self.assertTrue(any("time-driven stress marker" in item for item in failures))
        self.assertTrue(any("does not match mode" in item for item in failures))
        self.assertTrue(any("stress stopped" in item for item in failures))
        self.assertTrue(any("no time-driven layout transition" in item for item in failures))
        self.assertTrue(any("missing/empty portrait glass rect" in item for item in failures))

        landscape = dict(good)
        landscape["workload"] = {
            **good["workload"],
            "glassRects": {
                **good["workload"]["glassRects"],
                "toolbar": [0, 0, 2400, 263],
                "button": [0, 0, 0, 0],
            },
        }
        landscape["displayOrientation"] = "rotation-1"
        failures = benchmark.validate_runs([landscape], 8.0)
        self.assertTrue(any("not portrait" in item for item in failures))


if __name__ == "__main__":
    unittest.main()
