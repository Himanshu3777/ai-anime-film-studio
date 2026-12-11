import os, tempfile
# Must set env before importing app (settings are cached at import)
_tmp = tempfile.mkdtemp(prefix="anime-test-")
os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{_tmp}/test.db")
os.environ.setdefault("STORAGE_PATH", f"{_tmp}/storage")
os.environ.setdefault("TEMP_PATH", f"{_tmp}/storage/temp")
os.environ.setdefault("OUTPUT_PATH", f"{_tmp}/storage/output")
os.environ.setdefault("REFERENCE_PATH", f"{_tmp}/storage/references")
os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-characters-long")
# No provider keys in tests - providers must report unconfigured, not crash
for k in ["GEMINI_API_KEY","OPENAI_API_KEY","ANTHROPIC_API_KEY","NVIDIA_API_KEY","FAL_API_KEY","ELEVENLABS_API_KEY","SYNC_SO_API_KEY","CREATOMATE_API_KEY"]:
    os.environ.pop(k, None)

import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
