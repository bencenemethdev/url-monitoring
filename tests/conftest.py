import pytest
from fastapi.testclient import TestClient

from app.db import Base
from app.main import create_app

TEST_API_KEY = "t" * 32


@pytest.fixture
def client():
    test_app = create_app(
        database_url="sqlite+pysqlite:///:memory:",
        api_key=TEST_API_KEY,
        request_timeout_seconds=0.1,
    )
    Base.metadata.create_all(test_app.state.engine)
    with TestClient(test_app) as test_client:
        yield test_client
    test_app.state.engine.dispose()


@pytest.fixture
def auth_headers():
    return {"Authorization": f"Bearer {TEST_API_KEY}"}
