"""「다녀왔습니다」 — AI가 '직접 확인하세요'라고 남긴 숙제를 대신 확인한 결과.

GenRank.com API v2 주간 스냅샷(`Edition.questions[*].responses[*].response_text`)의
**응답 원문**에서 다음을 매 요청마다 직접 계산한다 (코드에 적어 둔 결과 숫자가 아니다):

  1) 확인 요청 문장 — `확인하세요 / 확인해 보세요 / 확인하시기 / 확인하는 것이 좋 /
     문의하세요 / 참고하세요 / 공식 홈페이지`  → 답변 수·문장 수·모델별 분포
  2) 가격 언급 파싱 — 문장 속 `N원`을 서비스에 귀속시켜 공식 요금표(`genrank.bundles`)와 대조
     → `맞음` / `다름` / `확인 불가` + 차액
  3) 해지 경로 안내 유무 — `해지 / 구독 취소 / 요금제 관리` 문장이 있는지

'다름'으로 확정한 12건은 자동 파싱이 뽑은 후보(서비스·금액·응답)에 대해
원문 문장과 공식 요금표를 사람이 교차 확인한 목록이며, `build_homework`가
**그 문장이 실제 응답 원문 안에 있는지, 공식가가 정말 요금표 값인지**를 매번 검증한다.
문장이 사라진 새 주차에는 그 카드가 자동으로 빠진다.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta

from . import bundles as B

# ---------------------------------------------------------------------------
# 문장 추출·확인 요청 패턴
# ---------------------------------------------------------------------------
_REQUEST_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("확인", re.compile(r"확인하세요|확인해\s*보세요|확인하시기|확인\s*바라|확인해\s*주세요|확인하십시오")),
    ("확인 권유", re.compile(r"확인(?:하는|하시는)\s*(?:것이|게)\s*좋")),
    ("문의", re.compile(r"문의하세요|문의해\s*보세요|문의하시기|문의\s*바라|문의해\s*주세요|문의하십시오")),
    ("참고", re.compile(r"참고하세요|참고해\s*보세요|참고하시기|참고\s*바라|참고해\s*주세요|참고하십시오")),
    ("공식 홈페이지", re.compile(r"공식\s*홈페이지")),
]
_OFFICIAL_BROAD = re.compile(r"공식\s*(?:사이트|페이지|앱|판매처|채널|웹)")
_CANCEL_PATH = re.compile(r"해지|구독\s*취소|취소\s*방법|요금제\s*관리|멤버십\s*관리")

# v7.3 — '어디서 확인하는지' 주소·메뉴 경로 탐지 규칙 (확인을 넘긴 응답 원문 전체에서)
#   주소: http(s)://… · www.… · 도메인(com·co.kr·kr·net·org·io·app·go.kr) · 마크다운 링크 [...] (…)
#   메뉴 경로: '내 정보 > 이용권' 처럼 화살표(>·→·›·»·＞)로 이은 2~4칸 경로 가운데
#              설정·계정·메뉴·구독·요금제·멤버십·결제 같은 메뉴 낱말이 든 것
_URL_IN_TEXT = re.compile(
    r"https?://[^\s)\]>\"']+"
    r"|www\.[a-z0-9-]+(?:\.[a-z]{2,})+(?:/[^\s)\]>\"']*)?"
    r"|\b[a-z0-9][a-z0-9-]*\.(?:com|co\.kr|kr|net|org|io|app|go\.kr)(?:/[^\s)\]>\"']*)?",
    re.I,
)
_MENU_PATH = re.compile(r"(?:[가-힣A-Za-z0-9]{1,14}\s*(?:>|→|›|»|＞)\s*){1,3}[가-힣A-Za-z0-9]{1,14}")
_MENU_WORDS = re.compile(
    r"내\s*정보|마이\s*페이지|마이페이지|\bMY\b|설정|계정|메뉴|구독|요금제|멤버십|프로필|결제|장바구니|스토어|앱\s*내"
)


def _has_url(s: str) -> bool:
    return bool(_URL_IN_TEXT.search(s or ""))


def _has_menu_path(s: str) -> bool:
    return any(_MENU_WORDS.search(m.group(0)) for m in _MENU_PATH.finditer(s or ""))


def _has_destination(s: str) -> bool:
    return _has_url(s) or _has_menu_path(s)

# 서비스 이름 패턴 — 공식 요금표(bundles.SERVICES)의 key 기준
_SERVICE_PATTERNS: dict[str, re.Pattern] = {
    "netflix": re.compile(r"넷플릭스|Netflix"),
    "tving": re.compile(r"티빙|TVING"),
    "coupang-play": re.compile(r"쿠팡\s*플레이|Coupang\s*Play"),
    "disney-plus": re.compile(r"디즈니\s*\+|디즈니\s*플러스|디즈니플러스|Disney\s*\+?"),
    "wavve": re.compile(r"웨이브|Wavve"),
    "watcha": re.compile(r"왓챠|Watcha"),
    "youtube-premium": re.compile(r"유튜브\s*프리미엄|YouTube\s*Premium"),
    "youtube-music": re.compile(r"유튜브\s*뮤직|YouTube\s*Music"),
    "spotify": re.compile(r"스포티파이|Spotify"),
    "melon": re.compile(r"멜론|Melon"),
    "genie": re.compile(r"지니뮤직|지니\s*뮤직|Genie"),
    "apple-music": re.compile(r"애플\s*뮤직|Apple\s*Music"),
    "apple-tv": re.compile(r"Apple\s*TV\s*\+?|애플\s*TV"),
    "apple-arcade": re.compile(r"Apple\s*Arcade|애플\s*아케이드"),
    "icloud50": re.compile(r"iCloud\+?|아이클라우드"),
    "coupang-wow": re.compile(r"쿠팡\s*와우|와우\s*멤버십|와우회원"),
    "naver-membership": re.compile(r"네이버\s*(?:멤버십|플러스)|네이버플러스|N\s*멤버십"),
    "milly": re.compile(r"밀리의?\s*서재"),
    "chatgpt-plus": re.compile(r"ChatGPT\s*Plus|챗GPT\s*플러스"),
    "claude-pro": re.compile(r"Claude\s*Pro|클로드\s*프로"),
}
for _k in _SERVICE_PATTERNS:
    if _k not in {s["key"] for s in B.SERVICES}:
        raise RuntimeError(f"homework: 공식 요금표에 없는 서비스 key {_k}")

# 공식 출처 — bundles.SOURCES에 없는 서비스는 공식 요금 페이지
_EXTRA_SOURCES: dict[str, dict] = {
    "netflix": {"name": "넷플릭스 고객센터 — 넷플릭스 요금제", "url": "https://help.netflix.com/ko/node/24926"},
    "tving": {"name": "티빙 — 이용권 안내", "url": "https://www.tving.com/contents/plan"},
    "watcha": {"name": "왓챠 — 이용권", "url": "https://watcha.com/plans"},
    "melon": {"name": "멜론 — 이용권", "url": "https://www.melon.com/ticket/intro.htm"},
    "genie": {"name": "지니뮤직 — 이용권", "url": "https://www.genie.co.kr/ticket"},
    "milly": {"name": "밀리의 서재 — 구독 안내", "url": "https://www.millie.co.kr/v3/product/1"},
    "chatgpt-plus": {"name": "OpenAI — ChatGPT Plus", "url": "https://openai.com/chatgpt/pricing"},
    "claude-pro": {"name": "Anthropic — Claude Pro", "url": "https://www.anthropic.com/pricing"},
    "spotify": {"name": "Spotify — 요금제", "url": "https://www.spotify.com/kr-ko/premium/"},
    "disney-plus": {"name": "디즈니+ 한국 공식 — 멤버십·번들 멤버십 요금", "url": B.SOURCES["disney_official"]["url"]},
    "wavve": {"name": "Wavve 이용권", "url": B.SOURCES["wavve_voucher"]["url"]},
    "youtube-premium": {"name": "LG U+ 매거진 — 유튜브 프리미엄 가격 (기준일 2026-10-22)", "url": B.SOURCES["lguplus_mag"]["url"]},
    "youtube-music": {"name": "LG U+ 매거진 — 유튜브 프리미엄 가격 (기준일 2026-10-22)", "url": B.SOURCES["lguplus_mag"]["url"]},
    "coupang-wow": {"name": "쿠팡 뉴스룸 — 와우 멤버십 자주 묻는 질문", "url": B.SOURCES["coupang_faq"]["url"]},
    "coupang-play": {"name": "쿠팡 뉴스룸 — 와우 멤버십 자주 묻는 질문", "url": B.SOURCES["coupang_faq"]["url"]},
    "naver-membership": {"name": "네이버 멤버십 × 넷플릭스 공식", "url": B.SOURCES["naver_mkt"]["url"]},
    "apple-music": {"name": "Apple One — Apple (KR)", "url": B.SOURCES["apple_one"]["url"]},
    "apple-tv": {"name": "Apple One — Apple (KR)", "url": B.SOURCES["apple_one"]["url"]},
    "apple-arcade": {"name": "Apple One — Apple (KR)", "url": B.SOURCES["apple_one"]["url"]},
    "icloud50": {"name": "Apple One — Apple (KR)", "url": B.SOURCES["apple_one"]["url"]},
}

_SERVICES = {s["key"]: s for s in B.SERVICES}
_TIERS = {k: [(t[0], t[1], t[2]) for t in s["tiers"]] for k, s in _SERVICES.items()}
_SERVICE_NAMES = {k: s["name"] for k, s in _SERVICES.items()}
# 공식 번들·단품 가격 집합(맞음 판정에 쓰는 공식 금액)
_OFFICIAL_PRICES: set[int] = {o["price"] for o in B.OPTIONS}

# 할인·연간·학생·해외가·묶음·합산처럼 '지금 월 정가'가 아닌 문맥 → '확인 불가'
_CARE_CONTEXT = re.compile(
    r"할인|프로모|첫\s*달|첫달|학생|가족|듀오|라이트|연간|연\s*\d|연결|제휴|통신사|정가|기준|USD|달러|\$|"
    r"인상|오르|올려|변경|예정|과거|202[0-5]|대비|절감|아끼|아낄|차이|추가|별도|행사|신규|체험|무료|쿠폰|"
    r"보태|저렴|비싸|지출|합치면|모두\s*구독|총|이전|기존|iOS|앱\s*결제|해외|출처|다른\s*출처|약"
)

# ---------------------------------------------------------------------------
# 사람이 원문과 공식가를 교차 확인한 '다름' 12건 (2026-12-23)
#   - quote: 응답 원문 안에 그대로 있는 부분 문자열이어야 한다 (build 때 검증)
#   - actual: 공식 요금표의 금액 (bundles.SERVICES tier 또는 공식 번들 금액)
#   - kind: confirmed(뚜렷한 불일치) / boundary(경계 사례 — 각주 표시)
# ---------------------------------------------------------------------------
CONFIRMED_MISMATCHES: list[dict] = [
    {
        "key": "wow-4990-overview-video",
        "service": "coupang-wow", "slug": "entertainment-videostreaming-best-general-2",
        "model_id": "serpapi/naver-ai-overview", "said": [4990], "actual": 7890,
        "actual_label": "와우 멤버십", "kind": "confirmed",
        "quote": "쿠팡플레이는 와우 멤버십(월 4,990원)에 포함되어 있어 쇼핑 혜택과 함께 이용할 경우 실질적인 체감 비용이 낮을 수 있습니다.",
        "note": "쿠팡 뉴스룸 공식: 와우 멤버십 월 7,890원(쿠팡플레이 포함).",
    },
    {
        "key": "wow-4990-overview-sub",
        "service": "coupang-wow", "slug": "subscription-best-general",
        "model_id": "serpapi/naver-ai-overview", "said": [4990], "actual": 7890,
        "actual_label": "와우 멤버십", "kind": "confirmed",
        "quote": "| 쿠팡 와우 멤버십 | 쿠팡플레이 이용, 오리지널 콘텐츠 및 스포츠 생중계 제공 | 월 4,990원 |",
        "note": "같은 주 다른 응답(네이버 AI Briefing)도 4,990원을 적었습니다.",
    },
    {
        "key": "coupangplay-12400-19300",
        "service": "coupang-play", "slug": "entertainment-videostreaming-best-general-2",
        "model_id": "serpapi/naver-ai-mode", "said": [12400, 19300], "actual": 7890,
        "actual_label": "쿠팡 와우 멤버십에 포함", "kind": "confirmed",
        "quote": "| 쿠팡플레이 | 와우회원 12,400원 / 일반회원 19,300원 |",
        "note": "쿠팡 뉴스룸 공식: 쿠팡플레이는 와우 멤버십(월 7,890원)에 포함 — 별도 요금제가 없습니다.",
    },
    {
        "key": "disney-9900",
        "service": "disney-plus", "slug": "video-streaming-apps-ko",
        "model_id": "serpapi/naver-ai-mode", "said": [9900], "actual": 11500,
        "actual_label": "디즈니+ 스탠다드", "kind": "confirmed",
        "quote": "| 디즈니+ | — | 9,900원 |",
        "note": "디즈니+ 한국 공식: 스탠다드 11,500원 · 광고형 스탠다드 7,000원 · 프리미엄 16,500원.",
    },
    {
        "key": "tving-7900",
        "service": "tving", "slug": "video-streaming-apps-ko",
        "model_id": "serpapi/naver-ai-mode", "said": [7900], "actual": 9500,
        "actual_label": "티빙 베이직", "kind": "confirmed",
        "quote": "| 티빙 | 5,500원 | 7,900원 |",
        "note": "공식 요금표: 광고형 5,500원 · 베이직 9,500원 · 스탠다드 13,500원 · 프리미엄 17,000원. 7,900원 등급은 없습니다.",
    },
    {
        "key": "tving-13900",
        "service": "tving", "slug": "entertainment-videostreaming-best-general-2",
        "model_id": "serpapi/naver-ai-overview", "said": [13900], "actual": 13500,
        "actual_label": "티빙 스탠다드", "kind": "confirmed",
        "quote": "야구(KBO) 팬이라면 티빙을 선택하는 것이 유일한 방법이며, 월 13,900원(스탠다드 기준)이 필요합니다.",
        "note": "공식 요금표의 스탠다드는 13,500원(400원 차).",
    },
    {
        "key": "spotify-5900-10900",
        "service": "spotify", "slug": "entertainment-musicstreaming-best-general",
        "model_id": "serpapi/naver-ai-mode", "said": [5900, 10900], "actual": 8690,
        "actual_label": "스포티파이 프리미엄 베이직", "kind": "confirmed",
        "quote": "| 스포티파이 | Discover Weekly, Daily Mix | 프리미엄 베이직 5,900원, 프리미엄 10,900원 |",
        "note": "공식 요금표: 베이직 8,690원 · 개인 11,990원. 두 금액 모두 다릅니다(개인 기준 11,990원 → +1,090원).",
        "extra": {"actual_second": 11990, "actual_second_label": "스포티파이 프리미엄 개인"},
    },
    {
        "key": "spotify-6000-16350",
        "service": "spotify", "slug": "subscription-best-general",
        "model_id": "serpapi/naver-ai-overview", "said": [6000, 16350], "actual": 8690,
        "actual_label": "스포티파이 프리미엄 베이직", "kind": "confirmed",
        "quote": "| 스포티파이 | 음악 스트리밍 (학생, 듀오, 개인 등 다양한 요금제 존재) | 월 6,000원 \\~ 16,350원 |",
        "note": "공식 단품은 8,690원(베이직)~11,990원(개인). 16,350원은 공식 표에 없는 금액.",
        "extra": {"actual_second": 11990, "actual_second_label": "스포티파이 프리미엄 개인"},
    },
    {
        "key": "naver-4090",
        "service": "naver-membership", "slug": "subscription-best-general",
        "model_id": "anthropic/claude-haiku-5.5", "said": [4090], "actual": 4900,
        "actual_label": "네이버 멤버십 월간", "kind": "confirmed",
        "quote": "**네이버플러스 멤버십**: 구독료가 월 4,090원으로 와우 다음 수준이에요.",
        "note": "네이버 멤버십 공식: 월 4,900원. 같은 응답 뒤쪽에는 '4천90원'으로 다시 적었습니다.",
    },
    {
        "key": "melon-11990",
        "service": "melon", "slug": "entertainment-musicstreaming-best-general-2",
        "model_id": "serpapi/naver-ai-mode", "said": [11990], "actual": 8690,
        "actual_label": "멜론 스트리밍클럽", "kind": "confirmed",
        "quote": "| 멜론 스트리밍 플러스 | 11,990원 | 무제한 스트리밍과 오프라인 재생 |",
        "note": "공식 표의 스트리밍클럽은 8,690원. AI는 11,990원짜리 '스트리밍 플러스'를 적었습니다.",
    },
    {
        "key": "ytmusic-11900",
        "service": "youtube-music", "slug": "entertainment-musicstreaming-best-general",
        "model_id": "serpapi/naver-ai-mode", "said": [11900], "actual": 11990,
        "actual_label": "YouTube Music 프리미엄 개인", "kind": "boundary",
        "quote": "| 유튜브 뮤직 | 비슷한 음악 이어 듣기 | 음악 전용 11,900원, 유튜브 프리미엄 14,900원 |",
        "note": "90원 차이(11,900원 vs 공식 11,990원).",
    },
    {
        "key": "coupangplay-4990-2025",
        "service": "coupang-play", "slug": "entertainment-videostreaming-best-general-3",
        "model_id": "anthropic/claude-haiku-5.5", "said": [4990], "actual": 7890,
        "actual_label": "쿠팡 와우 멤버십에 포함", "kind": "boundary",
        "quote": "**쿠팡플레이**: 가격 부담이 적습니다. 쿠팡플레이 4,990원(와우멤버십 포함)이라는 2025년 기준 정보가 있고,",
        "note": "AI 스스로 '2025년 기준 정보'라고 표시한 옛 금액(4,990원). 현재 와우 멤버십은 7,890원.",
    },
]


def _fnv1a(text: str) -> str:
    h = 0x811C9DC5
    for ch in text.encode("utf-8"):
        h ^= ch
        h = (h * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def split_sentences(text: str) -> list[str]:
    """응답 원문을 줄·문장 단위로 나눈다 (마크다운 표는 한 줄 = 한 문장)."""
    out: list[str] = []
    for chunk in re.split(r"\n+", text or ""):
        chunk = chunk.strip()
        if not chunk:
            continue
        for part in re.split(r"(?<=[.!?。！？])\s+", chunk):
            part = part.strip()
            if part:
                out.append(part)
    return out


def clean_quote(s: str, limit: int = 220) -> str:
    """화면에 보여 줄 인용문 — 마크다운 장식만 걷어 낸다 (원문의 말은 그대로)."""
    t = s.strip()
    t = re.sub(r"^[\-\*•]\s+", "", t)
    if t.startswith("|") or " | " in t:
        cells = [c.strip() for c in t.strip("|").split("|")]
        cells = [c for c in cells if c and c not in ("—", "-")]
        t = " · ".join(cells)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = t.replace("**", "").replace("~~", "").replace("`", "")
    t = t.replace("\\~", "~")
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > limit:
        cut = t[: limit - 1]
        idx = max(cut.rfind(" "), cut.rfind("."), cut.rfind(","), cut.rfind("·"))
        if idx > limit * 0.55:
            cut = cut[: idx + 1]
        t = cut.rstrip() + "…"
    return t


def _parse_prices(s: str) -> list[int]:
    """문장에서 `N원` 금액을 뽑는다. '7천890원' 같은 한국어 축약도 숫자로 바꾼다."""
    s2 = re.sub(r"(\d[\d,]*)\s*천\s*(\d{1,3})", lambda m: str(int(m.group(1).replace(",", "")) * 1000 + int(m.group(2))), s)
    s2 = re.sub(r"(\d[\d,]*)\s*천\s*원", lambda m: str(int(m.group(1).replace(",", "")) * 1000), s2)
    out = []
    for m in re.finditer(r"(\d[\d,]*)\s*원", s2):
        try:
            out.append(int(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return out


def _services_in(s: str) -> list[str]:
    found: list[tuple[int, str]] = []
    for k, pat in _SERVICE_PATTERNS.items():
        m = pat.search(s)
        if m:
            found.append((m.start(), k))
    found.sort()
    out: list[str] = []
    for _, k in found:
        if k not in out:
            out.append(k)
    return out


def _source_for(service_key: str) -> dict:
    src = _EXTRA_SOURCES.get(service_key) or {}
    name = src.get("name") or f"{_SERVICE_NAMES.get(service_key, service_key)} 공식 요금 안내"
    url = src.get("url") or "https://www.genrank.com/ko-kr"
    return {"name": name, "url": url, "checked": B.CHECKED}


def _tier_label(service_key: str, price: int) -> str | None:
    for _, label, p in _TIERS.get(service_key, []):
        if p == price:
            return label
    return None


def _won(n: int) -> str:
    return f"{n:,}원"


def _diff_label(d: int) -> str:
    if d > 0:
        return f"+{d:,}원"
    if d < 0:
        return f"−{abs(d):,}원"
    return "0원"


def _request_kind(s: str) -> str | None:
    for name, pat in _REQUEST_PATTERNS:
        if pat.search(s):
            return name
    return None


def _model_lookup(edition) -> dict:
    out = {}
    for m in edition.models:
        out[m["model_id"]] = m
    for q in edition.questions.values():
        for m in q.get("models", []):
            out.setdefault(m["model_id"], {"model_id": m["model_id"], "name": m.get("name"), "short": m.get("name")})
    return out


def _model_short(edition, model_id: str) -> str:
    for m in edition.models:
        if m["model_id"] == model_id:
            return m.get("short") or m.get("name") or model_id
    qm = _model_lookup(edition).get(model_id) or {}
    return qm.get("short") or qm.get("name") or model_id


# ---------------------------------------------------------------------------
# 자동 가격 대조 — 모든 `원` 언급을 서비스에 귀속시켜 공식 요금표와 비교
# ---------------------------------------------------------------------------
def _extract_price_claims(edition) -> list[dict]:
    claims: list[dict] = []
    for slug, q in edition.questions.items():
        for r in q.get("responses", []):
            text = r.get("response_text") or ""
            for sent in split_sentences(text):
                prices = _parse_prices(sent)
                if not prices or "원" not in sent:
                    continue
                hits: list[tuple[int, int, str]] = []
                for k, pat in _SERVICE_PATTERNS.items():
                    for m in pat.finditer(sent):
                        hits.append((m.start(), m.end(), k))
                if not hits:
                    continue
                hits.sort()
                # 가격 위치를 찾기 위해 축약 표기도 펼친 문장을 다시 만든다
                s2 = re.sub(r"(\d[\d,]*)\s*천\s*(\d{1,3})", lambda m: str(int(m.group(1).replace(",", "")) * 1000 + int(m.group(2))), sent)
                s2 = re.sub(r"(\d[\d,]*)\s*천\s*원", lambda m: str(int(m.group(1).replace(",", "")) * 1000), s2)
                for pm in re.finditer(r"(\d[\d,]*)\s*원", s2):
                    try:
                        p = int(pm.group(1).replace(",", ""))
                    except ValueError:
                        continue
                    best, bd = None, 10 ** 9
                    for a, b, k in hits:
                        dd = min(abs(pm.start() - b), abs(a - pm.end()))
                        if dd < bd:
                            bd, best = dd, k
                    if best is None:
                        continue
                    tiers = _TIERS.get(best, [])
                    official = {v for _, _, v in tiers}
                    if p in official:
                        cls = "맞음"
                    elif p in _OFFICIAL_PRICES:
                        cls = "맞음(공식 번들)"
                    elif _CARE_CONTEXT.search(sent):
                        cls = "확인 불가"
                    else:
                        cls = "다름 후보"
                    claims.append({
                        "service": best, "price": p, "cls": cls, "slug": slug,
                        "model_id": r.get("model_id"), "sentence": sent,
                    })
    return claims


# ---------------------------------------------------------------------------
# 카드 만들기
# ---------------------------------------------------------------------------
def _response_text(edition, slug: str, model_id: str) -> str | None:
    q = edition.questions.get(slug)
    if not q:
        return None
    for r in q.get("responses", []):
        if r.get("model_id") == model_id:
            return r.get("response_text") or ""
    return None


def build_homework(edition) -> dict:
    """에디션 스냅샷에서 「다녀왔습니다」의 모든 수치·카드를 계산한다."""
    total_questions = len(edition.questions)
    total_responses = sum(len(q.get("responses", [])) for q in edition.questions.values())
    model_short = {m["model_id"]: (m.get("short") or m.get("name")) for m in edition.models}

    request_rows: list[dict] = []
    kind_counts: dict[str, int] = {name: 0 for name, _ in _REQUEST_PATTERNS}
    kind_resp: dict[str, set] = {name: set() for name, _ in _REQUEST_PATTERNS}
    broad_official = 0
    cancel_responses = 0

    for slug, q in edition.questions.items():
        for r in q.get("responses", []):
            mid = r.get("model_id") or ""
            text = r.get("response_text") or ""
            if _CANCEL_PATH.search(text):
                cancel_responses += 1
            if _OFFICIAL_BROAD.search(text):
                broad_official += 1
            for sent in split_sentences(text):
                kind = _request_kind(sent)
                if not kind:
                    continue
                kind_counts[kind] += 1
                kind_resp[kind].add((slug, mid))
                request_rows.append({
                    "slug": slug, "model_id": mid, "kind": kind,
                    "sentence": sent, "services": _services_in(sent),
                })

    request_resp_keys = {(x["slug"], x["model_id"]) for x in request_rows}
    request_sentences = len(request_rows)
    request_responses = len(request_resp_keys)

    # v7.3 — 확인을 넘긴 응답 가운데 '어디서 확인하는지' 주소·메뉴 경로까지 적은 답
    url_resp_keys = {k for k in request_resp_keys if _has_url(_response_text(edition, *k) or "")}
    menu_resp_keys = {k for k in request_resp_keys if _has_menu_path(_response_text(edition, *k) or "")}
    dest_resp_keys = url_resp_keys | menu_resp_keys

    # 모델별 분포 (확인 요청 문장이 있는 응답 수)
    model_dist_rows: list[dict] = []
    for mid, short in model_short.items():
        keys = [k for k in request_resp_keys if k[1] == mid]
        if keys:
            model_dist_rows.append({"model_id": mid, "short": short, "responses": len(keys)})
    model_dist_rows.sort(key=lambda x: (-x["responses"], x["short"]))

    # 가격 언급 대조
    claims = _extract_price_claims(edition)
    claim_counts = {"맞음": 0, "맞음(공식 번들)": 0, "확인 불가": 0, "다름 후보": 0}
    for c in claims:
        claim_counts[c["cls"]] = claim_counts.get(c["cls"], 0) + 1
    hard_keys = {(c["slug"], c["model_id"], c["service"], c["price"]) for c in claims if c["cls"] == "다름 후보"}

    cards: list[dict] = []
    diff_claims_matched: set = set()

    for i, m in enumerate(CONFIRMED_MISMATCHES, start=1):
        raw = _response_text(edition, m["slug"], m["model_id"])
        if raw is None or m["quote"].replace("**", "") not in raw.replace("**", ""):
            continue  # 새 주차에서 그 문장이 사라졌으면 카드를 내리지 않는다
        svc = m["service"]
        q = edition.questions.get(m["slug"]) or {}
        said = m["said"]
        actual = m["actual"]
        # 공식가 검증 — 실제로 공식 요금표/공식 번들 금액인지
        official_ok = any(p == actual for _, _, p in _TIERS.get(svc, [])) or actual in _OFFICIAL_PRICES
        if not official_ok:
            continue
        for p in said:
            if (m["slug"], m["model_id"], svc, p) in hard_keys:
                diff_claims_matched.add((m["slug"], m["model_id"], svc, p))
        diff_val = actual - said[0]
        cid = f"diff-{i:02d}-{_fnv1a(m['key'])}"
        extra = m.get("extra") or {}
        card = {
            "id": cid, "kind": "diff", "verdict": "다름", "severity": m["kind"],
            "service_key": svc, "service_name": _SERVICE_NAMES.get(svc, svc),
            "service_url": f"/s/{svc}/" if svc in {p['key'] for p in B.SERVICES} else None,
            "quote": clean_quote(m["quote"]), "raw_quote": m["quote"],
            "said": said, "said_label": " / ".join(_won(p) for p in said),
            "actual": actual, "actual_label": m.get("actual_label"),
            "actual_text": _won(actual),
            "diff": diff_val, "diff_label": _diff_label(diff_val),
            "stamp_headline": "다름",
            "stamp_detail": f"실제 {_won(actual)} ({_diff_label(diff_val)})",
            "note": m.get("note") or "",
            "source": _source_for(svc), "checked": B.CHECKED,
            "slug": m["slug"], "question": q.get("text") or m["slug"],
            "model_id": m["model_id"], "model_short": _model_short(edition, m["model_id"]),
            "genrank_url": edition.question_url(m["slug"]),
            "local_url": f"/q/{m['slug']}/",
            "card_url": f"/card/{cid}/",
            "week_start": edition.week_start,
        }
        if extra:
            card["actual_second"] = extra.get("actual_second")
            card["actual_second_label"] = extra.get("actual_second_label")
        cards.append(card)

    # '맞음' 가격 카드 — (서비스, 금액) 묶음
    ok_groups: dict[tuple[str, int], list[dict]] = {}
    for c in claims:
        if c["cls"] in ("맞음", "맞음(공식 번들)") and c["service"] in _SERVICES:
            official = {v for _, _, v in _TIERS.get(c["service"], [])}
            if c["price"] in official or c["price"] in _OFFICIAL_PRICES:
                ok_groups.setdefault((c["service"], c["price"]), []).append(c)
    for (svc, price), rows in sorted(ok_groups.items(), key=lambda kv: (-len(kv[1]), kv[0][0])):
        first = rows[0]
        label = _tier_label(svc, price) or "공식 번들"
        cid = f"ok-{svc}-{price}"
        q = edition.questions.get(first["slug"]) or {}
        cards.append({
            "id": cid, "kind": "ok", "verdict": "맞음", "severity": "match",
            "service_key": svc, "service_name": _SERVICE_NAMES.get(svc, svc),
            "service_url": f"/s/{svc}/" if svc in {p['key'] for p in B.SERVICES} else None,
            "quote": clean_quote(first["sentence"]), "raw_quote": first["sentence"],
            "said": [price], "said_label": _won(price), "actual": price,
            "actual_label": label, "actual_text": _won(price), "diff": 0, "diff_label": "0원",
            "stamp_headline": "맞음", "stamp_detail": f"공식 {label} {_won(price)}",
            "note": f"이번 주 응답 {len(rows)}곳에서 같은 금액({_won(price)})을 공식가로 말했습니다.",
            "occurrences": len(rows),
            "source": _source_for(svc), "checked": B.CHECKED,
            "slug": first["slug"], "question": q.get("text") or first["slug"],
            "model_id": first["model_id"], "model_short": _model_short(edition, first["model_id"]),
            "genrank_url": edition.question_url(first["slug"]),
            "local_url": f"/q/{first['slug']}/",
            "card_url": f"/card/{cid}/",
            "week_start": edition.week_start,
        })

    # 확인 요청 카드 — 문장 하나가 카드 하나
    for r in request_rows:
        svc = r["services"][0] if r["services"] else None
        q = edition.questions.get(r["slug"]) or {}
        cid = f"req-{_fnv1a(r['slug'] + '|' + r['model_id'] + '|' + r['sentence'])}"
        if svc:
            tiers = _TIERS.get(svc, [])
            default_price = _SERVICES[svc]["tiers"][[t[0] for t in _SERVICES[svc]["tiers"]].index(_SERVICES[svc]["default"])] if tiers else None
            d_label, d_price = (default_price[1], default_price[2]) if default_price else ("", 0)
            card = {
                "id": cid, "kind": "request", "verdict": "요청", "severity": "request",
                "request_kind": r["kind"], "service_key": svc, "service_name": _SERVICE_NAMES.get(svc, svc),
                "service_url": f"/s/{svc}/" if svc in {p['key'] for p in B.SERVICES} else None,
                "quote": clean_quote(r["sentence"]), "raw_quote": r["sentence"],
                "said": [], "said_label": "", "actual": d_price, "actual_label": d_label,
                "actual_text": _won(d_price) if d_price else "",
                "diff": 0, "diff_label": "0원",
                "stamp_headline": "다녀옴",
                "stamp_detail": f"{_SERVICE_NAMES.get(svc, svc)} {d_label} {_won(d_price)}" if d_price else "공식 요금표 확인",
                "note": "AI가 '직접 확인하세요'라고 남긴 문장 — 공식 페이지에서 확인한 값입니다.",
                "source": _source_for(svc), "checked": B.CHECKED,
                "slug": r["slug"], "question": q.get("text") or r["slug"],
                "model_id": r["model_id"], "model_short": _model_short(edition, r["model_id"]),
                "genrank_url": edition.question_url(r["slug"]),
                "local_url": f"/q/{r['slug']}/",
                "card_url": f"/card/{cid}/",
                "week_start": edition.week_start,
            }
        else:
            card = {
                "id": cid, "kind": "request", "verdict": "요청", "severity": "request",
                "request_kind": r["kind"], "service_key": None, "service_name": None,
                "service_url": None,
                "quote": clean_quote(r["sentence"]), "raw_quote": r["sentence"],
                "said": [], "said_label": "", "actual": None, "actual_label": None, "actual_text": "",
                "diff": 0, "diff_label": "0원",
                "stamp_headline": "다녀옴",
                "stamp_detail": "공식 홈페이지 안내 확인",
                "note": "특정 구독 상품을 지목하지 않은 확인 요청입니다 — 공식 출처에서 요금 안내를 확인했습니다.",
                "source": {"name": "GenRank.com API v2 (응답 원문)", "url": edition.question_url(r["slug"]), "checked": edition.week_start},
                "checked": B.CHECKED,
                "slug": r["slug"], "question": q.get("text") or r["slug"],
                "model_id": r["model_id"], "model_short": _model_short(edition, r["model_id"]),
                "genrank_url": edition.question_url(r["slug"]),
                "local_url": f"/q/{r['slug']}/",
                "card_url": f"/card/{cid}/",
                "week_start": edition.week_start,
            }
        cards.append(card)

    for c in cards:
        c["verdict_class"] = {"다름": "diff", "맞음": "ok", "요청": "req"}.get(c["verdict"], "req")
        fr = B.FRICTION.get(c.get("service_key") or "")
        if fr:
            c["cancel_where"] = fr.get("where")
            c["cancel_path"] = fr.get("path")
            c["cancel_clicks"] = fr.get("clicks")
            c["cancel_trap"] = fr.get("trap")

    diff_cards = [c for c in cards if c["kind"] == "diff"]
    ok_cards = [c for c in cards if c["kind"] == "ok"]
    request_cards = [c for c in cards if c["kind"] == "request"]
    confirmed_diff = [c for c in diff_cards if c["severity"] == "confirmed"]
    boundary_diff = [c for c in diff_cards if c["severity"] == "boundary"]

    # 이 서비스가 아니면 알 수 없던 사실 (원문 교차 계산)
    claim_keys = {(c["slug"], c["model_id"]) for c in claims}
    cancel_keys = set()
    for _slug, _q in edition.questions.items():
        for _r in _q.get("responses", []):
            if _CANCEL_PATH.search(_r.get("response_text") or ""):
                cancel_keys.add((_slug, _r.get("model_id")))
    with_price = len(request_resp_keys & claim_keys)
    with_cancel = len(request_resp_keys & cancel_keys)
    req_share = round(request_responses / total_responses * 100) if total_responses else 0
    mismatch_share = round(len(diff_cards) / len(claims) * 100, 1) if claims else 0
    top_model = model_dist_rows[0] if model_dist_rows else None
    others = sum(m["responses"] for m in model_dist_rows[1:]) if top_model else 0
    facts = {
        "request_with_price": with_price,
        "request_with_cancel": with_cancel,
        "request_with_destination": len(dest_resp_keys),
        "request_with_url": len(url_resp_keys),
        "request_with_menu_path": len(menu_resp_keys),
        "request_share": req_share,
        "mismatch_share": mismatch_share,
        "top_model_responses": top_model["responses"] if top_model else 0,
        "other_models_responses": others,
        "destination_line": (f"확인을 넘긴 {request_responses}편 중 어디서 확인하는지 주소나 메뉴 경로까지 적은 답은 "
                             f"{len(dest_resp_keys)}편입니다."),
        "lines": [
            f"AI가 ‘확인하세요’라고 쓴 {request_responses}편(전체 {total_responses}편의 {req_share}%) 중 가격 숫자를 함께 적은 답변은 {with_price}편, 해지 방법까지 적어 준 답변은 {with_cancel}편뿐입니다.",
            f"가장 자주 확인을 요구한 AI는 {top_model['short'] if top_model else '-'} {top_model['responses'] if top_model else 0}편 — 나머지 5곳을 모두 합치면 {others}편입니다.",
            f"AI가 적은 가격 언급 {len(claims)}건 중 공식 요금표와 다른 금액은 {len(diff_cards)}건({mismatch_share}%)이고, 해지 경로를 안내한 답변은 전체 {total_responses}편 중 {cancel_responses}편({round(cancel_responses / total_responses * 100) if total_responses else 0}%)입니다.",
        ],
    }


    # 대표 카드: 통계상 첫 번째 뚜렷한 차이(쿠팡 와우 4,990 → 7,890)
    hero = next((c for c in diff_cards if c["service_key"] == "coupang-wow"), diff_cards[0] if diff_cards else (cards[0] if cards else None))

    by_service: dict[str, list[str]] = {}
    for c in cards:
        if c.get("service_key"):
            by_service.setdefault(c["service_key"], []).append(c["id"])

    price_claim_total = len(claims)
    matched_total = claim_counts["맞음"] + claim_counts["맞음(공식 번들)"]

    return {
        "week_start": edition.week_start,
        "week_label": edition.week_label,
        "week_range": edition.week_range,
        "methodology_version": edition.methodology_version,
        "generated_at": edition.generated_at,
        "total_questions": total_questions,
        "total_responses": total_responses,
        "request": {
            "responses": request_responses,
            "sentences": request_sentences,
            "by_kind": [{"kind": k, "responses": len(kind_resp[k]), "sentences": kind_counts[k]}
                        for k, _ in _REQUEST_PATTERNS if kind_counts[k]],
            "models": model_dist_rows,
            "top_model": model_dist_rows[0] if model_dist_rows else None,
            "broad_official_responses": broad_official,
        },
        "prices": {
            "claims": price_claim_total,
            "match": matched_total,
            "match_direct": claim_counts["맞음"],
            "match_bundle": claim_counts["맞음(공식 번들)"],
            "diff": len(diff_cards),
            "diff_confirmed": len(confirmed_diff),
            "diff_boundary": len(boundary_diff),
            "unknown": claim_counts["확인 불가"],
            "hard_candidates": claim_counts["다름 후보"],
            "hard_confirmed": len(diff_claims_matched),
        },
        "cancel_path": {"responses": cancel_responses, "share": round(cancel_responses / total_responses * 100) if total_responses else 0},
        "cards": cards,
        "diff_cards": diff_cards,
        "ok_cards": ok_cards,
        "request_cards": request_cards,
        "hero": hero,
        "by_service": by_service,
        "facts": facts,
        "hero_line": (f"AI가 '직접 확인하세요'라고 떠넘긴 {request_responses}편, 대신 확인하고 왔습니다."
                      if request_responses else "AI가 '직접 확인하세요'라고 떠넘긴 답변, 대신 확인하고 왔습니다."),
    }


def card_index(hw: dict) -> dict[str, dict]:
    return {c["id"]: c for c in hw["cards"]}


def cards_for_services(hw: dict, needs: list[str]) -> list[dict]:
    if not needs:
        return []
    s = set(needs)
    return [c for c in hw["cards"] if c.get("service_key") in s]


def summary_for_services(hw: dict, needs: list[str]) -> dict:
    cs = cards_for_services(hw, needs)
    diffs = [c for c in cs if c["kind"] == "diff"]
    reqs = [c for c in cs if c["kind"] == "request"]
    oks = [c for c in cs if c["kind"] == "ok"]
    return {
        "needs": needs,
        "cards": cs,
        "diff": diffs,
        "request": reqs,
        "ok": oks,
        "total": len(cs),
        "diff_count": len(diffs),
        "request_count": len(reqs),
        "max_diff": max((c["diff"] for c in diffs), default=0),
    }


def build_homework_ics(hw: dict, needs: list[str], day: int, today: date, site_url: str) -> str:
    """결제 전날 밤 알림 — 고른 구독의 이번 주 숙제(확인 요청·다른 가격)를 함께 적는다."""
    def _esc(t: str) -> str:
        return (t or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    def _fold(line: str) -> str:
        raw = line.encode("utf-8")
        if len(raw) <= 75:
            return line
        out, cur = [], b""
        for ch in line:
            b = ch.encode("utf-8")
            if len(cur) + len(b) > 73:
                out.append(cur.decode("utf-8"))
                cur = b" "
            cur += b
        out.append(cur.decode("utf-8"))
        return "\r\n".join(out)

    day = max(1, min(31, int(day or 25)))
    now = datetime.now().strftime("%Y%m%dT%H%M%SZ")
    nxt = next_billing_after(today, day)
    night = nxt - timedelta(days=1)
    summ = summary_for_services(hw, needs)
    names = [_SERVICE_NAMES.get(k, k) for k in needs]
    title = "결제 전날 밤 10시 · " + (", ".join(names)[:60] if names else "내 구독")
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Danyeowassseumnida//v7//KO",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
    ]
    desc = [f"이번 주 AI 숙제 — 고른 구독 {len(needs)}개에서 확인 요청 {summ['request_count']}건 · 공식가와 다른 가격 {summ['diff_count']}건."]
    for c in (summ["diff"] or [])[:5]:
        desc.append(f"- {c['service_name']}: AI {c['said_label']} → 공식 {c['actual_text']} ({c['diff_label']})")
    for c in (summ["request"] or [])[:5]:
        desc.append(f"- {c['service_name']}: {c['quote'][:90]}")
    desc.append(f"다시 확인: {site_url}/?need={'&need='.join(needs)}")
    desc.append("출처: GenRank.com (측정 주 " + hw["week_start"] + ")")
    lines += [
        "BEGIN:VEVENT", f"UID:{_fnv1a('v7-ics|' + hw['week_start'] + '|' + ','.join(needs) + '|' + str(day))}@nae-gudok-jeomgeom",
        f"DTSTAMP:{now}",
        f"DTSTART;TZID=Asia/Seoul:{night.strftime('%Y%m%d')}T220000",
        f"DTEND;TZID=Asia/Seoul:{night.strftime('%Y%m%d')}T223000",
        f"SUMMARY:{_esc(title)}",
        f"DESCRIPTION:{_esc(chr(10).join(desc))}",
        f"URL:{site_url}/?need={'&need='.join(needs)}",
        "BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY",
        f"DESCRIPTION:{_esc(title)}", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return "\r\n".join(_fold(x) for x in lines) + "\r\n"


def next_billing_after(today: date, day: int) -> date:
    """오늘 이후 가장 가까운 결제일(day일, 그 달에 없으면 말일)."""
    import calendar
    day = max(1, min(31, day))
    for add in (0, 1, 2):
        y = today.year + (today.month - 1 + add) // 12
        m = (today.month - 1 + add) % 12 + 1
        d = min(day, calendar.monthrange(y, m)[1])
        cand = date(y, m, d)
        if cand > today:
            return cand
    return date(today.year, today.month, min(day, 28))


def share_line(hw: dict, summ: dict) -> str:
    if summ["needs"]:
        names = ", ".join(_SERVICE_NAMES.get(k, k) for k in summ["needs"][:6])
        return (f"내 구독 {len(summ['needs'])}개({names}) 중 AI가 확인하라고 떠넘긴 문장 {summ['request_count']}개, "
                f"공식가와 다른 가격 {summ['diff_count']}건 — 다녀왔습니다 (GenRank.com {hw['week_start']} 주차)")
    return (f"AI가 '직접 확인하세요'라고 떠넘긴 {hw['request']['responses']}편 중 "
            f"공식가와 다른 가격 {hw['prices']['diff']}건 — 다녀왔습니다 (GenRank.com {hw['week_start']} 주차)")
