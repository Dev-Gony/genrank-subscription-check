"""설정 — 구독 판결서 (GenRank.com 공모전 2027 개발 트랙 출품작).

모든 상수(서비스 목록, 카테고리, 링크, 환경 설정)를 한 곳에 둔다.
GenRank.com API 키는 서버 환경변수(GENRANK_API_KEY)에서만 읽고 절대 화면·저장소에 쓰지 않는다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

APP_NAME = "다녀왔습니다"
APP_TAGLINE = "AI가 '직접 확인하세요'라고 한 것, 대신 확인하고 왔습니다"
ATTRIBUTION = "출처: GenRank.com"
GENRANK_HOME = "https://www.genrank.com/ko-kr"
GENRANK_CONTEST = "https://www.genrank.com/ko-kr/contest"
GENRANK_API_DOCS = "https://www.genrank.com/data/api"
GENRANK_METHODOLOGY = "https://www.genrank.com/ko-kr/methodology"

# GenRank.com 공개 페이지 주소 규칙 (2026-12-21 브라우저에서 확인)
GENRANK_CATEGORY_URL = "https://www.genrank.com/ko-kr/c/{key}"
GENRANK_ENTITY_URL = "https://www.genrank.com/ko-kr/e/{slug}"
GENRANK_QUESTION_URL = "https://www.genrank.com/ko-kr/q/{slug}"

# AI 심사위원이 보는 항목에 맞춘 문구 — AI 순위를 품질·판매 순위처럼 쓰지 않는다.
RANK_DISCLAIMER = (
    "GenRank.com 지수는 주요 AI 서비스 6곳의 답변에서 브랜드가 얼마나 자주, "
    "얼마나 앞서 언급됐는지를 나타내는 값입니다. 제품의 품질이나 판매 순위가 아닙니다."
)

# ---------------------------------------------------------------------------
# 카테고리 — 구독 점검에 직접 쓰는 5개
# ---------------------------------------------------------------------------
CATEGORIES = [
    {
        "key": "software-entertainment-videostreaming",
        "name": "영상 스트리밍 앱",
        "short": "영상 스트리밍",
        "note": "드라마·예능·영화를 보는 OTT 구독을 비교하는 질문 7개",
    },
    {
        "key": "software-entertainment-musicstreaming",
        "name": "음악 스트리밍 앱",
        "short": "음악 스트리밍",
        "note": "무제한 듣기·다운로드 구독을 비교하는 질문 6개",
    },
    {
        "key": "services-subscription",
        "name": "멤버십 및 구독 박스",
        "short": "멤버십·구독",
        "note": "한 달 정기결제로 쓰는 멤버십·배송·정기구독 질문 5개",
    },
    {
        "key": "content-online",
        "name": "콘텐츠 플랫폼",
        "short": "전자책·콘텐츠",
        "note": "전자책·오디오북처럼 콘텐츠를 구독하는 질문 4개",
    },
    {
        "key": "software-ai-assistants",
        "name": "AI 어시스턴트",
        "short": "AI 어시스턴트",
        "note": "ChatGPT Plus·Claude Pro 같은 월 구독 AI 서비스를 비교하는 질문 7개",
    },
]
CATEGORY_BY_KEY = {c["key"]: c for c in CATEGORIES}

# ---------------------------------------------------------------------------
# 구독 서비스 프리셋 — GenRank.com 한국어 색인에 실제로 있는 브랜드만
# price: 2026년 12월 공개 요금 기본값(원). 화면에서 사용자가 직접 고친다.
# ---------------------------------------------------------------------------
PRESETS = [
    {
        "key": "netflix", "name": "넷플릭스", "entity": "넷플릭스", "category": "software-entertainment-videostreaming",
        "group": "video", "price": 13500, "price_label": "스탠다드 13,500원", "day": 22,
        "price_note": "2026-11 공식 요금(스탠다드). 광고형은 7,000원",
    },
    {
        "key": "youtube-premium", "name": "유튜브 프리미엄", "entity": "유튜브-프리미엄", "category": "software-entertainment-musicstreaming",
        "group": "video", "price": 14900, "price_label": "개인 14,900원", "day": 25,
        "price_note": "2026-11 공식 요금. 라이트 8,500원, 유튜브 뮤직만 11,990원",
    },
    {
        "key": "tving", "name": "티빙", "entity": "tving", "category": "software-entertainment-videostreaming",
        "group": "video", "price": 13500, "price_label": "스탠다드 13,500원", "day": 12,
        "price_note": "2026-11 공식 요금. 베이직 9,500원·광고형 5,500원",
    },
    {
        "key": "coupang-play", "name": "쿠팡플레이", "entity": "쿠팡플레이", "category": "software-entertainment-videostreaming",
        "group": "video", "price": 7890, "price_label": "쿠팡 와우 포함 7,890원", "day": 15,
        "price_note": "쿠팡 와우 멤버십(7,890원)에 포함. 일반회원은 광고 보며 무료",
    },
    {
        "key": "disney-plus", "name": "디즈니+", "entity": "디즈니", "category": "software-entertainment-videostreaming",
        "group": "video", "price": 11500, "price_label": "스탠다드 11,500원", "day": 18,
        "price_note": "2026-11-10 신규 가입 요금. 이전 가입자는 9,900원 유지",
    },
    {
        "key": "wavve", "name": "Wavve", "entity": "wavve", "category": "software-entertainment-videostreaming",
        "group": "video", "price": 7900, "price_label": "베이직 7,900원", "day": 9,
        "price_note": "2026-11 공식 요금. 스탠다드 10,900원·광고형 5,500원",
    },
    {
        "key": "watcha", "name": "왓챠", "entity": "왓챠", "category": "software-entertainment-videostreaming",
        "group": "video", "price": 7900, "price_label": "베이직 7,900원", "day": 3,
        "price_note": "2026-07 확인 요금(베이직). 프리미엄 12,900원",
    },
    {
        "key": "melon", "name": "멜론", "entity": "melon", "category": "software-entertainment-musicstreaming",
        "group": "music", "price": 8690, "price_label": "스트리밍클럽 8,690원", "day": 8,
        "price_note": "2026-11 확인 요금(스트리밍클럽 정기결제). 모바일 7,590원",
    },
    {
        "key": "genie", "name": "지니뮤직", "entity": "지니뮤직", "category": "software-entertainment-musicstreaming",
        "group": "music", "price": 8140, "price_label": "스마트 음악감상 8,140원", "day": 14,
        "price_note": "2026-12 확인 요금(스마트 음악감상)",
    },
    {
        "key": "spotify", "name": "스포티파이", "entity": "spotify-2", "category": "software-entertainment-musicstreaming",
        "group": "music", "price": 11990, "price_label": "Premium 개인 11,990원", "day": 22,
        "price_note": "2026-12 공식 요금(Premium 개인)",
    },
    {
        "key": "youtube-music", "name": "YouTube Music", "entity": "youtube-music-2", "category": "software-entertainment-musicstreaming",
        "group": "music", "price": 11990, "price_label": "Premium 개인 11,990원", "day": 27,
        "price_note": "2026-11 공식 화면 11,990원. 유튜브 프리미엄에 포함",
    },
    {
        "key": "coupang-wow", "name": "쿠팡 와우", "entity": "쿠팡-와우", "category": "services-subscription",
        "group": "life", "price": 7890, "price_label": "와우 멤버십 7,890원", "day": 15,
        "price_note": "2024-04 인상 후 유지. 쿠팡플레이 포함",
    },
    {
        "key": "naver-plus", "name": "네이버 플러스", "entity": "네이버-플러스", "category": "services-subscription",
        "group": "life", "price": 4900, "price_label": "네이버 멤버십 4,900원", "day": 20,
        "price_note": "2026-12 공식 요금. 연간 46,800원(월 3,900원꼴)",
    },
    {
        "key": "milly", "name": "밀리의 서재", "entity": "밀리의-서재", "category": "content-online",
        "group": "life", "price": 11900, "price_label": "월 정기구독 11,900원", "day": 10,
        "price_note": "2026-12 확인 요금. 연간 119,000원(월 9,917원꼴)",
    },
    {
        "key": "chatgpt-plus", "name": "ChatGPT Plus", "entity": "chatgpt-plus-2", "category": "software-ai-assistants",
        "group": "ai", "price": 27000, "price_label": "USD 20 ≈ 27,000원", "day": 2,
        "price_note": "USD 20달러 결제 — 원화 금액은 카드 환율에 따라 달라집니다",
    },
    {
        "key": "claude-pro", "name": "Claude Pro", "entity": "claude-pro-2", "category": "software-ai-assistants",
        "group": "ai", "price": 27000, "price_label": "USD 20 ≈ 27,000원", "day": 28,
        "price_note": "USD 20달러 결제 — 원화 금액은 카드 환율에 따라 달라집니다",
    },
]
PRESET_BY_KEY = {p["key"]: p for p in PRESETS}
PRESET_BY_ENTITY = {p["entity"]: p for p in PRESETS}

# 유료 등급과 서비스 본체가 GenRank.com에 따로 있는 경우 (상세 페이지에서 함께 보여 준다)
RELATED_ENTITIES = [
    {"key": "chatgpt", "entity": "chatgpt-2", "name": "ChatGPT", "for": "chatgpt-plus", "preset": "chatgpt-plus",
     "note": "AI 답변은 보통 'ChatGPT Plus'보다 서비스 이름인 'ChatGPT'를 부릅니다."},
    {"key": "claude", "entity": "claude-2", "name": "Claude", "for": "claude-pro", "preset": "claude-pro",
     "note": "AI 답변은 보통 'Claude Pro'보다 서비스 이름인 'Claude'를 부릅니다."},
]

GROUPS = [
    {"key": "video", "name": "영상"},
    {"key": "music", "name": "음악"},
    {"key": "life", "name": "생활·책"},
    {"key": "ai", "name": "AI"},
]

# AI 서비스 6곳의 화면 표기 (GenRank.com 홈페이지가 쓰는 짧은 이름)
MODEL_SHORT = {
    "openai/gpt-6-luna": "ChatGPT",
    "serpapi/naver-ai-overview": "네이버 AI 브리핑",
    "anthropic/claude-haiku-5.5": "Claude",
    "google/gemini-3.5-flash-lite": "Gemini",
    "serpapi/google-ai-overview": "구글 AI 개요",
    "serpapi/naver-ai-mode": "네이버 AI탭",
}

# 첫 방문 때 보여 주는 예시 구독표 — 30대 1인가구 직장인이 흔히 쓰는 5개.
# (결제일은 예시값이며, 화면에서 바로 고칠 수 있다. 고친 값은 브라우저에만 저장된다.)
SEED_PLAN = {
    "s": [
        {"k": "netflix", "p": 13500, "d": 22, "v": ""},
        {"k": "youtube-premium", "p": 14900, "d": 25, "v": ""},
        {"k": "melon", "p": 8690, "d": 8, "v": ""},
        {"k": "coupang-wow", "p": 7890, "d": 15, "v": ""},
        {"k": "chatgpt-plus", "p": 27000, "d": 2, "v": ""},
    ],
    "c": [],
    "n": {},
    "q": {},
}

# 겹침 규칙 — 둘 다 구독표에 있으면 화면에 경고를 띄운다.
OVERLAP_RULES = [
    {
        "keys": ["coupang-play", "coupang-wow"],
        "title": "쿠팡 와우에 쿠팡플레이가 포함됩니다",
        "body": "둘 다 구독표에 있으면 쿠팡플레이 요금은 이미 와우에 들어 있는 몫입니다. 와우만 남기고 쿠팡플레이를 빼도 같은 콘텐츠를 볼 수 있습니다.",
    },
    {
        "keys": ["youtube-premium", "youtube-music"],
        "title": "유튜브 프리미엄에 YouTube Music이 포함됩니다",
        "body": "유튜브 프리미엄(14,900원)을 쓰고 있으면 YouTube Music Premium(11,990원)은 따로 낼 이유가 없습니다.",
    },
    {
        "keys": ["youtube-premium", "melon"],
        "title": "유튜브 프리미엄과 멜론이 겹칩니다",
        "body": "유튜브 프리미엄에 유튜브 뮤직이 들어 있어요. 멜론의 플레이리스트·차트가 꼭 필요하지 않다면 하나로 합칠 수 있습니다.",
    },
    {
        "keys": ["youtube-premium", "genie"],
        "title": "유튜브 프리미엄과 지니뮤직이 겹칩니다",
        "body": "유튜브 프리미엄에 유튜브 뮤직이 들어 있어요. 지니뮤직만의 음원·혜택이 꼭 필요하지 않다면 하나로 합칠 수 있습니다.",
    },
    {
        "keys": ["youtube-premium", "spotify"],
        "title": "유튜브 프리미엄과 스포티파이가 겹칩니다",
        "body": "유튜브 프리미엄에 유튜브 뮤직이 들어 있어요. 스포티파이의 추천·팟캐스트가 꼭 필요하지 않다면 하나로 합칠 수 있습니다.",
    },
]

# 10분 체크리스트 — 결제일 전날 밤에 하는 4가지
CHECKLIST = [
    {"key": "statement", "title": "카드 명세서에서 지난달과 똑같이 빠져나간 구독을 표시", "hint": "카드 앱 → 이용내역. 이름이 낯선 소액 결제부터 봅니다."},
    {"key": "used", "title": "이번 달에 실제로 켰는지 확인", "hint": "각 서비스 앱의 시청·청취 기록을 30초만 봅니다."},
    {"key": "overlap", "title": "겹치는 구독과 이미 있는 대안 확인", "hint": "AI 6곳이 함께 부르는 서비스가 내 구독표에 이미 있는지 봅니다."},
    {"key": "calendar", "title": "다음 결제일 전날 밤 10시를 캘린더에 저장", "hint": "아래 버튼으로 .ics 파일을 받아 캘린더 앱에 넣습니다."},
]

# 해지 체크리스트(서비스별) — 결제일 전날 밤에 확인할 것
SUB_CHECKS = [
    {"key": "watched", "label": "이번 달에 한 번이라도 켰다"},
    {"key": "deadline", "label": "해지 마감일을 확인했다 (보통 결제 1~3일 전)"},
    {"key": "shared", "label": "가족·친구와 함께 쓰고 있지 않다"},
    {"key": "alt", "label": "대안 서비스가 이미 내 구독표에 있다"},
]


@dataclass(frozen=True)
class Settings:
    api_key: str
    api_base: str
    cache_dir: Path
    timeout: float = 8.0
    live_refresh: bool = False   # 요청 시 GenRank.com에 새 측정 주를 확인할지

    @property
    def has_key(self) -> bool:
        return bool(self.api_key)

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv(BASE_DIR / ".env")
        e = os.environ
        return cls(
            api_key=(e.get("GENRANK_API_KEY") or "").strip(),
            api_base=(e.get("GENRANK_API_BASE") or "https://www.genrank.com/api/v2").rstrip("/"),
            cache_dir=Path(e.get("GENRANK_CACHE_DIR") or ("/tmp/nae-gudok-cache" if e.get("VERCEL") else str(BASE_DIR / ".cache"))),
            timeout=float(e.get("GENRANK_TIMEOUT_SECONDS") or 8),
            live_refresh=(e.get("GENRANK_LIVE_REFRESH") or "").strip().lower() in ("1", "true", "yes"),
        )


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
