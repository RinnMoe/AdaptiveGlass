"""Exercise the RIN-51 G2 combined probe on one explicitly selected Android device."""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import statistics
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PACKAGE = "moe.rinn.adaptiveglass.sample.android"
TOOLBAR_LABELS = ("Back to projects", "Filter projects", "Create project")
REQUIRED_GLASS_LABELS = ("G2 workspace", "Collect", "Quick add", "Create item", *TOOLBAR_LABELS)
USAGE_LABEL = "G2 backdrop"
ZERO_COUNTS = {
    "backdrop": 0,
    "action": 0,
    "icon": 0,
    "nav": 0,
    "toolbar": 0,
    "fab": 0,
}
RAW_ZERO_COUNTS = {
    "action": 0,
    "icon": 0,
    "nav": 0,
    "toolbar": 0,
    "fab": 0,
}


def _load_helper(name: str, filename: str):
    path = Path(__file__).resolve().parent / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_SHOWCASE = _load_helper("_verify_showcase_emulator", "verify-showcase-emulator.py")
_CONTAINER = _load_helper("_verify_container_emulator", "verify-container-emulator.py")


def normalize_text(value: str | None) -> str:
    return " ".join((value or "").split())


def parse_ui(xml_bytes: bytes):
    root = ET.fromstring(xml_bytes)
    nodes = list(root.iter("node"))
    parents = {child: parent for parent in nodes for child in parent}
    return nodes, parents


def clickable_ancestor(node: ET.Element, parents: dict):
    current = node
    while current is not None:
        if current.get("clickable") == "true":
            return current
        current = parents.get(current)
    return None


def node_bounds(node: ET.Element) -> tuple[int, int, int, int]:
    match = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds") or "")
    if not match:
        raise AssertionError(f"Missing bounds: {node.get('bounds')!r}")
    return tuple(int(part) for part in match.groups())


def find_node(nodes, parents, label: str, required: bool = True):
    target = normalize_text(label)
    matches = [
        node for node in nodes
        if normalize_text(node.get("text")) == target
        or normalize_text(node.get("content-desc")) == target
    ]
    if not matches:
        if required:
            raise AssertionError(f"Missing UI node: {label!r}")
        return None
    for node in matches:
        if node.get("clickable") == "true" or clickable_ancestor(node, parents) is not None:
            return node
    return matches[0]


def has_text(nodes, value: str) -> bool:
    target = normalize_text(value)
    return any(
        normalize_text(node.get("text")) == target
        or normalize_text(node.get("content-desc")) == target
        for node in nodes
    )


def has_text_containing(nodes, fragment: str) -> bool:
    target = normalize_text(fragment)
    return any(target in normalize_text(node.get("text")) for node in nodes)


def node_enabled(node: ET.Element, parents: dict) -> bool:
    target = clickable_ancestor(node, parents)
    if target is None:
        target = node
    return target.get("enabled") == "true"


def parse_state_line(line: str):
    marker = "g2 state "
    index = line.find(marker)
    if index < 0:
        return None
    payload = line[index + len(marker):]
    before_counts, _, counts_and_raw = payload.partition("Counts: ")
    fields = dict(re.findall(r"(\w+)=([^\s]+)", before_counts))
    if "Counts:" not in payload:
        return None
    counts_text, _, raw_text = counts_and_raw.partition(" Raw callbacks: ")
    try:
        counts = {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", counts_text)}
    except ValueError:
        return None
    raw = {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", raw_text)} if raw_text else {}
    return {
        "material": fields.get("material", ""),
        "host": fields.get("host", ""),
        "platform": fields.get("platform", ""),
        "dark": fields.get("dark") == "true",
        "enabled": fields.get("enabled") == "true",
        "baseline": fields.get("baseline") == "true",
        "visible": fields.get("visible") == "true",
        "layout": fields.get("layout", ""),
        "shift": fields.get("shift") == "true",
        "stress": fields.get("stress") == "true",
        "fontScale": int(fields.get("fontScale", "0") or 0),
        "counts": counts,
        "raw": raw,
    }


def parse_probe_states(log_text: str) -> list[dict]:
    states = []
    for line in log_text.splitlines():
        parsed = parse_state_line(line)
        if parsed is not None:
            states.append(parsed)
    return states


def percentile(sorted_values: list[float], percent: float) -> float:
    if not sorted_values:
        raise ValueError("No values")
    rank = max(0, min(len(sorted_values) - 1, math.ceil(percent / 100.0 * len(sorted_values)) - 1))
    return sorted_values[rank]


def _metric_summary(values: list[float]) -> dict:
    values = sorted(values)
    if not values:
        return {"count": 0}
    return {
        "count": len(values),
        "min": round(values[0], 2),
        "p50": round(percentile(values, 50), 2),
        "p90": round(percentile(values, 90), 2),
        "p95": round(percentile(values, 95), 2),
        "p99": round(percentile(values, 99), 2),
        "max": round(values[-1], 2),
        "mean": round(sum(values) / len(values), 2),
    }


def parse_gfxinfo(text: str) -> dict:
    """Parse dumpsys gfxinfo summary and the last <=120 framestats rows.

    Frame duration is FrameCompleted - IntendedVsync in milliseconds. The
    system summary percentiles and the raw row window are preserved separately.
    """
    result: dict = {}
    total = re.search(r"Total frames rendered:\s*(\d+)", text)
    result["total_frames"] = int(total.group(1)) if total else 0
    janky = re.search(r"Janky frames:\s*(\d+)\s*\(([\d.]+)%\)", text)
    if janky:
        result["janky_frames"] = int(janky.group(1))
        result["janky_percent"] = float(janky.group(2))
    else:
        result["janky_frames"] = 0
        result["janky_percent"] = 0.0
    system_percentiles = {}
    for name, pattern in (
        ("p50", r"50th percentile:\s*(\d+)ms"),
        ("p90", r"90th percentile:\s*(\d+)ms"),
        ("p95", r"95th percentile:\s*(\d+)ms"),
        ("p99", r"99th percentile:\s*(\d+)ms"),
    ):
        match = re.search(pattern, text)
        if match:
            system_percentiles[name] = int(match.group(1))
    result["system_percentiles_ms"] = system_percentiles
    result["missed_vsync"] = int(re.search(r"Number Missed Vsync:\s*(\d+)", text).group(1)) if re.search(r"Number Missed Vsync:\s*(\d+)", text) else 0
    result["slow_ui_thread"] = int(re.search(r"Number Slow UI thread:\s*(\d+)", text).group(1)) if re.search(r"Number Slow UI thread:\s*(\d+)", text) else 0
    result["slow_draw_commands"] = int(re.search(r"Number Slow issue draw commands:\s*(\d+)", text).group(1)) if re.search(r"Number Slow issue draw commands:\s*(\d+)", text) else 0

    in_data = False
    header = None
    rows = []
    for line in text.splitlines():
        if line.strip() == "---PROFILEDATA---":
            if in_data:
                break
            in_data = True
            header = None
            continue
        if not in_data:
            continue
        parts = line.strip().split(",")
        if header is None:
            if "Flags" in parts and "IntendedVsync" in parts and "FrameCompleted" in parts:
                header = parts
            continue
        if header is None or len(parts) != len(header) or all(part == "" for part in parts):
            continue
        rows.append(dict(zip(header, parts)))

    durations = []
    for row in rows:
        try:
            intended = int(row["IntendedVsync"])
            completed = int(row["FrameCompleted"])
        except (KeyError, ValueError):
            continue
        if completed <= intended or intended <= 0:
            continue
        milliseconds = (completed - intended) / 1_000_000.0
        if 0.0 < milliseconds < 5000.0:
            durations.append(milliseconds)
    result["framestats"] = _metric_summary(durations)
    result["framestats"]["rows"] = len(rows)
    result["framestats"]["valid_rows"] = len(durations)
    return result


def parse_pss_kb(meminfo: str) -> int:
    match = re.search(r"TOTAL PSS:\s*(\d+)", meminfo)
    if not match:
        match = re.search(r"TOTAL\s+(\d+)\s+", meminfo)
    return int(match.group(1)) if match else 0


def parse_rss_kb(meminfo: str) -> int:
    match = re.search(r"TOTAL RSS:\s*(\d+)", meminfo)
    return int(match.group(1)) if match else 0


def parse_battery_temperature(battery: str) -> float | None:
    match = re.search(r"temperature:\s*(\d+)", battery)
    return round(int(match.group(1)) / 10.0, 1) if match else None


def parse_current_focus(dumpsys_window: str) -> str:
    """Return the window token from the mCurrentFocus declaration only."""
    match = re.search(r"mCurrentFocus=Window\{[^}]*\s([^\s}]+)\}", dumpsys_window)
    return match.group(1) if match else ""


def parse_scroll_values(log_text: str) -> list[int]:
    return [int(match.group(1)) for match in re.finditer(r"g2 scroll value=(-?\d+)", log_text)]


def stage_scroll_swipe(stage: tuple[int, int, int, int]) -> tuple[int, int, int]:
    """Return (x, start_y, end_y) for an upward scroll inside the probe stage."""
    stage_left, stage_top, stage_right, stage_bottom = stage
    height = stage_bottom - stage_top
    if height <= 0 or stage_right <= stage_left:
        raise AssertionError(f"Invalid stage bounds for scroll swipe: {stage}")
    x = (stage_left + stage_right) // 2
    start_y = stage_top + height * 3 // 4
    end_y = stage_top + height // 3
    return x, start_y, end_y


def git_provenance(repo_root: Path) -> dict:
    try:
        commit = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=20,
        ).stdout.strip()
        status = subprocess.run(
            ["git", "-C", str(repo_root), "status", "--porcelain"],
            check=True, capture_output=True, text=True, timeout=20,
        ).stdout.strip()
        return {"commit": commit, "working_tree_dirty": bool(status), "changed_paths": status.splitlines()[:20]}
    except Exception as error:
        return {"commit": None, "working_tree_dirty": None, "error": str(error)}


def parse_proc_cpu_ticks(stat: str) -> int:
    """Return utime + stime from /proc/<pid>/stat (fields after the command name)."""
    end = stat.rfind(")")
    if end < 0:
        raise ValueError("Missing command terminator")
    fields = stat[end + 2:].split()
    if len(fields) <= 12:
        raise ValueError("Short /proc stat")
    return int(fields[11]) + int(fields[12])


def evaluate_perf_validity(runs: list[dict], expected_seconds: float) -> list[str]:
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
    return failures


def aggregate_perf(runs: list[dict]) -> dict:
    result = {}
    for mode in ("baseline", "glass"):
        selected = [run for run in runs if run["mode"] == mode]
        result[mode] = {
            "rounds": len(selected),
            "median_ms_across_rounds": [run["framestats"]["p50"] for run in selected],
            "p90_ms_across_rounds": [run["framestats"]["p90"] for run in selected],
            "total_frames_across_rounds": [run["total_frames"] for run in selected],
            "janky_percent_across_rounds": [run["janky_percent"] for run in selected],
            "pss_kb_across_rounds": [run["pss_kb"] for run in selected],
        }
    if result["baseline"]["rounds"] and result["glass"]["rounds"]:
        baseline_median = statistics.median(result["baseline"]["median_ms_across_rounds"])
        glass_median = statistics.median(result["glass"]["median_ms_across_rounds"])
        result["comparison"] = {
            "baseline_median_of_round_medians_ms": round(baseline_median, 2),
            "glass_median_of_round_medians_ms": round(glass_median, 2),
            "glass_over_baseline_median_ratio": round(glass_median / baseline_median, 2) if baseline_median else None,
        }
    return result


def verify(
    adb: str,
    serial: str,
    apk: Path,
    evidence: Path,
    perf_rounds: int = 3,
    perf_seconds: float = 8.0,
    warmup_seconds: float = 2.0,
    skip_perf: bool = False,
    remediation_only: bool = False,
    helper_run=subprocess.run,
    apk_source_commit: str | None = None,
):
    def run(*args: str, timeout: int = 60, check: bool = True):
        return helper_run([adb, "-s", serial, *args], check=check, capture_output=True, timeout=timeout)

    def shell(*args: str, timeout: int = 40, check: bool = True) -> str:
        return run("shell", *args, timeout=timeout, check=check).stdout.decode("utf-8", errors="replace").strip()

    def exec_out(*args: str, timeout: int = 40) -> bytes:
        return run("exec-out", *args, timeout=timeout).stdout

    def logcat_probe() -> str:
        return shell("logcat", "-d", "-v", "brief", "-s", "AGProbe:I")

    def states() -> list[dict]:
        return parse_probe_states(logcat_probe())

    def wait_state(predicate, description: str, timeout_s: float = 15.0) -> dict:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            parsed = states()
            if parsed and predicate(parsed[-1]):
                return parsed[-1]
            time.sleep(0.25)
        raise AssertionError(f"Timed out waiting for {description}: {logcat_probe()[-1200:]}")

    def ui_nodes(label: str, timeout_s: float = 60.0, require_counts: bool = True):
        remote = f"/sdcard/rin51-{label}.xml"
        deadline = time.monotonic() + timeout_s
        last_error = ""
        while time.monotonic() < deadline:
            shell("rm", "-f", remote, check=False)
            dumped = shell("uiautomator", "dump", remote, "2>&1")
            if "dumped" in dumped.lower() or "UI hierchary" in dumped:
                xml = exec_out("cat", remote)
                try:
                    nodes, parents = parse_ui(xml)
                except ET.ParseError as error:
                    last_error = str(error)
                    time.sleep(0.4)
                    continue
                meaningful = any(
                    (node.get("text") or node.get("content-desc")) and node.get("package") == PACKAGE
                    for node in nodes
                )
                # SwiftShader API 35 can briefly return a prefix-only
                # accessibility tree while the glass scene re-lays out. The
                # counts summary is below the action row, so waiting for it
                # proves the dump reached the bottom of the probe.
                has_counts = any((node.get("text") or "").startswith("Counts:") for node in nodes)
                if len(nodes) > 3 and meaningful and (has_counts or not require_counts):
                    (evidence / f"{label}.xml").write_bytes(xml)
                    return nodes, parents
            last_error = dumped
            time.sleep(0.4)
        raise RuntimeError(f"uiautomator dump failed for {label}: {last_error}")

    def capture(label: str) -> Path:
        time.sleep(0.45)
        path = evidence / f"{label}.png"
        path.write_bytes(exec_out("screencap", "-p", timeout=30))
        return path

    def tap_node(node: ET.Element, parents: dict, wait_s: float = 0.35):
        target = clickable_ancestor(node, parents)
        if target is None:
            target = node
        left, top, right, bottom = node_bounds(target)
        shell("input", "tap", str((left + right) // 2), str((top + bottom) // 2))
        time.sleep(wait_s)

    def tap_label(label: str, wait_s: float = 0.35):
        nodes, parents = ui_nodes(f"lookup-{re.sub(r'[^a-z0-9]+', '-', label.lower()).strip('-')}")
        tap_node(find_node(nodes, parents, label), parents, wait_s)

    def wait_counts(expected: dict, description: str, timeout_s: float = 10.0) -> dict:
        return wait_state(lambda current: current["counts"] == expected, description, timeout_s)

    def wait_counts_raw(expected: dict, expected_raw: dict, description: str, timeout_s: float = 10.0) -> dict:
        return wait_state(
            lambda current: current["counts"] == expected and current.get("raw") == expected_raw,
            description,
            timeout_s,
        )

    def launch(*extra: str):
        shell("am", "force-stop", PACKAGE)
        shell("logcat", "-c")
        shell(
            "am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity",
            "--ez", "g2-regression-probe", "true", *extra, timeout=45,
        )

    def record_rects(log_text: str) -> dict:
        rects = {}
        for match in re.finditer(r"g2 rect (\w+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)", log_text):
            rects[match.group(1)] = tuple(int(match.group(i)) for i in range(2, 6))
        return rects

    def stage_mae(path_a: Path, path_b: Path, rect) -> float:
        return _CONTAINER.region_mae(_CONTAINER.decode_png(path_a), _CONTAINER.decode_png(path_b), rect)

    evidence.mkdir(parents=True, exist_ok=True)
    checks: dict = {}
    failures: list[str] = []
    metadata = {
        "serial": "<redacted>",
        "apk": apk.name,
        "apk_sha256": _SHOWCASE.sha256_file(apk),
        "source": git_provenance(Path(__file__).resolve().parent.parent),
        "apk_source_commit": apk_source_commit,
    }
    original_settings: dict[str, tuple[str, str]] = {}

    def set_setting(namespace: str, key: str, value: str):
        if key not in original_settings:
            original_settings[key] = (namespace, shell("settings", "get", namespace, key))
        shell("settings", "put", namespace, key, value)

    def restore_settings():
        for key, (namespace, value) in list(original_settings.items()):
            if not value or value == "null":
                shell("settings", "delete", namespace, key, check=False)
            else:
                shell("settings", "put", namespace, key, value, check=False)
        original_settings.clear()

    try:
        shell("input", "keyevent", "KEYCODE_WAKEUP")
        shell("wm", "dismiss-keyguard")
        screenshot_timeout = shell("settings", "get", "system", "screen_off_timeout")
        if screenshot_timeout.lstrip("-").isdigit() and int(screenshot_timeout) < 600000:
            set_setting("system", "screen_off_timeout", "900000")

        metadata.update({
            "model": shell("getprop", "ro.product.model"),
            "manufacturer": shell("getprop", "ro.product.manufacturer"),
            "android_release": shell("getprop", "ro.build.version.release"),
            "sdk": int(shell("getprop", "ro.build.version.sdk")),
            "fingerprint": shell("getprop", "ro.build.fingerprint"),
            "build_type": shell("getprop", "ro.build.type"),
            "abi": shell("getprop", "ro.product.cpu.abi"),
            "hardware": shell("getprop", "ro.hardware"),
            "soc_model": shell("getprop", "ro.soc.model"),
            "emulator_flag": shell("getprop", "ro.kernel.qemu"),
            "wm_size": shell("wm", "size"),
            "wm_density": shell("wm", "density"),
            "font_scale": shell("settings", "get", "system", "font_scale"),
            "animator_duration_scale": shell("settings", "get", "global", "animator_duration_scale"),
            "window_animation_scale": shell("settings", "get", "global", "window_animation_scale"),
            "transition_animation_scale": shell("settings", "get", "global", "transition_animation_scale"),
            "battery": shell("dumpsys", "battery"),
            "gles": shell("sh", "-c", "dumpsys SurfaceFlinger | grep -m1 GLES || true"),
        })
        metadata["is_emulator"] = metadata["emulator_flag"] == "1" or serial.startswith("emulator-")
        metadata["battery_temperature_c"] = parse_battery_temperature(metadata["battery"])
        api = metadata["sdk"]
        expected_material = "AndroidAgsl" if api >= 33 else "AndroidVisualFallback"
        expected_container = "native fusion" if api >= 33 else "fallback surfaces, no fusion"
        metadata["expected_material"] = expected_material
        if not remediation_only:
            (evidence / "environment.json").write_text(
                json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8",
            )

        helper_run([adb, "-s", serial, "install", "-r", str(apk.resolve())], check=True, capture_output=True, timeout=120)
        installed_sha, installed_path, readback_method, build_type = _SHOWCASE.read_installed_apk_sha256(adb, serial, PACKAGE)
        _SHOWCASE.verify_installed_apk_sha256(metadata["apk_sha256"], installed_sha)
        metadata.update({
            "installed_apk_sha256": installed_sha,
            "installed_apk_path": "<redacted-installed-base.apk>",
            "readback_method": readback_method,
            "installed_build_type": build_type,
        })
        if not remediation_only:
            (evidence / "environment.json").write_text(
                json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8",
            )

        if remediation_only:
            remediation_failures: list[str] = []
            shell("input", "keyevent", "KEYCODE_WAKEUP")
            shell("wm", "dismiss-keyguard")

            # Affected path 1: raw callbacks are incremented unconditionally by
            # every component onClick, so disabled-state taps can detect a
            # library mis-dispatch even though the accepted state is gated.
            launch()
            wait_state(
                lambda s: s["material"] == expected_material and s["enabled"] and not s["baseline"]
                and s["visible"] and s["layout"] == "Adjacent" and not s["stress"]
                and s["counts"] == ZERO_COUNTS and s.get("raw") == RAW_ZERO_COUNTS,
                "remediation initial state",
                timeout_s=30.0,
            )
            time.sleep(1.0)
            ui_nodes("remediation-initial")
            expected_counts = dict(ZERO_COUNTS)
            expected_raw = dict(RAW_ZERO_COUNTS)
            for label, key in (
                ("Back to projects", "nav"),
                ("Filter projects", "toolbar"),
                ("Collect", "action"),
                ("Quick add", "icon"),
                ("Create item", "fab"),
            ):
                nodes, parents = ui_nodes("remediation-before-" + key)
                tap_node(find_node(nodes, parents, label), parents)
                expected_counts[key] += 1
                expected_raw[key] += 1
                wait_counts_raw(expected_counts, expected_raw, f"remediation enabled {label}")
            nodes, parents = ui_nodes("remediation-before-disable")
            tap_node(find_node(nodes, parents, "Disable controls"), parents)
            wait_state(lambda s: not s["enabled"], "remediation disabled state")
            time.sleep(0.5)
            disabled_nodes, disabled_parents = ui_nodes("remediation-disabled")
            for label in TOOLBAR_LABELS + ("Collect", "Quick add", "Create item"):
                node = find_node(disabled_nodes, disabled_parents, label)
                if node_enabled(node, disabled_parents):
                    remediation_failures.append(f"{label} still reports enabled")
                tap_node(node, disabled_parents)
            time.sleep(0.6)
            disabled_state = states()[-1]
            if disabled_state["counts"] != expected_counts:
                remediation_failures.append(
                    f"Disabled controls changed accepted counts: {disabled_state['counts']}"
                )
            if disabled_state.get("raw") != expected_raw:
                remediation_failures.append(
                    f"Disabled controls dispatched raw callbacks: {disabled_state.get('raw')}"
                )
            capture("remediation-disabled")
            checks["disabledRawCallbacks"] = {
                "counts": expected_counts,
                "raw": expected_raw,
                "disabledStateCounts": disabled_state["counts"],
                "disabledStateRaw": disabled_state.get("raw"),
                "rawCounterSource": "unconditional onClick lambdas in G2RegressionProbe",
                "passed": not remediation_failures,
            }

            if metadata["is_emulator"]:
                checks["stressSwipeAndFocus"] = {
                    "skipped": "SwiftShader emulator stress input is not re-run in remediation; physical device covers it",
                }
                checks["animatorScalesZero"] = {
                    "skipped": "emulator; static/interaction recheck not repeated in remediation",
                }
            else:
                # Affected path 2: precise focused-window assertion and a
                # measurable scroll-offset change after the stress swipe.
                shell("logcat", "-c")
                launch("--ez", "g2-stress", "true")
                wait_state(
                    lambda s: s["stress"] and not s["baseline"] and s["counts"] == ZERO_COUNTS
                    and s.get("raw") == RAW_ZERO_COUNTS,
                    "remediation stress state",
                    timeout_s=25.0,
                )
                rects = None
                deadline = time.monotonic() + 8.0
                while time.monotonic() < deadline:
                    candidate = record_rects(logcat_probe())
                    if "button" in candidate and "stage" in candidate:
                        rects = candidate
                        break
                    time.sleep(0.2)
                if rects is None:
                    raise AssertionError("No stress geometry rects logged")
                button_left, button_top, button_right, button_bottom = rects["button"]
                shell("input", "tap", str((button_left + button_right) // 2), str((button_top + button_bottom) // 2))
                wait_counts_raw(
                    {**ZERO_COUNTS, "action": 1},
                    {**RAW_ZERO_COUNTS, "action": 1},
                    "remediation stress Collect tap",
                    timeout_s=30.0,
                )
                values = parse_scroll_values(logcat_probe())
                scroll_before = values[-1] if values else 0
                swipe_x, swipe_start_y, swipe_end_y = stage_scroll_swipe(rects["stage"])
                shell(
                    "input", "swipe",
                    str(swipe_x), str(swipe_start_y),
                    str(swipe_x), str(swipe_end_y),
                    "350",
                )
                scroll_after = scroll_before
                deadline = time.monotonic() + 10.0
                while time.monotonic() < deadline:
                    current_values = parse_scroll_values(logcat_probe())
                    if current_values and max(current_values) > scroll_before:
                        scroll_after = max(current_values)
                        break
                    time.sleep(0.2)
                if scroll_after <= scroll_before:
                    remediation_failures.append(
                        f"Stress swipe did not change scroll offset: {scroll_before} -> {scroll_after}"
                    )
                focus_dump = shell("dumpsys", "window")
                focus_token = parse_current_focus(focus_dump)
                focus_retained = focus_token.startswith(PACKAGE + "/")
                if not focus_retained:
                    remediation_failures.append(f"Current focused window is not probe activity: {focus_token!r}")
                (evidence / "remediation-stress-focus.txt").write_text(focus_dump, encoding="utf-8")
                capture("remediation-stress")
                checks["stressSwipeAndFocus"] = {
                    "collectTap": 1,
                    "rawActionCallbacks": 1,
                    "scrollBefore": scroll_before,
                    "scrollAfter": scroll_after,
                    "currentFocus": focus_token,
                    "focusRetained": focus_retained,
                    "swipeScrollChanged": scroll_after > scroll_before,
                }

                # Affected path 3: distinguish static interaction at animator
                # scales 0 from the diagnostic withFrameNanos stress loop.
                for key in ("animator_duration_scale", "window_animation_scale", "transition_animation_scale"):
                    set_setting("global", key, "0")
                launch("--ez", "g2-stress", "true")
                wait_state(
                    lambda s: s["stress"] and s["counts"] == ZERO_COUNTS and s.get("raw") == RAW_ZERO_COUNTS,
                    "remediation stress with animator scales zero",
                    timeout_s=25.0,
                )
                stress_first = states()[0]
                time.sleep(3.0)
                stress_states_zero = [s for s in states() if s["stress"]]
                stress_loop_advanced = any(
                    s["layout"] != stress_first["layout"] or s["shift"] != stress_first["shift"]
                    for s in stress_states_zero[1:]
                )
                launch()
                wait_state(
                    lambda s: s["enabled"] and not s["stress"] and s["counts"] == ZERO_COUNTS
                    and s.get("raw") == RAW_ZERO_COUNTS,
                    "remediation static probe with animator scales zero",
                    timeout_s=25.0,
                )
                time.sleep(0.6)
                anim_nodes, anim_parents = ui_nodes("remediation-animator-zero")
                for label in REQUIRED_GLASS_LABELS:
                    find_node(anim_nodes, anim_parents, label)
                tap_node(find_node(anim_nodes, anim_parents, "Collect"), anim_parents)
                wait_counts_raw(
                    {**ZERO_COUNTS, "action": 1},
                    {**RAW_ZERO_COUNTS, "action": 1},
                    "remediation Collect at animator scales zero",
                )
                checks["animatorScalesZero"] = {
                    "animatorScales": 0,
                    "controlsStillWork": True,
                    "diagnosticStressLoopAdvanced": stress_loop_advanced,
                    "note": "diagnostic withFrameNanos stress loop is a benchmark generator and is not asserted to honor system animator scale; no reduced-motion animation compliance claim",
                }
                restore_settings()
                time.sleep(0.3)

            result = {
                "metadata": metadata,
                "checks": checks,
                "failures": remediation_failures,
                "passed": not remediation_failures,
                "scope": "RIN-51 review remediation targeted paths only",
            }
            (evidence / "remediation.json").write_text(
                json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8",
            )
            if remediation_failures:
                raise AssertionError("G2 remediation verification failed: " + "; ".join(remediation_failures))
            return result

        # 1. Initial combined composition.
        launch()
        wait_state(
            lambda s: s["material"] == expected_material and s["enabled"] and not s["baseline"]
            and s["visible"] and s["layout"] == "Adjacent" and not s["stress"]
            and s["counts"] == ZERO_COUNTS and s.get("raw") == RAW_ZERO_COUNTS,
            "initial combined probe state",
            timeout_s=30.0,
        )
        time.sleep(2.5)
        nodes, parents = ui_nodes("01-initial")
        for label in REQUIRED_GLASS_LABELS + (USAGE_LABEL,):
            find_node(nodes, parents, label)
        for text in (
            "G2 regression probe",
            f"Path: {expected_material} / {expected_material}",
            "Theme: light · Controls: enabled",
            "Surfaces: shown · Layout: Adjacent",
            "Mode: glass · Stress: off · Font scale: 100%",
            f"Container: {expected_container}",
            "Counts: backdrop=0 action=0 icon=0 nav=0 toolbar=0 fab=0",
            "Raw callbacks: action=0 icon=0 nav=0 toolbar=0 fab=0",
        ):
            if not has_text(nodes, text):
                failures.append(f"Initial text missing: {text!r}")
        for label in TOOLBAR_LABELS + ("Quick add", "Create item"):
            if not node_enabled(find_node(nodes, parents, label), parents):
                failures.append(f"{label} not enabled initially")
        initial_path = capture("01-initial")
        initial_log = logcat_probe()
        (evidence / "probe-initial.log").write_text(initial_log, encoding="utf-8")
        rects = record_rects(initial_log)
        if "stage" not in rects:
            raise AssertionError("No stage rect logged by the probe")
        checks["initial"] = {
            "counts": ZERO_COUNTS,
            "raw": RAW_ZERO_COUNTS,
            "rects": {k: list(v) for k, v in rects.items()},
        }

        # 2. Single activations on every control plus tap-through behind the glass.
        expected_counts = dict(ZERO_COUNTS)
        expected_raw = dict(RAW_ZERO_COUNTS)
        for label, key in (
            ("Back to projects", "nav"),
            ("Filter projects", "toolbar"),
            ("Create project", "toolbar"),
            ("Collect", "action"),
            ("Quick add", "icon"),
            ("Create item", "fab"),
            ("G2 backdrop", "backdrop"),
        ):
            nodes, parents = ui_nodes("before-" + re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-"))
            tap_node(find_node(nodes, parents, label), parents)
            expected_counts[key] += 1
            if key != "backdrop":
                expected_raw[key] += 1
            wait_counts_raw(expected_counts, expected_raw, f"single activation {label}")
        after_nodes, _ = ui_nodes("02-after-interactions")
        expected_summary = (
            "Counts: backdrop={backdrop} action={action} icon={icon} nav={nav} toolbar={toolbar} fab={fab}".format(**expected_counts)
        )
        if not has_text(after_nodes, expected_summary):
            failures.append(f"UI counts summary missing after taps: {expected_summary}")
        expected_raw_summary = (
            "Raw callbacks: action={action} icon={icon} nav={nav} toolbar={toolbar} fab={fab}".format(**expected_raw)
        )
        if not has_text(after_nodes, expected_raw_summary):
            failures.append(f"UI raw callback summary missing after taps: {expected_raw_summary}")
        capture("02-after-interactions")
        checks["singleActivations"] = {"counts": expected_counts, "raw": expected_raw, "passed": not failures}

        # 3. Disabled controls reject taps while semantics report disabled.
        nodes, parents = ui_nodes("before-disable")
        tap_node(find_node(nodes, parents, "Disable controls"), parents)
        wait_state(lambda s: not s["enabled"], "disabled state")
        time.sleep(0.5)
        disabled_nodes, disabled_parents = ui_nodes("03-disabled")
        if not has_text(disabled_nodes, "Theme: light · Controls: disabled"):
            failures.append("Disabled status text missing")
        for label in TOOLBAR_LABELS + ("Collect", "Quick add", "Create item"):
            node = find_node(disabled_nodes, disabled_parents, label)
            if node_enabled(node, disabled_parents):
                failures.append(f"{label} still reports enabled in disabled state")
            tap_node(node, disabled_parents)
        time.sleep(0.6)
        if states()[-1]["counts"] != expected_counts:
            failures.append(f"Disabled controls changed accepted counts: {states()[-1]['counts']}")
        if states()[-1].get("raw") != expected_raw:
            failures.append(f"Disabled controls dispatched raw callbacks: {states()[-1].get('raw')}")
        capture("03-disabled")
        nodes, parents = ui_nodes("after-disabled")
        tap_node(find_node(nodes, parents, "Enable controls"), parents)
        wait_state(lambda s: s["enabled"], "re-enabled state")
        nodes, parents = ui_nodes("04-reenabled")
        for label in TOOLBAR_LABELS + ("Collect", "Quick add", "Create item"):
            if not node_enabled(find_node(nodes, parents, label), parents):
                failures.append(f"{label} did not re-enable")
        tap_node(find_node(nodes, parents, "Back to projects"), parents)
        expected_counts["nav"] += 1
        expected_raw["nav"] += 1
        wait_counts_raw(expected_counts, expected_raw, "re-enabled back tap")
        checks["disabledState"] = {
            "countsAfterDisabledTaps": expected_counts,
            "rawAfterDisabledTaps": expected_raw,
            "rawCounterSource": "unconditional onClick lambdas in G2RegressionProbe",
            "passed": not failures,
        }

        # 4. Theme and container layout transitions.
        nodes, parents = ui_nodes("before-theme")
        tap_node(find_node(nodes, parents, "Switch theme"), parents)
        wait_state(lambda s: s["dark"], "dark theme")
        time.sleep(0.5)
        dark_nodes, _ = ui_nodes("05-dark")
        if not has_text(dark_nodes, "Theme: dark · Controls: enabled"):
            failures.append("Dark theme status text missing")
        capture("05-dark")
        nodes, parents = ui_nodes("after-dark")
        tap_node(find_node(nodes, parents, "Switch theme"), parents)
        wait_state(lambda s: not s["dark"], "light theme restored")

        for layout, shot in (("Overlap", "06-overlap"), ("Separated", "07-separated"), ("Adjacent", None)):
            nodes, parents = ui_nodes(f"before-layout-{layout.lower()}")
            tap_node(find_node(nodes, parents, "Next layout"), parents)
            wait_state(lambda s, target=layout: s["layout"] == target, f"layout {layout}")
            time.sleep(0.4)
            if shot:
                capture(shot)
        nodes, parents = ui_nodes("before-shift")
        tap_node(find_node(nodes, parents, "Shift backdrop"), parents)
        wait_state(lambda s: s["shift"], "shifted backdrop")
        time.sleep(0.4)
        capture("08-shifted")
        nodes, parents = ui_nodes("after-shift")
        tap_node(find_node(nodes, parents, "Shift backdrop"), parents)
        wait_state(lambda s: not s["shift"], "backdrop unshifted")
        checks["themeAndLayout"] = {"path": expected_material, "layoutCycle": ["Adjacent", "Overlap", "Separated", "Adjacent"]}

        # 5. Remove/restore and repeated lifecycle cycles with PSS observations.
        nodes, parents = ui_nodes("before-remove")
        tap_node(find_node(nodes, parents, "Remove glass"), parents)
        wait_state(lambda s: not s["visible"], "glass removed")
        time.sleep(0.5)
        removed_nodes, removed_parents = ui_nodes("09-removed")
        for label in REQUIRED_GLASS_LABELS:
            if find_node(removed_nodes, removed_parents, label, required=False) is not None:
                failures.append(f"{label} still present after removing glass")
        removed_path = capture("09-removed")
        removed_mae = stage_mae(initial_path, removed_path, rects["stage"])
        if removed_mae < 3.0:
            failures.append(f"Glass removal did not visibly change stage: MAE {removed_mae}")
        nodes, parents = ui_nodes("after-remove")
        tap_node(find_node(nodes, parents, "Restore glass"), parents)
        wait_state(lambda s: s["visible"], "glass restored")
        time.sleep(1.0)
        restored_nodes, restored_parents = ui_nodes("10-restored")
        for label in REQUIRED_GLASS_LABELS:
            find_node(restored_nodes, restored_parents, label)
        restored_path = capture("10-restored")
        restored_mae = stage_mae(initial_path, restored_path, rects["stage"])
        if not states() or states()[-1]["counts"] != expected_counts or states()[-1].get("raw") != expected_raw:
            failures.append("Counts or raw callbacks changed across remove/restore")
        checks["removal"] = {
            "removedStageMae": removed_mae,
            "restoredStageMae": restored_mae,
        }

        mem_before = shell("dumpsys", "meminfo", PACKAGE)
        (evidence / "meminfo-before-cycles.txt").write_text(mem_before, encoding="utf-8")
        cycle_pss = [parse_pss_kb(mem_before)]
        for cycle in range(1, 4):
            nodes, parents = ui_nodes(f"before-cycle-{cycle}-remove")
            tap_node(find_node(nodes, parents, "Remove glass"), parents, 0.1)
            wait_state(lambda s: not s["visible"], f"cycle {cycle} removed")
            nodes, parents = ui_nodes(f"before-cycle-{cycle}-restore")
            tap_node(find_node(nodes, parents, "Restore glass"), parents, 0.1)
            wait_state(lambda s: s["visible"], f"cycle {cycle} restored")
            time.sleep(0.8)
            mem = shell("dumpsys", "meminfo", PACKAGE)
            (evidence / f"meminfo-after-cycle-{cycle}.txt").write_text(mem, encoding="utf-8")
            cycle_pss.append(parse_pss_kb(mem))
            if states()[-1]["counts"] != expected_counts or states()[-1].get("raw") != expected_raw:
                failures.append(f"Counts or raw callbacks changed after lifecycle cycle {cycle}")
        capture("11-restored-after-cycles")
        checks["lifecycleCycles"] = {"pssKb": cycle_pss, "deltaKb": cycle_pss[-1] - cycle_pss[0]}

        # 6. Baseline mode uses plain Material controls for same-scene comparison.
        nodes, parents = ui_nodes("before-baseline")
        tap_node(find_node(nodes, parents, "Baseline mode"), parents)
        wait_state(lambda s: s["baseline"], "baseline mode")
        time.sleep(0.7)
        baseline_nodes, baseline_parents = ui_nodes("12-baseline")
        if not has_text_containing(baseline_nodes, "Mode: no-glass baseline"):
            failures.append("Baseline status text missing")
        for label in ("Collect", "Quick add", "Create item", USAGE_LABEL):
            find_node(baseline_nodes, baseline_parents, label)
        baseline_path = capture("12-baseline")
        baseline_mae = stage_mae(initial_path, baseline_path, rects["stage"])
        if baseline_mae < 2.0:
            failures.append(f"Baseline mode did not visibly differ from glass: MAE {baseline_mae}")
        nodes, parents = ui_nodes("in-baseline")
        tap_node(find_node(nodes, parents, "Collect"), parents)
        expected_counts["action"] += 1
        expected_raw["action"] += 1
        wait_counts_raw(expected_counts, expected_raw, "baseline Collect tap")
        nodes, parents = ui_nodes("after-baseline-tap")
        tap_node(find_node(nodes, parents, "Glass mode"), parents)
        wait_state(lambda s: not s["baseline"], "glass mode restored")
        checks["baseline"] = {"stageMaeVsGlass": baseline_mae}

        # 7. Recreate resets probe state and rebuilds the combined composition.
        shell("logcat", "-c")
        nodes, parents = ui_nodes("before-recreate")
        tap_node(find_node(nodes, parents, "Recreate"), parents, 0.8)
        wait_state(
            lambda s: s["material"] == expected_material and s["counts"] == ZERO_COUNTS
            and s.get("raw") == RAW_ZERO_COUNTS
            and s["dark"] == False and s["enabled"] and s["visible"] and not s["baseline"],
            "fresh state after recreate",
            timeout_s=20.0,
        )
        time.sleep(1.0)
        recreated_nodes, recreated_parents = ui_nodes("14-recreated")
        for label in REQUIRED_GLASS_LABELS + (USAGE_LABEL,):
            find_node(recreated_nodes, recreated_parents, label)
        capture("14-recreated")
        checks["recreate"] = {"countsReset": True, "rawReset": True}

        # 8. Interaction while the stress animation is active. Software-rendered
        # emulators can queue input for tens of seconds under continuous AGSL
        # stress; the physical device covers this gesture path. Emulators still
        # cover transitions, disabled/removed states, font and reduced motion.
        if metadata["is_emulator"]:
            checks["stressInteraction"] = {
                "skipped": "SwiftShader emulator queues input under continuous AGSL stress; covered on physical device",
            }
        else:
            shell("logcat", "-c")
            launch("--ez", "g2-stress", "true")
            wait_state(
                lambda s: s["stress"] and not s["baseline"] and s["counts"] == ZERO_COUNTS
                and s.get("raw") == RAW_ZERO_COUNTS,
                "stress mode started",
                timeout_s=25.0,
            )
            time.sleep(1.0)
            button_left, button_top, button_right, button_bottom = rects["button"]
            shell("input", "tap", str((button_left + button_right) // 2), str((button_top + button_bottom) // 2))
            wait_counts_raw(
                {**ZERO_COUNTS, "action": 1},
                {**RAW_ZERO_COUNTS, "action": 1},
                "tap while stress animation active",
                timeout_s=30.0,
            )
            scroll_values_before = parse_scroll_values(logcat_probe())
            scroll_before = scroll_values_before[-1] if scroll_values_before else 0
            swipe_x, swipe_start_y, swipe_end_y = stage_scroll_swipe(rects["stage"])
            shell(
                "input", "swipe",
                str(swipe_x), str(swipe_start_y),
                str(swipe_x), str(swipe_end_y),
                "350",
            )
            scroll_after = scroll_before
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                values = parse_scroll_values(logcat_probe())
                if values and max(values) > scroll_before:
                    scroll_after = max(values)
                    break
                time.sleep(0.2)
            if scroll_after <= scroll_before:
                failures.append(f"Stress swipe did not change scroll offset: {scroll_before} -> {scroll_after}")
            focus_dump = shell("dumpsys", "window")
            focus_token = parse_current_focus(focus_dump)
            focus_retained = focus_token.startswith(PACKAGE + "/")
            if not focus_retained:
                failures.append(f"Current focused window is not the probe activity: {focus_token!r}")
            (evidence / "stress-focus.txt").write_text(focus_dump, encoding="utf-8")
            capture("15-stress-interaction")
            checks["stressInteraction"] = {
                "collectTap": 1,
                "rawActionCallbacks": 1,
                "swipePerformed": True,
                "scrollBefore": scroll_before,
                "scrollAfter": scroll_after,
                "currentFocus": focus_token,
                "focusRetained": focus_retained,
            }

        # 9. Large system font (1.5x), restored afterwards.
        set_setting("system", "font_scale", "1.5")
        shell("am", "force-stop", PACKAGE)
        launch()
        wait_state(lambda s: s["fontScale"] == 150, "font scale 150%", timeout_s=25.0)
        time.sleep(1.0)
        font_nodes, font_parents = ui_nodes("16-font150", require_counts=False)
        for label in ("G2 regression probe", "G2 workspace", "Create item", USAGE_LABEL):
            find_node(font_nodes, font_parents, label)
        capture("16-font150")
        # At 150% font the RIN-51 Raw callbacks line pushes the action row below the
        # fold. Scroll the probe's own scroll container, then check the actions.
        font_rects = record_rects(logcat_probe())
        if "stage" not in font_rects:
            font_rects = rects
        if "stage" not in font_rects:
            raise AssertionError("No stage rect logged for 150% font scroll")
        swipe_x, swipe_start_y, swipe_end_y = stage_scroll_swipe(font_rects["stage"])
        shell(
            "input", "swipe",
            str(swipe_x), str(swipe_start_y),
            str(swipe_x), str(swipe_end_y),
            "350",
        )
        time.sleep(0.6)
        font_nodes, font_parents = ui_nodes("16-font150-actions", require_counts=False)
        for label in ("Collect", "Quick add", "Create item"):
            find_node(font_nodes, font_parents, label)
        capture("16-font150-actions")
        nodes, parents = font_nodes, font_parents
        tap_node(find_node(nodes, parents, "Collect"), parents)
        wait_counts_raw(
            {**ZERO_COUNTS, "action": 1},
            {**RAW_ZERO_COUNTS, "action": 1},
            "Collect tap at 150% font",
        )
        checks["largeFont"] = {"fontScale": 150, "nodesPresent": True, "rawActionCallbacks": 1}
        restore_settings()
        time.sleep(0.5)

        # 10. Android "remove animations" preference; Android has no public
        # system Reduce Transparency switch for this AGSL path. This checks
        # static controls/layout under animator scales 0 and separately records
        # whether the diagnostic withFrameNanos stress loop keeps advancing;
        # it is not a reduced-motion compliance test for user-facing animation.
        for key in ("animator_duration_scale", "window_animation_scale", "transition_animation_scale"):
            set_setting("global", key, "0")
        launch("--ez", "g2-stress", "true")
        wait_state(
            lambda s: s["stress"] and s["counts"] == ZERO_COUNTS and s.get("raw") == RAW_ZERO_COUNTS,
            "stress probe with animator scales zero",
            timeout_s=25.0,
        )
        stress_first = states()[0]
        time.sleep(3.0)
        stress_states_zero = [s for s in states() if s["stress"]]
        stress_loop_advanced = any(
            s["layout"] != stress_first["layout"] or s["shift"] != stress_first["shift"]
            for s in stress_states_zero[1:]
        )
        launch()
        wait_state(lambda s: s["enabled"] and not s["stress"], "probe with animations disabled", timeout_s=25.0)
        time.sleep(0.8)
        anim_nodes, anim_parents = ui_nodes("17-reduced-motion")
        for label in REQUIRED_GLASS_LABELS:
            find_node(anim_nodes, anim_parents, label)
        tap_node(find_node(anim_nodes, anim_parents, "Collect"), anim_parents)
        wait_counts_raw(
            {**ZERO_COUNTS, "action": 1},
            {**RAW_ZERO_COUNTS, "action": 1},
            "Collect tap with animator scales zero",
        )
        nodes, parents = ui_nodes("after-reduced-motion-collect")
        tap_node(find_node(nodes, parents, "Next layout"), parents)
        wait_state(lambda s: s["layout"] == "Overlap", "layout change with animations disabled")
        capture("17-reduced-motion")
        checks["animatorScalesZero"] = {
            "animatorScales": 0,
            "controlsAndLayoutStillWork": True,
            "diagnosticStressLoopAdvanced": stress_loop_advanced,
            "note": "diagnostic withFrameNanos stress loop is a benchmark generator and is not asserted to honor system animator scale; no reduced-motion animation compliance claim",
        }
        restore_settings()

        # 11. Performance comparison: identical launch/scene/stress; baseline vs glass.
        if not skip_perf:
            perf_runs = []
            for round_index in range(1, perf_rounds + 1):
                modes = ("baseline", "glass") if round_index % 2 else ("glass", "baseline")
                for mode in modes:
                    label = f"perf-{mode}-r{round_index}"
                    shell("logcat", "-c")
                    launch("--ez", "g2-stress", "true", "--ez", "g2-baseline", "true" if mode == "baseline" else "false")
                    wait_state(
                        lambda s, want=("baseline" if mode == "baseline" else "glass"):
                            s["stress"] and s["baseline"] == (want == "baseline") and s["material"] == expected_material,
                        f"{label} stress state",
                        timeout_s=25.0,
                    )
                    time.sleep(warmup_seconds)
                    pid = shell("pidof", PACKAGE)
                    clk_tck_text = shell("getconf", "CLK_TCK", check=False)
                    clk_tck = int(clk_tck_text) if clk_tck_text.isdigit() else 100
                    stat_before = exec_out("cat", f"/proc/{pid}/stat").decode("utf-8", errors="replace") if pid.isdigit() else ""
                    ticks_before = parse_proc_cpu_ticks(stat_before) if stat_before else None
                    shell("dumpsys", "gfxinfo", PACKAGE, "reset")
                    started = time.monotonic()
                    time.sleep(perf_seconds)
                    elapsed = round(time.monotonic() - started, 2)
                    stat_after = exec_out("cat", f"/proc/{pid}/stat").decode("utf-8", errors="replace") if pid.isdigit() else ""
                    ticks_after = parse_proc_cpu_ticks(stat_after) if stat_after else None
                    cpu_percent = (
                        round((ticks_after - ticks_before) / clk_tck / elapsed * 100.0, 2)
                        if ticks_before is not None and ticks_after is not None and elapsed > 0 else None
                    )
                    gfx_text = exec_out("dumpsys", "gfxinfo", PACKAGE, "framestats").decode("utf-8", errors="replace")
                    (evidence / f"{label}-gfxinfo.txt").write_text(gfx_text, encoding="utf-8")
                    meminfo = exec_out("dumpsys", "meminfo", PACKAGE).decode("utf-8", errors="replace")
                    (evidence / f"{label}-meminfo.txt").write_text(meminfo, encoding="utf-8")
                    battery = shell("dumpsys", "battery")
                    state = wait_state(lambda s: s["stress"], f"{label} state after measurement")
                    metrics = parse_gfxinfo(gfx_text)
                    perf_run = {
                        "round": round_index,
                        "mode": mode,
                        "seconds": elapsed,
                        "pid": int(pid) if pid.isdigit() else pid,
                        "total_frames": metrics["total_frames"],
                        "janky_frames": metrics["janky_frames"],
                        "janky_percent": metrics["janky_percent"],
                        "system_percentiles_ms": metrics["system_percentiles_ms"],
                        "framestats": metrics["framestats"],
                        "missed_vsync": metrics["missed_vsync"],
                        "slow_ui_thread": metrics["slow_ui_thread"],
                        "slow_draw_commands": metrics["slow_draw_commands"],
                        "pss_kb": parse_pss_kb(meminfo),
                        "rss_kb": parse_rss_kb(meminfo),
                        "battery_temperature_c": parse_battery_temperature(battery),
                        "cpu_ticks_delta": (
                            ticks_after - ticks_before
                            if ticks_before is not None and ticks_after is not None else None
                        ),
                        "clk_tck": clk_tck,
                        "process_cpu_percent_one_core": cpu_percent,
                        "state": state,
                        "files": {
                            "gfxinfo": f"{label}-gfxinfo.txt",
                            "meminfo": f"{label}-meminfo.txt",
                        },
                    }
                    perf_runs.append(perf_run)
                    (evidence / f"{label}.json").write_text(
                        json.dumps(perf_run, indent=2, ensure_ascii=False), encoding="utf-8",
                    )
            perf_failures = evaluate_perf_validity(perf_runs, perf_seconds)
            failures.extend(perf_failures)
            performance = {
                "method": {
                    "buildType": metadata["build_type"],
                    "modeOrder": "alternating baseline/glass by round",
                    "warmupSeconds": warmup_seconds,
                    "measurementSeconds": perf_seconds,
                    "rounds": perf_rounds,
                    "scene": "G2RegressionProbe initial glass layout; baseline uses plain Material controls and plain surfaces; stress animates backdrop and container layout",
                    "frameMetric": "(FrameCompleted - IntendedVsync) / 1e6; raw framestats retains at most the last 120 frames",
                    "cpu": "/proc/<pid>/stat utime+stime delta divided by CLK_TCK and elapsed seconds; percent of one core for the app process only",
                    "gpu": "not measured; no reliable per-frame GPU timing exposed by adb on this build",
                },
                "runs": perf_runs,
                "aggregate": aggregate_perf(perf_runs),
                "validityFailures": perf_failures,
            }
            (evidence / "performance.json").write_text(
                json.dumps(performance, indent=2, ensure_ascii=False), encoding="utf-8",
            )
            checks["performance"] = performance["aggregate"]
    finally:
        restore_settings()
        try:
            log_prefix = "remediation-" if remediation_only else ""
            (evidence / f"{log_prefix}probe.log").write_text(logcat_probe(), encoding="utf-8")
            (evidence / f"{log_prefix}logcat-errors.txt").write_text(
                shell("logcat", "-d", "-v", "brief", "*:E", check=False), encoding="utf-8",
            )
        except Exception:
            pass

    run_json = {
        "metadata": metadata,
        "checks": checks,
        "failures": failures,
        "passed": not failures,
    }
    (evidence / "run.json").write_text(json.dumps(run_json, indent=2, ensure_ascii=False), encoding="utf-8")
    if failures:
        raise AssertionError("G2 regression verification failed: " + "; ".join(failures))
    return run_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="dedicated Android device or booted emulator serial")
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--perf-rounds", type=int, default=3)
    parser.add_argument("--perf-seconds", type=float, default=8.0)
    parser.add_argument("--warmup-seconds", type=float, default=2.0)
    parser.add_argument("--skip-perf", action="store_true")
    parser.add_argument("--remediation-only", action="store_true")
    parser.add_argument("--adb", default="adb")
    parser.add_argument(
        "--apk-source-commit",
        default=None,
        help="commit that built the installed APK; defaults to the current clean HEAD",
    )
    args = parser.parse_args()
    provenance = git_provenance(Path(__file__).resolve().parent.parent)
    if provenance.get("working_tree_dirty"):
        raise SystemExit(
            "G2 regression evidence must be collected on a clean working tree; "
            f"dirty paths: {provenance.get('changed_paths')}"
        )
    apk_source_commit = args.apk_source_commit or provenance.get("commit")
    if not apk_source_commit:
        raise SystemExit("Unable to record apk_source_commit from git HEAD")
    result = verify(
        args.adb,
        args.serial,
        args.apk,
        args.evidence,
        perf_rounds=args.perf_rounds,
        perf_seconds=args.perf_seconds,
        warmup_seconds=args.warmup_seconds,
        skip_perf=args.skip_perf,
        remediation_only=args.remediation_only,
        apk_source_commit=apk_source_commit,
    )
    print(
        f"G2 regression PASS: "
        f"{result['metadata']['model']} API {result['metadata']['sdk']} "
        f"({result['metadata']['expected_material']})"
    )


if __name__ == "__main__":
    main()
