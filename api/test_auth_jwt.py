import unittest

import jwt
from jwt.exceptions import InvalidTokenError

from auth import ALGORITHM, SECRET_KEY, create_access_token


class TestJwtAuthentication(unittest.TestCase):
    def test_created_token_round_trips_with_configured_algorithm(self) -> None:
        token = create_access_token({"sub": "123"})

        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        self.assertEqual(payload["sub"], "123")

    def test_decode_rejects_unconfigured_algorithm(self) -> None:
        token = jwt.encode({"sub": "123"}, SECRET_KEY, algorithm="HS384")

        with self.assertRaises(InvalidTokenError):
            jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])


if __name__ == "__main__":
    unittest.main()
