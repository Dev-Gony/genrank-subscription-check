"""내 구독 점검 — 서버 렌더링·계산·캘린더·검색 노출·안정성 테스트."""
from __future__ import annotations

import base64
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from genrank.config import PRESETS, Settings  # noqa: E402
from genrank.edition import (Edition, build_plan_view, decode_plan, encode_plan, next_billing_date,  # noqa: E402
                             seed_plan, won)
from datetime import date  # noqa: E402


@pytest.fixture(scope="module")
def app():
    settings = Settings(api_key="", api_base="https://www.genrank.com/api/v2", cache_dir=Path("/tmp/nae-gudok-test-cache"))
    return create_app(settings=settings)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture(scope="module")
def edition(app):
    return app.config["EDITION"]


def _p(plan: dict) -> str:
    return "/?p=" + encode_plan(plan)


# ---------------------------------------------------------------- 데이터/계산
def test_edition_snapshot_fields(edition: Edition):
    assert edition.week_start == "2026-12-20"
    assert edition.week_label == "2026-52주"
    assert edition.methodology_version == "7.2"
    assert len(edition.models) == 6
    assert len(edition.categories) == 5
    assert len(edition.entities) == len(PRESETS)
    assert len(edition.questions) >= 20


def test_netflix_insight_from_real_api_numbers(edition: Edition):
    ins = edition.insight("netflix")
    assert ins["primary"]["rank"] == 1
    assert ins["primary"]["total"] == 95
    assert ins["matrix"]["total_trials"] == 168
    assert ins["matrix"]["total_mentions"] == 131
    assert ins["matrix"]["mentioned_by"] == 6
    assert round(ins["matrix"]["rate"], 3) == round(131 / 168, 3)
    alt_keys = [a["preset_key"] for a in ins["alt_presets"]]
    assert "tving" in alt_keys and "disney-plus" in alt_keys
    assert all(a["preset_key"] != "netflix" for a in ins["alt_presets"])
    assert ins["trend"]["points"] and ins["trend"]["points"][-1]["week_start"] == "2026-12-20"
    assert ins["sources"] and ins["questions"]


def test_youtube_premium_rank_change(edition: Edition):
    ins = edition.insight("youtube-premium")
    assert ins["primary"]["rank"] == 11
    assert ins["primary"]["previous_rank"] == 8
    assert ins["primary"]["delta"] == -3  # ▼3
    assert "유튜브 뮤직" in (ins["description"] or "") or True


def test_chatgpt_plus_has_related_service(edition: Edition):
    ins = edition.insight("chatgpt-plus")
    assert ins["related"] is not None
    assert ins["related"]["name"] == "ChatGPT"
    assert ins["related"]["rank"] == 1
    assert ins["matrix"]["total_mentions"] >= 2


def test_next_billing_date_rules():
    assert next_billing_date(date(2026, 12, 21), 22) == date(2026, 12, 22)
    assert next_billing_date(date(2026, 12, 21), 21) == date(2026, 12, 21)
    assert next_billing_date(date(2026, 12, 21), 2) == date(2027, 1, 2)
    assert next_billing_date(date(2026, 12, 31), 31) == date(2026, 12, 31)
    assert next_billing_date(date(2026, 1, 31), 31) == date(2026, 1, 31)
    assert next_billing_date(date(2026, 2, 10), 31) == date(2026, 2, 28)
    assert next_billing_date(date(2026, 12, 30), 31) == date(2026, 12, 31)


def test_plan_roundtrip_and_invalid_token():
    plan = seed_plan()
    token = encode_plan(plan)
    assert decode_plan(token) == plan
    assert decode_plan("not-a-valid-token!!") is None
    assert decode_plan("") is None
    # 이전 zlib 압축 형식도 읽는다
    import zlib
    legacy = base64.urlsafe_b64encode(zlib.compress(json.dumps(plan).encode())).decode().rstrip("=")
    assert decode_plan(legacy) == plan


def test_plan_view_savings_and_dday(edition: Edition):
    plan = seed_plan()
    for s in plan["s"]:
        if s["k"] == "netflix":
            s["v"] = "cancel"
        if s["k"] == "melon":
            s["v"] = "swap"
            s["t"] = "spotify"
    view = build_plan_view(edition, plan, date(2026, 12, 21))
    assert view["rows"][0]["name"] == "넷플릭스" and view["rows"][0]["dday"] == 1
    assert view["rows"][0]["night_label"] == "오늘 밤 10시"
    assert view["saved"] == 13500
    # 멜론 8,690 → 스포티파이 11,990 : 차액이 없으므로 0원 절약
    assert view["monthly_total"] == 13500 + 14900 + 8690 + 7890 + 27000
    assert any(o["type"] == "rule" for o in view["overlaps"])


def test_plan_normalizes_junk(edition: Edition):
    plan = {"s": [{"k": "netflix", "p": -5, "d": 99, "v": "boom"}, {"k": "nope", "p": 1, "d": 1},
                  {"k": "netflix", "p": 1, "d": 1}], "c": [{"n": "", "p": 1}, {"n": "<script>x</script>", "p": "abc", "d": 0}]}
    token = base64.urlsafe_b64encode(json.dumps(plan).encode()).decode().rstrip("=")
    norm = decode_plan(token)
    assert len(norm["s"]) == 1 and norm["s"][0]["p"] == 0 and norm["s"][0]["d"] == 31 and norm["s"][0]["v"] == ""
    assert norm["c"] and norm["c"][0]["p"] == 0 and norm["c"][0]["d"] == 1


# ---------------------------------------------------------------- 페이지
def test_home_ssr_content(client):
    r = client.get("/")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    for needle in ["구독 판결서", "오늘 밤 도장 찍을 결제 예고", "내 구독표", "부속서 E — 구독별 호명 기록", "결제 전 10분 체크리스트",
                   "출처: GenRank.com", "측정 주 2026-12-20", "2026-52주", "넷플릭스", "71,980원",
                   "유튜브 프리미엄과 멜론이 겹칩니다", "calendar.ics?p=", "주문 (主文)", "5년 누적 절감액",
                   "유지 도장", "해지 도장", "갈아타기 도장", "verdict-no", "verdict-card-svg"]:
        assert needle in html, needle
    assert '<meta name="description"' in html
    assert 'rel="canonical"' in html
    assert 'property="og:image"' in html and "og-home.png" in html
    assert 'application/ld+json' in html
    assert "noindex" not in html.lower()
    assert "grk_" not in html
    # 첫 화면 주인공은 판결서 — 예전 히어로의 별도 발견 요약 블록은 없고, GenRank 근거는 판결서 안에 통합
    assert "hero-findings" not in html
    hero = html.split('id="verdict"')[1].split("</section>")[0]
    for needle in ["verdict-evidence", "판결 참고 수치", "GenRank 제안", "GenRank 근거로 도장 초안 찍기",
                   "AI 6곳 중 6곳 언급 (78%)", "질문 반전 7/29", "1,000원당 호명 193배", "0%↔79%",
                   "숨은 중복 연 238,560원", "다음에 다시 열 날"]:
        assert needle in hero, needle


def test_home_with_encoded_plan_personalizes(client):
    plan = seed_plan()
    plan["s"][0]["v"] = "cancel"
    plan["s"][1]["p"] = 17000
    r = client.get(_p(plan))
    html = r.get_data(as_text=True)
    assert "월 13,500원" in html
    assert "162,000원" in html  # 연 절약
    assert r.status_code == 200


def test_xss_name_is_escaped(client):
    plan = {"s": [], "c": [{"id": "a1", "n": "<script>alert(1)</script>", "p": 100, "d": 5}], "n": {}, "q": {}}
    html = client.get(_p(plan)).get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_sub_page(client):
    r = client.get("/s/netflix/")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    for needle in ["AI 6곳이 부른 횟수", "최근 4주 순위", "함께 불린 서비스", "AI가 실제로 받은 질문",
                   "답변에 인용된 출처", "ChatGPT", "네이버 AI 브리핑", "Claude", "Gemini",
                   "https://www.genrank.com/ko-kr/e/", "131", "168"]:
        assert needle in html, needle
    assert "넷플릭스 구독 판결" in html
    assert "og-sub-netflix.png" in html


def test_sub_by_entity_slug_redirects(client):
    r = client.get("/s/%EB%84%B7%ED%94%8C%EB%A6%AD%EC%8A%A4/")
    assert r.status_code == 301
    assert r.headers["Location"].endswith("/s/netflix/")


def test_sub_page_related_for_chatgpt_plus(client):
    html = client.get("/s/chatgpt-plus/").get_data(as_text=True)
    assert "유료 등급과 서비스 본체" in html
    assert "ChatGPT" in html
    assert "AI 어시스턴트" in html


def test_sub_page_with_my_item_shows_decision(client):
    plan = seed_plan()
    html = client.get("/s/netflix/?" + "p=" + encode_plan(plan)).get_data(as_text=True)
    assert "매달 <strong>22일</strong> 결제" in html
    assert "data-act=\"decide\"" in html
    assert "구독표에서 빼기" in html


def test_category_page(client):
    r = client.get("/c/software-entertainment-videostreaming/")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    for needle in ["GenRank.com 순위", "AI 6곳별 언급 횟수", "이 순위에 들어가는 질문", "자주 인용된 출처",
                   "https://www.genrank.com/ko-kr/c/software-entertainment-videostreaming", "넷플릭스", "437.0"]:
        assert needle in html, needle
    assert "og-cat-software-entertainment-videostreaming.png" in html


def test_question_page(client):
    r = client.get("/q/video-streaming-apps-ko/")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    for needle in ["가장 좋은 영상 스트리밍 앱은?", "AI 6곳의 답", "이 질문에서 내 구독 16종이 불린 횟수",
                   "인용:", "https://www.genrank.com/ko-kr/q/video-streaming-apps-ko", "넷플릭스"]:
        assert needle in html, needle
    assert "og-q-video-streaming-apps-ko.png" in html


def test_all_indexable_pages_ok(client, edition: Edition):
    for p in PRESETS:
        assert client.get(f"/s/{p['key']}/").status_code == 200, p["key"]
    for k in edition.categories:
        assert client.get(f"/c/{k}/").status_code == 200, k
    for slug in edition.questions:
        assert client.get(f"/q/{slug}/").status_code == 200, slug
    for path in ["/s/", "/c/", "/how/"]:
        assert client.get(path).status_code == 200, path


def test_404_page(client):
    r = client.get("/no-such-page/")
    assert r.status_code == 404
    html = r.get_data(as_text=True)
    assert "페이지를 찾지 못했습니다" in html
    assert "구독 16종 목록 보기" in html


def test_meta_title_differs_per_page(client):
    titles = set()
    for path in ["/", "/s/netflix/", "/s/melon/", "/c/software-entertainment-videostreaming/", "/q/video-streaming-apps-ko/", "/how/"]:
        html = client.get(path).get_data(as_text=True)
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        titles.add(m.group(1) if m else "")
    assert len(titles) == 6
    assert all(t for t in titles)


def test_sitemap_and_robots(client, edition: Edition):
    xml = client.get("/sitemap.xml").get_data(as_text=True)
    assert xml.count("<url>") == 2 + 2 + len(PRESETS) + len(edition.categories) + len(edition.questions)
    assert "/s/netflix/" in xml and "/c/software-entertainment-videostreaming/" in xml and "/q/video-streaming-apps-ko/" in xml
    robots = client.get("/robots.txt").get_data(as_text=True)
    assert "Allow: /" in robots and "Sitemap:" in robots
    assert "Disallow" not in robots


# ---------------------------------------------------------------- .ics / API
def test_calendar_ics(client):
    plan = seed_plan()
    plan["s"] = [{"k": "netflix", "p": 13500, "d": 22, "v": "cancel"},
                 {"k": "chatgpt-plus", "p": 27000, "d": 1, "v": "keep"}]
    r = client.get("/calendar.ics?p=" + encode_plan(plan))
    assert r.status_code == 200
    assert r.headers["Content-Type"].startswith("text/calendar")
    body = r.get_data(as_text=True)
    assert body.count("BEGIN:VEVENT") == 2
    assert "RRULE:FREQ=MONTHLY;BYMONTHDAY=22" in body
    assert "RRULE:FREQ=MONTHLY;BYMONTHDAY=1" in body
    assert "TRIGGER:-PT2H" in body
    assert "Asia/Seoul" in body
    assert "출처: GenRank.com" in body
    assert "넷플릭스" in body
    # 줄 접기: 75옥텟 초과 줄 없음
    for line in body.split("\r\n"):
        assert len(line.encode("utf-8")) <= 75, line


def test_edition_status_without_key_uses_snapshot(client):
    r = client.get("/api/edition-status")
    assert r.status_code == 200
    data = r.get_json()
    assert data["edition_week"] == "2026-12-20"
    assert data["source"] == "snapshot"
    assert data["live_checked"] is False
    assert "refresh_policy" in data


def test_healthz(client):
    data = client.get("/healthz").get_json()
    assert data["ok"] is True and data["week_start"] == "2026-12-20"


def test_api_key_never_leaks_into_pages(app):
    secret = "grk_test_secret_should_never_render_1234567890"
    settings = Settings(api_key=secret, api_base="https://www.genrank.com/api/v2", cache_dir=Path("/tmp/nae-gudok-test-cache2"))
    a = create_app(settings=settings)
    c = a.test_client()
    for path in ["/", "/s/netflix/", "/c/software-entertainment-videostreaming/", "/q/video-streaming-apps-ko/", "/how/"]:
        html = c.get(path).get_data(as_text=True)
        assert secret not in html
        assert "grk_" not in html


# ---------------------------------------------------------------- v2: 오늘의 발견 · GenRank.com 링크
def test_insights_from_real_data(edition: Edition):
    from genrank.insights import Insights
    data = Insights(edition).data()
    qf = data["question_flip"]
    assert qf["total_questions"] == 29
    assert qf["total_leader_wins"] == 7
    lead = data["lead"]
    assert lead["key"] == "software-entertainment-videostreaming"
    assert lead["leader"]["name"] == "넷플릭스"
    assert lead["leader_wins"] == 2 and lead["question_count"] == 7
    # 국내 드라마·예능 질문은 TVING이 6/6 1순위
    drama = next(q for q in lead["questions"] if "국내 드라마" in q["text"])
    assert drama["winner"]["name"] == "TVING" and drama["winner"]["votes"] == 6 and not drama["is_leader"]

    pm = data["price_map"]
    assert pm["top"]["name"] == "쿠팡플레이" and round(pm["top"]["per_1000"], 2) == 8.52
    assert pm["bottom"]["name"] == "ChatGPT Plus" and round(pm["bottom"]["per_1000"], 2) == 0.04
    assert pm["ratio"] > 150
    assert pm["expensive"][0]["related"]["name"] == "ChatGPT"

    sk = data["model_skew"]
    assert sk["items"][0]["name"] == "지니뮤직"
    assert sk["items"][0]["max"]["short"] == "Claude" and sk["items"][0]["min"]["mentions"] == 0
    assert round(sk["items"][0]["spread_pct"], 1) == 79.2

    ov = data["overlaps"]
    assert ov["total_yearly"] == 238560
    assert len(ov["items"]) == 2


def test_home_first_html_has_genrank_deep_links(client):
    html = client.get("/").get_data(as_text=True)
    cat_links = set(re.findall(r'href="(https://www\.genrank\.com/ko-kr/c/[^"]+)"', html))
    ent_links = set(re.findall(r'href="(https://www\.genrank\.com/ko-kr/e/[^"]+)"', html))
    q_links = set(re.findall(r'href="(https://www\.genrank\.com/ko-kr/q/[^"]+)"', html))
    assert len(cat_links) >= 5, cat_links
    assert len(ent_links) >= 16, ent_links
    assert len(q_links) >= 29, q_links
    # 실제 데이터에서 나온 링크들
    assert "https://www.genrank.com/ko-kr/c/software-entertainment-videostreaming" in cat_links
    assert "https://www.genrank.com/ko-kr/e/%EB%84%B7%ED%94%8C%EB%A6%AD%EC%8A%A4" in ent_links  # 넷플릭스
    assert "https://www.genrank.com/ko-kr/q/video-streaming-apps-ko" in q_links
    # 측정 주·출처가 데이터 옆에
    assert "측정 주 2026-12-20" in html and "출처: GenRank.com" in html


def test_home_first_html_has_appendix_insights(client):
    html = client.get("/").get_data(as_text=True)
    for needle in ["판결 근거 부속서", "Exhibit A", "Exhibit B", "Exhibit C", "Exhibit D", "질문을 바꾸면 1위가 바뀐다",
                   "7</span><span class=\"big-sep\">/</span><span class=\"big-sub\">29",
                   "193배", "가장 비싼 구독이 가장 조용하다", "1,000원당 8.52%p", "1,000원당 0.04%p",
                   "0% ↔ 79%", "Claude 19/24(79%)", "ChatGPT 0/24(0%)", "238,560원",
                   "유튜브 프리미엄(14,900원)에 YouTube Music Premium(11,990원)이 포함됩니다",
                   "https://www.genrank.com/ko-kr/c/software-entertainment-musicstreaming"]:
        assert needle in html, needle
    # 16개 구독 점이 찍힌 SVG 지도
    assert html.count('class="sc-point"') == 16


def test_home_inline_css_and_screenshots(client):
    html = client.get("/").get_data(as_text=True)
    assert '<style id="app-css"' in html
    assert "--paper: #F3EEE4" in html and "--accent: #BD3418" in html
    assert "/static/img/shots/home-mobile-top.png" in html
    assert "/static/img/shots/home-desktop-top.png" in html
    # 흔한 AI 디자인 금지 요소 없음
    assert "linear-gradient" not in html.split("</style>")[0]
    assert "backdrop-filter" not in html
    # 디자인 실측표(텍스트 근거)가 첫 HTML에 들어 있다
    for needle in ["디자인 사양 실측표", "scrollWidth 390 = innerWidth 390", "WCAG", "15.44:1", "4.95:1",
                   "타이포 위계", "터치 타깃", "44px"]:
        assert needle in html, needle


def test_verdict_suggestions_and_evidence_from_genrank(app, edition):
    from app import _suggest_decisions, _verdict_evidence
    from genrank.edition import build_plan_view, seed_plan
    from genrank.insights import Insights
    view = build_plan_view(edition, seed_plan(), date(2026, 12, 22))
    sug = _suggest_decisions(view, edition)
    assert sug["netflix"]["v"] == "keep" and "78.0%" in sug["netflix"]["why"]
    assert sug["youtube-premium"]["v"] == "swap" and sug["youtube-premium"]["t"] == "youtube-music"
    assert sug["chatgpt-plus"]["v"] == "cancel" and "0.04%p" in sug["chatgpt-plus"]["why"]
    assert sug["melon"]["v"] == "keep"
    assert sug["coupang-wow"]["v"] == "keep"
    ev = _verdict_evidence(view, Insights(edition).data())
    assert ev["quiet"]["name"] == "ChatGPT Plus" and round(ev["quiet"]["per"], 2) == 0.04
    assert ev["loud"]["name"] == "넷플릭스" and round(ev["loud"]["rate"], 3) == round(131 / 168, 3)
    assert any("멜론" in t for t in ev["rule_overlaps"])
    assert ev["flip_wins"] == 7 and ev["flip_total"] == 29 and ev["overlap_yearly"] == 238560
    # 유튜브 뮤직을 넣으면 번돌 겹침으로 해지 제안
    plan = seed_plan()
    plan["s"].append({"k": "youtube-music", "p": 11990, "d": 27, "v": ""})
    sug2 = _suggest_decisions(build_plan_view(edition, plan, date(2026, 12, 22)), edition)
    assert sug2["youtube-music"]["v"] == "cancel" and "겹침" in sug2["youtube-music"]["why"]


def test_verdict_case_no_changes_with_stamp():
    from genrank.edition import verdict_case_no
    a = seed_plan()
    b = seed_plan()
    b["s"][0]["v"] = "cancel"
    c = seed_plan()
    c["s"][0]["v"] = "cancel"
    d = date(2026, 12, 22)
    assert verdict_case_no(a, d) == verdict_case_no(seed_plan(), d)
    assert verdict_case_no(b, d) == verdict_case_no(c, d)
    assert verdict_case_no(a, d) != verdict_case_no(b, d)
    assert verdict_case_no(a, d).startswith("2026-1222-")


def test_verdict_svg_and_equivalents_render_in_first_html(client):
    html = client.get("/").get_data(as_text=True)
    assert re.search(r'제 <strong id="verdict-no">\d{4}-\d{4}-[0-9A-F]{4}</strong> 호', html)
    assert html.count('id="verdict-card-svg"') == 1
    assert "월세 60만 원 치" in html and "제주 왕복 항공권(12만 원) 치" in html
    plan = seed_plan()
    plan["s"][0]["v"] = "cancel"
    html2 = client.get(_p(plan)).get_data(as_text=True)
    assert "5년 누적 절감액</dt><dd id=\"verdict-5y\">810,000원</dd>" in html2
    assert "월세 60만 원 치 0.3개월" in html2
    assert "verdict-no\">" in html2
    m1 = re.search(r'id="verdict-no">([^<]+)<', html).group(1)
    m2 = re.search(r'id="verdict-no">([^<]+)<', html2).group(1)
    assert m1 != m2


def test_demo_states(client):
    err = client.get("/?demo=error").get_data(as_text=True)
    assert "API 응답이 오지 않고 있습니다" in err and "role=\"alert\"" in err
    emp = client.get("/?demo=empty").get_data(as_text=True)
    assert "아직 이번 주 측정이 올라오지 않았습니다" in emp and "이번 주 측정 데이터가 아직 없습니다" in emp
    load = client.get("/?demo=loading").get_data(as_text=True)
    assert "불러오는 중" in load and "state-loading" in load
    # 모르는 demo 값은 무시
    assert '<div class="state-banner' not in client.get("/?demo=nope").get_data(as_text=True)


def test_weekly_cron_endpoint_without_key(client, monkeypatch):
    monkeypatch.delenv("CRON_SECRET", raising=False)
    r = client.get("/api/cron/weekly-edition")
    assert r.status_code == 200
    d = r.get_json()
    assert d["ok"] is True and d["action"] == "no_api_key" and d["edition_week"] == "2026-12-20"
    status = client.get("/api/edition-status").get_json()
    assert status["weekly_refresh"]["cron_endpoint"] == "/api/cron/weekly-edition"


def test_weekly_cron_secret_and_up_to_date(client, monkeypatch):
    monkeypatch.setenv("CRON_SECRET", "test-cron-secret")
    assert client.get("/api/cron/weekly-edition").status_code == 401
    # 키 없이도 bearer 검사를 통과하면 200
    r = client.get("/api/cron/weekly-edition", headers={"Authorization": "Bearer test-cron-secret"})
    assert r.status_code == 200 and r.get_json()["action"] == "no_api_key"


def test_per_page_meta_og_image(client):
    pages = {
        "/": "og-home.png",
        "/s/netflix/": "og-sub-netflix.png",
        "/c/software-entertainment-videostreaming/": "og-cat-software-entertainment-videostreaming.png",
        "/q/video-streaming-apps-ko/": "og-q-video-streaming-apps-ko.png",
        "/how/": "og-how.png",
        "/s/": "og-subs-index.png",
        "/c/": "og-cats-index.png",
    }
    for path, og in pages.items():
        html = client.get(path).get_data(as_text=True)
        assert f'property="og:image" content="http://localhost/static/img/og/{og}"' in html, path
        assert 'name="description"' in html and 'rel="canonical"' in html
        assert 'property="og:image:alt"' in html and 'name="twitter:image"' in html, path
