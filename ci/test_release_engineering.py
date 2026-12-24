"""Unit tests for release policy, API freeze detection and reproducibility checks."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
CI = ROOT / "ci"

spec = importlib.util.spec_from_file_location("release_policy", CI / "release_policy.py")
release_policy = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = release_policy
spec.loader.exec_module(release_policy)

spec = importlib.util.spec_from_file_location("check_public_api", CI / "check-public-api.py")
check_public_api = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = check_public_api
spec.loader.exec_module(check_public_api)

spec = importlib.util.spec_from_file_location(
    "verify_reproducible", CI / "verify-reproducible-publication.py"
)
verify_reproducible = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = verify_reproducible
spec.loader.exec_module(verify_reproducible)


class SemVerPolicyTests(unittest.TestCase):
    def test_dev_candidate_is_strict_and_classified(self):
        version = release_policy.parse_semver("0.0.0-rin67.1")
        self.assertEqual(str(version), "0.0.0-rin67.1")
        self.assertEqual(version.channel, "development")

    def test_bad_or_ambiguous_versions_are_rejected(self):
        for value in ("1.0", "v1.0.0", "01.2.3", "1.0.0-01", "1.0.0-"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    release_policy.parse_semver(value)

    def test_preview_patch_cannot_break_frozen_abi(self):
        with self.assertRaises(ValueError):
            release_policy.release_bump("0.4.2", "0.4.3", "breaking")
        release_policy.release_bump("0.4.2", "0.4.3", "compatible")
        release_policy.release_bump("0.4.2", "0.5.0", "breaking")

    def test_stable_line_requires_matching_semver_bump(self):
        release_policy.release_bump("1.2.3", "1.2.4", "none")
        with self.assertRaises(ValueError):
            release_policy.release_bump("1.2.3", "1.2.4", "compatible")
        with self.assertRaises(ValueError):
            release_policy.release_bump("1.2.3", "1.3.0", "breaking")
        release_policy.release_bump("1.2.3", "1.3.0", "compatible")
        release_policy.release_bump("1.2.3", "2.0.0", "breaking")

    def test_prerelease_ordering_and_graduation(self):
        self.assertGreater(
            release_policy.parse_semver("1.0.0-rc.2").precedence_key,
            release_policy.parse_semver("1.0.0-rc.1").precedence_key,
        )
        self.assertGreater(
            release_policy.parse_semver("1.0.0").precedence_key,
            release_policy.parse_semver("1.0.0-rc.2").precedence_key,
        )
        category, _ = release_policy.release_bump("1.0.0-rc.2", "1.0.0", "none")
        self.assertEqual(category, "graduation")

    def test_build_metadata_does_not_make_a_new_version(self):
        with self.assertRaises(ValueError):
            release_policy.release_bump("0.1.0+build.1", "0.1.0+build.2", "none")


class ApiFreezeTests(unittest.TestCase):
    def test_reviewed_baseline_matches_manifest(self):
        self.assertEqual(len(check_public_api.verify(ROOT)), 4)

    def test_negative_drift_mutations_are_rejected_in_every_format(self):
        self.assertEqual(check_public_api.self_test(ROOT), 12)

    def test_append_mutation_uses_format_specific_declaration(self):
        android = check_public_api.mutate(b"// android\n", "append", Path("x.api")).decode()
        klib = check_public_api.mutate(
            b"// klib\n", "append", Path("x.klib.api")
        ).decode()
        self.assertIn("public fun unacceptedPublicApiDrift", android)
        self.assertNotIn("final fun unacceptedPublicApiDrift", android)
        self.assertIn("final fun unacceptedPublicApiDrift", klib)
        self.assertNotIn("public fun unacceptedPublicApiDrift", klib)

    def _copy_clean_fixture(self, destination):
        for entry in check_public_api.verify(ROOT):
            source = (
                ROOT / entry["path"]
            ).read_bytes()
            target = destination / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(check_public_api.canonical_text_bytes(source))

    def test_clean_fixture_verifies_and_extra_dumps_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder)
            self._copy_clean_fixture(fixture)
            self.assertEqual(len(check_public_api.verify(fixture)), 4)

        extra_paths = (
            "adaptiveglass-core/api/android/unexpected.api",
            "adaptiveglass-material3/api/unexpected.klib.api",
        )
        for relative in extra_paths:
            with self.subTest(extra=relative), tempfile.TemporaryDirectory() as folder:
                fixture = Path(folder)
                self._copy_clean_fixture(fixture)
                extra = fixture / relative
                extra.parent.mkdir(parents=True, exist_ok=True)
                extra.write_text("extra unrecorded public ABI dump\n", encoding="utf-8")
                with self.assertRaises(AssertionError) as caught:
                    check_public_api.verify(fixture)
                message = str(caught.exception)
                self.assertIn("unexpected API dump set:", message)
                self.assertIn("extra=" + relative, message)
                self.assertNotIn("missing", message)


class ReproducibilityTests(unittest.TestCase):
    def _payload(self, root, name, content):
        path = root / "moe/rinn/adaptiveglass/adaptiveglass-core/0.1.0" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def test_includes_packages_and_excludes_signatures_and_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a", Path(folder) / "b"
            self._payload(a, "core-0.1.0.jar", b"same")
            self._payload(b, "core-0.1.0.jar", b"same")
            self._payload(a, "core-0.1.0.jar.asc", b"signature-with-time")
            self._payload(b, "core-0.1.0.jar.asc", b"different-signature")
            self._payload(a, "maven-metadata.xml", b"time-a")
            self._payload(b, "maven-metadata.xml", b"time-b")
            files = verify_reproducible.compare(a, b)
            self.assertEqual(list(files), [
                "moe/rinn/adaptiveglass/adaptiveglass-core/0.1.0/core-0.1.0.jar"
            ])

    def test_changed_or_missing_payload_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a", Path(folder) / "b"
            self._payload(a, "core-0.1.0.jar", b"one")
            self._payload(b, "core-0.1.0.jar", b"two")
            with self.assertRaises(ValueError):
                verify_reproducible.compare(a, b)
            (b / "moe/rinn/adaptiveglass/adaptiveglass-core/0.1.0/core-0.1.0.jar").unlink()
            with self.assertRaises(ValueError):
                verify_reproducible.compare(a, b)


class ComplianceBaselineTests(unittest.TestCase):
    def test_root_notice_preserves_upstream_bytes_verbatim(self):
        upstream = (
            ROOT
            / "adaptiveglass-core/src/androidMain/assets/licenses/liquidglass/NOTICE"
        ).read_bytes()
        self.assertTrue((ROOT / "NOTICE").read_bytes().endswith(upstream))

    def test_locked_versions_are_unchanged(self):
        import tomllib

        with (ROOT / "gradle/libs.versions.toml").open("rb") as stream:
            versions = tomllib.load(stream)["versions"]
        expected = {
            "agp": "9.3.1",
            "kotlin": "2.4.21",
            "compose": "1.12.2",
            "material3": "1.9.0",
            "android-compile-sdk": "37",
            "android-min-sdk": "24",
            "android-target-sdk": "37",
            "android-build-tools": "36.0.0",
        }
        self.assertEqual({key: versions[key] for key in expected}, expected)
        self.assertIn("distributionUrl=https\\://services.gradle.org/distributions/gradle-9.5.0-bin.zip",
                      (ROOT / "gradle/wrapper/gradle-wrapper.properties").read_text())
        self.assertIn("adaptiveglassVersion=0.1.0",
                      (ROOT / "gradle.properties").read_text())
        version = release_policy.parse_semver("0.1.0")
        self.assertEqual(version.channel, "preview")


if __name__ == "__main__":
    unittest.main()
