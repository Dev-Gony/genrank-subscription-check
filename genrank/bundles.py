"""구독 번들 재조합 — 외부 공식 요금표 + 해지 마찰 + GenRank.com 교차.

이 모듈이 v5의 심장이다.

  · SERVICES / OPTIONS : 2026-12-22에 공식 페이지에서 확인한 한국 구독 요금·번들 40여 종.
    (모든 값에 공식 출처 URL과 확인일을 붙인다 — SOURCES)
  · FRICTION           : 서비스별 해지 경로·단계 수·함정(앱/웹/약정/자동결제).
  · solve()            : 고른 구독(needs)을 가장 싸게 덮는 번들·단품 조합을 정확 탐색
                         (Exact set-cover · 메모이제이션 · 배타 그룹). "Knapsack/solver".
                         v6부터 GenRank.com API 응답(mention_rate·per_1000won·model_consensus·
                         rank_delta)이 만든 fit(o)를 목적함수에 직접 넣는다(가중치 w).
  · genrank_signals()  : GenRank.com API v2 스냅샷 → 구독별 g(k)·경로별 m(o).
  · compare_modes()    : w=0(절약 우선)·50%(AI 추천 균형)·100%(AI 신뢰 우선) 최적해 비교.
  · ai_first()         : 같은 카테고리를 GenRank.com 주간 1위 브랜드로 채웠을 때의 단품 가격
                         — GenRank.com API 응답(스냅샷)의 순위·언급률을 그대로 사용.
  · cross_findings()   : GenRank.com API 응답(질문 29개 × AI 6곳 = 174답변, 엔티티 296종)에서
                         AI가 부른 번들 엔티티와 공식 요금표를 교차한 숨은 사실.
  · cancel_plan()      : 해지·번들 전환 순서표(클릭 수 포함).
  · receipt_svg()      : 공유용 번들 영수증 SVG(600×860).
"""
from __future__ import annotations

import re
from collections import Counter

CHECKED = "2026-12-22"

# ---------------------------------------------------------------------------
# 공식 출처 — 요금·해지 규칙의 원문 (2026-12-22 확인)
# ---------------------------------------------------------------------------
SOURCES = {
    "naver_mkt": {
        "name": "네이버 멤버십 × 넷플릭스 (네이버 공식 이벤트 페이지)",
        "url": "https://mkt.naver.com/netflix",
        "note": "월 4,900원 멤버십 디지털 콘텐츠 혜택으로 넷플릭스 광고형 스탠다드(단독 7,000원) 포함. "
                "통신사·타 플랫폼에서 넷플릭스를 구독 중이면 전환 불가 → 먼저 해지 필요.",
    },
    "naver_help": {
        "name": "네이버 멤버십 고객센터 — 넷플릭스 이용권 업그레이드 가격 인하 안내",
        "url": "https://help.naver.com/service/23168/contents/25323?osType=COMMONOS",
        "note": "2026-07-01부터 스탠다드 +6,500원(→ 월 11,400원), 프리미엄 +10,000원(→ 월 14,900원). "
                "업그레이드는 네이버 멤버십 MY에서만.",
    },
    "lguplus_double": {
        "name": "LG U+ 유독 — 더블 스트리밍 연간권 (넷플릭스 + 유튜브 프리미엄)",
        "url": "https://www.lguplus.com/pogg/product/double-streaming-3rd",
        "note": "월 18,900원(광고형 스탠다드) · 스탠다드 +5,500원(24,400) · 프리미엄 +8,000원(26,900). "
                "12개월 약정, 중도 해지 시 할인반환금 월 3,000원×경과 개월. 유독에서만 해지 가능. "
                "기존에 유튜브 사이트에서 프리미엄을 결제 중이면 즉시 가입 불가.",
    },
    "lguplus_mag": {
        "name": "LG U+ 매거진 — 유튜브 프리미엄 가격·할인 3가지 (기준일 2026-10-22)",
        "url": "https://www.lguplus.com/pogg/magazine/%EC%9C%A0%ED%8A%9C%EB%B8%8C-%ED%94%84%EB%A6%AC%EB%AF%B8%EC%97%84-%EA%B0%80%EA%B2%A9-%ED%95%A0%EC%9D%B8-%EB%B0%9B%EB%8A%94-%EB%B2%95-3%EA%B0%80%EC%A7%80",
        "note": "유독Pick 유튜브 프리미엄+추가혜택 월 13,900원(정가 14,900), U+ VIP/VVIP는 9,900원. "
                "약정 없음, 통신사 무관. 유튜브 정가: 웹·안드로이드 14,900원, iOS 앱 19,500원.",
    },
    "skt_tuniverse_youtube": {
        "name": "SKT T 우주 — T 우주패스 with YouTube Premium",
        "url": "https://m.sktuniverse.co.kr/product/detail?prdId=PR00000714",
        "note": "월 14,900원 = 유튜브 프리미엄 + 추가 혜택 1개. 우주패스 요금은 신규 가입 기준(2025-12 인상).",
    },
    "skt_tuniverse_tving_wavve": {
        "name": "SKT T 우주 — T 우주패스 TVING & Wavve 광고형",
        "url": "https://m.sktuniverse.co.kr/product/detail?prdId=PR00000726",
        "note": "월 6,500원(정상 판매가 7,000원) = 티빙 광고형 스탠다드 + 웨이브 광고형 스탠다드.",
    },
    "wavve_voucher": {
        "name": "Wavve 이용권 — 티빙×웨이브 더블 이용권",
        "url": "https://www.wavve.com/voucher/",
        "note": "광고형 스탠다드 7,000 · 슬림 9,500 · 베이직 13,500 · 스탠다드 15,000 · 프리미엄 19,500원. 월 자동결제.",
    },
    "tving_double": {
        "name": "티빙X웨이브 더블 이용권 출시 안내",
        "url": "https://mkt.tving.com/2025twdouble/index.html",
        "note": "2025-06-16 출시. 티빙에서 사면 웨이브 계정 연결 필요, 변경·해지·환불은 산 곳에서만.",
    },
    "disney_official": {
        "name": "디즈니+ 한국 공식 — 멤버십·번들 멤버십 요금",
        "url": "https://www.disneyplus.com/ko-kr",
        "note": "디즈니+ 스탠다드 11,500원(2026-11-10 신규 가입가) · 티빙 번들 18,000원 · 티빙 웨이브 번들 21,500원. "
                "번들은 월간 결제만, 추가 회원 불가.",
    },
    "apple_one": {
        "name": "Apple One — Apple (KR)",
        "url": "https://www.apple.com/kr/apple-one/",
        "note": "개인 14,900원(iCloud+ 50GB·Apple TV·Apple Music·Apple Arcade, 따로 23,000원 → 8,100원 절약). "
                "약정 없음, 갱신일 하루 전까지 해지 가능.",
    },
    "coupang_faq": {
        "name": "쿠팡 뉴스룸 — 자주 묻는 질문: 와우 멤버십",
        "url": "https://news.coupang.com/archives/64216/",
        "note": "월 7,890원, 쿠팡플레이 포함. 해지: 마이쿠팡 → 와우 멤버십 → 해지하기. "
                "당월 혜택 사용 시 환불 없음(종료일까지 유지). 쿠팡플레이 패스가 있으면 패스 먼저 해지.",
    },
    "youtube_cancel": {
        "name": "YouTube 고객센터 — YouTube Premium 취소하기",
        "url": "https://support.google.com/youtube/answer/6308278?hl=KO",
        "note": "youtube.com/paid_memberships → 멤버십 관리 → 비활성화 → 계속 → 사유 → 예, 취소합니다 (약 6클릭). "
                "iOS 앱 가입은 Apple 설정에서, Google Play 가입은 Play 스토어에서 해지.",
    },
    "spotify_cancel": {
        "name": "Spotify 고객센터 — Premium 요금제 해지 방법",
        "url": "https://support.spotify.com/kr-ko/article/cancel-premium/",
        "note": "계정 페이지 → 요금제 관리하기 → 요금제 변경 → Premium 해지. 앱 내 해지 없음(웹 전용).",
    },
    "genrank": {
        "name": "GenRank.com API v2 — 주간 측정 스냅샷 (측정 주 2026-12-20 · 방법론 v7.2)",
        "url": "https://www.genrank.com/data/api",
        "note": "질문 29개 × AI 6곳 = 174답변, 응답에서 뽑은 엔티티 296종. 랭킹·언급률·엔티티 목록은 전부 API 응답에서.",
    },
}

# ---------------------------------------------------------------------------
# 구독(need) 정의 — 가격은 2026-12-22 확인 공식 월 요금(원)
#   tiers: (code, label, price, rank)  rank 0=광고형 1=기본(광고 없음) 2=스탠다드 3=프리미엄
#   default: 광고형을 허용하지 않을 때 요구하는 등급
# ---------------------------------------------------------------------------
SERVICES = [
    # 영상
    {"key": "netflix", "name": "넷플릭스", "group": "video", "genrank": "netflix",
     "tiers": [("ad", "광고형 스탠다드", 7000, 0), ("std", "스탠다드", 13500, 2), ("prem", "프리미엄", 17000, 3)],
     "default": "std", "src": ["disney_official"]},
    {"key": "tving", "name": "티빙", "group": "video", "genrank": "tving",
     "tiers": [("ad", "광고형 스탠다드", 5500, 0), ("basic", "베이직", 9500, 1), ("std", "스탠다드", 13500, 2), ("prem", "프리미엄", 17000, 3)],
     "default": "std", "src": ["wavve_voucher"]},
    {"key": "coupang-play", "name": "쿠팡플레이", "group": "video", "genrank": "coupang-play",
     "tiers": [("base", "와우 포함", 7890, 1)], "default": "base", "src": ["coupang_faq"]},
    {"key": "disney-plus", "name": "디즈니+", "group": "video", "genrank": "disney-plus",
     "tiers": [("ad", "광고형 스탠다드", 7000, 0), ("std", "스탠다드", 11500, 2), ("prem", "프리미엄", 16500, 3)],
     "default": "std", "src": ["disney_official"]},
    {"key": "wavve", "name": "Wavve", "group": "video", "genrank": "wavve",
     "tiers": [("ad", "광고형 스탠다드", 5500, 0), ("basic", "베이직", 7900, 1), ("std", "스탠다드", 10900, 2), ("prem", "프리미엄", 13900, 3)],
     "default": "std", "src": ["wavve_voucher"]},
    {"key": "watcha", "name": "왓챠", "group": "video", "genrank": "watcha",
     "tiers": [("basic", "베이직", 7900, 1), ("prem", "프리미엄", 12900, 3)], "default": "basic", "src": []},
    # 음악
    {"key": "youtube-premium", "name": "유튜브 프리미엄", "group": "music", "genrank": "youtube-premium",
     "tiers": [("base", "개인", 14900, 1)], "default": "base", "src": ["lguplus_mag"]},
    {"key": "youtube-music", "name": "YouTube Music", "group": "music", "genrank": "youtube-music",
     "tiers": [("base", "프리미엄 개인", 11990, 1)], "default": "base", "src": ["lguplus_mag"]},
    {"key": "spotify", "name": "스포티파이", "group": "music", "genrank": "spotify",
     "tiers": [("basic", "프리미엄 베이직", 8690, 1), ("prem", "프리미엄 개인", 11990, 2)], "default": "prem", "src": ["spotify_cancel"]},
    {"key": "melon", "name": "멜론", "group": "music", "genrank": "melon",
     "tiers": [("base", "스트리밍클럽", 8690, 1)], "default": "base", "src": []},
    {"key": "genie", "name": "지니뮤직", "group": "music", "genrank": "genie",
     "tiers": [("base", "스마트 음악감상", 8140, 1)], "default": "base", "src": []},
    {"key": "apple-music", "name": "Apple Music", "group": "music", "genrank": None,
     "tiers": [("base", "개인", 8900, 1)], "default": "base", "src": ["apple_one"]},
    # 생활·콘텐츠
    {"key": "coupang-wow", "name": "쿠팡 와우", "group": "life", "genrank": "coupang-wow",
     "tiers": [("base", "와우 멤버십", 7890, 1)], "default": "base", "src": ["coupang_faq"]},
    {"key": "naver-membership", "name": "네이버 멤버십", "group": "life", "genrank": "naver-plus",
     "tiers": [("base", "월간", 4900, 1)], "default": "base", "src": ["naver_mkt"]},
    {"key": "milly", "name": "밀리의 서재", "group": "content", "genrank": "milly",
     "tiers": [("base", "월 정기구독", 11900, 1)], "default": "base", "src": []},
    {"key": "apple-tv", "name": "Apple TV+", "group": "life", "genrank": None,
     "tiers": [("base", "월간", 6500, 1)], "default": "base", "src": ["apple_one"]},
    {"key": "apple-arcade", "name": "Apple Arcade", "group": "life", "genrank": None,
     "tiers": [("base", "월간", 6500, 1)], "default": "base", "src": ["apple_one"]},
    {"key": "icloud50", "name": "iCloud+ 50GB", "group": "life", "genrank": None,
     "tiers": [("base", "50GB", 1100, 1)], "default": "base", "src": ["apple_one"]},
    # AI
    {"key": "chatgpt-plus", "name": "ChatGPT Plus", "group": "ai", "genrank": "chatgpt-plus",
     "tiers": [("base", "Plus (USD 20)", 27000, 1)], "default": "base", "src": []},
    {"key": "claude-pro", "name": "Claude Pro", "group": "ai", "genrank": "claude-pro",
     "tiers": [("base", "Pro (USD 20)", 27000, 1)], "default": "base", "src": []},
]
SERVICE_BY_KEY = {s["key"]: s for s in SERVICES}
GROUPS = [
    {"key": "video", "name": "영상"},
    {"key": "music", "name": "음악"},
    {"key": "life", "name": "생활·멤버십"},
    {"key": "content", "name": "책"},
    {"key": "ai", "name": "AI"},
]

# ---------------------------------------------------------------------------
# 옵션(단품·번들) — covers: {need: rank}
#   contract: 12개월 약정 개월 수(0이면 없음) · exit_fee: 중도 해지 시 월 할인반환금
# ---------------------------------------------------------------------------
def _single(oid, name, price, covers, src=(), note=""):
    return {"id": oid, "name": name, "price": price, "covers": covers, "kind": "single",
            "provider": "", "contract": 0, "exit_fee": 0, "requires_vip": False,
            "exclusive": None, "src": list(src), "note": note}


def _bundle(oid, name, price, covers, *, provider="", src=(), note="", contract=0, exit_fee=0,
            vip=False, exclusive=None, kind="bundle"):
    return {"id": oid, "name": name, "price": price, "covers": covers, "kind": kind,
            "provider": provider, "contract": contract, "exit_fee": exit_fee, "requires_vip": vip,
            "exclusive": exclusive, "src": list(src), "note": note}


OPTIONS = [
    # ---- 단품 -----------------------------------------------------------
    _single("netflix-ad", "넷플릭스 광고형 스탠다드", 7000, {"netflix": 0}),
    _single("netflix-std", "넷플릭스 스탠다드", 13500, {"netflix": 2}),
    _single("netflix-prem", "넷플릭스 프리미엄", 17000, {"netflix": 3}),
    _single("tving-ad", "티빙 광고형 스탠다드", 5500, {"tving": 0}),
    _single("tving-basic", "티빙 베이직", 9500, {"tving": 1}),
    _single("tving-std", "티빙 스탠다드", 13500, {"tving": 2}),
    _single("tving-prem", "티빙 프리미엄", 17000, {"tving": 3}),
    _single("disney-ad", "디즈니+ 광고형 스탠다드", 7000, {"disney-plus": 0}),
    _single("disney-std", "디즈니+ 스탠다드", 11500, {"disney-plus": 2}, ["disney_official"]),
    _single("disney-prem", "디즈니+ 프리미엄", 16500, {"disney-plus": 3}, ["disney_official"]),
    _single("wavve-ad", "웨이브 광고형 스탠다드", 5500, {"wavve": 0}, ["wavve_voucher"]),
    _single("wavve-basic", "웨이브 베이직", 7900, {"wavve": 1}, ["wavve_voucher"]),
    _single("wavve-std", "웨이브 스탠다드", 10900, {"wavve": 2}, ["wavve_voucher"]),
    _single("wavve-prem", "웨이브 프리미엄", 13900, {"wavve": 3}, ["wavve_voucher"]),
    _single("watcha-basic", "왓챠 베이직", 7900, {"watcha": 1}),
    _single("watcha-prem", "왓챠 프리미엄", 12900, {"watcha": 3}),
    _bundle("youtube-premium", "유튜브 프리미엄 (YouTube Music 포함)", 14900,
            {"youtube-premium": 1, "youtube-music": 1}, provider="YouTube", kind="single",
            src=["lguplus_mag"], note="유튜브 프리미엄 하나에 YouTube Music Premium(단독 11,990원)이 포함. "
                                       "iOS 앱 결제는 19,500원 — 웹·안드로이드로 바꾸면 연 55,200원."),
    _single("youtube-music", "YouTube Music 프리미엄", 11990, {"youtube-music": 1}, ["lguplus_mag"]),
    _single("spotify-basic", "스포티파이 프리미엄 베이직", 8690, {"spotify": 1}),
    _single("spotify-prem", "스포티파이 프리미엄 개인", 11990, {"spotify": 2}),
    _single("melon", "멜론 스트리밍클럽", 8690, {"melon": 1}),
    _single("genie", "지니뮤직 스마트 음악감상", 8140, {"genie": 1}),
    _single("apple-music", "Apple Music 개인", 8900, {"apple-music": 1}, ["apple_one"]),
    _single("apple-tv", "Apple TV+", 6500, {"apple-tv": 1}, ["apple_one"]),
    _single("apple-arcade", "Apple Arcade", 6500, {"apple-arcade": 1}, ["apple_one"]),
    _single("icloud50", "iCloud+ 50GB", 1100, {"icloud50": 1}, ["apple_one"]),
    _bundle("coupang-wow", "쿠팡 와우 멤버십 (쿠팡플레이 포함)", 7890,
            {"coupang-wow": 1, "coupang-play": 1}, provider="쿠팡", kind="single",
            src=["coupang_faq"], note="로켓배송 무료배송·쿠팡이츠 무료배달·쿠팡플레이가 한 멤버십에 묶여 있음. "
                                      "쿠팡플레이만 해지하는 버튼은 없음."),
    _single("naver-membership", "네이버 멤버십", 4900, {"naver-membership": 1}, ["naver_mkt"]),
    _single("milly", "밀리의 서재 월 정기구독", 11900, {"milly": 1}),
    _single("chatgpt-plus", "ChatGPT Plus", 27000, {"chatgpt-plus": 1}),
    _single("claude-pro", "Claude Pro", 27000, {"claude-pro": 1}),

    # ---- 공식 번들 (2026-12-22 공식 페이지 확인) ---------------------------
    _bundle("naver-netflix-ad", "네이버 멤버십 + 넷플릭스 광고형 스탠다드", 4900,
            {"naver-membership": 1, "netflix": 0}, provider="네이버", src=["naver_mkt"],
            exclusive="naver-digital",
            note="디지털 콘텐츠 4개 중 1개 선택(넷플릭스 광고형·스포티파이 베이직·PC Game Pass·웹툰 쿠키). "
                 " 통신사·타 플랫폼에서 넷플릭스 구독 중이면 전환 불가."),
    _bundle("naver-netflix-std", "네이버 멤버십 + 넷플릭스 스탠다드 업그레이드", 11400,
            {"naver-membership": 1, "netflix": 2}, provider="네이버", src=["naver_help", "naver_mkt"],
            exclusive="naver-digital",
            note="4,900 + 업그레이드 6,500 = 11,400원(넷플릭스 단독 13,500원보다 2,100원 싸다). "
                 "업그레이드는 네이버 멤버십 MY에서만 변경 가능."),
    _bundle("naver-netflix-prem", "네이버 멤버십 + 넷플릭스 프리미엄 업그레이드", 14900,
            {"naver-membership": 1, "netflix": 3}, provider="네이버", src=["naver_help"],
            exclusive="naver-digital", note="4,900 + 업그레이드 10,000 = 14,900원(단독 17,000원보다 2,100원 싸다)."),
    _bundle("naver-spotify-basic", "네이버 멤버십 + 스포티파이 프리미엄 베이직", 4900,
            {"naver-membership": 1, "spotify": 1}, provider="네이버", src=["naver_mkt"],
            exclusive="naver-digital", note="디지털 콘텐츠 1개를 스포티파이 베이직(8,690원)으로 선택 → 3,790원 절약."),

    _bundle("uplus-double-ad", "LG U+ 유독 더블 스트리밍 연간권 · 넷플릭스 광고형", 18900,
            {"youtube-premium": 1, "youtube-music": 1, "netflix": 0}, provider="LG U+ 유독",
            src=["lguplus_double"], contract=12, exit_fee=3000,
            note="유튜브 프리미엄 + 넷플릭스 광고형 스탠다드. 정가 21,900원 → 18,900원. 12개월 약정, "
                 "중도 해지 시 할인반환금 3,000원×경과 개월. 기존 유튜브 사이트 직접 결제자는 즉시 가입 불가."),
    _bundle("uplus-double-std", "LG U+ 유독 더블 스트리밍 연간권 · 넷플릭스 스탠다드", 24400,
            {"youtube-premium": 1, "youtube-music": 1, "netflix": 2}, provider="LG U+ 유독",
            src=["lguplus_double"], contract=12, exit_fee=3000,
            note="18,900 + 스탠다드 업그레이드 5,500. 유튜브 프리미엄 14,900 + 넷플릭스 스탠다드 13,500=28,400원 → 24,400원. "
                 "12개월 약정, 중도 해지 시 3,000원×경과 개월."),
    _bundle("uplus-double-prem", "LG U+ 유독 더블 스트리밍 연간권 · 넷플릭스 프리미엄", 26900,
            {"youtube-premium": 1, "youtube-music": 1, "netflix": 3}, provider="LG U+ 유독",
            src=["lguplus_double"], contract=12, exit_fee=3000,
            note="18,900 + 프리미엄 업그레이드 8,000. 단독 31,900원 → 26,900원. 12개월 약정."),
    _bundle("uplus-youtube-pick", "LG U+ 유독Pick 유튜브 프리미엄 + 추가혜택", 13900,
            {"youtube-premium": 1, "youtube-music": 1}, provider="LG U+ 유독", src=["lguplus_mag"],
            note="유튜브 프리미엄 정가 14,900원 → 13,900원 + 매달 메가커피 2잔 등 라이프 쿠폰 1개. 약정 없음, 통신사 무관."),
    _bundle("uplus-vip-youtube-pick", "유독Pick 유튜브 프리미엄 (U+ VIP콕 4,000원 할인)", 9900,
            {"youtube-premium": 1, "youtube-music": 1}, provider="LG U+ 유독", src=["lguplus_mag"],
            vip=True, note="LG U+ 모바일 75 요금제 이상 VIP/VVIP가 VIP콕을 유독 4,000원 할인으로 선택한 경우."),
    _bundle("uplus-vip-double-ad", "유독 더블 스트리밍 연간권 (U+ VIP콕)", 14900,
            {"youtube-premium": 1, "youtube-music": 1, "netflix": 0}, provider="LG U+ 유독",
            src=["lguplus_double"], vip=True, contract=12, exit_fee=3000,
            note="18,900원에서 VIP콕 4,000원 할인 = 14,900원. 12개월 약정."),
    _bundle("tuniverse-youtube", "SKT T 우주패스 with YouTube Premium", 14900,
            {"youtube-premium": 1, "youtube-music": 1}, provider="SKT T 우주", src=["skt_tuniverse_youtube"],
            note="유튜브 프리미엄 + 추가 혜택 1개(편의점·카페 등) 14,900원. SKT 회선이 없어도 가입 가능."),
    _bundle("tuniverse-tving-wavve-ad", "SKT T 우주패스 TVING & Wavve 광고형", 6500,
            {"tving": 0, "wavve": 0}, provider="SKT T 우주", src=["skt_tuniverse_tving_wavve"],
            note="티빙 광고형 스탠다드 + 웨이브 광고형 스탠다드 6,500원(정상 7,000원)."),
    _bundle("tving-wavve-double-ad", "티빙×웨이브 더블 광고형 스탠다드", 7000,
            {"tving": 0, "wavve": 0}, provider="티빙·웨이브", src=["wavve_voucher", "tving_double"],
            note="따로 내면 11,000원 → 7,000원(4,000원 절약). 티빙·웨이브 계정 연결 필요."),
    _bundle("tving-wavve-double-slim", "티빙×웨이브 더블 슬림", 9500,
            {"tving": 0, "wavve": 1}, provider="티빙·웨이브", src=["wavve_voucher"],
            note="티빙 광고형 스탠다드 + 웨이브 베이직. 따로 13,400원 → 9,500원."),
    _bundle("tving-wavve-double-basic", "티빙×웨이브 더블 베이직", 13500,
            {"tving": 1, "wavve": 1}, provider="티빙·웨이브", src=["wavve_voucher"],
            note="티빙 베이직 + 웨이브 베이직. 따로 17,400원 → 13,500원."),
    _bundle("tving-wavve-double-std", "티빙×웨이브 더블 스탠다드", 15000,
            {"tving": 2, "wavve": 2}, provider="티빙·웨이브", src=["wavve_voucher"],
            note="티빙 스탠다드 13,500 + 웨이브 스탠다드 10,900 = 24,400원 → 15,000원(9,400원 절약)."),
    _bundle("tving-wavve-double-prem", "티빙×웨이브 더블 프리미엄", 19500,
            {"tving": 3, "wavve": 3}, provider="티빙·웨이브", src=["wavve_voucher"],
            note="티빙 프리미엄 + 웨이브 프리미엄. 따로 30,900원 → 19,500원."),
    _bundle("disney-tving-bundle", "디즈니+ 티빙 번들", 18000,
            {"disney-plus": 2, "tving": 2}, provider="디즈니+", src=["disney_official"],
            note="디즈니+ 스탠다드 11,500 + 티빙 스탠다드 13,500 = 25,000원 → 18,000원(7,000원 절약). 월간만, 추가 회원 불가."),
    _bundle("disney-tving-wavve-bundle", "디즈니+ 티빙 웨이브 번들 (3 PACK)", 21500,
            {"disney-plus": 2, "tving": 2, "wavve": 2}, provider="디즈니+", src=["disney_official"],
            note="세 서비스 스탠다드 따로 35,900원 → 21,500원(14,400원 절약). 디즈니+ 계정에서 티빙·웨이브 활성화."),
    _bundle("apple-one-individual", "Apple One 개인", 14900,
            {"apple-music": 1, "apple-tv": 1, "apple-arcade": 1, "icloud50": 1}, provider="Apple",
            src=["apple_one"], note="Apple Music 8,900 + Apple TV 6,500 + Apple Arcade 6,500 + iCloud+ 50GB 1,100 = 23,000원 → 14,900원. "
                                    "약정 없음. 뮤직이 빠지면 오히려 손해."),
    _bundle("apple-one-family", "Apple One 가족", 20900,
            {"apple-music": 1, "apple-tv": 1, "apple-arcade": 1, "icloud50": 1}, provider="Apple",
            src=["apple_one"], note="가족(최대 5명) 공유 · iCloud+ 200GB. 따로 가족 요금 합계 30,900원 → 20,900원."),
]
OPTION_BY_ID = {o["id"]: o for o in OPTIONS}

# ---------------------------------------------------------------------------
# 해지 마찰 — 경로·클릭 수·함정 (2026-12-22 확인)
# ---------------------------------------------------------------------------
FRICTION = {
    "netflix": {"where": "앱·웹", "path": "계정 → 멤버십 → 멤버십 해지 (약 3클릭)", "clicks": 3,
                "level": "쉬움", "trap": "해지해도 결제 기간 끝까지 시청 가능. 앱스토어 인앱결제면 Apple 설정에서 취소."},
    "youtube-premium": {"where": "웹", "path": "youtube.com/paid_memberships → 멤버십 관리 → 비활성화 → 계속 → 사유 → 예, 취소합니다",
                        "clicks": 6, "level": "보통",
                        "trap": "사유 고르는 화면에서 닫으면 해지 안 됨(마지막 '예, 취소합니다'까지). iOS 앱 가입은 Apple 설정·Google Play 가입은 Play 스토어에서. "
                                "유독 더블 스트리밍은 유튜브 직접 결제 중이면 즉시 가입 불가 → 먼저 해지."},
    "youtube-music": {"where": "웹", "path": "유튜브 프리미엄과 같은 화면(유료 멤버십)", "clicks": 6, "level": "보통",
                      "trap": "유튜브 프리미엄을 쓰면 YouTube Music은 따로 낼 이유가 없음."},
    "tving": {"where": "앱·웹", "path": "MY(앱 하단 마이) → 이용권 관리 → 정기 결제 해지", "clicks": 4,
              "level": "보통", "trap": "결제 예정일 전날까지 해지해야 다음 결제를 막음. 통신사·앱마켓 결제는 그쪽에서 해지."},
    "wavve": {"where": "앱·웹", "path": "MY → 이용권 관리 → 정기결제 해지", "clicks": 4, "level": "보통",
              "trap": "더블 이용권은 산 곳(티빙 또는 웨이브)에서만 변경·해지 가능."},
    "disney-plus": {"where": "앱·웹", "path": "계정 → 멤버십 → 구독 취소", "clicks": 4, "level": "쉬움",
                    "trap": "번들 멤버십은 해지 시 번들 전체가 풀림."},
    "watcha": {"where": "앱·웹", "path": "MY → 이용권 관리 → 해지", "clicks": 4, "level": "보통",
               "trap": "정기결제 해지와 환불은 따로."},
    "spotify": {"where": "웹 전용", "path": "계정 페이지 → 요금제 관리하기 → 요금제 변경 → Premium 해지", "clicks": 3,
                "level": "보통", "trap": "앱 안에는 해지 버튼이 없다. 앱을 지워도 결제는 계속된다."},
    "melon": {"where": "앱·웹", "path": "MY → 이용권/결제 → 정기결제 해지", "clicks": 4, "level": "보통",
              "trap": "해지 후 다음 결제일까지 이용 가능."},
    "genie": {"where": "앱·웹", "path": "MY → 이용권 관리 → 해지", "clicks": 4, "level": "보통",
              "trap": "통신사 제휴 요금은 통신사 쪽에서도 해지."},
    "coupang-wow": {"where": "앱·웹", "path": "마이쿠팡 → 와우 멤버십 → 해지하기 → 해지 신청 완료하기", "clicks": 4,
                    "level": "쉬움", "trap": "쿠팡플레이만 해지하는 버튼은 없다(와우 자체를 해지해야 결제 중단). "
                                              "쿠팡플레이 패스가 있으면 패스 먼저. 당월 혜택을 썼으면 환불 없음."},
    "coupang-play": {"where": "앱·웹", "path": "쿠팡플레이에는 해지 버튼이 없다 → 마이쿠팡 → 와우 멤버십 → 해지", "clicks": 4,
                     "level": "쉬움", "trap": "쿠팡플레이는 와우 멤버십에 포함. 와우를 해지하면 로켓배송 혜택도 함께 꺼진다."},
    "naver-membership": {"where": "앱·웹", "path": "네이버 MY → 멤버십 → 해지하기", "clicks": 4, "level": "보통",
                         "trap": "연간 이용권은 중도 해지 시 사용한 달을 월 정가 4,900원으로 빼고 환불. "
                                 "통신사에서 넷플릭스를 구독 중이면 멤버십으로 전환 불가."},
    "milly": {"where": "앱·웹", "path": "MY → 이용권 → 정기구독 해지", "clicks": 4, "level": "보통", "trap": "정기구독 해지 후 만료일까지 이용."},
    "apple-music": {"where": "iPhone 설정(또는 웹)", "path": "설정 → Apple 계정 → 구독 → Apple One/Music → 구독 취소", "clicks": 4,
                    "level": "보통", "trap": "Apple One 해지는 설정에서 하면 갱신일 하루 전까지 가능."},
    "apple-tv": {"where": "iPhone 설정", "path": "설정 → Apple 계정 → 구독 → 해당 상품 → 구독 취소", "clicks": 4,
                 "level": "보통", "trap": "Apple One에 묶여 있으면 하나만 해지 불가."},
    "apple-arcade": {"where": "iPhone 설정", "path": "설정 → Apple 계정 → 구독 → 구독 취소", "clicks": 4,
                     "level": "보통", "trap": "Apple One에 묶여 있으면 하나만 해지 불가."},
    "icloud50": {"where": "iPhone 설정", "path": "설정 → Apple 계정 → iCloud → 저장 공간 변경", "clicks": 4,
                 "level": "보통", "trap": "Apple One 요금제가 카버하면 따로 낼 이유가 없음."},
    "chatgpt-plus": {"where": "웹", "path": "ChatGPT 설정 → Subscription → Cancel plan", "clicks": 4, "level": "보통",
                     "trap": "iOS 앱에서 구독했으면 Apple 설정에서 취소."},
    "claude-pro": {"where": "웹", "path": "Settings → Billing → Cancel plan", "clicks": 4, "level": "보통",
                   "trap": "iOS 앱에서 구독했으면 Apple 설정에서 취소."},
    "uplus-double": {"where": "유독 앱·웹", "path": "유독 → MY 구독 → 해지 신청 (유독에서만 가능)", "clicks": 4,
                     "level": "어려움", "trap": "12개월 약정. 중도 해지 시 할인반환금 3,000원×경과 개월. "
                                               "가입 후 넷플릭스·유튜브 계정을 연결해야 이용 가능."},
    "uplus-pick": {"where": "유독 앱·웹", "path": "유독 → MY 구독 → 해지", "clicks": 4, "level": "쉬움",
                   "trap": "약정 없음. 해지 신청 후 다음 결제일까지 이용. 기존 유튜브 프리미엄 직접 결제는 먼저 해지해야 가입 가능."},
    "tuniverse": {"where": "T 우주 앱·웹", "path": "T 우주 → 나의 구독 → 해지", "clicks": 4, "level": "보통",
                  "trap": "SKT 회선을 해지해도 T 우주 구독은 자동으로 끝나지 않음. 따로 해지해야 함."},
    "tving-wavve": {"where": "산 곳(티빙 또는 웨이브) 앱·웹", "path": "MY → 이용권 관리 → 정기 결제 해지", "clicks": 5,
                    "level": "보통", "trap": "티빙에서 샀으면 웨이브 계정 연결이 필요. 변경·해지·환불은 산 곳에서만."},
    "disney-bundle": {"where": "디즈니+ 앱·웹", "path": "계정 → 멤버십 → 번들 구독 취소", "clicks": 4,
                      "level": "보통", "trap": "번들을 해지하면 티빙·웨이브 활성화도 함께 풀림."},
    "apple-one": {"where": "iPhone 설정(또는 웹)", "path": "설정 → Apple 계정 → 구독 → Apple One → 구독 취소", "clicks": 4,
                  "level": "쉬움", "trap": "약정 없음, 갱신일 하루 전까지. 큰 iCloud 요금제를 따로 쓰면 그 요금은 계속 나감."},
}


# ---------------------------------------------------------------------------
# v6 — GenRank.com API 응답을 최적화 목적함수에 직접 입력한다
#   mention_rate · per_1000won · model_consensus · rank_delta → g(k) → fit(o)
# ---------------------------------------------------------------------------
GENRANK_WEIGHTS = {"mention_rate": 0.40, "per_1000won": 0.30, "model_consensus": 0.20, "rank_delta": 0.10}
ROUTE_CAP = 5  # m(o) = min(1, 그 통로·브랜드를 부른 GenRank.com 답변 수 / 5)
FIT_NEED_WEIGHT = 0.6   # fit(o) = 0.6 × 평균 g(k) + 0.4 × m(o)
FIT_ROUTE_WEIGHT = 0.4
AI_WEIGHT_MODES = [
    {"w": 0, "key": "save", "label": "절약 우선", "desc": "가격만 최소화 (w = 0)"},
    {"w": 50, "key": "balance", "label": "AI 추천 균형", "desc": "가격 × GenRank.com 추천 신호 (w = 0.5)"},
    {"w": 100, "key": "trust", "label": "AI 신뢰 우선", "desc": "GenRank.com 추천 신호 우선 (w = 1.0)"},
]

# 옵션 id → 그 경로·브랜드를 가리키는 GenRank.com 답변 엔티티 이름들.
# (GenRank.com /questions/{slug}/results 의 responses[].entities[].name 과 같은 이름)
OPTION_ENTITIES = {
    "netflix-ad": ["넷플릭스"], "netflix-std": ["넷플릭스"], "netflix-prem": ["넷플릭스"],
    "tving-ad": ["TVING"], "tving-basic": ["TVING"], "tving-std": ["TVING"], "tving-prem": ["TVING"],
    "disney-ad": ["디즈니+"], "disney-std": ["디즈니+"], "disney-prem": ["디즈니+"],
    "wavve-ad": ["Wavve"], "wavve-basic": ["Wavve"], "wavve-std": ["Wavve"], "wavve-prem": ["Wavve"],
    "watcha-basic": ["왓챠"], "watcha-prem": ["왓챠"],
    "youtube-premium": ["유튜브 프리미엄"], "youtube-music": ["YouTube Music"],
    "spotify-basic": ["Spotify"], "spotify-prem": ["Spotify"],
    "melon": ["Melon"], "genie": ["지니뮤직"],
    "apple-music": ["애플뮤직"], "apple-tv": ["Apple TV+"], "apple-arcade": ["Apple Arcade"], "icloud50": [],
    "coupang-wow": ["쿠팡 와우", "와우 멤버십"], "coupang-play": ["쿠팡플레이"],
    "naver-membership": ["네이버 플러스"], "milly": ["밀리의 서재"],
    "chatgpt-plus": ["ChatGPT Plus"], "claude-pro": ["Claude Pro"],
    # 공식 번들 — 그 번들·통로를 가리키는 엔티티 (AI가 실제로 부른 경로만 m(o) > 0)
    "naver-netflix-ad": ["네이버 플러스"], "naver-netflix-std": ["네이버 플러스"],
    "naver-netflix-prem": ["네이버 플러스"], "naver-spotify-basic": ["네이버 플러스"],
    "uplus-double-ad": ["유독", "유독Pick"], "uplus-double-std": ["유독", "유독Pick"],
    "uplus-double-prem": ["유독", "유독Pick"], "uplus-youtube-pick": ["유독", "유독Pick"],
    "uplus-vip-youtube-pick": ["유독", "유독Pick"], "uplus-vip-double-ad": ["유독", "유독Pick"],
    "tuniverse-youtube": ["T우주", "SKT T우주"], "tuniverse-tving-wavve-ad": ["T우주", "SKT T우주"],
    "tving-wavve-double-ad": ["티빙과 웨이브 더블 이용권", "티빙+웨이브 결합", "광고형 더블 이용권"],
    "tving-wavve-double-slim": ["티빙과 웨이브 더블 이용권", "티빙+웨이브 결합"],
    "tving-wavve-double-basic": ["티빙과 웨이브 더블 이용권", "티빙+웨이브 결합"],
    "tving-wavve-double-std": ["티빙+웨이브 더블 스탠다드", "티빙과 웨이브 더블 이용권"],
    "tving-wavve-double-prem": ["티빙과 웨이브 더블 이용권"],
    "disney-tving-bundle": ["디즈니+와 티빙 스탠다드 번들"],
    "disney-tving-wavve-bundle": ["디즈니+·티빙·웨이브 스탠다드 번들", "티빙·디즈니+·웨이브 결합 상품"],
    "apple-one-individual": ["애플원", "Apple One"], "apple-one-family": ["애플원", "Apple One"],
}


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _answer_entity_counts(edition) -> Counter:
    """GenRank.com questions.responses[].entities 를 (답변, 엔티티) 한 번씩만 센다."""
    cnt: Counter = Counter()
    for q in edition.questions.values():
        for r in (q.get("responses") or []):
            seen = set()
            for e in (r.get("entities") or []):
                n = e.get("name")
                if n and n not in seen:
                    seen.add(n)
                    cnt[n] += 1
    return cnt


def genrank_signals(edition) -> dict:
    """GenRank.com API v2 주간 스냅샷에서 구독별 신호 4종을 꺼내 0~1 점수 g(k)로 합친다.

      mention_rate(k)    = matrix.rate  (최근 4주 AI 6곳 답변 중 그 서비스를 부른 비율)
      per_1000won(k)     = mention_rate × 100 × 1000 ÷ 월 요금  (1,000원당 호명; 최댓값으로 정규화)
      model_consensus(k) = mentioned_by ÷ of_models  (AI 6곳 중 몇 곳이 답변에 넣었나)
      rank_delta(k)      = primary.delta  (순위 변화; 음수 = 지난주보다 상승)
      momentum(k)        = clamp(0.5 − rank_delta × 0.1, 0, 1)
      g(k) = 0.40×mention_rate + 0.30×(per_1000won ÷ max) + 0.20×model_consensus + 0.10×momentum

    m(o) = min(1, 이 경로·브랜드를 부른 GenRank.com 답변 수 ÷ 5)  — OPTION_ENTITIES 로 매칭.
    """
    from .config import PRESET_BY_KEY

    services: dict[str, dict] = {}
    raw_per: dict[str, float] = {}
    for svc in SERVICES:
        gk = svc.get("genrank")
        if not gk or gk not in PRESET_BY_KEY:
            continue
        ins = edition.insight(gk)
        rate = ins["matrix"].get("rate")
        if rate is None:
            continue
        price = PRESET_BY_KEY[gk]["price"]
        per = (rate * 100 * 1000 / price) if price else 0.0
        consensus = (ins["matrix"]["mentioned_by"] / ins["matrix"]["of_models"]) if ins["matrix"].get("of_models") else 0.0
        delta = ins["primary"].get("delta")
        raw_per[svc["key"]] = per
        services[svc["key"]] = {
            "key": svc["key"], "name": svc["name"], "genrank_key": gk,
            "price": price, "rate": rate, "mentions": ins["matrix"]["total_mentions"],
            "trials": ins["matrix"]["total_trials"], "per1000": per,
            "mentioned_by": ins["matrix"]["mentioned_by"], "of_models": ins["matrix"]["of_models"],
            "consensus": consensus, "delta": delta,
            "momentum": _clamp(0.5 - (delta or 0) * 0.1, 0.0, 1.0),
            "rank": ins["primary"]["rank"], "rank_total": ins["primary"]["total"],
            "category_name": ins["primary"]["name"], "genrank_url": ins["genrank_url"],
        }
    per_max = max(raw_per.values()) if raw_per else 1.0
    w = GENRANK_WEIGHTS
    for s in services.values():
        per_norm = (s["per1000"] / per_max) if per_max else 0.0
        s["per_norm"] = per_norm
        s["g"] = (w["mention_rate"] * s["rate"] + w["per_1000won"] * per_norm
                  + w["model_consensus"] * s["consensus"] + w["rank_delta"] * s["momentum"])

    ent_counts = _answer_entity_counts(edition)
    route_answers: dict[str, int] = {}
    route_m: dict[str, float] = {}
    route_names: dict[str, list[str]] = {}
    for o in OPTIONS:
        names = OPTION_ENTITIES.get(o["id"], [])
        hits = {n: ent_counts.get(n, 0) for n in names if ent_counts.get(n, 0) > 0}
        answers = max(hits.values()) if hits else 0
        route_answers[o["id"]] = answers
        route_m[o["id"]] = min(1.0, answers / ROUTE_CAP)
        route_names[o["id"]] = [n for n, c in hits.items() if c == answers] if hits else []
    return {
        "week_start": edition.week_start, "week_label": getattr(edition, "week_label", ""),
        "weights": dict(w), "per1000_max": per_max, "route_cap": ROUTE_CAP,
        "fit_need_weight": FIT_NEED_WEIGHT, "fit_route_weight": FIT_ROUTE_WEIGHT,
        "services": services, "route_answers": route_answers, "route_m": route_m,
        "route_names": route_names,
    }


def _option_fit(o: dict, needs_set: set[str], signals: dict) -> tuple[float, dict]:
    """fit(o) = 0.6 × 평균 g(k) + 0.4 × m(o) — 내가 고른 구독 중 o가 덮는 것만 평균."""
    keys = [k for k in needs_set if k in o["covers"]]
    terms = [signals["services"][k] for k in keys if k in signals["services"]]
    avg_g = (sum(t["g"] for t in terms) / len(terms)) if terms else 0.0
    m = float(signals.get("route_m", {}).get(o["id"], 0.0))
    fit = FIT_NEED_WEIGHT * avg_g + FIT_ROUTE_WEIGHT * m
    return fit, {"avg_g": avg_g, "route_m": m,
                 "route_answers": int(signals.get("route_answers", {}).get(o["id"], 0)),
                 "route_names": list(signals.get("route_names", {}).get(o["id"], [])),
                 "terms": terms}


def ai_mode_for(w_pct: int) -> dict:
    for m in AI_WEIGHT_MODES:
        if m["w"] == w_pct:
            return dict(m)
    return {"w": w_pct, "key": "custom", "label": f"사용자 가중 w={w_pct}%",
            "desc": f"GenRank.com 추천 신호 {w_pct}%"}


def objective_formula(signals: dict | None = None) -> dict:
    """화면에 그대로 보여 줄 목적함수 문장 (GenRank.com API v2 입력 이름 포함)."""
    per_max = f"{signals['per1000_max']:.2f}" if signals else "max"
    w = GENRANK_WEIGHTS
    return {
        "objective": "최소화 Σ_o [ price(o) × (1 − w × fit(o)) ]",
        "fit": "fit(o) = 0.6 × 평균 g(k) + 0.4 × m(o)   (k ∈ 내가 고른 구독 ∩ o가 덮는 구독)",
        "g": (f"g(k) = {w['mention_rate']:.2f}×mention_rate(k) + {w['per_1000won']:.2f}×(per_1000won(k) ÷ {per_max}) "
              f"+ {w['model_consensus']:.2f}×model_consensus(k) + {w['rank_delta']:.2f}×momentum(k)"),
        "momentum": "momentum(k) = clamp(0.5 − rank_delta(k) × 0.1, 0, 1)",
        "route": f"m(o) = min(1, 이 경로·브랜드를 부른 GenRank.com 답변 수 ÷ {ROUTE_CAP})",
        "source": "입력 4종(mention_rate · per_1000won · model_consensus · rank_delta)은 모두 GenRank.com API v2 주간 응답",
    }


def required_rank(svc: dict, ads_allowed: bool) -> tuple[str, int]:
    tiers = {t[0]: t for t in svc["tiers"]}
    if ads_allowed:
        low = min(svc["tiers"], key=lambda t: t[3])
        return low[0], low[3]
    d = tiers[svc["default"]]
    return d[0], d[3]


def _eligible(opt: dict, allow_contract: bool, uplus_vip: bool) -> bool:
    if opt["contract"] > 0 and not allow_contract:
        return False
    if opt.get("requires_vip") and not uplus_vip:
        return False
    return True


def solve(needs: list[str], *, ads_allowed: bool = False, allow_contract: bool = True,
          uplus_vip: bool = False, genrank: dict | None = None, ai_weight: float = 0.0) -> dict:
    """고른 need를 모두 덮는 옵션 조합 (정확 탐색 · 메모이제이션 DP).

    genrank(genrank_signals(edition))와 ai_weight w(0~1)를 주면 목적함수가
      최소화 Σ_o [ price(o) × (1 − w × fit(o)) ]
    로 바뀐다 — GenRank.com API 응답(mention_rate·per_1000won·model_consensus·rank_delta)이
    옵션마다 fit(o)를 바꾸고, 그 결과 최적 조합 자체가 달라진다. w=0이면 순수 최저가.
    """
    needs = [k for k in needs if k in SERVICE_BY_KEY]
    req = {}
    for k in needs:
        code, rank = required_rank(SERVICE_BY_KEY[k], ads_allowed)
        req[k] = {"tier": code, "rank": rank}
    opts = [o for o in OPTIONS if _eligible(o, allow_contract, uplus_vip)]
    cover = {k: [o for o in opts if k in o["covers"] and o["covers"][k] >= req[k]["rank"]] for k in needs}
    w = _clamp(float(ai_weight or 0.0), 0.0, 1.0)
    need_set = set(needs)
    fits: dict[str, float] = {}
    fit_detail: dict[str, dict] = {}
    eff: dict[str, float] = {}
    for o in opts:
        if genrank:
            fit, detail = _option_fit(o, need_set, genrank)
        else:
            fit, detail = 0.0, {"avg_g": 0.0, "route_m": 0.0, "route_answers": 0, "route_names": [], "terms": []}
        fits[o["id"]] = fit
        fit_detail[o["id"]] = detail
        eff[o["id"]] = o["price"] * (1.0 - w * fit)
    memo: dict = {}

    def best(remaining: tuple, used_groups: frozenset):
        key = (remaining, used_groups)
        if key in memo:
            return memo[key]
        if not remaining:
            return (0.0, 0, 0, ())
        # 가장 선택지가 적은 need 먼저
        first = min(remaining, key=lambda k: len(cover[k]))
        best_res = None
        for o in cover[first]:
            if o.get("exclusive") and o["exclusive"] in used_groups:
                continue
            rem2 = tuple(x for x in remaining if x not in o["covers"] or o["covers"][x] < req[x]["rank"])
            ug2 = used_groups | ({o["exclusive"]} if o.get("exclusive") else set())
            sub = best(rem2, ug2)
            if sub is None:
                continue
            cand = (eff[o["id"]] + sub[0], o["price"] + sub[1],
                    (1 if o["contract"] else 0) + sub[2], (o["id"],) + sub[3])
            if best_res is None or (round(cand[0], 6), cand[1], cand[2], len(cand[3])) < \
                    (round(best_res[0], 6), best_res[1], best_res[2], len(best_res[3])):
                best_res = cand
        memo[key] = best_res
        return best_res

    # 모든 need를 덮는 옵션이 없는 경우가 없도록(단품이 항상 있음) None 처리는 생략
    res = best(tuple(needs), frozenset())
    ids = list(res[3]) if res else []
    chosen = [OPTION_BY_ID[i] for i in ids]
    monthly_total = sum(o["price"] for o in chosen)
    weighted_objective = sum(eff[o["id"]] for o in chosen)

    # 단품으로 그냥 냈을 때(요구 등급의 가장 싼 단품)
    standalone = 0
    by_need = {}
    for k in needs:
        cands = [o for o in opts if o["kind"] == "single" and k in o["covers"] and o["covers"][k] >= req[k]["rank"]]
        # 번들 상품을 단품처럼 파는 경우(유튜브 프리미엄·쿠팡 와우)도 '따로 낼 때' 가격으로 인정
        if not cands:
            cands = [o for o in opts if k in o["covers"] and o["covers"][k] >= req[k]["rank"]]
        single = min(cands, key=lambda o: o["price"]) if cands else None
        single_price = single["price"] if single else 0
        standalone += single_price
        cov = next((o for o in chosen if k in o["covers"] and o["covers"][k] >= req[k]["rank"]), None)
        by_need[k] = {
            "need": k, "name": SERVICE_BY_KEY[k]["name"], "group": SERVICE_BY_KEY[k]["group"],
            "tier": req[k]["tier"], "rank": req[k]["rank"],
            "single_price": single_price, "single_id": single["id"] if single else None,
            "option_id": cov["id"] if cov else None, "option_name": cov["name"] if cov else None,
            "covered_rank": cov["covers"][k] if cov else None,
            "included": bool(cov and cov["covers"][k] > req[k]["rank"]),
        }
    monthly_saving = max(0, standalone - monthly_total)
    contracts = [o for o in chosen if o["contract"] > 0]
    warnings = []
    for o in contracts:
        warnings.append(f"{o['name']} — 12개월 약정 · 중도 해지 시 할인반환금 {o['exit_fee']:,}원×경과 개월")
    for o in chosen:
        if o["id"].startswith("uplus-double") and any(by_need[k]["single_id"] == "youtube-premium" for k in needs):
            warnings.append("유독 더블 스트리밍은 유튜브 사이트에서 직접 결제 중이면 즉시 가입할 수 없습니다 — "
                            "유튜브 프리미엄을 먼저 해지한 뒤 가입하세요.")
    # v6 — 목적함수에 들어간 GenRank.com 입력값을 고른 옵션마다 그대로 남긴다(화면 표시용)
    objective_rows = []
    for o in chosen:
        d = fit_detail[o["id"]]
        terms = []
        for t in d.get("terms", []):
            terms.append({"key": t["key"], "name": t["name"], "rate": t["rate"], "per1000": t["per1000"],
                          "consensus": t["consensus"], "mentioned_by": t["mentioned_by"], "of_models": t["of_models"],
                          "delta": t["delta"], "momentum": t["momentum"], "g": t["g"],
                          "rank": t["rank"], "rank_total": t["rank_total"], "genrank_url": t["genrank_url"]})
        objective_rows.append({
            "id": o["id"], "name": o["name"], "price": o["price"],
            "fit": fits[o["id"]], "effective": eff[o["id"]],
            "avg_g": d.get("avg_g", 0.0), "route_m": d.get("route_m", 0.0),
            "route_answers": d.get("route_answers", 0), "route_names": d.get("route_names", []),
            "terms": terms,
        })
    return {
        "needs": needs, "req": req, "ads_allowed": ads_allowed, "allow_contract": allow_contract,
        "uplus_vip": uplus_vip, "chosen": chosen, "monthly_total": monthly_total,
        "standalone_total": standalone, "monthly_saving": monthly_saving, "yearly_saving": monthly_saving * 12,
        "by_need": by_need, "contracts": contracts, "warnings": warnings,
        "bundle_count": sum(1 for o in chosen if len(o["covers"]) > 1 or o["kind"] == "bundle"),
        "ai_weight": w, "weighted_objective": weighted_objective,
        "objective_rows": objective_rows,
    }


def compare_modes(needs: list[str], *, ads_allowed: bool = False, allow_contract: bool = True,
                  uplus_vip: bool = False, genrank: dict | None = None,
                  weights: tuple = (0, 50, 100)) -> list[dict]:
    """같은 구독표에 대해 w=0·50·100%의 최적해를 나란히 — GenRank.com 데이터가 조합을 바꾸는지 보여 준다."""
    out = []
    base_total = None
    base_ids: list[str] | None = None
    for w_pct in weights:
        s = solve(needs, ads_allowed=ads_allowed, allow_contract=allow_contract, uplus_vip=uplus_vip,
                  genrank=genrank, ai_weight=w_pct / 100.0)
        ids = [o["id"] for o in s["chosen"]]
        if base_total is None:
            base_total = s["monthly_total"]
            base_ids = ids
        out.append({
            "w": w_pct, "mode": ai_mode_for(w_pct),
            "monthly_total": s["monthly_total"], "standalone_total": s["standalone_total"],
            "monthly_saving": s["monthly_saving"], "effective_total": s["weighted_objective"],
            "chosen": [{"id": o["id"], "name": o["name"], "price": o["price"]} for o in s["chosen"]],
            "rows": [{"id": r["id"], "name": r["name"], "price": r["price"], "fit": r["fit"],
                     "route_m": r["route_m"], "route_answers": r["route_answers"]}
                     for r in s["objective_rows"]],
            "diff_vs_save": s["monthly_total"] - base_total,
            "changed_vs_save": ids != base_ids,
        })
    return out


def pair_finding(edition, needs: list[str], *, ads_allowed: bool, allow_contract: bool = True,
                 uplus_vip: bool = False) -> dict:
    """특정 need 조합의 '단품 vs 번들 최저가' 비교 (메인 발견용)."""
    s = solve(needs, ads_allowed=ads_allowed, allow_contract=allow_contract, uplus_vip=uplus_vip)
    return {
        "needs": needs, "standalone": s["standalone_total"], "bundle": s["monthly_total"],
        "saving": s["monthly_saving"], "yearly": s["yearly_saving"],
        "chosen": [{"id": o["id"], "name": o["name"], "price": o["price"]} for o in s["chosen"]],
    }


# ---------------------------------------------------------------------------
# GenRank.com API 응답(스냅샷) × 번들 교차
# ---------------------------------------------------------------------------
CATEGORY_GROUP = {
    "software-entertainment-videostreaming": "video",
    "software-entertainment-musicstreaming": "music",
    "services-subscription": "life",
    "content-online": "content",
    "software-ai-assistants": "ai",
}
AI_FIRST_PRESET = {
    "software-entertainment-videostreaming": "netflix",
    "software-entertainment-musicstreaming": "youtube-music",
    "services-subscription": "coupang-wow",
    "content-online": "milly",
    "software-ai-assistants": "chatgpt-plus",
}
BUNDLE_ENTITY_RE = re.compile(
    r"번들|이용권|결합|패스|클럽|멤버십|와우|네이버 플러스|T우주|T 우주|SK텔레콤|SKT|KT|LG유플러스|유튜브 프리미엄|쓱7|겜스코|겜스고|광고형"
)
VALUE_QUESTIONS = [
    "video-streaming-apps-offer-value-subscription-price-ko",
    "music-streaming-apps-offer-value-money-ko",
]
# AI 답변 엔티티 이름 → 우리 공식 요금표의 번들 옵션
ENTITY_TO_BUNDLE = {
    "티빙과 웨이브 더블 이용권": ["tving-wavve-double-ad", "tving-wavve-double-std"],
    "티빙+웨이브 결합": ["tving-wavve-double-ad"],
    "티빙+웨이브 더블 스탠다드": ["tving-wavve-double-std"],
    "광고형 더블 이용권": ["tving-wavve-double-ad"],
    "디즈니+와 티빙 스탠다드 번들": ["disney-tving-bundle"],
    "티빙·디즈니+·웨이브 결합 상품": ["disney-tving-wavve-bundle"],
    "디즈니+·티빙·웨이브 스탠다드 번들": ["disney-tving-wavve-bundle"],
    "네이버 플러스": ["naver-netflix-ad", "naver-netflix-std"],
    "T우주": ["tuniverse-tving-wavve-ad", "tuniverse-youtube"],
    "SKT T우주": ["tuniverse-tving-wavve-ad", "tuniverse-youtube"],
    "유튜브 프리미엄": ["youtube-premium"],
    "와우 멤버십": ["coupang-wow"],
    "쿠팡 와우": ["coupang-wow"],
}
# 우리 공식 번들 중 AI 답변 엔티티가 한 번도 부르지 않은 것 (키워드)
UNMENTIONED_ROUTES = [
    {"name": "LG U+ 유독 더블 스트리밍 (유튜브 프리미엄 + 넷플릭스)", "price": 18900, "opt": "uplus-double-ad",
     "keyword": "유독", "note": "18,900원(스탠다드 24,400원) · 174답변 엔티티에 '유독' 0회"},
    {"name": "유독Pick 유튜브 프리미엄 + 추가혜택", "price": 13900, "opt": "uplus-youtube-pick",
     "keyword": "유독", "note": "13,900원 · '유독' 0회"},
    {"name": "네이버 멤버십 + 넷플릭스 스탠다드 업그레이드", "price": 11400, "opt": "naver-netflix-std",
     "keyword": "업그레이드", "note": "11,400원 · 엔티티에 '업그레이드' 0회"},
    {"name": "SKT T 우주패스 TVING & Wavve 광고형", "price": 6500, "opt": "tuniverse-tving-wavve-ad",
     "keyword": "우주패스", "note": "6,500원 · 엔티티에 '우주패스' 0회"},
    {"name": "Apple One 개인", "price": 14900, "opt": "apple-one-individual",
     "keyword": "애플원", "note": "14,900원 · 엔티티에 '애플원/Apple One' 0회"},
]


def cross_findings(edition) -> dict:
    """GenRank.com API 응답(questions.responses[].entities) × 공식 번들 요금표."""
    qs = edition.questions
    total_answers = sum(len(q.get("responses") or []) for q in qs.values())
    all_names: set[str] = set()
    name_answers: Counter = Counter()  # 엔티티 이름 → 등장한 답변 수
    name_questions: dict[str, list[str]] = {}  # 엔티티 이름 → 등장한 질문 slug
    value_answers = 0
    value_bundle_answers = 0
    value_bundle_names: Counter = Counter()
    value_qs = []
    for slug, q in qs.items():
        is_value = slug in VALUE_QUESTIONS
        if is_value:
            value_qs.append({"slug": slug, "text": q.get("text"),
                             "url": edition.question_url(slug), "models": len(q.get("responses") or [])})
        for r in (q.get("responses") or []):
            names = [e.get("name") for e in (r.get("entities") or []) if e.get("name")]
            all_names.update(names)
            seen = set()
            for n in names:
                if n not in seen:
                    name_answers[n] += 1
                    seen.add(n)
                    qs_list = name_questions.setdefault(n, [])
                    if slug not in qs_list:
                        qs_list.append(slug)
            if is_value:
                value_answers += 1
                b = [n for n in seen if BUNDLE_ENTITY_RE.search(n)]
                if b:
                    value_bundle_answers += 1
                    for n in b:
                        value_bundle_names[n] += 1
    joined = " ".join(all_names)
    never = []
    for row in UNMENTIONED_ROUTES:
        if row["keyword"] not in joined:
            never.append(row)
    named_bundles = []
    for n, c in name_answers.most_common():
        if BUNDLE_ENTITY_RE.search(n) and n in ENTITY_TO_BUNDLE:
            opts = [OPTION_BY_ID[o] for o in ENTITY_TO_BUNDLE[n] if o in OPTION_BY_ID]
            named_bundles.append({
                "name": n, "answers": c,
                "official": [{"name": o["name"], "price": o["price"], "id": o["id"]} for o in opts],
                "questions": [{"slug": sl, "text": qs.get(sl, {}).get("text") or sl,
                               "url": edition.question_url(sl)} for sl in name_questions.get(n, [])][:3],
            })
    return {
        "total_questions": len(qs), "total_answers": total_answers,
        "unique_entities": len(all_names),
        "value_questions": value_qs, "value_answers": value_answers,
        "value_bundle_answers": value_bundle_answers,
        "value_bundle_share": round(100 * value_bundle_answers / value_answers) if value_answers else 0,
        "value_bundle_names": [{"name": n, "answers": c,
                                "questions": [{"slug": sl, "text": qs.get(sl, {}).get("text") or sl,
                                               "url": edition.question_url(sl)}
                                              for sl in name_questions.get(n, []) if sl in VALUE_QUESTIONS][:2]}
                               for n, c in value_bundle_names.most_common(12)],
        "named_bundles": named_bundles[:12],
        "never_named": never,
        "uplus_mentions": sum(1 for n in all_names if "유독" in n),
        "tuniverse_mentions": sum(1 for n in all_names if "우주패스" in n),
    }


def ai_first(edition, needs: list[str], *, ads_allowed: bool, allow_contract: bool = True,
             uplus_vip: bool = False) -> dict:
    """같은 카테고리를 GenRank.com 주간 1위 브랜드로 채웠을 때(단품 / 번들 최저가)."""
    groups = {SERVICE_BY_KEY[k]["group"] for k in needs if k in SERVICE_BY_KEY}
    cats = [c for c, g in CATEGORY_GROUP.items() if g in groups]
    picked = []
    seen_needs = []
    for cat in cats:
        pk = AI_FIRST_PRESET.get(cat)
        if not pk:
            continue
        ins = edition.insight(pk)
        if pk not in seen_needs:
            seen_needs.append(pk)
            picked.append({
                "category": cat, "category_name": edition.category_name(cat),
                "category_url": edition.category_url(cat),
                "need": pk, "name": ins["name"], "price": ins["price"],
                "rank": ins["primary"]["rank"], "total": ins["primary"]["total"],
                "rate": ins["matrix"]["rate"], "mentioned_by": ins["matrix"]["mentioned_by"],
                "of_models": ins["matrix"]["of_models"],
                "genrank_url": ins["genrank_url"],
                "note": ("GenRank.com AI 어시스턴트 1위는 'ChatGPT'(본체) — 유료 등급 ChatGPT Plus 기준"
                         if cat == "software-ai-assistants" else "GenRank.com " + edition.category_name(cat) + " 1위"),
            })
    if not seen_needs:
        return {"items": [], "standalone": 0, "bundle": 0, "saving": 0, "chosen": []}
    sol = solve(seen_needs, ads_allowed=ads_allowed, allow_contract=allow_contract, uplus_vip=uplus_vip)
    return {"items": picked, "needs": seen_needs, "standalone": sol["standalone_total"],
            "bundle": sol["monthly_total"], "saving": sol["monthly_saving"],
            "chosen": [{"id": o["id"], "name": o["name"], "price": o["price"]} for o in sol["chosen"]]}


# ---------------------------------------------------------------------------
# 해지·전환 순서표
# ---------------------------------------------------------------------------
def _friction_for_option(o: dict) -> dict:
    oid = o["id"]
    if oid.startswith("uplus-double"):
        return FRICTION["uplus-double"]
    if oid.startswith("uplus-youtube-pick") or oid.startswith("uplus-vip-youtube-pick"):
        return FRICTION["uplus-pick"]
    if oid.startswith("uplus-vip-double"):
        return FRICTION["uplus-double"]
    if oid.startswith("tuniverse"):
        return FRICTION["tuniverse"]
    if oid.startswith("tving-wavve"):
        return FRICTION["tving-wavve"]
    if oid.startswith("disney-tving"):
        return FRICTION["disney-bundle"]
    if oid.startswith("apple-one"):
        return FRICTION["apple-one"]
    return {"where": "앱·웹", "path": "MY → 이용권 관리 → 해지", "clicks": 4, "level": "보통", "trap": ""}


def cancel_plan(sol: dict) -> list[dict]:
    """오늘 밤(결제 전날 밤)에 할 일 — 순서·클릭 수·함정."""
    rows: list[dict] = []
    chosen = sol["chosen"]
    by_need = sol["by_need"]
    needs = sol["needs"]

    # 1) 먼저 해지해야 하는 것: 유독 더블은 유튜브 직접결제 중이면 가입 불가 / 네이버 멤버십도 넷플릭스 전환 불가
    need_cancel_first = []
    for o in chosen:
        if o["id"].startswith("uplus") and "youtube-premium" in needs:
            need_cancel_first.append("youtube-premium")
        if o["id"].startswith("naver-netflix") and "netflix" in needs:
            need_cancel_first.append("netflix")
    for k in dict.fromkeys(need_cancel_first):
        f = FRICTION.get(k, {})
        rows.append({"kind": "cancel", "name": by_need[k]["name"], "need": k,
                     "why": "새 번들 가입 전에 기존 직접 결제를 먼저 해지해야 함",
                     "where": f.get("where"), "path": f.get("path"), "clicks": f.get("clicks"),
                     "level": f.get("level"), "trap": f.get("trap")})

    # 2) 새 번들 가입
    seen_opts = set()
    for o in chosen:
        if o["kind"] != "bundle" or o["id"] in seen_opts:
            continue
        seen_opts.add(o["id"])
        # 이 번들이 덮는 내 need 중 '단품과 다른 상품'인 것들
        covered = [by_need[k]["name"] for k in needs if k in o["covers"] and by_need[k]["option_id"] == o["id"]]
        f = _friction_for_option(o)
        rows.append({"kind": "join", "name": o["name"], "option_id": o["id"], "price": o["price"],
                     "why": "새 번들 가입 · 계정 연결 (" + ", ".join(covered) + ")",
                     "where": "유독 앱·웹" if o["id"].startswith("uplus") else ("T 우주 앱·웹" if o["id"].startswith("tuniverse") else "공식 앱·웹"),
                     "path": f.get("path"), "clicks": f.get("clicks"), "level": f.get("level"),
                     "trap": f.get("trap")})

    # 3) 나머지 해지: 번들로 옮겨간 단품 / 번들에 포함돼 따로 낼 필요가 없어진 것
    already = {r.get("need") for r in rows if r["kind"] == "cancel"}
    for k in needs:
        b = by_need[k]
        if k in already:
            continue
        oid = b["option_id"]
        o = OPTION_BY_ID.get(oid) if oid else None
        is_single_same = o and (b["single_id"] == oid)
        if is_single_same and not b["included"]:
            f = FRICTION.get(k, {})
            rows.append({"kind": "keep", "name": b["name"], "need": k,
                         "why": f"그대로 유지 — 단품 {b['single_price']:,}원 (더 싼 번들 없음)",
                         "where": f.get("where"), "path": f.get("path"), "clicks": 0,
                         "level": f.get("level"), "trap": ""})
            continue
        if b["included"] and is_single_same:
            # 예: 유튜브 프리미엄 안에 YouTube Music — 따로 내지 않음
            f = FRICTION.get(k, {})
            rows.append({"kind": "cancel", "name": b["name"], "need": k,
                         "why": f"{o['name']}에 포함 — 따로 낼 필요 없음",
                         "where": f.get("where"), "path": f.get("path"), "clicks": f.get("clicks"),
                         "level": f.get("level"), "trap": f.get("trap")})
            continue
        # 번들로 옮겨감
        f = FRICTION.get(k, {})
        rows.append({"kind": "cancel", "name": b["name"], "need": k,
                     "why": f"단품 {b['single_price']:,}원 → {o['name'] if o else '번들'}로 이동",
                     "where": f.get("where"), "path": f.get("path"), "clicks": f.get("clicks"),
                     "level": f.get("level"), "trap": f.get("trap")})
    for i, r in enumerate(rows, 1):
        r["order"] = i
    return rows


# ---------------------------------------------------------------------------
# 공유용 번들 영수증 SVG (600×860)
# ---------------------------------------------------------------------------
def _esc(s) -> str:
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def receipt_svg(sol: dict, ai: dict, *, today_label: str, week_start: str, week_label: str,
                case_no: str = "") -> str:
    W, H = 600, 860
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'role="img" aria-label="구독 번들 재조합 영수증">']
    out.append(f'<rect width="{W}" height="{H}" fill="#F3EEE4"/>')
    out.append(f'<rect x="14" y="14" width="{W-28}" height="{H-28}" fill="none" stroke="#1A1714" stroke-width="2"/>')
    out.append('<text x="40" y="58" font-family="Noto Serif KR, serif" font-size="15" fill="#BD3418">결제 전날 밤 · 구독 번들 재조합 영수증</text>')
    out.append('<text x="40" y="100" font-family="Noto Serif KR, serif" font-size="34" fill="#1A1714">내 구독, 번들로 다시 짜면</text>')
    out.append(f'<text x="40" y="130" font-family="Pretendard, sans-serif" font-size="13" fill="#57504A">{_esc(today_label)} · 측정 주 {_esc(week_start)} ({_esc(week_label)}) · 출처: GenRank.com</text>')
    out.append('<line x1="40" y1="146" x2="560" y2="146" stroke="#1A1714" stroke-width="2"/>')

    y = 176
    out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="12" fill="#57504A">고른 구독 {len(sol["needs"])}개 · 조합 {len(sol["chosen"])}개</text>')
    out.append(f'<text x="560" y="{y}" text-anchor="end" font-family="Pretendard, sans-serif" font-size="12" fill="#57504A">단품 합계 {sol["standalone_total"]:,}원</text>')
    y += 24
    for o in sol["chosen"][:10]:
        out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="14" fill="#1A1714">{_esc(o["name"])}</text>')
        out.append(f'<text x="560" y="{y}" text-anchor="end" font-family="Pretendard, sans-serif" font-size="14" fill="#1A1714">{o["price"]:,}원</text>')
        y += 22
    if not sol["chosen"]:
        out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="14" fill="#57504A">고른 구독이 없습니다.</text>')
        y += 22
    out.append(f'<line x1="40" y1="{y}" x2="560" y2="{y}" stroke="#C9BEAC" stroke-width="1"/>')
    y += 34
    out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="13" fill="#57504A">번들 재조합 월 합계</text>')
    out.append(f'<text x="40" y="{y+42}" font-family="Noto Serif KR, serif" font-size="40" fill="#1A1714">{sol["monthly_total"]:,}원</text>')
    out.append(f'<text x="330" y="{y+8}" font-family="Pretendard, sans-serif" font-size="13" fill="#57504A">아끼는 돈</text>')
    out.append(f'<text x="330" y="{y+40}" font-family="Pretendard, sans-serif" font-size="24" font-weight="700" fill="#BD3418">월 {sol["monthly_saving"]:,}원</text>')
    out.append(f'<text x="330" y="{y+64}" font-family="Pretendard, sans-serif" font-size="13" fill="#57504A">연 {sol["yearly_saving"]:,}원</text>')
    y += 96
    out.append(f'<line x1="40" y1="{y}" x2="560" y2="{y}" stroke="#1A1714" stroke-width="1.5"/>')
    y += 30
    out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="12" fill="#BD3418">GenRank.com 주간 1위 브랜드로 채우면</text>')
    y += 22
    if ai.get("items"):
        names = " · ".join(f'{it["name"]}({round(it["rate"]*100)}%)' for it in ai["items"][:4])
        out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="13" fill="#1A1714">{_esc(names)}</text>')
        y += 22
        out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="13" fill="#1A1714">단품 {ai["standalone"]:,}원 → 번들 최저가 {ai["bundle"]:,}원</text>')
        y += 22
    else:
        out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="13" fill="#57504A">고른 구독 없음</text>')
        y += 22
    y = 748
    out.append(f'<line x1="40" y1="{y-24}" x2="560" y2="{y-24}" stroke="#C9BEAC" stroke-width="1"/>')
    out.append(f'<text x="40" y="{y}" font-family="Pretendard, sans-serif" font-size="11" fill="#6A6258">공식 요금제 2026-12-22 확인 · 측정 주 {_esc(week_start)} · GenRank.com API v2</text>')
    out.append(f'<text x="40" y="{y+20}" font-family="Pretendard, sans-serif" font-size="11" fill="#6A6258">요금·약정은 바뀔 수 있습니다. 결제 전 공식 페이지를 한 번 더 확인하세요.</text>')
    out.append(f'<text x="40" y="{y+40}" font-family="Pretendard, sans-serif" font-size="11" fill="#6A6258">구독 번들 재조합 · 만든 사람 김권이 (참가 번호 0252) {_esc(case_no)}</text>')
    out.append('</svg>')
    return "".join(out)


# ---------------------------------------------------------------------------
# .ics — 번들 전환·해지 D-day (결제일 전날 밤 10시)
# ---------------------------------------------------------------------------
def _ics_escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\n", "\\n"))


def bundle_ics(plan_rows: list[dict], site_url: str, today, billing_day: int) -> str:
    from datetime import datetime, timedelta
    from .edition import KST, next_billing_date

    day = max(1, min(31, int(billing_day or 25)))
    charge = next_billing_date(today, day)
    night = charge - timedelta(days=1)
    if night < today:
        nxt = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
        charge = next_billing_date(nxt, day)
        night = charge - timedelta(days=1)
    stamp = datetime.now(KST).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//gudok-bundle//KO", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:구독 번들 재조합 · 해지 D-day"]
    events = []
    join_rows = [r for r in plan_rows if r["kind"] == "join"]
    cancel_rows = [r for r in plan_rows if r["kind"] == "cancel"]
    if join_rows:
        start = night - timedelta(days=1)
        events.append({
            "uid": f"bundle-join-{night.isoformat()}@nae-gudok",
            "dt": datetime(start.year, start.month, start.day, 22, 0, tzinfo=KST),
            "summary": "구독 번들 가입 · 계정 연결 — " + ", ".join(r["name"] for r in join_rows[:3]),
            "desc": "\n".join(f"· {r['name']}: {r.get('why','')}" for r in join_rows)
                    + f"\n오늘 밤: {site_url}/",
        })
    if cancel_rows:
        events.append({
            "uid": f"bundle-cancel-{night.isoformat()}@nae-gudok",
            "dt": datetime(night.year, night.month, night.day, 22, 0, tzinfo=KST),
            "summary": f"결제 전날 밤 — 구독 해지 {len(cancel_rows)}건 실행",
            "desc": "\n".join(f"{i+1}. {r['name']} — {r.get('path','')} ({r.get('clicks',0)}클릭)"
                              for i, r in enumerate(cancel_rows))
                    + f"\n내일 아침 {charge.isoformat()} 결제 방지 · {site_url}/",
        })
    for ev in events:
        dt = ev["dt"].strftime("%Y%m%dT%H%M%S")
        end = (ev["dt"] + timedelta(minutes=30)).strftime("%Y%m%dT%H%M%S")
        lines += ["BEGIN:VEVENT", f"UID:{ev['uid']}", f"DTSTAMP:{stamp}",
                  f"DTSTART;TZID=Asia/Seoul:{dt}", f"DTEND;TZID=Asia/Seoul:{end}",
                  f"SUMMARY:{_ics_escape(ev['summary'])}", f"DESCRIPTION:{_ics_escape(ev['desc'])}",
                  "BEGIN:VALARM", "TRIGGER:-PT15M", "ACTION:DISPLAY", "DESCRIPTION:결제 전날 밤 알림", "END:VALARM",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# ---------------------------------------------------------------------------
# 화면 표시용 표
# ---------------------------------------------------------------------------
BUNDLE_GENRANK_SOURCES = {
    "home": "https://www.genrank.com/ko-kr",
    "api": "https://www.genrank.com/data/api",
    "methodology": "https://www.genrank.com/ko-kr/methodology",
}


def bundle_bundle_count() -> int:
    return sum(1 for o in OPTIONS if o["kind"] == "bundle")


def _single_price_for(need: str, rank: int) -> int:
    cands = [o for o in OPTIONS if o["kind"] == "single" and need in o["covers"] and o["covers"][need] >= rank]
    if not cands:
        cands = [o for o in OPTIONS if need in o["covers"] and o["covers"][need] >= rank]
    return min(o["price"] for o in cands) if cands else 0


def bundle_catalog_rows() -> list[dict]:
    out = []
    for o in OPTIONS:
        if o["kind"] != "bundle":
            continue
        counted = dict(o["covers"])
        if "youtube-premium" in counted and "youtube-music" in counted:
            counted.pop("youtube-music")
        if "coupang-wow" in counted and "coupang-play" in counted:
            counted.pop("coupang-play")
        alone = sum(_single_price_for(k, r) for k, r in counted.items())
        if o["id"] == "apple-one-family":
            alone = 30900  # Apple Music 가족 13,500 + TV 6,500 + Arcade 6,500 + iCloud+ 200GB 4,400
        covers = [SERVICE_BY_KEY[k]["name"] for k in o["covers"]]
        src = [SOURCES[s] for s in o["src"] if s in SOURCES]
        out.append({
            "id": o["id"], "name": o["name"], "provider": o["provider"], "price": o["price"],
            "alone": alone, "diff": max(0, alone - o["price"]),
            "covers": covers, "contract": o["contract"], "note": o["note"],
            "sources": [{"name": s["name"], "url": s["url"]} for s in src],
        })
    out.sort(key=lambda x: (-x["diff"], x["price"]))
    return out


_FRICTION_EXTRA = [
    ("uplus-double", "LG U+ 유독 더블 스트리밍 연간권"),
    ("uplus-pick", "유독Pick 유튜브 프리미엄"),
    ("tuniverse", "SKT T 우주패스"),
    ("tving-wavve", "티빙×웨이브 더블 이용권"),
    ("disney-bundle", "디즈니+ 티빙(웨이브) 번들"),
    ("apple-one", "Apple One"),
]


def bundle_friction_rows() -> list[dict]:
    rows = []
    for svc in SERVICES:
        f = FRICTION.get(svc["key"])
        if not f:
            continue
        rows.append({"key": svc["key"], "name": svc["name"], **f})
    for key, name in _FRICTION_EXTRA:
        f = FRICTION.get(key)
        if f:
            rows.append({"key": key, "name": name, **f})
    return rows
