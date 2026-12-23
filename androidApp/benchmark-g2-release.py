#!/usr/bin/env python3
"""RIN-95 equal-work Release benchmark for the G2 Android AGSL combined scene.

The probe runs the G2RegressionProbe combined composition with the RIN-95 wall-clock
stress driver: phase, layout and backdrop-shift transitions happen on the same time
axis for the no-glass baseline and AGSL glass modes. Each round is a fresh process
launch, 2 s warmup by default, then a 8 s measurement window; rounds alternate modes.

Metrics: raw gfxinfo framestats percentiles (FrameCompleted - IntendedVsync), the
system janky percentage, total frames per second, PSS/RSS, app-process CPU ticks and
battery temperature. GPU timing is not exposed by this device/OS and is not asserted.
Raw gfxinfo, meminfo and probe logs are stored next to performance.json.
"""
from __future__ import annotations

import argparse
import atexit
import datetime
import hashlib
import importlib.util
import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

PACKAGE = "moe.rinn.adaptiveglass.sample.android"
SCHEMA = "rin95.g2-release-benchmark.v1"
SCRIPT_DIR = Path(__file__).resolve().parent


def load_verifier_helpers():
    spec = importlib.util.spec_from_file_location("verify_g2_regression", SCRIPT_DIR / "verify-g2-regression.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


vg2 = load_verifier_helpers()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def median_or_none(values):
    clean = [value for value in values if isinstance(value, (int, float))]
    return round(statistics.median(clean), 2) if clean else None


def summarize_state_transitions(states: list[dict]) -> dict:
    """Describe the state-change workload observed in one measurement window."""
    layouts = []
    for state in states:
        if not layouts or layouts[-1] != state["layout"]:
            layouts.append(state["layout"])
    return {
        "stateLogs": len(states),
        "layoutSequence": layouts,
        "layoutChanges": max(0, len(layouts) - 1),
        "shiftChanges": sum(
            1 for before, after in zip(states, states[1:]) if before["shift"] != after["shift"]
        ),
    }


def parse_last_rects(log_text: str) -> dict[str, list[int]]:
    """Return the last probe-logged window-space rect for every g2 rect name."""
    rects: dict[str, list[int]] = {}
    for match in re.finditer(r"g2 rect (\w+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)", log_text):
        rects[match.group(1)] = [int(match.group(index)) for index in range(2, 6)]
    return rects


def parse_display_orientation(display_dump: str) -> int | None:
    match = re.search(r"mCurrentOrientation=(\d+)", display_dump)
    return int(match.group(1)) if match else None


def aggregate_perf(runs: list[dict]) -> dict:
    result = {"baseline": {}, "glass": {}}
    for mode in ("baseline", "glass"):
        selected = [run for run in runs if run["mode"] == mode]
        result[mode] = {
            "rounds": len(selected),
            "perRound": {
                "p50Ms": [run["framestats"]["p50"] for run in selected],
                "p90Ms": [run["framestats"]["p90"] for run in selected],
                "p95Ms": [run["framestats"]["p95"] for run in selected],
                "p99Ms": [run["framestats"]["p99"] for run in selected],
                "jankyPercent": [run["janky_percent"] for run in selected],
                "totalFrames": [run["total_frames"] for run in selected],
                "framesPerSecond": [run["frames_per_second"] for run in selected],
                "pssKb": [run["pss_kb"] for run in selected],
                "cpuPercentOneCore": [run["process_cpu_percent_one_core"] for run in selected],
                "batteryTemperatureC": [run["battery_temperature_c"] for run in selected],
            },
            "median": {
                "p50Ms": median_or_none([run["framestats"]["p50"] for run in selected]),
                "p90Ms": median_or_none([run["framestats"]["p90"] for run in selected]),
                "p95Ms": median_or_none([run["framestats"]["p95"] for run in selected]),
                "p99Ms": median_or_none([run["framestats"]["p99"] for run in selected]),
                "jankyPercent": median_or_none([run["janky_percent"] for run in selected]),
                "totalFrames": median_or_none([run["total_frames"] for run in selected]),
                "framesPerSecond": median_or_none([run["frames_per_second"] for run in selected]),
                "pssKb": median_or_none([run["pss_kb"] for run in selected]),
                "cpuPercentOneCore": median_or_none(
                    [run["process_cpu_percent_one_core"] for run in selected]
                ),
                "batteryTemperatureC": median_or_none(
                    [run["battery_temperature_c"] for run in selected]
                ),
            },
        }
    baseline = result["baseline"]["median"]
    glass = result["glass"]["median"]
    if baseline.get("p50Ms") and glass.get("p50Ms"):
        result["comparison"] = {
            "p50RatioGlassOverBaseline": round(glass["p50Ms"] / baseline["p50Ms"], 2),
            "p90RatioGlassOverBaseline": round(glass["p90Ms"] / baseline["p90Ms"], 2)
            if baseline.get("p90Ms")
            else None,
            "p95RatioGlassOverBaseline": round(glass["p95Ms"] / baseline["p95Ms"], 2)
            if baseline.get("p95Ms")
            else None,
            "jankyDeltaPercentagePoints": round(
                glass["jankyPercent"] - baseline["jankyPercent"], 2
            )
            if glass.get("jankyPercent") is not None and baseline.get("jankyPercent") is not None
            else None,
            "framesPerSecondRatioGlassOverBaseline": round(
                glass["framesPerSecond"] / baseline["framesPerSecond"], 2
            )
            if baseline.get("framesPerSecond")
            else None,
        }
    return result


def validate_runs(runs: list[dict], expected_seconds: float) -> list[str]:
    failures = []
    for run in runs:
        label = f"{run['mode']}-r{run['round']}"
        if run.get("seconds", 0) < expected_seconds * 0.85:
            failures.append(f"{label}: measurement window too short: {run.get('seconds')}")
        if run.get("total_frames", 0) < 20:
            failures.append(f"{label}: too few rendered frames: {run.get('total_frames')}")
        stats = run.get("framestats", {})
        if stats.get("valid_rows", 0) < 30:
            failures.append(f"{label}: too few valid framestats rows: {stats.get('valid_rows')}")
        if not stats.get("p50"):
            failures.append(f"{label}: missing framestats p50")
        if not run.get("pss_kb"):
            failures.append(f"{label}: missing PSS")
        if not run.get("time_driven_marker"):
            failures.append(f"{label}: missing time-driven stress marker")
        if run.get("state", {}).get("baseline") != (run["mode"] == "baseline"):
            failures.append(f"{label}: measured state does not match mode")
        if not run.get("state", {}).get("stress"):
            failures.append(f"{label}: stress stopped during measurement")
        if run.get("workload", {}).get("layoutChanges", 0) < 1:
            failures.append(f"{label}: no time-driven layout transition observed")
        if run.get("displayOrientation") != "portrait":
            failures.append(f"{label}: measured window was not portrait: {run.get('displayOrientation')}")
        rects = run.get("workload", {}).get("glassRects", {})
        expected_rects = (
            ("toolbar", "container", "surface", "button", "icon", "fab")
            if run["mode"] == "glass"
            else ("button", "icon", "fab")
        )
        for name in expected_rects:
            rect = rects.get(name)
            if not rect or rect[2] - rect[0] <= 0 or rect[3] - rect[1] <= 0:
                failures.append(f"{label}: missing/empty portrait glass rect: {name}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--serial", required=True, help="dedicated Android device serial")
    parser.add_argument("--apk", required=True, type=Path, help="installable APK (Release is expected)")
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--seconds", type=float, default=8.0)
    parser.add_argument("--warmup-seconds", type=float, default=2.0)
    parser.add_argument(
        "--precondition-seconds",
        type=float,
        default=30.0,
        help="glass stress run before rounds to reach a stable device/GPU load state; 0 disables",
    )
    parser.add_argument("--build-type", default="release")
    parser.add_argument(
        "--apk-source-commit",
        default=None,
        help="optional git commit that produced the APK, recorded in artifact provenance",
    )
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--repo-root", type=Path, default=SCRIPT_DIR.parent)
    args = parser.parse_args()

    apk = args.apk.resolve()
    if not apk.is_file():
        parser.error(f"APK not found: {apk}")
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    local_sha = sha256_file(apk)

    def adb(*command: str, timeout: int = 90, check: bool = True):
        result = subprocess.run(
            [args.adb, "-s", args.serial, *command],
            capture_output=True,
            timeout=timeout,
            check=check,
        )
        return result

    def shell(*command: str, timeout: int = 45, check: bool = True) -> str:
        return adb("shell", *command, timeout=timeout, check=check).stdout.decode(
            "utf-8", errors="replace"
        ).strip()

    def prop(name: str) -> str:
        return shell("getprop", name)

    def wake() -> None:
        shell("input", "keyevent", "KEYCODE_WAKEUP", check=False)
        shell("wm", "dismiss-keyguard", check=False)

    def display_orientation() -> int | None:
        return parse_display_orientation(shell("dumpsys", "display", check=False))

    def probe_log() -> str:
        return shell("logcat", "-d", "-v", "brief", "-s", "AGProbe:I")

    def states() -> list[dict]:
        return vg2.parse_probe_states(probe_log())

    def wait_state(predicate, description: str, timeout_s: float = 30.0) -> dict:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            parsed = states()
            if parsed and predicate(parsed[-1]):
                return parsed[-1]
            time.sleep(0.25)
        raise RuntimeError(
            f"Timed out waiting for {description}; log tail:\n{probe_log()[-1500:]}"
        )

    def launch(mode: str) -> dict:
        shell("am", "force-stop", PACKAGE)
        shell("logcat", "-c")
        shell(
            "am",
            "start",
            "-W",
            "-n",
            f"{PACKAGE}/.MainActivity",
            "--ez",
            "g2-regression-probe",
            "true",
            "--ez",
            "g2-stress",
            "true",
            "--ez",
            "g2-time-driven",
            "true",
            "--ez",
            "g2-baseline",
            "true" if mode == "baseline" else "false",
            timeout=60,
        )
        state = wait_state(
            lambda current: current["stress"]
            and current["baseline"] == (mode == "baseline")
            and current["material"] == "AndroidAgsl"
            and current["visible"]
            and current["enabled"],
            f"{mode} time-driven stress state",
            timeout_s=45.0,
        )
        return state

    # Install and verify the exact bytes that Android will execute.
    printed_sha = None
    try:
        adb("install", "-r", str(apk), timeout=240)
        path_line = shell("pm", "path", PACKAGE)
        installed_path = path_line.removeprefix("package:").strip()
        if not installed_path:
            raise RuntimeError(f"pm path did not report an installed APK: {path_line!r}")
        printed_sha = shell("sha256sum", installed_path).split()[0]
        if printed_sha.lower() != local_sha.lower():
            raise RuntimeError(
                f"Installed APK SHA-256 mismatch: local={local_sha} installed={printed_sha}"
            )
    except subprocess.CalledProcessError as error:
        print((error.stdout or b"").decode("utf-8", "replace"), file=sys.stderr)
        print((error.stderr or b"").decode("utf-8", "replace"), file=sys.stderr)
        raise

    rotation_backup = None

    def restore_rotation() -> None:
        nonlocal rotation_backup
        if rotation_backup is None:
            return
        backup = rotation_backup
        rotation_backup = None
        try:
            for key, value in backup.items():
                if value.isdigit():
                    shell("settings", "put", "system", key, value, check=False)
        except Exception:
            pass

    atexit.register(restore_rotation)
    wake()
    time.sleep(0.5)
    rotation_before = {
        "accelerometer_rotation": shell(
            "settings", "get", "system", "accelerometer_rotation", check=False
        ),
        "user_rotation": shell("settings", "get", "system", "user_rotation", check=False),
    }
    display_orientation_before = display_orientation()
    rotation_backup = dict(rotation_before)
    shell("settings", "put", "system", "accelerometer_rotation", "0")
    shell("settings", "put", "system", "user_rotation", "0")
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline and display_orientation() != 0:
        time.sleep(0.25)
    display_orientation_after_lock = display_orientation()
    if display_orientation_after_lock != 0:
        raise RuntimeError(
            "Could not lock the dedicated device to portrait ROTATION_0; "
            f"mCurrentOrientation={display_orientation_after_lock}"
        )
    temperature_before = vg2.parse_battery_temperature(shell("dumpsys", "battery"))
    git = vg2.git_provenance(args.repo_root)
    clk_tck_text = shell("getconf", "CLK_TCK", check=False)
    clk_tck = int(clk_tck_text) if clk_tck_text.isdigit() else 100
    settings = {}
    for namespace, key in (
        ("global", "window_animation_scale"),
        ("global", "transition_animation_scale"),
        ("global", "animator_duration_scale"),
        ("system", "font_scale"),
        ("system", "screen_brightness_mode"),
        ("system", "screen_brightness"),
        ("system", "screen_off_timeout"),
    ):
        settings[f"{namespace}.{key}"] = shell("settings", "get", namespace, key, check=False)

    environment = {
        "manufacturer": prop("ro.product.manufacturer"),
        "model": prop("ro.product.model"),
        "device": prop("ro.product.device"),
        "androidRelease": prop("ro.build.version.release"),
        "sdk": prop("ro.build.version.sdk"),
        "cpuAbi": prop("ro.product.cpu.abi"),
        "buildType": prop("ro.build.type"),
        "buildTags": prop("ro.build.tags"),
        "buildFingerprint": prop("ro.build.fingerprint"),
        "hardwareEgl": prop("ro.hardware.egl"),
        "socModel": prop("ro.soc.model") or prop("ro.board.platform"),
        "wmSize": shell("wm", "size"),
        "wmDensity": shell("wm", "density"),
        "displayDensity": prop("ro.sf.lcd_density"),
        "refreshrateHint": "60Hz-class physical panel; timestamps come from SurfaceFlinger vsync",
        "clockTicksPerSecond": clk_tck,
        "settingsAtStart": settings,
        "rotationSettingsBefore": rotation_before,
        "displayOrientationBefore": display_orientation_before,
        "screenOrientation": "portrait (ROTATION_0); auto-rotate locked during run and restored afterwards",
        "batteryTemperatureAtStartC": temperature_before,
    }
    if args.precondition_seconds > 0:
        launch("glass")
        time.sleep(args.precondition_seconds)
        environment["preconditionSeconds"] = args.precondition_seconds
        environment["batteryTemperatureAfterPreconditionC"] = vg2.parse_battery_temperature(
            shell("dumpsys", "battery")
        )
        shell("am", "force-stop", PACKAGE)
        shell("logcat", "-c")
        print(
            f"precondition {args.precondition_seconds}s glass: "
            f"temp={environment['batteryTemperatureAfterPreconditionC']}C",
            flush=True,
        )
    else:
        environment["preconditionSeconds"] = 0
    source = {
        "commit": git.get("commit"),
        "workingTreeDirty": git.get("working_tree_dirty"),
        "changedPaths": git.get("changed_paths", []),
    }
    artifact = {
        "apkFile": apk.name,
        "apkSha256": local_sha,
        "installedPathSha256": printed_sha,
        "buildType": args.build_type,
        "sourceCommit": args.apk_source_commit,
    }

    runs = []
    try:
        for round_index in range(1, args.rounds + 1):
            modes = ("baseline", "glass") if round_index % 2 == 1 else ("glass", "baseline")
            for mode in modes:
                label = f"g2-release-{mode}-r{round_index}"
                state_before = launch(mode)
                time.sleep(args.warmup_seconds)
                wait_state(
                    lambda current, wanted=mode: current["stress"]
                    and current["baseline"] == (wanted == "baseline"),
                    f"{label} after warmup",
                    timeout_s=20.0,
                )
                time_driven_marker = "g2 stress clock=time" in probe_log()
                warmup_log = probe_log()
                warmup_rects = parse_last_rects(warmup_log)
                (evidence / f"{label}-warmup-state.log").write_text(warmup_log, encoding="utf-8")
                pid = shell("pidof", PACKAGE)
                stat_before = (
                    adb("exec-out", "cat", f"/proc/{pid}/stat").stdout.decode("utf-8", "replace")
                    if pid.isdigit()
                    else ""
                )
                ticks_before = vg2.parse_proc_cpu_ticks(stat_before) if stat_before else None
                shell("dumpsys", "gfxinfo", PACKAGE, "reset")
                shell("logcat", "-c")
                started = time.monotonic()
                time.sleep(args.seconds)
                elapsed = round(time.monotonic() - started, 2)
                stat_after = (
                    adb("exec-out", "cat", f"/proc/{pid}/stat").stdout.decode("utf-8", "replace")
                    if pid.isdigit()
                    else ""
                )
                ticks_after = vg2.parse_proc_cpu_ticks(stat_after) if stat_after else None
                gfx_text = adb(
                    "exec-out", "dumpsys", "gfxinfo", PACKAGE, "framestats"
                ).stdout.decode("utf-8", "replace")
                meminfo = adb("exec-out", "dumpsys", "meminfo", PACKAGE).stdout.decode(
                    "utf-8", "replace"
                )
                battery = shell("dumpsys", "battery")
                window_log = probe_log()
                states_in_window = vg2.parse_probe_states(window_log)
                state_after = states_in_window[-1] if states_in_window else state_before
                workload = summarize_state_transitions(states_in_window)
                # Some components are only placed when the process starts (before the
                # measurement log is cleared) and only log their rect again when their
                # placement changes. Merge the warmup and window logs so every required
                # G2 element is accounted for; the window value wins when present.
                workload["glassRects"] = {**warmup_rects, **parse_last_rects(window_log)}
                orientation_now = display_orientation()
                orientation_label = "portrait" if orientation_now == 0 else f"rotation-{orientation_now}"
                metrics = vg2.parse_gfxinfo(gfx_text)
                cpu_percent = (
                    round((ticks_after - ticks_before) / clk_tck / elapsed * 100.0, 2)
                    if ticks_before is not None and ticks_after is not None and elapsed > 0
                    else None
                )

                (evidence / f"{label}-gfxinfo.txt").write_text(gfx_text, encoding="utf-8")
                (evidence / f"{label}-meminfo.txt").write_text(meminfo, encoding="utf-8")
                (evidence / f"{label}-state.log").write_text(window_log, encoding="utf-8")

                run = {
                    "round": round_index,
                    "mode": mode,
                    "label": label,
                    "seconds": elapsed,
                    "pid": int(pid) if pid.isdigit() else pid,
                    "total_frames": metrics["total_frames"],
                    "janky_frames": metrics["janky_frames"],
                    "janky_percent": metrics["janky_percent"],
                    "frames_per_second": round(metrics["total_frames"] / elapsed, 2)
                    if elapsed > 0
                    else None,
                    "system_percentiles_ms": metrics["system_percentiles_ms"],
                    "framestats": metrics["framestats"],
                    "missed_vsync": metrics["missed_vsync"],
                    "slow_ui_thread": metrics["slow_ui_thread"],
                    "slow_draw_commands": metrics["slow_draw_commands"],
                    "pss_kb": vg2.parse_pss_kb(meminfo),
                    "rss_kb": vg2.parse_rss_kb(meminfo),
                    "battery_temperature_c": vg2.parse_battery_temperature(battery),
                    "cpu_ticks_delta": (
                        ticks_after - ticks_before
                        if ticks_before is not None and ticks_after is not None
                        else None
                    ),
                    "clk_tck": clk_tck,
                    "process_cpu_percent_one_core": cpu_percent,
                    "time_driven_marker": time_driven_marker,
                    "displayOrientation": orientation_label,
                    "workload": workload,
                    "state": state_after,
                    "files": {
                        "gfxinfo": f"{label}-gfxinfo.txt",
                        "meminfo": f"{label}-meminfo.txt",
                        "stateLog": f"{label}-state.log",
                        "warmupStateLog": f"{label}-warmup-state.log",
                    },
                }
                (evidence / f"{label}.json").write_text(
                    json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8"
                )
                runs.append(run)
                print(
                    f"{label} seconds={elapsed} frames={run['total_frames']} "
                    f"fps={run['frames_per_second']} p50={run['framestats'].get('p50')} "
                    f"p90={run['framestats'].get('p90')} p95={run['framestats'].get('p95')} "
                    f"janky={run['janky_percent']}% pss={run['pss_kb']}kB "
                    f"cpu={cpu_percent}% temp={run['battery_temperature_c']}C "
                    f"layoutChanges={run['workload']['layoutChanges']} "
                    f"shiftChanges={run['workload']['shiftChanges']} "
                    f"glassRects={len(workload['glassRects'])} orientation={orientation_label}",
                    flush=True,
                )
    finally:
        try:
            shell("am", "force-stop", PACKAGE, check=False)
        except Exception:
            pass
        restore_rotation()

    failures = validate_runs(runs, args.seconds)
    aggregate = aggregate_perf(runs)
    performance = {
        "schema": SCHEMA,
        "generatedAtUtc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "method": {
            "buildType": args.build_type,
            "scene": "G2RegressionProbe combined scene; RIN-95 wall-clock stress driver",
            "workload": (
                "shared striped-backdrop phase via elapsed frame time (1.08 phase/s), "
                "layout cycle every 1.5 s, backdrop shift toggle every 0.8 s; "
                "same sequence for baseline and glass"
            ),
            "rounds": args.rounds,
            "warmupSeconds": args.warmup_seconds,
            "measurementSeconds": args.seconds,
            "preconditionSeconds": args.precondition_seconds,
            "orientation": "portrait ROTATION_0 (auto-rotate locked for the run and restored)",
            "modeOrder": "alternating baseline/glass by round; fresh process per run",
            "frameMetric": "(FrameCompleted - IntendedVsync) / 1e6 from gfxinfo framestats; raw window keeps the last <=120 frames",
            "jankyMetric": "dumpsys gfxinfo Janky frames percentage",
            "cpu": "/proc/<pid>/stat utime+stime delta / CLK_TCK / elapsed; app process only, percent of one core",
            "gpu": "not measured: no reliable per-frame GPU timing was exposed on this API 34 user build",
            "memory": "dumpsys meminfo TOTAL PSS/RSS snapshots at the end of each window; short observation, not a leak test",
        },
        "artifact": artifact,
        "source": source,
        "environment": environment,
        "runs": runs,
        "aggregate": aggregate,
        "validityFailures": failures,
        "passed": not failures,
    }
    (evidence / "performance.json").write_text(
        json.dumps(performance, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({"aggregate": aggregate, "validityFailures": failures, "passed": not failures}, indent=2))
    if failures:
        raise SystemExit("RIN-95 benchmark validity failed: " + "; ".join(failures))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
