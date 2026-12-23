"""보이는 만큼만 — Flask 앱 (서버 렌더링, 모바일 우선).

화면은 모두 첫 HTML에 내용이 들어간다(SSR). 개인 선택(내가 내는 4K 요금제)은 주소의
`mine=` 파라미터로만 다뤄 서버에 저장하지 않는다.

라우트
  GET /                             다섯 판 — 문제 사진 1장 + 버튼 2개 + 숨은 사실 한 줄
  GET /r/<score>-<w>x<h>            결과 (화소·4K 웃돈·스탠다드로 낮추기·.ics·sms·결과 그림·QR·내 요금제)
  GET /r/<score>-<w>x<h>/card.svg   결과 그림 (서버가 그린 SVG)
  GET /ics/<service>?day=25         서비스 결제 전날 밤 10시 .ics
  GET /facts/<n>                    숨은 사실 1~5 근거 (공식 고객센터 인용·답변 목록·GenRank 링크)
  GET /s/, /s/<key>/                서비스 7곳 — 4K 요금·공식 안내
  GET /how/                         방법·출처·화면 실측표·질문 7개·서비스 표
  GET /weekly/                      주간 4K 기록
  GET /qr.svg?data=...              로컬 QR SVG
  GET /api/fourk, /api/edition-status, /api/cron/weekly-edition, /healthz
  GET /sitemap.xml, /robots.txt
"""
from __future__ import annotations

import html as html_lib
import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from flask import Flask, Response, abort, jsonify, make_response, redirect, render_template, request

from genrank.cache import CacheStore
from genrank.client import AuthError, GenRankError, LiveGenRankClient
from genrank.config import (ATTRIBUTION, BASE_DIR, GENRANK_API_DOCS, GENRANK_CONTEST, GENRANK_HOME,
                            GENRANK_METHODOLOGY, RANK_DISCLAIMER, Settings)
from genrank.edition import KST, Edition, date_full_ko, date_ko
from genrank import facts as FACTS
from genrank import fourk as F4K
from genrank import official as OFFICIAL
from genrank.qr import qr_svg
from genrank.weekly import load_cached_edition, load_cached_fourk, refresh_if_newer, write_cached_fourk

BUILD_VERSION = "8.2.0"
DATA_PATH = BASE_DIR / "data" / "edition.json"
FOURK_PATH = BASE_DIR / "data" / "fourk.json"
FACTS_PATH = BASE_DIR / "data" / "facts.json"
OFFICIAL_PATH = BASE_DIR / "data" / "official.json"
PHONE_AUDIT_PATH = BASE_DIR / "docs" / "phone-audit.md"
DEMO_MODES = ("error", "empty", "loading")
APP_NAME = "보이는 만큼만"
APP_TAGLINE = "AI가 권한 4K 요금제, 이 화면에서 4K를 맞힐 수 있는지 다섯 판"
_LIVE: dict = {"at": None, "week": None, "err": None}

# 문제 사진의 alt — 장면과 해상도 차이를 구체적으로 적는다(스크립트 없이도 HTML에 그대로 보인다).
SCENE_ALTS = [
    "4K에서만 털 한 올과 잎맥이 갈라져 보이는 고양이 — 회색 거친 벽과 붉은 잎",
    "4K에서만 자갈 알갱이와 송전선이 또렷이 갈라져 보이는 철망 너머 기차 선로",
    "4K에서만 글자 획과 격자 선이 갈라져 보이는 순천역 간판(순천역 · Suncheon Station · 順天驛)",
    "4K에서만 털 한 올과 잎맥이 갈라져 보이는 고양이 털·붉은 잎맥 클로즈업",
    "4K에서만 철골 리벳과 자갈이 갈라져 보이는 철골·선로 디테일 클로즈업",
]

EXAMPLE_PHONE = "/r/2-1179x2556"
EXAMPLE_TV = "/r/4-3840x2160"


def load_fourk(path: str | None = None) -> dict:
    p = Path(path or FOURK_PATH)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if data.get("totals") is not None:
            return data
    except Exception:  # noqa: BLE001
        pass
    return {"generated_at": None, "range": {"from": None, "to": None, "weeks": 0}, "totals": {
        "responses": 0, "hits": 0, "mapped": 0, "feature": 0, "device": 0}, "services": [],
        "questions": [], "main_question": None, "weekly": {
            "latest_week": None, "previous_week": None, "latest_services": [], "previous_services": [],
            "new_services": [], "dropped_services": [],
            "latest_counts": {"responses": 0, "hits": 0, "device": 0},
            "previous_counts": {"responses": 0, "hits": 0, "device": 0}}, "week_stats": []}


def load_edition(path: str | None = None) -> Edition:
    p = path or str(DATA_PATH)
    return Edition(json.loads(open(p, encoding="utf-8").read()))


def _read_css() -> str:
    """첫 HTML 안에 CSS를 인라인한다 — 색·글꼴·여백이 첫 HTML만으로 보이게(디자인 증거 + LCP)."""
    global _CSS_CACHE
    if _CSS_CACHE is None:
        try:
            raw = (BASE_DIR / "static" / "css" / "app.css").read_text(encoding="utf-8")
            raw = re.sub(r"/\*.*?\*/", "", raw, flags=re.S)
            raw = "\n".join(line.strip() for line in raw.splitlines() if line.strip())
            _CSS_CACHE = raw
        except Exception:
            _CSS_CACHE = ""
    return _CSS_CACHE


_CSS_CACHE: str | None = None


def _live_check(settings: Settings) -> dict:
    """GenRank.com 최신 완료 주를 한 번 확인해 last_checked(시각)를 남긴다(10분 캐시)."""
    now = datetime.now(KST)
    if not settings.has_key:
        return _LIVE
    if _LIVE.get("at") and (now - _LIVE["at"]).total_seconds() < 600:
        return _LIVE
    try:
        client = LiveGenRankClient(settings.api_key, settings.api_base, CacheStore(settings.cache_dir),
                                   timeout=min(settings.timeout, 3.0))
        runs = client.runs().data
        completed = [r for r in runs.get("runs", [])
                     if r.get("scope") == "national" and r.get("language") in ("ko", None)
                     and r.get("status") == "completed" and r.get("week_start")]
        completed.sort(key=lambda r: r["week_start"], reverse=True)
        _LIVE.update({"at": now, "week": completed[0]["week_start"] if completed else None, "err": None})
    except Exception as exc:  # noqa: BLE001
        _LIVE.update({"at": now, "week": None, "err": type(exc).__name__})
    return _LIVE


def _cron_last_checked(settings: Settings) -> str | None:
    """Vercel Cron(/api/cron/weekly-edition)이 마지막으로 확인한 시각 (캐시 폴더에 기록)."""
    try:
        p = Path(settings.cache_dir) / "cron_status.json"
        if p.is_file():
            d = json.loads(p.read_text(encoding="utf-8"))
            return d.get("checked_at")
    except Exception:  # noqa: BLE001
        pass
    return None


def _parse_mine(args, services: list[dict]) -> tuple[list[str], list[dict]]:
    """결과 주소 ?mine=netflix,disney → 고른 서비스 목록 (키·이름 둘 다 받는다)."""
    raw: list[str] = []
    if hasattr(args, "getlist"):
        for v in args.getlist("mine"):
            raw += [t.strip() for t in str(v).split(",") if t.strip()]
    elif args.get("mine"):
        raw = [t.strip() for t in str(args.get("mine")).split(",") if t.strip()]
    keys: list[str] = []
    sel: list[dict] = []
    for tok in raw:
        t = tok.strip().lower()
        for s in services:
            key = str(s.get("key") or "").lower()
            name = str(s.get("name") or "")
            if (t and (t == key or t == name.lower() or (len(t) >= 3 and key.startswith(t + "-")) or key.startswith(t)
                       or (len(t) >= 2 and name.lower().startswith(t)))):
                if s.get("key") not in keys:
                    keys.append(s.get("key"))
                    sel.append(s)
                break
    return keys, sel


def _parse_week_rows(fk: dict) -> list[dict]:
    return [{
        "week": w.get("week"), "responses": w.get("responses", 0), "hits": w.get("hits", 0),
        "device": w.get("device", 0),
        "services": sorted((w.get("entity_responses") or {}).keys(),
                           key=lambda n: (-(w.get("entity_responses") or {}).get(n, 0), n)),
    } for w in (fk.get("week_stats") or [])]


def _read_phone_audit_minutes() -> list[dict]:
    """docs/phone-audit.md 표(화면 | 폭 | 가로 넘침 px | 최소 글자 px | 최소 버튼 높이 px | 첫 버튼 바닥 y | 스크린샷)
    를 /how 의 화면 실측표로 보여 주려고 읽는다."""
    rows: list[dict] = []
    try:
        text = PHONE_AUDIT_PATH.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return rows
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|") or "---" in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 7 or cells[1] in ("폭",):
            continue
        try:
            rows.append({"screen": cells[0], "width": cells[1], "overflow": cells[2], "min_font": cells[3],
                         "min_button": cells[4], "first_button_bottom": cells[5], "shot": cells[6]})
        except Exception:  # noqa: BLE001
            continue
    return rows


def result_card_svg(score: int, w: int, h: int, *, services: list[dict], weekly: dict,
                    week: str, today_ko: str) -> str:
    """결과 그림 — 서버가 그린 SVG (1200×630). /r/<score>-<w>x<h>/card.svg"""
    px = max(0, int(w) * int(h))
    ratio = px / F4K.FOURK_PIXELS * 100 if px else 0
    monthly = sum(int(s.get("diff") or 0) for s in services if int(s.get("diff") or 0) > 0)
    paid = sum(1 for s in services if int(s.get("diff") or 0) > 0)
    e = html_lib.escape
    lines = [
        f'<text x="64" y="86" class="k">{e(APP_NAME)} · 4K 화면 시험 다섯 판</text>',
        f'<text x="64" y="196" class="big">5판 중 {int(score)}판 맞혔습니다.</text>',
        f'<text x="64" y="268" class="mid">{int(w)}×{int(h)} 화면 = {px:,} 화소 · 4K 829만 화소의 {ratio:.0f}%</text>',
        f'<text x="64" y="330" class="mid">AI가 4K로 꼽은 서비스 {len(services)}곳 중 {paid}곳 4K 웃돈 합계 월 {monthly:,}원</text>',
        f'<text x="64" y="392" class="mid">이번 주 새로 4K: {e(", ".join(weekly.get("new_services") or []) or "없음")}</text>',
        f'<text x="64" y="540" class="sm">측정 주 {e(str(week))} · 출처: GenRank.com · {e(today_ko)}</text>',
        f'<text x="64" y="586" class="sm">스탠다드로 낮추는 길 · 결제 전날 .ics · TV에서 이어 풀기</text>',
        '<line x1="64" y1="430" x2="1136" y2="430" stroke="#C9BEAC" stroke-width="2"/>',
        '<rect x="64" y="452" width="1072" height="1" fill="#C9BEAC"/>',
        f'<rect x="1040" y="64" width="96" height="96" fill="#BD3418"/>',
        f'<text x="1088" y="128" text-anchor="middle" class="score">{int(score)}/5</text>',
    ]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630" role="img" '
        f'aria-label="5판 중 {int(score)}판 맞혔습니다 — {int(w)}×{int(h)} 화면 결과">'
        '<style>'
        'text{font-family:"Noto Serif KR","Pretendard",sans-serif;fill:#1A1714}'
        '.k{font-size:26px;font-weight:700;letter-spacing:.08em;fill:#BD3418}'
        '.big{font-size:72px;font-weight:700}'
        '.mid{font-size:34px}'
        '.sm{font-size:24px;fill:#57504A}'
        '.score{font-size:40px;font-weight:700;fill:#F3EEE4}'
        '</style>'
        '<rect width="1200" height="630" fill="#F3EEE4"/>'
        + "".join(lines) + "</svg>"
    )


def create_app(settings: Settings | None = None, edition: Edition | None = None) -> Flask:
    settings = settings or Settings.from_env()
    bundled = edition or load_edition()
    edition = bundled if edition is not None else load_cached_edition(settings.cache_dir, bundled)
    bundled_fourk = load_fourk()
    fourk_data = load_cached_fourk(settings.cache_dir, bundled_fourk)
    store = {"current": edition, "fourk": fourk_data,
             "facts": FACTS.load_facts(), "official": OFFICIAL.load_official()}

    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
        static_url_path="/static",
    )
    app.config["GENRANK_SETTINGS"] = settings
    app.config["EDITION_STORE"] = store
    app.config["EDITION"] = edition
    app.jinja_env.trim_blocks = True
    app.jinja_env.lstrip_blocks = True

    @app.context_processor
    def inject_globals():
        ed = store["current"]
        today = datetime.now(KST).date()
        return {
            "app_name": APP_NAME,
            "app_tagline": APP_TAGLINE,
            "attribution": ATTRIBUTION,
            "genrank_home": GENRANK_HOME,
            "genrank_contest": GENRANK_CONTEST,
            "genrank_api_docs": GENRANK_API_DOCS,
            "genrank_methodology": GENRANK_METHODOLOGY,
            "rank_disclaimer": RANK_DISCLAIMER,
            "edition": ed,
            "week_start": ed.week_start,
            "week_label": ed.week_label,
            "week_range": ed.week_range,
            "methodology_version": ed.methodology_version,
            "models": ed.models,
            "today": today,
            "today_ko": date_full_ko(today),
            "build_version": BUILD_VERSION,
            "inline_css": _read_css(),
            "demo": request.args.get("demo") if request.args.get("demo") in DEMO_MODES else None,
            "site_url": (request.url_root or "http://localhost:5000/").rstrip("/"),
        }

    def _today() -> date:
        return datetime.now(KST).date()

    def _meta(title: str, description: str, og: str, path: str, jsonld: dict | None = None, **extra):
        return {"title": title, "description": description, "og_image": og,
                "canonical_path": path, "jsonld": jsonld, **extra}

    def _services_view() -> list[dict]:
        return FACTS.service_official_rows(store["official"], (store["fourk"] or {}).get("services") or [])

    def _genrank_url_for_service(name: str) -> str:
        for s in (store["fourk"] or {}).get("services") or []:
            if s.get("name") == name:
                return s.get("genrank_url") or GENRANK_HOME
        return GENRANK_HOME

    # ------------------------------------------------------------------ 홈 (v8.2)
    @app.get("/")
    def home():
        fk = store.get("fourk") or {}
        facts = store.get("facts") or {}
        if not isinstance(fk, dict) or not fk.get("totals") or not fk.get("services"):
            return render_template(
                "home_v8.html", page="home", fatal_error=True, seed="abc123", rounds=[], first=None,
                fact_line=FACTS.fact_sentence(facts, 3) or "", facts=facts, fourk=fk,
                week_rows=[], evidence_url=GENRANK_HOME, example_phone=EXAMPLE_PHONE, example_tv=EXAMPLE_TV,
                scene_alts=SCENE_ALTS, range_from=None, range_to=None, range_weeks=0,
                binomial_pct=F4K.binomial_pct(5, 4), v8_json="{}",
                meta=_meta("지금 4K 측정값을 읽지 못했습니다 — 보이는 만큼만",
                           "GenRank.com API 응답 스냅샷을 읽는 중 문제가 생겼습니다. 잠시 뒤 다시 열어 주세요.",
                           "/static/img/og/og-home.png", "/"))
        k_raw = request.args.get("k")
        seed = F4K.normalize_seed(k_raw) if k_raw else F4K.seed_code(os.urandom(8).hex())
        rounds = F4K.rounds_for_seed(seed)
        for r in rounds:
            r["alt"] = SCENE_ALTS[r["scene"] % len(SCENE_ALTS)]
        first = rounds[0]
        week_rows = _parse_week_rows(fk)
        main_q = fk.get("main_question") or ((fk.get("questions") or [None])[0])
        evidence_url = (main_q or {}).get("genrank_url") or GENRANK_HOME
        rng = fk.get("range") or {}
        fact_line = FACTS.fact_sentence(facts, 3)
        payload = {"seed": seed, "rounds": rounds, "resultBase": "/r",
                   "sceneBase": "/static/scenes/", "roundsN": F4K.ROUNDS}
        title = f"보이는 만큼만 — AI가 권한 4K 요금제, 이 화면에서 4K를 맞힐 수 있는지 다섯 판"
        desc = (f"GenRank.com 영상 스트리밍 질문 7개 × 최근 {rng.get('weeks', 0)}주 AI 답변 {fk['totals'].get('responses', 0)}편 중 "
                f"{fk['totals'].get('hits', 0)}편이 4K를 언급, {fk['totals'].get('feature', 0)}편이 장점으로 들었습니다. "
                f"어떤 화면으로 보는지 묻거나 조건으로 단 답은 {fk['totals'].get('device', 0)}편. 같은 장면을 4K와 1080p로 만들어 "
                f"이 화면 화소에서 다섯 판을 맞혀 보는 도구 — {fact_line}")
        jsonld = {
            "@context": "https://schema.org", "@type": "WebApplication",
            "name": APP_NAME, "alternateName": "보이는 만큼만 — 4K 다섯 판",
            "url": (request.url_root or "http://localhost:5000/").rstrip("/") + "/",
            "applicationCategory": "EntertainmentApplication", "operatingSystem": "Web", "inLanguage": "ko-KR",
            "description": desc,
            "isBasedOn": {"@type": "Dataset", "name": "GenRank.com AI 추천 지수", "url": GENRANK_HOME},
        }
        return render_template(
            "home_v8.html", page="home", fatal_error=False, seed=seed, rounds=rounds, first=first,
            fact_line=fact_line, facts=facts, fourk=fk, week_rows=week_rows, evidence_url=evidence_url,
            example_phone=EXAMPLE_PHONE, example_tv=EXAMPLE_TV, scene_alts=SCENE_ALTS,
            range_from=rng.get("from"), range_to=rng.get("to"), range_weeks=rng.get("weeks", 0),
            binomial_pct=F4K.binomial_pct(5, 4), v8_json=json.dumps(payload, ensure_ascii=False),
            meta=_meta(title, desc, "/static/img/og/og-home.png", "/", jsonld),
        )

    # ------------------------------------------------------------------ 결과 (/r/<score>-<w>x<h>)
    def _parse_result_params(score, w, h):
        try:
            score, w, h = int(score), int(w), int(h)
        except (TypeError, ValueError):
            abort(404)
        if score < 0 or score > F4K.ROUNDS or w < 1 or h < 1 or w > 20000 or h > 20000:
            abort(404)
        return score, w, h

    @app.get("/r/<score>-<int:w>x<int:h>")
    def result(score, w, h):
        score, w, h = _parse_result_params(score, w, h)
        fk = store.get("fourk") or {}
        facts = store.get("facts") or {}
        services = _services_view()
        if not fk.get("services"):
            return render_template(
                "result_v8.html", page="result", empty=True, score=score, w=w, h=h, px=w * h,
                px_pct=0, verdict=F4K.screen_verdict(w * h), services=[], mine_keys=[], mine_sel=[],
                mine_monthly=0, mine_yearly=0, monthly=0, paid_count=0, paid_names=[], odds=F4K.binomial_pct(5, 4),
                fourk=fk, facts=facts, week_rows=[], seed="abc123", tv_url="", qr_url="/qr.svg?data=",
                sms_href="sms:?&body=", card_svg_url=f"/r/{score}-{w}x{h}/card.svg",
                ics_default="/ics/netflix?day=25", fact_line=FACTS.fact_sentence(facts, 3),
                evidence_url=GENRANK_HOME, range_from=None, range_to=None, range_weeks=0,
                cron_last_checked=None, last_checked_week=None,
                meta=_meta(f"5판 중 {score}판 · {w}×{h} 화면 — 아직 측정값이 없습니다 | 보이는 만큼만",
                           f"{w}×{h} 화면 결과 — 지금은 GenRank.com 4K 측정 스냅샷이 비어 있습니다.",
                           f"/r/{score}-{w}x{h}/card.svg", f"/r/{score}-{w}x{h}"))
        keys, sel = _parse_mine(request.args, services)
        mine_monthly = sum(int(s.get("diff") or 0) for s in sel)
        px = w * h
        px_pct = px / F4K.FOURK_PIXELS * 100
        verdict = F4K.screen_verdict(px)
        paid = [s for s in services if int(s.get("diff") or 0) > 0]
        monthly = sum(int(s.get("diff") or 0) for s in paid)
        paid_names = [s["name"] for s in paid]
        seed = F4K.normalize_seed(request.args.get("k")) if request.args.get("k") else F4K.seed_code("default")
        site = (request.url_root or "http://localhost:5000/").rstrip("/")
        tv_url = f"{site}/?k={seed}&dev=tv"
        qr_url = "/qr.svg?data=" + quote(tv_url, safe="")
        share = (f"나는 5판 중 {score}판 맞혔습니다. 이 화면 {w}×{h} = 4K 화소의 {px_pct:.0f}%. "
                 f"4K 요금제 결제 전에 너도 5판: {site}/?k={seed}")
        sms_href = "sms:?&body=" + quote(share, safe="")
        week_rows = _parse_week_rows(fk)
        rng = fk.get("range") or {}
        main_q = fk.get("main_question") or ((fk.get("questions") or [None])[0])
        evidence_url = (main_q or {}).get("genrank_url") or GENRANK_HOME
        title = f"5판 중 {score}판 맞혔습니다 — {w}×{h} 화면 결과 | 보이는 만큼만"
        desc = (f"{w}×{h} 화면 = {px:,}화소(4K 829만의 {px_pct:.0f}%). 다섯 판 중 {score}판 맞혔습니다(찍어도 4판 이상 {F4K.binomial_pct(5, 4)}). "
                f"AI가 4K로 꼽은 서비스 {len(services)}곳 중 {len(paid)}곳 4K 웃돈 합계 월 {monthly:,}원 — 스탠다드로 낮추는 공식 경로, "
                f"결제 전날 .ics, 가족에게 보내기, 결과 그림, TV에서 이어 풀기, 내가 내는 4K 요금제.")
        jsonld = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc,
                  "inLanguage": "ko-KR", "isBasedOn": {"@type": "Dataset", "name": "GenRank.com AI 추천 지수", "url": GENRANK_HOME}}
        return render_template(
            "result_v8.html", page="result", empty=False, score=score, w=w, h=h, px=px, px_pct=px_pct,
            verdict=verdict, services=services, mine_keys=keys, mine_sel=sel, mine_monthly=mine_monthly,
            mine_yearly=mine_monthly * 12, monthly=monthly, paid_count=len(paid), paid_names=paid_names,
            odds=F4K.binomial_pct(5, 4), fourk=fk, facts=facts, week_rows=week_rows, seed=seed,
            tv_url=tv_url, qr_url=qr_url, sms_href=sms_href, card_svg_url=f"/r/{score}-{w}x{h}/card.svg",
            ics_default="/ics/netflix?day=25", fact_line=FACTS.fact_sentence(facts, 3), evidence_url=evidence_url,
            range_from=rng.get("from"), range_to=rng.get("to"), range_weeks=rng.get("weeks", 0),
            cron_last_checked=_cron_last_checked(settings),
            last_checked_week=(_live_check(settings).get("week") if settings.has_key else None),
            meta=_meta(title, desc, f"/r/{score}-{w}x{h}/card.svg", f"/r/{score}-{w}x{h}", jsonld))

    @app.get("/r/<score>-<int:w>x<int:h>/card.svg")
    def result_card(score, w, h):
        score, w, h = _parse_result_params(score, w, h)
        fk = store.get("fourk") or {}
        svg = result_card_svg(score, w, h, services=fk.get("services") or [], weekly=fk.get("weekly") or {},
                              week=fk.get("weekly", {}).get("latest_week") or fk.get("range", {}).get("to") or "",
                              today_ko=date_full_ko(_today()))
        resp = Response(svg, mimetype="image/svg+xml; charset=utf-8")
        resp.headers["Content-Disposition"] = f'inline; filename="boineun-{score}-{w}x{h}.svg"'
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp

    # ------------------------------------------------------------------ .ics (/ics/<service>)
    @app.get("/ics/<path:service>")
    def ics_service(service: str):
        name_to_key = {s.get("name"): s.get("key") for s in _services_view()}
        svc = OFFICIAL.resolve_service(store["official"], service, name_to_key)
        if not svc:
            abort(404)
        try:
            day = max(1, min(31, int(request.args.get("day") or 25)))
        except ValueError:
            day = 25
        fourk_svc = next((s for s in (store["fourk"] or {}).get("services") or [] if s.get("name") == svc.get("name")), None)
        site = (request.url_root or "http://localhost:5000/").rstrip("/")
        body = OFFICIAL.build_service_ics(svc, day, _today(), site, fourk_svc,
                                           checked_date=store["official"].get("checked_date"))
        resp = Response(body, mimetype="text/calendar; charset=utf-8")
        resp.headers["Content-Disposition"] = f'attachment; filename="{svc.get("key") or "service"}-night-before.ics"'
        resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------------ 숨은 사실 (/facts/<n>)
    @app.get("/facts/")
    def facts_index():
        facts = store.get("facts") or {}
        items = []
        for n in ("1", "2", "3", "4", "5"):
            f = (facts.get("facts") or {}).get(n) or {}
            if f:
                items.append({"n": int(n), "sentence": f.get("sentence"),
                              "genrank_url": _genrank_url_for_service("넷플릭스") if n in ("3", "4", "5") else
                              ((f.get("items") or [{}])[0].get("genrank_url") or GENRANK_HOME)})
        return render_template("facts_index.html", page="facts", items=items, facts=facts,
                               meta=_meta("숨은 사실 5개 — 462편 원문과 7곳 고객센터 대조 | 보이는 만큼만",
                                          "GenRank.com 영상 스트리밍 질문 7개 × 9주 AI 답변 462편과 7개 서비스 공식 고객센터 페이지를 대조해 찾은 사실 5가지.",
                                          "/static/img/og/og-facts.png", "/facts/"))

    @app.get("/facts/<int:n>")
    def fact_detail(n: int):
        facts = store.get("facts") or {}
        f = (facts.get("facts") or {}).get(str(n))
        if not f:
            abort(404)
        titles = {1: "시청 기기를 되물은 답", 2: "4K 웃돈 없음 3곳·있음 4곳",
                  3: "고객센터는 휴대폰 4K 불가라 적었는데", 4: "9주 내내 남은 서비스",
                  5: "화질·동시 접속 수 공식 대조"}
        all_facts = []
        for k in ("1", "2", "3", "4", "5"):
            x = (facts.get("facts") or {}).get(k) or {}
            if x:
                all_facts.append({"n": int(k), "sentence": x.get("sentence"), "current": int(k) == n})
        title = f"숨은 사실 #{n} — {titles.get(n, '대조 결과')} | 보이는 만큼만"
        desc = f.get("sentence")
        jsonld = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
                  "inLanguage": "ko-KR", "author": {"@type": "Person", "name": "김권이"}}
        return render_template("fact.html", page="facts", n=n, f=f, all_facts=all_facts, facts=facts,
                               official=store["official"], services=_services_view(),
                               source=(facts.get("source") or {}),
                               meta=_meta(title, desc, f"/static/img/og/og-fact-{n}.png", f"/facts/{n}", jsonld))

    # ------------------------------------------------------------------ 서비스 (/s/, /s/<key>/)
    @app.get("/s/")
    def services_index():
        services = _services_view()
        facts = store.get("facts") or {}
        title = "서비스 7곳 — AI가 4K를 내세운 서비스와 4K 웃돈 | 보이는 만큼만"
        desc = ("GenRank.com 영상 스트리밍 질문 7개 × 9주 AI 답변 462편에서 AI가 4K를 내세운 서비스 7곳의 "
                "4K 요금제·바로 아래 요금제·4K 웃돈(월)과 공식 고객센터의 휴대폰 4K 안내를 대조했습니다.")
        return render_template("services.html", page="services", services=services, facts=facts,
                               fact_line=FACTS.fact_sentence(facts, 3),
                               meta=_meta(title, desc, "/static/img/og/og-services.png", "/s/"))

    @app.get("/s/<path:key>/")
    def service_detail(key: str):
        key = key.strip("/")
        services = _services_view()
        svc = next((s for s in services if s.get("key") == key), None)
        if not svc:
            abort(404)
        facts = store.get("facts") or {}
        title = (f"{svc['name']} 4K 요금제 — AI {svc.get('of_models', 6)}곳 중 {svc.get('models', 0)}곳 4K 언급 · "
                 f"웃돈 월 {int(svc.get('diff') or 0):,}원 | 보이는 만큼만")
        desc = (f"{svc.get('fourk_plan')} {int(svc.get('fourk_price') or 0):,}원 − {svc.get('base_plan')} "
                f"{int(svc.get('base_price') or 0):,}원 = 4K 웃돈 월 {int(svc.get('diff') or 0):,}원. "
                f"공식 고객센터: {svc.get('mobile_4k_label')} — “{(svc.get('mobile_quote') or '')[:70]}”. "
                f"출처: GenRank.com 질문 원문")
        jsonld = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": desc,
                  "inLanguage": "ko-KR"}
        return render_template("service.html", page="services", s=svc, services=services, facts=facts,
                               example_phone=EXAMPLE_PHONE, example_tv=EXAMPLE_TV,
                               meta=_meta(title, desc, f"/static/img/og/og-service-{key}.png", f"/s/{key}/", jsonld))

    # ------------------------------------------------------------------ 주간 (/weekly/)
    @app.get("/weekly/")
    def weekly():
        fk = store.get("fourk") or {}
        facts = store.get("facts") or {}
        week_rows = _parse_week_rows(fk)
        latest = (fk.get("weekly") or {}).get("latest_week")
        title = f"주간 4K 기록 — {latest or week_start} 주차 | 보이는 만큼만"
        desc = ("GenRank.com 영상 스트리밍 질문 7개 × 9주 응답 원문에서 센 4K 언급·서비스별 4K 문장 변화. "
                f"{latest} 주 신규 {', '.join((fk.get('weekly') or {}).get('new_services') or []) or '없음'} · "
                f"빠짐 {', '.join((fk.get('weekly') or {}).get('dropped_services') or []) or '없음'}.")
        return render_template("weekly.html", page="weekly", fourk=fk, week_rows=week_rows, facts=facts,
                               services=_services_view(),
                               cron_last_checked=_cron_last_checked(settings),
                               last_checked_week=(_live_check(settings).get("week") if settings.has_key else None),
                               meta=_meta(title, desc, "/static/img/og/og-weekly.png", "/weekly/"))

    # ------------------------------------------------------------------ 방법 (/how/)
    @app.get("/how/")
    @app.get("/how")
    def how():
        fk = store.get("fourk") or {}
        facts = store.get("facts") or {}
        official = store["official"]
        services = _services_view()
        audit_rows = _read_phone_audit_minutes()
        title = "방법·출처·화면 실측표 — 보이는 만큼만"
        desc = ("보이는 만큼만은 GenRank.com API v2의 영상 스트리밍 질문 7개 × 최근 9주 응답 원문(462편)에서 "
                "4K류 문장을 뽑아 서비스별 4K 요금·웃돈을 대조하고, 같은 장면을 4K와 1080p로 만든 다섯 판으로 "
                "이 화면 화소에서 4K가 보이는지 시험합니다. 화면 실측표·질문 7개·서비스 표·공식 출처·한계.")
        return render_template("how.html", page="how", fourk=fk, facts=facts, official=official,
                               services=services, audit_rows=audit_rows,
                               questions=(fk.get("questions") or []),
                               week_rows=_parse_week_rows(fk),
                               cron_last_checked=_cron_last_checked(settings),
                               last_checked_week=(_live_check(settings).get("week") if settings.has_key else None),
                               meta=_meta(title, desc, "/static/img/og/og-how.png", "/how/"))

    # ------------------------------------------------------------------ API
    @app.get("/qr.svg")
    def qr_svg_route():
        """로컬 QR 코드 SVG — TV에서 이어 풀기(시드를 담은 링크). 외부 서비스 호출 없음."""
        data = (request.args.get("data") or request.args.get("d") or "").strip()
        if not data or len(data.encode("utf-8")) > 106:
            return Response("QR 코드로 담을 주소가 없거나 너무 깁니다 (최대 106바이트).", status=400,
                            mimetype="text/plain; charset=utf-8")
        try:
            svg = qr_svg(data)
        except ValueError as exc:
            return Response(str(exc), status=400, mimetype="text/plain; charset=utf-8")
        resp = Response(svg, mimetype="image/svg+xml; charset=utf-8")
        resp.headers["Cache-Control"] = "public, max-age=86400"
        return resp

    @app.get("/api/fourk")
    def api_fourk():
        """4K 실측 집계 JSON — 9주 totals·서비스 카드·주간 변화."""
        fk = store.get("fourk") or {}
        out = {k: fk.get(k) for k in ("generated_at", "attribution", "slug_set", "range", "totals", "services",
                                      "questions", "main_question", "weekly", "models")}
        out["week_stats"] = [{k: w.get(k) for k in ("week", "questions", "responses", "hits", "mapped", "feature",
                                                      "device", "entity_responses")} for w in (fk.get("week_stats") or [])]
        resp = make_response(jsonify(out))
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp

    @app.get("/api/edition-status")
    def edition_status():
        ed = store["current"]
        out = {
            "edition_week": ed.week_start, "edition_week_label": ed.week_label,
            "edition_generated_at": ed.generated_at, "edition_methodology_version": ed.methodology_version,
            "latest_api_week": None, "stale": False, "source": "snapshot", "live_checked": False,
        }
        if settings.has_key:
            try:
                client = LiveGenRankClient(settings.api_key, settings.api_base,
                                           CacheStore(settings.cache_dir), timeout=settings.timeout)
                runs = client.runs().data
                completed = [r for r in runs.get("runs", [])
                             if r.get("scope") == "national" and r.get("language") in ("ko", None)
                             and r.get("status") == "completed" and r.get("week_start")]
                completed.sort(key=lambda r: r["week_start"], reverse=True)
                if completed:
                    out["latest_api_week"] = completed[0]["week_start"]
                    out["stale"] = completed[0]["week_start"] > ed.week_start
                    out["live_checked"] = True
                    out["source"] = "api"
            except AuthError:
                out["live_error"] = "GenRank.com API 키가 서버에 설정되지 않았거나 만료됐어요."
            except GenRankError as exc:
                out["live_error"] = exc.message
            except Exception:  # noqa: BLE001
                out["live_error"] = "GenRank.com API에 연결하지 못했어요."
        out["last_checked"] = datetime.now(KST).isoformat(timespec="seconds")
        out["last_checked_week"] = out.get("latest_api_week")
        out["snapshot_generated_at"] = ed.generated_at
        out["cron_last_checked"] = _cron_last_checked(settings)
        fk = store.get("fourk") or {}
        ft = fk.get("totals") or {}
        fw = fk.get("weekly") or {}
        out["fourk"] = {
            "weeks": (fk.get("range") or {}).get("weeks", 0),
            "range_from": (fk.get("range") or {}).get("from"), "range_to": (fk.get("range") or {}).get("to"),
            "responses": ft.get("responses", 0), "hits": ft.get("hits", 0),
            "mapped": ft.get("mapped", 0), "feature": ft.get("feature", 0), "device": ft.get("device", 0),
            "services": len(fk.get("services") or []),
            "latest_week": fw.get("latest_week"), "previous_week": fw.get("previous_week"),
            "new_services": fw.get("new_services") or [], "dropped_services": fw.get("dropped_services") or [],
            "latest_counts": fw.get("latest_counts") or {},
        }
        facts = (store.get("facts") or {}).get("facts") or {}
        out["facts"] = {n: (facts.get(n) or {}).get("sentence") for n in ("1", "2", "3", "4", "5") if facts.get(n)}
        out["facts_checked_date"] = (store.get("facts") or {}).get("checked_date")
        out["refresh_policy"] = ("Vercel Cron(0 19 * * * UTC = 매일 04:00 KST)이 /api/cron/weekly-edition을 호출하면 새 측정 주일 때 "
                                 "그 서버 인스턴스 메모리에서 edition·fourk를 다시 계산하고 /tmp 캐시에 씁니다. Vercel 함수 파일시스템은 "
                                 "/tmp만 쓰고 인스턴스·배포 사이에 남지 않으므로, 주차 데이터를 저장소에 영구 반영하는 경로는 "
                                 "docs/weekly.yml.example의 GitHub Actions가 scripts/build_fourk.py를 돌려 data/fourk.json을 커밋하는 것입니다.")
        out["weekly_refresh"] = {"cron_endpoint": "/api/cron/weekly-edition",
                                  "vercel_cron": "0 19 * * * (UTC) = 매일 04:00 KST",
                                  "durable_path": "docs/weekly.yml.example → scripts/build_fourk.py → data/fourk.json 커밋",
                                  "method": "GET /runs 로 최신 완료 주를 보고, 새 주면 같은 API 경로로 다시 받아 갱신"}
        resp = make_response(jsonify(out))
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp

    @app.get("/api/cron/weekly-edition", strict_slashes=False)
    def cron_weekly_edition():
        """Vercel Cron이 매일 04:00 KST(19:00 UTC)에 호출한다.

        GET /runs 로 GenRank.com 최신 완료 주를 확인하고, 저장 스냅샷보다 새 주면 같은 API 경로로 에디션을
        다시 받아 이 인스턴스 메모리(와 /tmp 캐시)에서 새 주로 서빙한다. /tmp는 인스턴스가 바뀌면 사라진다.
        """
        secret = (os.environ.get("CRON_SECRET") or "").strip()
        if secret and request.headers.get("Authorization", "") != f"Bearer {secret}":
            return jsonify({"ok": False, "error": "unauthorized"}), 401
        current = store["current"]
        new_ed, info = refresh_if_newer(settings, current, log=lambda *a: None)
        if info.get("rebuilt") and new_ed is not current:
            store["current"] = new_ed
            try:
                prev_fk = store.get("fourk") or {}
                new_fk = F4K.append_latest_week(prev_fk, new_ed.data,
                                                generated_at=datetime.now(KST).isoformat(timespec="seconds"))
                store["fourk"] = new_fk
                write_cached_fourk(new_fk, Path(settings.cache_dir) / "fourk.json")
                info["fourk_rebuilt"] = True
                info["fourk_week"] = (new_fk.get("weekly") or {}).get("latest_week")
                info["fourk_totals"] = new_fk.get("totals")
            except Exception as exc:  # noqa: BLE001
                info["fourk_error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
        info["ok"] = info.get("action") not in ("error", "api_error", "auth_error")
        info["schedule"] = "0 19 * * * (UTC) = 매일 04:00 KST · 새 측정 주가 올라왔을 때만 다시 받음"
        info["persistence_note"] = "Vercel 함수 파일시스템은 /tmp만 쓰고 인스턴스·배포 사이에 남지 않습니다. 영구 반영은 docs/weekly.yml.example의 GitHub Actions가 scripts/build_fourk.py로 data/fourk.json을 커밋합니다."
        info["cron_schedule_header"] = request.headers.get("x-vercel-cron-schedule")
        info["last_checked"] = info.get("checked_at")
        try:
            cp = Path(settings.cache_dir)
            cp.mkdir(parents=True, exist_ok=True)
            (cp / "cron_status.json").write_text(json.dumps({
                "checked_at": info.get("checked_at"), "action": info.get("action"),
                "latest_api_week": info.get("latest_api_week"), "edition_week": info.get("edition_week"),
                "cron_schedule_header": info.get("cron_schedule_header"),
            }, ensure_ascii=False), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        resp = make_response(jsonify(info))
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/healthz")
    def healthz():
        ed = store["current"]
        fk = store.get("fourk") or {}
        ft = fk.get("totals") or {}
        facts = (store.get("facts") or {}).get("facts") or {}
        return jsonify({"ok": True, "app": APP_NAME, "version": BUILD_VERSION,
                        "week_start": ed.week_start, "entities": len(ed.entities), "questions": len(ed.questions),
                        "fourk_responses": ft.get("responses", 0), "fourk_hits": ft.get("hits", 0),
                        "fourk_feature": ft.get("feature", 0), "fourk_device": ft.get("device", 0),
                        "fourk_services": len(fk.get("services") or []),
                        "facts": {k: (facts.get(k) or {}).get("sentence") for k in ("1", "2", "3", "4", "5") if facts.get(k)}})

    # ------------------------------------------------------------------ 사진 출처
    @app.get("/credits")
    def credits():
        """CREDITS.md — 문제 사진 5장의 촬영·크롭·EXIF 제거를 투명하게 공개한다."""
        try:
            text = (BASE_DIR / "CREDITS.md").read_text(encoding="utf-8")
        except Exception:  # noqa: BLE001
            abort(404)
        return Response(text, mimetype="text/plain; charset=utf-8")

    # ------------------------------------------------------------------ SEO
    @app.get("/robots.txt")
    def robots():
        body = ("User-agent: *\nAllow: /\n\n"
                f"Sitemap: {(request.url_root or 'http://localhost:5000/').rstrip('/')}/sitemap.xml\n")
        return Response(body, mimetype="text/plain; charset=utf-8")

    @app.get("/sitemap.xml")
    def sitemap():
        base = (request.url_root or "http://localhost:5000/").rstrip("/")
        lastmod = (store["current"].generated_date or _today()).isoformat()
        urls = [("/", "1.0", "daily"), ("/how/", "0.5", "monthly"), ("/weekly/", "0.8", "weekly"),
                ("/s/", "0.7", "weekly"), (EXAMPLE_PHONE, "0.6", "weekly"), (EXAMPLE_TV, "0.6", "weekly")]
        urls += [(f"/facts/{n}/", "0.7", "monthly") for n in (1, 2, 3, 4, 5)]
        urls += [(f"/s/{s.get('key')}/", "0.9", "weekly") for s in _services_view() if s.get("key")]
        parts = ['<?xml version="1.0" encoding="UTF-8"?>',
                 '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for path, prio, freq in urls:
            parts.append(f"  <url><loc>{base}{path}</loc><lastmod>{lastmod}</lastmod>"
                         f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>")
        parts.append("</urlset>")
        return Response("\n".join(parts), mimetype="application/xml; charset=utf-8")

    # ------------------------------------------------------------------ 오류
    @app.errorhandler(404)
    def not_found(e):
        return render_template("404.html", page="error",
                               meta=_meta(f"페이지를 찾지 못했습니다 — {APP_NAME}",
                                          "찾는 결과·사실·서비스 주소가 이 사이트에 없습니다. 첫 화면에서 다섯 판을 풀거나 결과 예시로 이동하세요.",
                                          "/static/img/og/og-home.png", request.path)), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template("error.html", page="error",
                               meta=_meta(f"잠시 문제가 생겼습니다 — {APP_NAME}",
                                          "화면을 만드는 중 문제가 생겼습니다. 잠시 뒤 다시 열어 주세요.",
                                          "/static/img/og/og-home.png", request.path)), 500

    @app.template_filter("urlencode")
    def _urlencode(s):
        return quote(str(s), safe="")

    @app.template_filter("won")
    def _won(n):
        try:
            return f"{int(n):,}원"
        except (TypeError, ValueError):
            return "—"

    @app.template_filter("date_ko")
    def _date_ko(d):
        return date_ko(d) if isinstance(d, date) else str(d)

    return app


_APP = None


def get_app() -> Flask:
    """프로세스당 한 번만 앱을 만든다 (Vercel 진입점 api/index.py 와 gunicorn 이 함께 쓴다)."""
    global _APP
    if _APP is None:
        _APP = create_app()
    return _APP


app = get_app() if (BASE_DIR / "data" / "edition.json").is_file() else None

if __name__ == "__main__":
    get_app().run(host="127.0.0.1", port=5000, debug=True)
