"""v7.3 「다녀오기 시계」 — 실측 12건 기록 줄·링크, 다녀옴 블록, AI에게 돌려줄 문장,
홈 사실 줄 숫자(trips.py 합계·homework.py 계산), 구독 수 20 통일을 검사한다."""
from __future__ import annotations

import html as html_lib
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from genrank import homework as HW  # noqa: E402
from genrank import trips as TRIPS  # noqa: E402
from genrank.config import Settings  # noqa: E402


@pytest.fixture(scope="module")
def app():
    settings = Settings(api_key="", api_base="https://www.genrank.com/api/v2",
                        cache_dir=Path("/tmp/nae-gudok-test-cache-v73"))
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


@pytest.fixture(scope="module")
def trips():
    return TRIPS.load()


def _trip_links(html: str) -> dict[str, set[str]]:
    """data-trip-link 가 붙은 「직접 다녀와 보기 →」 링크를 card_id → href 집합으로."""
    out: dict[str, set[str]] = {}
    for m in re.finditer(r"<a\b[^>]*data-trip-link[^>]*>직접 다녀와 보기 →</a>", html):
        tag = m.group(0)
        cid = re.search(r'data-card-id="([^"]+)"', tag)
        href = re.search(r'href="([^"]+)"', tag)
        if cid and href:
            out.setdefault(cid.group(1), set()).add(href.group(1))
    return out


def test_trips_json_has_all_12_measured_cards_with_fields(hw, trips):
    diff_ids = [c["id"] for c in hw["diff_cards"]]
    assert len(diff_ids) == 12 and len(trips) == 12
    assert [t["card_id"] for t in trips] == diff_ids
    cards = {c["id"]: c for c in hw["diff_cards"]}
    for t in trips:
        assert t["official_url"] == cards[t["card_id"]]["source"]["url"]
        assert t["measured_on"] == "2026-12-24"
        assert isinstance(t["seconds"], int) and t["seconds"] >= 1
        assert isinstance(t["taps"], int) and t["taps"] >= 0
        assert isinstance(t["login_required"], bool)
        assert isinstance(t["found"], bool)
        assert t["note"].strip()
    tot = TRIPS.totals(trips)
    assert tot["count"] == 12
    assert tot["total_seconds"] == sum(t["seconds"] for t in trips) == 79
    assert tot["total_taps"] == sum(t["taps"] for t in trips) == 4
    assert tot["login_wall_count"] == sum(1 for t in trips if t["login_required"]) == 0
    assert tot["found_count"] == sum(1 for t in trips if t["found"]) == 4
    # 기록 줄 모양: "다녀오는 데 □분 □초 · □번 누름 · (로그인 없이 보임|로그인 필요|값은 못 찾음)"
    for t in trips:
        line = TRIPS.trip_line(t)
        assert re.match(r"^다녀오는 데 \d+분 \d+초 · \d+번 누름 · (로그인 없이 보임|로그인 필요|값은 못 찾음)$", line), line
        assert TRIPS.sample_line(t) == f"견본: {t['seconds'] // 60}분 {t['seconds'] % 60}초 만에 다녀옴"


def test_every_measured_card_has_trip_line_and_link_on_home_and_cards(client, hw, trips):
    by_id = TRIPS.by_card(trips)
    home = client.get("/").get_data(as_text=True)
    home_links = _trip_links(home)
    cards_html = client.get("/cards/?kind=diff").get_data(as_text=True)
    cards_links = _trip_links(cards_html)
    for c in hw["diff_cards"]:
        tr = by_id[c["id"]]
        line = TRIPS.trip_line(tr)
        assert line in home, (c["id"], line)
        assert line in cards_html, (c["id"], line)
        assert c["source"]["url"] in home_links.get(c["id"], set()), c["id"]
        assert c["source"]["url"] in cards_links.get(c["id"], set()), c["id"]
        # 카드 상세에도 기록 줄과 「직접 다녀와 보기 →」 링크
        detail = client.get(c["card_url"]).get_data(as_text=True)
        assert line in detail, c["id"]
        assert c["source"]["url"] in _trip_links(detail).get(c["id"], set()), c["id"]
        # AI에게 돌려줄 문장 — 실제 서비스명·확인일·공식값
        sent = TRIPS.ai_sentence(c)
        assert c["checked"] in sent and c["actual_text"] in sent and "이 값으로 다시 추천해 줘." in sent
        assert sent in detail, (c["id"], sent)
    # 문구 교체: 공식 링크 문구는 "직접 다녀와 보기 →"
    assert "직접 다녀와 보기 →" in home
    assert "공식 페이지에서 확인 →" not in home


def test_first_html_has_return_block_ai_sentence_and_noscript(client, hw, trips):
    home = client.get("/").get_data(as_text=True)
    hero = hw["hero"]
    hero_trip = TRIPS.by_card(trips)[hero["id"]]
    for needle in [
        "다녀오셨어요?", "견본: ", "같은 값이었어요", "다른 값이었어요", "못 찾았어요",
        "AI에게 돌려줄 문장", "문장 복사",
        "누르면 시간을 잽니다. 돌아오면 여기에 찍힙니다.",
        "내가 다녀온 숙제 0건 · 0분 (이 휴대폰에만 저장)",
        "스크립트가 꺼져 있으면 시간은 재지 못합니다. 대신 확인한 값과 공식 링크는 그대로 보입니다.",
        "/static/js/trip.js",
    ]:
        assert needle in home, needle
    # 견본 줄과 돌려줄 문장은 첫 카드의 실측값·공식값 그대로
    assert TRIPS.sample_line(hero_trip) in home
    assert TRIPS.ai_sentence(hero) in home
    # 돌아옴 블록은 카드 id와 실측 초를 data 속성으로 들고 있다 (trip.js가 돌아왔을 때 갱신)
    assert f'id="trip-return" data-card-id="{hero["id"]}" data-measured-seconds="{hero_trip["seconds"]}"' in home
    # 돌려줄 문장은 줄바꿈되는 읽기 전용 상자 — AI 답변 붙여넣는 <textarea>는 여전히 없다
    assert "<textarea" not in home
    assert 'id="ai-sentence"' in home and 'aria-labelledby="ai-return-label"' in home
    assert "AI에게 돌려줄 문장" in home


def test_trip_js_reads_sessionstorage_and_listens_to_visibilitychange():
    js = (ROOT / "static" / "js" / "trip.js").read_text(encoding="utf-8")
    for needle in ["sessionStorage", "localStorage", "visibilitychange", "pageshow",
                   "Date.now()", "navigator.clipboard.writeText", "내가 다녀온 숙제 ",
                   "만에 다녀오셨습니다. 우리는 ", "같은 값이었어요"]:
        assert needle in js, needle


def test_home_fact_lines_match_trips_totals_and_homework_count(client, hw, trips, edition):
    home = html_lib.unescape(client.get("/").get_data(as_text=True))
    tot = TRIPS.totals(trips)
    line2 = (f"값이 달랐던 {tot['count']}건을 다녀오는 데 {TRIPS.duration_label(tot['total_seconds'])}, "
             f"{tot['total_taps']}번을 눌렀습니다. AI는 이 일을 '확인하세요' 한마디로 넘겼습니다.")
    assert line2 in home
    assert f"{tot['count']}건" == "12건" and TRIPS.duration_label(tot["total_seconds"]) == "1분 19초"
    # homework.py — 확인을 넘긴 53편 중 주소·메뉴 경로까지 적은 답: 원문에서 다시 계산해 일치
    req_keys = []
    for c in hw["request_cards"]:
        k = (c["slug"], c["model_id"])
        if k not in req_keys:
            req_keys.append(k)
    dest = sum(1 for k in req_keys if HW._has_destination(HW._response_text(edition, *k) or ""))
    assert hw["request"]["responses"] == 53
    assert hw["facts"]["request_with_destination"] == dest
    line3 = (f"확인을 넘긴 {hw['request']['responses']}편 중 어디서 확인하는지 주소나 메뉴 경로까지 적은 답은 "
             f"{dest}편입니다.")
    assert line3 in home
    # 41건 사유 분류(값 없음·로그인·판매 종료)는 데이터에 없으므로 그 문장은 넣지 않았다
    assert "41건은 가 봐도 확인할 수 없었습니다" not in home


def test_new_fact_lines_have_genrank_question_link_and_week(client, hw):
    home = client.get("/").get_data(as_text=True)
    for kind in ("trips", "destination"):
        m = re.search(r'<li class="v7-fact-new" data-fact="' + kind + r'">(.*?)</li>', home, re.S)
        assert m, kind
        inner = m.group(1)
        assert 'href="https://www.genrank.com/ko-kr/q/' in inner, kind
        assert "이 답이 나온 질문" in inner, kind
        assert f"GenRank.com {hw['week_start']}" in inner, kind
    # 기존 사실 세 줄도 그대로 남아 있다
    for line in hw["facts"]["lines"]:
        assert line in home


def test_subscription_count_is_20_everywhere(client, hw):
    home = client.get("/").get_data(as_text=True)
    chips = re.findall(r'<input type="checkbox" name="need" value="', home)
    assert len(chips) == 20
    assert "쓰는 구독을 고르세요 (20개)" in home
    assert "쓰는 구독을 고르세요 (15개)" not in home
    assert re.search(r'<a href="/s/"[^>]*>구독 20</a>', home)
    s_page = client.get("/s/").get_data(as_text=True)
    assert "구독 서비스 20종" in s_page and "구독 20종을 AI 6곳은 어떻게 부르나" in s_page
    assert "구독 16종" not in s_page and "구독 16<" not in s_page
    assert len(re.findall(r'<th scope="row">', s_page)) == 20
    for path in ["/cards/", "/weekly/", "/how/", "/q/video-streaming-apps-ko/", "/c/", "/c/software-entertainment-videostreaming/"]:
        html = client.get(path).get_data(as_text=True)
        assert "구독 16" not in html and "구독 15" not in html, path
    assert "구독 20종 목록 보기" in client.get("/no-such-page/").get_data(as_text=True)
    assert "구독 20" in client.get("/s/netflix/").get_data(as_text=True)
    assert "내 구독 20종이 불린 횟수" in client.get("/q/video-streaming-apps-ko/").get_data(as_text=True)
