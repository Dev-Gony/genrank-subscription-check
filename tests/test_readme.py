"""v7.2 — README에 실행 방법과 쓰는 GenRank.com API 경로가 들어 있는지 검사한다 (README 자체는 수정하지 않음)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_readme_has_run_instructions_and_api_paths():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for needle in [
        "pip install -r requirements.txt",
        "python app.py",
        "GENRANK_API_KEY",
        "/runs",
        "/questions/{slug}/results",
    ]:
        assert needle in readme, needle
