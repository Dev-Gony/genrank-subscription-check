# 구독 번들 재조합 — 결제 전날 밤, 내 구독 최저가 번들·해지 순서표

> **결제 전날 밤**, 쓰는 구독을 고르면 한국 **공식 번들 요금제 21종**(2026-12-22 공식 페이지 확인: 네이버 멤버십 + 넷플릭스 업그레이드 · LG U+ 유독 더블 스트리밍 · 티빙×웨이브 더블 · 디즈니+ 티빙 웨이브 · SKT T 우주패스 · 쿠팡 와우 · Apple One 등)과 **GenRank.com API v2**의 주간 측정값(**mention_rate · per_1000won · model_consensus · rank_delta**)을 **정확 조합 탐색(DP)의 목적함수에 직접 입력**해 최적 번들 조합을 계산합니다. 같은 화면에서 AI 1위 브랜드와의 차이 · 오늘 밤 해지·전환 순서(클릭 수 포함) · `.ics` 해지 D-day · 공유용 번들 영수증 SVG · **내 구독 저장하고 다음 결제 전날(12/24 밤 10시) 다시 열기**가 이어집니다. 모든 요금 값에 **공식 출처 URL·확인일**을 붙였습니다.
>
> **배포** https://nae-gudok-jeomgeom.vercel.app · **GitHub** https://github.com/Dev-Gony/genrank-subscription-check · **시연 영상** https://youtu.be/k7LPO8kJQEo · GenRank.com 공모전 2027 개발 트랙 **참가 번호 0252** · 측정 주 2026-12-20 (2026-52주) · 방법론 v7.2 · 빌드 **6.0.0**

![휴대전화 390px 첫 화면 — 구독 번들 재조합 (숨은 사실 · 구독 체크 · 저장 CTA)](docs/screenshots/mobile-home.png)

![데스크톱 1280px 첫 화면 — 구독 번들 재조합](docs/screenshots/desktop-home.png)

![휴대전화 390px 계산서 상단 — 내 구독 저장하고 다음 결제 전날 다시 열기 · .ics · 저장 상태 배지](docs/screenshots/mobile-result-resume.png)

![휴대전화 390px GenRank 목적함수 표 — 6열이 1열 블록으로 접힘](docs/screenshots/mobile-result-ai.png)

## v6 한눈에 — 모바일 완성도 실측 (Playwright Chromium · 2026-12-22 · `screenshots/v6_report.json`)

| 항목 | 휴대전화 **390×844** | 데스크톱 **1280×900** |
|---|---|---|
| 레이아웃 구조 | 한 열 · 바깥 여백 12px · 계산서 종이 폭 **366px**(안쪽 여백 **16px 14px 18px**) · 머리말 156px → 제목 31px 두 줄 → 숨은 사실 상자(358×418px) → 구독 체크 칩 20개 2열 → 옵션줄(높이 257px) → **저장 CTA 상자(334×346px)** → 원장 1열 → GenRank 목적함수 표(6열→**1열 블록**) → 해지 순서표 2열 | 본문 최대 폭 **1040px** 중앙 정렬 · 바깥 여백 20px · 계산서 종이 폭 **1000px**(안쪽 여백 **24px 28px 26px**) · 구독 체크 4열 · 원장 3열 · 목적함수 표 6열 · 저장 CTA 상자 폭 940px |
| **가로 넘침** | **0px** (scrollWidth 390 = innerWidth 390 · 14개 주소) | **0px** (scrollWidth 1280 = innerWidth 1280 · 14개 주소) |
| 타이포 위계 | 본문 **16.5px / 25.58px** · h1 **31px / 35.96px** · h2 21px · 칩 13px · 수식 11.5px | 본문 **17px / 26.35px** · h1 **54px / 62.64px** · h2 28px · 칩 13px · 수식 12.5px |
| 글꼴 | Noto Serif KR(제목·숫자, 자체 서브셋 woff2) · Pretendard Variable(본문, 자체 woff2 45–920) · 수식 SFMono/Consolas | 동일 |
| 색 · WCAG 명암비 | 종이 `#F3EEE4` / 먹 `#1A1714` **15.44:1** · 보조 먹 `#57504A` **6.85:1** · 흐린 먹 `#6A6258` **5.19:1** · 주홍 `#BD3418` **4.95:1** · 유지 `#1D5A43` **7.00:1** · 주홍 위 흰 글자 **5.72:1** — 모두 WCAG AA(4.5:1) 이상 | 동일 |
| 터치 타깃 | 구독 칩 최소 높이 **44px** · `.btn` **46px** · 저장 CTA(`.btn-lg`) **50px** · 모드 링크 32px · 셀렉트 36px · 체크박스 20px | 칩 44px · `.btn` 46px · 저장 CTA 50px |
| 콘솔 오류 | **0** (14개 주소 × 2 뷰포트) | **0** |
| GenRank 목적함수 표 | 6열 → **1열 블록**(라벨 data-label) · 가로 스크롤 0 · 모드 3행 비교표 | 6열 표 · 모드 5열 표 |
| 저장 CTA · 배지 | ‘내 구독 저장하고 12월 24일 (목) 밤 10시 다시 열기’(50px) · ‘.ics 알림 받기’(46px) · 저장 후 배지 ‘이 브라우저에 저장됨 · 시각’ | 같은 CTA 한 줄 · 계산서 최상단 |
| 흔한 AI 디자인 금지 6종 | 보라/파랑 그라데이션 0 · 이모지 아이콘 0 · 한쪽 색 띠 카드 0 · 비슷한 카드·숫자 상자 격자 0 · 빛나는 유리 상자 0 · 빈말 문구 0 — 괘선(1~3px)과 활자만 | 동일 |

> **v6 (2026-12-22)** — v5.1(63.7/80)의 감점 3곳을 직격했습니다. ① **핵심 결과의 출처**: `genrank/bundles.py` DP 최적화 solver의 목적함수에 GenRank.com API v2 주간 응답의 **mention_rate · per_1000won · model_consensus · rank_delta**를 직접 넣었습니다(`최소화 Σ_o [ price(o) × (1 − w × fit(o)) ]`). 슬라이더 **절약 우선(w=0%) ↔ AI 추천 균형(w=50%) ↔ AI 신뢰 우선(w=100%)**를 움직이면 GenRank 수치가 실제로 최적 조합을 바꿉니다 — 예시 구독표: w=0% **LG U+ 유독 더블 스트리밍 연간권(24,400원·경로 언급 0답변)** 67,980원 → w=50% **네이버 멤버십 + 넷플릭스 스탠다드 업그레이드(11,400원·‘네이버 플러스’ 5답변) + 유튜브 프리미엄(14,900원·4답변)** 69,880원(+1,900원/월, 가중 목적값 54,219원). 수식·상품별 API 입력값·세 모드 비교표를 계산서 안에 그대로 표시합니다. ② **다시 찾아올 이유**: 계산서 최상단에 「**내 구독 저장하고 12월 24일 (목) 밤 10시 다시 열기**」 1차 CTA + `.ics` 알림 + **이 브라우저 저장 상태 배지**(localStorage `gudok-bundle-v6`, 다음 방문 시 자동 복원, 슬라이더 가중치까지 저장). ③ **디자인·모바일 완성도**: 위 실측표를 README 맨 위·첫 HTML 08표·제출 설명란에 그대로 기재, 390px GenRank 표를 1열 블록으로 접어 가로 넘침 0px, 최신 390/1280 캡처 갱신. 첫 HTML GenRank.com 링크 **229개**, pytest **42개 통과**, 빌드 6.0.0.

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

| 사용한 GenRank.com API v2 경로 (전부 `GET` · `Authorization: Bearer $GENRANK_API_KEY` · `language=ko`) | 응답 | 화면에서 쓰는 곳 |
|---|---|---|
| `/models` · `/runs` | AI 6곳 패널 · 최신 완료 주 | AI 이름·순서, `last_checked` 실시간 확인, 주간 자동 갱신 |
| `/categories/{key}/rankings` · `/matrix` · `/questions` · `/citations` | 카테고리 5곳 순위 · AI 6곳×최근 4주 셀 · 질문 · 출처 | **AI 1위 브랜드 비교**(같은 카테고리 1위 브랜드·언급률), 부록 A·B·C, 카테고리 페이지 |
| `/entities/{slug}/overview` | 구독 16종 + ChatGPT·Claude 본체 2종 | 구독 상세(순위 추이·대안·질문·인용 출처), 브랜드 링크 |
| `/questions/{slug}/results` | 질문 29개 × AI 6곳 답변 원문·엔티티 순위 | **교차표 04**: 답변별 엔티티에서 ‘AI가 부른 번들·통신사’를 세어 공식 요금표와 대조 |

## v5 — 외부 공식 요금표 × GenRank.com 교차 (v4 66.7 → v5 목표 75+)

v4(66.7 / 80)의 감점은 **독창성 3.9**(“AI 언급률·순위·호명 리포트 위에 도장을 얹은 형태”)와 **데이터의 새 쓰임 6.7**(“이 서비스가 아니면 알 수 없던 사실 1.7/5”)이었습니다. v5는 화면의 주인공을 “판결서+도장”에서 **번들 재조합 계산기 + 해지 순서표**로 바꾸고, **GenRank.com이 아닌 외부 데이터(한국 공식 번들 요금제 21종 + 해지 마찰 26종)**를 교차해 숫자를 만듭니다.

- **첫 화면 숨은 사실**: 넷플릭스 스탠다드 13,500 + 유튜브 프리미엄 14,900 = **28,400원** → LG U+ 유독 더블 스트리밍 연간권(넷플릭스 스탠다드) **24,400원**, **월 4,000원 · 연 48,000원**. 광고형 허용 시 21,900 → 18,900원.
  같은 주 GenRank.com 응답 **질문 29개 × AI 6곳 = 174답변**의 엔티티 **296종**에 **‘유독’ 0회 · ‘우주패스’ 0회**. 가성비 질문 12답변 중 11답변(92%)이 번들·통신사 상품을 불렀지만, 이 최저가 경로를 부른 AI는 없었습니다.
- **정확 조합 탐색(Exact set-cover, 메모이제이션 DP + 배타 그룹)**: 고른 구독을 모두 덮는 단품·번들 조합을 빠짐없이 탐색해 월 최저가를 찾습니다. 예시 5개 구독(넷플릭스·유튜브 프리미엄·멜론·쿠팡 와우·ChatGPT Plus): 단품 71,980 → 번들 **67,980원**(월 4,000 · 연 48,000). 광고형 허용 시 유독Pick 13,900 + 네이버 멤버십 4,900 = 18,800원(유독 더블 광고형 18,900원보다 100원 싸다 — 자동으로 찾아냄). 디즈니+·티빙·웨이브 → 3 PACK **21,500원**(따로 35,900). 티빙·웨이브 → 더블 스탠다드 **15,000원**(따로 24,400). Apple One 개인 **14,900원**(따로 23,000).
- **GenRank.com 1위 브랜드 비교**: 같은 카테고리를 GenRank.com 주간 1위 브랜드로 채우면(영상 넷플릭스 78.0% · 음악 YouTube Music 85.4% · 멤버십 쿠팡 와우 25.0% · AI ChatGPT) 단품 합계와 번들 최저가를 나란히 계산. 모든 순위·언급률은 API 스냅샷에서 나옵니다.
- **AI가 부른 번들 교차표**: ‘티빙과 웨이브 더블 이용권’, ‘디즈니+와 티빙 스탠다드 번들’, ‘네이버 플러스’ 등 답변 엔티티를 공식 요금표와 대조하고, **한 번도 불리지 않은 공식 최저가 경로 5종**(유독 더블 스트리밍·유독Pick·네이버+넷플릭스 업그레이드·T우주패스 TVING&Wavve 광고형·Apple One)을 표시.
- **해지 마찰 지표 26종 + 해지 순서표**: 채널(앱/웹 전용/유독 앱 전용), 클릭 수, 함정. 예: 스포티파이는 웹 전용 · 유튜브 프리미엄은 6클릭(youtube.com/paid_memberships) · 유독 더블 스트리밍은 유튜브 직접 결제 중이면 즉시 가입 불가 → **유튜브 프리미엄 먼저 해지(1번) → 유독 더블 가입·계정 연결(2번) → 넷플릭스 해지(3번)** 순서를 자동으로 만듭니다.
- **.ics 해지 D-day**(`/bundle.ics`) · **번들 영수증 SVG**(`/bundle.svg`, 600×860) · 결과 링크 복사 · 체크를 바꾸면 폼 자동 제출로 서버가 즉시 다시 계산.
- **안정성**: `?demo=error` / `?demo=empty` / `?demo=loading` 링크를 **첫 화면 하단에 명시적으로 노출**, `/api/edition-status`가 `last_checked`(실시간 확인 시각) · `cron_last_checked`(Cron 마지막 확인)를 반환하고 화면에 그대로 표시.
- (v5 당시) 첫 HTML(`/`)의 GenRank.com 링크 222개, 테스트 37개 통과, 빌드 5.0.0, 390/1280 가로 넘침 0px · 콘솔 오류 0.

## 공식 요금표 출처 (2026-12-22 확인 · 화면 「03 공식 번들 요금표」에 그대로 표시)
| 자료 | 공식 URL | 확인한 내용 |
|---|---|---|
| LG U+ 유독 — 더블 스트리밍 연간권 | https://www.lguplus.com/pogg/product/double-streaming-3rd | 18,900원(넷플릭스 광고형) / 스탠다드 24,400원 / 프리미엄 26,900원 · 12개월 약정 · 중도 해지 할인반환금 3,000원×경과 개월 · 유독에서만 해지 · 기존 유튜브 직접 결제자는 즉시 가입 불가 |
| LG U+ 매거진 — 유튜브 프리미엄 할인 3가지 (2026-10-22 기준) | https://www.lguplus.com/pogg/magazine/%EC%9C%A0%ED%8A%9C%EB%B8%8C-%ED%94%84%EB%A6%AC%EB%AF%B8%EC%97%84-%EA%B0%80%EA%B2%A9-%ED%95%A0%EC%9D%B8-%EB%B0%9B%EB%8A%94-%EB%B2%95-3%EA%B0%80%EC%A7%80 | 유독Pick 유튜브 프리미엄 + 추가혜택 13,900원(정가 14,900) · U+ VIP/VVIP 9,900원 · 유튜브 정가 14,900원(iOS 19,500원) |
| 네이버 멤버십 × 넷플릭스 | https://mkt.naver.com/netflix | 월 4,900원 멤버십에 넷플릭스 광고형 스탠다드(단독 7,000원) 포함 · 디지털 콘텐츠 4개 중 1개 선택 · 통신사·타 플랫폼 구독자는 전환 불가 |
| 네이버 멤버십 고객센터 — 넷플릭스 업그레이드 가격 인하 | https://help.naver.com/service/23168/contents/25323?osType=COMMONOS | 2026-07-01부터 스탠다드 +6,500원(→ 11,400원), 프리미엄 +10,000원(→ 14,900원) |
| SKT T 우주 — 우주패스 with YouTube Premium | https://m.sktuniverse.co.kr/product/detail?prdId=PR00000714 | 월 14,900원 = 유튜브 프리미엄 + 추가 혜택 1개 |
| SKT T 우주 — 우주패스 TVING & Wavve 광고형 | https://m.sktuniverse.co.kr/product/detail?prdId=PR00000726 | 월 6,500원(정상 7,000원) = 티빙 광고형 스탠다드 + 웨이브 광고형 스탠다드 |
| Wavve 이용권 — 티빙×웨이브 더블 이용권 | https://www.wavve.com/voucher/ | 광고형 7,000 · 슬림 9,500 · 베이직 13,500 · 스탠다드 15,000 · 프리미엄 19,500원 |
| 티빙X웨이브 더블 이용권 출시 안내 | https://mkt.tving.com/2025twdouble/index.html | 2025-06-16 출시 · 계정 연결 필요 · 변경·해지·환불은 산 곳에서만 |
| 디즈니+ 한국 공식 — 멤버십·번들 | https://www.disneyplus.com/ko-kr | 디즈니+ 스탠다드 11,500원(2026-11-10 신규가) · 티빙 번들 18,000원 · 티빙 웨이브 번들 21,500원 |
| Apple One — Apple (KR) | https://www.apple.com/kr/apple-one/ | 개인 14,900원(따로 23,000원 → 8,100원 절약) · 가족 20,900원(따로 30,900원) · 약정 없음 |
| 쿠팡 뉴스룸 — 자주 묻는 질문: 와우 멤버십 | https://news.coupang.com/archives/64216/ | 월 7,890원 · 쿠팡플레이 포함 · 마이쿠팡 → 와우 멤버십 → 해지하기 · 당월 혜택 사용 시 환불 없음 |
| YouTube 고객센터 — Premium 취소 | https://support.google.com/youtube/answer/6308278?hl=KO | youtube.com/paid_memberships → 멤버십 관리 → 비활성화 → 계속 → 사유 → 예, 취소합니다(6클릭) · iOS는 Apple 설정 |
| Spotify 고객센터 — Premium 해지 | https://support.spotify.com/kr-ko/article/cancel-premium/ | 계정 페이지 → 요금제 관리하기 → 요금제 변경 → Premium 해지(앱 내 해지 없음) |

## GenRank.com 페이지 링크 (2026-12-22 Chrome 실브라우저 확인)
- **카테고리** `https://www.genrank.com/ko-kr/c/software-entertainment-videostreaming` → 열림, 제목 “영상 스트리밍 앱 GenRank.com 순위” (측정 2026-12-20, 1위 넷플릭스 437.0)
- **브랜드** `https://www.genrank.com/ko-kr/e/%EB%84%B7%ED%94%8C%EB%A6%AD%EC%8A%A4` (넷플릭스) → 열림, 제목 “넷플릭스: GenRank.com 순위”
- **질문** `https://www.genrank.com/ko-kr/q/video-streaming-apps-ko` → 열림, 제목 “가장 좋은 영상 스트리밍 앱은? | GenRank.com”
- 첫 HTML(`/`)의 GenRank.com 링크 **229개** = 카테고리 5 + 브랜드 26 + 질문 29 + 교차표·AI 1위 비교·**GenRank 목적함수 표**(구독별 언급률·순위 링크) + 홈·API·방법론. 링크 규칙(`/ko-kr/c/{key}` · `/ko-kr/e/{slug}` · `/ko-kr/q/{slug}`)은 API 응답의 `key`/`slug`에서 생성.
- 참고: curl·헤드리스 자동 요청은 GenRank.com 앞단의 Vercel Security Checkpoint에 막혀 403/429가 납니다. 링크 검증은 실제 브라우저(Chrome)로 열어 확인했습니다.

## 디자인 · 모바일 실측 증거 (Playwright Chromium, 2026-12-22 이 배포본 측정 · `screenshots/v6_report.json`)
| 항목 | 휴대전화 **390×844** | 데스크톱 **1280×900** |
|---|---|---|
| 레이아웃 | 한 열 · 바깥 여백 12px · 계산서 종이 폭 366px(안쪽 여백 16px 14px 18px) · 구독 체크 칩 20개 2열(최소 44px) · 해지 순서표 번호+본문 2열 | 최대 폭 1040px 중앙 정렬 · 바깥 여백 20px · 계산서 종이 폭 1000px(안쪽 여백 24px 28px 26px) · 구독 체크 4열 · 원장 3열 |
| **가로 넘침** | **0px** (scrollWidth 390 = innerWidth 390 · 14개 주소) | **0px** (scrollWidth 1280 = innerWidth 1280 · 14개 주소) |
| 타이포 위계 | 본문 16.5px / 25.58px · h1 31px / 35.96px · h2 21px · 칩 13px · 수치 19~30px · 수식 11.5px | 본문 17px / 26.35px · h1 54px / 62.64px · h2 28px · 칩 13px · 수치 19~40px · 수식 12.5px |
| 글꼴 | Noto Serif KR(제목·숫자, 자체 서브셋 woff2) · Pretendard Variable(본문, 자체 woff2 45–920) | 동일 |
| 색 · WCAG 명암비 | 종이 `#F3EEE4` / 먹 `#1A1714` **15.44:1** · 보조 먹 `#57504A` **6.85:1** · 흐린 먹 `#6A6258` **5.19:1** · 주홍 포인트 `#BD3418` **4.95:1** · 유지 `#1D5A43` **7.00:1** · 주홍 위 흰 글자 **5.72:1** — 모두 WCAG AA(4.5:1) 이상 | 동일 |
| 터치 타깃 | 구독 체크 칩 최소 높이 **44px** · `.btn` **46px** · 저장 CTA(`.btn-lg`) **50px** · 모드 링크 32px · 셀렉트 36px · 체크박스 20px | 칩 44px · `.btn` 46px · 저장 CTA 50px |
| 흔한 AI 디자인 금지 6종 | 보라/파랑 그라데이션 **0** · 이모지 아이콘 **0** · 한쪽 색 띠 카드 **0** · 비슷한 카드·숫자 상자 격자 **0** · 빛나는 유리 상자 **0** · 빈말 문구 **0** — 구분은 괘선(1~3px)과 활자 크기·굵기로만 | 동일 |
| 콘솔 오류 | **0** (14개 주소 × 2 뷰포트) | **0** |
| GenRank 목적함수 표 | 6열 → **1열 블록**(라벨 data-label) · 가로 스크롤 0 · 모드 3행 비교표 | 6열 표 · 모드 5열 표 |
| 저장 CTA · 배지 | ‘내 구독 저장하고 12월 24일 (목) 밤 10시 다시 열기’(50px) · ‘.ics 알림 받기’(46px) · 저장 후 배지 ‘이 브라우저에 저장됨 · 시각’ | 같은 CTA 한 줄 · 계산서 최상단 |

- 스크린샷: `docs/screenshots/mobile-home.png` · `desktop-home.png` · `mobile-result-resume.png` · `mobile-result-ai.png` · `desktop-result-resume.png` · `desktop-result-ai.png` · `mobile-sub.png` · `desktop-cat.png` · `mobile-q.png` · `desktop-how.png` · `mobile-demo-{error,empty,loading}.png`. 첫 HTML 미리보기: `/static/img/shots/home-mobile-top.png` · `home-desktop-top.png` · `home-mobile-ai50.png` · `result-resume.png` · `result-ai.png`.
- 재현: `LD_LIBRARY_PATH=… python3 scripts/v6_check.py` → `screenshots/v6_report.json`(실측값 + 상호작용: 저장 CTA → 배지 ‘이 브라우저에 저장됨’ · 슬라이더 w=50% → 67,980→**69,880원**(유독 더블 스트리밍 → 네이버 멤버십+넷플릭스 스탠다드 업그레이드 + 유튜브 프리미엄) · 광고형 체크 → 63,380원 · 모드 링크 w=0% → 67,980원 · 멜론 해제 → 59,290원 · tving+wavve+disney w=0→21,500원, w=100→35,900원 · 저장 후 주소 없이 ‘/’ → 저장 선택(ai=50 포함) 자동 복원 · SVG 내려받기).
- CSS는 첫 HTML의 `<style id="app-css">`에 그대로 인라인되어, HTML만 받아도 디자인 토큰(색·글꼴·여백·미디어쿼리)이 보입니다.

## 검색 노출 실측 (페이지마다 고유 title · description · og:image · canonical · JSON-LD)
| 주소 | `<title>` | `og:image` | 구조화 데이터 |
|---|---|---|---|
| `/` | 구독 번들 재조합 — 결제 전날 밤, 내 구독 최저가 번들·해지 순서표 | `og-home.png` | WebApplication |
| `/s/netflix/` | 넷플릭스 구독 판결 — 영상 스트리밍 앱 1위 · AI 6곳 중 6곳 언급 \| 구독 번들 재조합 | `og-sub-netflix.png` | FAQPage |
| `/c/software-entertainment-videostreaming/` | 영상 스트리밍 앱 AI 추천 순위 — 2026-12-20 주차 \| 구독 번들 재조합 | `og-cat-software-entertainment-videostreaming.png` | — |
| `/q/video-streaming-apps-ko/` | “가장 좋은 영상 스트리밍 앱은?” — AI 6곳의 답변 \| 구독 번들 재조합 | `og-q-video-streaming-apps-ko.png` | — |
| `/how/` | 방법·출처·API — 구독 번들 재조합 | `og-how.png` | — |
| `/s/` · `/c/` | 구독 서비스 16종 … · 구독 카테고리 5곳 … | `og-subs-index.png` · `og-cats-index.png` | — |

- 실측: 고유 `<title>`·`description`·`canonical`·`og:image`(1200×630 PNG **54장**)가 **54개 주소 전부**에 따로 있고, `sitemap.xml` **54 URL**, `noindex`·robots 차단 없음, 모든 페이지 본문·CSS가 첫 HTML에 SSR. 테스트 `test_meta_title_differs_per_page` · `test_per_page_meta_og_image` · `test_sitemap_and_robots`가 페이지별 고유값을 검증합니다.

## 1. 누가, 언제, 왜 여나
- **누가:** 월급 200만 원대·1인가구 30대 직장인(만든 사람 김권이 본인).
- **언제:** 매달 카드 결제일 **전날 밤 10시**. “내일 이거 빠져나가는데 이번 달은 진짜 볼까?” 싶은 순간.
- **지금까지는:** 카드 명세서를 훑고, 해지할 서비스 이름을 하나씩 검색해 각자 해지 페이지를 찾아 들어갔습니다. 번들 할인이 있는지는 각 통신사·플랫폼 페이지를 하나하나 열어 봐야 했고, AI에게 물어봐도 “브랜드 추천”만 돌아왔습니다.
- **이 도구로는 (10분):**
  1. **01 내가 쓰는 구독** — 20개 구독(영상 6·음악 5·생활 5·책 1·AI 2 + 번들 전용)을 체크하고 [번들 재조합 계산]. 체크를 바꾸면 폼이 자동 제출돼 서버가 즉시 다시 계산합니다.
  2. **02 번들 재조합 계산서** — 단품 합계 vs 번들 최저가 vs 아끼는 돈(월·연), 이 상품들로 덮습니다(공식 출처·조건·함정), 고른 구독→덮는 상품 표, GenRank.com 1위 브랜드 비교, **오늘 밤 해지·전환 순서표(클릭 수·마찰·함정)**, `.ics`, 영수증 SVG.
  3. **03 공식 번들 요금표 21종** — 구성·월 요금·따로 낼 때·차이·조건·공식 출처 URL.
  4. **04 GenRank.com 교차표** — 가성비 질문 12답변에서 AI가 부른 번들 엔티티 vs 공식 요금, AI가 한 번도 부르지 않은 공식 최저가 경로 5종.
  5. **05 해지 마찰 지표 26종** — 채널·경로·클릭 수·마찰·함정.
  6. **06 GenRank.com 페이지 모음** — 카테고리 5 · 브랜드 16 · 질문 29개.
  7. **07 부록** — Exhibit A 질문 반전 7/29 · B 1,000원당 호명 193배 · C AI 격차 0%↔79% · D 숨은 중복 연 238,560원.
  8. **08 실제 화면과 디자인 실측** — 390/1280 스크린샷과 실측표.

## 2. 계산은 이렇게 합니다
- **요금 데이터(외부):** 한국 공식 번들 요금제 **21종** + 단품 요금. 2026-12-22 공식 페이지 확인값이며 모든 행에 출처 URL·확인일을 붙임. 등급(광고형·베이직·스탠다드·프리미엄)을 수치화해 “요구 등급 이상을 덮는지”로 판정.
- **정확 조합 탐색(`genrank/bundles.py: solve`):** 고른 구독(need)마다 요구 등급을 정하고(광고형 허용이면 최저 등급, 아니면 기본=스탠다드), 그 구독을 덮는 옵션만 고른 뒤 메모이제이션 DP로 가장 싼 조합을 찾음. **배타 그룹**으로 네이버 멤버십 디지털 콘텐츠(월 1개 선택)는 동시에 두 개를 고를 수 없게 함. 약정 제외(`nocon`)·VIP(`vip`) 필터 적용. 20개 구독 전부 고른 최악의 경우도 수 밀리초.
- **GenRank.com API → 목적함수 (v6):** `genrank_signals(edition)`이 API v2 주간 응답에서 구독별로 ① `mention_rate`(`matrix.rate`) ② `per_1000won`(언급률×100×1,000÷월 요금 ÷ 최댓값 8.52로 정규화) ③ `model_consensus`(`mentioned_by ÷ of_models`) ④ `rank_delta`(`primary.delta` → `momentum = clamp(0.5 − rank_delta×0.1, 0, 1)`)를 꺼내 `g(k) = 0.40×mention_rate + 0.30×per_1000won(정규화) + 0.20×model_consensus + 0.10×momentum`을 만들고, 옵션이 가리키는 경로가 GenRank.com 174답변 엔티티에 나온 답변 수로 `m(o) = min(1, 답변 수 ÷ 5)`를 매김. `fit(o) = 0.6 × 평균 g(k) + 0.4 × m(o)`(k는 내가 고른 구독 중 o가 덮는 것). `solve(..., genrank=signals, ai_weight=w)`의 DP는 **`최소화 Σ_o [ price(o) × (1 − w × fit(o)) ]`**를 찾음 — w=0이면 순수 최저가, w>0이면 GenRank.com 수치가 최적 조합을 바꿈. `compare_modes`가 w=0/50/100% 세 최적해를 나란히 계산.
- **단품 합계:** 같은 요구 등급의 가장 싼 단품 가격 합(유튜브 프리미엄·쿠팡 와우처럼 여러 서비스를 포함한 단품도 인정).
- **GenRank.com 1위 브랜드 비교(`ai_first`):** 내가 고른 구독의 카테고리마다 GenRank.com 주간 랭킹 1위를 매핑(영상→넷플릭스 · 음악→YouTube Music · 멤버십→쿠팡 와우 · 책→밀리의 서재 · AI→ChatGPT Plus)하고 순위·언급률은 API 스냅샷에서 읽음. 같은 브랜드 집합을 번들로 재조합한 최저가도 함께 계산.
- **교차표(`cross_findings`):** GenRank.com `questions.responses[].entities`를 모두 읽어(174답변·엔티티 296종) 번들·통신사 패턴 엔티티를 세고, 공식 요금표와 이름을 맞춤. ‘유독’·‘우주패스’는 0회.
- **해지 순서표(`cancel_plan`):** ① 새 번들이 요구하는 선행 해지(유독 더블 스트리밍은 유튜브 직접 결제 중이면 즉시 가입 불가, 네이버 멤버십은 타 플랫폼 넷플릭스 구독 전환 불가) → ② 새 번들 가입·계정 연결 → ③ 나머지 단품 해지·유지. 각 행에 채널·경로·클릭 수·마찰·함정.
- **사건번호** `YYYY-MMDD-XXXX` — 오늘 날짜와 고른 구독을 FNV-1a 32비트 해시.
- **.ics(`/bundle.ics`)** — 결제일 기준으로 새 번들 가입은 2일 전 밤 10시, 해지 실행은 결제 전날 밤 10시 알람(Asia/Seoul, 15분 전 알림). **영수증 SVG(`/bundle.svg`)** — 600×860, 첫 HTML에 서버가 그린 SVG가 그대로 들어 있음.

## 3. GenRank.com 교차 증거 (첫 HTML에 SSR, 실제 API 응답 계산)
1. **Exhibit A · 질문 반전 — `7 / 29`**: 5개 카테고리 29개 질문 중 카테고리 종합 1위가 AI 6곳의 1순위인 질문은 7개(24%)뿐. 영상 종합 1위 넷플릭스(78.0% · 131/168)는 7개 중 2개에서만 1순위.
2. **Exhibit B · 1,000원당 AI 호명 — `193배`**: 쿠팡플레이 7,890원·67.3% → 8.52%p, ChatGPT Plus 27,000원·1.2% → 0.04%p. 구독료×언급률 16점 SVG 지도.
3. **Exhibit C · AI 격차 — `0% ↔ 79%`**: 지니뮤직 Claude 19/24 vs ChatGPT 0/24 등.
4. **Exhibit D · 숨은 중복 — `연 238,560원`**: 유튜브 프리미엄+YouTube Music, 쿠팡 와우+쿠팡플레이.
5. **교차표 04**: 가성비 질문 2개(영상·음악) 12답변 중 11답변(92%)이 번들·통신사 엔티티를 언급 — 네이버 플러스 5답변, 유튜브 프리미엄 4, 와우 멤버십 3, SK텔레콤 3, T우주 2, KT 2, LG유플러스 2, 티빙과 웨이브 더블 이용권 2, 디즈니+와 티빙 스탠다드 번들 1, 디즈니+·티빙·웨이브 스탠다드 번들 1 … 반면 유독·더블 스트리밍·우주패스는 **0회**.

> GenRank.com 지수는 AI 답변 언급 기준이며 제품 품질·판매 순위가 아닙니다. 공식 요금·약정·해지 규칙은 바뀔 수 있으니 결제 전 각 공식 페이지를 한 번 더 확인하세요.

## 4. 상태 화면 — 오류·빈 결과·불러오는 중 (첫 화면 하단에 링크 명시)
| 데모 주소 | 화면에 보이는 것 | 실제 코드 경로 |
|---|---|---|
| `/?demo=error` | “GenRank.com API 응답이 오지 않고 있습니다 — 저장된 스냅샷과 공식 요금표로 계속 계산합니다” (`role="alert"`) | `/api/edition-status` 실패·`live_error` → 상태 줄 |
| `/?demo=empty` | “아직 이번 주 측정이 올라오지 않았습니다” — AI 1위 비교·교차표 빈 상태 | edition 데이터가 비었을 때 문구 |
| `/?demo=loading` | “GenRank.com에서 이번 주 측정을 불러오는 중…” → 1.4초 뒤 “불러왔습니다” | 6초 타임아웃 `AbortController` + 로딩 배너 |
| 없는 주소 / 서버 오류 | 404 · 500 안내 | `app.errorhandler(404/500)` |

`/api/edition-status`는 `last_checked`(실시간 확인 시각) · `last_checked_week` · `cron_last_checked` · `snapshot_generated_at`을 반환하고, 화면 상단 상태 줄과 바닥말이 그 값을 그대로 표시합니다. Vercel Cron(`/api/cron/weekly-edition`, 매일 04:00 KST)은 호출 때마다 캐시 폴더의 `cron_status.json`에 마지막 확인 시각을 기록합니다.

## 5. 실행·갱신
```bash
pip install -r requirements.txt
python3 app.py                       # http://127.0.0.1:5000 (키 없이 스냅샷 동작)
python3 -m pytest -q tests/          # 42 passed
LD_LIBRARY_PATH=… python3 scripts/v6_check.py   # 390/1280 스크린샷 + 넘침·터치타깃·상호작용 실측 → screenshots/v6_report.json
python3 scripts/fetch_edition.py     # (선택) GENRANK_API_KEY로 새 측정 주 스냅샷 받기
```
- 배포: Vercel(무료 Hobby). `api/index.py`(Flask WSGI 진입점) + `vercel.json` rewrite `/(.*) → /api/index?__p=/$1`, cron `0 19 * * *`.
- 주간 자동 갱신: `GET /api/cron/weekly-edition` → `GET /runs`로 최신 완료 주 확인 → 새 주면 8개 API 경로로 재빌드해 캐시 `edition.json`에 저장 → 그 요청부터 새 주 서빙. `CRON_SECRET` 검사.
- `scripts/deploy_vercel.py`(Vercel REST API)로 배포.

## 6. 검색 노출·주소 구조
- SSR: 모든 화면 내용·CSS가 첫 HTML에 있음. 페이지마다 고유 title·description·canonical·OG(1200×630 PNG)·Twitter 카드·JSON-LD(`WebApplication`·`FAQPage`).
- 주소: `/` · `/s/` · `/s/<key>/` 16 · `/c/` · `/c/<key>/` 5 · `/q/<slug>/` 29 · `/how/` · `/bundle.ics` · `/bundle.svg` · `/api/edition-status` · `/api/cron/weekly-edition` · `/healthz` · `robots.txt` · `sitemap.xml`(54 URL).
- `sitemap.xml` · `robots.txt` 전체 허용, `noindex` 없음. 로그인·쿠키 없음.

## 7. 안정성
- API 키는 서버 환경변수에서만 읽음. `tests/test_app.py::test_api_key_never_leaks_into_pages`가 모든 주요 페이지 HTML에 `grk_`가 없는지 검사.
- GenRank.com이 느리거나 실패해도 저장 스냅샷 + 공식 요금표로 계산 계속, 상태 줄에 이유 표시.
- 고른 구독 0개(빈 결과)·잘못된 쿼리·없는 주소(404)·서버 오류(500) 처리. 쿼리의 알 수 없는 값은 무시(테스트 `test_xss_name_is_escaped`).
- `tests/`: **42개 통과** — 스냅샷·인사이트 계산, 정확 조합 탐색(예시 조합 67,980 / 광고형 62,380 / 3 PACK 21,500 / Apple One 14,900 / 배타 그룹 / 약정 제외 / VIP), 공식 요금표 21종 출처, 교차표(174답변·296엔티티·유독 0회·11/12), AI 1위 비교, 해지 순서(유튜브 프리미엄 선행 해지), `.ics`·SVG·영수증, 데모 3종, `last_checked`, 링크 190+, 메타·OG, 키 비노출, 디자인 실측표 텍스트 + **v6: genrank_signals(언급률 78%·per_1000won 5.78·model_consensus 1.0·rank_delta -3→momentum 0.8·경로 언급 5답변/0답변), 목적함수로 최적 조합 변화(67,980→69,880·광고형 62,380→63,380), 세 모드 비교, 슬라이더·모드 링크·저장 CTA·배지·ai 파라미터 처리, Vercel __p 래퍼의 반복 쿼리(need=…) 보존**.

## 8. 개인정보
- 로그인·회원가입 없음. 이름·전화번호·이메일·카드 정보를 받지 않음.
- 고른 구독·조건은 주소의 쿼리(`?go=1&need=…`)에만 있고 서버에 저장하지 않음. 주소를 남에게 보내면 선택 내용도 보임(북마크·기기 이동용).
- 구독 상세(/s/)의 기존 「내 구독표」 기능은 브라우저 localStorage·주소 `?p=`에만 저장.

## 9. 쓴 AI 도구와 남의 자료
- **AI 도구:** 구현·문서·시연 영상 제작에 AI 비서 Pickle(Claude 기반)과 함께했습니다. 시연 영상 내레이션은 AI TTS(영상 설명란 표시).
- **글꼴:** Pretendard(SIL OFL 1.1), Noto Serif KR(SIL OFL 1.1) — 자체 호스팅. OG 이미지·글꼴 서브셋은 Pillow·fontTools로 생성.
- **데이터:** GenRank.com API v2 응답(측정 주 2026-12-20, 방법론 v7.2) + 공식 요금·해지 안내(위 출처 표). 데이터 라이선스에 따라 출처를 표시하고 지수를 전체 재배포·재판매하지 않습니다. 공식 요금표는 2026-12-22 확인값이며 변동될 수 있습니다.
- **코드:** Flask·requests·Jinja·Pillow(OG 생성용) 외 외부 프레임워크 없이 작성. 런타임 의존성은 Flask·requests뿐.

## 10. 폴더 구조
```
entry_a/
├─ app.py                      Flask 라우트(번들 홈·/bundle.ics·/bundle.svg·구독·카테고리·질문·상태 API·cron)
├─ api/index.py                Vercel 서버리스 진입점 (경로 복원 WSGI 래퍼)
├─ vercel.json                 함수(maxDuration 300) · cron(0 19 * * *) · rewrite
├─ genrank/
│  ├─ bundles.py               ★ v6: 공식 번들 요금표 21종 · 단품 · 해지 마찰 26종 · 출처 · 정확 조합 탐색(solve)
│  │                             · genrank_signals(mention_rate·per_1000won·model_consensus·rank_delta→g·fit) · compare_modes
│  │                             · GenRank 1위 비교(ai_first) · 교차표(cross_findings) · 해지 순서(cancel_plan) · SVG · .ics
│  ├─ config.py                구독 16종·카테고리 5·겹침 규칙·체크리스트·환경 설정
│  ├─ client.py / cache.py     GenRank.com API v2 읽기(ETag·캐시·에러 매핑)
│  ├─ edition.py               스냅샷·파생 계산·구독표·.ics · 사건번호(FNV-1a)·SVG 카드
│  ├─ insights.py              부록 A·B·C·D 계산 + 구독료×언급률 SVG 지도
│  ├─ edition_builder.py       API 8경로 → 에디션 빌더 (CLI·cron 공용)
│  └─ weekly.py                주간 자동 갱신: /runs 확인 → 새 주면 재빌드
├─ templates/                  base·home(v5)·_findings·sub·cat·question·subs_index·cats_index·how·404·error
├─ static/
│  ├─ style.css                전체 스타일(첫 HTML 인라인 · v5 번들 스타일 포함)
│  ├─ bundle.js                v6 홈: 체크·슬라이더 변경 자동 제출 · 내 구독 저장(localStorage gudok-bundle-v6)+저장 상태 배지+자동 복원 · 링크 복사 · last_checked 상태 표시 · 로딩 데모
│  ├─ app.js                   구독 상세(/s/)용 기존 스크립트
│  ├─ fonts/ · img/og/(54) · img/shots/(390/1280 미리보기)
├─ data/edition.json           주간 스냅샷 (2026-12-20)
├─ docs/screenshots/           실제 1280·390 전체 캡처
├─ scripts/
│  ├─ v6_check.py              ★ Playwright 390/1280 캡처·실측·상호작용 → screenshots/v6_report.json
│  ├─ fetch_edition.py · verify_genrank_links.py · make_og.py · subset_fonts.py · deploy_vercel.py
└─ tests/test_app.py           pytest 42개
```

## 11. 만든 사람 메모
월급 200만 원대 1인가구 30대 직장인입니다. 카드값 빠져나가는 날 전날 밤이면 구독료가 아까워 명세서를 훑곤 했습니다. 그런데 “넷플릭스·유튜브 프리미엄을 따로 내는 것”과 “유독 더블 스트리밍 하나로 묶는 것”의 차이를 아무도 미리 계산해 주지 않았고, AI에게 물어봐도 브랜드 이름만 알려 줄 뿐 어디서 사야 싼지는 말해 주지 않았습니다. 그래서 공식 요금표 21종과 GenRank.com 주간 데이터, 해지 규정을 한 자리에 놓고 **내가 고른 구독을 가장 싸게 덮는 조합**과 **오늘 밤 해지 순서**를 계산하는 도구를 만들었습니다.
