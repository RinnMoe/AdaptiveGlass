#!/usr/bin/env python3
"""Compare two locally staged Maven publications byte for byte.

Compares every published payload (POM, Gradle Module Metadata, JAR/AAR/KLIB,
sources, license ZIP and tooling metadata) under the AdaptiveGlass group.
Detached signatures and per-build metadata XML are intentionally excluded:
OpenPGP signatures contain a creation time and maven-metadata.xml contains a
lastUpdated value. Release signatures are verified separately.
"""
import argparse
import hashlib
from pathlib import Path
import sys

GROUP_PATH = Path("moe/rinn/adaptiveglass")
PAYLOAD_SUFFIXES = {".jar", ".aar", ".klib", ".zip", ".pom", ".module", ".json"}
CHECKSUM_SUFFIXES = (".md5", ".sha1", ".sha256", ".sha512")


def payload_hashes(repository):
    root = repository / GROUP_PATH
    if not root.is_dir():
        raise ValueError(f"missing group directory: {root}")
    values = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        name = path.name
        if path.suffix not in PAYLOAD_SUFFIXES:
            continue
        if name.startswith("maven-metadata") or name.endswith(CHECKSUM_SUFFIXES):
            continue
        values[path.relative_to(repository).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    if not values:
        raise ValueError(f"no payload files found below {root}")
    return values


def compare(repository_a, repository_b):
    a = payload_hashes(repository_a.resolve())
    b = payload_hashes(repository_b.resolve())
    differences = []
    for name in sorted(set(a) | set(b)):
        if name not in a:
            differences.append(f"only in second publication: {name}")
        elif name not in b:
            differences.append(f"only in first publication: {name}")
        elif a[name] != b[name]:
            differences.append(f"byte difference: {name} ({a[name][:12]} != {b[name][:12]})")
    if differences:
        raise ValueError("\n".join(differences))
    return a


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository_a", type=Path)
    parser.add_argument("repository_b", type=Path)
    args = parser.parse_args(argv)
    try:
        files = compare(args.repository_a, args.repository_b)
    except (OSError, ValueError) as error:
        print(f"FAIL reproducibility: {error}", file=sys.stderr)
        return 1
    print(f"PASS reproducibility: {len(files)} published payload files are byte-identical")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
