import unittest
from unittest.mock import patch

import main


class TestStartupRetries(unittest.TestCase):
    def test_nonpositive_retry_limits_fail_before_initialization(self) -> None:
        for value in ("0", "-1"):
            with self.subTest(value=value), \
                    patch.dict("os.environ", {"DB_STARTUP_RETRIES": value}), \
                    patch.object(main.SQLModel.metadata, "create_all") as create_all:
                with self.assertRaisesRegex(ValueError, "DB_STARTUP_RETRIES must be at least 1"):
                    main.on_startup()
                create_all.assert_not_called()

    def test_one_retry_attempts_initialization_and_fails(self) -> None:
        with patch.dict("os.environ", {"DB_STARTUP_RETRIES": "1"}), \
                patch.object(main.SQLModel.metadata, "create_all", side_effect=RuntimeError("unavailable")) as create_all:
            with self.assertRaisesRegex(RuntimeError, "Database not reachable after startup retries"):
                main.on_startup()
            create_all.assert_called_once_with(main.engine)
