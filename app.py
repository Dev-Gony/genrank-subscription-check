"""구독 판결서 — Flask 앱 (서버 렌더링, 모바일 우선).

화면은 모두 첫 HTML에 내용이 들어간다(SSR). 개인 구독표(결제일·요금·결정)는
URL의 `p` 파라미터(또는 브라우저 localStorage)로만 다뤄 서버에 저장하지 않는다.

라우트
  GET /                    결제 전날 밤 — 1인가구 구독 판결서 (도장·사건번호·절감액·.ics·SVG 카드)
  GET /s/                  구독 20종 찾아보기
  GET /s/<key>/            구독 상세 (AI별 언급, 순위 변화, 대안, 질문, 인용 출처)
  GET /c/                  카테고리 목록
  GET /c/<key>/            카테고리 순위·질문·출처
  GET /q/<slug>/           질문별 AI 6곳 답변
  GET /how/                방법·출처·API·개인정보
  GET /calendar.ics        내 구독표 결제일 캘린더(.ics)
  GET /api/edition-status  저장한 스냅샷 주차 + GenRank.com 최신 완료 주차
  GET /sitemap.xml, /robots.txt, /healthz
"""
from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from flask import Flask, Response, abort, jsonify, make_response, redirect, render_template, request, url_for

from genrank.client import AuthError, GenRankError, LiveGenRankClient
from genrank.cache import CacheStore
from genrank.config import (APP_NAME, APP_TAGLINE, ATTRIBUTION, BASE_DIR, CATEGORIES, CATEGORY_BY_KEY,
                            CHECKLIST, GENRANK_API_DOCS, GENRANK_CONTEST, GENRANK_HOME, GENRANK_METHODOLOGY,
                            GROUPS, MODEL_SHORT, OVERLAP_RULES, PRESET_BY_ENTITY, PRESET_BY_KEY, PRESETS,
                            RANK_DISCLAIMER, SEED_PLAN, SUB_CHECKS, Settings)
from genrank.edition import (KST, Edition, build_ics, build_plan_view, date_full_ko, date_ko, decode_plan,
                             delta_label, encode_plan, josa, next_billing_date, pct, seed_plan, trend_svg,
                             verdict_card_svg, verdict_case_no, verdict_equivalents, won)
from genrank.insights import Insights
from genrank.bundles import (AI_WEIGHT_MODES as BUNDLE_AI_MODES, CHECKED as BUNDLE_CHECKED,
                             GENRANK_WEIGHTS as BUNDLE_GENRANK_WEIGHTS, GROUPS as BUNDLE_GROUPS,
                             OPTION_ENTITIES as BUNDLE_OPTION_ENTITIES, OPTIONS as BUNDLE_OPTIONS,
                             OPTION_BY_ID as BUNDLE_OPTION_BY_ID, ROUTE_CAP as BUNDLE_ROUTE_CAP,
                             SERVICES as BUNDLE_SERVICES, SOURCES as BUNDLE_SOURCES,
                             BUNDLE_GENRANK_SOURCES, ai_first as bundle_ai_first,
                             ai_mode_for as bundle_ai_mode_for,
                             bundle_bundle_count, cancel_plan as bundle_cancel_plan, bundle_catalog_rows,
                             compare_modes as bundle_compare_modes,
                             cross_findings as bundle_cross, bundle_friction_rows, bundle_ics,
                             genrank_signals as bundle_genrank_signals,
                             objective_formula as bundle_objective_formula, pair_finding as bundle_pair,
                             receipt_svg as bundle_receipt, solve as bundle_solve)
from genrank.weekly import load_cached_edition, refresh_if_newer
from genrank import homework as HW
from genrank import trips as TRIPS

BUILD_VERSION = "7.3.0"
DATA_PATH = BASE_DIR / "data" / "edition.json"
DEMO_MODES = ("error", "empty", "loading")
SEED_NEEDS = ["netflix", "youtube-premium", "melon", "coupang-wow", "chatgpt-plus"]
BUNDLE_SERVICE_KEYS = {s["key"] for s in BUNDLE_SERVICES}
_LIVE: dict = {"at": None, "week": None, "err": None}


def _parse_needs(args) -> tuple[list[str], bool]:
    """체크박스(need 반복 또는 쉼표 구분)에서 내 구독 목록을 읽는다."""
    raw = args.getlist("need") if hasattr(args, "getlist") else []
    out: list[str] = []
    for r in raw:
        for x in str(r).split(","):
            x = x.strip()
            if x in BUNDLE_SERVICE_KEYS and x not in out:
                out.append(x)
    submitted = args.get("go") == "1" or bool(raw)
    if not submitted:
        return list(SEED_NEEDS), False
    return out, True


def _parse_ai_weight(args) -> int:
    """GenRank 가중치 w(0~100%) — 0=절약 우선, 50=AI 추천 균형, 100=AI 신뢰 우선."""
    try:
        v = int(float(args.get("ai") or 0))
    except (TypeError, ValueError):
        v = 0
    return max(0, min(100, v))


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


def load_edition(path: str | None = None) -> Edition:
    p = path or str(DATA_PATH)
    return Edition(json.loads(open(p, encoding="utf-8").read()))


def _read_css() -> str:
    """첫 HTML 안에 CSS를 인라인한다 — 색·글꼴·여백이 첫 HTML만으로 보이게(디자인 증거 + LCP)."""
    global _CSS_CACHE
    if _CSS_CACHE is None:
        try:
            raw = (BASE_DIR / "static" / "style.css").read_text(encoding="utf-8")
            raw = re.sub(r"/\*.*?\*/", "", raw, flags=re.S)
            raw = "\n".join(line.strip() for line in raw.splitlines() if line.strip())
            _CSS_CACHE = raw
        except Exception:
            _CSS_CACHE = ""
    return _CSS_CACHE


_CSS_CACHE: str | None = None


class _EditionProxy:
    """주간 자동 갱신으로 에디션이 바뀌어도 모든 라우트가 최신 에디션을 쓰도록 감싼다."""

    def __init__(self, store: dict):
        object.__setattr__(self, "_store", store)

    def __getattr__(self, name):
        return getattr(self._store["current"], name)


class _InsightsProxy:
    def __init__(self, store: dict):
        object.__setattr__(self, "_store", store)

    def data(self) -> dict:
        return self._store["insights"].data()


def _suggest_decisions(view: dict, edition: Edition) -> dict:
    """GenRank.com 데이터(언급률·1,000원당 호명·대안)와 내 구독표로 도장 초안을 계산한다."""
    keys = {x["key"] for x in view["rows"] if x.get("key")}
    out: dict = {}
    for it in view["rows"]:
        k = it.get("key")
        if not k or not it.get("has_insight"):
            continue
        rate = it.get("rate") or 0.0
        price = it.get("price") or 0
        per = (rate * 100 * 1000 / price) if price else 0.0
        v, t, why = "keep", None, ""
        if k == "youtube-music" and "youtube-premium" in keys:
            v, why = "cancel", "유튜브 프리미엄에 들어 있는 번들 — 겹침"
        elif k == "coupang-play" and "coupang-wow" in keys:
            v, why = "cancel", "쿠팡 와우에 들어 있는 번들 — 겹침"
        elif per < 0.5:
            v, why = "cancel", f"1,000원당 호명 {per:.2f}%p — 가장 비싼데 AI가 거의 부르지 않음"
        elif rate < 0.30:
            best = None
            for a in it.get("alt_presets") or []:
                ak = a["key"]
                if ak == k or ak in keys:
                    continue
                ar = edition.insight(ak)["matrix"]["rate"] if ak in PRESET_BY_KEY else None
                if ar is not None and ar >= rate + 0.15 and a["price"] < price:
                    if best is None or ar > best[0]:
                        best = (ar, ak, a["name"], a["price"])
            if best:
                v, t = "swap", best[1]
                why = f"AI 호명 {rate * 100:.1f}% → 대안 {best[2]} {best[0] * 100:.1f}% (월 {price - best[3]:,}원 절감)"
            elif rate < 0.20:
                v, why = "cancel", f"AI 6곳 중 {it['mentioned_by']}곳만 부름 (언급률 {rate * 100:.1f}%)"
            else:
                why = f"AI 6곳 중 {it['mentioned_by']}곳이 부름 (언급률 {rate * 100:.1f}%) — 유지"
        else:
            why = f"AI 6곳 중 {it['mentioned_by']}곳이 부름 (언급률 {rate * 100:.1f}%) — 유지"
        out[it["id"]] = {"v": v, "t": t, "why": why,
                         "label": {"keep": "유지", "cancel": "해지", "swap": "갈아타기"}[v]}
    return out


def _next_return(view: dict, today: date) -> dict | None:
    """「다음에 다시 열 날」 — 오늘 이후 가장 가까운 결제 전날 밤. 오늘 결제인 구독은 다음 달 전날 밤으로."""
    rows = view.get("rows") or []
    if not rows:
        return None
    cands = [x for x in rows if x.get("night_dday", 1) >= 0]
    if cands:
        n = min(cands, key=lambda x: (x["night_dday"], -(x.get("price") or 0), x["name"]))
        return {"name": n["name"], "night_label": n["night_label"], "night_dday": n["night_dday"]}
    n = rows[0]
    first_next = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    charge = next_billing_date(first_next, n["day"])
    night = charge - timedelta(days=1)
    return {"name": n["name"], "night_label": f"{date_ko(night)} 밤 10시", "night_dday": (night - today).days}


def _verdict_evidence(view: dict, findings: dict) -> dict:
    """주문(主文) 옆에 바로 보이는 「내 구독표 × GenRank.com」 판결 참고 수치."""
    rows = [x for x in view["rows"] if x.get("has_insight") and x.get("rate") is not None]

    def per(x):
        return (x["rate"] * 100 * 1000 / x["price"]) if x.get("price") else 0.0

    def pack(x) -> dict:
        return {
            "key": x["key"], "name": x["name"], "rate": x["rate"],
            "mentioned_by": x["mentioned_by"], "of_models": x["of_models"],
            "mentions": sum(m["mentions"] for m in (x.get("models") or [])),
            "trials": sum(m["trials"] for m in (x.get("models") or [])),
            "per": per(x), "price": x["price"],
            "genrank_url": x.get("genrank_url"),
        }

    quiet = min(rows, key=per) if rows else None
    loud = max(rows, key=lambda x: x["rate"]) if rows else None
    qf = findings["question_flip"]
    pm = findings["price_map"]
    sk = findings["model_skew"]
    top = sk["items"][0] if sk.get("items") else None
    return {
        "quiet": pack(quiet) if quiet else None,
        "loud": pack(loud) if loud else None,
        "rule_overlaps": [o["title"] for o in view["overlaps"] if o.get("type") == "rule"],
        "flip_wins": qf["total_leader_wins"], "flip_total": qf["total_questions"],
        "ratio": pm["ratio"], "overlap_yearly": findings["overlaps"]["total_yearly"],
        "skew": ({"name": top["name"], "min": top["min"], "max": top["max"], "spread": top["spread_pct"]}
                 if top else None),
    }


def create_app(settings: Settings | None = None, edition: Edition | None = None) -> Flask:
    settings = settings or Settings.from_env()
    bundled = edition or load_edition()
    edition = bundled if edition is not None else load_cached_edition(settings.cache_dir, bundled)
    store = {"current": edition, "insights": Insights(edition), "hw_key": None, "hw": None}
    edition = _EditionProxy(store)
    insights = _InsightsProxy(store)
    # v7.3 「다녀오기 시계」 — 값이 달랐던 12건의 실측 기록 (data/trips.json, 2026-12-24)
    trips_list = TRIPS.load()
    trip_index = TRIPS.by_card(trips_list)
    trip_totals = TRIPS.totals(trips_list)

    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
        static_url_path="/static",
    )
    app.config["GENRANK_SETTINGS"] = settings
    app.config["EDITION"] = edition
    app.config["EDITION_STORE"] = store
    app.jinja_env.trim_blocks = True
    app.jinja_env.lstrip_blocks = True

    # -- Jinja 필터·전역 ------------------------------------------------------
    app.jinja_env.filters["won"] = won
    app.jinja_env.filters["pct"] = lambda x, d=0: pct(x, d)
    app.jinja_env.filters["date_ko"] = date_ko
    app.jinja_env.filters["delta"] = delta_label
    app.jinja_env.globals["trend_svg"] = trend_svg
    app.jinja_env.globals["eul"] = lambda w: josa(w, "eul")
    app.jinja_env.globals["eun"] = lambda w: josa(w, "eun")
    app.jinja_env.globals["iga"] = lambda w: josa(w, "i")
    app.jinja_env.globals["gwa"] = lambda w: josa(w, "gwa")
    app.jinja_env.globals["trip_line"] = TRIPS.trip_line
    app.jinja_env.globals["trip_sample"] = TRIPS.sample_line
    app.jinja_env.globals["ai_sentence"] = TRIPS.ai_sentence

    @app.context_processor
    def inject_globals():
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
            "edition": edition,
            "week_start": edition.week_start,
            "week_label": edition.week_label,
            "week_range": edition.week_range,
            "methodology_version": edition.methodology_version,
            "models": edition.models,
            "today": today,
            "today_ko": date_full_ko(today),
            "groups": GROUPS,
            "presets": PRESETS,
            "checklist": CHECKLIST,
            "sub_checks": SUB_CHECKS,
            "build_version": BUILD_VERSION,
            "inline_css": _read_css(),
            "trip_index": trip_index,
            "trip_totals": trip_totals,
            "demo": request.args.get("demo") if request.args.get("demo") in DEMO_MODES else None,
            "site_url": (request.url_root or "http://localhost:5000/").rstrip("/"),
        }

    def _today() -> date:
        return datetime.now(KST).date()

    def _hw() -> dict:
        """현재 에디션에서 「다녀왔습니다」 수치·카드를 계산한다 (에디션이 바뀌면 다시 계산)."""
        cur = store["current"]
        key = (cur.week_start, cur.generated_at)
        if store.get("hw_key") != key or store.get("hw") is None:
            store["hw"] = HW.build_homework(cur)
            store["hw_key"] = key
        return store["hw"]

    def _next_night(day: int):
        today = _today()
        charge = next_billing_date(today, day)
        night = charge - timedelta(days=1)
        if night < today:
            nxt = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
            charge = next_billing_date(nxt, day)
            night = charge - timedelta(days=1)
        return {"charge": date_ko(charge), "night": date_ko(night) + " 밤 10시",
                "dday": (night - today).days, "short": date_ko(night)}

    def _plan_from_request() -> tuple[dict, bool]:
        token = request.args.get("p")
        plan = decode_plan(token)
        if plan is None:
            return seed_plan(), True
        return plan, False

    def _client_data(plan: dict, is_seed: bool, keys: list[str] | None = None) -> dict:
        keys = keys or [p["key"] for p in PRESETS]
        presets_data = {}
        for k in keys:
            ins = edition.insight(k)
            presets_data[k] = {
                "key": k, "name": ins["name"], "price": ins["price"], "day": PRESET_BY_KEY[k]["day"],
                "group": ins["group"], "category_key": ins["primary"]["key"],
                "category_name": ins["primary"]["name"],
                "rank": ins["primary"]["rank"], "total": ins["primary"]["total"], "delta": ins["primary"]["delta"],
                "rate": ins["matrix"]["rate"], "mentioned_by": ins["matrix"]["mentioned_by"],
                "of_models": ins["matrix"]["of_models"],
                "mentions": ins["matrix"]["total_mentions"], "trials": ins["matrix"]["total_trials"],
                "models": [{"short": m["short"], "mentions": m["mentions"], "trials": m["trials"], "pct": m["pct"]}
                           for m in ins["matrix"]["models"]],
                "alt_presets": [{"key": a["preset_key"], "name": a["name"], "price": PRESET_BY_KEY[a["preset_key"]]["price"]}
                                for a in ins["alt_presets"]],
                "url": f"/s/{k}/",
                "genrank_url": ins["genrank_url"],
                "category_url": ins["primary"]["genrank_url"],
                "category_page_url": ins["primary"]["page_url"],
                "price_note": ins.get("price_note"),
            }
        return {
            "week_start": edition.week_start, "week_label": edition.week_label,
            "attribution": ATTRIBUTION, "seed": is_seed, "today": _today().isoformat(),
            "today_label": date_full_ko(_today()) + " 밤",
            "equivalents": {"rent_monthly": 600000, "flight_fare": 120000},
            "overlap_rules": [{"keys": r["keys"], "title": r["title"]} for r in OVERLAP_RULES],
            "presets": presets_data, "plan": plan,
            "checklist": CHECKLIST, "sub_checks": SUB_CHECKS,
        }

    def _meta(title: str, description: str, og: str, path: str, jsonld: dict | None = None, **extra):
        return {
            "title": title, "description": description,
            "og_image": f"/static/img/og/{og}", "canonical_path": path, "jsonld": jsonld, **extra,
        }

    # ------------------------------------------------------------------ 홈 (v7: 다녀왔습니다)
    @app.get("/")
    def home():
        today = _today()
        try:
            hw = _hw()
        except Exception:  # noqa: BLE001 — 응답을 만들지 못해도 화면에는 한국어 안내를 보여 준다
            return render_template(
                "home_v7.html", page="home", fatal_error=True, hw=None, hero=None, deck=[],
                diff_cards=[], needs=[], submitted=False, summ=None, next_night=_next_night(25),
                ics_url="/homework.ics?day=25", share_line="", picker_groups=[], day=25,
                response_rows=[], sandbox_cards=[], deck_json="[]", checked_day=BUNDLE_CHECKED,
                sources=BUNDLE_SOURCES, last_checked=None, last_checked_week=None,
                cron_last_checked=None, picker_count=len(BUNDLE_SERVICES), facts_new=[], hero_trip=None,
                meta=_meta("지금 숙제 카드를 만들지 못했습니다 — 다녀왔습니다",
                           "GenRank.com API 응답이 오지 않아 저장된 스냅샷으로 다시 시도합니다.",
                           "og-home.png", "/"))
        needs, submitted = _parse_needs(request.args)
        try:
            day = max(1, min(31, int(request.args.get("day") or 25)))
        except ValueError:
            day = 25
        cards = hw["cards"]
        idx = {c["id"]: c for c in cards}
        hero = idx.get(request.args.get("card") or "") or hw["hero"]
        deck = hw["diff_cards"] + [c for c in hw["request_cards"]][:24]
        # deck에서 hero를 맨 앞으로 (카드가 없으면 빈 덱)
        deck = ([hero] + [c for c in deck if c["id"] != hero["id"]]) if hero else []
        summ = HW.summary_for_services(hw, needs) if submitted else {"needs": [], "cards": [], "diff": [], "request": [], "ok": [], "total": 0, "diff_count": 0, "request_count": 0, "max_diff": 0}
        next_night = _next_night(day)
        ics_qs = "&".join(f"need={quote(k, safe='')}" for k in needs) + (f"&day={day}" if needs else f"day={day}")
        ics_url = "/homework.ics?" + ics_qs
        share = HW.share_line(hw, summ)
        picker_groups = []
        for g in BUNDLE_GROUPS:
            items = []
            for svc in BUNDLE_SERVICES:
                if svc["group"] != g["key"]:
                    continue
                tiers = {t[0]: t for t in svc["tiers"]}
                dft = tiers[svc["default"]]
                items.append({"key": svc["key"], "name": svc["name"], "checked": svc["key"] in needs,
                              "price_label": f"{dft[1]} {dft[2]:,}원",
                              "diff_count": sum(1 for c in hw["diff_cards"] if c["service_key"] == svc["key"]),
                              "request_count": sum(1 for c in hw["request_cards"] if c["service_key"] == svc["key"])})
            picker_groups.append({"key": g["key"], "name": g["name"], "items": items})
        picker_count = sum(len(g["items"]) for g in picker_groups)  # 20 — 실제 목록(체크박스) 수
        # v7.3 — 새 사실 줄 2개 (기존 세 줄 위에 붙는다). 숫자는 trips.py 합계·homework.py 계산값 그대로.
        facts_new = []
        tt = trip_totals
        if tt.get("count"):
            diff_slug_counts: dict[str, int] = {}
            for c in hw["diff_cards"]:
                diff_slug_counts[c["slug"]] = diff_slug_counts.get(c["slug"], 0) + 1
            diff_top = sorted(diff_slug_counts, key=lambda s_: (-diff_slug_counts[s_], s_))[:1]
            diff_links = []
            for i_, s_ in enumerate(diff_top):
                diff_links.append({"url": edition.question_url(s_), "label": "이 답이 나온 질문"})
            facts_new.append({
                "kind": "trips",
                "text": (f"값이 달랐던 {tt['count']}건을 다녀오는 데 {TRIPS.duration_label(tt['total_seconds'])}, "
                         f"{tt['total_taps']}번을 눌렀습니다. AI는 이 일을 '확인하세요' 한마디로 넘겼습니다."),
                "links": diff_links, "week": hw["week_start"],
            })
        req_slug_counts: dict[str, int] = {}
        seen_req: set = set()
        for c in hw["request_cards"]:
            k_ = (c["slug"], c["model_id"])
            if k_ in seen_req:
                continue
            seen_req.add(k_)
            req_slug_counts[c["slug"]] = req_slug_counts.get(c["slug"], 0) + 1
        req_top = sorted(req_slug_counts, key=lambda s_: (-req_slug_counts[s_], s_))[:1]
        req_links = []
        for i_, s_ in enumerate(req_top):
            req_links.append({"url": edition.question_url(s_), "label": "이 답이 나온 질문"})
        facts_new.append({
            "kind": "destination",
            "text": (f"확인을 넘긴 {hw['request']['responses']}편 중 어디서 확인하는지 주소나 메뉴 경로까지 적은 답은 "
                     f"{hw['facts']['request_with_destination']}편입니다."),
            "links": req_links, "week": hw["week_start"],
        })
        # 첫 HTML에 GenRank.com 상세 링크를 넉넉히 — 질문 29 × AI 6곳 응답 목록(174개)
        response_rows = []
        for slug, q in edition.questions.items():
            m = edition.models
            entry = {"slug": slug, "text": q.get("text"), "genrank_url": edition.question_url(slug),
                     "local_url": f"/q/{slug}/", "models": []}
            for s_ in m:
                entry["models"].append({"short": s_.get("short") or s_.get("name"),
                                        "genrank_url": edition.question_url(slug),
                                        "local_url": f"/q/{slug}/"})
            response_rows.append(entry)
        last = _live_check(settings)
        cron_last = _cron_last_checked(settings)
        diff_cards = hw["diff_cards"]
        title = (f"다녀왔습니다 — AI가 '직접 확인하세요'라고 떠넘긴 {hw['request']['responses']}편, "
                 f"대신 확인하고 왔습니다 (공식가와 다른 가격 {hw['prices']['diff']}건)")
        desc = (f"GenRank.com {edition.week_start} 주차 구독 관련 {hw['total_responses']}답변에서 AI가 '확인하세요·참고하세요·"
                f"공식 홈페이지'라고 떠넘긴 문장 {hw['request']['sentences']}개를 찾아 공식 요금표와 대조했습니다. "
                f"공식가와 다른 가격 {hw['prices']['diff']}건(쿠팡 와우 4,990원 vs 7,890원 등), "
                f"가장 자주 확인을 요구한 AI는 {hw['request']['top_model']['short']} {hw['request']['top_model']['responses']}편. "
                f"내 구독만 골라 이번 주 숙제·결제 전날 .ics 알림·한 줄 공유 카드를 받습니다. 출처: GenRank.com")
        jsonld = {
            "@context": "https://schema.org", "@type": "WebApplication",
            "name": APP_NAME, "alternateName": "다녀왔습니다 — AI 확인 요청 대신 확인 리포트",
            "url": request.url_root.rstrip("/") + "/",
            "applicationCategory": "UtilitiesApplication", "operatingSystem": "Web",
            "inLanguage": "ko-KR", "description": desc,
            "isBasedOn": {"@type": "Dataset", "name": "GenRank.com AI 추천 지수", "url": GENRANK_HOME},
        }
        sandbox = [c for c in hw["request_cards"] if c["service_key"]][:18]
        deck_fields = ("id", "quote", "service_name", "service_key", "said_label", "actual_text", "actual_label",
                       "diff_label", "stamp_headline", "stamp_detail", "verdict", "verdict_class", "severity",
                       "model_short", "question", "genrank_url", "local_url", "card_url", "note", "request_kind",
                       "occurrences", "checked", "cancel_where", "cancel_path", "cancel_clicks", "cancel_trap")
        deck_json = json.dumps([
            {**{k: c.get(k) for k in deck_fields}, "source": c.get("source"),
             "trip_line": TRIPS.trip_line(trip_index.get(c["id"])),
             "trip_note": (trip_index.get(c["id"]) or {}).get("note", ""),
             "trip_seconds": (trip_index.get(c["id"]) or {}).get("seconds", 0),
             "ai_sentence": TRIPS.ai_sentence(c) if c.get("kind") == "diff" else ""}
            for c in deck
        ], ensure_ascii=False)
        hero_trip = trip_index.get(hero["id"]) if hero else None
        return render_template(
            "home_v7.html", page="home", hw=hw, hero=hero, deck=deck, diff_cards=diff_cards,
            deck_json=deck_json, fatal_error=False,
            needs=needs, submitted=submitted, summ=summ, next_night=next_night, ics_url=ics_url,
            share_line=share, picker_groups=picker_groups, picker_count=picker_count, day=day,
            facts_new=facts_new, hero_trip=hero_trip,
            response_rows=response_rows, sandbox_cards=sandbox,
            checked_day=BUNDLE_CHECKED, sources=BUNDLE_SOURCES,
            last_checked=(last.get("at").isoformat(timespec="seconds") if last.get("at") else None),
            last_checked_week=last.get("week"), cron_last_checked=cron_last,
            meta=_meta(title, desc, "og-home.png", "/", jsonld),
        )

    @app.get("/cards/")
    def cards_index():
        hw = _hw()
        try:
            page = max(1, int(request.args.get("page") or 1))
        except ValueError:
            page = 1
        kind = request.args.get("kind") or "all"
        if kind == "diff":
            rows = hw["diff_cards"]
        elif kind == "request":
            rows = hw["request_cards"]
        elif kind == "ok":
            rows = hw["ok_cards"]
        else:
            rows = hw["diff_cards"] + hw["request_cards"] + hw["ok_cards"]
        size = 40
        pages = max(1, (len(rows) + size - 1) // size)
        page = min(page, pages)
        shown = rows[(page - 1) * size: page * size]
        title = f"숙제 카드 {len(hw['cards'])}장 — AI가 확인하라고 한 것 전부 | {APP_NAME}"
        desc = (f"GenRank.com {hw['week_start']} 주차 구독 답변 {hw['total_responses']}편에서 뽑은 숙제 카드 {len(hw['cards'])}장. "
                f"공식가와 다른 가격 {hw['prices']['diff']}건, 확인 요청 {hw['request']['sentences']}문장, 맞음 {len(hw['ok_cards'])}묶음.")
        return render_template("cards.html", page="cards", hw=hw, rows=shown, kind=kind,
                               page_no=page, pages=pages, total=len(rows),
                               meta=_meta(title, desc, "og-cards.png", "/cards/"))

    @app.get("/card/<cid>/")
    def card_detail(cid: str):
        hw = _hw()
        idx = {c["id"]: c for c in hw["cards"]}
        card = idx.get(cid.strip("/"))
        if not card:
            abort(404)
        order = [c["id"] for c in (hw["diff_cards"] + hw["request_cards"] + hw["ok_cards"])]
        i = order.index(card["id"])
        prev_c = idx.get(order[i - 1]) if i > 0 else None
        next_c = idx.get(order[i + 1]) if i + 1 < len(order) else None
        title = f"{card['service_name'] or '숙제'} — {card['stamp_headline']} · {card['stamp_detail']} | {APP_NAME}"
        desc = f"AI 원문: “{card['quote'][:90]}” → {card['stamp_detail']} ({card['model_short']} · {card['question']}). 공식 출처와 확인일: {card['source']['name']} ({card['checked']})."
        jsonld = {"@context": "https://schema.org", "@type": "Article", "headline": title,
                  "description": desc, "inLanguage": "ko-KR",
                  "author": {"@type": "Person", "name": "김권이"}}
        og = f"og-card-{card['id']}.png" if card["kind"] == "diff" else "og-card.png"
        return render_template("card.html", page="cards", card=card, hw=hw, prev_c=prev_c, next_c=next_c,
                               meta=_meta(title, desc, og, f"/card/{card['id']}/", jsonld))

    @app.get("/weekly/")
    def weekly():
        hw = _hw()
        last = _live_check(settings)
        cron_last = _cron_last_checked(settings)
        title = f"이번 주 다녀온 기록 — {hw['week_start']} 주차 | {APP_NAME}"
        desc = (f"GenRank.com {hw['week_start']} 주차 숙제 기록: 확인 요청 {hw['request']['responses']}편({hw['request']['sentences']}문장), "
                f"공식가와 다른 가격 {hw['prices']['diff']}건, 맞음 {hw['prices']['match']}건, 확인 불가 {hw['prices']['unknown']}건, "
                f"해지 경로 안내 {hw['cancel_path']['responses']}편. 매일 04:00 KST Vercel Cron이 새 주차를 확인합니다.")
        return render_template("weekly.html", page="weekly", hw=hw,
                               last_checked=(last.get("at").isoformat(timespec="seconds") if last.get("at") else None),
                               last_checked_week=last.get("week"), cron_last_checked=cron_last,
                               checked_day=BUNDLE_CHECKED,
                               meta=_meta(title, desc, "og-weekly.png", "/weekly/"))

    @app.get("/homework.ics")
    def homework_ics():
        hw = _hw()
        needs, _ = _parse_needs(request.args)
        try:
            day = max(1, min(31, int(request.args.get("day") or 25)))
        except ValueError:
            day = 25
        site_url = (request.url_root or "http://localhost:5000/").rstrip("/")
        body = HW.build_homework_ics(hw, needs or list(SEED_NEEDS), day, _today(), site_url)
        resp = Response(body, mimetype="text/calendar; charset=utf-8")
        resp.headers["Content-Disposition"] = 'attachment; filename="danyeowatseumnida-homework.ics"'
        resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------------ v6 번들 계산기 (이전 화면 유지)
    @app.get("/bundle")
    def bundle_home():
        today = _today()
        needs, submitted = _parse_needs(request.args)
        ads_allowed = request.args.get("ads") == "1"
        allow_contract = request.args.get("nocon") != "1"
        uplus_vip = request.args.get("vip") == "1"
        ai_weight = _parse_ai_weight(request.args)
        try:
            day = max(1, min(31, int(request.args.get("day") or 25)))
        except ValueError:
            day = 25
        # v6: GenRank.com API 응답(mention_rate·per_1000won·model_consensus·rank_delta)을
        #     DP 목적함수에 직접 넣는다 — w=0이면 순수 최저가, w>0이면 조합이 바뀔 수 있다.
        signals = bundle_genrank_signals(edition)
        sol = bundle_solve(needs, ads_allowed=ads_allowed, allow_contract=allow_contract,
                           uplus_vip=uplus_vip, genrank=signals, ai_weight=ai_weight / 100.0)
        modes = bundle_compare_modes(needs, ads_allowed=ads_allowed, allow_contract=allow_contract,
                                     uplus_vip=uplus_vip, genrank=signals)
        ai_mode = bundle_ai_mode_for(ai_weight)
        formula = bundle_objective_formula(signals)
        ai = bundle_ai_first(edition, needs, ads_allowed=ads_allowed, allow_contract=allow_contract, uplus_vip=uplus_vip)
        for item in ai["items"]:
            item["in_my_bundle"] = any(item["need"] in o["covers"] for o in sol["chosen"])
        cross = bundle_cross(edition)
        plan_rows = bundle_cancel_plan(sol)
        head_pair = bundle_pair(edition, ["netflix", "youtube-premium"], ads_allowed=False)
        head_pair_ad = bundle_pair(edition, ["netflix", "youtube-premium"], ads_allowed=True)
        case_no = verdict_case_no({"s": [{"k": k, "p": 0, "d": day, "v": ""} for k in needs],
                                   "c": [], "n": {}, "q": {}}, today) if needs else "—"
        receipt = bundle_receipt(sol, ai, today_label=date_full_ko(today) + " 밤", week_start=edition.week_start,
                                 week_label=edition.week_label, case_no=case_no)
        charge = next_billing_date(today, day)
        night = charge - timedelta(days=1)
        if night < today:
            nxt = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
            charge = next_billing_date(nxt, day)
            night = charge - timedelta(days=1)
        next_night = {"charge": date_ko(charge), "night": date_ko(night) + " 밤 10시",
                      "dday": (night - today).days}
        qs = []
        for k in needs:
            qs.append(("need", k))
        if ads_allowed:
            qs.append(("ads", "1"))
        if not allow_contract:
            qs.append(("nocon", "1"))
        if uplus_vip:
            qs.append(("vip", "1"))
        if ai_weight:
            qs.append(("ai", str(ai_weight)))
        qs.append(("day", str(day)))
        ics_qs = "&".join(f"{k}={quote(str(v), safe='')}" for k, v in qs)
        svg_qs = ics_qs

        def _mode_url(w_pct: int) -> str:
            parts = [("go", "1")] + [("need", k) for k in needs]
            if ads_allowed:
                parts.append(("ads", "1"))
            if not allow_contract:
                parts.append(("nocon", "1"))
            if uplus_vip:
                parts.append(("vip", "1"))
            parts.append(("day", str(day)))
            if w_pct:
                parts.append(("ai", str(w_pct)))
            return "/?" + "&".join(f"{k}={quote(str(v), safe='')}" for k, v in parts) + "#ai-optimizer"
        mode_links = [{"w": m["w"], "label": m["label"], "desc": m["desc"],
                       "url": _mode_url(m["w"]), "on": m["w"] == ai_weight}
                      for m in BUNDLE_AI_MODES]

        picker_groups = []
        for g in BUNDLE_GROUPS:
            items = []
            for svc in BUNDLE_SERVICES:
                if svc["group"] != g["key"]:
                    continue
                ins = edition.insight(svc["genrank"]) if svc.get("genrank") in PRESET_BY_KEY else None
                tiers = {t[0]: t for t in svc["tiers"]}
                dft = tiers[svc["default"]]
                items.append({
                    "key": svc["key"], "name": svc["name"], "checked": svc["key"] in needs,
                    "price": dft[2], "price_label": f"{dft[1]} {dft[2]:,}원",
                    "rate": ins["matrix"]["rate"] if ins else None,
                    "rank": ins["primary"]["rank"] if ins else None,
                    "mentioned_by": ins["matrix"]["mentioned_by"] if ins else None,
                })
            picker_groups.append({"key": g["key"], "name": g["name"], "items": items})

        last = _live_check(settings)
        cron_last = _cron_last_checked(settings)
        title = "구독 번들 재조합 — 결제 전날 밤, 내 구독 최저가 번들·해지 순서표"
        desc = (f"쓰는 구독을 고르면 한국 공식 번들 요금제 {bundle_bundle_count()}종(네이버 멤버십 업그레이드·"
                f"유독 더블 스트리밍·티빙×웨이브·디즈니+ 티빙 웨이브·쿠팡 와우·Apple One 등, 2026-12-22 공식 확인)과 "
                f"GenRank.com {edition.week_start} 주차 AI 6곳 데이터를 교차해 최저가 번들 조합·아끼는 돈·"
                f"해지 순서(클릭 수)·.ics를 즉석 계산합니다. 넷플릭스 스탠다드+유튜브 프리미엄 28,400원 → "
                f"유독 더블 스트리밍 24,400원. 고른 선택은 브라우저에 저장되어 결제 전날 밤(다음에 다시 열 날)에 그대로 이어집니다. 출처: GenRank.com")
        jsonld = {
            "@context": "https://schema.org", "@type": "WebApplication",
            "name": APP_NAME, "alternateName": "결제 전날 밤 · 구독 번들 재조합",
            "url": request.url_root.rstrip("/") + "/",
            "applicationCategory": "FinanceApplication", "operatingSystem": "Web",
            "inLanguage": "ko-KR", "description": desc,
            "isBasedOn": {"@type": "Dataset", "name": "GenRank.com AI 추천 지수", "url": GENRANK_HOME},
        }
        friction_rows = bundle_friction_rows()
        option_sources = {o["id"]: [BUNDLE_SOURCES[x] for x in o["src"] if x in BUNDLE_SOURCES]
                          for o in BUNDLE_OPTIONS}
        return render_template(
            "home.html", page="bundle", needs=needs, submitted=submitted, ads_allowed=ads_allowed,
            allow_contract=allow_contract, uplus_vip=uplus_vip, day=day, sol=sol, ai=ai, cross=cross,
            plan_rows=plan_rows, head_pair=head_pair, head_pair_ad=head_pair_ad, case_no=case_no,
            receipt_svg=receipt, picker_groups=picker_groups, findings=insights.data(),
            bundle_catalog=bundle_catalog_rows(), friction=friction_rows,
            friction_by_key={r["key"]: r for r in friction_rows}, option_sources=option_sources,
            option_by_id=BUNDLE_OPTION_BY_ID,
            ics_url="/bundle.ics?" + ics_qs, svg_url="/bundle.svg?" + ics_qs, next_night=next_night,
            sources=BUNDLE_SOURCES, checked_day=BUNDLE_CHECKED, genrank_sources=BUNDLE_GENRANK_SOURCES,
            last_checked=(last.get("at").isoformat(timespec="seconds") if last.get("at") else None),
            last_checked_week=last.get("week"), last_checked_error=last.get("err"),
            cron_last_checked=cron_last,
            ai_weight=ai_weight, ai_mode=ai_mode, mode_links=mode_links, ai_modes=modes,
            formula=formula, genrank_weights=BUNDLE_GENRANK_WEIGHTS, route_cap=BUNDLE_ROUTE_CAP,
            per1000_max=signals["per1000_max"], option_entities=BUNDLE_OPTION_ENTITIES,
            meta=_meta(title, desc, "og-home.png", "/bundle", jsonld),
        )

    @app.get("/bundle.svg")
    def bundle_svg():
        today = _today()
        needs, _ = _parse_needs(request.args)
        ads_allowed = request.args.get("ads") == "1"
        allow_contract = request.args.get("nocon") != "1"
        uplus_vip = request.args.get("vip") == "1"
        signals = bundle_genrank_signals(edition)
        sol = bundle_solve(needs, ads_allowed=ads_allowed, allow_contract=allow_contract, uplus_vip=uplus_vip,
                           genrank=signals, ai_weight=_parse_ai_weight(request.args) / 100.0)
        ai = bundle_ai_first(edition, needs, ads_allowed=ads_allowed, allow_contract=allow_contract, uplus_vip=uplus_vip)
        svg = bundle_receipt(sol, ai, today_label=date_full_ko(today) + " 밤", week_start=edition.week_start,
                             week_label=edition.week_label)
        resp = Response(svg, mimetype="image/svg+xml; charset=utf-8")
        resp.headers["Content-Disposition"] = 'attachment; filename="gudok-bundle-receipt.svg"'
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/bundle.ics")
    def bundle_calendar():
        today = _today()
        needs, _ = _parse_needs(request.args)
        ads_allowed = request.args.get("ads") == "1"
        allow_contract = request.args.get("nocon") != "1"
        uplus_vip = request.args.get("vip") == "1"
        try:
            day = max(1, min(31, int(request.args.get("day") or 25)))
        except ValueError:
            day = 25
        signals = bundle_genrank_signals(edition)
        sol = bundle_solve(needs, ads_allowed=ads_allowed, allow_contract=allow_contract, uplus_vip=uplus_vip,
                           genrank=signals, ai_weight=_parse_ai_weight(request.args) / 100.0)
        rows = bundle_cancel_plan(sol)
        site_url = (request.url_root or "http://localhost:5000/").rstrip("/")
        body = bundle_ics(rows, site_url, today, day)
        resp = Response(body, mimetype="text/calendar; charset=utf-8")
        resp.headers["Content-Disposition"] = 'attachment; filename="gudok-bundle-dday.ics"'
        resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------------ 구독
    @app.get("/s/")
    def subs_index():
        cards = edition.all_presets_summary()
        # v7.3 — 구독 수를 20으로 통일: GenRank.com 지수 16종 + 공식 요금표만 있는 4종
        extra_rows = []
        for svc in BUNDLE_SERVICES:
            if svc["key"] in PRESET_BY_KEY or svc.get("genrank") in PRESET_BY_KEY:
                continue
            tiers = {t[0]: t for t in svc["tiers"]}
            dft = tiers[svc["default"]]
            extra_rows.append({"key": svc["key"], "name": svc["name"], "group": svc["group"],
                               "price": dft[2], "price_label": f"{dft[1]} {dft[2]:,}원"})
        title = f"구독 서비스 20종 — AI 6곳 언급률과 공식 요금 | {APP_NAME}"
        desc = ("넷플릭스·유튜브 프리미엄·티빙·멜론·쿠팡 와우·ChatGPT Plus 등 20개 구독 서비스의 "
                f"공식 요금과 GenRank.com 이번 주({edition.week_start}) 측정에서 AI 6곳의 답변에 얼마나 자주 나왔는지 한 눈에.")
        return render_template("subs_index.html", page="subs", cards=cards, extra_rows=extra_rows, groups=GROUPS,
                               meta=_meta(title, desc, "og-subs-index.png", "/s/"))

    @app.get("/s/<path:key>/")
    def sub_detail(key: str):
        key = key.strip("/")
        if key not in PRESET_BY_KEY:
            p_by_entity = PRESET_BY_ENTITY.get(key)
            if p_by_entity:
                return redirect(url_for("sub_detail", key=p_by_entity["key"]), code=301)
            abort(404)
        ins = edition.insight(key)
        plan, is_seed = _plan_from_request()
        view = build_plan_view(edition, plan, _today())
        # 주소에 구독표(?p=)가 없을 때는 예시 구독표를 내 구독표인 척 보여 주지 않는다 (app.js가 localStorage에서 채운다)
        my_item = None if is_seed else next((x for x in view["rows"] if x["key"] == key), None)
        preset = PRESET_BY_KEY[key]
        p = ins["primary"]
        rank_txt = f"{p['name']} {p['rank']}위" if p["rank"] else p["name"]
        title = f"{ins['name']} 구독 판결 — {rank_txt} · AI 6곳 중 {ins['matrix']['mentioned_by']}곳 언급 | {APP_NAME}"
        desc = (f"{josa(ins['name'], 'eul')} 지금 끊을지 보기 전에: GenRank.com {edition.week_start} 주차 측정에서 "
                f"AI 6곳 중 {ins['matrix']['mentioned_by']}곳이 최근 4주 답변에 넣었습니다(언급률 {pct(ins['matrix']['rate'])}). "
                f"함께 불린 대안: {', '.join(a['name'] for a in ins['alt_presets'][:3]) or '—'}.")
        jsonld = {
            "@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{
                "@type": "Question",
                "name": f"{ins['name']}은 AI 6곳의 답변에 얼마나 자주 나오나요?",
                "acceptedAnswer": {"@type": "Answer",
                                   "text": f"GenRank.com {edition.week_start} 주차 측정 기준, {josa(ins['name'], 'eun')} "
                                           f"{p['name']} 카테고리 {p['rank']}위이고 AI 6곳 중 {ins['matrix']['mentioned_by']}곳이 "
                                           f"최근 4주 답변에 넣었습니다. 전체 언급률은 {pct(ins['matrix']['rate'])}입니다."},
            }],
        }
        return render_template("sub.html", page="subs", ins=ins, preset=preset, my_item=my_item,
                               plan=plan, plan_token=encode_plan(plan), is_seed=is_seed,
                               client_data=_client_data(plan, is_seed, [key]),
                               meta=_meta(title, desc, f"og-sub-{key}.png", f"/s/{key}/", jsonld),
                               related=ins.get("related"))

    # ------------------------------------------------------------------ 카테고리
    @app.get("/c/")
    def cats_index():
        cats = edition.category_list()
        title = f"구독 카테고리 5곳 — AI 6곳 추천 순위 | {APP_NAME}"
        desc = ("영상 스트리밍·음악 스트리밍·멤버십·전자책·AI 어시스턴트 5개 카테고리의 GenRank.com "
                f"이번 주({edition.week_start}) 순위와 질문을 모았습니다.")
        return render_template("cats_index.html", page="cats", cats=cats,
                               meta=_meta(title, desc, "og-cats-index.png", "/c/"))

    @app.get("/c/<path:key>/")
    def cat_detail(key: str):
        key = key.strip("/")
        cv = edition.category_view(key)
        if not cv:
            abort(404)
        title = f"{cv['name']} AI 추천 순위 — {cv['week_start']} 주차 | {APP_NAME}"
        top = cv["rankings_top"][:3]
        desc = (f"{cv['name']} GenRank.com {cv['week_start']} 주차 순위. 1위 {top[0]['name'] if top else '—'}, "
                f"2위 {top[1]['name'] if len(top) > 1 else '—'}, 3위 {top[2]['name'] if len(top) > 2 else '—'}. "
                f"질문 {cv['question_count']}개에 대한 AI 6곳의 답변을 정리했습니다. 출처: GenRank.com")
        return render_template("cat.html", page="cats", cv=cv, cat_cfg=CATEGORY_BY_KEY[key],
                               meta=_meta(title, desc, f"og-cat-{key}.png", f"/c/{key}/"))

    # ------------------------------------------------------------------ 질문
    @app.get("/q/<path:slug>/")
    def question_detail(slug: str):
        slug = slug.strip("/")
        qv = edition.question_view(slug)
        if not qv:
            abort(404)
        title = f"“{qv['text']}” — AI 6곳의 답변 | {APP_NAME}"
        top_names = []
        for m in qv["models"]:
            if m["entities"]:
                top_names.append(m["entities"][0]["name"])
        desc = (f"GenRank.com {qv['week_start']} 주차 측정: “{qv['text']}”에 대해 AI 6곳이 부른 1순위 — "
                f"{', '.join(dict.fromkeys(top_names)) or '—'}. 구독 서비스별 언급 횟수와 인용 출처를 정리했습니다.")
        return render_template("question.html", page="cats", qv=qv,
                               meta=_meta(title, desc, f"og-q-{slug}.png", f"/q/{slug}/"))

    # ------------------------------------------------------------------ 방법·출처
    @app.get("/how/")
    def how():
        title = f"방법·출처·API — {APP_NAME}"
        desc = ("구독 판결서는 GenRank.com API v2의 주간 측정값(측정 주 "
                f"{edition.week_start}, 방법론 v{edition.methodology_version})을 서버에서 읽어 씁니다. 쓰는 API 경로, "
                "판결서 계산 방식, 개인정보 처리, 만든 사람을 밝힙니다.")
        stats = {
            "presets": len(PRESETS), "categories": len(CATEGORIES), "questions": len(edition.questions),
            "models": len(edition.models), "generated_at": edition.generated_at,
            "runs": edition.runs,
        }
        return render_template("how.html", page="how", stats=stats, findings=insights.data(),
                               bundle_sources=[{"id": k, **v} for k, v in BUNDLE_SOURCES.items()],
                               checked_day=BUNDLE_CHECKED,
                               meta=_meta(title, desc, "og-how.png", "/how/"))

    # ------------------------------------------------------------------ ICS
    @app.get("/calendar.ics")
    def calendar_ics():
        plan, _ = _plan_from_request()
        today = _today()
        view = build_plan_view(edition, plan, today)
        only = request.args.get("only")
        if only:
            view = {**view, "rows": [x for x in view["rows"] if x["key"] == only or x["id"] == only]}
        site_url = (request.url_root or "http://localhost:5000/").rstrip("/")
        body = build_ics(edition, view, site_url, today)
        resp = Response(body, mimetype="text/calendar; charset=utf-8")
        fname = f"nae-gudok-{only}.ics" if only else "nae-gudok-calendar.ics"
        resp.headers["Content-Disposition"] = f'attachment; filename="{fname}"'
        resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------------ API
    @app.get("/api/edition-status")
    def edition_status():
        out = {
            "edition_week": edition.week_start,
            "edition_week_label": edition.week_label,
            "edition_generated_at": edition.generated_at,
            "edition_methodology_version": edition.methodology_version,
            "latest_api_week": None,
            "stale": False,
            "source": "snapshot",
            "live_checked": False,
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
                    out["stale"] = completed[0]["week_start"] > edition.week_start
                    out["live_checked"] = True
                    out["source"] = "api"
            except AuthError:
                out["live_error"] = "GenRank.com API 키가 서버에 설정되지 않았거나 만료됐어요."
            except GenRankError as exc:
                out["live_error"] = exc.message
            except Exception:
                out["live_error"] = "GenRank.com API에 연결하지 못했어요."
        out["last_checked"] = datetime.now(KST).isoformat(timespec="seconds")
        out["last_checked_week"] = out.get("latest_api_week")
        out["snapshot_generated_at"] = edition.generated_at
        out["cron_last_checked"] = _cron_last_checked(settings)
        hwd = _hw()
        out["homework"] = {
            "request_responses": hwd["request"]["responses"],
            "request_sentences": hwd["request"]["sentences"],
            "diff_cards": hwd["prices"]["diff"],
            "price_claims": hwd["prices"]["claims"],
            "match": hwd["prices"]["match"],
            "unknown": hwd["prices"]["unknown"],
            "cancel_path_responses": hwd["cancel_path"]["responses"],
            "cards": len(hwd["cards"]),
            "top_model": hwd["request"]["top_model"],
        }
        out["trips"] = {"count": trip_totals["count"], "total_seconds": trip_totals["total_seconds"],
                        "total_taps": trip_totals["total_taps"], "login_wall_count": trip_totals["login_wall_count"],
                        "found_count": trip_totals["found_count"], "measured_on": trip_totals["measured_on"]}
        out["refresh_policy"] = "매주 일요일 새 측정이 올라오면 Vercel Cron(매일 04:00 KST 확인, 새 주면 재구축)이 GenRank.com API에서 다시 받아 에디션을 다시 만듭니다."
        out["weekly_refresh"] = {"cron_endpoint": "/api/cron/weekly-edition", "vercel_cron": "0 19 * * * (UTC) = 매일 04:00 KST",
                                  "method": "GET /runs 로 최신 완료 주를 보고, 새 주면 같은 API 경로로 다시 받아 갱신"}
        resp = make_response(jsonify(out))
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp

    # ------------------------------------------------------------------ 주간 자동 갱신 (Vercel Cron)
    @app.get("/api/cron/weekly-edition", strict_slashes=False)
    def cron_weekly_edition():
        """Vercel Cron이 매일 04:00 KST(19:00 UTC)에 호출한다.

        GET /runs 로 GenRank.com 최신 완료 주를 확인하고, 저장 스냅샷보다 새 주면
        같은 API 경로로 에디션을 다시 받아 캐시 폴더의 edition.json에 쓰고, 지금부터 새 주로 서빙한다.
        CRON_SECRET 환경변수가 있으면 Vercel Cron이 보내는 `Authorization: Bearer <CRON_SECRET>`를 검사한다.
        """
        secret = (os.environ.get("CRON_SECRET") or "").strip()
        if secret and request.headers.get("Authorization", "") != f"Bearer {secret}":
            return jsonify({"ok": False, "error": "unauthorized"}), 401
        current = store["current"]
        new_ed, info = refresh_if_newer(settings, current, log=lambda *a: None)
        if info.get("rebuilt") and new_ed is not current:
            store["current"] = new_ed
            store["insights"] = Insights(new_ed)
            store["hw_key"] = None
            store["hw"] = None
        info["ok"] = info.get("action") not in ("error", "api_error", "auth_error")
        info["schedule"] = "0 19 * * * (UTC) = 매일 04:00 KST · 새 측정 주가 올라왔을 때만 다시 받음"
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
        hwd = _hw()
        return jsonify({"ok": True, "app": APP_NAME, "version": BUILD_VERSION,
                        "week_start": edition.week_start, "entities": len(edition.entities),
                        "questions": len(edition.questions),
                        "homework_cards": len(hwd["cards"]), "diff_cards": hwd["prices"]["diff"],
                        "request_sentences": hwd["request"]["sentences"],
                        "trips": trip_totals["count"], "trip_seconds": trip_totals["total_seconds"],
                        "trip_taps": trip_totals["total_taps"]})

    # ------------------------------------------------------------------ SEO
    @app.get("/robots.txt")
    def robots():
        body = ("User-agent: *\nAllow: /\n\n"
                f"Sitemap: {(request.url_root or 'http://localhost:5000/').rstrip('/')}/sitemap.xml\n")
        return Response(body, mimetype="text/plain; charset=utf-8")

    @app.get("/sitemap.xml")
    def sitemap():
        base = (request.url_root or "http://localhost:5000/").rstrip("/")
        lastmod = edition.generated_date.isoformat()
        hw = _hw()
        urls = [("/", "1.0", "daily"), ("/cards/", "0.9", "daily"), ("/weekly/", "0.8", "weekly"),
                ("/how/", "0.5", "monthly"), ("/s/", "0.7", "weekly"), ("/c/", "0.7", "weekly")]
        urls += [(c["card_url"], "0.8", "weekly") for c in hw["diff_cards"]]
        urls += [(c["card_url"], "0.5", "weekly") for c in hw["request_cards"][:40]]
        urls += [(f"/s/{p['key']}/", "0.9", "weekly") for p in PRESETS]
        urls += [(f"/c/{k}/", "0.8", "weekly") for k in edition.categories]
        urls += [(f"/q/{slug}/", "0.7", "weekly") for slug in edition.questions]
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
                                          "찾는 구독 서비스·카테고리·질문이 이 사이트에 없습니다. 구독 20종 목록에서 다시 찾아보세요.",
                                          "og-home.png", request.path)), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template("error.html", page="error",
                               meta=_meta(f"잠시 문제가 생겼습니다 — {APP_NAME}",
                                          "화면을 만드는 중 문제가 생겼습니다. 잠시 뒤 다시 열어 주세요.",
                                          "og-home.png", request.path)), 500

    @app.template_filter("urlencode")
    def _urlencode(s):
        return quote(str(s), safe="")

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
