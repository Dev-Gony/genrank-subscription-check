"""「보이는 만큼만」 — GenRank.com 영상 스트리밍 질문 원문에서 4K 실측 집계를 만든다.

GenRank.com API v2 `GET /questions/{slug}/results?language=ko&week=YYYY-MM-DD` 응답의
`response_text`(AI 6곳의 답변 원문)에서 4K류 표현이 들어간 문장을 뽑아
  · 답변 수 / 4K 언급 답변 수 / 서비스별 "AI 6곳 중 몇 곳이 4K를 이유로 들었나"
  · 시청 기기(TV·모니터·폰·화면 크기·해상도)를 묻거나 조건으로 단 답변 수
  · 주간 변화(이번 주 새로 4K를 내세운 서비스)
를 계산한다. 모든 수치는 원문 텍스트에서만 나오며 코드에 적어 둔 값이 아니다.

게임(문제 5판) 생성과 이항 확률도 여기 있다 — 모두 시드로 재현 가능하다.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

# ---------------------------------------------------------------------------
# 대상 질문 — 영상 스트리밍 카테고리 7개 (가성비·가족용 포함)
# ---------------------------------------------------------------------------
VIDEO_SLUGS = [
    "video-streaming-apps-ko",
    "video-streaming-apps-offer-value-subscription-price-ko",
    "video-streaming-apps-families-kids-ko",
    "entertainment-videostreaming-best-general",
    "entertainment-videostreaming-best-general-2",
    "entertainment-videostreaming-best-general-3",
    "entertainment-videostreaming-best-general-4",
]

K4_PATTERN = re.compile(r"4K|4k|UHD|uhd|초고화질|HDR|hdr|돌비|Dolby|dolby")
_URL_PATTERN = re.compile(r"https?://\S+|\[[^\]]*\]\([^)]*\)")

# 서비스 이름(표시명) — 같은 줄에 있을 때만 그 서비스의 4K 언급으로 센다.
SERVICES = [
    ("넷플릭스", ["넷플릭스", "netflix"]),
    ("티빙", ["티빙", "tving"]),
    ("쿠팡플레이", ["쿠팡플레이", "쿠팡 플레이", "coupang play"]),
    ("디즈니+", ["디즈니+", "디즈니 플러스", "디즈니플러스", "disney+", "disney plus", "디즈니"]),
    ("웨이브", ["웨이브", "wavve"]),
    ("왓챠", ["왓챠", "watcha"]),
    ("애플 TV+", ["애플 tv+", "애플tv+", "애플티비 플러스", "애플 tv 플러스", "애플tv 플러스", "apple tv+", "apple tv", "애플티비+"]),
    ("유튜브", ["유튜브", "youtube"]),
]
SERVICE_BY_NAME = dict(SERVICES)

# 공식 요금표(2026-12-22 확인 · genrank/bundles.py 의 공식 확인 요금과 같은 값).
#   plan4k/price4k: 가장 낮은 4K 요금제 · plan_base/price_base: 그 바로 아래 요금제 → diff = 4K 웃돈(월)
FOURK_PRICES = {
    "넷플릭스": {"key": "netflix", "plan4k": "프리미엄", "price4k": 17000, "plan_base": "스탠다드", "price_base": 13500,
              "source": "넷플릭스 공식 요금(2026-12-22 확인)", "note": "프리미엄에서 4K·4대 동시 시청"},
    "티빙": {"key": "tving", "plan4k": "프리미엄", "price4k": 17000, "plan_base": "스탠다드", "price_base": 13500,
           "source": "티빙 공식 요금(2026-12-22 확인)", "note": "일부 콘텐츠만 4K"},
    "디즈니+": {"key": "disney-plus", "plan4k": "프리미엄", "price4k": 16500, "plan_base": "스탠다드", "price_base": 11500,
             "source": "디즈니+ 한국 공식(2026-12-22 확인 · 2026-11-10 신규 가입가)", "note": "프리미엄에서 4K·4대"},
    "웨이브": {"key": "wavve", "plan4k": "프리미엄", "price4k": 13900, "plan_base": "스탠다드", "price_base": 10900,
            "source": "Wavve 공식 요금(2026-12-22 확인)", "note": "일부 콘텐츠만 4K"},
    "애플 TV+": {"key": "apple-tv", "plan4k": "월간(단일)", "price4k": 6500, "plan_base": "월간(단일)", "price_base": 6500,
              "source": "Apple 공식(2026-12-22 확인)", "note": "요금제 구분 없이 전 콘텐츠 4K"},
    "쿠팡플레이": {"key": "coupang-play", "plan4k": "와우 포함", "price4k": 7890, "plan_base": "와우 포함", "price_base": 7890,
               "source": "쿠팡 뉴스룸(2026-12-22 확인)", "note": "일부 스포츠 4K · 별도 4K 요금제 없음"},
    "유튜브": {"key": "youtube-premium", "plan4k": "프리미엄", "price4k": 14900, "plan_base": "프리미엄", "price_base": 14900,
            "source": "YouTube 고객센터(2026-12-22 확인)", "note": "4K 화질은 무료 — 4K 웃돈 없음"},
    "왓챠": {"key": "watcha", "plan4k": "프리미엄", "price4k": 12900, "plan_base": "베이직", "price_base": 7900,
           "source": "왓챠 공식 요금(2026-07 확인)", "note": "프리미엄에서 4K·4대"},
}

# 시청 기기·화면을 묻거나 조건으로 단 답을 고르는 규칙 (말뭉치 60편을 손으로 검토한 분류와 10/10 일치)
_DEVICE_ASK = re.compile(
    r"(알려\s*주?시?(면|실|세요)?|물어|묻).{0,40}(기기|화면|스마트\s*TV|스마트TV|스마트폰|PC|모바일|TV)")
_DEVICE_SCREEN = re.compile(
    r"(TV\s*대화면|대화면|큰\s*화면|스마트\s*TV|스마트TV|시청\s*기기|시청하는\s*기기|기기\s*환경|기기\s*대수|"
    r"화면\s*크기|화면에서\s*선명도|TV\s*고화질|TV\s*큰\s*화면|거실의?\s*큰|실제\s*시청\s*환경|시청\s*환경이)")
_DEVICE_EXCLUDE = re.compile(r"(동시\s*(시청|접속|재생)\s*기기|안전한\s*시청\s*환경)")
_FEATURE_WORDS = re.compile(r"(지원|제공|최대|화질|요금제|장점|강점|프리미엄|무료|리마스터|돌비|HDR|가성비|저렴|포함)")
_HEADER_LINE = re.compile(r"(서비스명.{0,12}요금|^\s*\|?\s*:?-{2,}|최고\s*화질\(4K\).{0,30}핵심)")


def strip_urls(text: str) -> str:
    """응답 원문에서 URL·마크다운 링크 대상을 지운다 — 주소 속 '4K' 같은 글자가 문장으로 세지지 않게."""
    return _URL_PATTERN.sub(" ", text or "")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?。\n])\s+", text or "") if s.strip()]


def extract_4k_sentences(text: str) -> list[str]:
    """응답 원문에서 4K류 표현이 들어간 문장을 뽑는다."""
    return [s for s in split_sentences(strip_urls(text)) if K4_PATTERN.search(s)]


def mentions_4k(text: str) -> bool:
    return bool(extract_4k_sentences(text))


def services_in(sentence: str) -> list[str]:
    low = sentence.lower()
    out: list[str] = []
    for name, aliases in SERVICES:
        for a in aliases:
            if a in low:
                out.append(name)
                break
    return out


def analyze_4k_lines(text: str) -> list[tuple[str, list[str]]]:
    """4K가 나온 줄마다 (줄, 그 줄이 말하는 서비스 이름 목록)을 돌려준다.

    같은 줄에 서비스 이름이 있으면 그것, 없으면 바로 위 3줄 안쪽의 가장 가까운 서비스 이름
    (표 구분선·머리줄을 넘지 않는다).
    """
    lines = [l.strip() for l in strip_urls(text).split("\n") if l.strip()]
    out: list[tuple[str, list[str]]] = []
    for i, line in enumerate(lines):
        if not K4_PATTERN.search(line):
            continue
        found = services_in(line)
        if not found and not _HEADER_LINE.search(line):
            for j in range(i - 1, max(-1, i - 4), -1):
                if _HEADER_LINE.search(lines[j]):
                    break
                found = services_in(lines[j])
                if found:
                    break
        out.append((line, found))
    return out


def map_services(text: str) -> list[str]:
    """4K 문장이 어느 서비스 이야기인지 (같은 줄 → 바로 위 3줄 문맥)."""
    names: list[str] = []
    for _line, found in analyze_4k_lines(text):
        for n in found:
            if n not in names:
                names.append(n)
    return names


def feature_4k(text: str) -> bool:
    """4K를 특정 서비스의 장점·사양으로 서술한 답변인가 (서비스가 연결되고 그 줄에 장점·사양 표현)."""
    for line, found in analyze_4k_lines(text):
        if found and _FEATURE_WORDS.search(line):
            return True
    return False


def is_device_conditioned(text: str) -> bool:
    """시청 기기(TV·모니터·폰·화면 크기·해상도)를 묻거나 조건으로 단 답변인가."""
    for s in split_sentences(strip_urls(text)):
        if _DEVICE_EXCLUDE.search(s):
            continue
        if _DEVICE_ASK.search(s) and re.search(r"(시청|화면|기기|TV|스마트폰|PC|모바일)", s):
            return True
        if _DEVICE_SCREEN.search(s) and re.search(r"(4K|화질|해상도|요금제|프리미엄|고화질)", s):
            return True
        if _DEVICE_SCREEN.search(s) and re.search(r"(필요|경우|따라|여부|확인|유리|적합|선택|중시|중요|선호|검토)", s):
            return True
    return False


def has_feature_sentence(text: str) -> bool:
    """4K를 특정 서비스의 장점·사양으로 서술한 문장이 있는가 (조건·질문만 있는 답과 구분)."""
    for line in strip_urls(text).split("\n"):
        line = line.strip()
        if K4_PATTERN.search(line) and services_in(line) and _FEATURE_WORDS.search(line):
            return True
    return False


# ---------------------------------------------------------------------------
# 주(週) 단위 집계
# ---------------------------------------------------------------------------
def analyze_week(week: str, questions: list[dict], current_model_ids: set[str]) -> dict:
    """한 주의 영상 스트리밍 질문 응답들 → 주간 통계.

    questions: [{"slug","text","responses":[{"model_id","response_text"}]}]
    """
    out = {
        "week": week,
        "questions": len(questions),
        "responses": 0, "hits": 0, "mapped": 0, "feature": 0, "device": 0,
        "entities": {},            # 서비스 → 그 주에 4K를 언급한 현재 패널 model_id 목록
        "entity_responses": {},    # 서비스 → 4K를 언급한 답변 수
        "entity_slugs": {},        # 서비스 → {질문 slug: 4K 문장 수}
        "per_question": {},        # slug → {responses, hits, device}
        "hit_models": [],
    }
    for q in questions:
        slug = q["slug"]
        qs = {"responses": 0, "hits": 0, "device": 0, "question": q.get("text")}
        for r in q.get("responses") or []:
            text = r.get("response_text") or ""
            if not text.strip():
                continue
            model_id = r.get("model_id") or ""
            out["responses"] += 1
            qs["responses"] += 1
            sents = extract_4k_sentences(text)
            if not sents:
                continue
            out["hits"] += 1
            qs["hits"] += 1
            out["hit_models"].append({"slug": slug, "model_id": model_id})
            names = map_services(text)
            if names:
                out["mapped"] += 1
                if feature_4k(text):
                    out["feature"] += 1
            if is_device_conditioned(text):
                out["device"] += 1
                qs["device"] += 1
            for n in names:
                out["entity_responses"][n] = out["entity_responses"].get(n, 0) + 1
                out["entity_slugs"].setdefault(n, {})
                out["entity_slugs"][n][slug] = out["entity_slugs"][n].get(slug, 0) + len(sents)
                if model_id in current_model_ids:
                    lst = out["entities"].setdefault(n, [])
                    if model_id not in lst:
                        lst.append(model_id)
        out["per_question"][slug] = qs
    return out


def _aggregate(weeks: list[dict], questions_meta: list[dict], current_models: list[dict]) -> dict:
    """주간 통계 여러 주 → totals · services · weekly 변화."""
    totals = {"responses": 0, "hits": 0, "mapped": 0, "feature": 0, "device": 0}
    ent_models: dict[str, set[str]] = {}
    ent_resp: dict[str, int] = {}
    ent_slugs: dict[str, dict[str, int]] = {}
    for w in weeks:
        for k in totals:
            totals[k] += int(w.get(k) or 0)
        for name, models in (w.get("entities") or {}).items():
            ent_models.setdefault(name, set()).update(models or [])
        for name, n in (w.get("entity_responses") or {}).items():
            ent_resp[name] = ent_resp.get(name, 0) + int(n or 0)
        for name, slugs in (w.get("entity_slugs") or {}).items():
            d = ent_slugs.setdefault(name, {})
            for slug, n in (slugs or {}).items():
                d[slug] = d.get(slug, 0) + int(n or 0)

    q_text = {q["slug"]: q.get("text") for q in questions_meta}
    of_models = len(current_models) or 6
    services = []
    for name in ent_models:
        price = FOURK_PRICES.get(name)
        if not price:
            continue
        top_slug = max(ent_slugs.get(name, {"video-streaming-apps-ko": 1}).items(),
                       key=lambda kv: (kv[1], kv[0]))[0]
        diff = max(0, price["price4k"] - price["price_base"])
        services.append({
            "name": name,
            "models": len(ent_models[name]),
            "of_models": of_models,
            "models_list": sorted(ent_models[name]),
            "responses": ent_resp.get(name, 0),
            "fourk_plan": price["plan4k"], "fourk_price": price["price4k"],
            "base_plan": price["plan_base"], "base_price": price["price_base"],
            "diff": diff, "price_source": price["source"], "price_note": price["note"],
            "slug": top_slug, "question": q_text.get(top_slug) or "",
            "genrank_url": f"https://www.genrank.com/ko-kr/q/{top_slug}",
        })
    services.sort(key=lambda s: (-s["models"], -s["responses"], s["name"]))
    for s in services:
        s.pop("models_list", None)

    latest = weeks[-1] if weeks else None
    prev = weeks[-2] if len(weeks) > 1 else None
    latest_s = sorted((latest or {}).get("entity_responses", {}).keys())
    prev_s = sorted((prev or {}).get("entity_responses", {}).keys())
    weekly = {
        "latest_week": (latest or {}).get("week"),
        "previous_week": (prev or {}).get("week"),
        "latest_services": latest_s,
        "previous_services": prev_s,
        "new_services": [x for x in latest_s if x not in prev_s],
        "dropped_services": [x for x in prev_s if x not in latest_s],
        "latest_counts": {
            "responses": (latest or {}).get("responses", 0),
            "hits": (latest or {}).get("hits", 0),
            "device": (latest or {}).get("device", 0),
        },
        "previous_counts": {
            "responses": (prev or {}).get("responses", 0),
            "hits": (prev or {}).get("hits", 0),
            "device": (prev or {}).get("device", 0),
        },
    }
    questions_out = [{
        "slug": q["slug"], "text": q.get("text"),
        "hits": sum(int((w.get("per_question") or {}).get(q["slug"], {}).get("hits") or 0) for w in weeks),
        "responses": sum(int((w.get("per_question") or {}).get(q["slug"], {}).get("responses") or 0) for w in weeks),
        "genrank_url": f"https://www.genrank.com/ko-kr/q/{q['slug']}",
    } for q in questions_meta]
    questions_out.sort(key=lambda q: (-q["hits"], q["slug"]))
    main_q = questions_out[0] if questions_out else None
    return {
        "range": {"from": weeks[0]["week"] if weeks else None, "to": weeks[-1]["week"] if weeks else None,
                  "weeks": len(weeks)},
        "totals": totals,
        "services": services,
        "questions": questions_out,
        "main_question": main_q,
        "weekly": weekly,
    }


def build_fourk(week_stats: list[dict], questions_meta: list[dict], current_models: list[dict],
                generated_at: str | None = None) -> dict:
    """주간 통계 목록 → data/fourk.json dict (오래된 주 → 최신 주 순서로 정렬해 최대 9주)."""
    weeks = sorted(week_stats, key=lambda w: w.get("week") or "")[-9:]
    out = {
        "generated_at": generated_at,
        "attribution": "출처: GenRank.com",
        "slug_set": "영상 스트리밍 질문 7개(가성비·가족용 포함) × AI 6곳 · 최근 9주",
        "models": [{"model_id": m.get("model_id"), "short": m.get("short") or m.get("name")} for m in current_models],
        "week_stats": weeks,
    }
    out.update(_aggregate(weeks, questions_meta, current_models))
    return out


def build_from_raw(raw_dir: Path, edition: dict, generated_at: str | None = None) -> dict:
    """받아 둔 /questions/{slug}/results 응답 파일(raw_dir/*.json)로 fourk.json 을 만든다."""
    current_models = [m for m in edition.get("models", []) if m.get("model_id")]
    cur_ids = {m["model_id"] for m in current_models}
    by_week: dict[str, list[dict]] = {}
    q_meta: dict[str, dict] = {}
    for p in sorted(Path(raw_dir).glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        q = d.get("question") or {}
        slug = q.get("slug") or (d.get("meta") or {}).get("slug")
        if not slug or slug not in VIDEO_SLUGS:
            continue
        wk = d.get("week_start") or (d.get("meta") or {}).get("week_start")
        if not wk:
            continue
        by_week.setdefault(wk, []).append({"slug": slug, "text": q.get("text") or "", "responses": d.get("responses") or []})
        q_meta.setdefault(slug, {"slug": slug, "text": q.get("text") or ""})
        if not q_meta[slug]["text"] and q.get("text"):
            q_meta[slug]["text"] = q.get("text")
    questions_meta = [q_meta[s] for s in VIDEO_SLUGS if s in q_meta]
    week_stats = [analyze_week(wk, qs, cur_ids) for wk, qs in sorted(by_week.items())]
    # 질문 제목 보강(에디션 스냅샷의 질문 텍스트)
    for q in questions_meta:
        if not q.get("text") and q["slug"] in (edition.get("questions") or {}):
            q["text"] = edition["questions"][q["slug"]].get("text", "")
    return build_fourk(week_stats, questions_meta, current_models, generated_at=generated_at)


def append_latest_week(prev: dict, edition: dict, generated_at: str | None = None) -> dict:
    """주간 Cron — 새 에디션의 최신 주를 fourk 집계에 합친다 (이전 8주는 저장된 스냅샷 유지).

    에디션에는 영상 스트리밍 질문 7개(+ 다른 카테고리)의 응답 원문이 들어 있으므로
    새 주는 추가 API 호출 없이 계산되고, 오래된 8주는 이전 fourk.json 의 week_stats 에서 이어 간다.
    """
    current_models = [m for m in edition.get("models", []) if m.get("model_id")]
    cur_ids = {m["model_id"] for m in current_models}
    wk = edition.get("week_start")
    questions = []
    for slug in VIDEO_SLUGS:
        q = (edition.get("questions") or {}).get(slug)
        if not q:
            continue
        questions.append({"slug": slug, "text": q.get("text") or "", "responses": q.get("responses") or []})
    new_week = analyze_week(wk, questions, cur_ids) if wk and questions else None
    weeks = [w for w in (prev.get("week_stats") or []) if w.get("week") != wk]
    if new_week:
        weeks.append(new_week)
    q_meta = [{"slug": q["slug"], "text": q.get("text")} for q in questions]
    for q in prev.get("questions") or []:
        if q["slug"] not in {x["slug"] for x in q_meta}:
            q_meta.append({"slug": q["slug"], "text": q.get("text")})
    return build_fourk(weeks, q_meta, current_models, generated_at=generated_at or prev.get("generated_at"))


# ---------------------------------------------------------------------------
# 게임 — 시드로 재현되는 5판 (장면 + 어느 쪽이 4K인지)
# ---------------------------------------------------------------------------
SCENE_NAMES = ["고양이와 붉은 잎·회색 벽", "철망 너머 기차 선로와 송전선", "순천역 간판과 철골 격자", "고양이 털·붉은 잎맥 클로즈업", "철골·선로 디테일 클로즈업"]
SCENE_FILES = ["scene-1.webp", "scene-2.webp", "scene-3.webp", "scene-4.webp", "scene-5.webp"]
ROUNDS = 5


def _fnv1a(text: str) -> int:
    h = 2166136261
    for ch in str(text).encode("utf-8"):
        h ^= ch
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def _mulberry32(seed: int):
    state = [seed & 0xFFFFFFFF]

    def rnd() -> float:
        state[0] = (state[0] + 0x6D2B79F5) & 0xFFFFFFFF
        t = state[0]
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t = (t ^ (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF))) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

    return rnd


def seed_code(text: str) -> str:
    """공유 링크에 담는 재현용 시드 (6자리 36진수)."""
    h = _fnv1a(str(text))
    chars = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    for _ in range(6):
        out += chars[h % 36]
        h //= 36
    return out


def normalize_seed(seed: str | None) -> str:
    s = re.sub(r"[^0-9a-zA-Z]", "", str(seed or ""))[:12].lower()
    return s or seed_code("default")


def rounds_for_seed(seed: str | None) -> list[dict]:
    """시드 → 5판: 각 판의 장면(0~4)과 4K인 쪽('A'/'B'). 같은 시드면 언제나 같은 문제."""
    s = normalize_seed(seed)
    rnd = _mulberry32(_fnv1a(s))
    scenes = list(range(ROUNDS))
    # Fisher–Yates 로 장면 순서를 섞는다
    for i in range(len(scenes) - 1, 0, -1):
        j = int(rnd() * (i + 1)) % (i + 1)
        scenes[i], scenes[j] = scenes[j], scenes[i]
    out = []
    for i in range(ROUNDS):
        ab = "A" if rnd() < 0.5 else "B"
        out.append({"round": i + 1, "scene": scenes[i], "scene_name": SCENE_NAMES[scenes[i]],
                    "scene_file": SCENE_FILES[scenes[i]], "fourk": ab})
    return out


def binomial_tail(n: int = ROUNDS, k: int = 4, p: float = 0.5) -> float:
    """P(X ≥ k) — 동전을 n번 던져 k번 이상 맞힐 확률 (찍었을 때)."""
    total = sum(math.comb(n, i) for i in range(k, n + 1))
    return total * (p ** k) * ((1 - p) ** (n - k))


def binomial_pct(n: int = ROUNDS, k: int = 4, p: float = 0.5) -> str:
    """예: 5판 중 4판 이상 = 18.75% → '19%'."""
    return f"{round(binomial_tail(n, k, p) * 100):d}%"


# ---------------------------------------------------------------------------
# 서비스 카드 판정 (이 화면에서 4K를 쓸 수 있는가 — 화소 기준)
# ---------------------------------------------------------------------------
FOURK_PIXELS = 3840 * 2160          # 8,294,400
FHD_PIXELS = 1920 * 1080            # 2,073,600


def screen_verdict(screen_pixels: int) -> str:
    """이 화면의 화소 수로 본 판정 문장 (단정 금지 — 해상도 비교만)."""
    try:
        px = int(screen_pixels)
    except (TypeError, ValueError):
        return "화소 계산 전"
    if px <= 0:
        return "화소 계산 전"
    man = px / 10000.0
    if px >= FOURK_PIXELS:
        return f"{man:,.0f}만 화소 ≥ 4K 829만 — 4K 화소를 받을 수 있음 (화면 크기·거리에 따라 차이는 다름)"
    return f"{man:,.0f}만 화소 < 4K 829만 — 4K 화소의 {px / FOURK_PIXELS * 100:.0f}%만 씀"


def scale_million(px: int | float | None) -> str:
    if px is None:
        return "—"
    return f"{px / 10000.0:,.0f}만"
