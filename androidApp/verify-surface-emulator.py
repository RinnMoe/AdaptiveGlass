"""Exercise the surface probe on one explicitly selected Android emulator."""

import argparse
import hashlib
import json
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PACKAGE = "moe.rinn.adaptiveglass.sample.android"


def verify(adb, serial, apk, evidence):
    def run(*args):
        result = subprocess.run([adb, "-s", serial, *args], check=True, capture_output=True)
        return result.stdout

    def shell(*args):
        return run("shell", *args).decode("utf-8").strip()

    def nodes(label):
        remote = f"/sdcard/ag-surface-{label}.xml"
        for _ in range(5):
            result = shell("uiautomator", "dump", remote, "2>&1")
            if remote in result:
                xml = run("exec-out", "cat", remote)
                (evidence / f"{label}.xml").write_bytes(xml)
                return list(ET.fromstring(xml).iter("node"))
            time.sleep(1)
        raise RuntimeError(f"UI dump failed for {label}: {result}")

    def find(items, label):
        for node in items:
            if label in (node.get("text"), node.get("content-desc")):
                return node
        raise AssertionError(f"Missing accessibility node: {label}")

    def bounds(node):
        return tuple(map(int, re.findall(r"\d+", node.attrib["bounds"])))

    def tap(node):
        left, top, right, bottom = bounds(node)
        shell("input", "tap", str((left + right) // 2), str((top + bottom) // 2))

    def capture(label):
        time.sleep(0.7)
        (evidence / f"{label}.png").write_bytes(run("exec-out", "screencap", "-p"))

    def launch():
        shell("am", "force-stop", PACKAGE)
        shell("am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity", "--ez", "surface-probe", "true")
        time.sleep(4)

    api = int(shell("getprop", "ro.build.version.sdk"))
    path = "AndroidAgsl" if api >= 33 else "AndroidVisualFallback"
    evidence.mkdir(parents=True, exist_ok=True)
    shell("input", "keyevent", "KEYCODE_WAKEUP")
    shell("wm", "dismiss-keyguard")
    run("install", "-r", str(apk.resolve()))
    launch()

    initial = nodes("initial")
    if not any(node.get("text") == f"{path} / light" for node in initial):
        find(initial, f"{path} / dark")
        tap(find(initial, "Switch sample theme"))
        initial = nodes("initial-light")
    find(initial, f"{path} / light")
    backdrop = find(initial, "Surface backdrop")
    capture("phase-a")
    tap(find(initial, "Shift backdrop"))
    capture("phase-b")
    tap(backdrop)
    hit = nodes("touch")
    find(hit, "Backdrop taps: 1")
    tap(find(hit, "Adjacent Compose action"))
    hit = nodes("adjacent")
    find(hit, "Backdrop taps: 2")
    tap(find(hit, "Enlarge"))
    enlarged = nodes("enlarged")
    capture("enlarged")
    tap(find(enlarged, "Remove panel"))
    removed = nodes("removed")
    capture("removed")
    tap(find(removed, "Restore panel"))
    restored = nodes("restored")
    capture("restored")
    tap(find(restored, "Surface backdrop"))
    after_recreation = nodes("after-recreation")
    find(after_recreation, "Backdrop taps: 3")
    tap(find(after_recreation, "Switch sample theme"))
    dark = nodes("dark")
    find(dark, f"{path} / dark")
    capture("dark-b")
    tap(find(dark, "Shift backdrop"))
    capture("dark-a")
    (evidence / "run.json").write_text(json.dumps({
        "api": api,
        "serial": serial,
        "fingerprint": shell("getprop", "ro.build.fingerprint"),
        "gpu": shell("getprop", "ro.hardware.egl"),
        "path": path,
        "apkSha256": hashlib.sha256(apk.read_bytes()).hexdigest(),
        "backdropBoundsPx": bounds(backdrop),
        "density": shell("wm", "density"),
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--serial", required=True)
    parser.add_argument("--apk", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"emulator-\d+", args.serial):
        parser.error("select a dedicated Android emulator")
    verify(args.adb, args.serial, args.apk, args.evidence)
