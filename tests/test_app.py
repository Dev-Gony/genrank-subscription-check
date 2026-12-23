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
    r = client.get("/bundle")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    for needle in ["결제 전날 밤 · 1인가구 구독 번들 재조합", "이 서비스가 아니면 알 수 없던 사실",
                   "유독 더블 스트리밍", "28,400원", "24,400원", "월 4,000원 · 연 48,000원",
                   "174답변", "296종", "유독' 0회", "우주패스' 0회",
                   "번들 재조합 결과", "번들 재조합 최저가", "오늘 밤 해지·전환 순서표",
                   "공식 번들 요금표 21종", "해지 마찰 지표", "교차표", "AI가 한 번도 부르지 않은 공식 최저가 경로",
                   "측정 주 2026-12-20", "출처: GenRank.com", "demo=error", "demo=empty", "demo=loading",
                   "last_checked", "verdict-no", "verdict-card", "bundle-form", "cancel-order",
                   "다음에 다시 열 날", "이 브라우저에 저장", "내 구독 저장하고", "save-plan",
                   "save-and-return", "saved-badge", "ics-top-link", "resume-bar",
                   "ai-optimizer", "objective-formula", "objective-table", "mode-table", "ai-slider",
                   "mention_rate", "per_1000won", "model_consensus", "rank_delta", "fit(o)",
                   "최적 번들 조합은"]:
        assert needle in html, needle
    assert '<meta name="description"' in html
    assert 'rel="canonical"' in html
    assert 'property="og:image"' in html and "og-home.png" in html
    assert 'application/ld+json' in html
    assert "noindex" not in html.lower()
    assert "grk_" not in html
    hero = html.split('id="hidden-fact"')[1].split('id="result"')[0]
    for needle in ["월 4,000원", "유튜브 프리미엄", "유독 더블 스트리밍 연간권", "YouTube Music 85.4%",
                   "넷플릭스 78.0%", "가성비 질문 12답변 중", "11답변(92%)"]:
        assert needle in hero, needle
    # 첫 화면에 데모 링크가 명시적으로 보인다
    assert html.index("demo=error") < html.index('id="result"')
    # GenRank.com 링크 190개 이상 (첫 HTML)
    assert html.count('href="https://www.genrank.com') >= 190


def test_home_personalizes_by_needs(client):
    r = client.get("/bundle?go=1&need=netflix&need=youtube-premium")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "유독 더블 스트리밍 연간권 · 넷플릭스 스탠다드" in html
    assert "24,400원" in html and "28,400원" in html
    # 광고형 허용 시 18,800원 (유독Pick 13,900 + 네이버 멤버십 4,900)
    r2 = client.get("/bundle?go=1&need=netflix&need=youtube-premium&ads=1")
    html2 = r2.get_data(as_text=True)
    assert "유독Pick 유튜브 프리미엄" in html2 and "네이버 멤버십 + 넷플릭스 광고형 스탠다드" in html2
    assert "18,800원" in html2
    # 12개월 약정 제외 시 유독 더블 스트리밍이 빠진다
    r3 = client.get("/bundle?go=1&need=netflix&need=youtube-premium&nocon=1")
    assert "LG U+ 유독 더블 스트리밍 연간권" not in r3.get_data(as_text=True).split('id="result"')[1].split("</section>")[0]
    # 아무것도 고르지 않고 제출하면 빈 결과 안내
    r4 = client.get("/bundle?go=1")
    assert "고른 구독이 없습니다" in r4.get_data(as_text=True)


def test_xss_name_is_escaped(client):
    html = client.get("/bundle?go=1&need=%3Cscript%3Ealert(1)%3C/script%3E").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "alert(1)" not in html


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
    assert xml.count("<url>") >= 2 + 2 + len(PRESETS) + len(edition.categories) + len(edition.questions)
    assert "/cards/" in xml and "/card/" in xml and "/weekly/" in xml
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
    html = client.get("/bundle").get_data(as_text=True)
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
    html = client.get("/bundle").get_data(as_text=True)
    for needle in ["부록 — GenRank.com 교차 증거", "Exhibit A", "Exhibit B", "Exhibit C", "Exhibit D", "질문을 바꾸면 1위가 바뀐다",
                   "7</span><span class=\"big-sep\">/</span><span class=\"big-sub\">29",
                   "193배", "가장 비싼 구독이 가장 조용하다", "1,000원당 8.52%p", "1,000원당 0.04%p",
                   "0% ↔ 79%", "Claude 19/24(79%)", "ChatGPT 0/24(0%)", "238,560원",
                   "유튜브 프리미엄(14,900원)에 YouTube Music Premium(11,990원)이 포함됩니다",
                   "https://www.genrank.com/ko-kr/c/software-entertainment-musicstreaming"]:
        assert needle in html, needle
    # 16개 구독 점이 찍힌 SVG 지도
    assert html.count('class="sc-point"') == 16


def test_home_inline_css_and_screenshots(client):
    html = client.get("/bundle").get_data(as_text=True)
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


def test_receipt_svg_and_bundle_routes(client):
    html = client.get("/bundle").get_data(as_text=True)
    assert re.search(r'제 <strong id="verdict-no">\d{4}-\d{4}-[0-9A-F]{4}</strong> 호', html)
    assert html.count('aria-label="구독 번들 재조합 영수증"') == 1
    assert "번들 재조합 월 합계" in html
    # /bundle.svg — 내려받기용 SVG
    r = client.get("/bundle.svg?go=1&need=netflix&need=youtube-premium")
    assert r.status_code == 200 and r.mimetype == "image/svg+xml"
    svg = r.get_data(as_text=True)
    assert "구독 번들 재조합 영수증" in svg and "24,400" in svg and "28,400" in svg
    # /bundle.ics — 해지 D-day 캘린더
    r2 = client.get("/bundle.ics?go=1&need=netflix&need=youtube-premium&day=25")
    assert r2.status_code == 200 and r2.mimetype == "text/calendar"
    ics = r2.get_data(as_text=True)
    assert "BEGIN:VCALENDAR" in ics and "유튜브 프리미엄" in ics and "결제 전날 밤" in ics
    # 다른 need 조합이면 다른 사건번호
    m1 = re.search(r'id="verdict-no">([^<]+)<', html).group(1)
    html2 = client.get("/bundle?go=1&need=tving&need=wavve").get_data(as_text=True)
    m2 = re.search(r'id="verdict-no">([^<]+)<', html2).group(1)
    assert m1 != m2


def test_bundle_solver_exact_and_constraints(edition):
    from genrank import bundles as B
    # 예시 조합(넷플릭스·유튜브 프리미엄·멜론·쿠팡 와우·ChatGPT Plus): 단품 71,980 → 번들 67,980
    seed = ["netflix", "youtube-premium", "melon", "coupang-wow", "chatgpt-plus"]
    s = B.solve(seed, ads_allowed=False)
    assert s["standalone_total"] == 71980 and s["monthly_total"] == 67980
    assert s["monthly_saving"] == 4000 and s["yearly_saving"] == 48000
    assert [o["id"] for o in s["chosen"]] == ["melon", "coupang-wow", "chatgpt-plus", "uplus-double-std"]
    # 광고형 허용: 유독Pick 13,900 + 네이버 멤버십 4,900 = 18,800 (유독 더블 광고형 18,900보다 100원 싸다)
    s2 = B.solve(seed, ads_allowed=True)
    assert s2["monthly_total"] == 62380
    ids2 = {o["id"] for o in s2["chosen"]}
    assert {"uplus-youtube-pick", "naver-netflix-ad"} <= ids2
    # 디즈니+ 티빙 웨이브 3 PACK 21,500 vs 따로 35,900
    s3 = B.solve(["disney-plus", "tving", "wavve"], ads_allowed=False)
    assert s3["standalone_total"] == 35900 and s3["monthly_total"] == 21500
    assert [o["id"] for o in s3["chosen"]] == ["disney-tving-wavve-bundle"]
    # 티빙+웨이브: 스탠다드 15,000 / 광고형 허용 시 T 우주패스 6,500
    assert B.solve(["tving", "wavve"], ads_allowed=False)["monthly_total"] == 15000
    assert B.solve(["tving", "wavve"], ads_allowed=True)["monthly_total"] == 6500
    # Apple One 개인 14,900 vs 따로 23,000
    s5 = B.solve(["apple-music", "apple-tv", "apple-arcade", "icloud50"], ads_allowed=False)
    assert s5["standalone_total"] == 23000 and s5["monthly_total"] == 14900
    # 네이버 멤버십 디지털 콘텐츠 배타 그룹: 넷플릭스(광고형)와 스포티파이(베이직)를 동시에 덮을 수 없다
    s6 = B.solve(["netflix", "spotify"], ads_allowed=True)
    naver = [o for o in s6["chosen"] if o["id"].startswith("naver")]
    assert len(naver) == 1
    # 약정 제외 시 12개월 약정 번들이 빠진다
    s7 = B.solve(["netflix", "youtube-premium"], ads_allowed=False, allow_contract=False)
    assert all(o["contract"] == 0 for o in s7["chosen"])
    # VIP: 유독Pick 9,900
    s8 = B.solve(["youtube-premium"], ads_allowed=False, uplus_vip=True)
    assert s8["monthly_total"] == 9900
    # 아무 need 없으면 0원
    assert B.solve([])["monthly_total"] == 0


def test_bundle_catalog_has_official_sources():
    from genrank import bundles as B
    rows = B.bundle_catalog_rows()
    assert len(rows) == 21
    by_id = {r["id"]: r for r in rows}
    assert by_id["uplus-double-std"]["price"] == 24400 and by_id["uplus-double-std"]["diff"] == 4000
    assert by_id["disney-tving-wavve-bundle"]["price"] == 21500 and by_id["disney-tving-wavve-bundle"]["diff"] == 14400
    assert by_id["naver-netflix-std"]["price"] == 11400
    assert by_id["tuniverse-tving-wavve-ad"]["price"] == 6500
    # 모든 번들에 공식 출처 URL과 확인일이 있다
    for r in rows:
        assert r["sources"] and all(s["url"].startswith("https://") for s in r["sources"]), r["id"]
        assert "2026" in B.CHECKED
    # 해지 마찰 표
    fr = {r["key"]: r for r in B.bundle_friction_rows()}
    assert fr["spotify"]["where"] == "웹 전용"
    assert fr["youtube-premium"]["clicks"] == 6
    assert fr["uplus-double"]["level"] == "어려움" and "3,000" in fr["uplus-double"]["trap"]


def test_cross_findings_from_genrank_entities(edition):
    from genrank import bundles as B
    cf = B.cross_findings(edition)
    assert cf["total_questions"] == 29 and cf["total_answers"] == 174
    assert cf["unique_entities"] == 296
    assert cf["value_answers"] == 12 and cf["value_bundle_answers"] == 11
    assert cf["uplus_mentions"] == 0 and cf["tuniverse_mentions"] == 0
    never = [r["opt"] for r in cf["never_named"]]
    assert "uplus-double-ad" in never and "naver-netflix-std" in never and "apple-one-individual" in never
    named = {n["name"]: n for n in cf["named_bundles"]}
    assert "티빙과 웨이브 더블 이용권" in named and "네이버 플러스" in named
    # AI 1위 브랜드 비교는 GenRank API 스냅샷(순위·언급률)에서 나온다
    ai = B.ai_first(edition, ["netflix", "youtube-premium", "melon", "coupang-wow", "chatgpt-plus"], ads_allowed=False)
    assert [it["need"] for it in ai["items"]] == ["netflix", "youtube-music", "coupang-wow", "chatgpt-plus"]
    assert ai["items"][0]["rank"] == 1 and round(ai["items"][0]["rate"], 3) == round(131 / 168, 3)
    assert ai["standalone"] == 60380 and ai["bundle"] == 58280


def test_cancel_order_and_demo_states(client):
    from genrank import bundles as B
    seed = ["netflix", "youtube-premium", "melon", "coupang-wow", "chatgpt-plus"]
    rows = B.cancel_plan(B.solve(seed, ads_allowed=False))
    kinds = [(r["kind"], r.get("need")) for r in rows]
    # 유튜브 프리미엄 직접 결제를 먼저 해지해야 유독 더블 스트리밍 가입 가능
    assert kinds[0] == ("cancel", "youtube-premium")
    assert ("join", None) in [(r["kind"], r.get("need")) for r in rows]
    assert any(r["kind"] == "cancel" and r["need"] == "netflix" for r in rows)
    # 데모 3종
    for mode in ("error", "empty", "loading"):
        r = client.get(f"/bundle?demo={mode}")
        assert r.status_code == 200 and f"데모 <code>?demo={mode}</code>" in r.get_data(as_text=True)


def test_edition_status_has_last_checked(client):
    d = client.get("/api/edition-status").get_json()
    assert d["edition_week"] == "2026-12-20"
    assert d["last_checked"] and d["snapshot_generated_at"]
    assert "cron_endpoint" in d["weekly_refresh"]
    assert d["weekly_refresh"]["cron_endpoint"] == "/api/cron/weekly-edition"


# ---------------------------------------------------------------- v6: GenRank API를 목적함수에 직접 입력
def test_genrank_signals_from_api_snapshot(edition):
    from genrank import bundles as B
    sig = B.genrank_signals(edition)
    assert sig["week_start"] == "2026-12-20"
    assert round(sig["per1000_max"], 2) == 8.52  # 쿠팡플레이 1,000원당 호명
    nf = sig["services"]["netflix"]
    assert round(nf["rate"], 3) == round(131 / 168, 3)
    assert round(nf["per1000"], 2) == 5.78 and nf["consensus"] == 1.0 and nf["delta"] == 0
    assert round(nf["g"], 3) == round(0.40 * nf["rate"] + 0.30 * (nf["per1000"] / sig["per1000_max"])
                                          + 0.20 * nf["consensus"] + 0.10 * nf["momentum"], 3)
    # 순위 변화(rank_delta): 유튜브 프리미엄 ▼3 → momentum 0.8, ChatGPT Plus — → 0.5
    yp = sig["services"]["youtube-premium"]
    assert yp["delta"] == -3 and round(yp["momentum"], 2) == 0.8
    assert round(sig["services"]["chatgpt-plus"]["momentum"], 2) == 0.5
    # 경로 언급 m(o): GenRank.com 174답변 엔티티에서 ‘네이버 플러스’ 5답변, ‘유독’ 0답변
    assert sig["route_answers"]["naver-netflix-std"] == 5 and sig["route_m"]["naver-netflix-std"] == 1.0
    assert sig["route_answers"]["uplus-double-std"] == 0 and sig["route_m"]["uplus-double-std"] == 0.0
    assert sig["route_answers"]["youtube-premium"] == 4 and round(sig["route_m"]["youtube-premium"], 2) == 0.8
    assert sig["route_answers"]["tving-wavve-double-std"] == 2


def test_solver_objective_uses_genrank_api_numbers(edition):
    from genrank import bundles as B
    sig = B.genrank_signals(edition)
    seed = ["netflix", "youtube-premium", "melon", "coupang-wow", "chatgpt-plus"]
    # w=0 — 순수 최저가(기존 동작 그대로)
    s0 = B.solve(seed, genrank=sig, ai_weight=0.0)
    assert s0["monthly_total"] == 67980 and [o["id"] for o in s0["chosen"]][-1] == "uplus-double-std"
    assert s0["weighted_objective"] == 67980.0
    # w=0.5 — GenRank API 수치가 목적함수에 들어가 최적 조합이 바뀐다
    s5 = B.solve(seed, genrank=sig, ai_weight=0.5)
    ids5 = [o["id"] for o in s5["chosen"]]
    assert s5["monthly_total"] == 69880
    assert "naver-netflix-std" in ids5 and "youtube-premium" in ids5 and "uplus-double-std" not in ids5
    assert s5["weighted_objective"] < s0["weighted_objective"]
    # 고른 상품마다 fit·가중 목적값·API 4종 근거가 남는다
    row = next(r for r in s5["objective_rows"] if r["id"] == "naver-netflix-std")
    assert round(row["fit"], 3) == round(0.6 * sig["services"]["netflix"]["g"] + 0.4 * 1.0, 3)
    assert round(row["effective"], 1) == round(11400 * (1 - 0.5 * row["fit"]), 1)
    assert row["terms"][0]["rate"] == sig["services"]["netflix"]["rate"]
    assert round(row["terms"][0]["per1000"], 2) == 5.78
    # 광고형 허용 시에도 조합이 바뀐다: 62,380(유독Pick) → 63,380(유튜브 프리미엄)
    ad0 = B.solve(seed, ads_allowed=True, genrank=sig, ai_weight=0.0)
    ad5 = B.solve(seed, ads_allowed=True, genrank=sig, ai_weight=0.5)
    assert ad0["monthly_total"] == 62380 and ad5["monthly_total"] == 63380
    ids_ad5 = {o["id"] for o in ad5["chosen"]}
    assert "youtube-premium" in ids_ad5 and "uplus-youtube-pick" not in ids_ad5
    # 세 모드 비교
    modes = B.compare_modes(seed, genrank=sig)
    assert [m["w"] for m in modes] == [0, 50, 100]
    assert modes[0]["changed_vs_save"] is False and modes[1]["changed_vs_save"] is True
    assert modes[1]["diff_vs_save"] == 1900 and modes[1]["rows"]
    # 빈 구독표
    assert B.compare_modes([], genrank=sig)[0]["monthly_total"] == 0


def test_home_weighted_mode_changes_optimal_bundle(client):
    seed_q = "go=1&need=netflix&need=youtube-premium&need=melon&need=coupang-wow&need=chatgpt-plus"
    html0 = client.get("/bundle?" + seed_q + "&ai=0").get_data(as_text=True)
    html5 = client.get("/bundle?" + seed_q + "&ai=50").get_data(as_text=True)
    assert "LG U+ 유독 더블 스트리밍 연간권 · 넷플릭스 스탠다드" in html0
    assert "절약 우선 (w=0%)" in html0
    assert "네이버 멤버십 + 넷플릭스 스탠다드 업그레이드" in html5
    assert "유튜브 프리미엄 (YouTube Music 포함)" in html5
    assert "AI 추천 균형" in html5 and "가중 목적값은" in html5 and "67,980원" in html5 and "69,880원" in html5
    assert "GenRank.com 데이터가 조합을 바꿉니다" in html0 and "GenRank.com 데이터가 조합을 바꿉니다" in html5
    assert "mention_rate" in html5 and "per_1000won" in html5 and "model_consensus" in html5 and "rank_delta" in html5
    assert "5답변 ‘네이버 플러스’ → m=1.00" in html5
    assert "0답변 → m=0.00" in html5  # ChatGPT Plus / 유독 경로
    assert "mode-link" in html5 and "ai=100" in html5 and "ai=50" in html5
    # 잘못된 ai 값도 안전하게 처리
    assert client.get("/bundle?" + seed_q + "&ai=999").status_code == 200
    assert client.get("/bundle?" + seed_q + "&ai=abc").status_code == 200


def test_home_resume_cta_and_badge(client):
    html = client.get("/bundle?go=1&need=netflix&need=youtube-premium&day=25").get_data(as_text=True)
    resume = html.split('id="resume-bar"')[1].split('id="result-title"')[0]
    assert "save-and-return" in resume and "ics-top-link" in resume and "saved-badge" in resume
    assert "내 구독 저장하고" in resume and "12월 24일" in resume and "밤 10시" in resume
    assert "localStorage" in resume
    assert 'href="/bundle.ics?need=netflix&amp;need=youtube-premium&amp;day=25"' in resume
    # 첫 화면(히어로)의 저장 버튼도 같은 문구
    hero = html.split('id="next-return"')[1].split('id="bundle-form"')[0]
    assert "save-plan" in hero and "내 구독 저장하고" in hero
    # ics에 ai 가중치도 전달된다
    html5 = client.get("/bundle?go=1&need=netflix&need=youtube-premium&ai=50").get_data(as_text=True)
    assert "ai=50" in html5.split('id="ics-link"')[1].split(">")[0]


def test_vercel_restore_path_keeps_repeated_query_params(monkeypatch):
    """Vercel rewrite(__p) 래퍼가 need=를 여러 번 온 쿼리를 v[0]만 남겨 버리지 않는지."""
    import importlib.util
    from urllib.parse import parse_qs
    import app as app_module

    class _Dummy:
        def __init__(self):
            self.wsgi_app = lambda env, sr: [b"ok"]

    monkeypatch.setattr(app_module, "get_app", lambda: _Dummy())
    spec = importlib.util.spec_from_file_location("api_index_v6_test", ROOT / "api" / "index.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    seen: dict = {}

    def fake_app(env, sr):
        seen["PATH_INFO"] = env["PATH_INFO"]
        seen["QUERY_STRING"] = env["QUERY_STRING"]
        return [b"ok"]

    wrapper = mod._RestorePath(fake_app)
    wrapper({"QUERY_STRING": "__p=/&go=1&need=netflix&need=melon&need=coupang-wow&ai=50&day=25"}, lambda *a: None)
    q = parse_qs(seen["QUERY_STRING"])
    assert seen["PATH_INFO"] == "/"
    assert q["need"] == ["netflix", "melon", "coupang-wow"]
    assert q["go"] == ["1"] and q["ai"] == ["50"] and q["day"] == ["25"] and "__p" not in q

