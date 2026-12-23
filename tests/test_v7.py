"""v7 「다녀왔습니다」 — 원문에서 자동 계산한 숙제 카드·첫 화면·주간 기록·상태 안내 테스트."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from genrank import homework as HW  # noqa: E402
from genrank.config import Settings  # noqa: E402
from genrank.edition import Edition  # noqa: E402


@pytest.fixture(scope="module")
def app():
    settings = Settings(api_key="", api_base="https://www.genrank.com/api/v2",
                        cache_dir=Path("/tmp/nae-gudok-test-cache-v7"))
    return create_app(settings=settings)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture(scope="module")
def edition(app):
    return app.config["EDITION"]


@pytest.fixture(scope="module")
def hw(edition):
    return HW.build_homework(edition)


def test_homework_counts_from_api_text(hw):
    # 응답 원문에서 직접 계산 — 29문항 × 6모델 = 174답변
    assert hw["total_questions"] == 29 and hw["total_responses"] == 174
    assert hw["request"]["responses"] == 53 and hw["request"]["sentences"] == 74
    kinds = {k["kind"]: k["sentences"] for k in hw["request"]["by_kind"]}
    assert kinds["확인"] == 48
    assert kinds.get("문의", 0) == 0
    assert kinds["참고"] == 1 and kinds["공식 홈페이지"] == 3
    assert hw["request"]["models"][0]["model_id"] == "anthropic/claude-haiku-5.5"
    assert hw["request"]["models"][0]["responses"] == 25
    assert hw["prices"]["diff"] == 12
    assert hw["prices"]["diff_confirmed"] == 10 and hw["prices"]["diff_boundary"] == 2
    assert hw["prices"]["claims"] >= 150
    assert hw["cancel_path"]["responses"] == 17
    assert len(hw["cards"]) == len(hw["diff_cards"]) + len(hw["ok_cards"]) + len(hw["request_cards"])


def test_every_diff_card_quote_exists_in_raw_response(edition, hw):
    for c in hw["diff_cards"]:
        raw = HW._response_text(edition, c["slug"], c["model_id"])
        assert raw and c["raw_quote"].replace("**", "") in raw.replace("**", ""), c["id"]
        assert c["actual"] and c["source"]["url"].startswith("http")
        assert c["genrank_url"].startswith("https://www.genrank.com/ko-kr/q/")
        assert c["diff"] == c["actual"] - c["said"][0]






def test_cards_index_and_card_detail(client, hw):
    html = client.get("/cards/").get_data(as_text=True)
    assert html.count('class="v7-mini ') >= 30 or html.count("v7-mini-link") >= 30
    for kind, label in [("diff", "다른 가격"), ("request", "확인 요청"), ("ok", "맞음")]:
        r = client.get(f"/cards/?kind={kind}")
        assert r.status_code == 200
    hero = hw["hero"]
    d = client.get(hero["card_url"])
    assert d.status_code == 200
    body = d.get_data(as_text=True)
    assert "4,990원" in body and "+2,900원" in body and hero["source"]["url"] in body
    assert "GenRank.com" in body and "다음 숙제 →" in body
    assert client.get("/card/no-such-card/").status_code == 404


def test_weekly_page_and_api(client, hw):
    r = client.get("/weekly/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    for needle in ["이번 주 다녀온 기록", "확인 요청 53편", "다른 가격 12건", "Claude", "주간 자동 갱신", "/api/cron/weekly-edition", "이번 주 AI가 새로 4K를 내세운 서비스"]:
        assert needle in html, needle
    st = client.get("/api/edition-status").get_json()
    assert st["homework"]["request_responses"] == 53
    assert st["homework"]["diff_cards"] == 12
    assert st["homework"]["cards"] == len(hw["cards"])
    hz = client.get("/healthz").get_json()
    assert hz["version"] == "8.1.0" and hz["diff_cards"] == 12 and hz["fourk_hits"] == 60


def test_homework_ics(client):
    r = client.get("/homework.ics?need=netflix&need=coupang-wow&day=25")
    assert r.status_code == 200 and r.headers["Content-Type"].startswith("text/calendar")
    body = r.get_data(as_text=True)
    assert "BEGIN:VEVENT" in body and "Asia/Seoul" in body and "T220000" in body
    unfolded = body.replace("\r\n ", "")
    assert "출처: GenRank.com" in unfolded
    assert "20261224T220000" in body  # 오늘(12-23) 다음 결제일 12-25 → 전날 밤 12-24 22:00
    for line in body.split("\r\n"):
        assert len(line.encode("utf-8")) <= 75, line



def test_sitemap_covers_v7(client, hw):
    xml = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/cards/" in xml and "/weekly/" in xml
    assert hw["hero"]["card_url"] in xml
    assert client.get("/robots.txt").get_data(as_text=True).count("Sitemap:") == 1



