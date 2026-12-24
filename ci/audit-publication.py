"""Fail-closed audit of the formal libraries in a local Maven repository.

Usage:
    python ci/audit-publication.py <repository> <checkout> <android|apple> [version]

The version defaults to the checked-in adaptiveglassVersion Gradle property.
All checks use only files in the staged repository and the source checkout;
this script never uploads, downloads or modifies a publication.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_policy import parse_semver  # noqa: E402

GROUP = "moe.rinn.adaptiveglass"
UPSTREAM = "dev.shayxo.liquidglass"
PLATFORMS = {"iosarm64": "IOS", "iossimulatorarm64": "IOSSIMULATOR"}
POM_NS = {"m": "http://maven.apache.org/POM/4.0.0"}


def fail(message):
    raise AssertionError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_in_version(checkout):
    properties = (checkout / "gradle.properties").read_text(encoding="utf-8")
    match = re.search(r"^adaptiveglassVersion=(.+)$", properties, re.MULTILINE)
    if not match:
        fail("gradle.properties has no adaptiveglassVersion")
    return match.group(1).strip()


class PublicationAudit:
    def __init__(self, repository, checkout, apple, version):
        self.repository = repository.resolve()
        self.checkout = checkout.resolve()
        self.apple = apple
        self.version = version
        self.repo = self.repository / "moe/rinn/adaptiveglass"
        self.license = (self.checkout / "LICENSE").read_bytes()
        self.notice = (self.checkout / "NOTICE").read_bytes()
        self.upstream_licenses = (
            self.checkout / "adaptiveglass-core/src/androidMain/assets/licenses/liquidglass"
        )

    def publication(self, artifact, extension):
        path = self.repo / artifact / self.version / f"{artifact}-{self.version}.{extension}"
        if not path.is_file() or path.stat().st_size == 0:
            fail(f"missing or empty publication: {path}")
        return path

    def classified_publication(self, artifact, classifier, extension):
        path = self.repo / artifact / self.version / (
            f"{artifact}-{self.version}-{classifier}.{extension}"
        )
        if not path.is_file() or path.stat().st_size == 0:
            fail(f"missing or empty publication: {path}")
        return path

    def module(self, artifact):
        data = json.loads(self.publication(artifact, "module").read_bytes())
        component = data["component"]
        expected = artifact
        if "url" in component:
            expected, _, filename = component["url"].split("/")[-3:]
            if not artifact.startswith(expected + "-") or filename != f"{expected}-{self.version}.module":
                fail(f"unexpected available-at component: {component}")
        if (component["group"], component["module"], component["version"]) != (
            GROUP,
            expected,
            self.version,
        ):
            fail(f"unexpected component identity: {component}")
        variants = data["variants"]
        if not variants:
            fail(f"{artifact} has no published variants")
        return variants

    @staticmethod
    def dependencies(variants):
        return {
            (dep["group"], dep["module"])
            for variant in variants
            for dep in variant.get("dependencies", [])
        }

    def pom(self, artifact):
        path = self.publication(artifact, "pom")
        document = ET.parse(path)
        root = document.getroot()
        for field, expected in (
            ("artifactId", artifact),
            ("groupId", GROUP),
            ("version", self.version),
        ):
            if document.findtext(f"m:{field}", namespaces=POM_NS) != expected:
                fail(f"{artifact} POM has wrong {field}")
        for field in ("name", "description", "url"):
            if not document.findtext(f"m:{field}", namespaces=POM_NS):
                fail(f"{artifact} POM has no {field}")
        if document.findtext("m:licenses/m:license/m:name", namespaces=POM_NS) != (
            "Apache License, Version 2.0"
        ):
            fail(f"{artifact} POM has wrong license name")
        if document.findtext("m:licenses/m:license/m:url", namespaces=POM_NS) != (
            "https://www.apache.org/licenses/LICENSE-2.0.txt"
        ):
            fail(f"{artifact} POM has wrong license URL")
        if document.findtext("m:licenses/m:license/m:distribution", namespaces=POM_NS) != "repo":
            fail(f"{artifact} POM has wrong license distribution")
        if document.findtext("m:developers/m:developer/m:id", namespaces=POM_NS) != "Rinn":
            fail(f"{artifact} POM has unexpected developer id")
        if document.findtext("m:developers/m:developer/m:name", namespaces=POM_NS) != "Rinn":
            fail(f"{artifact} POM has unexpected developer name")
        if document.findtext("m:developers/m:developer/m:email", namespaces=POM_NS) != "dev@rinn.moe":
            fail(f"{artifact} POM has unexpected developer email")
        if document.findtext("m:developers/m:developer/m:url", namespaces=POM_NS) != (
            "https://github.com/RinnMoe"
        ):
            fail(f"{artifact} POM has unexpected developer url")
        if not document.findtext("m:scm/m:connection", namespaces=POM_NS):
            fail(f"{artifact} POM has no SCM connection")
        return {
            (
                dep.findtext("m:groupId", namespaces=POM_NS),
                dep.findtext("m:artifactId", namespaces=POM_NS),
            )
            for dep in root.findall("m:dependencies/m:dependency", POM_NS)
        }

    def inspect_swift_archive(self, archive, platform):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "libAdaptiveGlassEffect.a"
            path.write_bytes(archive)
            subprocess.run(["xcrun", "ar", "-x", str(path)], cwd=folder, check=True)
            objects = list(Path(folder).glob("*.o"))
            if len(objects) != 1:
                fail(f"expected one static archive object, got {objects}")
            obj = str(objects[0])
            if subprocess.check_output(["xcrun", "lipo", "-archs", obj], text=True).strip() != "arm64":
                fail("native archive is not arm64")
            build = subprocess.check_output(["xcrun", "vtool", "-show-build", obj], text=True)
            fields = dict(line.split(maxsplit=1) for line in build.splitlines() if len(line.split()) >= 2)
            if fields.get("platform") != platform or fields.get("minos") != "17.5":
                fail(f"unexpected native archive platform/minos: {build}")
            symbols = subprocess.check_output(["xcrun", "nm", "-m", obj], text=True)
            definitions = sum(
                line.endswith("_OBJC_CLASS_$_AGGlassEffectFactory") and "undefined" not in line
                for line in symbols.splitlines()
            )
            if definitions != 1:
                fail(f"expected one AGGlassEffectFactory definition, got {definitions}")
            imports = [
                line
                for line in symbols.splitlines()
                if line.endswith("_OBJC_CLASS_$_UIGlassEffect")
            ]
            if not imports or not all("weak external" in line for line in imports):
                fail(f"UIGlassEffect is not a weak import: {imports}")
            print(build, end="")
            print(*imports, sep="\n")

    def inspect_legal_files(self, name, jar):
        with zipfile.ZipFile(jar) as artifact:
            if artifact.testzip() is not None:
                fail(f"corrupt jar: {jar}")
            for entry, content in (("META-INF/LICENSE", self.license), ("META-INF/NOTICE", self.notice)):
                if entry not in artifact.namelist():
                    fail(f"{jar} has no {entry}")
                if artifact.read(entry) != content:
                    fail(f"{jar} {entry} differs from checkout")
            if "META-INF/kotlin-project-structure-metadata.json" not in artifact.namelist():
                fail(f"{jar} has no Kotlin project structure metadata")
            for entry in artifact.namelist():
                self.inspect_entry_path(name, entry, artifact.read(entry))

        licenses = self.classified_publication(name, "licenses", "zip")
        with zipfile.ZipFile(licenses) as artifact:
            if artifact.testzip() is not None:
                fail(f"corrupt licenses zip: {licenses}")
            for entry, content in (("LICENSE", self.license), ("NOTICE", self.notice)):
                if entry not in artifact.namelist() or artifact.read(entry) != content:
                    fail(f"{licenses} {entry} differs from checkout")
            for entry in ("LICENSE", "NOTICE"):
                path = self.upstream_licenses / entry
                if artifact.read(f"third-party/liquidglass/{entry}") != path.read_bytes():
                    fail(f"{licenses} third-party {entry} differs from the pinned upstream")
        return licenses

    def inspect_javadoc(self, artifact):
        javadoc = self.classified_publication(artifact, "javadoc", "jar")
        expected = (self.checkout / "docs/maven-central-javadoc/README.md").read_bytes()
        with zipfile.ZipFile(javadoc) as archive:
            if archive.testzip() is not None:
                fail(f"corrupt javadoc jar: {javadoc}")
            if "README.md" not in archive.namelist():
                fail(f"{javadoc} has no README.md placeholder")
            if archive.read("README.md") != expected:
                fail(f"{javadoc} README.md differs from checkout")
            for entry in archive.namelist():
                self.inspect_entry_path(javadoc, entry, archive.read(entry))
        return javadoc

    def inspect_entry_path(self, artifact, entry, content):
        if entry.startswith("/") or ".." in Path(entry).parts:
            fail(f"unsafe archive path in {artifact}: {entry}")
        if "adaptiveglass/sample" in entry or "adaptiveglass/consumer" in entry:
            fail(f"sample or consumer source leaked into {artifact}: {entry}")
        if entry.endswith((".jks", ".keystore", "local.properties")):
            fail(f"secret-like file in {artifact}: {entry}")
        for forbidden in self.forbidden_paths:
            if forbidden in content:
                fail(f"workspace path leaked into {artifact}:{entry}")

    def inspect_android(self, name, delegate):
        android = f"{name}-android"
        android_variants = self.module(android)
        runtime = [
            variant
            for variant in android_variants
            if variant["attributes"].get("org.gradle.usage") == "java-runtime"
        ]
        if not runtime:
            fail(f"{android} has no java-runtime variant")
        if {dep[1] for dep in self.dependencies(runtime) if dep[0] == UPSTREAM} != {delegate}:
            fail(f"{android} does not select the expected upstream dependency {delegate}")
        if name == "adaptiveglass-material3":
            deps = self.dependencies(runtime)
            if not ({(GROUP, "adaptiveglass-core"), (GROUP, "adaptiveglass-core-android")} & deps):
                fail(f"{android} does not depend on adaptiveglass-core")
        elif any("material3" in dep[1] for dep in self.dependencies(android_variants)):
            fail(f"{android} unexpectedly depends on Material 3")
        if not any(
            dep[0] == UPSTREAM and dep[1] in {delegate, f"{delegate}-android"}
            for dep in self.pom(android)
        ):
            fail(f"{android} POM does not declare {delegate}")

        aar = self.publication(android, "aar")
        with zipfile.ZipFile(aar) as artifact:
            names = set(artifact.namelist())
            required = {
                "AndroidManifest.xml",
                "classes.jar",
                "META-INF/com/android/build/gradle/aar-metadata.properties",
            }
            if not required <= names:
                fail(f"{aar} lacks required entries: {required - names}")
            manifest = ET.fromstring(artifact.read("AndroidManifest.xml"))
            uses_sdk = manifest.find("uses-sdk")
            if uses_sdk is None or uses_sdk.get("{http://schemas.android.com/apk/res/android}minSdkVersion") != "24":
                fail(f"{aar} does not declare minSdk 24")
            metadata = artifact.read("META-INF/com/android/build/gradle/aar-metadata.properties").decode()
            if not re.search(r"^minCompileSdk=37$", metadata, re.MULTILINE):
                fail(f"{aar} does not declare minCompileSdk=37")
            if name == "adaptiveglass-core":
                for entry in ("LICENSE", "NOTICE"):
                    path = self.upstream_licenses / entry
                    if artifact.read(f"assets/licenses/liquidglass/{entry}") != path.read_bytes():
                        fail(f"{aar} upstream {entry} differs from the pinned upstream")
            for entry in names:
                self.inspect_entry_path(aar, entry, artifact.read(entry))

    def inspect_apple(self, name, links):
        if not {f"{name}-{target}" for target in PLATFORMS} <= links:
            fail(f"{name} is missing an arm64 Apple link target: {links}")
        for target, platform in PLATFORMS.items():
            artifact = f"{name}-{target}"
            if {dep for dep in self.dependencies(self.module(artifact)) if dep[0] == UPSTREAM}:
                fail(f"{artifact} leaks an Android-only upstream dependency")
            if {dep for dep in self.pom(artifact) if dep[0] == UPSTREAM}:
                fail(f"{artifact} POM leaks an Android-only upstream dependency")
            directory = self.publication(artifact, "klib").parent
            interops = list(directory.glob("*-cinterop-*.klib"))
            if name == "adaptiveglass-core":
                if len(interops) != 1:
                    fail(f"{artifact} expected one cinterop KLIB, got {interops}")
                with zipfile.ZipFile(interops[0]) as klib:
                    archives = [
                        entry
                        for entry in klib.namelist()
                        if entry.endswith("/libAdaptiveGlassEffect.a")
                    ]
                    if len(archives) != 1:
                        fail(f"{artifact} expected one embedded Swift archive, got {archives}")
                    self.inspect_swift_archive(klib.read(archives[0]), platform)
            elif interops:
                fail(f"{artifact} unexpectedly publishes cinterops: {interops}")
            self.inspect_javadoc(artifact)

    def run(self):
        try:
            parse_semver(self.version)
        except ValueError as error:
            fail(str(error))
        self.forbidden_paths = {
            str(self.checkout).encode(),
            str(self.repository).encode(),
            self.checkout.as_posix().encode(),
            self.repository.as_posix().encode(),
        }
        if not self.repo.is_dir():
            fail(f"no AdaptiveGlass publication at {self.repo}")
        for name, delegate in (
            ("adaptiveglass-core", "liquidglass"),
            ("adaptiveglass-material3", "liquidglass-material3"),
        ):
            variants = self.module(name)
            links = {variant["available-at"]["module"] for variant in variants if "available-at" in variant}
            if f"{name}-android" not in links:
                fail(f"{name} has no Android platform link")
            if {dep for dep in self.dependencies(variants) if dep[0] == UPSTREAM}:
                fail(f"{name} root metadata declares an Android-only upstream dependency")
            self.pom(name)
            jar = self.publication(name, "jar")
            licenses = self.inspect_legal_files(name, jar)
            self.inspect_javadoc(name)
            self.inspect_android(name, delegate)
            self.inspect_javadoc(f"{name}-android")
            if self.apple:
                self.inspect_apple(name, links)
            print(
                f"AUDIT {name} {self.version}: jar={digest(jar)} licenses={digest(licenses)}"
                + (" apple=verified" if self.apple else " apple=not-checked")
            )

        allowed = {".aar", ".jar", ".klib", ".module", ".pom", ".xml", ".zip"}
        for path in sorted(self.repo.rglob("*")):
            if path.suffix not in allowed:
                continue
            content = path.read_bytes()
            print(f"{hashlib.sha256(content).hexdigest()}  {path.relative_to(self.repository).as_posix()}")
            if path.suffix in {".pom", ".module", ".xml"}:
                for forbidden in self.forbidden_paths:
                    if forbidden in content:
                        fail(f"workspace path leaked into {path}")
                continue
            with zipfile.ZipFile(path) as artifact:
                for entry in artifact.namelist():
                    self.inspect_entry_path(path, entry, artifact.read(entry))
        print(f"PASS publication audit: {self.version} ({'apple' if self.apple else 'android'})")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("target", choices=("android", "apple"))
    parser.add_argument("version", nargs="?")
    args = parser.parse_args(argv)
    version = args.version or checked_in_version(args.checkout.resolve())
    audit = PublicationAudit(args.repository, args.checkout, args.target == "apple", version)
    try:
        audit.run()
    except (AssertionError, KeyError, OSError, zipfile.BadZipFile, ET.ParseError) as error:
        print(f"FAIL publication audit: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
