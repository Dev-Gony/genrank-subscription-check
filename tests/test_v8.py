"""v8 「보이는 만큼만」 — 4K 실측 집계·문장 추출·이항 확률·문제 생성·QR·첫 화면·상태 안내 테스트."""
from __future__ import annotations

import copy
import json
import math
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app, load_fourk  # noqa: E402
from genrank import fourk as F  # noqa: E402
from genrank import qr  # noqa: E402
from genrank.config import Settings  # noqa: E402


@pytest.fixture(scope="module")
def app():
    settings = Settings(api_key="", api_base="https://www.genrank.com/api/v2",
                        cache_dir=Path("/tmp/nae-gudok-test-cache-v8"))
    return create_app(settings=settings)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture(scope="module")
def fk():
    return load_fourk()


# ---------------------------------------------------------------- 4K 실측 집계
def test_fourk_totals_from_api_text(fk):
    assert fk["range"] == {"from": "2026-10-25", "to": "2026-12-20", "weeks": 9}
    assert fk["totals"] == {"responses": 462, "hits": 60, "mapped": 55, "feature": 52, "device": 10}
    assert len(fk["week_stats"]) == 9
    wk = {w["week"]: w for w in fk["week_stats"]}
    assert wk["2026-12-20"]["responses"] == 42 and wk["2026-12-20"]["hits"] == 3
    assert wk["2026-10-25"]["responses"] == 56  # 방법론 4.x 8모델 시기
    # 주간 합 = 총합
    for k in ("responses", "hits", "mapped", "feature", "device"):
        assert sum(w[k] for w in fk["week_stats"]) == fk["totals"][k], k


def test_fourk_services_order_diff_and_links(fk):
    svcs = fk["services"]
    assert [s["name"] for s in svcs] == ["넷플릭스", "디즈니+", "쿠팡플레이", "웨이브", "애플 TV+", "티빙", "유튜브"]
    models = [s["models"] for s in svcs]
    assert models == sorted(models, reverse=True)
    assert svcs[0]["models"] == 5 and svcs[0]["of_models"] == 6
    diff = {s["name"]: s["diff"] for s in svcs}
    assert diff["넷플릭스"] == 3500      # 17,000 프리미엄 − 13,500 스탠다드
    assert diff["디즈니+"] == 5000       # 16,500 − 11,500
    assert diff["웨이브"] == 3000        # 13,900 − 10,900
    assert diff["티빙"] == 3500          # 17,000 − 13,500
    assert diff["애플 TV+"] == 0 and diff["쿠팡플레이"] == 0 and diff["유튜브"] == 0
    for s in svcs:
        assert s["genrank_url"].startswith("https://www.genrank.com/ko-kr/q/")
        assert s["slug"] in F.VIDEO_SLUGS
        assert s["responses"] > 0


def test_fourk_weekly_change(fk):
    w = fk["weekly"]
    assert w["latest_week"] == "2026-12-20" and w["previous_week"] == "2026-12-13"
    assert w["new_services"] == ["애플 TV+", "웨이브", "티빙"]
    assert w["dropped_services"] == ["넷플릭스", "쿠팡플레이"]
    assert "유튜브" in w["latest_services"] and "유튜브" in w["previous_services"]
    assert len(fk["questions"]) == 7
    assert all(q["genrank_url"].startswith("https://www.genrank.com/ko-kr/q/") for q in fk["questions"])


def test_append_latest_week_keeps_history_and_adds_new_week(fk):
    ed = json.loads((ROOT / "data" / "edition.json").read_text(encoding="utf-8"))
    # 이미 있는 최신 주를 다시 계산해도 같은 값이 나온다 (에디션 응답 원문 = API 원문)
    same = F.append_latest_week(fk, ed)
    assert same["totals"] == fk["totals"]
    assert same["weekly"]["new_services"] == fk["weekly"]["new_services"]
    # 가짜 새 주(2026-12-27) — 응답을 하나만 4K로 바꿔 끼운다
    ed2 = copy.deepcopy(ed)
    ed2["week_start"] = "2026-12-27"
    q = ed2["questions"]["video-streaming-apps-ko"]
    q["responses"][0]["response_text"] = "넷플릭스 프리미엄 4K 요금제가 좋고 TV 대화면으로 보려면 필요합니다."
    new = F.append_latest_week(fk, ed2)
    assert len(new["week_stats"]) == 9  # 오래된 한 주가 밀려나 최대 9주 유지
    assert new["week_stats"][-1]["week"] == "2026-12-27"
    base_hits, base_dev = fk["week_stats"][-1]["hits"], fk["week_stats"][-1]["device"]
    assert new["week_stats"][-1]["hits"] == base_hits + 1 and new["week_stats"][-1]["device"] == base_dev + 1
    assert "넷플릭스" in new["weekly"]["new_services"]


# ---------------------------------------------------------------- 4K 문장·서비스 추출
def test_extract_4k_sentences_and_url_filter():
    text = ("넷플릭스 프리미엄은 4K UHD를 지원합니다. 확인: https://example.com/goto?url=abc4KXyZ\n"
            "돌비 애트모스도 됩니다. 일반 문장입니다.")
    sents = F.extract_4k_sentences(text)
    assert len(sents) == 2
    assert any("4K UHD" in s for s in sents) and any("돌비" in s for s in sents)
    # 주소 안의 '4K' 는 문장으로 세지 않는다
    only_url = "자료: https://example.com/goto?url=abc4KXyZ"
    assert F.extract_4k_sentences(only_url) == []


def test_map_services_same_line_and_context():
    t1 = "넷플릭스 | 17,000원 (4K) | 4대\n티빙 | 17,000원 (일부 4K·4대)"
    assert F.map_services(t1) == ["넷플릭스", "티빙"]
    t2 = "- 디즈니+ 는 마블 시리즈가 좋습니다.\n- 프리미엄(4K)은 16,500원입니다."
    assert F.map_services(t2) == ["디즈니+"]


def test_feature_and_device_classifier():
    feature_yes = "넷플릭스 프리미엄은 4K UHD와 HDR을 지원합니다."
    assert F.feature_4k(feature_yes) is True
    feature_no = "4K 화질 필수 여부를 알려주세요."
    assert F.feature_4k(feature_no) is False
    # 시청 기기를 묻거나 조건으로 단 답 (실제 말뭉치 문장)
    assert F.is_device_conditioned("스마트 TV 큰 화면이나 최고 화질로 보려면 프리미엄 이용권 구독이 필요합니다.") is True
    assert F.is_device_conditioned("이용하실 기기 대수나 화질(4K 여부)을 알려주시면 가장 최적화된 앱과 요금제를 골라드릴 수 있습니다.") is True
    # 기기와 무관한 문장
    assert F.is_device_conditioned("쿠팡플레이는 최대 4K 화질로 EPL을 중계합니다.") is False
    assert F.is_device_conditioned("동시 시청 기기 수가 4대인 요금제가 유리합니다.") is False
    # 집계 기기 조건 10편은 말뭉치 60편을 손으로 검토한 분류와 같은 수
    assert F.is_device_conditioned("TV 고화질은 프리미엄 필요.") is True


# ---------------------------------------------------------------- 이항 확률
def test_binomial_tail_and_pct():
    assert math.isclose(F.binomial_tail(5, 4, 0.5), 0.1875)
    assert math.isclose(F.binomial_tail(5, 5, 0.5), 0.03125)
    assert math.isclose(F.binomial_tail(5, 1, 0.5), 31 / 32)
    assert math.isclose(F.binomial_tail(5, 0, 0.5), 1.0)
    assert F.binomial_pct(5, 4) == "19%"
    assert round(F.binomial_tail(5, 4, 0.5) * 100) == 19


# ---------------------------------------------------------------- 문제 생성 (시드)
def test_rounds_for_seed_deterministic():
    a = F.rounds_for_seed("abc123")
    b = F.rounds_for_seed("abc123")
    assert a == b and len(a) == 5
    assert [r["round"] for r in a] == [1, 2, 3, 4, 5]
    assert sorted(r["scene"] for r in a) == [0, 1, 2, 3, 4]
    assert all(r["fourk"] in ("A", "B") for r in a)
    assert all(r["scene_file"].startswith("scene-") and r["scene_file"].endswith(".webp") for r in a)
    # 다른 시드는 다른 문제 (5판 중 최소 하나는 달라야 정상)
    other = F.rounds_for_seed("zzz999")
    assert a != other
    # 시드 정규화
    assert F.normalize_seed("  AbC-123! ") == "abc123"
    assert re.fullmatch(r"[0-9a-z]{6}", F.seed_code("anything"))


# ---------------------------------------------------------------- QR
def test_qr_matrix_and_svg():
    text = "https://nae-gudok-jeomgeom.vercel.app/?k=abc123&s=4&dev=tv"
    g = qr.qr_matrix(text)
    n = len(g)
    assert n >= 21 and (n - 17) % 4 == 0
    # 파인더 패턴 (왼쪽 위 7×7)
    finder = [[1, 1, 1, 1, 1, 1, 1], [1, 0, 0, 0, 0, 0, 1], [1, 0, 1, 1, 1, 0, 1],
              [1, 0, 1, 1, 1, 0, 1], [1, 0, 1, 1, 1, 0, 1], [1, 0, 0, 0, 0, 0, 1], [1, 1, 1, 1, 1, 1, 1]]
    assert [row[:7] for row in g[:7]] == finder
    assert [row[-7:] for row in g[:7]] == finder
    assert [row[:7] for row in g[-7:]] == finder
    svg = qr.qr_svg(text)
    assert svg.startswith("<svg") and "</svg>" in svg and "<rect" in svg
    with pytest.raises(ValueError):
        qr.qr_matrix("x" * 120)


def test_qr_decodes_with_zxing_if_available():
    zxingcpp = pytest.importorskip("zxingcpp")
    from PIL import Image
    text = "https://nae-gudok-jeomgeom.vercel.app/?k=abc123&s=4&dev=tv"
    g = qr.qr_matrix(text)
    n, m, scale = len(g), 4, 6
    img = Image.new("L", ((n + 2 * m) * scale, (n + 2 * m) * scale), 255)
    px = img.load()
    for y, row in enumerate(g):
        for x, v in enumerate(row):
            if v:
                for dy in range(scale):
                    for dx in range(scale):
                        px[(x + m) * scale + dx, (y + m) * scale + dy] = 0
    res = zxingcpp.read_barcode(img)
    assert res is not None and res.text == text


def test_qr_svg_route(client):
    r = client.get("/qr.svg?d=https%3A%2F%2Fnae-gudok-jeomgeom.vercel.app%2F%3Fk%3Dabc%26s%3D4")
    assert r.status_code == 200 and r.headers["Content-Type"].startswith("image/svg+xml")
    assert b"<svg" in r.data
    assert client.get("/qr.svg").status_code == 400
    assert client.get("/qr.svg?d=" + "a" * 200).status_code == 400


# ---------------------------------------------------------------- 첫 화면 · 결과 · 상태
def test_home_v8_first_screen_structure(client):
    r = client.get("/?k=abc123")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "<title>보이는 만큼만 — AI가 권한 4K 요금제, 이 화면에서 4K를 맞힐 수 있는지 다섯 판</title>" in html
    # 1 상단 바 · 2 제목 두 줄 · 3 문제 사진 · 4 안내 · 5 버튼 2개 · 6 근거 · 7 접힌 줄
    assert 'class="v8-topbar"' in html
    assert "2026-12-20 측정 · 출처 GenRank.com" in html
    assert "AI는 4K 요금제를 권했습니다.<br>어느 쪽이 4K인지 맞혀 보세요." in html
    assert 'id="v8-canvas"' in html and 'id="v8-round"' in html and "1/5" in html
    assert 'id="v8-side"' in html and "지금: A" in html
    assert "사진을 꾹 누르고 있으면 B가 보입니다." in html
    assert 'id="v8-ans-a"' in html and "A가 4K" in html and 'id="v8-ans-b"' in html and "B가 4K" in html
    assert f"AI 답 {462:,}편 중 52편이 4K를 장점으로" in html and "4K 언급 60편" in html
    assert "어떤 화면으로 보는지 묻거나 조건으로 단 답은 10편" in html
    assert 'id="v8-evidence-link"' in html and "https://www.genrank.com/ko-kr/q/" in html
    assert "문제는 어떻게 만들었나요?" in html and "해상도만 다릅니다" in html
    # 금지 문구·입력창 없음
    assert "들어 보고" not in html and "한계선" not in html
    assert "<textarea" not in html
    # 게임 섹션이 결과 섹션보다 먼저 (첫 화면)
    assert html.index('id="game"') < html.index('id="result"')
    # 결과는 기본 숨김
    assert re.search(r'<section class="v8-result" id="result" hidden', html)
    # v8-data JSON: 같은 시드 → 같은 5판
    m = re.search(r'<script type="application/json" id="v8-data">(.*?)</script>', html, re.S)
    payload = json.loads(m.group(1))
    assert payload["seed"] == "abc123" and payload["score"] is None and len(payload["rounds"]) == 5
    assert payload["rounds"] == F.rounds_for_seed("abc123")


def test_home_v8_result_screen_and_cards(client, fk):
    html = client.get("/?k=abc123&s=4").get_data(as_text=True)
    assert not re.search(r'<section class="v8-result" id="result" hidden', html)
    assert 'id="v8-score">4<' in html
    assert "찍어도 4판 이상 나올 확률이 19%입니다." in html
    assert "이 화면이 영상에 쓰는 화소" in html and "829만" in html
    assert 'id="v8-hdr"' in html and "dynamic-range: high" in html
    # 서비스 카드 7장 — 실제 수치 + GenRank 질문 링크를 카드마다 바로 옆에
    assert html.count('class="v8-card"') == 7
    for s in fk["services"]:
        assert f'data-service="{s["name"]}"' in html
        assert f'AI 6곳 중 <b>{s["models"]}곳</b>이 4K를 이유로 듦' in html
        assert f'{s["diff"]:,}원' in html
        assert s["genrank_url"] in html
    assert "넷플릭스" in html and "AI 6곳 중 <b>5곳</b>" in html and "3,500원" in html
    # 버튼 4개
    for label in ["스탠다드로 낮추는 길", "결제 전날 알림", "TV에서도 풀기(QR)", "결과 보내기"]:
        assert label in html
    assert 'id="v8-ics-link"' in html and "/homework.ics" in html
    assert 'id="v8-qr-img"' in html and "/qr.svg?d=" in html
    assert "dev%3Dtv" in html or "dev=tv" in html
    assert "나는 5판 중 4판 맞혔습니다. 너는?" in html
    # 내 화면 성적표 3칸
    assert "이 폰" in html and "노트북" in html and "거실 TV" in html
    # 주간 변화
    assert "이번 주 AI가 새로 4K를 내세운 서비스" in html
    assert "애플 TV+ · 웨이브 · 티빙" in html
    # 스탠다드로 낮추는 길 — 해지·변경 경로
    assert "마이쿠팡 → 와우 멤버십" in html and "계정 → 멤버십 → 멤버십 해지" in html
    # 단정 금지 문구
    assert "4K는 낭비" not in html
    assert "HDR" in html and "동시 접속" in html
    # 첫 HTML GenRank.com 링크 넉넉히
    assert html.count('href="https://www.genrank.com') >= 60


def test_home_v8_meta_and_links(client):
    html = client.get("/").get_data(as_text=True)
    assert '<meta name="description"' in html and 'rel="canonical"' in html
    assert 'property="og:image"' in html and "og-home.png" in html
    assert "application/ld+json" in html and "보이는 만큼만" in html
    assert "grk_" not in html
    assert "noindex" not in html.lower()


def test_home_v8_demo_states_korean(client):
    assert "GenRank.com API 응답이 오지 않고 있습니다" in client.get("/?demo=error").get_data(as_text=True)
    assert "아직 이번 주 측정이 올라오지 않았습니다" in client.get("/?demo=empty").get_data(as_text=True)
    loading = client.get("/?demo=loading").get_data(as_text=True)
    assert "불러오는 중" in loading and "6초가 넘으면" in loading


def test_home_v8_real_error_and_empty_states(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module, "load_fourk", lambda path=None: {})
    fresh = create_app(settings=Settings(api_key="", api_base="https://www.genrank.com/api/v2",
                                         cache_dir=Path("/tmp/nae-gudok-test-cache-v8-err")))
    html = fresh.test_client().get("/").get_data(as_text=True)
    assert "지금 4K 측정값을 읽지 못했습니다" in html and "잠시 뒤 다시 열어" in html
    monkeypatch.undo()
    # 서비스 0곳(빈 결과) → 자동 빈 안내
    fresh2 = create_app(settings=Settings(api_key="", api_base="https://www.genrank.com/api/v2",
                                          cache_dir=Path("/tmp/nae-gudok-test-cache-v8-empty")))
    fk = copy.deepcopy(fresh2.config["EDITION_STORE"]["fourk"])
    fk["services"] = []
    fk["weekly"] = dict(fk["weekly"], new_services=[], dropped_services=[])
    fresh2.config["EDITION_STORE"]["fourk"] = fk
    html2 = fresh2.test_client().get("/").get_data(as_text=True)
    assert "아직 이번 주 4K를 내세운 서비스가 없습니다" in html2
    assert "지금은 4K 요금제를 내세운 서비스가 없어 안내할 경로가 없습니다" in html2


def test_api_fourk_and_edition_status(client):
    r = client.get("/api/fourk")
    assert r.status_code == 200
    d = r.get_json()
    assert d["totals"]["hits"] == 60 and len(d["services"]) == 7 and d["weekly"]["latest_week"] == "2026-12-20"
    st = client.get("/api/edition-status").get_json()
    assert st["fourk"]["hits"] == 60 and st["fourk"]["device"] == 10 and st["fourk"]["weeks"] == 9
    assert st["fourk"]["new_services"] == ["애플 TV+", "웨이브", "티빙"]
    hz = client.get("/healthz").get_json()
    assert hz["version"] == "8.1.0" and hz["fourk_responses"] == 462 and hz["fourk_services"] == 7


def test_weekly_page_has_4k_section(client):
    html = client.get("/weekly/").get_data(as_text=True)
    assert "이번 주 AI가 새로 4K를 내세운 서비스" in html
    assert "2026-12-20" in html and "462편" in html and "60편" in html
    assert "이번 주 다녀온 기록" in html  # v7 주간 기록도 유지


# ---------------------------------------------------------------- 화면 화소 판정
def test_screen_verdict_wording():
    assert "화소 계산 전" == F.screen_verdict(0)
    small = F.screen_verdict(1170 * 2532)
    assert small.startswith("296만 화소") and "4K 829만" in small and "36%만 씀" in small
    big = F.screen_verdict(3840 * 2160)
    assert big.startswith("829만 화소 ≥ 4K 829만")
    assert F.scale_million(8294400) == "829만"
    assert F.FOURK_PIXELS == 8294400 and F.FHD_PIXELS == 2073600

def test_home_v8_1_who_return_genrank_verdict_and_mine(client):
    html = client.get("/?k=abc123&s=4").get_data(as_text=True)
    # 대상·순간 한 줄 · 다시 열 날
    assert "전날 밤 10시" in html and "월급 200만 원대 1인가구 30대 직장인" in html
    assert 'id="v8-who"' in html and 'id="v8-return"' in html and "다음에 다시 열 날" in html
    # GenRank 응답으로 계산한 결과 블록 — 4K 웃돈이 붙는 서비스 4곳 월 합계 15,000원
    assert 'id="v8-gr-verdict"' in html and "GenRank.com API 응답 원문으로 계산한 결과" in html
    assert "넷플릭스 · 디즈니+ · 웨이브 · 티빙" in html and "월 합계 <strong>15,000원</strong>" in html
    assert 'id="v8-pct"' in html
    # 내가 쓰는 서비스 선택 — 서버 렌더(?mine=)
    picked = client.get("/?k=abc123&s=4&mine=넷플릭스,티빙").get_data(as_text=True)
    assert "고른 2곳(넷플릭스 · 티빙): 4K 웃돈 월 합계" in picked and "7,000원" in picked
    assert "need=netflix&amp;need=tving" in picked
    assert 'name="mine" value="넷플릭스" data-diff="3500" checked' in picked
    # 주간 자동 갱신 근거
    assert "주간 자동 갱신" in html and "append_latest_week" in html and "0 19 * * *" in html
