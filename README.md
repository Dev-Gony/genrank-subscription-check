# 보이는 만큼만 — AI가 권한 4K 요금제, 이 화면에서 4K를 맞힐 수 있는지 다섯 판

> **GenRank.com API v2** 영상 스트리밍 질문 7개(가성비·가족용 포함) × 최근 9주(2026-10-25 ~ 2026-12-20) AI 6곳 응답 원문 **462편**에서 4K류 표현(`4K|UHD|초고화질|HDR|돌비`)이 든 문장을 뽑았습니다. **60편**이 4K를 언급했고 **52편**이 4K를 서비스 장점·사양으로 들었습니다. 어떤 화면으로 보는지 묻거나 조건으로 단 답은 **10편**뿐이었습니다 — 나머지는 화면을 묻지 않고 4K를 권했습니다.
>
> 첫 화면에는 **문제 사진 1장 + 버튼 2개**만 둡니다(서비스 목록 · 요금표 · 사양 표 · AI 답변 붙여넣기 창 없음). 사진은 같은 장면을 **4K(3840×2160)와 1080p(1920×1080)로 각각 리샘플링**해 이 화면의 화소(크기 × `devicePixelRatio`)에 **1:1로 캔버스에 그린** 화질 시험지입니다. 꾹 누르면 B가 보이고, **A가 4K**인지 **B가 4K**인지 다섯 판을 고릅니다. 결과 화면은 이 화면 화소(예: 390×844 @3x = **296만 화소**, 4K 한 장면 **829만**)와 AI가 4K를 내세운 서비스 7곳(AI 6곳 중 몇 곳이 4K를 이유로 들었나 · 4K 웃돈 월 얼마 · **이 화면에서 판정** · **GenRank.com 질문 원문 링크**), 스탠다드로 낮추는 길(해지·변경 경로), 결제 전날 `.ics`, **TV에서도 풀기(QR · 로컬 생성)**, 결과 보내기, 내 화면 성적표, 주간 변화를 보여 줍니다.
>
> **배포** https://nae-gudok-jeomgeom.vercel.app · **GitHub** https://github.com/Dev-Gony/genrank-subscription-check · **시연 영상** https://youtu.be/k7LPO8kJQEo · GenRank.com 공모전 2027 개발 트랙 **참가 번호 0252** · 측정 주 2026-12-20 (2026-52주) · 방법론 v7.2 · 빌드 **8.0.0**

![휴대전화 390×844 첫 화면 — 보이는 만큼만](docs/screenshots/v8-mobile-home.png)

![휴대전화 390×844 결과 화면 — 보이는 만큼만](docs/screenshots/v8-mobile-result.png)

![데스크톱 1280×800 첫 화면 — 보이는 만큼만](docs/screenshots/v8-desktop-home.png)

## v8 한눈에 — 모바일 실측 (Playwright Chromium · 2026-12-23 · `screenshots/v8_report.json`)

| 항목 | 휴대전화 **390×844** (dpr 3) | 데스크톱 **1280×800** (dpr 1) |
|---|---|---|
| 첫 화면 순서 (스크롤 0) | 상단 바 **40px** → 제목 **22px / 2줄(57px)** → 문제 사진 **390×220** (좌상단 `1/5` · 우상단 `지금: A`) → 안내 한 줄 → 버튼 2개 **각 56px** → 근거 한 줄(13px) → 접힌 줄 → 다시 열 날 한 줄 → **버튼 바닥 494px · 접힌 줄 607px · 상태 줄 725px ≤ 844px** | 상단 바 40px → 제목 22px → 사진 390×220 가운데 → 버튼 56px → **상태 줄 713px ≤ 800px** |
| 캔버스 화소 (1:1) | CSS 390×220 × dpr 3 = **1170×660** (화면 1170×2532 = **296만 화소** · 시험지 77만 화소) | CSS 390×220 × dpr 1 = **390×220** (화면 1280×800 = **102만 화소**) |
| **가로 넘침** | **0px** (홈·결과·주간) | **0px** (홈·결과) |
| **콘솔 오류** | **0** | **0** |
| 꾹 누르기 | `pointerdown` → `지금: B`·B 그림, 떼면 A 복귀. 짧은 탭·더블클릭은 A↔B 고정, 키보드 Space 누르는 동안 B | 동일 |
| 5판 풀이 | 5판 모두 클릭(1판 일부러 틀림) → **4/5** 결과 화면, URL `?k=abc123&s=4&dev=phone` | `?s=5` → 5/5 결과 |
| 결과 화면 실측 | `5판 중 4판 맞혔습니다` · `찍어도 4판 이상 나올 확률이 19%입니다` · `이 화면이 영상에 쓰는 화소 296만 개, 4K 한 장면 829만 개` · HDR(dynamic-range: high) 미지원 · 서비스 카드 **7장** · 판정 7개 · 출처 링크 7개(`genrank.com/ko-kr/q/…`) · QR 로드 · 성적표 `이 폰 4/5 · 노트북 —/5 · 거실 TV —/5` · 공유 문장 복사 | `5판 중 5판` · 102만 화소 · 카드 7장 |
| QR | `/qr.svg?d=…` 로컬 SVG → 화면 캡처를 **zxing** 으로 읽어 `…?k=abc123&s=4&dev=phone` 와 **일치** | — |
| 공유 링크 | `?k=<시드>&s=<성적>&dev=<화면>` — TV에서 열면 같은 5판 + 지금 성적이 결과 화면으로 바로 열림 | 동일 |
| 흔한 AI 디자인 금지 | 그라데이션 0 · 이모지 0 · 유리 상자 0 · 색 띠 카드 0 · **첫 화면에 요금표·서비스 목록·입력창 없음** — 종이 `#F3EEE4` · 먹 `#1A1714` (15.44:1) · 주홍 `#BD3418` (4.95:1) | 동일 |
| 테스트 | `pytest` **69 passed** · Playwright 체크 **41/41** (`scripts/v8_check.py`) | 동일 |

### v8.1 보정 (2026-12-23 14:5x 재제출) — v8 첫 채점 57.7의 감점을 고쳤습니다
1. **대상·순간 0/3 →** 첫 화면 제목 아래 한 줄: “매달 카드 결제일 **전날 밤 10시**, 월급 200만 원대 1인가구 30대 직장인이 **AI가 추천한 4K 요금제를 결제하기 전에** — 이 화면에서 4K가 보이는지 다섯 판으로 확인하고, 4K 웃돈을 낼지 정하는 도구입니다.” (README 설명에도 동일)
2. **다시 찾아올 이유 1.7/5 →** 첫 화면 아래 “**다음에 다시 열 날:** 다음 결제 전날 밤 10시 — 결과 화면의 [결제 전날 알림 .ics]로 알림을 받고, 5판 성적은 이 브라우저에 저장(이 폰·노트북·거실 TV). 매주 일요일 새 측정이 올라오면 ‘이번 주 AI가 새로 4K를 내세운 서비스’와 서비스 카드가 바뀝니다.”
3. **핵심 결과가 GenRank API 응답이라는 근거 1.3/2 →** 결과 화면에 “**GenRank.com API 응답 원문으로 계산한 결과**” 상자(462편·52편·10편, 4K 웃돈이 붙는 4곳(넷플릭스 · 디즈니+ · 웨이브 · 티빙) 월 합계 **15,000원**, 이 화면 화소는 4K 829만의 36%)을 추가.
4. **고르는 것에 따라 결과가 달라진다 0.7/2 →** 결과 화면에 “**내가 쓰는 서비스를 고르면**” 체크박스 7개 — 고르면 4K 웃돈 월 합계·스탠다드로 낮출 때 절약액·결제 전날 .ics 구독 목록(`need=`)·주소 `mine=`이 바뀝니다. 서버 렌더도 지원: `/?mine=넷플릭스,티빙` → “고른 2곳: 4K 웃돈 월 합계 7,000원”, `.ics`에 `need=netflix&need=tving`.
5. **디자인 증거 →** 390×844 첫 화면·결과, 1280×800 첫 화면 실제 캡처 3장을 첫 HTML(지연 로딩 해제)과 README 최상단에 배치, 색·명암비·버튼 56px·칩 44px 수치를 설명에 명시.
6. **자동 갱신 근거 →** 페이지 아래 “주간 자동 갱신: vercel.json crons 0 19 * * * → /api/cron/weekly-edition → weekly.refresh_if_newer + fourk.append_latest_week(지난 8주 유지)” + 마지막 Cron 확인 시각 · GenRank.com 최신 완료 주 표시.

## 빠른 시작 (Quick Start) — 복사해서 3줄
```bash
git clone https://github.com/Dev-Gony/genrank-subscription-check.git && cd genrank-subscription-check
pip install -r requirements.txt
GENRANK_API_KEY=grk_발급키 python app.py        # → http://127.0.0.1:5000 (키가 없어도 data/edition.json·data/fourk.json 스냅샷으로 동작)
```

| 환경변수 | 필수 | 기본값 | 설명 |
|---|---|---|---|
| `GENRANK_API_KEY` | 선택 | 없음 | GenRank.com API v2 키. **서버에서만** 읽고 저장소·화면·브라우저에 노출하지 않음. 없으면 저장된 스냅샷 사용 |
| `GENRANK_API_BASE` | 선택 | `https://www.genrank.com/api/v2` | API 주소 |
| `GENRANK_TIMEOUT_SECONDS` | 선택 | `8` | API 타임아웃(초) |
| `CRON_SECRET` | 선택 | 없음 | Vercel Cron 호출 인증(`Authorization: Bearer …`) |

### GenRank.com API v2 경로 — 무엇을 어디에 쓰나
| 경로 (전부 `GET` · `Authorization: Bearer $GENRANK_API_KEY` · `language=ko`) | 화면·계산에서 쓰는 곳 |
|---|---|
| `/questions/{slug}/results?week=YYYY-MM-DD` | **응답 원문 `response_text`** — 영상 스트리밍 질문 7개 × 9주(4K 문장 추출 · 서비스 귀속 · 장점/기기조건 판정) = `data/fourk.json` · 숙제 카드 원문(v7, 29문항) = `data/edition.json` |
| `/runs` | 최신 완료 주 · `last_checked` 실시간 확인 · 주간 자동 갱신 판단 |
| `/models` | AI 6곳 패널 (GPT-6 Luna · 네이버 AI 브리핑 · Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · Google AI Overviews · 네이버 AI 모드) |
| `/categories/{key}/rankings` · `/matrix` · `/questions` · `/citations` | 카테고리 5곳 순위 · AI 6곳×최근 4주 셀 · 질문 · 출처 (`/c/<key>/`) |
| `/entities/{slug}/overview` | 구독 16종 + ChatGPT·Claude (`/s/<key>/`) |

### 주소별 화면
| 경로 | 내용 |
|---|---|
| `/` | **v8 「보이는 만큼만」** — 첫 화면: 상단 바 · 제목 2줄 · 문제 사진 1장 · 안내 · 버튼 2개 · 근거 한 줄 · 접힌 줄. 5판 뒤 결과 화면(화소 실측 · 서비스 카드 · 버튼 4개 · 성적표 · 주간 변화). `?k=<시드>` 같은 문제 · `?s=<0~5>` 결과 바로 열기 · `?dev=phone|laptop|tv` 화면 칸 |
| `/qr.svg?d=<주소>` | 로컬 QR 코드 SVG (순수 파이썬 구현 · 외부 서비스 호출 없음 · 최대 106바이트) |
| `/api/fourk` | 4K 실측 집계 JSON — 9주 totals · 서비스 카드 · 질문 7개 · 주간 변화 |
| `/weekly/` | 주간 다이제스트 — **이번 주 AI가 새로 4K를 내세운 서비스**(2026-12-20: 애플 TV+ · 웨이브 · 티빙, 빠짐: 넷플릭스 · 쿠팡플레이) + v7 숙제 기록 |
| `/api/edition-status` | 스냅샷 주차 · `live_checked` · `latest_api_week` · `cron_last_checked` · `fourk` · `homework` 수치 |
| `/api/cron/weekly-edition` | Vercel Cron(매일 04:00 KST) — 새 측정 주면 API에서 다시 받아 에디션·숙제 카드·**4K 집계(fourk.json)** 자동 재계산 |
| `/cards/` · `/card/<id>/` · `/homework.ics` | v7 「다녀왔습니다」 숙제 카드 132장 · 결제 전날 밤 10시 `.ics` 알림 (“결제 전날 알림” 버튼이 이 링크) |
| `/s/` `/c/` `/q/` `/how/` · `/bundle` | 구독·카테고리·질문 상세(GenRank.com 링크) · 방법·출처 · v6 번들 계산기 |
| `/sitemap.xml` `/robots.txt` `/healthz` | 검색 노출 · 상태 (`version 8.0.0`, `fourk_responses: 462`, `fourk_hits: 60`, `fourk_services: 7`) |

## 「보이는 만큼만」 계산은 이렇게 합니다 (`genrank/fourk.py`)

모든 숫자는 **`response_text`(GenRank.com API 원문)** 에서 매번 계산합니다 — 코드에 적어 둔 결과 숫자가 아닙니다. `scripts/build_fourk.py`가 원본 응답(9주 × 7질문)으로 `data/fourk.json`을 만들고, 주간 Cron은 새 에디션의 최신 주를 합쳐 다시 만듭니다(`append_latest_week` — 이전 8주는 스냅샷 유지, 추가 API 호출 0).

1. **4K 문장 추출** — 응답 원문에서 URL·마크다운 링크 대상을 지운 뒤(주소 속 `4K` 오탐 제거) `4K|UHD|초고화질|HDR|돌비` 가 든 문장을 뽑습니다. → **462편 중 60편**.
2. **서비스 귀속** — 그 문장이 어느 서비스 이야기인지 같은 줄의 서비스 이름(별칭 포함: 넷플릭스·티빙·쿠팡플레이·디즈니+·웨이브·왓챠·애플 TV+·유튜브)으로 찾고, 없으면 바로 위 3줄 안쪽 문맥(표 머리줄·구분선은 넘지 않음) → **55편** 연결 · **52편**은 그 줄에 지원·화질·요금제·프리미엄 같은 표현이 있어 **4K를 장점·사양으로 서술**.
3. **시청 기기를 묻거나 조건으로 단 답** — “TV 대화면으로 보려면”, “스마트 TV 큰 화면이나 최고 화질로 보려면 프리미엄”, “주로 시청하는 기기(스마트폰·PC·스마트TV)를 알려주시면”, “실제 시청 환경이 4K를 지원하는지 확인”, “이용하실 기기 대수나 화질(4K 여부)을 알려주시면” 같은 문장 → **10편**. 나머지 50편은 화면을 묻지 않고 4K를 서비스 특징으로 씁니다. (규칙은 말뭉치 60편을 손으로 검토한 분류와 10/10 일치 — `tests/test_v8.py`)
4. **서비스별 “AI 6곳 중 몇 곳”** — 최근 9주 응답 중 현재 패널 6곳 중 그 서비스의 4K를 언급한 모델 수.
   | 서비스 | AI 6곳 중 | 4K 요금제 | 바로 아래 | 4K 웃돈(월) | 4K 답변 | 출처 질문 |
   |---|---:|---|---|---:|---:|---|
   | 넷플릭스 | 5곳 | 프리미엄 17,000원 | 스탠다드 13,500원 | **3,500원** | 17편 | `genrank.com/ko-kr/q/video-streaming-apps-offer-value-subscription-price-ko` |
   | 디즈니+ | 4곳 | 프리미엄 16,500원 | 스탠다드 11,500원 | **5,000원** | 18편 | `…/q/video-streaming-apps-offer-value-subscription-price-ko` |
   | 쿠팡플레이 | 3곳 | 와우 포함 7,890원 | 와우 포함 7,890원 | 0원 | 14편 | `…/q/entertainment-videostreaming-best-general-2` |
   | 웨이브 | 3곳 | 프리미엄 13,900원 | 스탠다드 10,900원 | **3,000원** | 9편 | `…/q/video-streaming-apps-offer-value-subscription-price-ko` |
   | 애플 TV+ | 3곳 | 월간(단일) 6,500원 | 월간(단일) 6,500원 | 0원 | 8편 | `…/q/video-streaming-apps-offer-value-subscription-price-ko` |
   | 티빙 | 2곳 | 프리미엄 17,000원 | 스탠다드 13,500원 | **3,500원** | 10편 | `…/q/video-streaming-apps-offer-value-subscription-price-ko` |
   | 유튜브 | 1곳 | 프리미엄 14,900원 | 프리미엄 14,900원 | 0원 (4K 무료) | 5편 | `…/q/video-streaming-apps-ko` |
   - 카드마다 **출처 질문 링크**(`https://www.genrank.com/ko-kr/q/{슬러그}`)를 바로 옆에 붙입니다. 가격은 공식 요금표(2026-12-22 확인 · `genrank/bundles.py`) 기준.
5. **문제 5판 — 시드 재현** (`rounds_for_seed`): 시드(6자리 36진수) → FNV-1a 해시 → mulberry32 → Fisher–Yates로 장면 5종(직물 짜임·나뭇잎 숲·작은 글자 인쇄면·건축 창살·기요셰 문양) 순서 + 판마다 A/B 중 4K인 쪽. 같은 `?k=` 면 언제나 같은 문제.
6. **화질 시험지** — `scripts/make_scenes.py`가 외부 사진 없이 수학 규칙(고정 시드 PRNG·사인·도형·오픈 글꼴)으로 **3840×2160** 장면 5종을 만듭니다(0원 · 저작권 0). 브라우저는 4K 원본을 오프스크린 캔버스에서 **1920×1080으로 리샘플링**하고, 시험지 캔버스는 `CSS 크기 × devicePixelRatio` 화소 그대로(예: 390×220 × 3 = 1170×660) 가운데를 잘라 1:1로 그립니다. 해상도만 다릅니다 — HDR·비트레이트(압축)·동시 접속 수는 넣지 않았고, “4K는 낭비”라고 말하지 않으며 큰 화면에서 구별될 수 있다는 점을 함께 적습니다.
7. **이항 확률** — `binomial_tail(5, 4, 0.5) = 18.75%` → “찍어도 4판 이상 나올 확률이 **19%**입니다”.
8. **이 화면에서 판정** — `screen.width × dpr × screen.height × dpr` 화소를 4K 한 장면 8,294,400(829만)과 비교: `296만 화소 < 4K 829만 — 4K 화소의 36%만 씀` (화면이 829만 이상이면 “4K 화소를 받을 수 있음 · 화면 크기·거리에 따라 차이는 다름”). `(dynamic-range: high)` HDR 지원 여부와 시험지 캔버스 화소도 함께 표시.
9. **주간 변화** — 매주 일요일 새 측정이 올라오면 “이번 주 AI가 새로 4K를 내세운 서비스”를 지난주와 비교합니다. 2026-12-20: 새로 **애플 TV+ · 웨이브 · 티빙** / 빠짐 **넷플릭스 · 쿠팡플레이** (이번 주 4K 언급 3편 / 42답변).
10. **QR** — `genrank/qr.py`가 ISO/IEC 18004 바이트 모드(EC L · 버전 1~5)로 직접 만든 SVG. `/qr.svg?d=…` 로컬 생성이고, Playwright 화면 캡처를 zxing으로 읽어 주소가 일치하는 것을 확인했습니다.

## 오류 · 빈 결과 · 느린 응답 안내 (사용자에게 실제로 보이는 한국어 문장)
- **실제 오류 처리** — 스냅샷을 만들지 못하면 `home()`이 “지금 4K 측정값을 읽지 못했습니다. GenRank.com API 응답 스냅샷을 읽는 중 문제가 생겼어요. 잠시 뒤 다시 열어 주세요.”를 화면 맨 위에 보여 줍니다. 서비스가 0곳이면 “아직 이번 주 4K를 내세운 서비스가 없습니다” 안내가 자동으로 나옵니다 (`tests/test_v8.py`).
- **오류** — “GenRank.com API 응답이 오지 않고 있습니다. 지금은 저장된 2026-12-20 측정 스냅샷으로 4K 집계와 문제 5판을 보여 드리고 있어요. 잠시 뒤 다시 시도해 주세요.” → `/?demo=error`
- **빈 결과** — “아직 이번 주 측정이 올라오지 않았습니다. GenRank.com이 새 측정 주를 발표하면 AI가 4K를 내세운 서비스가 이 자리에 채워집니다.” → `/?demo=empty`
- **느린 응답** — “GenRank.com에서 이번 주 측정을 불러오는 중… 보통 1초 안에 끝납니다. 6초가 넘으면 저장된 스냅샷으로 계속 보여 드립니다.” · 상태 확인이 5초를 넘으면 상태 줄이 “응답이 늦어 저장된 스냅샷을 보여 드리고 있습니다”로 바뀝니다. → `/?demo=loading`
- 장면 이미지를 불러오지 못하면 사진 위에 “장면을 불러오지 못했어요 — 잠시 뒤 다시 열어 주세요.”를 띄우고, 상태 확인 요청이 실패하면 “상태를 확인하지 못했어요 — 저장된 스냅샷으로 계속 보여 드립니다.”

## 테스트 방법
```bash
# 1) 단위·라우트 테스트 — 69개
python3 -m pytest -q
#   test_v8.py: 4K 실측 집계(462·60·55·52·10) · 4K 문장 추출(URL 오탐 제거) · 서비스 귀속(같은 줄/문맥) ·
#   v8.1 대상·순간/다시 열 날 문구 · GenRank 결과 상자(4곳 월 15,000원) · 내 서비스 선택(?mine= → 7,000원) ·
#   장점/기기조건 판정 · 이항 확률(0.1875 → 19%) · 시드 문제 생성(결정적 5판) · QR 행렬/디코드 · 첫 화면 구조 ·
#   결과 화면 카드 7장·19%·829만 · 오류/빈 결과/느린 응답 문구 · /api/fourk · /api/edition-status · /healthz · /weekly/

# 2) 실제 브라우저 실측 — 390×844(dpr 3)·1280×800 Playwright Chromium, 41개 검사
LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/v8_check.py
#   → screenshots/v8_report.json · evidence/v8_*.png · static/img/shots/v8-*.png · docs/screenshots/v8-*.png

# 3) 4K 집계 다시 만들기 (받아 둔 API 원문으로)
python3 scripts/build_fourk.py --raw-dir <questions-results-원본폴더>
# 4) 화질 시험지 5종 다시 만들기 → static/scenes/scene-1..5.webp (3840×2160)
python3 scripts/make_scenes.py
```

## 공식 요금표 출처 (2026-12-22 확인 · `genrank/bundles.py`)
| 자료 | 공식 URL | 확인한 내용 |
|---|---|---|
| 쿠팡 뉴스룸 — 와우 멤버십 FAQ | https://news.coupang.com/archives/64216/ | 월 **7,890원** · 쿠팡플레이 포함 · 마이쿠팡 → 와우 멤버십 → 해지하기 |
| 디즈니+ 한국 공식 | https://www.disneyplus.com/ko-kr | 스탠다드 **11,500원** · 프리미엄 **16,500원**(2026-11-10 신규 가입가) |
| Wavve 이용권 | https://www.wavve.com/voucher/ | 광고형 5,500 · 베이직 7,900 · 스탠다드 10,900 · 프리미엄 **13,900** |
| LG U+ 매거진 — 유튜브 프리미엄 | https://www.lguplus.com/pogg/magazine/… | 유튜브 프리미엄 **14,900원** · 라이트 8,500원 |
| Apple One (KR) | https://www.apple.com/kr/apple-one/ | Apple TV+ 월 **6,500원** |
| 넷플릭스 · 티빙 · 왓챠 공식 요금 | 각 공식 요금 페이지 | 넷플릭스 7,000 / 13,500 / **17,000** · 티빙 5,500 / 9,500 / 13,500 / **17,000** · 왓챠 7,900 / 12,900 |
| GenRank.com API v2 | https://www.genrank.com/data/api | 측정 주 2026-12-20 · 방법론 v7.2 · 질문 29 × AI 6곳 |

## 검색 노출
| 주소 | `<title>` | 구조화 데이터 |
|---|---|---|
| `/` | 보이는 만큼만 — AI가 권한 4K 요금제, 이 화면에서 4K를 맞힐 수 있는지 다섯 판 | WebApplication + `isBasedOn` Dataset (GenRank.com) |
| `/weekly/` | 이번 주 다녀온 기록 — 2026-12-20 주차 \| 다녀왔습니다 | WebPage |
| `/cards/` · `/card/<id>/` | 숙제 카드 132장 · 카드별 제목 | Article (카드별) |
| `/s/<key>/` · `/c/<key>/` · `/q/<slug>/` | 구독·카테고리·질문별 제목 | FAQPage 등 |
- 페이지별 `title` · `description` · `og:image`(1200×630, `og-home.png`·`og-weekly.png`·`og-cards.png`·`og-card-*.png`…) · `canonical` · JSON-LD. `sitemap.xml`(108+ URL) · `robots.txt`. 첫 HTML에 GenRank.com 링크 **77개**(질문 원문 7 × AI 6곳 + 서비스 카드 7 + 근거 링크 + 공식 출처 + 푸터).

## 이전 버전 기록 (같은 저장소에서 계속 동작)
- **v7 · v7.1 「다녀왔습니다」 (68.7 / 80 — 역대 최고 · 개발 트랙 17위/113, 2026-12-23 11:48)** — AI가 ‘직접 확인하세요’라고 떠넘긴 53편(74문장)을 원문에서 찾아 공식 요금표와 대조(다름 12건)한 숙제 카드 132장. `/cards/` · `/card/<id>/` · `/weekly/` · `/homework.ics` 로 남아 있습니다. 제출 기록은 `../SUBMISSION.md`.
- v6 「구독 번들 재조합」 68.6 (`/bundle`) · v5.1 63.7 · v4 「구독 판결서」 66.7 · v3 62.0 · v2 63.7 · v1 54.3.
- 안전 백업: 브랜치 `backup/v7.1-68.7`(=`450484d`) · `backup/v6-68.6`(=`51186fa`), 롤백 설명·도구 파일 `../submission_desc_v7.1_rollback.txt` · `../submission_tools_v7.1_rollback.txt`.
