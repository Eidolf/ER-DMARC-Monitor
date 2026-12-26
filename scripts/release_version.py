#!/usr/bin/env python3
"""Validate DMARC Monitor SemVer release tags against Stable tags."""

import argparse
import re
import subprocess
import sys
from collections.abc import Iterable
from datetime import datetime

VERSION_PATTERN = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
STABLE_TAG_PATTERN = re.compile(rf"^v(?P<version>{VERSION_PATTERN})$")
HISTORICAL_STABLE_TAG_PATTERN = re.compile(rf"^v?(?P<version>{VERSION_PATTERN})$")
NIGHTLY_TAG_PATTERN = re.compile(
    rf"^v(?P<version>{VERSION_PATTERN})"
    r"-nightly\.(?P<date>[0-9]{8})\.t(?P<time>[0-9]{4})\.(?P<run_id>[1-9][0-9]*)$"
)


def parse_stable_tag(tag: str) -> tuple[int, int, int] | None:
    """Parse a Stable SemVer tag, including historical tags without a v prefix."""
    match = HISTORICAL_STABLE_TAG_PATTERN.fullmatch(tag)
    if match is None:
        return None
    major, minor, patch = (int(part) for part in match.group("version").split("."))
    return major, minor, patch


def parse_version(version: str) -> tuple[int, int, int]:
    """Parse a canonical SemVer value without a leading v."""
    if re.fullmatch(VERSION_PATTERN, version) is None:
        raise ValueError(f"Unsupported SemVer version: {version}")
    major, minor, patch = (int(part) for part in version.split("."))
    return major, minor, patch


def latest_stable_version(tags: Iterable[str]) -> tuple[int, int, int] | None:
    """Return the highest Stable tag, excluding all pre-release tags."""
    return max(
        (version for tag in tags if (version := parse_stable_tag(tag)) is not None),
        default=None,
    )


def validate_candidate_version(
    version: str,
    tags: Iterable[str],
    release_type: str,
) -> tuple[str, bool]:
    """Validate a manually selected Stable candidate or Nightly baseline."""
    candidate = parse_version(version)
    stable_tags = list(tags)
    latest = latest_stable_version(stable_tags)

    if latest is None:
        if candidate != (1, 0, 0):
            raise ValueError("The first Stable release must be version 1.0.0.")
    elif candidate <= latest:
        raise ValueError(
            f"Version {version} must be greater than the latest Stable version "
            f"{'.'.join(map(str, latest))}."
        )

    if release_type == "stable":
        return f"v{version}", True
    if release_type == "nightly":
        return version, False
    raise ValueError(f"Unsupported release type: {release_type}")


def validate_release_tag(
    tag: str,
    tags: Iterable[str],
) -> tuple[str, bool]:
    """Validate a release tag and return its container version and stability."""
    known_tags = list(tags)
    baseline_tags = [known_tag for known_tag in known_tags if known_tag != tag]

    stable_match = STABLE_TAG_PATTERN.fullmatch(tag)
    if stable_match is not None:
        version = stable_match.group("version")
        validate_candidate_version(version, baseline_tags, "stable")
        return version, True

    nightly_match = NIGHTLY_TAG_PATTERN.fullmatch(tag)
    if nightly_match is None:
        raise ValueError(f"Unsupported release tag format: {tag}")
    try:
        datetime.strptime(
            f"{nightly_match.group('date')}.{nightly_match.group('time')}",
            "%Y%m%d.%H%M",
        )
    except ValueError as error:
        raise ValueError(f"Invalid UTC timestamp in nightly tag: {tag}") from error

    version = nightly_match.group("version")
    validate_candidate_version(version, baseline_tags, "nightly")
    return tag.removeprefix("v"), False


def nightly_release_tag(
    version: str,
    timestamp: str,
    run_id: str,
    tags: Iterable[str],
) -> tuple[str, str, bool]:
    """Reuse a Nightly tag from this workflow run when retrying publication."""
    known_tags = list(tags)
    existing_tags = [
        match
        for tag in known_tags
        if (match := NIGHTLY_TAG_PATTERN.fullmatch(tag)) is not None
        and match.group("run_id") == run_id
    ]
    if len(existing_tags) > 1:
        raise ValueError(f"Multiple Nightly tags already exist for run {run_id}.")

    if existing_tags:
        match = existing_tags[0]
        if match.group("version") != version:
            raise ValueError(
                f"Nightly run {run_id} already uses version {match.group('version')}."
            )
        tag = match.group(0)
    else:
        tag = f"v{version}-nightly.{timestamp}.{run_id}"

    container_tag, is_stable = validate_release_tag(tag, known_tags)
    return tag, container_tag, is_stable


def get_git_tags() -> list[str]:
    """Return all local Git tags or raise an explicit error."""
    try:
        result = subprocess.run(
            ["git", "tag", "--list"],
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as error:
        raise RuntimeError("Git is required to validate a release tag.") from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr.strip() or str(error)
        raise RuntimeError(f"Unable to read Git tags: {detail}") from error
    return result.stdout.splitlines()


def print_outputs(tag: str, container_tag: str, is_stable: bool) -> None:
    print(f"release_tag={tag}")
    print(f"container_tag={container_tag}")
    print(f"is_stable={'true' if is_stable else 'false'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate")
    validate_parser.add_argument("tag", help="The Git tag to validate.")

    stable_parser = subparsers.add_parser("stable")
    stable_parser.add_argument("version", help="Stable SemVer value (for example 1.0.0).")

    nightly_parser = subparsers.add_parser("nightly")
    nightly_parser.add_argument("version", help="Stable candidate SemVer value.")
    nightly_parser.add_argument("timestamp", help="UTC timestamp in YYYYMMDD.tHHMM format.")
    nightly_parser.add_argument("run_id", help="Unique GitHub Actions run ID.")

    args = parser.parse_args()
    try:
        tags = get_git_tags()
        if args.command == "validate":
            container_tag, is_stable = validate_release_tag(args.tag, tags)
            print_outputs(args.tag, container_tag, is_stable)
        elif args.command == "stable":
            baseline_tags = [tag for tag in tags if tag != f"v{args.version}"]
            tag, is_stable = validate_candidate_version(
                args.version, baseline_tags, "stable"
            )
            print_outputs(tag, args.version, is_stable)
        else:
            if re.fullmatch(r"[0-9]{8}\.t[0-9]{4}", args.timestamp) is None:
                raise ValueError("Nightly timestamp must use YYYYMMDD.tHHMM UTC format.")
            tag, container_tag, is_stable = nightly_release_tag(
                args.version, args.timestamp, args.run_id, tags
            )
            print_outputs(tag, container_tag, is_stable)
    except (RuntimeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
