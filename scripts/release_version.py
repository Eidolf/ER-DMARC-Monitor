#!/usr/bin/env python3
"""Validate DMARC release tags against the next stable CalVer version."""

import argparse
import re
import subprocess
import sys
from collections.abc import Iterable
from datetime import datetime, timezone

STABLE_TAG_PATTERN = re.compile(r"^v?(?P<year>\d{4})\.(?P<month>\d{1,2})\.(?P<patch>\d+)$")
CANONICAL_STABLE_TAG_PATTERN = re.compile(r"^v(?P<version>\d{4}\.(?:[1-9]|1[0-2])\.[1-9]\d*)$")
NIGHTLY_TAG_PATTERN = re.compile(
    r"^v(?P<version>\d{4}\.(?:[1-9]|1[0-2])\.[1-9]\d*)"
    r"-nightly\.(?P<timestamp>\d{8}\.\d{4})(?:\.(?P<run_id>\d+))?$"
)


def parse_stable_tag(tag: str) -> tuple[int, int, int] | None:
    """Parse stable tags, including historical tags without a v prefix."""
    match = STABLE_TAG_PATTERN.fullmatch(tag)
    if match is None:
        return None

    version = (
        int(match.group("year")),
        int(match.group("month")),
        int(match.group("patch")),
    )
    if version[0] < 1 or not 1 <= version[1] <= 12 or version[2] < 1:
        return None
    return version


def next_stable_version(tags: Iterable[str], now: datetime | None = None) -> str:
    """Calculate the next CalVer version from stable tags only."""
    current_time = datetime.now(timezone.utc) if now is None else now
    if current_time.tzinfo is None:
        raise ValueError("The supplied time must include a timezone.")
    current_time = current_time.astimezone(timezone.utc)
    current_period = (current_time.year, current_time.month)

    stable_versions = [
        version
        for tag in tags
        if (version := parse_stable_tag(tag)) is not None
    ]
    latest_stable = max(stable_versions, default=None)
    if latest_stable is not None and latest_stable[:2] > current_period:
        raise ValueError("The latest stable tag is in a future UTC month.")

    if latest_stable is not None and latest_stable[:2] == current_period:
        patch = latest_stable[2] + 1
    else:
        patch = 1
    return f"{current_time.year}.{current_time.month}.{patch}"


def validate_release_tag(
    tag: str,
    tags: Iterable[str],
    now: datetime | None = None,
) -> tuple[str, bool]:
    """Validate a new release tag and return its container version and stability."""
    known_tags = list(tags)
    baseline_tags = [known_tag for known_tag in known_tags if known_tag != tag]

    stable_match = CANONICAL_STABLE_TAG_PATTERN.fullmatch(tag)
    if stable_match is not None:
        version = stable_match.group("version")
        is_stable = True
    else:
        nightly_match = NIGHTLY_TAG_PATTERN.fullmatch(tag)
        if nightly_match is None:
            raise ValueError(f"Unsupported release tag format: {tag}")
        try:
            datetime.strptime(nightly_match.group("timestamp"), "%Y%m%d.%H%M")
        except ValueError as error:
            raise ValueError(f"Invalid nightly timestamp in tag: {tag}") from error
        version = nightly_match.group("version")
        is_stable = False

    expected_version = next_stable_version(baseline_tags, now)
    if version != expected_version:
        raise ValueError(
            f"Tag {tag} uses version {version}; the next stable candidate is "
            f"{expected_version}."
        )
    return tag.removeprefix("v"), is_stable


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="The Git tag that triggered this workflow.")
    args = parser.parse_args()

    try:
        version, is_stable = validate_release_tag(args.tag, get_git_tags())
    except (RuntimeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1) from error

    print(f"container_tag={version}")
    print(f"is_stable={'true' if is_stable else 'false'}")


if __name__ == "__main__":
    main()
