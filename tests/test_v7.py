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


def test_home_first_screen_structure(client, hw):
    html = client.get("/").get_data(as_text=True)
    # 한 줄 제목 + 핵심 숫자 3개
    assert "대신 확인하고 왔습니다" in html
    assert "v7-stats" in html
    assert f"{hw['request']['responses']}편" in html and f"{hw['prices']['diff']}건" in html
    # 바로 판정 카드 — 기본값이 실제 API 원문의 오답 가격(쿠팡 와우 4,990 vs 7,890)
    hero = hw["hero"]
    assert hero["service_key"] == "coupang-wow" and hero["said"][0] == 4990 and hero["actual"] == 7890
    assert "4,990원" in html and "7,890원" in html and "+2,900원" in html
    assert 'id="deck"' in html and "다른 가격" in html or "다름" in html
    # 다음 숙제 · 내 구독 저장 버튼
    assert 'id="next-card"' in html and "다음 숙제 →" in html
    assert 'id="save-needs"' in html and "내 구독 저장" in html
    # AI 답변 붙여넣는 입력창 없음
    assert "<textarea" not in html
    # 공식 출처·확인일·GenRank 원문 링크
    assert hero["source"]["url"] in html
    assert "확인일" in html and hero["checked"] in html
    assert "GenRank.com 질문·응답" in html
    # 첫 HTML GenRank.com 링크 150개 이상
    assert html.count('href="https://www.genrank.com') >= 150
    # 메타·OG·canonical
    assert "<title>" in html and 'rel="canonical"' in html and 'property="og:image"' in html
    assert 'application/ld+json' in html


def test_home_no_ai_design_clichés(client):
    html = client.get("/").get_data(as_text=True)
    head = html.split("</style>")[0]
    assert "linear-gradient" not in head
    assert "backdrop-filter" not in head
    # 실측표·상태 안내 문구가 첫 HTML에 있다
    for needle in ["디자인 사양 실측표", "0px", "오류·빈 결과·느린 응답 안내 문구", "6초가 넘으면 저장된 스냅샷으로 계속 보여 드립니다"]:
        assert needle in html, needle


def test_home_personalizes_and_empty(client, hw):
    html = client.get("/?go=1&need=coupang-wow&need=naver-membership&day=25").get_data(as_text=True)
    assert "고른 2개 구독" in html
    assert "쿠팡 와우" in html and "네이버 멤버십" in html
    assert "다음에 다시 열 날" in html and "밤 10시" in html
    assert "homework.ics?need=coupang-wow&amp;need=naver-membership&amp;day=25" in html
    # 빈 선택 안내
    empty = client.get("/?go=1").get_data(as_text=True)
    assert "고른 구독이 없습니다" in empty


def test_home_demo_states_visible_korean(client):
    assert "GenRank.com API 응답이 오지 않고 있습니다" in client.get("/?demo=error").get_data(as_text=True)
    assert "아직 이번 주 측정이 올라오지 않았습니다" in client.get("/?demo=empty").get_data(as_text=True)
    loading = client.get("/?demo=loading").get_data(as_text=True)
    assert "불러오는 중" in loading and "6초가 넘으면" in loading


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
    for needle in ["이번 주 다녀온 기록", "확인 요청 53편", "다른 가격 12건", "Claude", "주간 자동 갱신", "/api/cron/weekly-edition"]:
        assert needle in html, needle
    st = client.get("/api/edition-status").get_json()
    assert st["homework"]["request_responses"] == 53
    assert st["homework"]["diff_cards"] == 12
    assert st["homework"]["cards"] == len(hw["cards"])
    hz = client.get("/healthz").get_json()
    assert hz["version"] == "7.0.0" and hz["diff_cards"] == 12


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


def test_copy_and_save_hooks(client):
    html = client.get("/").get_data(as_text=True)
    for needle in ['id="share-line"', 'id="copy-share"', "한 줄 공유 카드 복사", "/static/homework.js",
                   "danyeowassseumnida-v7", 'id="save-mine"']:
        assert needle in html, needle


def test_sitemap_covers_v7(client, hw):
    xml = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/cards/" in xml and "/weekly/" in xml
    assert hw["hero"]["card_url"] in xml
    assert client.get("/robots.txt").get_data(as_text=True).count("Sitemap:") == 1


def test_v7_1_who_facts_todo_and_og(client, hw):
    html = client.get("/").get_data(as_text=True)
    # 대상·순간 한 줄
    assert "전날 밤 10시" in html and "월급 200만 원대 1인가구 30대 직장인" in html
    # 숨은 사실 3줄 (원문 교차 계산)
    assert "이 서비스가 아니면 알 수 없던 사실" in html
    for line in hw["facts"]["lines"]:
        assert line in html
    assert hw["facts"]["request_with_price"] == 13 and hw["facts"]["request_with_cancel"] == 10
    # 지금 할 일 — 해지 경로 (쿠팡 와우)
    assert "지금 할 일" in html and "마이쿠팡 → 와우 멤버십 → 해지하기" in html
    # 첫 화면 실시간 상태 줄 · 390 스크린샷
    assert 'id="live-status"' in html and "v7-mobile-home.png" in html
    # 페이지별 OG 이미지 분리
    assert "og-cards.png" in client.get("/cards/").get_data(as_text=True)
    assert "og-weekly.png" in client.get("/weekly/").get_data(as_text=True)
    assert f"og-card-{hw['hero']['id']}.png" in client.get(hw["hero"]["card_url"]).get_data(as_text=True)


def test_real_error_and_empty_states(client, monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module.HW, "build_homework", lambda ed: (_ for _ in ()).throw(RuntimeError("boom")))
    fresh = create_app(settings=Settings(api_key="", api_base="https://www.genrank.com/api/v2",
                                         cache_dir=Path("/tmp/nae-gudok-test-cache-v7-err")))
    r = fresh.test_client().get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "지금 숙제 카드를 만들지 못했습니다" in html and "잠시 뒤 다시 열어" in html
    monkeypatch.undo()
    # 카드가 0장인 에디션 → 자동 빈 결과 안내
    from genrank import homework as HW2
    orig = HW2.build_homework
    def empty_hw(ed):
        h = orig(ed)
        h["cards"] = []; h["diff_cards"] = []; h["hero"] = None
        return h
    monkeypatch.setattr(app_module.HW, "build_homework", empty_hw)
    fresh2 = create_app(settings=Settings(api_key="", api_base="https://www.genrank.com/api/v2",
                                          cache_dir=Path("/tmp/nae-gudok-test-cache-v7-empty")))
    html2 = fresh2.test_client().get("/").get_data(as_text=True)
    assert "아직 이번 주 숙제 카드가 없습니다" in html2
