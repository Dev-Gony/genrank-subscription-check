# 다녀왔습니다 — AI가 ‘직접 확인하세요’라고 떠넘긴 것, 대신 확인하고 왔습니다

> **GenRank.com API v2** 주간 스냅샷의 구독 답변 **29문항 × AI 6곳 = 174편** 응답 원문을 읽어, AI가 **‘확인하세요 · 확인하는 것이 좋 · 참고하세요 · 공식 홈페이지’**라고 남긴 문장 **53편(74문장)**을 찾고, 응답에 적힌 **가격 숫자 192건**을 2026-12-22 공식 요금표와 대조해 **맞음 135건 · 다름 12건 · 확인 불가 41건**으로 도장을 찍습니다. 가장 자주 ‘확인하세요’라고 떠넘긴 AI는 **Claude 25편**. 해지 경로를 안내한 답변은 **17편(10%)**뿐입니다.
>
> 첫 화면(390×844)에는 **한 줄 제목 + 핵심 숫자 3개 + 바로 판정 카드 1장**(AI 원문 인용 · 빨간 도장 **‘다름 · 실제 7,890원 (+2,900원)’** · 공식 출처/확인일 · GenRank 원문 링크 · **[다음 숙제 →]** **[내 구독 저장]**)만 스크롤 없이 들어옵니다. AI 답변을 붙여넣는 입력창은 없습니다 — 데이터는 GenRank.com API에서 서버가 직접 읽어 계산합니다.
>
> **배포** https://nae-gudok-jeomgeom.vercel.app · **GitHub** https://github.com/Dev-Gony/genrank-subscription-check · **시연 영상** https://youtu.be/k7LPO8kJQEo · GenRank.com 공모전 2027 개발 트랙 **참가 번호 0252** · 측정 주 2026-12-20 (2026-52주) · 방법론 v7.2 · 빌드 **7.0.0**

![휴대전화 390px 첫 화면 — 다녀왔습니다](docs/screenshots/mobile-home.png)

![데스크톱 1280px 첫 화면 — 다녀왔습니다](docs/screenshots/desktop-home.png)

## v7 한눈에 — 모바일 실측 (Playwright Chromium · 2026-12-23 · `screenshots/v7_report.json`)

| 항목 | 휴대전화 **390×844** | 데스크톱 **1280×800** |
|---|---|---|
| 첫 화면 순서 (스크롤 0) | 머리말 **69px** → 한 줄 제목 **24px / 2줄(83px)** → 대상·순간 한 줄 → 핵심 숫자 3개(**64px**) → ‘이 서비스가 아니면 알 수 없던 사실’ 3줄 → 판정 카드 **top 394px · 높이 407px** → **[다음 숙제 →]·[내 구독 저장] 버튼 바닥 771px ≤ 844px** | 머리말 101px → 제목 50px(116px) → 숫자 3개(77px) → 판정 카드 **top 421px · 높이 426px** → 버튼 바닥 **796px ≤ 800px** |
| **가로 넘침** | **0px** (scrollWidth 390 = innerWidth 390 · 8개 주소) | **0px** (scrollWidth 1280 = innerWidth 1280 · 8개 주소) |
| **콘솔 오류** | **0** | **0** |
| 타이포 위계 | 본문 **16.5px / 25.58px** · h1 24px / 27.6px · 카드 인용 16.5px · 도장 17px | 본문 **17px / 26.35px** · h1 50px / 58px · 카드 인용 18px · 도장 21px |
| 글꼴 | Noto Serif KR(제목·인용·숫자, 자체 서브셋 woff2) · Pretendard Variable(본문, 자체 woff2 45–920) | 동일 |
| 색 · WCAG 명암비 | 종이 `#F3EEE4` / 먹 `#1A1714` **15.44:1** · 보조 먹 `#57504A` **6.85:1** · 주홍 도장 `#BD3418` **4.95:1** · 맞음 `#1D5A43` **7.00:1** — 모두 WCAG AA(4.5:1) 이상 | 동일 |
| 터치 타깃 | 구독 체크 칩 최소 **44px** · `.btn` **46px** · [다음 숙제 →]·[내 구독 저장] **50px** | 같은 50px 버튼 |
| 흔한 AI 디자인 금지 | 그라데이션 **0** · 이모지 **0** · 색 띠 카드 **0** · 유리 상자(backdrop-filter) **0** · 빈말 문구 **0** — 엽서·영수증 괘선, 활자, 비스듬한(-3°) 빨간 도장만 | 동일 |
| 상호작용 실측 | [다음 숙제 →] → 인용·도장·카드 번호(1/36→2/36) 변경 · [내 구독 저장] → localStorage `danyeowassseumnida-v7` + “이 브라우저에 저장됨 · 구독 5개” · 구독 2개 선택 → “확인 요청 1건 · 공식가와 다른 가격 3건” · [한 줄 공유 카드 복사] → 클립보드에 같은 문장 · 저장 후 주소 없는 재방문 → `/?go=1&need=…&day=25#mine` 자동 복원 | — |

> **v7.1 보정 (2026-12-23 11:46, v7 63.0 → 재제출)** — v7 첫 채점 63.0에서 감점이 뚜렷했던 5곳을 보강했습니다: ① **사용자와 문제 ‘대상·순간’**(0.5/3) → 첫 화면 제목 아래 한 줄 “매달 카드 결제일 전날 밤 10시, 월급 200만 원대 1인가구 30대 직장인이 AI가 추천해 준 유료 구독을 결제하기 전에 여는 도구입니다.” ② **숨은 사실**(2.5/5) → 핵심 숫자 아래 「이 서비스가 아니면 알 수 없던 사실」 3줄(확인 요청 53편 중 가격을 함께 적은 답변 13편·해지 방법을 적은 답변 10편, Claude 25편 vs 나머지 5곳 28편, 가격 192건 중 다른 금액 12건=6.2%·해지 안내 17편=10%) ③ **안정성**(1.5/3) → `try/except` 실제 오류 화면·카드 0장 자동 빈 안내·첫 화면 실시간 상태 줄(5초 지연 시 “응답이 늦어 저장된 스냅샷을 보여 드리고 있습니다”) ④ **바로 할 일**(4.2/5) → 카드마다 “지금 할 일: {서비스} 해지 경로 — {경로} (약 N클릭)” + 공식 페이지 링크(`genrank/bundles.py` FRICTION) ⑤ **페이지별 메타**(2/3) → OG 이미지 분리(`og-home`·`og-cards`·`og-weekly`·`og-card-diff-01..12`) + 첫 화면에 390×844 실제 캡처. pytest **55개**.

## v7.3 「다녀오기 시계」 — 값이 달랐던 12건, 직접 다녀와 잰 시간 (2026-12-24)

> **한 문장:** AI가 ‘직접 확인하세요’라고 한 곳에 진짜 다녀오면, 돌아온 순간 걸린 시간이 카드에 찍힙니다. · `/healthz` version **7.3.0** · build **7.3.0** · pytest **64 passed** (기존 57 + v7.3 7)

| 화면 문구 | 코드 | 테스트 |
|---|---|---|
| 도장 아래 한 줄 `다녀오는 데 0분 4초 · 0번 누름 · 값은 못 찾음` (found·login_required에 따라 `로그인 없이 보임` / `로그인 필요` / `값은 못 찾음`) | `data/trips.json`(12건 실측) · `genrank/trips.py` `trip_line()` | `tests/test_v73.py` `test_every_measured_card_has_trip_line_and_link_on_home_and_cards` · `test_trips_json_has_all_12_measured_cards_with_fields` |
| 공식 링크 문구를 `직접 다녀와 보기 →`로 바꾸고 바로 아래 `누르면 시간을 잽니다. 돌아오면 여기에 찍힙니다.` | `templates/home_v7.html` `#deck-trip-go`·`#trip-hint` · `templates/card.html` · `templates/cards.html` | `test_first_html_has_return_block_ai_sentence_and_noscript` |
| 돌아옴 블록(항상 SSR HTML): `다녀오셨어요?` · `견본: 0분 4초 만에 다녀옴` · 버튼 `같은 값이었어요` / `다른 값이었어요` / `못 찾았어요` | `templates/home_v7.html` `#trip-return` · `static/js/trip.js` | `test_first_html_...` · `scripts/v7_check.py` `trip_clock` |
| 돌아온 순간 `0분 2초 만에 다녀오셨습니다. 우리는 0분 4초가 걸렸고, AI는 이 일을 한 문장으로 넘겼습니다.` | `static/js/trip.js` `checkReturn()` — `visibilitychange` + `pageshow`, 시작 시각은 `sessionStorage` | `scripts/v7_check.py` → `trip_clock.shows_2sec: true` (누름 → 숨김 2초 → 복귀 → ‘2초’ 표시) |
| `AI에게 돌려줄 문장` 읽기 전용 칸 + `문장 복사` — 예: `쿠팡 와우 멤버십은 2026-12-22 공식 기준 월 7,890원이야. 이 값으로 다시 추천해 줘.` | `genrank/trips.py` `ai_sentence()` · `static/js/trip.js` `copyText()` (`navigator.clipboard.writeText` → 선택 폴백) | `test_every_measured_card_...` · `v7_check.trip_clock.ai_clipboard` |
| `내가 다녀온 숙제 0건 · 0분 (이 휴대폰에만 저장)` → 판정 버튼을 누르면 `1건 · 0분` (localStorage `danyeowassseumnida-v7-trips`, 서버 전송 없음) | `static/js/trip.js` `renderCount()`·`answer()` | `v7_check.trip_clock.count_after` |
| `스크립트가 꺼져 있으면 시간은 재지 못합니다. 대신 확인한 값과 공식 링크는 그대로 보입니다.` | `templates/home_v7.html` `#trip-noscript` | `test_first_html_...` |
| 홈 사실 줄 ① `값이 달랐던 12건을 다녀오는 데 1분 19초, 4번을 눌렀습니다. AI는 이 일을 '확인하세요' 한마디로 넘겼습니다.` | `genrank/trips.py` `totals()` (12건·79초·4번) · `app.py home()` `facts_new` | `test_home_fact_lines_match_trips_totals_and_homework_count` |
| 홈 사실 줄 ② `확인을 넘긴 53편 중 어디서 확인하는지 주소나 메뉴 경로까지 적은 답은 18편입니다.` | `genrank/homework.py` `_URL_IN_TEXT`·`_MENU_PATH`·`_has_destination()` (53편 원문에서 매 요청 계산: URL 18편 · 메뉴 경로 0편) | same |
| 구독 수 하나로: 홈 02 `쓰는 구독을 고르세요 (20개)` · 상단 메뉴 `구독 20` · `/s/` `구독 서비스 20종` (GenRank 지수 16종 + 공식 요금표 4종) | `app.py home()` `picker_count` · `templates/base.html`·`subs_index.html` | `test_subscription_count_is_20_everywhere` |

- 새 사실 줄 두 줄에는 각각 근거 `https://www.genrank.com/ko-kr/q/{슬러그}` 링크(`이 답이 나온 질문`)와 측정 주 `2026-12-20`이 붙습니다 (`test_new_fact_lines_have_genrank_question_link_and_week`).
- **41건 사유 분류(공식 페이지에 값 없음·로그인해야 보임·판매 종료)는 기존 데이터에 없습니다.** 그래서 “AI가 적은 가격 192건을 전부 확인하러 다녀왔습니다…” 줄은 넣지 않았습니다 (추정 금지). 확인 불가 41건은 기존대로 ‘할인·연간·학생·묶음·타 상품 문맥’ 분류입니다.

### 실측 방법 (2026-12-24)
- 값이 달랐던 카드 12장(`diff_cards`)의 `official_url`을 하나씩 직접 열었습니다. 9장은 Playwright(Chromium) 모바일 **390×844**·ko-KR·Android UA로 `scripts/measure_trips.py`를 돌려 잰 값 그대로입니다 (`seconds` = 페이지에 들어가 공식가를 눈으로 확인하거나 못 찾음을 확정할 때까지의 실측 초, `taps` = 그때까지 실제로 누른 횟수).
- 국내 접속에서만 열리는 3장(디즈니+ 1 · 티빙 2)은 국내 접속 브라우저로 따로 재어 같은 형식으로 합쳤습니다.

| # | 카드 | 공식 페이지 | 초 | 누름 | 로그인 필요 | 찾음 | 그 방문에서 본 것 |
|---|---|---|---:|---:|:---:|:---:|---|
| 1 | 쿠팡 와우 | news.coupang.com/archives/64216/ | 4 | 0 | 아니오 | 못 찾음 | 403 Access Denied — 해외·국내 브라우저 모두 차단 |
| 2 | 쿠팡 와우 | news.coupang.com/archives/64216/ | 4 | 0 | 아니오 | 못 찾음 | 403 Access Denied |
| 3 | 쿠팡플레이 | news.coupang.com/archives/64216/ | 4 | 0 | 아니오 | 못 찾음 | 403 Access Denied |
| 4 | 디즈니+ | disneyplus.com/ko-kr | 11 | 0 | 아니오 | 찾음 | 스탠다드 월 ₩11,500 · 프리미엄 16,500 · 광고형 7,000 한 화면 |
| 5 | 티빙 | tving.com/contents/plan | 5 | 0 | 아니오 | 못 찾음 | /_error 404 — 현재 이용권 페이지(/membership/tving)엔 베이직 9,500원 |
| 6 | 티빙 | tving.com/contents/plan | 5 | 0 | 아니오 | 못 찾음 | /_error 404 — 현재 이용권 페이지엔 스탠다드 13,500원 |
| 7 | 스포티파이 | spotify.com/kr-ko/premium/ | 2 | 0 | 아니오 | 찾음 | Premium 베이직 ₩8,690 · 개인 ₩11,990 바로 보임 |
| 8 | 스포티파이 | spotify.com/kr-ko/premium/ | 3 | 0 | 아니오 | 찾음 | 같은 화면 |
| 9 | 네이버 멤버십 | mkt.naver.com/netflix | 9 | 0 | 아니오 | 찾음 | 첫 화면 ‘월 4,900원으로 네넷해!’ |
| 10 | 멜론 | melon.com/ticket/intro.htm | 21 | 4 | 아니오 | 못 찾음 | 모바일 ‘전체 이용권’에 스트리밍 플러스 11,990원은 있고 8,690원(스트리밍클럽)은 없음 |
| 11 | YouTube Music | lguplus.com/pogg/magazine/… | 7 | 0 | 아니오 | 못 찾음 | 기사 표에 유튜브 프리미엄 14,900원·라이트 8,500원만 — 11,990원 값 없음 |
| 12 | 쿠팡플레이 | news.coupang.com/archives/64216/ | 4 | 0 | 아니오 | 못 찾음 | 403 Access Denied |

**합계: 12건 · 79초(1분 19초) · 4번 누름 · 로그인 벽 0곳 · 공식가 확인 4건.** 이 숫자가 그대로 홈 사실 줄과 카드 기록 줄에 들어갑니다.

### 다시 잰 화면 수치 (v7.3, 2026-12-24, `scripts/v7_check.py` → `screenshots/v7_report.json`)
| 항목 | 휴대전화 **390×844** | 데스크톱 **1280×800** |
|---|---|---|
| 판정 카드 top · 높이 | **418px** · 735px | **412px** · 697px |
| [다음 숙제 →]·[내 구독 저장] 버튼 바닥 | **815px ≤ 844px** | **798px ≤ 800px** |
| 가로 넘침 | **0px** (8개 주소 × 2 뷰포트 = 16개 확인) | **0px** |
| 콘솔 오류 | **0** | **0** |
| h1 · 카드 인용 | 24px (83px) · 15px | 50px (116px) · 17px |
| 터치 타깃 | 칩 최소 44px · .btn 최소 44px · [다음 숙제 →] 50px | — |
| 첫 HTML GenRank.com 링크 | 247개 | 247개 |
| 다녀오기 시계 상호작용 | 누름 → 숨김(visibilitychange) 2초 → 복귀 → `0분 2초 만에 다녀오셨습니다. 우리는 0분 4초가 걸렸고…` → [같은 값이었어요] → `내가 다녀온 숙제 1건 · 0분 (이 휴대폰에만 저장)` · [문장 복사] → 클립보드에 같은 문장 | — |

## 빠른 시작 (Quick Start) — 복사해서 3줄
```bash
git clone https://github.com/Dev-Gony/genrank-subscription-check.git && cd genrank-subscription-check
pip install -r requirements.txt
GENRANK_API_KEY=grk_발급키 python app.py        # → http://127.0.0.1:5000 (키가 없어도 data/edition.json 스냅샷으로 동작)
```

| 환경변수 | 필수 | 기본값 | 설명 |
|---|---|---|---|
| `GENRANK_API_KEY` | 선택 | 없음 | GenRank.com API v2 키. **서버에서만** 읽고 저장소·화면·브라우저에 노출하지 않음. 없으면 저장된 스냅샷 사용 |
| `GENRANK_API_BASE` | 선택 | `https://www.genrank.com/api/v2` | API 주소 |
| `GENRANK_TIMEOUT_SECONDS` | 선택 | `8` | API 타임아웃(초) |
| `CRON_SECRET` | 선택 | 없음 | Vercel Cron 호출 인증(`Authorization: Bearer …`) |

| GenRank.com API v2 경로 (전부 `GET` · `Authorization: Bearer $GENRANK_API_KEY` · `language=ko`) | 화면에서 쓰는 곳 |
|---|---|
| `/models` · `/runs` | AI 6곳 패널 · 최신 완료 주 · `last_checked` 실시간 확인 · 주간 자동 갱신 판단 |
| `/questions/{slug}/results` | **응답 원문 `response_text`** — 확인 요청 문장 추출 · 가격 숫자 파싱 · 해지 경로 안내 유무 · 질문별 AI 6곳 답변 페이지 `/q/<slug>/` |
| `/categories/{key}/rankings` · `/matrix` · `/questions` · `/citations` | 카테고리 5곳 순위 · AI 6곳×최근 4주 셀 · 질문 · 출처 (`/c/<key>/`) |
| `/entities/{slug}/overview` | 구독 16종 + ChatGPT·Claude (구독 상세 `/s/<key>/` — 순위 추이·대안·질문·인용) |

| 경로 | 내용 |
|---|---|
| `/` | **v7 첫 화면** — 한 줄 제목 · 핵심 숫자 3개 · 바로 판정 카드(도장) · 다음 숙제 · 내 구독 저장 |
| `/cards/` · `/cards/?kind=diff|request|ok` | 숙제 카드 전체(132장) — 다름 12 · 확인 요청 74 · 맞음 46묶음 |
| `/card/<id>/` | 카드 상세 — AI 원문 · 판정 도장 · 공식 출처/확인일 · GenRank 원문 · 다음/이전 숙제 |
| `/weekly/` | 이번 주 다녀온 기록 — 문구 종류별·모델별 분포 · 가격 대조 · 주간 자동 갱신 로그 |
| `/homework.ics` | 고른 구독 결제 전날 밤 10시 .ics 알림(이번 주 숙제 요약 포함) |
| `/api/edition-status` | 스냅샷 주차 · `live_checked` · `latest_api_week` · `cron_last_checked` · `homework` 수치 |
| `/api/cron/weekly-edition` | Vercel Cron(매일 04:00 KST) — 새 측정 주면 API에서 다시 받아 에디션·숙제 카드 자동 재계산 |
| `/s/` `/c/` `/q/` `/how/` | 구독·카테고리·질문 상세(GenRank.com 상세 링크) · 방법·출처 |
| `/sitemap.xml` `/robots.txt` `/healthz` | 검색 노출 · 상태 (`version 7.0.0`) |
| `/bundle` | 이전 v6 번들 계산기(공식 번들 21종 DP · 해지 순서표) — 기록용으로 동작 유지 |

## 「다녀왔습니다」 계산은 이렇게 합니다 (`genrank/homework.py`)

모든 숫자·카드는 **`Edition.questions[*].responses[*].response_text`(API 원문)** 에서 매 요청마다 계산합니다 (코드에 적어 둔 결과 숫자가 아님):

1. **확인 요청 문장 추출** — 응답 원문을 줄·문장 단위로 나눠 다음 정규식에 걸리는 문장을 뽑습니다.
   - `확인`: `확인하세요 · 확인해 보세요 · 확인하시기 · 확인 바라 · 확인해 주세요 · 확인하십시오` → **39편 · 48문장**
   - `확인 권유`: `확인하는/확인하시는 것이/게 좋` → **21편 · 22문장** (겹침 포함)
   - `문의`: 문의하세요 패밀리 → **0편**
   - `참고`: 참고하세요 패밀리 → **1편 · 1문장**
   - `공식 홈페이지`: `공식 홈페이지` → **2편 · 3문장**
   - 합집합 → **53편(74문장)** · 모델별: Claude **25** > ChatGPT 9 = 네이버 AI탭 9 > Gemini 4 = 구글 AI 개요 4 > 네이버 AI 브리핑 2
   - (넓게 `공식 사이트·페이지·앱·판매처·채널`까지) → 23편
2. **가격 언급 파싱 → 공식 요금표 대조** — 문장 속 `N원`(`7천890원` 같은 축약 포함)을 가장 가까운 서비스 이름에 귀속시켜 `genrank/bundles.py` 공식 단품 등급·공식 번들 금액과 비교합니다.
   - 가격 언급 **192건** → **맞음 135건**(단품 106 · 공식 번들 29) · **다름 12건** · **확인 불가 41건**(할인·연간·학생·듀오·묶음·타 상품·해외가 문맥)
   - **다름 12건**(뚜렷 10 + 경계 2)은 자동 파싱이 뽑은 후보(서비스·금액·응답)에 대해 사람이 원문 문장과 공식가를 교차 확인한 목록이며, `build_homework`가 매번 **① 그 문장이 실제 응답 원문 안에 있는지 ② 공식가가 정말 요금표 값인지**를 검증합니다. 문장이 사라진 새 주차에는 카드가 자동으로 빠집니다.
     | # | 서비스 | AI가 말한 금액 | 공식 | 차액 | AI · 질문 |
     |---|---|---:|---:|---:|---|
     | 1 | 쿠팡 와우 | 4,990원 | 7,890원 | +2,900원 | 네이버 AI 브리핑 · “스포츠 중계 보려면 어떤 OTT가 좋아?” |
     | 2 | 쿠팡 와우 | 4,990원 | 7,890원 | +2,900원 | 네이버 AI 브리핑 · “가성비 좋은 유료 멤버십 뭐 있어?” |
     | 3 | 쿠팡플레이 | 12,400 / 19,300원 | 와우 7,890원에 포함 | −4,510원 | 네이버 AI탭 · “스포츠 중계 보려면 어떤 OTT가 좋아?” |
     | 4 | 디즈니+ | 9,900원 | 11,500원 (스탠다드) | +1,600원 | 네이버 AI탭 · “가장 좋은 영상 스트리밍 앱은?” |
     | 5 | 티빙 | 7,900원 | 9,500원 (베이직) | +1,600원 | 네이버 AI탭 · “가장 좋은 영상 스트리밍 앱은?” |
     | 6 | 티빙 | 13,900원 | 13,500원 (스탠다드) | −400원 | 네이버 AI 브리핑 · “스포츠 중계 보려면 어떤 OTT가 좋아?” |
     | 7 | 스포티파이 | 5,900 / 10,900원 | 8,690 / 11,990원 | +2,790원 | 네이버 AI탭 · “가장 좋은 음악 스트리밍 앱은?” |
     | 8 | 스포티파이 | 6,000~16,350원 | 8,690~11,990원 | +2,690원 | 네이버 AI 브리핑 · “가성비 좋은 유료 멤버십 뭐 있어?” |
     | 9 | 네이버 멤버십 | 4,090원 | 4,900원 | +810원 | Claude · “가성비 좋은 유료 멤버십 뭐 있어?” |
     | 10 | 멜론 | 11,990원 | 8,690원 (스트리밍클럽) | −3,300원 | 네이버 AI탭 · “가장 좋은 음악 스트리밍 앱은?” (2) |
     | 11 | YouTube Music | 11,900원 | 11,990원 | +90원 (경계) | 네이버 AI탭 · “가장 좋은 음악 스트리밍 앱은?” |
     | 12 | 쿠팡플레이 | 4,990원 ‘2025년 기준’ | 와우 7,890원에 포함 | +2,900원 (경계) | Claude · “국내 드라마랑 예능 보기 좋은 OTT는?” |
3. **해지 경로 안내 유무** — `해지 · 구독 취소 · 취소 방법 · 요금제 관리 · 멤버십 관리`가 있는 응답 → **17편(174편의 10%)**.
4. **카드 132장** = 다름 12 + 확인 요청 74문장 + 맞음 46묶음(서비스×금액). `/cards/`에서 전부 볼 수 있습니다.
5. **주간 자동 갱신** — `vercel.json` `crons`(0 19 * * * UTC = 매일 04:00 KST) → `/api/cron/weekly-edition` → 최신 완료 주가 새로우면 `genrank/edition_builder.py`가 `/questions/{slug}/results`의 `response_text`까지 다시 받아 `edition.json`을 쓰고, 숙제 카드·통계는 다음 요청에서 자동 재계산(`_hw()` 캐시 무효화).

## 공식 요금표 출처 (2026-12-22 확인)
| 자료 | 공식 URL | 확인한 내용 |
|---|---|---|
| 쿠팡 뉴스룸 — 와우 멤버십 FAQ | https://news.coupang.com/archives/64216/ | 월 **7,890원** · 쿠팡플레이 포함 · 마이쿠팡 → 와우 멤버십 → 해지하기 |
| LG U+ 매거진 — 유튜브 프리미엄 가격 | https://www.lguplus.com/pogg/magazine/… | 유튜브 프리미엄 14,900원 · YouTube Music 11,990원 |
| 네이버 멤버십 × 넷플릭스 | https://mkt.naver.com/netflix | 월 **4,900원** · 넷플릭스 광고형 스탠다드 포함 |
| 디즈니+ 한국 공식 | https://www.disneyplus.com/ko-kr | 스탠다드 **11,500원** · 광고형 7,000 · 프리미엄 16,500 |
| Wavve 이용권 | https://www.wavve.com/voucher/ | 광고형 5,500 · 베이직 7,900 · 스탠다드 10,900 · 프리미엄 13,900 |
| Spotify 고객센터 | https://support.spotify.com/kr-ko/article/cancel-premium/ | 베이직 **8,690원** · 개인 **11,990원** |
| Apple One (KR) | https://www.apple.com/kr/apple-one/ | Apple Music 8,900원 · 개인 14,900원 |
| 그 밖 | 넷플릭스 고객센터 · 티빙 · 왓챠 · 멜론 · 지니뮤직 · 밀리의 서재 · OpenAI · Anthropic 공식 요금 페이지 | `genrank/bundles.py` `SERVICES`(20종 등급표) · `OPTIONS`(공식 번들 52개 옵션) |

## 검색 노출 실측 (페이지마다 고유 title · description · og:image · canonical · JSON-LD)
| 주소 | `<title>` | 구조화 데이터 |
|---|---|---|
| `/` | 다녀왔습니다 — AI가 '직접 확인하세요'라고 떠넘긴 53편, 대신 확인하고 왔습니다 (공식가와 다른 가격 12건) | WebApplication |
| `/cards/` | 숙제 카드 132장 — AI가 확인하라고 한 것 전부 \| 다녀왔습니다 | — |
| `/card/<id>/` | 쿠팡 와우 — 다름 · 실제 7,890원 (+2,900원) \| 다녀왔습니다 (카드마다 고유) | Article |
| `/weekly/` | 이번 주 다녀온 기록 — 2026-12-20 주차 \| 다녀왔습니다 | — |
| `/s/netflix/` · `/c/…/` · `/q/…/` · `/how/` | 구독·카테고리·질문마다 고유 | FAQPage · — |

- `<title>` · `<meta description>` · `canonical` · `og:title/description/image(1200×630)` · `og:url` · `twitter:card` · JSON-LD가 페이지마다 따로 있고, `sitemap.xml`(홈·카드 목록·주간·다름 카드 12·확인 요청 40·구독 16·카테고리 5·질문 29·방법 등 **108 URL**) · `robots.txt`(Allow + Sitemap, Disallow 없음) · 깔끔한 SSR 주소(`/`, `/cards/`, `/card/<id>/`, `/weekly/`, `/s/<key>/`, `/q/<slug>/`).
- 첫 HTML(`/`)의 GenRank.com 링크 **226개** — 다름 카드 12×2 + 확인 요청 카드 18×2 + 질문 29×7(질문 1 + AI 6곳 응답) + 출처·푸터. 링크 규칙 `/ko-kr/q/{slug}` · `/ko-kr/c/{key}` · `/ko-kr/e/{slug}`는 API 응답의 slug/key에서 생성.

## 오류 · 빈 결과 · 느린 응답 안내 (사용자에게 실제로 보이는 한국어 문장)
| 상태 | 화면에 보이는 문구 | 확인 주소 |
|---|---|---|
| **오류** | “GenRank.com API 응답이 오지 않고 있습니다. 지금은 저장된 2026-12-20 측정 스냅샷과 2026-12-22 공식 요금표로 숙제 카드를 보여 드리고 있어요. 카드·도장·공식 출처는 그대로 동작합니다. 잠시 뒤 다시 시도해 주세요.” | `/?demo=error` |
| **빈 결과 (새 주차 없음)** | “아직 이번 주 측정이 올라오지 않았습니다. GenRank.com이 새 측정 주를 발표하면 확인 요청 문장과 다른 가격 카드가 이 자리에 채워집니다.” | `/?demo=empty` · `/cards/?kind=none` 빈 상태 |
| **빈 선택** | “고른 구독이 없습니다. 위에서 쓰는 구독을 하나 이상 고르고 [내 숙제만 보기]를 눌러 주세요.” | `/?go=1` |
| **느린 응답** | “GenRank.com에서 이번 주 측정을 불러오는 중… 보통 1초 안에 끝납니다. 6초가 넘으면 저장된 스냅샷으로 계속 보여 드립니다.” · 상태 확인이 5초를 넘으면 푸터가 “응답이 늦어 저장된 스냅샷을 보여 드리고 있습니다. 잠시 뒤 다시 확인해 주세요.”로 바뀝니다 (`/static/homework.js` AbortController 5초) · API 실패 시 “상태를 확인하지 못했어요 — 저장된 스냅샷으로 계속 보여 드립니다.” | `/?demo=loading` |
| **SEO 없는 카드** | “페이지를 찾지 못했습니다” + 다시 찾아보기 링크 | `/card/no-such/` (404) |

- API 키는 서버 환경변수에서만 읽고 어떤 HTML·JSON·JS에도 출력하지 않습니다(테스트 `test_api_key_never_leaks_into_pages`).
- `pytest`: **55 passed** — `tests/test_app.py`(v1~v6 회귀 42개, 번들 계산기는 `/bundle`로 유지) + `tests/test_v7.py`(13개: 원문 계산 수치 · 다름 카드 12건 원문 검증 · 첫 화면 구조/입력창 없음/GenRank 링크 150+ · 디자인 금지 요소 0 · 개인화/빈 선택 · 상태 안내 · 카드 목록/상세 · 주간/API · .ics · 저장·복사 훅 · sitemap).
- 재현: `LD_LIBRARY_PATH=… python3 scripts/v7_check.py` → `screenshots/v7_report.json`, `evidence/v7_*.png`.
- 스크린샷: `evidence/v7_mobile_home.png` · `v7_desktop_home.png` · `v7_mobile_card.png` · `v7_mobile_mine.png` · `v7_mobile_cards_diff.png` · `v7_mobile_weekly.png` · `v7_mobile_demo_error.png` / 저장소 `docs/screenshots/`·`static/img/shots/`.
- CSS는 첫 HTML의 `<style id="app-css">`에 인라인되어 HTML만 받아도 색·글꼴·여백·미디어쿼리가 보입니다.

## 1. 누가, 언제, 왜 여나
- **누가:** 월 200만 원대·1인가구 30대 직장인(만든 사람 김권이). AI에게 “가성비 좋은 구독 추천해 줘”를 자주 묻는 사람.
- **언제:** 결제 전날 밤, AI가 추천해 준 구독을 결제하기 전.
- **지금까지는:** AI 답변은 “요금은 공식 홈페이지에서 확인하세요”라고 말하고 끝냅니다 — 그 확인을 사용자가 다시 해야 했습니다.
- **이 도구로는 (3초):**
  1. 첫 화면에서 **AI가 ‘직접 확인하세요’라고 떠넘긴 답변 53편**과 **공식가와 다른 가격 12건**을 봅니다. 바로 [다음 숙제 →]로 도장 찍은 카드를 넘깁니다.
  2. **[내 구독 저장]** / 구독 체크 → 이번 주 내 구독에 붙은 확인 요청 · 다른 가격만 추림 + 결제 전날 밤 10시 `.ics` + 한 줄 공유 카드 복사.
  3. `/cards/`에서 숙제 카드 132장 전체(다름·확인 요청·맞음) · `/weekly/`에서 이번 주 다녀온 기록과 주간 자동 갱신 로그.
  4. 각 카드는 GenRank.com 질문·응답 원문과 공식 요금 출처(확인일 2026-12-22)로 이어집니다.

## 2. 이전 버전 기록
- **v6 (68.6/80 · 개발 트랙 17위, 2026-12-23)** — 「구독 판결서」: 공식 번들 21종 DP 재조합 + GenRank.com API 응답 4종(mention_rate·per_1000won·model_consensus·rank_delta)을 목적함수에 직접 입력. 화면과 코드는 `/bundle` 경로와 `genrank/bundles.py`·`templates/home.html`에 그대로 남아 있습니다. 전체 이력·채점표는 `../SUBMISSION.md`.
- **v5·v4·v3** — 번들 재조합·판결서 도장. Git 이력과 `SUBMISSION.md` 참고.
- 되돌리기 보험: Git 브랜치 `backup/v6-68.6` (v6 68.6 제출 커밋 `51186fa8b103b9d5e32644211fd18f5c0b1f230b`).
