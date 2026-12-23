import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from genrank.config import Settings  # noqa: E402


@pytest.fixture()
def flask_app(tmp_path):
    settings = Settings(api_key="", api_base="http://127.0.0.1:9", cache_dir=tmp_path, timeout=0.5, live_refresh=False)
    app = create_app(settings)
    app.config["TESTING"] = True
    return app


@pytest.fixture()
def client(flask_app):
    return flask_app.test_client()
