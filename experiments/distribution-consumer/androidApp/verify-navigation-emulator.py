#!/usr/bin/env python3
"""Targeted verification of the independent Android navigation consumer.

This is intentionally scoped to the consumer integration added for RIN-54: the component-level
Material, Floating, AGSL, visual fallback and ABI matrices are reused from RIN-52. The script
drives the installed external-consumer APK through public UI launchers/buttons only. It does not
modify system settings and records sanitized UI trees, screenshots and AGConsumerNav logs.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PACKAGE = "moe.rinn.adaptiveglass.consumer.android"
ACTIVITY = f"{PACKAGE}/.MainActivity"
DESTINATIONS = [
    ("home", "Home", "Home destination"),
    ("discover", "Discover", "Discover destination"),
    ("library", "Library", "Library destination"),
    ("profile", "Profile", "Profile destination"),
]


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


class Adb:
    def __init__(self, serial: str, evidence: Path):
        self.serial = serial
        self.evidence = evidence
        self.inputs: list[str] = []

    def run(
        self,
        *args: str,
        timeout: int = 45,
        check: bool = True,
        text: bool = True,
    ):
        command = ["adb", "-s", self.serial, *map(str, args)]
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        if check and result.returncode != 0:
            stderr = result.stderr.decode("utf-8", "replace").strip()
            stdout = result.stdout.decode("utf-8", "replace").strip()
            raise RuntimeError(
                f"adb {' '.join(args)} failed ({result.returncode}): {stderr or stdout}"
            )
        if not text:
            return result.stdout
        return result.stdout.decode("utf-8", "replace")

    def action(self, description: str, *args: str, check: bool = True) -> str:
        self.inputs.append(f"{now()} {description}: adb {' '.join(args)}")
        return self.run(*args, check=check)

    def shell(self, *args: str, check: bool = True, timeout: int = 30) -> str:
        return self.run("shell", *args, check=check, timeout=timeout)

    def save_inputs(self) -> None:
        (self.evidence / "inputs.log").write_text(
            "\n".join(self.inputs) + "\n", encoding="utf-8"
        )


def bounds(node: ET.Element) -> tuple[int, int, int, int]:
    match = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", node.get("bounds", ""))
    if not match:
        raise AssertionError(f"Invalid bounds: {node.get('bounds')!r}")
    left, top, right, bottom = map(int, match.groups())
    if right <= left or bottom <= top:
        raise AssertionError(f"Empty bounds: {node.get('bounds')}")
    return left, top, right, bottom


def center(node: ET.Element) -> tuple[int, int]:
    left, top, right, bottom = bounds(node)
    return (left + right) // 2, (top + bottom) // 2


def texts(root: ET.Element) -> list[str]:
    return [node.get("text", "") for node in root.iter("node") if node.get("text")]


def one_line(root: ET.Element, prefix: str) -> str:
    for value in texts(root):
        if value.startswith(prefix):
            return value
    raise AssertionError(f"Missing UI line starting with {prefix!r}")


def parse_state(root: ET.Element) -> dict:
    host_line = one_line(root, "Host:")
    host_body = host_line.removeprefix("Host: ").strip()
    host_tokens = dict(re.findall(r"(\w+)=([^\s]+)", host_body))
    host_tokens["host"] = host_body.split()[0]
    selected_match = re.search(
        r"^Selected: (.+?) route=(\S+) depth=(\d+) stack=(\S+)$",
        one_line(root, "Selected:"),
    )
    if not selected_match:
        raise AssertionError("Malformed Selected line")
    state_match = re.search(
        r"^Host state: history=(\S+) stacks=(\S+)$",
        one_line(root, "Host state:"),
    )
    counts_match = re.search(
        r"^Counts: raw=([\d,]+) accepted=([\d,]+) reselect=(\d+) back=(\d+)$",
        one_line(root, "Counts:"),
    )
    entries_match = re.search(
        r"^Entries: created=(\d+) disposed=(\d+) active=(\d+)$",
        one_line(root, "Entries:"),
    )
    layout_match = re.search(
        r"^Layout: statusTop=(\d+) navigationBottom=(\d+) safeBottom=(\d+) "
        r"paddingStart=(\d+) paddingTop=(\d+) paddingEnd=(\d+) paddingBottom=(\d+)$",
        one_line(root, "Layout:"),
    )
    if not all([state_match, counts_match, entries_match, layout_match]):
        raise AssertionError("Malformed consumer state line")
    assert state_match and counts_match and entries_match and layout_match
    stack_parts = selected_match.group(4).split("/")
    return {
        "host": host_tokens["host"],
        "path": host_tokens["path"],
        "actual": host_tokens["actual"],
        "layout": host_tokens["layout"],
        "rtl": host_tokens["rtl"] == "true",
        "theme": host_tokens["theme"],
        "selected_label": selected_match.group(1),
        "route": selected_match.group(2),
        "depth": int(selected_match.group(3)),
        "stack": stack_parts,
        "history": [
            int(item) for item in state_match.group(1).split(",") if item != "none"
        ],
        "stacks": dict(
            entry.split("=", 1) for entry in state_match.group(2).split(";")
        ),
        "raw": [int(item) for item in counts_match.group(1).split(",")],
        "accepted": [int(item) for item in counts_match.group(2).split(",")],
        "reselect": int(counts_match.group(3)),
        "back": int(counts_match.group(4)),
        "created": int(entries_match.group(1)),
        "disposed": int(entries_match.group(2)),
        "active": int(entries_match.group(3)),
        "layout_px": dict(
            zip(
                [
                    "statusTop",
                    "navigationBottom",
                    "safeBottom",
                    "paddingStart",
                    "paddingTop",
                    "paddingEnd",
                    "paddingBottom",
                ],
                map(int, layout_match.groups()),
            )
        ),
        "host_line": host_line,
        "selected_line": selected_match.group(0),
    }


class Consumer:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.evidence = Path(args.evidence).resolve()
        self.evidence.mkdir(parents=True, exist_ok=True)
        (self.evidence / "logs").mkdir(exist_ok=True)
        self.adb = Adb(args.serial, self.evidence)
        self.remote_xml = "/data/local/tmp/adaptiveglass-rin54.xml"
        self.current_root: ET.Element | None = None
        self.current_state: dict | None = None
        self.checks: list[dict] = []
        self.failures: list[str] = []
        self.all_logs: list[str] = []
        self.log_counter = 0
        self.screenshots: list[str] = []
        self.last_density = 0.0
        self.width = 0
        self.height = 0
        self.api = 0
        self.expected_material = "AndroidVisualFallback"

    def check(self, condition: bool, message: str) -> None:
        entry = {"check": message, "passed": bool(condition)}
        self.checks.append(entry)
        if not condition:
            self.failures.append(message)
            raise AssertionError(message)

    def record(self, name: str) -> None:
        self.checks.append({"check": name, "passed": True})

    def read_ui(self) -> ET.Element:
        for attempt in range(4):
            self.adb.run("shell", "uiautomator", "dump", self.remote_xml, check=False)
            data = self.adb.run("exec-out", "cat", self.remote_xml, text=False)
            try:
                return ET.fromstring(data)
            except ET.ParseError:
                time.sleep(0.35)
        raise AssertionError("Could not parse a settled UI hierarchy")

    def save_xml(self, name: str, root: ET.Element) -> None:
        path = self.evidence / f"{name}.xml"
        path.write_bytes(ET.tostring(root, encoding="utf-8"))

    def wait_state(self, name: str, predicate, timeout: float = 15.0) -> dict:
        deadline = time.monotonic() + timeout
        last_error: Exception | None = None
        last_root: ET.Element | None = None
        while time.monotonic() < deadline:
            try:
                root = self.read_ui()
                last_root = root
                state = parse_state(root)
                state["disabled"] = "Enable Library" in texts(root)
                if predicate(state):
                    self.current_root = root
                    self.current_state = state
                    if name:
                        self.save_xml(name, root)
                    return state
            except Exception as error:  # UI may be mid-transition; poll until deadline.
                last_error = error
            time.sleep(0.35)
        if last_root is not None:
            self.save_xml(f"timeout-{name or 'state'}", last_root)
            try:
                state_text = "\n".join(texts(last_root))
            except Exception:
                state_text = "unparseable UI"
        else:
            state_text = "no UI hierarchy"
        raise AssertionError(
            f"Timed out waiting for {name or 'state'}: {last_error}\n{state_text}"
        )

    def refresh(self, name: str = "") -> dict:
        state = self.wait_state(name, lambda _: True)
        return state

    def tap_bounds(self, node: ET.Element, description: str) -> None:
        x, y = center(node)
        self.adb.action(description, "shell", "input", "tap", str(x), str(y))

    def tap_text(self, label: str) -> None:
        root = self.read_ui()
        parent = {child: node for node in root.iter("node") for child in node}
        candidates = [
            node
            for node in root.iter("node")
            if node.get("text") == label and node.get("enabled") == "true"
        ]
        if not candidates:
            raise AssertionError(f"Missing text control {label!r}")
        node = candidates[0]
        clickable = node
        for _ in range(6):
            if clickable.get("clickable") == "true":
                break
            if clickable not in parent:
                break
            clickable = parent[clickable]
        if clickable.get("clickable") != "true":
            raise AssertionError(f"Text control {label!r} is not clickable")
        self.tap_bounds(clickable, f"tap {label}")
        time.sleep(0.15)

    def nav_root(self, root: ET.Element, content_description: str) -> ET.Element:
        parent = {child: node for node in root.iter("node") for child in node}
        candidates = [
            node
            for node in root.iter("node")
            if node.get("content-desc") == content_description
        ]
        if len(candidates) != 1:
            raise AssertionError(
                f"Expected one semantics node for {content_description}, got {len(candidates)}"
            )
        node = candidates[0]
        # Floating uses a same-bounds GlassOverlay root directly. Material and the RTL/material
        # fallbacks expose the description on a label TextView and the selectable root above it.
        while node is not None:
            is_view = node.get("class") == "android.view.View"
            distinct = (
                node.get("focusable") == "true"
                or node.get("clickable") == "true"
                or node.get("selected") == "true"
                or node.get("enabled") == "false"
            )
            if is_view and distinct:
                return node
            if node.get("content-desc") == content_description and not is_view:
                node = parent.get(node)
            else:
                node = parent.get(node)
        raise AssertionError(f"Could not resolve item root for {content_description}")

    def item_roots(self, root: ET.Element) -> list[tuple[int, str, ET.Element]]:
        return [
            (index, label, self.nav_root(root, accessible))
            for index, (_, label, accessible) in enumerate(DESTINATIONS)
        ]

    def tap_nav(self, index: int) -> None:
        _, label, accessible = DESTINATIONS[index]
        root = self.read_ui()
        node = self.nav_root(root, accessible)
        self.tap_bounds(node, f"tap navigation destination {label}")
        time.sleep(0.15)

    def screenshot(self, name: str) -> None:
        data = self.adb.run("exec-out", "screencap", "-p", text=False)
        if not data.startswith(b"\x89PNG"):
            raise AssertionError(f"Screenshot {name} was not a PNG")
        path = self.evidence / f"{name}.png"
        path.write_bytes(data)
        self.screenshots.append(path.name)

    def capture_log(self, name: str) -> str:
        output = self.adb.run(
            "logcat", "-d", "-v", "brief", "-s", "AGConsumerNav:I", check=False
        )
        lines = output.splitlines()
        path = self.evidence / "logs" / f"{name}.log"
        path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        self.all_logs.append(f"===== {name} =====\n{output}")
        self.log_counter += 1
        self.adb.run("logcat", "-c", check=False)
        return output

    def launch(self) -> None:
        self.adb.run("logcat", "-c", check=False)
        self.adb.action(
            "launch consumer navigation Floating AndroidBackdrop",
            "shell",
            "am",
            "start",
            "-W",
            "-n",
            ACTIVITY,
            "--ez",
            "consumer-navigation",
            "true",
            "--es",
            "navigation-layout",
            "floating",
            "--es",
            "navigation-host",
            "android",
        )

    def assert_initial(self, state: dict) -> None:
        self.check(state["host"] == "AndroidBackdrop", "initial host AndroidBackdrop")
        self.check(state["path"] == self.expected_material, "initial platform capability path")
        self.check(state["actual"] == self.expected_material, "initial actual material")
        self.check(state["layout"] == "Floating", "initial layout Floating")
        self.check(not state["rtl"], "initial LTR")
        self.check(state["theme"] == "light", "initial light theme")
        self.check(state["selected_label"] == "Home", "initial selected Home")
        self.check(state["route"] == "home" and state["depth"] == 0, "initial home root")
        self.check(state["history"] == [], "initial empty tab history")
        self.check(state["raw"] == [0, 0, 0, 0], "initial raw counts zero")
        self.check(state["accepted"] == [0, 0, 0, 0], "initial accepted counts zero")
        self.check(state["created"] == 1 and state["disposed"] == 0, "initial entry created")
        self.check(state["active"] == 1, "initial one active content entry")

    def assert_nav(self, state: dict) -> list[tuple[int, str, ET.Element]]:
        root = self.current_root
        assert root is not None
        items = self.item_roots(root)
        selected_index = next(
            index for index, (_, label, _) in enumerate(DESTINATIONS)
            if label == state["selected_label"]
        )
        disabled_index = 2 if state.get("disabled") else None
        boxes = []
        for index, label, node in items:
            left, top, right, bottom = bounds(node)
            width, height = right - left, bottom - top
            self.check(
                width >= 48 * self.last_density - 1 and height >= 48 * self.last_density - 1,
                f"{label} item target at least 48dp ({width}x{height})",
            )
            self.check(
                node.get("selected") == ("true" if index == selected_index else "false"),
                f"{label} root selected semantics",
            )
            enabled = index != disabled_index
            self.check(
                node.get("enabled") == ("true" if enabled else "false"),
                f"{label} root enabled semantics",
            )
            self.check(
                node.get("focusable") == ("true" if enabled else "false"),
                f"{label} root focusable semantics",
            )
            boxes.append((left, top, right, bottom))
        ordered = sorted(boxes)
        for first, second in zip(ordered, ordered[1:]):
            self.check(first[2] <= second[0] + 1, "navigation item roots do not overlap")
        if state["rtl"]:
            self.check(
                boxes[0][0] > boxes[1][0] > boxes[2][0] > boxes[3][0],
                "RTL mirrors Home to the right and Profile to the left",
            )
        else:
            self.check(
                boxes[0][0] < boxes[1][0] < boxes[2][0] < boxes[3][0],
                "LTR orders Home to the left and Profile to the right",
            )
            if state["layout"] == "Material":
                self.check(
                    boxes[0][0] <= 2 and boxes[3][2] >= self.width - 2,
                    "Material navigation spans the full width",
                )
            else:
                self.check(
                    boxes[0][0] > 0 and boxes[3][2] < self.width,
                    "Floating capsule is inset from both horizontal edges",
                )
        return items

    def assert_insets(self, state: dict) -> None:
        px = state["layout_px"]
        self.check(px["statusTop"] > 0, "status bar inset visible to consumer")
        self.check(abs(px["paddingTop"] - px["statusTop"]) <= 2, "Scaffold top inset equals status bar once")
        outer_dp = 78 if state["layout"] == "Floating" else 80
        expected_bottom = px["navigationBottom"] + round(outer_dp * self.last_density)
        self.check(
            abs(px["paddingBottom"] - expected_bottom) <= 4,
            f"Scaffold bottom padding matches bar once ({px['paddingBottom']} vs {expected_bottom})",
        )
        self.check(px["navigationBottom"] >= 0 and px["safeBottom"] >= px["navigationBottom"], "navigation insets reported")

    def assert_counts(self, state: dict, raw: list[int], accepted: list[int]) -> None:
        self.check(state["raw"] == raw, f"raw callback counters {raw}")
        self.check(state["accepted"] == accepted, f"accepted callback counters {accepted}")

    def run(self) -> None:
        adb = self.adb
        local_apk = Path(self.args.apk).resolve()
        if not local_apk.is_file():
            raise AssertionError(f"APK not found: {local_apk}")
        local_sha = hashlib.sha256(local_apk.read_bytes()).hexdigest()

        # Wake and dismiss keyguard; no system settings are changed.
        adb.shell("input", "keyevent", "KEYCODE_WAKEUP", check=False)
        adb.shell("wm", "dismiss-keyguard", check=False)
        adb.shell("input", "keyevent", "82", check=False)
        adb.shell("input", "swipe", "540", "1900", "540", "400", "250", check=False)
        time.sleep(0.6)
        install_output = adb.action("install external consumer APK", "install", "-r", str(local_apk))
        adb.inputs[-1] = adb.inputs[-1].replace(
            str(local_apk),
            f"<isolated-consumer>/androidApp/build/outputs/apk/debug/{local_apk.name}",
        )
        if "Success" not in install_output:
            raise AssertionError(f"APK install failed: {install_output}")

        props_raw = adb.shell("getprop")
        props: dict[str, str] = {}
        for line in props_raw.splitlines():
            match = re.fullmatch(r"\[([^\]]+)\]: \[(.*)\]", line.strip())
            if match:
                props[match.group(1)] = match.group(2)
        self.api = int(props.get("ro.build.version.sdk", "0"))
        self.expected_material = "AndroidAgsl" if self.api >= 33 else "AndroidVisualFallback"
        self.check(self.api >= 24, f"supported Android API {self.api}")

        size_output = adb.shell("wm", "size")
        size_matches = re.findall(r"(\d+)x(\d+)", size_output)
        if not size_matches:
            raise AssertionError(f"Could not parse wm size: {size_output}")
        self.width, self.height = map(int, size_matches[-1])
        density_output = adb.shell("wm", "density")
        density_numbers = re.findall(r"\d+", density_output)
        if not density_numbers:
            raise AssertionError(f"Could not parse wm density: {density_output}")
        self.last_density = int(density_numbers[-1]) / 160.0

        package_path = adb.shell("pm", "path", PACKAGE).strip()
        if not package_path.startswith("package:"):
            raise AssertionError(f"Installed package not found: {package_path}")
        installed_path = package_path.removeprefix("package:").splitlines()[0].strip()
        installed_sha = ""
        try:
            sha_output = adb.shell("sha256sum", installed_path).strip()
            installed_sha = sha_output.split()[0]
        except Exception:
            # API 24 images may not ship sha256sum and a user-build adb daemon cannot read
            # /data/app. The dedicated debuggable emulator supports `adb root`; physical
            # user builds take the sha256sum path above.
            adb.run("root", check=False)
            adb.run("wait-for-device", check=False)
            pulled = self.evidence / "installed-base.apk"
            adb.run("pull", installed_path, str(pulled), check=True)
            installed_sha = hashlib.sha256(pulled.read_bytes()).hexdigest()
            pulled.unlink()
        self.check(
            installed_sha == local_sha,
            f"installed APK hash matches local candidate ({local_sha})",
        )

        environment = {
            "recorded_at": now(),
            "package": PACKAGE,
            "apk_sha256": local_sha,
            "installed_apk_sha256": installed_sha,
            "api": self.api,
            "android_release": props.get("ro.build.version.release"),
            "model": props.get("ro.product.model"),
            "manufacturer": props.get("ro.product.manufacturer"),
            "device": props.get("ro.product.device"),
            "product": props.get("ro.product.name"),
            "abi": props.get("ro.product.cpu.abi"),
            "build_type": props.get("ro.build.type"),
            "fingerprint": props.get("ro.build.fingerprint"),
            "build_id": props.get("ro.build.id"),
            "sdk_display": props.get("ro.build.display.id"),
            "is_emulator": props.get("ro.kernel.qemu") == "1" or props.get("ro.boot.qemu") == "1",
            "display_size_px": [self.width, self.height],
            "density_dpi": round(self.last_density * 160),
            "expected_android_material": self.expected_material,
        }
        (self.evidence / "environment.json").write_text(
            json.dumps(environment, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

        adb.action("force stop consumer", "shell", "am", "force-stop", PACKAGE)
        self.launch()
        state = self.wait_state("01-initial", lambda s: s["selected_label"] == "Home", timeout=25)
        self.assert_initial(state)
        items = self.assert_nav(state)
        self.assert_insets(state)
        self.screenshot("01-floating-initial")
        self.capture_log("01-initial")
        self.record("floating initial material semantics, geometry and insets verified")

        # Destination selection, history, reselect and raw/accepted callbacks.
        self.tap_nav(1)
        state = self.wait_state("02-discover", lambda s: s["selected_label"] == "Discover")
        self.assert_counts(state, [0, 1, 0, 0], [0, 1, 0, 0])
        self.check(state["history"] == [0], "Discover records Home in host history")
        self.assert_nav(state)

        self.tap_nav(2)
        state = self.wait_state("03-library", lambda s: s["selected_label"] == "Library")
        self.assert_counts(state, [0, 1, 1, 0], [0, 1, 1, 0])
        self.check(state["history"] == [0, 1], "Library records Discover in host history")

        entries_before_reselect = (state["created"], state["disposed"], state["active"])
        self.tap_nav(2)
        state = self.wait_state(
            "04-library-reselect", lambda s: s["selected_label"] == "Library" and s["reselect"] == 1
        )
        self.assert_counts(state, [0, 1, 2, 0], [0, 1, 2, 0])
        self.check(state["history"] == [0, 1], "repeated selection keeps tab history")
        self.check(
            (state["created"], state["disposed"], state["active"]) == entries_before_reselect,
            "repeated selection does not recreate the current content entry",
        )
        self.record("selection, reselect and independent raw/accepted counters verified")
        self.capture_log("02-selection")

        self.tap_nav(0)
        state = self.wait_state("05-home", lambda s: s["selected_label"] == "Home")
        self.assert_counts(state, [1, 1, 2, 0], [1, 1, 2, 0])
        self.check(state["history"] == [0, 1, 2], "Home records Library in host history")

        # Push/nested push/system back/consumer Back and observable Compose disposal.
        entries = (state["created"], state["disposed"], state["active"])
        self.check(entries[0] - entries[1] == entries[2] == 1, "entry accounting before push")
        self.tap_text("Open detail")
        state = self.wait_state(
            "06-detail-depth1",
            lambda s: s["selected_label"] == "Home" and s["route"] == "detail" and s["depth"] == 1,
        )
        self.check(state["stack"] == ["home", "detail"], "detail stack home/detail")
        self.check(state["created"] == entries[0] + 1, "push creates one route entry")
        self.check(state["created"] - state["disposed"] == state["active"] == 1, "one active entry after push")
        self.screenshot("02-floating-detail")

        app_entries = (state["created"], state["disposed"], state["active"])
        self.tap_text("Open detail")
        state = self.wait_state(
            "07-detail-depth2",
            lambda s: s["route"] == "detail" and s["depth"] == 2,
        )
        self.check(state["stack"] == ["home", "detail", "detail"], "nested detail stack")
        self.check(state["created"] == app_entries[0] + 1, "nested push creates another entry")

        adb.action("system Back pops depth 2 -> 1", "shell", "input", "keyevent", "4")
        state = self.wait_state(
            "08-system-back-depth1", lambda s: s["route"] == "detail" and s["depth"] == 1
        )
        self.check(state["stack"] == ["home", "detail"], "system Back pops native route")
        self.check(state["created"] - state["disposed"] == state["active"] == 1, "single active entry after Back")
        adb.action("system Back pops depth 1 -> 0", "shell", "input", "keyevent", "4")
        state = self.wait_state(
            "09-system-back-home", lambda s: s["route"] == "home" and s["depth"] == 0
        )
        self.check(state["back"] == 2, "two host back presses counted")
        self.check(state["selected_label"] == "Home" and state["history"] == [0, 1, 2], "detail Back preserved tabs")

        # In-app Back button uses the same host action.
        self.tap_text("Open detail")
        self.wait_state("10-detail-for-back-button", lambda s: s["route"] == "detail" and s["depth"] == 1)
        self.tap_text("Back")
        state = self.wait_state(
            "11-back-button-home", lambda s: s["route"] == "home" and s["depth"] == 0
        )
        self.check(state["back"] == 3, "Back button dispatches host back")

        # Two repeated enter/exit cycles: created/disposed advance by four, one remains active.
        cycle_start = (state["created"], state["disposed"], state["active"])
        for cycle in (1, 2):
            self.tap_text("Open detail")
            self.wait_state(
                f"12-cycle-{cycle}-detail", lambda s: s["depth"] == 1
            )
            self.tap_text("Back")
            self.wait_state(
                f"13-cycle-{cycle}-home", lambda s: s["depth"] == 0
            )
        state = self.refresh()
        self.check(state["created"] == cycle_start[0] + 4, "two cycles create four content entries")
        self.check(state["disposed"] == cycle_start[1] + 4, "two cycles dispose four content entries")
        self.check(state["active"] == 1, "one content entry remains active after cycles")
        self.check(state["created"] - state["disposed"] == state["active"], "entry accounting")
        self.screenshot("03-floating-after-cycles")
        self.capture_log("03-stack-and-cycles")
        self.record("push, nested push, system Back, consumer Back and two entry/exit cycles verified")

        # Disabled item: independent raw counter proves the component does not dispatch.
        self.tap_text("Disable Library")
        state = self.wait_state(
            "14-library-disabled",
            lambda s: s["selected_label"] == "Home" and s["disabled"],
        )
        self.assert_nav(state)
        before = (state["raw"], state["accepted"], state["selected_label"], state["history"])
        self.tap_nav(2)
        time.sleep(0.8)
        state = self.refresh("15-disabled-tap")
        self.assert_nav(state)
        self.check(
            (state["raw"], state["accepted"], state["selected_label"], state["history"]) == before,
            "disabled Library tap leaves raw and accepted counters and selection unchanged",
        )
        self.tap_nav(3)
        state = self.wait_state("16-profile-enabled", lambda s: s["selected_label"] == "Profile")
        self.assert_counts(state, [1, 1, 2, 1], [1, 1, 2, 1])
        self.assert_nav(state)
        self.tap_text("Enable Library")
        state = self.wait_state(
            "17-library-reenabled",
            lambda s: not s["disabled"],
        )
        self.assert_nav(state)
        self.tap_nav(2)
        state = self.wait_state("18-library-recovered", lambda s: s["selected_label"] == "Library")
        self.assert_counts(state, [1, 1, 3, 1], [1, 1, 3, 1])
        self.assert_nav(state)
        self.capture_log("04-disabled")
        self.record("disabled item zero-raw gate and re-enable recovery verified")

        # Theme toggle.
        self.tap_text("Toggle theme")
        state = self.wait_state("19-dark", lambda s: s["theme"] == "dark")
        self.screenshot("04-floating-dark")
        self.assert_nav(state)
        self.tap_text("Toggle theme")
        state = self.wait_state("20-light-again", lambda s: s["theme"] == "light")
        self.record("consumer theme toggle verified")

        # Floating RTL automatic fallback: mirrored item order, taps, and no drag commit.
        self.tap_text("Toggle RTL")
        state = self.wait_state("21-rtl", lambda s: s["rtl"] and s["layout"] == "Floating")
        self.check(state["actual"] == self.expected_material, "RTL keeps capability query while using adapter fallback")
        self.assert_nav(state)
        self.screenshot("05-floating-rtl-fallback")
        rtl_items = self.assert_nav(state)
        home_box = bounds(rtl_items[0][2])
        profile_box = bounds(rtl_items[3][2])
        rtl_before = (state["raw"], state["accepted"], state["selected_label"])
        y = (home_box[1] + home_box[3]) // 2
        adb.action(
            "horizontal drag across RTL floating fallback must not commit",
            "shell",
            "input",
            "swipe",
            str((home_box[0] + home_box[2]) // 2),
            str(y),
            str((profile_box[0] + profile_box[2]) // 2),
            str(y),
            "450",
        )
        time.sleep(0.8)
        state = self.refresh("22-rtl-drag")
        self.check(
            (state["raw"], state["accepted"], state["selected_label"]) == rtl_before,
            "RTL fallback horizontal drag does not dispatch or change selection",
        )
        self.assert_nav(state)
        self.tap_nav(1)
        state = self.wait_state("23-rtl-discover", lambda s: s["selected_label"] == "Discover")
        self.check(state["rtl"], "RTL remains active after selection")
        self.check(state["accepted"][1] == rtl_before[1][1] + 1, "RTL mirrored Discover tap dispatches once")
        self.assert_nav(state)
        self.tap_text("Toggle RTL")
        state = self.wait_state("24-ltr-restored", lambda s: not s["rtl"])
        self.assert_nav(state)
        self.capture_log("05-rtl")
        self.record("Floating RTL automatic non-glass fallback verified through consumer")

        # Unsupported/mismatched host fallback with Floating, then Material paths.
        self.tap_text("Toggle host")
        state = self.wait_state(
            "25-floating-host-none",
            lambda s: s["host"] == "None" and s["actual"] == "Unavailable",
        )
        self.assert_insets(state)
        self.assert_nav(state)
        self.screenshot("06-floating-host-none")
        before_counts = state["accepted"]
        self.tap_nav(0)
        state = self.wait_state("26-floating-fallback-home", lambda s: s["selected_label"] == "Home")
        self.check(state["accepted"][0] == before_counts[0] + 1, "non-glass Floating fallback dispatches tap")
        self.assert_nav(state)
        self.capture_log("06-floating-host-none")

        self.tap_text("Switch layout")
        state = self.wait_state(
            "27-material-host-none",
            lambda s: s["layout"] == "Material" and s["host"] == "None" and s["actual"] == "Unavailable",
        )
        self.assert_nav(state)
        self.assert_insets(state)
        self.screenshot("07-material-host-none")
        self.tap_text("Toggle host")
        state = self.wait_state(
            "28-material-glass",
            lambda s: s["layout"] == "Material"
            and s["host"] == "AndroidBackdrop"
            and s["actual"] == self.expected_material,
        )
        self.assert_nav(state)
        self.assert_insets(state)
        self.screenshot("08-material-glass")
        self.tap_nav(1)
        state = self.wait_state("29-material-discover", lambda s: s["selected_label"] == "Discover")
        self.assert_nav(state)
        self.capture_log("07-material")
        self.record("Material layout and unsupported-host non-glass fallbacks verified")

        # Preparation for Activity recreation: dark theme, disabled Library, active state.
        self.tap_text("Toggle theme")
        self.wait_state("30-prepare-dark", lambda s: s["theme"] == "dark")
        self.tap_text("Disable Library")
        state = self.wait_state(
            "31-prepare-disabled",
            lambda s: s["disabled"],
        )
        self.assert_nav(state)
        before_recreate = state
        self.capture_log("08-before-recreate")
        # Use the visible consumer button rather than a raw config change.
        self.tap_text("Recreate")
        after_recreate = self.wait_state(
            "32-recreated",
            lambda s: s["created"] == 1 and s["active"] == 1,
            timeout=20,
        )
        recreate_log = self.capture_log("09-recreate")
        self.check("activity created restored=true" in recreate_log, "Android logged restored activity after Recreate")
        for key in ["host", "actual", "layout", "rtl", "theme", "selected_label", "route", "depth", "stacks", "history", "raw", "accepted", "reselect", "back"]:
            self.check(after_recreate[key] == before_recreate[key], f"Recreate preserved {key}")
        self.check("Enable Library" in texts(self.current_root), "Recreate preserved disabled Library control")
        self.assert_nav(after_recreate)
        self.assert_insets(after_recreate)
        self.screenshot("09-recreated-dark-material")

        before_profile = after_recreate["accepted"][3]
        self.tap_nav(3)
        state = self.wait_state("33-after-recreate-profile", lambda s: s["selected_label"] == "Profile")
        self.check(state["accepted"][3] == before_profile + 1, "callback works once after recreation")
        self.check(state["created"] - state["disposed"] == state["active"] == 1, "post-recreate entry accounting")
        self.record("Activity recreation preserved host state and accepted one callback")
        self.capture_log("10-final-interaction")

        # Repeated force-stop/launch enters/exits, with a fresh host state each time.
        for cycle in (1, 2):
            adb.action(f"force-stop relaunch cycle {cycle}", "shell", "am", "force-stop", PACKAGE)
            time.sleep(0.4)
            self.launch()
            state = self.wait_state(
                f"34-relaunch-{cycle}",
                lambda s: s["selected_label"] == "Home" and s["accepted"] == [0, 0, 0, 0],
                timeout=20,
            )
            self.check(state["active"] == 1 and state["created"] == 1, "relaunch starts with one active entry")
            self.capture_log(f"11-relaunch-{cycle}")
        self.record("two force-stop/relaunch cycles started with clean host state")

        # Public final state and crash buffer sanity.
        state = self.refresh("35-final")
        self.screenshot("10-final")
        crash = adb.run("logcat", "-d", "-b", "crash", check=False)
        (self.evidence / "logs" / "crash.txt").write_text(crash, encoding="utf-8")
        self.check(
            f"Process: {PACKAGE}" not in crash and f"Process: {PACKAGE}," not in crash,
            "no crash buffer entries for consumer package",
        )
        (self.evidence / "logs" / "all.log").write_text(
            "\n".join(self.all_logs), encoding="utf-8"
        )
        # Keep only the local APK digest in the run record; never write the serial.
        self.adb.save_inputs()
        run = {
            "task": "RIN-54",
            "consumer": "independent Android Maven consumer",
            "platform": "android",
            "api": self.api,
            "expected_material": self.expected_material,
            "apk_sha256": local_sha,
            "passed": True,
            "failures": [],
            "skipped": [],
            "checks": self.checks,
            "screenshots": self.screenshots,
            "finished_at": now(),
            "scope_note": (
                "Targeted consumer paths only. Component Material/Floating/AGSL/fallback/RTL "
                "matrices are reused from RIN-52. Entry accounting observes Compose "
                "DisposableEffect disposal, not heap retention or a leak proof."
            ),
        }
        (self.evidence / "run.json").write_text(
            json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"PASS api={self.api} material={self.expected_material} checks={len(self.checks)} evidence={self.evidence}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="Dedicated adb device/emulator serial")
    parser.add_argument("--apk", required=True, help="Isolated external-consumer debug APK")
    parser.add_argument("--evidence", required=True, help="Directory for sanitized evidence")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    consumer = Consumer(args)
    try:
        consumer.run()
        return 0
    except Exception as error:
        consumer.failures.append(str(error))
        if consumer.current_root is not None:
            consumer.save_xml("failure-final", consumer.current_root)
        try:
            consumer.capture_log("failure")
            consumer.adb.shell("logcat", "-d", "-b", "crash", "-v", "brief", check=False)
            crash = consumer.adb.run("logcat", "-d", "-b", "crash", check=False)
            (consumer.evidence / "logs" / "crash.txt").write_text(crash, encoding="utf-8")
        except Exception:
            pass
        consumer.adb.save_inputs()
        failure = {
            "task": "RIN-54",
            "platform": "android",
            "passed": False,
            "failures": consumer.failures,
            "checks": consumer.checks,
            "finished_at": now(),
        }
        (consumer.evidence / "failure.json").write_text(
            json.dumps(failure, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
