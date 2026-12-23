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
            "state": {"baseline": False, "stress": True},
            "workload": {"layoutChanges": 1},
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


if __name__ == "__main__":
    unittest.main()
