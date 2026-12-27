"""Tests run in a throwaway project folder: no real .env, API keys, database or logs."""
import os
import tempfile

os.environ["JOBHUNT_HOME"] = tempfile.mkdtemp(prefix="jobhunt-tests-")
os.environ.update(CANDIDATE_NAME="Test Person", CANDIDATE_EMAIL="test@example.org", CANDIDATE_PHONE="000",
                  DATABASE_PATH="", DASHBOARD_PASSWORD="")
os.environ.pop("DATABASE_PATH")

import pytest  # noqa: E402

from jobhunt.db import Store  # noqa: E402


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "test.db")
