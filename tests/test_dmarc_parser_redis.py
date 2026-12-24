import os
import subprocess
import sys
import unittest
from pathlib import Path


PARSER_DIR = Path(__file__).resolve().parents[1] / "dmarc-parser"


class DmarcParserRedisTests(unittest.TestCase):
    def test_redis_client_has_unbounded_socket_reads(self) -> None:
        subprocess.run(
            [
                sys.executable,
                "-c",
                "import main; client = main.create_redis_client('redis://localhost:6379/0'); "
                "assert client.connection_pool.make_connection().socket_timeout is None",
            ],
            cwd=PARSER_DIR,
            env={**os.environ, "DB_DSN": "sqlite:///:memory:"},
            check=True,
        )


if __name__ == "__main__":
    unittest.main()
