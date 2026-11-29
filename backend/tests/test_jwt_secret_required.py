"""auth refuses to load with a weak JWT_SECRET (anyone could forge a session).
Runs in a subprocess: JWT_SECRET set in the environment wins over .env,
because load_dotenv doesn't override variables that are already set."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]


def _import_auth(secret):
    env = {**os.environ, "JWT_SECRET": secret}
    return subprocess.run([sys.executable, "-c", "import auth"], cwd=BACKEND, env=env,
                          capture_output=True, text=True)


@pytest.mark.parametrize("secret", ["", "too-short", "generate-a-random-hex-string-here"])
def test_weak_secret_refused(secret):
    r = _import_auth(secret)
    assert r.returncode != 0 and "JWT_SECRET" in r.stderr


def test_strong_secret_accepted():
    r = _import_auth("a" * 64)
    assert r.returncode == 0, r.stderr
