#!/usr/bin/env python3
"""Verify the reviewed public API dump set against its frozen digest manifest.

This complements, rather than replaces, Kotlin Gradle Plugin's compiled
checkKotlinAbi comparison. `check` rejects any changed, missing or extra dump.
`self-test` proves that appended, removed and altered declarations in any
format are rejected. It writes only inside a temporary directory.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

MANIFEST = Path(__file__).with_name("public-api-freeze.json")


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def canonical_text_bytes(content):
    # ABI dumps are text. Normalize checkout CRLF to canonical LF so Windows
    # autocrlf checkouts and Linux/macOS checkouts verify the same digest.
    return content.replace(b"\r\n", b"\n")


def verify(root, manifest_path=MANIFEST):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != 1:
        raise AssertionError("unsupported public API freeze manifest schema")
    entries = manifest.get("files", [])
    expected_paths = {
        "adaptiveglass-core/api/android/adaptiveglass-core.api",
        "adaptiveglass-core/api/adaptiveglass-core.klib.api",
        "adaptiveglass-material3/api/android/adaptiveglass-material3.api",
        "adaptiveglass-material3/api/adaptiveglass-material3.klib.api",
    }
    actual_paths = {entry["path"] for entry in entries}
    if actual_paths != expected_paths or len(entries) != len(expected_paths):
        raise AssertionError(f"unexpected API dump set: {sorted(actual_paths)}")
    failures = []
    for entry in entries:
        path = root / entry["path"]
        if not path.is_file():
            failures.append(f"{entry['path']}: missing")
            continue
        content = canonical_text_bytes(path.read_bytes())
        if not content.strip():
            failures.append(f"{entry['path']}: empty")
            continue
        if sha256(content) != entry["sha256"]:
            failures.append(f"{entry['path']}: public ABI drift against frozen digest")
        if path.name.endswith(".klib.api"):
            if b"// Klib ABI Dump" not in content or b"iosArm64" not in content:
                failures.append(f"{entry['path']}: not an arm64 KLIB ABI dump")
        elif b"public " not in content:
            failures.append(f"{entry['path']}: not a JVM public API dump")
    if failures:
        raise AssertionError("; ".join(failures))
    return entries


def mutate(content, kind, path):
    text = content.decode("utf-8")
    if kind == "append":
        addition = (
            "\npublic fun unacceptedPublicApiDrift(): Unit = Unit\n"
            if path.suffix == ".api"
            else "\nfinal fun unacceptedPublicApiDrift()\n"
        )
        return (text + addition).encode()
    if kind == "remove":
        lines = text.splitlines(keepends=True)
        if len(lines) < 4:
            raise AssertionError(f"unexpectedly short fixture {path}")
        return "".join(lines[:-1]).encode()
    if kind == "alter":
        if not text.endswith("\n"):
            raise AssertionError(f"fixture has no final newline: {path}")
        return (text[:-1] + " \n").encode()
    raise ValueError(kind)


def self_test(root, manifest_path=MANIFEST):
    entries = verify(root, manifest_path)
    checks = 0
    with tempfile.TemporaryDirectory(prefix="adaptiveglass-api-freeze-") as temp:
        temp_root = Path(temp)
        for entry in entries:
            source = canonical_text_bytes((root / entry["path"]).read_bytes())
            for kind in ("append", "remove", "alter"):
                fixture = temp_root / entry["path"]
                fixture.parent.mkdir(parents=True, exist_ok=True)
                original = fixture.read_bytes() if fixture.exists() else None
                fixture.write_bytes(mutate(source, kind, Path(entry["path"])))
                try:
                    verify(temp_root, manifest_path)
                except AssertionError:
                    checks += 1
                else:
                    raise AssertionError(
                        f"ABI drift self-test failed to reject {kind} mutation of {entry['path']}"
                    )
                finally:
                    if original is None:
                        fixture.unlink(missing_ok=True)
                    else:
                        fixture.write_bytes(original)
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "self-test"))
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)
    try:
        entries = verify(args.root)
        if args.action == "self-test":
            checks = self_test(args.root)
            print(f"PASS public API freeze self-test: {checks} negative drift cases rejected")
        else:
            print(
                f"PASS public API freeze: {len(entries)} reviewed baseline files "
                f"({sum(1 for e in entries if 'android' in e['path'])} Android/JVM, "
                f"{sum(1 for e in entries if e['path'].endswith('.klib.api'))} Apple KLIB)"
            )
    except (AssertionError, KeyError, OSError, ValueError, json.JSONDecodeError) as error:
        print(f"FAIL public API freeze: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
