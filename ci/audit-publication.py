"""Audit the formal libraries in the filesystem Maven repository."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

repository, checkout = map(Path, sys.argv[1:3])
apple = sys.argv[3] == "apple"
group = "moe.rinn.adaptiveglass"
version = "0.0.0-rin45.1"
repo = repository / "moe/rinn/adaptiveglass"
core = "adaptiveglass-core"
material3 = "adaptiveglass-material3"
platforms = {"iosarm64": "IOS", "iossimulatorarm64": "IOSSIMULATOR"}
upstream = "dev.shayxo.liquidglass"
pom_ns = {"m": "http://maven.apache.org/POM/4.0.0"}


def publication(artifact, extension):
    path = repo / artifact / version / f"{artifact}-{version}.{extension}"
    assert path.is_file() and path.stat().st_size > 0, path
    return path


def module(artifact):
    data = json.loads(publication(artifact, "module").read_bytes())
    component = data["component"]
    expected = artifact
    if "url" in component:
        expected, _, file = component["url"].split("/")[-3:]
        assert artifact.startswith(expected + "-") and file == f"{expected}-{version}.module", component
    assert (component["group"], component["module"], component["version"]) == (group, expected, version), component
    return data["variants"]


def dependencies(variants):
    return {
        (dep["group"], dep["module"])
        for variant in variants
        for dep in variant.get("dependencies", [])
    }


def pom(artifact):
    document = ET.parse(publication(artifact, "pom"))
    assert document.findtext("m:artifactId", namespaces=pom_ns) == artifact
    assert document.findtext("m:groupId", namespaces=pom_ns) == group
    assert document.findtext("m:version", namespaces=pom_ns) == version
    assert document.findtext("m:licenses/m:license/m:name", namespaces=pom_ns) == "Apache License, Version 2.0"
    return {
        (dep.findtext("m:groupId", namespaces=pom_ns), dep.findtext("m:artifactId", namespaces=pom_ns))
        for dep in document.findall("m:dependencies/m:dependency", pom_ns)
    }


def inspect_swift_archive(archive, platform):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "libAdaptiveGlassEffect.a"
        path.write_bytes(archive)
        subprocess.run(["xcrun", "ar", "-x", str(path)], cwd=folder, check=True)
        objects = list(Path(folder).glob("*.o"))
        assert len(objects) == 1, objects
        obj = str(objects[0])
        assert subprocess.check_output(["xcrun", "lipo", "-archs", obj], text=True).strip() == "arm64"
        build = subprocess.check_output(["xcrun", "vtool", "-show-build", obj], text=True)
        fields = dict(line.split(maxsplit=1) for line in build.splitlines() if len(line.split()) >= 2)
        assert fields["platform"] == platform and fields["minos"] == "17.5", build
        symbols = subprocess.check_output(["xcrun", "nm", "-m", obj], text=True)
        assert sum(line.endswith("_OBJC_CLASS_$_AGGlassEffectFactory") and "undefined" not in line
                   for line in symbols.splitlines()) == 1, symbols
        imports = [line for line in symbols.splitlines() if line.endswith("_OBJC_CLASS_$_UIGlassEffect")]
        assert imports and all("weak external" in line for line in imports), imports
        print(build, end="")
        print(*imports, sep="\n")


for name, delegate in ((core, "liquidglass"), (material3, "liquidglass-material3")):
    variants = module(name)
    links = {v["available-at"]["module"] for v in variants if "available-at" in v}
    assert f"{name}-android" in links, links
    assert not {dep for dep in dependencies(variants) if dep[0] == upstream}, variants
    pom(name)
    with zipfile.ZipFile(publication(name, "jar")) as artifact:
        assert artifact.testzip() is None and "META-INF/LICENSE" in artifact.namelist()
        assert "META-INF/kotlin-project-structure-metadata.json" in artifact.namelist()

    android = f"{name}-android"
    android_variants = module(android)
    runtime = [v for v in android_variants if v["attributes"].get("org.gradle.usage") == "java-runtime"]
    assert {dep[1] for dep in dependencies(runtime) if dep[0] == upstream} == {delegate}, runtime
    if name == material3:
        assert (group, f"{core}-android") in dependencies(runtime) or (group, core) in dependencies(runtime), runtime
    else:
        assert not any("material3" in dep[1] for dep in dependencies(android_variants)), android_variants
    assert any(dep[0] == upstream and dep[1] in {delegate, f"{delegate}-android"} for dep in pom(android))
    upstream_licenses = checkout / "adaptiveglass-core/src/androidMain/assets/licenses/liquidglass"
    with zipfile.ZipFile(publication(android, "aar")) as artifact:
        assert {"AndroidManifest.xml", "classes.jar", "META-INF/com/android/build/gradle/aar-metadata.properties"} <= set(artifact.namelist())
        manifest = ET.fromstring(artifact.read("AndroidManifest.xml"))
        assert manifest.find("uses-sdk").get("{http://schemas.android.com/apk/res/android}minSdkVersion") == "24"
        if name == core:
            for entry in ("LICENSE", "NOTICE"):
                assert artifact.read(f"assets/licenses/liquidglass/{entry}") == (upstream_licenses / entry).read_bytes()

    licenses = repo / name / version / f"{name}-{version}-licenses.zip"
    with zipfile.ZipFile(licenses) as artifact:
        assert artifact.read("LICENSE") == (checkout / "LICENSE").read_bytes()
        for entry in ("LICENSE", "NOTICE"):
            assert artifact.read(f"third-party/liquidglass/{entry}") == (upstream_licenses / entry).read_bytes()

    if apple:
        assert {f"{name}-{target}" for target in platforms} <= links, links
        for target, platform in platforms.items():
            artifact = f"{name}-{target}"
            assert not {dep for dep in dependencies(module(artifact)) if dep[0] == upstream}
            assert not {dep for dep in pom(artifact) if dep[0] == upstream}
            directory = publication(artifact, "klib").parent
            interops = list(directory.glob("*-cinterop-*.klib"))
            if name == core:
                assert len(interops) == 1, interops
                with zipfile.ZipFile(interops[0]) as klib:
                    archives = [entry for entry in klib.namelist() if entry.endswith("/libAdaptiveGlassEffect.a")]
                    assert len(archives) == 1, archives
                    inspect_swift_archive(klib.read(archives[0]), platform)
            else:
                assert not interops, interops

paths = {str(path.resolve()).encode() for path in (checkout, repository)}
paths |= {path.resolve().as_posix().encode() for path in (checkout, repository)}
for path in sorted(repo.rglob("*")):
    if path.suffix not in {".aar", ".jar", ".klib", ".module", ".pom", ".xml", ".zip"}:
        continue
    content = path.read_bytes()
    print(f"{hashlib.sha256(content).hexdigest()}  {path.relative_to(repository).as_posix()}")
    if path.suffix in {".pom", ".module", ".xml"}:
        assert not any(root in content for root in paths), path
        continue
    with zipfile.ZipFile(path) as artifact:
        for entry in artifact.namelist():
            assert not entry.startswith("/") and ".." not in Path(entry).parts, entry
            assert "adaptiveglass/sample" not in entry and "adaptiveglass/consumer" not in entry, entry
            assert not entry.endswith((".jks", ".keystore", "local.properties")), entry
            content = artifact.read(entry)
            assert not any(root in content for root in paths), (path, entry)
