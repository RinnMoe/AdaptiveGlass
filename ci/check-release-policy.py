#!/usr/bin/env python3
"""Validate an AdaptiveGlass version or a proposed bump against the SemVer policy."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_policy import parse_semver, release_bump  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    classify = subparsers.add_parser("classify", help="classify one strict SemVer version")
    classify.add_argument("version")
    bump = subparsers.add_parser("bump", help="check a proposed version bump and ABI impact")
    bump.add_argument("base")
    bump.add_argument("candidate")
    bump.add_argument("--abi", choices=("none", "compatible", "breaking"), default="none")
    args = parser.parse_args(argv)
    try:
        if args.command == "classify":
            version = parse_semver(args.version)
            print(
                f"PASS SemVer {version}: channel={version.channel}; "
                "publication still requires the maintainer release gate"
            )
        else:
            category, reason = release_bump(args.base, args.candidate, args.abi)
            print(f"PASS {args.base} -> {args.candidate}: {category}; {reason}")
    except ValueError as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
