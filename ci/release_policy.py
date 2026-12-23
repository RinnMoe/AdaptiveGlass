"""Semantic-version parsing and release/ABI policy for AdaptiveGlass.

This module performs no network or publication action. It is shared by release
automation and the policy unit tests so the policy has one executable meaning.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


SEMVER = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)


@dataclass(frozen=True)
class SemVer:
    major: int
    minor: int
    patch: int
    prerelease: str | None = None
    build: str | None = None

    @classmethod
    def parse(cls, value):
        if not isinstance(value, str):
            raise ValueError(f"version must be a string, got {type(value).__name__}")
        match = SEMVER.fullmatch(value)
        if not match:
            raise ValueError(f"not strict SemVer 2.0.0: {value!r}")
        major, minor, patch, prerelease, build = match.groups()
        if prerelease:
            for identifier in prerelease.split("."):
                if identifier.isdigit() and len(identifier) > 1 and identifier.startswith("0"):
                    raise ValueError(f"numeric prerelease identifier has a leading zero: {value!r}")
        return cls(int(major), int(minor), int(patch), prerelease, build)

    @property
    def core(self):
        return self.major, self.minor, self.patch

    @property
    def precedence_key(self):
        if self.prerelease is None:
            pre = (1,)
        else:
            identifiers = []
            for identifier in self.prerelease.split("."):
                identifiers.append((0, int(identifier)) if identifier.isdigit() else (1, identifier))
            pre = (0, tuple(identifiers))
        return self.major, self.minor, self.patch, pre

    @property
    def channel(self):
        if self.major == 0 and self.minor == 0:
            return "development"
        if self.major == 0:
            return "preview"
        if self.prerelease is not None:
            return "prerelease"
        return "stable"

    def __str__(self):
        value = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            value += f"-{self.prerelease}"
        if self.build:
            value += f"+{self.build}"
        return value


def parse_semver(value):
    return SemVer.parse(value)


def release_bump(base, candidate, abi_change="none"):
    """Validate a bump and its public ABI consequence.

    Returns (category, explanation) or raises ValueError.
    `abi_change` is one of:
      - none: no public ABI change
      - compatible: only backwards-compatible additions
      - breaking: removal or incompatible signature/behaviour change
    """
    if abi_change not in {"none", "compatible", "breaking"}:
        raise ValueError(f"unknown ABI change classification: {abi_change}")
    old = parse_semver(base)
    new = parse_semver(candidate)
    if new.precedence_key <= old.precedence_key:
        raise ValueError(f"{new} must have higher SemVer precedence than {old}")

    if new.core == old.core:
        if old.prerelease is not None and new.prerelease is None:
            category = "graduation"
        elif new.prerelease is not None and (old.prerelease is None or new.prerelease != old.prerelease):
            category = "prerelease"
        else:
            raise ValueError(f"{new} is not a canonical increment of {old}")
    elif new.major > old.major:
        if (new.minor, new.patch) != (0, 0):
            raise ValueError("a major increment must reset minor and patch to zero")
        category = "major"
    elif new.minor > old.minor and new.major == old.major:
        if new.patch != 0:
            raise ValueError("a minor increment must reset patch to zero")
        category = "minor"
    elif new.patch > old.patch and (new.major, new.minor) == (old.major, old.minor):
        category = "patch"
    else:
        raise ValueError(f"{new} is not a canonical increment of {old}")

    if old.major == 0:
        if old.minor == 0:
            principle = "0.0.x is a development line; promote to 0.1.0 or later for preview use"
        elif category in {"patch", "prerelease", "graduation"} and abi_change == "breaking":
            raise ValueError(
                f"0.x {category} increments must not break public ABI; use a minor bump and document the migration"
            )
        else:
            principle = "0.x preview: minor/major may break with migration notes; ABI is still frozen exactly by CI"
        return category, f"{old.channel} -> {new.channel}: {principle}"

    if abi_change == "breaking" and category != "major":
        raise ValueError("stable-line breaking ABI changes require a major version increment")
    if abi_change == "compatible" and category == "patch":
        raise ValueError("stable-line public API additions require at least a minor increment")
    return category, f"{old.channel} -> {new.channel}: {category} increment with {abi_change} ABI change"
