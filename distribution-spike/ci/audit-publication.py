"""Check the local publication and print hashes of its substantive files."""

import hashlib
import json
from pathlib import Path
import sys
import zipfile

repo, checkout = map(Path, sys.argv[1:3])
apple = sys.argv[3] == "apple"
group = repo / "moe/rinn/adaptiveglass"
name = "distribution-spike"
version = "0.0.0-rin44.1"
files = [
    path for path in sorted(group.rglob("*"))
    if path.is_file() and path.suffix in {".aar", ".jar", ".klib", ".module", ".pom", ".xml", ".zip"}
]
assert files, f"Empty repository: {repo}"

def module(artifact):
    return json.loads((group / artifact / version / f"{artifact}-{version}.module").read_bytes())

root = module(name)
links = {variant["available-at"]["module"] for variant in root["variants"] if "available-at" in variant}
assert f"{name}-android" in links, links
assert tuple(root["component"][key] for key in ("group", "module", "version")) == (
    "moe.rinn.adaptiveglass", name, version,
)

android = module(f"{name}-android")
upstream = {"liquidglass", "liquidglass-material3"}
runtime = [
    variant for variant in android["variants"]
    if variant["attributes"].get("org.gradle.usage") == "java-runtime"
]
assert any(
    upstream <= {dep["module"] for dep in variant["dependencies"] if dep["group"] == "dev.shayxo.liquidglass"}
    for variant in runtime
), runtime

native_archives = set()
has_notice = False
checkout_names = {str(checkout.resolve()), checkout.resolve().as_posix(), str(repo.resolve()), repo.resolve().as_posix()}
paths = [p.encode() for p in checkout_names]
for path in files:
    print(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(repo).as_posix()}")
    if path.suffix in {".pom", ".module", ".xml"}:
        assert not any(p in path.read_bytes() for p in paths), path
        continue
    with zipfile.ZipFile(path) as artifact:
        for item in artifact.infolist():
            entry = item.filename
            assert not entry.startswith("/") and ".." not in Path(entry).parts, entry
            assert "adaptiveglass/sample" not in entry and "adaptiveglass/consumer" not in entry, entry
            assert not entry.endswith((".jks", ".keystore", "local.properties")), entry
            content = artifact.read(item)
            if any(p in content for p in paths):
                keys = [
                    line.split(b"=", 1)[0].decode("ascii", errors="replace")
                    for line in content.splitlines()
                    if entry == "default/manifest" and any(p in line for p in paths)
                ]
                raise AssertionError((path.name, entry, keys))
            if entry.endswith("/libAdaptiveGlassEffect.a"):
                native_archives.add(path.parent.parent.name)
            if entry == "third-party/liquidglass/NOTICE":
                assert artifact.read(entry), entry
                has_notice = True

assert has_notice, "Missing upstream notice in the license archive"
assert sum(p.suffix == ".aar" for p in files) == 1
if apple:
    ios = {f"{name}-iosarm64", f"{name}-iossimulatorarm64"}
    assert ios <= links, links
    assert ios == native_archives, native_archives
    for target in ios:
        assert (group / target / version / f"{target}-{version}.klib").is_file(), target
