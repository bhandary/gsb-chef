import base64
import os

import pytest

from user_keys import reset_encryption_key_cache

TEST_ENCRYPTION_KEY = base64.urlsafe_b64encode(
    b"test-encryption-key-32-bytes!!!!"
).decode()
TEST_SERVICE_TOKEN = "test-service-token-not-a-secret!"

os.environ.setdefault("GSB_ENCRYPTION_KEY", TEST_ENCRYPTION_KEY)
os.environ.setdefault("GSB_SERVICE_TOKEN", TEST_SERVICE_TOKEN)


@pytest.fixture(autouse=True)
def _process_secrets(monkeypatch):
    if not os.getenv("GSB_ENCRYPTION_KEY", "").strip():
        monkeypatch.setenv("GSB_ENCRYPTION_KEY", TEST_ENCRYPTION_KEY)
    if not os.getenv("GSB_SERVICE_TOKEN", "").strip():
        monkeypatch.setenv("GSB_SERVICE_TOKEN", TEST_SERVICE_TOKEN)
    monkeypatch.setenv("GSB_TEST_MODE", "1")
    reset_encryption_key_cache()
    yield
    reset_encryption_key_cache()
