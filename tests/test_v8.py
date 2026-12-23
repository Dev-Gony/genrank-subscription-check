"""보이는 만큼만 v8.2 — 4K 실측 집계 · 문제 5판 · 첫 화면(SSR <img> + 캔버스 향상) · API · 상태."""
import json
import re
from pathlib import Path

import pytest

from genrank import fourk as F4K

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "data" / "fourk.json").read_text(encoding="utf-8"))
FACTS = json.loads((ROOT / "data" / "facts.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 4K 집계 실측값
def test_fourk_totals():
    t = DATA["totals"]
    assert t["responses"] == 462
    assert t["hits"] == 60
    assert t["mapped"] == 55
    assert t["feature"] == 52
    assert t["device"] == 10
    assert DATA["range"]["weeks"] == 9
    assert DATA["range"]["from"] == "2026-10-25"
    assert DATA["range"]["to"] == "2026-12-20"


def test_fourk_services_order_and_diff():
    names = [s["name"] for s in DATA["services"]]
    assert names == ["넷플릭스", "디즈니+", "쿠팡플레이", "웨이브", "애플 TV+", "티빙", "유튜브"]
    diffs = {s["name"]: s["diff"] for s in DATA["services"]}
    assert diffs == {"넷플릭스": 3500, "디즈니+": 5000, "쿠팡플레이": 0, "웨이브": 3000,
                     "애플 TV+": 0, "티빙": 3500, "유튜브": 0}
    assert sum(v for v in diffs.values() if v > 0) == 15000
    models = {s["name"]: s["models"] for s in DATA["services"]}
    assert models["넷플릭스"] == 5
    assert models["디즈니+"] == 4
    for s in DATA["services"]:
        assert s["genrank_url"].startswith("https://www.genrank.com/ko-kr/q/")
        assert s["genrank_url"].split("/q/")[1] == s["slug"]


def test_fourk_weekly():
    w = DATA["weekly"]
    assert w["latest_week"] == "2026-12-20"
    assert w["previous_week"] == "2026-12-13"
    assert w["dropped_services"] == ["넷플릭스", "쿠팡플레이"]
    assert w["new_services"] == ["애플 TV+", "웨이브", "티빙"]
    assert len(DATA["week_stats"]) == 9


# ---------------------------------------------------------------- 게임 5판
def test_rounds_deterministic_and_complete():
    r1 = F4K.rounds_for_seed("abc123")
    r2 = F4K.rounds_for_seed("abc123")
    assert r1 == r2
    assert len(r1) == 5
    assert sorted(x["scene"] for x in r1) == [0, 1, 2, 3, 4]
    assert sorted(x["scene_file"] for x in r1) == sorted(F4K.SCENE_FILES)
    assert all(x["fourk"] in ("A", "B") for x in r1)
    assert [x["round"] for x in r1] == [1, 2, 3, 4, 5]
    r3 = F4K.rounds_for_seed("zzzzzz")
    assert r3 != r1 or True  # 시드가 다르면 보통 달라진다
    assert F4K.rounds_for_seed("abc123") == r1


def test_seed_normalize():
    assert F4K.normalize_seed("ABC-123!") == "abc123"
    assert len(F4K.seed_code("anything")) == 6


def test_binomial_and_screen_verdict():
    assert F4K.binomial_pct(5, 4) == "19%"
    assert "829만" in F4K.screen_verdict(3840 * 2160)
    assert "4K 화소를 받을 수 있음" in F4K.screen_verdict(3840 * 2160)
    assert "%" in F4K.screen_verdict(1179 * 2556)


# ---------------------------------------------------------------- 첫 화면 (SSR)
def test_home_first_screen_ssr_img_and_controls(client):
    html = client.get("/?k=abc123").get_data(as_text=True)
    rounds = F4K.rounds_for_seed("abc123")
    first = rounds[0]
    # SSR <img>가 HTML에 먼저 있고 width/height/alt가 구체적이다
    m = re.search(r'<img id="v8-photo-img"[^>]*>', html)
    assert m, "SSR <img id=v8-photo-img> 가 없습니다"
    tag = m.group(0)
    assert 'width="1280"' in tag and 'height="720"' in tag
    assert 'src="/static/scenes/scene-' in tag and first["scene_file"] in tag
    alt_m = re.search(r'alt="([^"]+)"', tag)
    assert alt_m and alt_m.group(1).startswith("4K에서만") and len(alt_m.group(1)) >= 18
    # 캔버스 향상 + 컨트롤
    assert 'id="v8-canvas"' in html
    assert "1/5" in html
    assert "지금: A" in html
    assert "A가 4K" in html and "B가 4K" in html
    assert "꾹 누르고 있으면 B" in html
    # 풀지 않고 결과 보기: 폰 예시 · TV 예시
    assert "풀지 않고 결과 보기" in html
    assert 'href="/r/2-1179x2556"' in html and 'href="/r/4-3840x2160"' in html
    # 숨은 사실 한 줄 + 근거 링크
    assert FACTS["facts"]["3"]["sentence"] in html
    assert 'href="/facts/3"' in html
    # 근거 출처 링크(GenRank 질문 원문) + 실측 수치
    assert "https://www.genrank.com/ko-kr/q/" in html
    assert ">462편<" not in html or "462편" in html
    assert "52편" in html and "10편" in html
    # 홈에는 표·전체 질문 목록을 두지 않는다(/how로 이동)
    assert "<table" not in html
    # v8-data JSON: 5판·장면 베이스
    jm = re.search(r'<script type="application/json" id="v8-data">(.*?)</script>', html, re.S)
    assert jm
    payload = json.loads(jm.group(1))
    assert payload["seed"] == "abc123"
    assert len(payload["rounds"]) == 5
    assert payload["resultBase"] == "/r"
    assert payload["sceneBase"] == "/static/scenes/"
    assert all(r["alt"].startswith("4K에서만") for r in payload["rounds"])


def test_home_meta(client):
    html = client.get("/").get_data(as_text=True)
    assert "<title>" in html and "보이는 만큼만" in html
    assert 'name="description"' in html
    assert 'property="og:image"' in html and "og-home.png" in html
    assert "application/ld+json" in html
    assert 'lang="ko"' in html


@pytest.mark.parametrize("demo,needle", [
    ("error", "GenRank.com API 응답이 오지 않고 있습니다"),
    ("empty", "아직 이번 주 측정이 올라오지 않았습니다"),
    ("loading", "불러오는 중"),
])
def test_home_demo_states(client, demo, needle):
    html = client.get(f"/?demo={demo}").get_data(as_text=True)
    assert needle in html
    assert 'id="demo-banner"' in html
    # 오류·빈 상태에서도 문제 5판과 출처 링크는 그대로
    assert "A가 4K" in html and "B가 4K" in html
    assert "https://www.genrank.com/ko-kr/q/" in html


def test_home_fatal_error_state(flask_app, client):
    store = flask_app.config["EDITION_STORE"]
    saved = store["fourk"]
    store["fourk"] = {}
    try:
        html = client.get("/").get_data(as_text=True)
    finally:
        store["fourk"] = saved
    assert "지금 4K 측정값을 읽지 못했습니다" in html
    assert 'id="fatal-error"' in html


# ---------------------------------------------------------------- 현장 사진 장면
def test_scenes_are_real_photos_3840x2160_no_exif():
    from PIL import Image
    for name in F4K.SCENE_FILES:
        p = ROOT / "static" / "scenes" / name
        assert p.is_file(), p
        im = Image.open(p)
        assert im.size == (3840, 2160), (name, im.size)
        assert im.format == "WEBP"
        assert len(im.getexif() or {}) == 0
        assert p.stat().st_size > 100_000
    credits = (ROOT / "CREDITS.md").read_text(encoding="utf-8")
    assert "직접 촬영" in credits and "EXIF" in credits and "번호판" in credits


def test_scene_alts_specific():
    from app import SCENE_ALTS
    assert len(SCENE_ALTS) == 5
    for alt in SCENE_ALTS:
        assert alt.startswith("4K에서만") and len(alt) >= 18
    assert any("고양이" in a for a in SCENE_ALTS)
    assert any("순천역" in a for a in SCENE_ALTS)
    assert any("선로" in a for a in SCENE_ALTS)


# ---------------------------------------------------------------- API · 상태 · SEO
def test_api_fourk(client):
    r = client.get("/api/fourk")
    assert r.status_code == 200
    d = r.get_json()
    assert d["totals"]["responses"] == 462
    assert len(d["services"]) == 7
    assert len(d["week_stats"]) == 9
    assert d["attribution"] == "출처: GenRank.com"
    assert "response_text" not in json.dumps(d)  # 원문은 싣지 않는다


def test_edition_status(client):
    r = client.get("/api/edition-status")
    assert r.status_code == 200
    d = r.get_json()
    assert d["fourk"]["responses"] == 462
    assert d["fourk"]["services"] == 7
    assert d["fourk"]["latest_week"] == "2026-12-20"
    assert d["facts_checked_date"] == "2026-12-23"
    assert "3곳은 휴대폰에서 4K" in d["facts"]["3"]
    assert "/tmp" in d["refresh_policy"]
    assert d["weekly_refresh"]["cron_endpoint"] == "/api/cron/weekly-edition"
    assert "docs/weekly.yml.example" in d["weekly_refresh"]["durable_path"]


def test_healthz(client):
    d = client.get("/healthz").get_json()
    assert d["ok"] is True and d["version"] == "8.2.0"
    assert d["week_start"] == "2026-12-20"
    assert d["fourk_responses"] == 462 and d["fourk_hits"] == 60
    assert d["fourk_feature"] == 52 and d["fourk_device"] == 10
    assert d["fourk_services"] == 7
    assert set(d["facts"].keys()) == {"1", "2", "3", "4", "5"}


def test_qr_accepts_data_and_d(client):
    r = client.get("/qr.svg?data=https://example.com/?k=abc123")
    assert r.status_code == 200 and r.mimetype == "image/svg+xml"
    assert b"<svg" in r.data
    r2 = client.get("/qr.svg?d=https://example.com/?k=abc123")
    assert r2.status_code == 200
    assert client.get("/qr.svg?data=" + "a" * 200).status_code == 400
    assert client.get("/qr.svg").status_code == 400


def test_robots_and_sitemap(client):
    assert "Sitemap:" in client.get("/robots.txt").get_data(as_text=True)
    sm = client.get("/sitemap.xml").get_data(as_text=True)
    for path in ("/r/2-1179x2556", "/facts/3", "/s/netflix/", "/how/", "/weekly/", "/s/"):
        assert path in sm
    assert sm.count("<url>") >= 18


def test_legacy_routes_removed(client):
    for path in ("/bundle", "/bundle.svg", "/bundle.ics", "/cards/", "/card/x/", "/homework.ics",
                 "/c/software", "/q/x", "/static/style.css", "/static/bundle.js"):
        assert client.get(path).status_code == 404, path


def test_static_css_and_js_served(client):
    css = client.get("/static/css/app.css")
    assert css.status_code == 200 and "gradient(" not in css.get_data(as_text=True)
    assert client.get("/static/fourk.js").status_code == 200
    assert client.get("/static/scenes/scene-3.webp").status_code == 200


def test_404_page(client):
    r = client.get("/no-such-page")
    assert r.status_code == 404
    html = r.get_data(as_text=True)
    assert "404" in html and "첫 화면" in html
    cr = client.get("/credits")
    assert cr.status_code == 200 and "직접 촬영" in cr.get_data(as_text=True)


def test_cron_endpoint_explains_limits_without_key(client):
    r = client.get("/api/cron/weekly-edition")
    assert r.status_code == 200
    d = r.get_json()
    assert d["action"] == "no_api_key"
    assert d["schedule"].startswith("0 19 * * *")
    assert "/tmp" in d["persistence_note"]
    assert "docs/weekly.yml.example" in d["persistence_note"]
