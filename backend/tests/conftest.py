import os

import pytest

from app.config import Config

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
needs_database = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
def config() -> Config:
    return Config(
        database_url=TEST_DATABASE_URL or "postgresql://localhost/none",
        supabase_url="https://example.supabase.co",
        _env_file=None,
    )
