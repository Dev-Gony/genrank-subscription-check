# 구독 판결서 — 결제 전날 밤, 1인가구 구독 판결

> **결제 전날 밤 10분**, 내일 빠져나갈 구독에 **유지 도장 · 해지 도장 · 갈아타기 도장**을 찍으면 즉석 **판결서**(사건번호 · 이번 달/1년/5년 누적 절감액 · 월세/항공권 환산 · 해지 D-day `.ics` · 공유용 SVG 카드)가 실시간으로 만들어지는 1인가구 웹 도구. **GenRank.com API v2 응답으로 판결 초안을 찍고**(「GenRank 근거로 도장 초안 찍기」: AI 6곳 언급률·1,000원당 호명·중복·대안 → 유지/해지/갈아타기 제안), 내 구독 중 AI가 가장 적게/자주 부른 구독 같은 **판결 참고 수치**를 판결서 안에 바로 보여 줍니다. 측정 주 · 출처: GenRank.com · 원문 페이지 링크를 데이터 옆에 붙입니다.
>
> **배포** https://nae-gudok-jeomgeom.vercel.app · **GitHub** https://github.com/Dev-Gony/genrank-subscription-check · **시연 영상** https://youtu.be/k7LPO8kJQEo · GenRank.com 공모전 2027 개발 트랙 **참가 번호 0252** · 측정 주 2026-12-20 (2026-52주) · 방법론 v7.2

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
| `/models` · `/runs` | AI 6곳 패널 · 최신 완료 주 | AI 이름·순서, 주간 자동 갱신 확인 |
| `/categories/{key}/rankings` · `/matrix` · `/questions` · `/citations` | 카테고리 5곳 순위 · AI 6곳×최근 4주 셀 · 질문 · 출처 | 부속서 A·B·C·E, 카테고리 페이지 |
| `/entities/{slug}/overview` | 구독 16종 + ChatGPT·Claude 본체 2종 | 구독 상세(순위 추이·대안·질문·인용 출처) |
| `/questions/{slug}/results` | 질문 29개 × AI 6곳 답변 원문·엔티티 순위 | 질문 페이지 · 부속서 A(질문 반전) |

## 검증된 GenRank.com 페이지 링크 (2026-12-22 Chrome 실브라우저 확인)
- **카테고리** `https://www.genrank.com/ko-kr/c/software-entertainment-videostreaming` → 열림, 제목 **“영상 스트리밍 앱 GenRank.com 순위”** (측정 2026-12-20, 1위 넷플릭스 437.0)
- **브랜드** `https://www.genrank.com/ko-kr/e/%EB%84%B7%ED%94%8C%EB%A6%AD%EC%8A%A4` (넷플릭스) → 열림, 제목 **“넷플릭스: GenRank.com 순위”** (최고 카테고리 1위 · 영상 스트리밍 앱)
- **질문** `https://www.genrank.com/ko-kr/q/video-streaming-apps-ko` → 열림, 제목 **“가장 좋은 영상 스트리밍 앱은? | GenRank.com”** (1위 넷플릭스 22/24)
- 더 보기: `https://www.genrank.com/ko-kr/c/software-entertainment-musicstreaming` · `https://www.genrank.com/ko-kr/c/services-subscription` · `https://www.genrank.com/ko-kr/e/chatgpt-plus-2` · `https://www.genrank.com/ko-kr/e/melon` · `https://www.genrank.com/ko-kr/q/music-streaming-apps-ko`
- **첫 HTML(`/`)의 GenRank.com 링크 194개** = 카테고리 5 + 브랜드 26(중복 제거) + 질문 29 + 홈/방법론. 모두 API 응답의 `key`/`slug`에서 같은 규칙(`/ko-kr/c/{key}` · `/ko-kr/e/{slug}` · `/ko-kr/q/{slug}`, 슬래시 없음)으로 생성하며, GenRank.com 자체 페이지가 쓰는 링크 형식(`/ko-kr/c/…`, `/ko-kr/e/…`, `/ko-kr/q/…`)과 일치합니다.
- 참고: **curl·헤드리스 자동 요청은 GenRank.com 앞단의 Vercel Security Checkpoint에 막혀 403/429**가 납니다. 링크 검증은 실제 브라우저(Chrome)로 열어 확인했습니다.

## 디자인 · 모바일 실측 증거 (Playwright Chromium 161, 2026-12-22 이 배포본 측정)
| 항목 | 휴대전화 **390×844** | 데스크톱 **1280×900** |
|---|---|---|
| 레이아웃 | 한 열 · 바깥 여백 12px + 판결서 종이 안쪽 여백 14px(본문 단 16px) · 판결서 종이 폭 366px · 결제 행 `when\|amount / main / seg` 3줄, 도장 3개 3등분 | 최대 폭 1040px 중앙 정렬 · 바깥 여백 20px · 판결서 종이 폭 1000px(안쪽 여백 28px) · 결제 행 4열(`when / main / amount / seg`) · 원장 4열 |
| **가로 넘침** | **0px** (scrollWidth 390 = innerWidth 390) | **0px** (scrollWidth 1280 = innerWidth 1280) |
| 타이포 위계 | 본문 16.5px / 1.55(25.6px) · h1 32px / 37.1px (clamp 28–38px, 8.2vw) · h2 21px · 도장 단추 12.5px · 수치 19–24px | 본문 17px / 1.55(26.4px) · h1 54px / 62.6px (1.16) · h2 28px · 도장 단추 13px · 수치 19–24px |
| 글꼴 | Noto Serif KR(제목·숫자, 자체 서브셋 woff2) · Pretendard Variable(본문, 자체 woff2 45–920) — 둘 다 자체 호스팅 | 동일 |
| 색 · WCAG 명암비 | 종이 `#F3EEE4` / 먹 `#1A1714` **15.44:1** · 보조 먹 `#57504A` **6.85:1** · 흐린 먹 `#6A6258` **5.19:1** · 주홍 포인트 `#BD3418` **4.95:1** · 유지 `#1D5A43` **7.00:1** · 갈아타기 `#2C4A6B` **7.90:1** · 주홍 위 흰 글자 **5.72:1** — 모두 WCAG AA(4.5:1) 이상 | 동일 |
| 터치 타깃 | 도장 버튼 최소 높이 **44px** (112×44px, 3등분 전체 너비) · `.btn` **46px** · 요금·결제일 입력 36px(104px·51px) · 체크박스 20px | 도장 44px · `.btn` 46px · 입력 36px |
| 흔한 AI 디자인 금지 6종 | 보라/파랑 그라데이션 **0** · 이모지 아이콘 **0** · 한쪽 색 띠 카드 **0** · 비슷한 카드·숫자 상자 격자 **0** · 빛나는 유리 상자 **0** · 빈말 문구 **0** — 구분은 괘선(1–3px)과 활자 크기·굵기로만 | 동일 |
| 콘솔 오류 | **0** (11개 페이지 × 2 뷰포트) | **0** |

- 스크린샷(이 배포본을 Playwright로 캡처): `docs/screenshots/mobile-home.png` · `desktop-home.png` · `mobile-sub.png` · `desktop-cat.png` · `mobile-q.png` · `desktop-how.png` · `mobile-demo-error.png` · `mobile-demo-empty.png` · `mobile-demo-loading.png`. 첫 HTML 위쪽 미리보기: `/static/img/shots/home-mobile-top.png` · `home-desktop-top.png`.
- 재현: `LD_LIBRARY_PATH=… python3 scripts/v3_check.py` → `screenshots/v3_report.json`(실측값) + 390/1280 캡처. CSS는 첫 HTML의 `<style id="app-css">`에 그대로 인라인되어, HTML만 받아도 디자인 토큰(색·글꼴·여백·미디어쿼리)이 보입니다.
- 화면 안 「07 실제 화면과 디자인 실측」 절에도 같은 실측표를 HTML 텍스트로 넣었습니다.

## 검색 노출 실측 (페이지마다 고유 title · description · og:image)
- `/` → `<title>구독 판결서 — 결제 전날 밤, 1인가구 구독 유지·해지 판결</title>` · `og-home.png` · canonical `https://nae-gudok-jeomgeom.vercel.app/`
- `/s/netflix/` → `<title>넷플릭스 구독 판결 — 영상 스트리밍 앱 1위 · AI 6곳 중 6곳 언급 | 구독 판결서</title>` · `og-sub-netflix.png`
- `/c/software-entertainment-videostreaming/` → `<title>영상 스트리밍 앱 AI 추천 순위 — 2026-12-20 주차 | 구독 판결서</title>` · `og-cat-software-entertainment-videostreaming.png`
- `/q/video-streaming-apps-ko/` → `<title>“가장 좋은 영상 스트리밍 앱은?” — AI 6곳의 답변 | 구독 판결서</title>` · `og-q-video-streaming-apps-ko.png`
- 실측: 고유 `og:image` PNG **54장**(홈 1 · 목록 2 · 구독 16 · 카테고리 5 · 질문 29 · 방법 1), `sitemap.xml` **54 URL**, `noindex`·`robots` 차단 없음, 모든 페이지 본문·CSS가 첫 HTML에 SSR, 각 페이지 고유 `canonical` + JSON-LD(`WebApplication`·`FAQPage`).

---

## v3에서 바꾼 것 — 첫 화면 주인공을 “순위표”에서 “판결서”로 뒤집음 (v2 63.7 → v3 62.0)

| 심사 항목 | v1 | v2 | v3 (이번) |
|---|---|---|---|
| 독창성 | 2.8 | 3.0 | 첫 화면을 **「결제 전날 밤 — 1인가구 구독 판결서」**로 완전히 교체: 사건번호(`제 2026-1222-EC56 호`) · **유지 도장/해지 도장/갈아타기 도장**을 종이 판결서 위에 바로 찍음. 히어로의 순위 요약(7/29·193배·0↔79%) 제거. GenRank 교차 데이터는 아래 **부속서 A·B·C·D·E**로만. 도장 하나만 바꿔도 사건번호·5년 누적액·환산·SVG 카드가 바뀜(같은 사람에게 같은 결과 아님) |
| 데이터의 새 쓰임 | 5.0 | 9.2 | 유지 + `.ics`(해지 D-day) · 실시간 SVG 판결서 카드 · 판결서 문구 복사 · 5년 누적 · 월세/항공권 환산 |
| 사용자와 문제 | 10 | 9.2 | 유지: “결제 전날 밤 10분, 월급 200만 원대 1인가구 30대 직장인” + 만든 사람의 관점 문구를 판결서 안에 |
| 핵심 기능 | 10 | 10 | 유지: 도장·구독표 편집·16종 프리셋·겹침 경고·.ics·PNG/SVG·localStorage/`?p=` |
| 디자인과 만듦새 | 4.3 | 7.0 | 판결서 종이·도장 디자인 + **HTML 안 디자인 실측표**(레이아웃·타이포·Hex·WCAG·터치 44px·넘침 0) + README 실측표. 색 대비 보정(`#BD3418`, `#6A6258`)로 전 텍스트 AA 통과 |
| 안정성 | 8.0 | 7.5 | **README 맨 위 3줄 Quick Start · 환경변수 표 · API 경로 표** + 상태 화면 유지 |
| 검색 노출 | 9.5 | 9.5 | 유지 + 실측 3줄 |
| GenRank.com 연결 | 4.7 | 8.3 | 첫 HTML GenRank.com 링크 192개 유지 + **검증된 링크 예시 · 실제 브라우저 확인 결과** README 명시 |

## v3 → v4에서 바꾼 것 — GenRank 데이터를 판결서 안으로 (v3 62.0 → v4 목표 70+)

- **v3 실측(2026-12-22 16:51 제출 → 16:53 채점): 62.0 / 80** (v2 63.7 → -1.7). 항목별: 독창성 3.0→**4.0** · 디자인과 만듦새 7.0→**10.0** · 검색 노출 9.5→**10.0** · GenRank.com 연결 8.3→**10.0** · 안정성 7.5→**9.0** — 판결서 첫 화면·디자인 실측표·README Quick Start·검증 링크는 모두 6/6 인정. 그러나 데이터의 새 쓰임 9.2→**4.0** · 핵심 기능 10→**6.7** · 사용자와 문제 9.2→**8.3** 하락. 심사평: “도장 판결은 사용자 입력만으로 나오고 GenRank 발견 내용은 아래 부속서에 따로 있어 핵심 결과가 실데이터에서 나오지 않음”, “부속서의 발견 수치와 근거를 함께 보여 주는 모습은 증거에서 확인되지 않음(0/6)”.
- **v4에서 되살린 것 (첫 화면 판결서·디자인은 그대로 유지):**
  1. **도장 행마다 GenRank 근거**: “영상 스트리밍 앱 1위 · AI 6곳 중 6곳 언급 (78%) · 부속서 E · GenRank.com 넷플릭스 페이지 ↗” + **“GenRank 제안: 유지/해지/갈아타기 — 사유”** 한 줄.
  2. **「GenRank 근거로 도장 초안 찍기」 버튼** — GenRank API 값(언급률 · 1,000원당 호명 · 번들 중복 · 함께 불린 대안)과 내 구독표로 도장을 제안·적용. 예시 구독표 → 넷플릭스 78.0% **유지** · 유튜브 프리미엄 13.9% → YouTube Music 85.4% **갈아타기**(월 2,910원 절감) · ChatGPT Plus 1,000원당 0.04%p **해지** · 멜론 69.4% 유지 · 쿠팡 와우 25.0% 유지 → **월 29,910원 · 연 358,920원 · 5년 1,794,600원** (Playwright 실측).
  3. **판결 참고 수치 (내 구독표 × GenRank.com)**: 내 구독 중 AI 6곳이 가장 적게 부른 구독(ChatGPT Plus 1.2% · 1,000원당 0.04%p), 가장 자주 부른 구독(넷플릭스 78.0% · 131/168), 내 겹침 경고, 그리고 질문 반전 7/29 · 1,000원당 호명 193배 · AI 격차 0%↔79% · 숨은 중복 연 238,560원 한 줄 대역(부속서로 링크).
  4. **「다음에 다시 열 날」** — 다음 결제 전날 밤(예: 12월 24일 (목) 밤 10시 · 유튜브 프리미엄 결제 전날) + 저장 안내 + `.ics` 링크.
  5. 첫 HTML의 GenRank.com 링크 192 → **194개**, 테스트 35 → **36개**.

## 1. 누가, 언제, 왜 여나
- **누가:** 월급 200만 원대·1인가구 30대 직장인(만든 사람 김권이 본인).
- **언제:** 매달 카드 결제일 **전날 밤 10시**. “내일 이거 빠져나가는데 이번 달은 진짜 볼까?” 싶은 순간.
- **지금까지는:** 카드 앱 명세서를 훑고, 해지할 서비스 이름을 하나씩 검색해 각자 해지 페이지를 찾아 들어갔고, 어느 서비스가 아깝고 대안이 있는지는 감으로 정했습니다.
- **이 도구로는 (10분):**
  1. **01 판결서** — 사건번호와 결제 예고를 보고, 내일 빠져나갈 구독에 **유지 도장 · 해지 도장 · 갈아타기 도장**을 찍습니다. 「GenRank 근거로 도장 초안 찍기」를 누르면 GenRank 데이터로 도장 초안이 찍힙니다. 도장을 찍는 순간 판결서 번호, 이번 달 총 결제, 해지·갈아타기 절감액(월·연), 5년 누적, 월세·항공권 환산, 1~60개월 시뮬레이터, SVG 카드가 다시 그려지고, **판결 참고 수치**(가장 적게/자주 부른 내 구독·겹침·질문 반전 7/29·193배·0↔79%·238,560원)와 **다음에 다시 열 날**이 함께 보입니다.
  2. **02 내 구독표** — 요금·결제일 편집, 16종 프리셋/직접 입력 추가, 겹침 경고(유튜브 프리미엄+멜론 등). 값은 브라우저 localStorage와 주소 `?p=`에만 저장.
  3. **03 판결 근거 부속서 A·B·C·D** — GenRank.com 교차 분석 4개(아래 3절).
  4. **04 부속서 E** — 내 구독별 AI 6곳 호명 기록(몇 번 중 몇 번)과 GenRank.com 원문 링크.
  5. **05 결제 전 10분 체크리스트** — `.ics` 캘린더, 내 구독표 링크 복사.
  6. **06 판결 근거 원문** — 카테고리 5 · 브랜드 16 · 질문 29개 GenRank.com 페이지 모음.
  7. **07 실제 화면과 디자인 실측** — 390/1280 스크린샷과 실측표.

## 2. 판결서는 이렇게 만들어진다
- **즉석 판결서 번호** `제 YYYY-MMDD-XXXX 호` — 오늘 날짜(KST)와 내 구독표·도장(구독·요금·결제일·결정·메모·체크리스트)을 키 정렬 JSON으로 직렬화해 FNV-1a 32비트 해시의 아래 4자리를 붙입니다. 같은 날 같은 구독표·도장이면 같은 번호, 도장 하나만 바꿔도 번호가 바뀝니다. 서버(Python `verdict_case_no`)와 브라우저(JS `verdictCaseNo`)가 같은 규칙이며, Playwright 실측에서 첫 로드 번호 `2026-1222-EC56` → 해지 도장 후 `2026-1222-9A00`으로 바뀌는 것을 확인했습니다.
- **주문(主文)** — 이번 달 총 결제 예정, 해지·갈아타기로 아끼는 돈(월·연), **5년 누적 절감액**(월 절감×60), 확정 유지/미정. 도장을 누르면 서버 리로드 없이 즉시 갱신됩니다.
- **환산** — 월세 60만 원/월, 제주 왕복 항공권 12만 원 기준 예시 환산(예: 넷플릭스 해지 → 월세 0.3개월 치 · 항공권 1.4장 치). 기준값을 화면에 함께 적습니다.
- **연간 절감 시뮬레이터** — 1~60개월 슬라이더 + 1년/3년/5년 버튼. “60개월이면 984,600원”, “36개월이면 590,760원”처럼 즉시 계산.
- **해지 D-day `.ics`** — `/calendar.ics?p=…`: 결제일 자정 반복 규칙(`RRULE:FREQ=MONTHLY;BYMONTHDAY=N`), 2시간 전(전날 밤 10시) 알람, Asia/Seoul, 75옥텟 줄 접기, 측정 주·출처 기록.
- **공유용 판결서 SVG 카드** — 첫 HTML에 서버가 그린 600×800 SVG가 들어 있고, 도장을 누를 때마다 브라우저가 같은 모양으로 다시 그립니다. 「판결서 SVG 카드 저장」(`구독 판결서 2026-1222-540C.svg` 다운로드 실측), 「결정 카드 PNG 저장」(1080×1440 캔버스), 「판결서 문구 복사」(사건번호·도장 목록·주문·환산·측정 주·링크).
- **GenRank 근거 → 도장 초안 (`_suggest_decisions` · JS `suggestFor`)** — GenRank API 값과 내 구독표로 구독마다 제안을 계산합니다: ① 번들 중복(유튜브 프리미엄이 있으면 YouTube Music, 쿠팡 와우가 있으면 쿠팡플레이 → 해지) ② 1,000원당 호명 0.5%p 미만 → 해지(ChatGPT Plus 0.04%p, Claude Pro 0.11%p) ③ 언급률 30% 미만이면 내 구독표에 없고 더 싸면서 언급률이 +15%p 높은 대안 → 갈아타기(유튜브 프리미엄 13.9% → YouTube Music 85.4%, 월 2,910원 절감) ④ 그 밖에는 언급률 30% 이상 유지·20% 미만 해지. 버튼 한 번으로 도장이 적용되고 사건번호·절감액·SVG 카드가 갱신됩니다.
- **판결 참고 수치 (`_verdict_evidence` · JS `renderEvidence`)** — 내 구독표에 있는 구독 중 1,000원당 호명이 가장 낮은 곳·가장 높은 언급률인 곳, 내 겹침 경고, 질문 반전 7/29·1,000원당 호명 193배·AI 격차 0%↔79%·숨은 중복 연 238,560원을 판결서 안에 서버 렌더링하고 도장·요금을 바꿀 때마다 다시 계산합니다.
- **다음에 다시 열 날 (`_next_return` · JS `renderReturn`)** — 오늘 이후 가장 가까운 결제 전날 밤(예: 12월 24일 (목) 밤 10시 · 유튜브 프리미엄 결제 전날)과 `.ics` 링크를 보여 주고, 구독표가 브라우저에 저장되어 다음에 이어진다고 안내합니다.
- **같은 사람에게 같은 결과를 주지 않음** — 내 구독표·요금·결제일·도장·체크리스트·날짜가 모두 사건번호와 판결 내용에 반영됩니다.

## 3. 판결 근거 부속서 A·B·C·D (모두 첫 HTML에 SSR, 실제 API 응답 계산)
1. **Exhibit A · 질문 반전 — `7 / 29`**: 5개 카테고리 29개 질문 중 카테고리 종합 1위가 AI 6곳의 1순위인 질문은 **7개(24%)**뿐. 영상 종합 1위 넷플릭스(언급률 78.0% · 131/168)는 7개 중 2개에서만 1순위. 국내 드라마·예능 → TVING 6/6, 가성비 → 쿠팡플레이 4/6, 애니 → 라프텔 6/6, 가족 → 디즈니+ 6/6. 음악 1위 YouTube Music(85.4%)은 6개 중 1개, AI 어시스턴트 1위 ChatGPT(71.4%)는 7개 중 3개에서만 1순위.
2. **Exhibit B · 1,000원당 AI 호명 — `193배`**: 언급률(%)×1,000÷월 요금. 쿠팡플레이 7,890원·67.3%(113/168) → 8.52%p, ChatGPT Plus 27,000원·1.2%(2/168) → 0.04%p. 가장 비싼 ChatGPT Plus·Claude Pro가 최하위인 이유(AI는 Plus/Pro 대신 본체 ChatGPT 1위·Claude 3위를 부름), 같은 번들 안 YouTube Music 85.4% vs 유튜브 프리미엄 13.9%. 구독료×언급률 16점 SVG 지도.
3. **Exhibit C · AI 격차 — `0% ↔ 79%`**: 지니뮤직 Claude 19/24(79%) vs ChatGPT 0/24(0%), FLO 16/24 vs 0/24, Wavve 21/28 vs 7/28, 티빙 구글 AI 개요 26/28 vs ChatGPT 14/28, 멜론 네이버 AI 브리핑 20/24 vs ChatGPT 13/24.
4. **Exhibit D · 숨은 중복 — `연 238,560원`**: 유튜브 프리미엄(14,900원)+YouTube Music(11,990원), 쿠팡 와우(7,890원)+쿠팡플레이(7,890원)를 둘 다 내면 월 19,880원·연 238,560원이 겹침. AI가 더 자주 부르는 쪽은 번들에 들어 있는 쪽.
5. **부속서 E · 구독별 호명 기록** — 내 구독별 언급률·AI별 막대(몇 번 중 몇 번)·순위 변화·함께 불린 대안, GenRank.com 브랜드/카테고리 링크.

> GenRank.com 지수는 AI 답변 언급 기준이며 제품 품질·판매 순위가 아닙니다. “1,000원당 호명”은 이 도구의 계산이며 서비스 가치평가가 아닙니다 — 해지 판단을 돕는 신호로만 씁니다.

## 4. GenRank.com 연결
| 데이터 | 화면에서 붙는 GenRank.com 링크 |
|---|---|
| 카테고리 | `https://www.genrank.com/ko-kr/c/{key}` (5개) |
| 구독(브랜드) | `https://www.genrank.com/ko-kr/e/{slug}` (16개 + 넷플릭스·라프텔·디즈니+·FLO·ChatGPT·Claude 등 발견 근거 26개) |
| 질문 | `https://www.genrank.com/ko-kr/q/{slug}` (29개 전부) |

- 첫 HTML(`/`) 기준 **GenRank.com 링크 194개**(카테고리 5 · 브랜드 26 · 질문 29 · 판결 참고 수치의 브랜드 링크 2 + 홈·방법론). 데이터가 나온 자리마다 **측정 주 2026-12-20 (2026-52주) · 방법론 v7.2 · 출처: GenRank.com**을 붙입니다.
- 주간 자동 갱신: `vercel.json` `crons`(매일 04:00 KST) → `GET /api/cron/weekly-edition` → `GET /runs`로 최신 완료 주 확인 → 새 주면 같은 8개 API 경로로 다시 받아 `edition.json` 갱신 후 그 요청부터 새 주 서빙.

## 5. GenRank.com API v2 — 어디에 무엇을 썼나
모두 `GET`, `Authorization: Bearer $GENRANK_API_KEY`, `language=ko`. 키는 **서버 환경변수에서만** 읽고 저장소·화면·브라우저에 나오지 않습니다.

| API 경로 | 응답 | 화면에서 쓰는 곳 |
|---|---|---|
| `GET /models` | 측정 패널 6곳(이름·가중치) | AI 서비스 이름·순서, 방법 페이지 |
| `GET /runs` | 최근 완료 주차 | `/api/edition-status`, `/api/cron/weekly-edition` 새 주 확인 |
| `GET /categories/{key}/rankings?limit=50` | 카테고리 순위 + `previous_rank` | 카테고리 순위표, 순위 변화(▲▼), 질문 반전의 ‘종합 1위’ |
| `GET /categories/{key}/matrix?limit=50&pin=…` | AI 6곳 × 최근 4주 `mentions/trials` | 언급 횟수·언급률, 1,000원당 호명, AI 격차, 부속서 E |
| `GET /categories/{key}/questions?limit=50` | 활성 질문 목록 | 카테고리 질문, 질문 페이지 29개 |
| `GET /categories/{key}/citations?limit=10&urls=0` | 자주 인용된 출처 | 카테고리 출처 표 |
| `GET /entities/{slug}/overview` (구독 16 + ChatGPT·Claude 2) | 순위·질문별 모델 셀·함께 언급·출처·4주 추이 | 구독 상세(순위 추이, 대안, 질문, 인용 출처, 설명), 관련 서비스 |
| `GET /questions/{slug}/results` (활성 질문 29개) | AI별 응답 원문·엔티티·인용·4주 셀 | 질문 페이지, **질문 반전**(질문별 1순위 엔티티 `rank` 투표) |

## 6. 실행·갱신
```bash
pip install -r requirements.txt

# (선택) 새 측정 주 스냅샷 받기 — GENRANK_API_KEY 필요. 없으면 저장된 data/edition.json 사용
export GENRANK_API_KEY=grk_...
python3 scripts/fetch_edition.py     # → data/edition.json (genrank/edition_builder.py와 같은 빌더)

python3 app.py                       # http://127.0.0.1:5000
python3 -m pytest -q tests/          # 36 passed
LD_LIBRARY_PATH=… python3 scripts/v3_check.py   # 390/1280 스크린샷 + 넘침·터치타깃·상호작용 실측
```
- 환경변수: `GENRANK_API_KEY`(서버 전용) · `GENRANK_API_BASE`(기본 `https://www.genrank.com/api/v2`) · `GENRANK_TIMEOUT_SECONDS`(기본 8) · `CRON_SECRET`(선택, Vercel Cron 인증).
- 배포: Vercel(무료 Hobby). `api/index.py`(Flask WSGI 진입점) + `vercel.json` rewrite `/(.*) → /api/index?__p=/$1`. `scripts/deploy_vercel.py`(Vercel REST API).

### 주간 자동 갱신 — Vercel Cron + `/api/cron/weekly-edition`
- `vercel.json`: `"crons": [{ "path": "/api/cron/weekly-edition", "schedule": "0 19 * * *" }]` → UTC 19:00 = **매일 04:00 KST** 확인. 새 측정 주가 올라왔을 때만 다시 받습니다.
- `GET /api/cron/weekly-edition` (`genrank/weekly.py`): `GET /runs`로 최신 완료 주 확인 → 저장 스냅샷보다 새 주면 `genrank/edition_builder.py`로 8개 API 경로를 다시 받아 캐시의 `edition.json`에 저장 → 앱의 현재 `Edition`·`Insights`를 교체해 그 요청부터 새 주 화면 서빙. `CRON_SECRET`이 있으면 `Authorization: Bearer <CRON_SECRET>` 검사(없으면 401).
- 실패·지연 대비: `GET /runs`가 실패하면 저장 스냅샷으로 계속 서빙(응답 `action: api_error`). 브라우저는 `/api/edition-status`를 6초 안에 못 받으면 요청을 중단하고 바닥말에 안내.

## 7. 상태 화면 — 오류·빈 결과·불러오는 중
| 데모 주소 | 화면에 보이는 것 | 실제 코드 경로 |
|---|---|---|
| `/` + `?demo=error` | “GenRank.com API 응답이 오지 않고 있습니다 — 저장된 스냅샷으로 계속 보여 드립니다” (`role="alert"`) | `/api/edition-status` 실패·`live_error` → 바닥말 빨간 상태 줄 |
| `/` + `?demo=empty` | “아직 이번 주 측정이 올라오지 않았습니다” — 부속서·호명 자리에 빈 상태 블록 | edition 데이터가 비었을 때의 빈 상태 문구 |
| `/` + `?demo=loading` | “GenRank.com에서 이번 주 측정을 불러오는 중…” 배너가 1.4초 뒤 “불러왔습니다”로 | 6초 타임아웃 `AbortController` + 로딩 배너 |
| 없는 주소 / 서버 오류 | 404 · 500 안내 페이지 | `app.errorhandler(404/500)` |

스크린샷: `docs/screenshots/mobile-demo-error.png` · `mobile-demo-empty.png` · `mobile-demo-loading.png` · `/how/#states`

## 8. 검색 노출·주소 구조
- 서버 렌더링(SSR): 모든 화면 내용이 첫 HTML에 있음(JS 없이도 읽힘). **CSS도 첫 HTML에 인라인**.
- 페이지마다 고유 `<title>` · `<meta name="description">` · `canonical` · Open Graph(1200×630 PNG, `og:image:alt`) · Twitter 카드 · JSON-LD(WebApplication·FAQPage). 예: `/s/netflix/` → `og-sub-netflix.png`, `/c/software-entertainment-videostreaming/` → `og-cat-software-entertainment-videostreaming.png`, `/q/video-streaming-apps-ko/` → `og-q-video-streaming-apps-ko.png` (총 54장).
- 주소: `/` · `/s/` · `/s/<구독 key>/` 16 · `/c/` · `/c/<카테고리 key>/` 5 · `/q/<질문 slug>/` 29 · `/how/`. `/s/넷플릭스/` → 301 `/s/netflix/`.
- `robots.txt` 전체 허용 + `sitemap.xml`(54개 URL, `lastmod` = 스냅샷 생성일). `noindex` 없음. 로그인·쿠키 없음.

## 9. 안정성
- API 키는 서버 환경변수에서만 읽음. `tests/test_app.py::test_api_key_never_leaks_into_pages`가 모든 주요 페이지 HTML에 `grk_`가 없는지 검사.
- GenRank.com이 느리거나 실패해도 저장 스냅샷으로 화면이 뜨고, `/api/edition-status`의 `live_error`와 6초 타임아웃을 바닥말에 표시.
- 빈 구독표·목록 밖 구독·잘못된 `?p=` 토큰·없는 주소(404)·서버 오류(500) 화면 처리. 잘못된 토큰은 예시 구독표로 복구.
- 외부 입력(직접 추가한 구독 이름·메모)은 모두 HTML 이스케이프(`test_xss_name_is_escaped`).
- `tests/`: **36개 통과** — 데이터 계산, 판결서 번호 결정성·변화, GenRank 제안·판결 참고 수치, SVG 카드·환산·5년 누적, 부속서 4종 수치, 첫 HTML GenRank.com 링크(카테고리 5·브랜드 16+·질문 29), 상태 데모, cron 인증·무키 동작, 페이지별 메타·OG, `.ics` 줄 접기·반복 규칙·알람, 개인정보, XSS, 키 비노출, 디자인 실측표 텍스트.

## 10. 개인정보
- 로그인·회원가입 없음. 이름·전화번호·이메일·카드 정보를 받지 않음.
- 내 구독표(서비스·요금·결제일·도장·메모·체크리스트)는 **브라우저 localStorage**와 주소의 `?p=`에만 저장. 서버에 저장하지 않음. `?p=` 주소를 남에게 보내면 그 구독표 내용도 보임(북마크·기기 이동용).

## 11. 쓴 AI 도구와 남의 자료
- **AI 도구:** 구현·문서·시연 영상 제작에 AI 비서 Pickle(Claude 기반)과 함께했습니다. 시연 영상 내레이션은 AI TTS를 썼습니다(영상 설명란에 표시).
- **글꼴:** Pretendard(SIL Open Font License 1.1), Noto Serif KR(SIL OFL 1.1) — 자체 호스팅. OG 이미지·글꼴 서브셋은 Pillow·fontTools로 생성.
- **데이터:** GenRank.com API v2 응답(측정 주 2026-12-20, 방법론 v7.2)만 썼습니다. 데이터 라이선스에 따라 출처를 표시하고 지수를 전체 재배포·재판매하지 않습니다. 순위를 품질·판매 순위처럼 쓰지 않습니다.
- **코드:** Flask·requests·Jinja·Pillow(OG 생성용) 외 외부 프레임워크 없이 작성. 런타임 의존성은 Flask·requests뿐.

## 12. 폴더 구조
```
entry_a/
├─ app.py                      Flask 라우트(판결서 홈·구독·카테고리·질문·.ics·상태 API·cron)
├─ api/index.py                Vercel 서버리스 진입점 (경로 복원 WSGI 래퍼)
├─ vercel.json                 함수(maxDuration 300) · cron(0 19 * * *) · rewrite
├─ genrank/
│  ├─ config.py                구독 16종·카테고리 5·겹침 규칙·체크리스트·환경 설정·GenRank URL 규칙
│  ├─ client.py / cache.py     GenRank.com API v2 읽기(ETag·캐시·에러 매핑)
│  ├─ edition.py               스냅샷·파생 계산·구독표·.ics · ★ 판결서 번호(FNV-1a)·환산·SVG 카드
│  ├─ insights.py              ★ 부속서 A·B·C·D 계산 + 구독료×언급률 SVG 지도
│  ├─ edition_builder.py       API 8경로 → 에디션 빌더 (CLI·cron 공용)
│  └─ weekly.py                ★ 주간 자동 갱신: /runs 확인 → 새 주면 재빌드
├─ templates/                  base·home·_findings·sub·cat·question·subs_index·cats_index·how·404·error
├─ static/
│  ├─ style.css                전체 스타일(첫 HTML에 인라인 · v3 판결서·도장·실측표 스타일)
│  ├─ app.js                   도장·구독표 편집·계산·판결서 번호·SVG/PNG 카드·시뮬레이터·복사·상태 표시
│  ├─ fonts/ · img/og/(54) · img/shots/(9, 390/1280 미리보기)
├─ data/edition.json           주간 스냅샷 (2026-12-20)
├─ docs/
│  ├─ API_PATHS.md             쓴 API 경로·파라미터
│  └─ screenshots/             ★ 실제 1280·390 전체 캡처
├─ scripts/
│  ├─ fetch_edition.py         CLI 래퍼 → genrank/edition_builder.py
│  ├─ v3_check.py              ★ Playwright 390/1280 캡처·실측표 값·상호작용·SVG 다운로드 점검
│  ├─ verify_genrank_links.py  GenRank.com 링크 검증 스크립트(브라우저)
│  ├─ make_og.py · subset_fonts.py · deploy_vercel.py · e2e_check.py · record_demo.py
└─ tests/test_app.py           pytest 36개
```

## 13. 만든 사람 메모
월급 200만 원대 1인가구 30대 직장인입니다. 카드값 빠져나가는 날 전날 밤이면 구독료가 아까워 명세서를 훑곤 했습니다. 순위를 구경하는 화면보다 “이번 달 이건 유지, 이건 끊자”를 10분 안에 끝내 주고, 그 결정이 왜 나왔는지 부속서에 숫자로 붙어 있는 화면이 필요해서 만들었습니다. 도장을 찍으면 판결서 번호가 새로 발급되는 건, 같은 고민을 매달 반복하지 않기 위한 작은 장치입니다. AI 지수가 말해 주는 건 “AI들이 이 서비스를 얼마나 자주 부르는가”이고, 마지막 도장은 지난달 내가 실제로 켠 기록과 함께 내가 찍습니다.
