"""「보이는 만큼만」 숨은 사실 5개 — 462편 응답 원문과 공식 고객센터 페이지를 대조한 실측값.

숫자는 전부 `scripts/build_facts.py`가 원문(raw/video/*.json)과 `data/official.json`을 읽어
`data/facts.json`에 저장한 값이며, 화면은 그 스냅샷만 읽는다(코드에 숫자를 적어 두지 않는다).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import fourk as F
from .config import BASE_DIR

OFFICIAL_PATH = BASE_DIR / "data" / "official.json"
FACTS_PATH = BASE_DIR / "data" / "facts.json"
GENRANK_QUESTION_URL = "https://www.genrank.com/ko-kr/q/{slug}"

# 숨은 사실 #1 — 사용자에게 시청 기기(또는 시청 환경)를 되물은 답을 고르는 규칙.
# 기기·시청 환경·화면 크기 같은 말과, 알려 달라는/어떻게 되시는지 묻는 말이 한 문장에 있어야 한다.
DEVICE_WORD = re.compile(r"(기기|시청\s*환경|보시는\s*환경|화면\s*크기|디바이스)")
DEVICE_ASK = re.compile(r"(알려\s*주?시?(면|세요|실)|알려주|어떻게\s*되|있으신가요|있나요|말씀해\s*주)")

# 숨은 사실 #3 — 휴대폰에서의 4K 시청을 언급한 문장인지 가르는 규칙.
PHONE_WORD = re.compile(r"(휴대폰|스마트폰|모바일|아이폰|안드로이드|태블릿|핸드폰|iOS|Android|iPhone|iPad)", re.I)
LIMIT_WORD = re.compile(r"(미지원|지원되지|지원하지|지원\s*안|나오지|안\s*됨|안됨|불가|제한|최대\s*1080|1080p|FHD)")
POSSIBLE_WORD = re.compile(r"(가능|지원합니다|지원된다|지원해|시청할\s*수\s*있)")


def _load_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def load_official(path: str | Path | None = None) -> dict:
    data = _load_json(Path(path) if path else OFFICIAL_PATH, {})
    if "services" not in data:
        data = {"checked_date": None, "services": [], "mismatches": []}
    return data


def load_facts(path: str | Path | None = None) -> dict:
    data = _load_json(Path(path) if path else FACTS_PATH, {})
    if "facts" not in data:
        return {"generated_at": None, "checked_date": None, "source": {}, "facts": {}}
    return data


def official_by_key(official: dict) -> dict[str, dict]:
    return {s["key"]: s for s in (official.get("services") or []) if s.get("key")}


def asks_viewing_device(text: str) -> list[str]:
    """숨은 사실 #1 — 이 답이 시청 기기(환경)를 되물은 문장을 가졌는지 (해당 문장 목록)."""
    out = []
    for sent in F.split_sentences(F.strip_urls(text or "")):
        if DEVICE_WORD.search(sent) and DEVICE_ASK.search(sent):
            out.append(sent)
    return out


def mentions_phone_4k_limit(text: str) -> list[str]:
    """숨은 사실 #3 — 휴대폰에서 4K가 나오지 않는다고 말한 문장 (해당 문장 목록)."""
    out = []
    for sent in F.split_sentences(F.strip_urls(text or "")):
        if PHONE_WORD.search(sent) and F.K4_PATTERN.search(sent) and LIMIT_WORD.search(sent) and not POSSIBLE_WORD.search(sent):
            out.append(sent)
    return out


def claims_phone_4k_possible(text: str) -> list[str]:
    """대조 — 공식 페이지와 달리 휴대폰·다른 기기에서 4K가 된다고 말한 문장."""
    out = []
    for sent in F.split_sentences(F.strip_urls(text or "")):
        if PHONE_WORD.search(sent) and F.K4_PATTERN.search(sent) and POSSIBLE_WORD.search(sent) and not LIMIT_WORD.search(sent):
            out.append(sent)
    return out


def _model_short(model_id: str) -> str:
    tail = (model_id or "").split("/")[-1]
    names = {
        "claude-haiku-5.5": "Claude Haiku 5.5",
        "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
        "gemini-3.6-flash": "Gemini 3.6 Flash",
        "gpt-6-luna": "GPT-6 Luna",
        "naver-ai-mode": "네이버 AI탭",
        "naver-ai-overview": "네이버 AI 브리핑",
        "google-ai-mode": "구글 AI 모드",
        "google-ai-overview": "구글 AI 개요",
        "bing-copilot": "Bing Copilot",
    }
    return names.get(tail, tail or "AI")


def _question_texts(fourk_data: dict) -> dict[str, str]:
    """질문 slug → 질문 원문 (fourk.json questions 또는 edition.json questions)."""
    out = {}
    for q in (fourk_data or {}).get("questions") or []:
        if q.get("slug") and q.get("text"):
            out[q["slug"]] = q["text"]
    if not out:
        ed = _load_json(BASE_DIR / "data" / "edition.json", {})
        for slug, q in (ed.get("questions") or {}).items():
            if isinstance(q, dict) and q.get("text"):
                out[slug] = q["text"]
    return out


def _quote_for_services(text: str, target_names: list[str]) -> str:
    """4K 문장 중 target_names 가 연결된 줄을 인용문으로 고른다."""
    for line, found in F.analyze_4k_lines(text):
        if any(n in target_names for n in found):
            return line.strip()[:320]
    sents = F.extract_4k_sentences(text)
    return (sents[0] if sents else "")[:320]


def build_facts_from_raw(raw_dir: str | Path, fourk_data: dict, official: dict,
                         generated_at: str | None = None) -> dict:
    """원문 462편 → 숨은 사실 5개 스냅샷 (data/facts.json)."""
    raw = Path(raw_dir)
    responses: list[tuple[str, str, str, str]] = []
    for p in sorted(raw.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        slug = (d.get("question") or {}).get("slug") or (d.get("meta") or {}).get("slug")
        wk = d.get("week_start") or (d.get("meta") or {}).get("week_start")
        for r in d.get("responses") or []:
            t = r.get("response_text") or ""
            if t.strip():
                responses.append((wk, slug, r.get("model_id") or "", t))

    qtext = _question_texts(fourk_data)
    totals = (fourk_data or {}).get("totals") or {}
    hit_responses = [(w, s, m, t) for (w, s, m, t) in responses if F.extract_4k_sentences(t)]

    # ---- 1. 시청 기기를 되물은 답 ------------------------------------------------
    f1_items = []
    for w, s, m, t in responses:
        ms = asks_viewing_device(t)
        if ms:
            f1_items.append({
                "week": w, "slug": s, "question": qtext.get(s, ""), "model": m, "model_short": _model_short(m),
                "quote": ms[0][:320], "genrank_url": GENRANK_QUESTION_URL.format(slug=s),
            })

    # ---- 2. 4K 웃돈 -------------------------------------------------------------
    svcs = (fourk_data or {}).get("services") or []
    gurl_by_name = {s["name"]: s.get("genrank_url") for s in svcs}
    free = [s for s in svcs if int(s.get("diff") or 0) == 0]
    paid = [s for s in svcs if int(s.get("diff") or 0) > 0]
    monthly = sum(int(s.get("diff") or 0) for s in paid)

    # ---- 3. 공식 고객센터 휴대폰 4K 대조 --------------------------------------------
    off = official_by_key(official)
    no_mobile = [s for s in (official.get("services") or []) if s.get("mobile_4k") == "no"]
    no_names = [s["name"] for s in no_mobile]
    # fourk 서비스 이름과 official 서비스 이름은 같다 ("유튜브" 등). 안전하게 부분 일치도 허용.
    def _matches_target(names_in_response: list[str]) -> bool:
        for n in no_names:
            for x in names_in_response:
                if n == x or n in x or x in n:
                    return True
        return False

    f3_items = []
    contradiction = []
    for w, s, m, t in hit_responses:
        names = F.map_services(t)
        if _matches_target(names):
            item = {
                "week": w, "slug": s, "question": qtext.get(s, ""), "model": m, "model_short": _model_short(m),
                "services": [n for n in names if any(n == t0 or t0 in n or n in t0 for t0 in no_names)],
                "quote": _quote_for_services(t, no_names), "genrank_url": GENRANK_QUESTION_URL.format(slug=s),
            }
            f3_items.append(item)
            if mentions_phone_4k_limit(t):
                item["mentions_limit"] = True
            if claims_phone_4k_possible(t):
                contradiction.append({
                    "week": w, "slug": s, "question": qtext.get(s, ""), "model": m, "model_short": _model_short(m),
                    "quote": claims_phone_4k_possible(t)[0].split("\n")[0][:320], "genrank_url": GENRANK_QUESTION_URL.format(slug=s),
                })
    mentioned_limit = sum(1 for x in f3_items if x.get("mentions_limit"))

    # ---- 4. 주간 4K 문장 변화 ----------------------------------------------------
    weeks = (fourk_data or {}).get("week_stats") or []
    week_labels = [w.get("week") for w in weeks]
    week_counts = {name: [] for name in (s["name"] for s in svcs)}
    for w in weeks:
        er = w.get("entity_responses") or {}
        for name in week_counts:
            if er.get(name):
                week_counts[name].append(w.get("week"))
    all_weeks = [n for n, ws in week_counts.items() if week_labels and len(ws) == len(week_labels)]
    weekly = (fourk_data or {}).get("weekly") or {}
    week_rows = []
    for s in svcs:
        week_rows.append({
            "name": s["name"], "weeks": len(week_counts.get(s["name"], [])),
            "week_list": week_counts.get(s["name"], []),
            "genrank_url": s.get("genrank_url") or GENRANK_QUESTION_URL.format(slug=s.get("slug", "")),
        })

    # ---- 5. 화질·동시 접속 수 공식 대조 ---------------------------------------------
    mismatches = []
    for m in official.get("mismatches") or []:
        item = dict(m)
        item["genrank_url"] = GENRANK_QUESTION_URL.format(slug=m.get("slug", ""))
        item["model_short"] = _model_short(m.get("model", ""))
        mismatches.append(item)

    facts = {
        "1": {
            "n": 1, "total": len(responses), "count": len(f1_items),
            "sentence": f"{len(responses)}편 가운데 '무엇으로 보시나요?'라고 되물은 답은 {len(f1_items)}편입니다.",
            "rule": "한 문장에 시청 기기·시청 환경·화면 크기·디바이스 같은 말과, 알려 달라/어떻게 되시는지 묻는 말이 함께 있는 답.",
            "items": f1_items,
        },
        "2": {
            "n": 2, "total_services": len(svcs), "no_surcharge": len(free), "with_surcharge": len(paid),
            "monthly": monthly, "yearly": monthly * 12,
            "sentence": (f"AI가 4K로 꼽은 {len(svcs)}곳 중 {len(free)}곳은 4K에 웃돈이 없습니다. "
                         f"웃돈이 붙는 {len(paid)}곳을 다 따르면 화질 값만 한 해 {monthly * 12:,}원입니다."),
            "no_surcharge_services": [
                {"name": s["name"], "diff": s["diff"], "price_note": s.get("price_note"),
                 "genrank_url": s.get("genrank_url")} for s in free],
            "with_surcharge_services": [
                {"name": s["name"], "diff": s["diff"], "fourk_plan": s.get("fourk_plan"), "fourk_price": s.get("fourk_price"),
                 "base_plan": s.get("base_plan"), "base_price": s.get("base_price"),
                 "genrank_url": s.get("genrank_url")} for s in paid],
        },
        "3": {
            "n": 3, "checked_date": official.get("checked_date"), "official_total": len(official.get("services") or []),
            "official_no_mobile": len(no_mobile), "official_no_mobile_names": no_names,
            "recommended_responses": len(f3_items), "mentioned_limit": mentioned_limit,
            "claimed_mobile_4k": len(contradiction),
            "sentence": (f"{len(official.get('services') or [])}곳의 고객센터를 다 읽었습니다. "
                         f"{len(no_mobile)}곳은 휴대폰에서 4K가 나오지 않는다고 적어 두었고, "
                         f"그 서비스를 4K로 권한 답 {len(f3_items)}편 중 이를 말한 답은 {mentioned_limit}편입니다."),
            "official_table": [
                {"name": s["name"], "key": s["key"], "mobile_4k": s["mobile_4k"], "mobile_4k_label": s["mobile_4k_label"],
                 "mobile_url": s["mobile_url"], "mobile_quote": s["mobile_quote"], "spec_url": s["spec_url"],
                 "genrank_url": gurl_by_name.get(s["name"]) or GENRANK_HOME,
                 "checked_date": official.get("checked_date")} for s in (official.get("services") or [])],
            "items": f3_items,
            "contradictions": contradiction,
        },
        "4": {
            "n": 4, "weeks": len(week_labels), "week_labels": week_labels,
            "latest_week": weekly.get("latest_week"), "previous_week": weekly.get("previous_week"),
            "dropped": weekly.get("dropped_services") or [], "new": weekly.get("new_services") or [],
            "all_weeks": len(all_weeks), "all_weeks_names": all_weeks,
            "sentence": (f"{weekly.get('latest_week')} 주에 {', '.join(weekly.get('dropped_services') or []) or '—'}가 "
                         f"4K 문장에서 빠졌습니다. {len(week_labels)}주 내내 남은 서비스는 {len(all_weeks)}곳입니다."),
            "services": week_rows,
        },
        "5": {
            "n": 5, "count": len(mismatches),
            "sentence": f"AI가 적은 화질·동시 접속 수가 공식 요금표와 다른 건 {len(mismatches)}건입니다.",
            "rule": ("서비스 이름과 요금제 이름을 붙여 최대 화질(4K·UHD·FHD·1080p·HD·720p)이나 동시 접속 수(N대·N명)를 "
                     "적은 AI 문장만 골라 공식 요금표와 대조했다. 인용 출처([1] 등)와 요금제 없는 일반 표현은 세지 않았다."),
            "items": mismatches,
        },
    }
    return {
        "generated_at": generated_at,
        "checked_date": official.get("checked_date"),
        "source": {"responses": len(responses), "hit_responses": len(hit_responses),
                   "weeks": (fourk_data or {}).get("range", {}).get("weeks"),
                   "range": (fourk_data or {}).get("range", {}), "questions": len(qtext)},
        "totals": totals,
        "facts": facts,
    }


def fact_sentence(facts: dict, n: int | str) -> str:
    f = (facts.get("facts") or {}).get(str(n)) or {}
    return f.get("sentence") or ""


def service_official_rows(official: dict, fourk_services: list[dict]) -> list[dict]:
    """서비스 카드(/r/, /s/)용 — fourk 집계 + 공식 페이지 대조를 서비스 이름으로 합친다."""
    off = official_by_key(official)
    by_name = {s["name"]: s for s in (official.get("services") or [])}
    rows = []
    for s in fourk_services or []:
        price = F.FOURK_PRICES.get(s["name"]) or {}
        o = by_name.get(s["name"]) or off.get(price.get("key") or "") or {}
        rows.append({
            **s,
            "key": price.get("key") or o.get("key"),
            "mobile_4k": o.get("mobile_4k"),
            "mobile_4k_label": o.get("mobile_4k_label"),
            "mobile_url": o.get("mobile_url"),
            "mobile_quote": o.get("mobile_quote"),
            "spec_url": o.get("spec_url"),
            "change_url": o.get("change_url"),
            "change_steps": o.get("change_steps") or [],
        })
    return rows
