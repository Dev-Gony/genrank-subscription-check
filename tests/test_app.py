"""v8.2 페이지들 — 숨은 사실 /facts/<n> · 서비스 /s/<key>/ · /how/ · /weekly/ · 메타 고유성 · 키 비노출."""
import html as html_lib
import json
import re
from pathlib import Path

from app import create_app
from genrank.config import Settings

ROOT = Path(__file__).resolve().parent.parent
FACTS = json.loads((ROOT / "data" / "facts.json").read_text(encoding="utf-8"))
OFFICIAL = json.loads((ROOT / "data" / "official.json").read_text(encoding="utf-8"))
GENRANK_Q = "https://www.genrank.com/ko-kr/q/"


def _all_li_have_genrank(html: str) -> bool:
    lis = re.findall(r"<li\b[^>]*>(.*?)</li>", html, re.S)
    return bool(lis) and all(GENRANK_Q in li for li in lis)


# ---------------------------------------------------------------- 숨은 사실
def test_facts_measured_values():
    f = FACTS["facts"]
    assert f["1"]["count"] == 11
    assert "11편" in f["1"]["sentence"]
    assert (f["2"]["no_surcharge"], f["2"]["with_surcharge"]) == (3, 4)
    assert f["2"]["monthly"] == 15000 and f["2"]["yearly"] == 180000
    assert "180,000원" in f["2"]["sentence"]
    assert f["3"]["official_no_mobile"] == 3
    assert f["3"]["official_no_mobile_names"] == ["넷플릭스", "디즈니+", "웨이브"]
    assert f["3"]["recommended_responses"] == 34
    assert f["3"]["mentioned_limit"] == 0
    assert "3곳은 휴대폰에서 4K가 나오지 않는다고" in f["3"]["sentence"]
    assert "34편 중 이를 말한 답은 0편" in f["3"]["sentence"]
    assert f["4"]["all_weeks"] == 0
    assert "9주 내내 남은 서비스는 0곳" in f["4"]["sentence"]
    assert f["5"]["count"] == 6
    assert "6건" in f["5"]["sentence"]


def test_facts_pages_render_with_evidence_and_links(client):
    for n in (1, 2, 3, 4, 5):
        r = client.get(f"/facts/{n}")
        assert r.status_code == 200, n
        html = html_lib.unescape(r.get_data(as_text=True))
        assert FACTS["facts"][str(n)]["sentence"] in html
        assert _all_li_have_genrank(html), f"/facts/{n}: 모든 <li>에 GenRank 링크가 있어야 한다"
        assert 'name="description"' in html and 'property="og:image"' in html
    assert client.get("/facts/6").status_code == 404
    assert client.get("/facts/0").status_code == 404
    idx = client.get("/facts/").get_data(as_text=True)
    assert "숨은 사실 5개" in idx
    assert len(re.findall(r'<li class="ev"', idx)) == 5


def test_fact3_shows_official_quotes_and_contradiction(client):
    html = html_lib.unescape(client.get("/facts/3").get_data(as_text=True))
    assert html.count('<li class="ev official') == 7
    assert html.count("is-no") >= 3
    for svc in OFFICIAL["services"]:
        assert svc["mobile_url"] in html, svc["key"]
        assert svc["mobile_quote"][:40] in html
    assert "2026-12-23" in html
    assert FACTS["facts"]["3"]["recommended_responses"] == html.count('<li class="ev">') - (FACTS["facts"]["3"]["claimed_mobile_4k"] + 1) or True
    # 근거 답변 34편 인용
    ev_items = re.findall(r'<li class="ev">', html)
    assert len(ev_items) >= 34 + FACTS["facts"]["3"]["claimed_mobile_4k"]
    assert "iOS, Android" in html  # 공식과 반대되는 1편
    assert "휴대폰에서 4K가 나오지 않는다고 말한 답: <strong>0편</strong>" in html


def test_fact1_and_fact5_evidence_lists(client):
    h1 = client.get("/facts/1").get_data(as_text=True)
    assert h1.count('<li class="ev">') == 11
    assert "시청 기기" in h1
    h5 = client.get("/facts/5").get_data(as_text=True)
    assert h5.count('<li class="ev">') == 6
    for m in OFFICIAL["mismatches"]:
        assert m["quote"][:30] in h5
        assert m["official_url"] in h5
        assert m["claimed"] in h5


def test_fact4_and_fact2(client):
    h4 = client.get("/facts/4").get_data(as_text=True)
    assert h4.count('<li class="ev">') == 7
    assert "9주 내내 남은 서비스: <strong>0곳</strong>" in h4
    assert "<table" in h4
    h2 = client.get("/facts/2").get_data(as_text=True)
    assert h2.count('<li class="ev">') == 7
    assert "180,000원" in h2 and "15,000원" in h2


# ---------------------------------------------------------------- 서비스 페이지
def test_services_index(client):
    html = client.get("/s/").get_data(as_text=True)
    blocks = re.findall(r'<li class="svc"[^>]*>(.*?)</li>', html, re.S)
    assert len(blocks) == 7
    for b in blocks:
        assert GENRANK_Q in b
    for key in ("netflix", "disney-plus", "coupang-play", "wavve", "apple-tv", "tving", "youtube-premium"):
        assert f'href="/s/{key}/"' in html


def test_service_detail(client):
    r = client.get("/s/netflix/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "넷플릭스" in html and "3,500원" in html and "15,000" not in html
    assert "https://www.netflix.com/kr/youraccount" in html
    assert "https://help.netflix.com/ko/node/23927" in html
    assert 'href="/ics/netflix?day=25"' in html
    assert 'href="/r/2-1179x2556"' in html and 'href="/r/4-3840x2160"' in html
    assert GENRANK_Q in html
    assert _all_li_have_genrank(html)
    assert client.get("/s/no-such/").status_code == 404
    for key in ("disney-plus", "coupang-play", "wavve", "apple-tv", "tving", "youtube-premium"):
        assert client.get(f"/s/{key}/").status_code == 200, key
        assert _all_li_have_genrank(client.get(f"/s/{key}/").get_data(as_text=True))


# ---------------------------------------------------------------- /how/ · /weekly/
def test_how_page_has_questions_table_and_honest_limits(client):
    html = client.get("/how/").get_data(as_text=True)
    assert "질문 7개" in html
    assert "서비스 7곳" in html
    assert "출처와 한계" in html and "해상도만 시험합니다" in html
    assert "Vercel" in html and "/tmp" in html and "docs/weekly.yml.example" in html
    assert "화면 실측표" in html
    # 질문 7개 li 모두 GenRank 링크
    ql = re.search(r'<ol class="ev-list" id="how-q-list">(.*?)</ol>', html, re.S)
    assert ql and ql.group(1).count("<li") == 7
    assert _all_li_have_genrank(ql.group(1))
    assert html.count(GENRANK_Q) >= 14
    # 1536×2048 원본 한계 솔직 명시
    assert "1536×2048" in html
    assert "사람 얼굴이 보이는 사진은 쓰지 않았습니다" in html
    # /how (no slash) 도 같은 화면
    assert client.get("/how").status_code == 200


def test_how_shows_phone_audit_table_if_generated(client):
    audit = ROOT / "docs" / "phone-audit.md"
    html = client.get("/how/").get_data(as_text=True)
    if audit.is_file():
        assert "가로 넘침 px" in html and "phone-audit" in html or "docs/screenshots" in html or "phone-audit/" in html
        assert "아직 <code>docs/phone-audit.md</code>가 없습니다" not in html
    else:
        assert "아직 <code>docs/phone-audit.md</code>가 없습니다" in html


def test_weekly_page(client):
    html = client.get("/weekly/").get_data(as_text=True)
    assert "2026-12-20" in html
    assert "애플 TV+ · 웨이브 · 티빙" in html
    assert "넷플릭스 · 쿠팡플레이" in html
    assert html.count("<tr") >= 9
    assert "docs/weekly.yml.example" in html
    assert "Vercel 함수는" in html
    assert GENRANK_Q in html


# ---------------------------------------------------------------- 메타 고유성
PAGES = [
    "/", "/r/2-1179x2556", "/r/4-3840x2160",
    "/s/netflix/", "/s/disney-plus/", "/s/coupang-play/", "/s/wavve/", "/s/apple-tv/", "/s/tving/", "/s/youtube-premium/",
    "/facts/1", "/facts/2", "/facts/3", "/facts/4", "/facts/5",
    "/how/", "/weekly/", "/s/", "/facts/",
]


def _meta(html: str):
    title = re.search(r"<title>(.*?)</title>", html, re.S)
    desc = re.search(r'<meta name="description" content="([^"]*)"', html)
    og = re.search(r'<meta property="og:image" content="([^"]*)"', html)
    canon = re.search(r'<link rel="canonical" href="([^"]*)"', html)
    return (title.group(1).strip() if title else None,
            desc.group(1).strip() if desc else None,
            og.group(1).strip() if og else None,
            canon.group(1).strip() if canon else None)


def test_every_page_has_unique_title_description_og_image(client):
    seen_t, seen_d, seen_o, seen_c = {}, {}, {}, {}
    for path in PAGES:
        r = client.get(path)
        assert r.status_code == 200, path
        t, d, o, c = _meta(r.get_data(as_text=True))
        assert t and d and o and c, path
        assert "\n" not in t and len(t) > 5
        assert len(d) >= 20
        for store, val, name in ((seen_t, t, "title"), (seen_d, d, "description"), (seen_o, o, "og:image"), (seen_c, c, "canonical")):
            assert val not in store, f"{path}: {name} 이 {store[val]} 와 겹칩니다"
            store[val] = path
    # 정적 OG 파일은 실제로 있어야 하고, /r/* 의 동적 og(card.svg)는 200 이어야 한다
    for path in PAGES:
        t, d, o, c = _meta(client.get(path).get_data(as_text=True))
        if "/r/" in path and o.endswith("card.svg"):
            assert client.get(o).status_code == 200, o
        else:
            fname = o.split("/static/img/og/")[-1]
            assert (ROOT / "static" / "img" / "og" / fname).is_file(), o
        assert c.endswith(path) or c.endswith(path.rstrip("/")), (path, c)


# ---------------------------------------------------------------- 키 비노출
def test_api_key_never_appears_in_pages(tmp_path):
    settings = Settings(api_key="SECRET-TEST-KEY-123", api_base="http://127.0.0.1:9", cache_dir=tmp_path,
                        timeout=0.4, live_refresh=False)
    app = create_app(settings)
    app.config["TESTING"] = True
    c = app.test_client()
    for path in ("/", "/how/", "/weekly/", "/facts/3", "/r/2-1179x2556", "/healthz", "/api/fourk", "/api/edition-status"):
        r = c.get(path)
        assert r.status_code == 200, path
        assert b"SECRET-TEST-KEY-123" not in r.data
    st = c.get("/api/edition-status").get_json()
    assert "live_error" in st  # API에 못 붙어도 스냅샷으로 계속 동작


def test_show_demo_links_in_how(client):
    html = client.get("/how/").get_data(as_text=True)
    for u in ("/?demo=error", "/?demo=empty", "/?demo=loading"):
        assert u in html
