import unittest

from scripts.release_version import (
    latest_stable_version,
    nightly_release_tag,
    validate_candidate_version,
    validate_release_tag,
)


class ReleaseVersionTests(unittest.TestCase):
    def test_first_stable_release_is_v1_0_0(self) -> None:
        self.assertEqual(
            validate_candidate_version("1.0.0", [], "stable"),
            ("v1.0.0", True),
        )

    def test_first_nightly_uses_the_initial_stable_candidate(self) -> None:
        tag = "v1.0.0-nightly.20261225.t1245.123"
        self.assertEqual(validate_release_tag(tag, []), (tag.removeprefix("v"), False))

    def test_new_stable_must_be_greater_than_highest_stable_tag(self) -> None:
        tags = ["v1.0.0", "v2.0.0-nightly.20261225.t1245.123"]
        self.assertEqual(
            validate_candidate_version("1.1.0", tags, "stable"),
            ("v1.1.0", True),
        )
        self.assertEqual(latest_stable_version(tags), (1, 0, 0))

    def test_stable_candidate_cannot_repeat_or_go_backwards(self) -> None:
        for version in ("1.0.0", "0.9.9"):
            with self.subTest(version=version), self.assertRaisesRegex(
                ValueError, "must be greater than the latest Stable version 1.0.0"
            ):
                validate_candidate_version(version, ["v1.0.0"], "stable")

    def test_nightly_reuses_the_candidate_without_moving_stable_baseline(self) -> None:
        tags = [
            "v1.0.0",
            "v1.1.0-nightly.20261224.t1020.100",
            "v1.1.0-nightly.20261225.t1245.123",
        ]
        self.assertEqual(
            validate_candidate_version("1.1.0", tags, "nightly"),
            ("1.1.0", False),
        )
        self.assertEqual(latest_stable_version(tags), (1, 0, 0))

    def test_nightly_retry_reuses_its_existing_tag(self) -> None:
        existing_tag = "v1.1.0-nightly.20261225.t1245.123"
        self.assertEqual(
            nightly_release_tag(
                "1.1.0",
                "20261225.t1300",
                "123",
                ["v1.0.0", existing_tag],
            ),
            (existing_tag, existing_tag.removeprefix("v"), False),
        )

    def test_nightly_retry_rejects_a_different_version_for_the_same_run(self) -> None:
        with self.assertRaisesRegex(ValueError, "already uses version 1.1.0"):
            nightly_release_tag(
                "1.2.0",
                "20261225.t1300",
                "123",
                ["v1.0.0", "v1.1.0-nightly.20261225.t1245.123"],
            )

    def test_nightly_must_target_a_version_after_current_stable(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be greater than"):
            validate_candidate_version("1.0.0", ["v1.0.0"], "nightly")

    def test_stable_tag_can_follow_tested_nightly_candidate(self) -> None:
        self.assertEqual(
            validate_release_tag(
                "v1.1.0",
                ["v1.0.0", "v1.1.0-nightly.20261225.t1245.123"],
            ),
            ("1.1.0", True),
        )

    def test_historical_unprefixed_stable_tags_remain_in_baseline(self) -> None:
        self.assertEqual(
            validate_candidate_version("1.1.0", ["1.0.0"], "stable"),
            ("v1.1.0", True),
        )

    def test_invalid_or_noncanonical_tags_are_rejected(self) -> None:
        for tag in (
            "v1.0.0-beta.1",
            "1.0.0",
            "v01.0.0",
            "v1.1.0-nightly.20261225.1245.123",
            "v1.1.0-nightly.20261225.t2460.123",
            "v1.1.0-nightly.٢٠٢٦١٢٢٥.t1245.123",
            "v1.1.0-nightly.20261225.t1245.123٤",
        ):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                validate_release_tag(tag, ["v1.0.0"])

    def test_unicode_digits_are_rejected_in_version_inputs(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported SemVer version"):
            validate_candidate_version("1.0.1٢", ["v1.0.0"], "stable")
        with self.assertRaisesRegex(ValueError, "Unsupported release tag format"):
            nightly_release_tag("1.0.0", "20261225.t1245", "123٤", [])

    def test_invalid_first_release_version_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "first Stable release must be version 1.0.0"):
            validate_candidate_version("1.1.0", [], "stable")


if __name__ == "__main__":
    unittest.main()
