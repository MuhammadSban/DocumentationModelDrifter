# puts Source/ on the import path, as uvicorn --app-dir Source does for the app

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Source"))

import pytest

from GitHub_Connector.settings import get_settings


@pytest.fixture(autouse=True)
def clone_cache_per_test(tmp_path, monkeypatch):
    # keeps the kept clone cache (Epic E06) inside each test's own folder, so the suite stays cold and a
    # test that clones for real leaves nothing in the shared temp root. The cache_clear calls are what
    # make it work at all: get_settings is lru_cached, so a set variable alone would change nothing.
    monkeypatch.setenv("DRIFTER_CLONE_DIR", str(tmp_path / "clone-cache"))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
