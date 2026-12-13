"""Lightweight unit tests for installed-APK readback and fail-closed verification."""

import hashlib
import importlib.util
import subprocess
import unittest
from pathlib import Path

_SCRIPT_PATH = Path(__file__).with_name("verify-showcase-emulator.py")
_SPEC = importlib.util.spec_from_file_location("verify_showcase_emulator", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def _cp(returncode: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


class ReadInstalledApkSha256Test(unittest.TestCase):
    def test_non_root_pull_succeeds_without_device_sha256sum(self):
        payload = b"sample-ci-apk-bytes"
        expected = hashlib.sha256(payload).hexdigest()
        commands = []

        def fake_run(cmd, **_kwargs):
            commands.append(cmd)
            sub = cmd[3:]
            if sub == ["shell", "pm", "path", _MOD.PACKAGE]:
                return _cp(0, f"package:/data/app/{_MOD.PACKAGE}-1/base.apk\n")
            if sub == ["shell", "getprop", "ro.build.type"]:
                return _cp(0, "userdebug\n")
            if sub[:2] == ["pull", f"/data/app/{_MOD.PACKAGE}-1/base.apk"]:
                Path(sub[2]).write_bytes(payload)
                return _cp(0, "1 file pulled")
            raise AssertionError(f"Unexpected command: {cmd}")

        sha, path, method, build_type = _MOD.read_installed_apk_sha256("adb", "emulator-5556", _MOD.PACKAGE, fake_run)
        self.assertEqual(expected, sha)
        self.assertEqual(f"/data/app/{_MOD.PACKAGE}-1/base.apk", path)
        self.assertEqual("adb-pull", method)
        self.assertEqual("userdebug", build_type)
        self.assertFalse(any("root" in c for c in commands))
        self.assertFalse(any("sha256sum" in c for c in commands))

    def test_userdebug_emulator_elevates_with_root_and_wait_for_device(self):
        payload = b"api24-apk-bytes"
        expected = hashlib.sha256(payload).hexdigest()
        commands = []
        rooted = False

        def fake_run(cmd, **_kwargs):
            nonlocal rooted
            commands.append(cmd)
            sub = cmd[3:]
            if sub == ["shell", "pm", "path", _MOD.PACKAGE]:
                return _cp(0, f"package:/data/app/{_MOD.PACKAGE}-1/base.apk\n")
            if sub == ["shell", "getprop", "ro.build.type"]:
                return _cp(0, "userdebug\n")
            if sub == ["root"]:
                rooted = True
                return _cp(0, "restarting adbd as root\n")
            if sub == ["wait-for-device"]:
                return _cp(0, "")
            if sub[:2] == ["pull", f"/data/app/{_MOD.PACKAGE}-1/base.apk"]:
                if not rooted:
                    return _cp(1, "", "adb: error: remote open failed: Permission denied")
                Path(sub[2]).write_bytes(payload)
                return _cp(0, "1 file pulled")
            raise AssertionError(f"Unexpected command: {cmd}")

        sha, _, method, build_type = _MOD.read_installed_apk_sha256("adb", "emulator-5556", _MOD.PACKAGE, fake_run)
        self.assertEqual(expected, sha)
        self.assertEqual("adb-pull-root", method)
        self.assertEqual("userdebug", build_type)
        self.assertIn(["adb", "-s", "emulator-5556", "root"], commands)
        self.assertIn(["adb", "-s", "emulator-5556", "wait-for-device"], commands)

    def test_non_userdebug_build_fails_closed_without_calling_root(self):
        commands = []

        def fake_run(cmd, **_kwargs):
            commands.append(cmd)
            sub = cmd[3:]
            if sub == ["shell", "pm", "path", _MOD.PACKAGE]:
                return _cp(0, "package:/data/app/base.apk\n")
            if sub == ["shell", "getprop", "ro.build.type"]:
                return _cp(0, "user\n")
            if sub[:2] == ["pull", "/data/app/base.apk"]:
                return _cp(1, "", "Permission denied")
            raise AssertionError(f"Unexpected command: {cmd}")

        with self.assertRaises(RuntimeError):
            _MOD.read_installed_apk_sha256("adb", "emulator-5556", _MOD.PACKAGE, fake_run)
        self.assertFalse(any(c[3:] == ["root"] for c in commands))

    def test_missing_pm_path_fails_closed(self):
        def fake_run(cmd, **_kwargs):
            sub = cmd[3:]
            if sub == ["shell", "pm", "path", _MOD.PACKAGE]:
                return _cp(127, "", "pm: not found")
            raise AssertionError(f"Unexpected command: {cmd}")

        with self.assertRaises(RuntimeError):
            _MOD.read_installed_apk_sha256("adb", "emulator-5556", _MOD.PACKAGE, fake_run)

    def test_empty_or_failed_pull_after_root_fails_closed(self):
        def fake_run(cmd, **_kwargs):
            sub = cmd[3:]
            if sub == ["shell", "pm", "path", _MOD.PACKAGE]:
                return _cp(0, "package:/data/app/base.apk\n")
            if sub == ["shell", "getprop", "ro.build.type"]:
                return _cp(0, "userdebug\n")
            if sub in (["root"], ["wait-for-device"]):
                return _cp(0, "")
            if sub[:2] == ["pull", "/data/app/base.apk"]:
                Path(sub[2]).write_bytes(b"")
                return _cp(0, "0 bytes")
            raise AssertionError(f"Unexpected command: {cmd}")

        with self.assertRaises(RuntimeError):
            _MOD.read_installed_apk_sha256("adb", "emulator-5556", _MOD.PACKAGE, fake_run)

    def test_verify_installed_apk_sha256_fails_on_empty_invalid_or_mismatch(self):
        valid = "a" * 64
        other = "b" * 64
        _MOD.verify_installed_apk_sha256(valid, valid)
        with self.assertRaises(AssertionError):
            _MOD.verify_installed_apk_sha256(valid, "")
        with self.assertRaises(AssertionError):
            _MOD.verify_installed_apk_sha256(valid, "not-a-sha")
        with self.assertRaises(AssertionError):
            _MOD.verify_installed_apk_sha256(valid, other)


if __name__ == "__main__":
    unittest.main()
