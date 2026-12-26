import json
import unittest
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import Mock

import main


class TestErrorHandling(unittest.IsolatedAsyncioTestCase):
    async def test_unhandled_exception_is_logged_without_exposing_details(self) -> None:
        request = Mock(spec=main.Request)
        stderr = StringIO()

        async def fail_request(_request):
            raise RuntimeError("sensitive internal details")

        with redirect_stderr(stderr):
            response = await main.db_session_middleware(request, fail_request)

        self.assertEqual(response.status_code, 500)
        self.assertEqual(json.loads(response.body), {"detail": "Internal server error"})
        self.assertIn("sensitive internal details", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
