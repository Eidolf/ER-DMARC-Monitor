import unittest
from datetime import datetime, timezone

from scripts.release_version import next_stable_version, validate_release_tag


class ReleaseVersionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.november = datetime(2026, 11, 13, 9, 18, tzinfo=timezone.utc)

    def test_new_month_starts_at_patch_one(self) -> None:
        self.assertEqual(next_stable_version(["2026.10.4"], self.november), "2026.11.1")

    def test_multiple_nightlies_do_not_change_stable_candidate(self) -> None:
        tags = [
            "2026.10.4",
            "v2026.11.1-nightly.20261112.1611",
            "v2026.11.1-nightly.20261113.0918.102",
        ]

        self.assertEqual(next_stable_version(tags, self.november), "2026.11.1")

    def test_stable_after_nightly_uses_the_same_candidate(self) -> None:
        tags = ["2026.10.4", "v2026.11.1-nightly.20261113.0918"]

        self.assertEqual(
            validate_release_tag("v2026.11.1", tags + ["v2026.11.1"], self.november),
            ("2026.11.1", True),
        )

    def test_nightly_uses_unique_canonical_container_tag_without_v(self) -> None:
        container_tag, is_stable = validate_release_tag(
            "v2026.11.1-nightly.20261113.0918.102",
            ["2026.10.4"],
            self.november,
        )

        self.assertEqual(container_tag, "2026.11.1-nightly.20261113.0918.102")
        self.assertFalse(is_stable)

    def test_stable_cannot_skip_a_candidate_after_a_nightly(self) -> None:
        with self.assertRaisesRegex(ValueError, "next stable candidate is 2026.11.1"):
            validate_release_tag(
                "v2026.11.2",
                ["2026.10.4", "v2026.11.1-nightly.20261113.0918"],
                self.november,
            )

    def test_invalid_and_beta_tags_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported release tag format"):
            validate_release_tag("v2026.11.1-beta1", [], self.november)

    def test_historical_unprefixed_stable_tags_are_recognized(self) -> None:
        self.assertEqual(
            next_stable_version(["2026.11.4"], self.november),
            "2026.11.5",
        )


if __name__ == "__main__":
    unittest.main()
