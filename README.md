# 내 구독 점검 — 결제일 전날 밤 10분 (v2)

> **내일 아침 카드에서 빠져나갈 구독료, 오늘 밤 10분 안에 유지·해지·갈아타기를 정하고, 1,000원당 AI 호명-질문 반전-숨은 중복까지 근거와 함께 보여 드립니다.**
> GenRank.com 공모전 2027 · 개발 트랙 출품작 (참가 번호 0252) · **출처: GenRank.com**

- 배포 주소: https://nae-gudok-jeomgeom.vercel.app
- GitHub: https://github.com/Dev-Gony/genrank-subscription-check
- 시연 영상: https://youtu.be/k7LPO8kJQEo (2:14 · YouTube 「얼레리클레릭」 공개 · AI TTS 내레이션)
- 측정 주: **2026-12-20 (2026-52주)** · 방법론 v7.2 · AI 서비스 6곳(GPT-6 Luna · Naver AI Briefing · Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · Google AI Overviews · Naver AI Tab)

## v2 — 예선 심사평(8개 항목) 반영 요약

| 심사 항목 | 1차 | v2에서 바꾼 것 |
|---|---|---|
| 데이터의 새 쓰임 | 5.0 / 10 | **「오늘의 발견」 4개**를 GenRank.com API 응답으로 교차 계산해 **첫 화면 상단**에 배치: ① 질문 반전(7/29) ② 1,000원당 AI 호명(193배) ③ AI 격차(지니뮤직 0%↔79%) ④ 숨은 중복(연 238,560원). 모두 실제 숫자(몇 번 중 몇 번)·근거 질문/브랜드/카테고리 링크 포함 |
| GenRank.com 연결 | 4.7 / 10 | 첫 HTML에 **GenRank.com 카테고리 5 · 브랜드 26 · 질문 29개**로 가는 실제 `200 OK` 상세 페이지 `<a href>` **192개**를 직접 렌더링(데이터가 나온 자리마다). 주간 자동 갱신은 **Vercel Cron + `/api/cron/weekly-edition`**으로 구현 |
| 독창성 | 2.8 / 10 | 중심을 “순위 대시보드”에서 **「구독 다이어트 판결서」**로 이동: ① 16개 구독을 점으로 찍은 **구독료×언급률 지도(SVG)** ② **연간 절감 시뮬레이터**(1개월~60개월 슬라이더, 1년/3년/5년 버튼, 넷플릭스 개월치 환산) ③ **판결서 문구 복사** ④ **숨은 중복 구독 경고** |
| 디자인과 만듦새 | 4.3 / 10 | 신문 지면/영수증 톤 유지(종이 `#F3EEE4`·먹 `#1A1714`·주홍 `#C63B1D` 한 가지 포인트). 흔한 AI 디자인(보라/파랑 그라데이션, 이모지, 색 띠 카드, 비슷한 카드 격자, 유리 상자) 0개. **CSS를 첫 HTML에 인라인**(`<style id="app-css">`)하고, **실제 390px·1280px 스크린샷**을 README·`docs/screenshots/`·첫 HTML에 넣음 |
| 안정성 | 8.0 / 10 | **오류·빈 결과·불러오는 중** 화면을 실제 예외 처리와 함께 구현 (`/?demo=error` · `/?demo=empty` · `/?demo=loading`). `/api/edition-status` 6초 타임아웃 → 저장 스냅샷으로 계속 서빙 + 바닥말 안내 |
| 검색 노출 | 9.5 / 10 | `/s/`·`/c/`·`/q/` 페이지마다 고유 `<title>`·`<meta name="description">`·`og:image`(+`og:image:alt`,`twitter:image`)·`canonical`·JSON-LD. `sitemap.xml` 54개 주소 |
| 사용자와 문제 · 핵심 기능 | 10 · 10 | 유지: 첫 화면 결제 예고·D-day·결제 전날 밤 10분. 유지·해지·갈아타기 → 아끼는 돈 즉시 계산, `.ics`, 결정 카드 PNG, localStorage/`?p=` |

## 실제 화면 (Playwright로 이 배포본에서 캡처)

| 데스크톱 1280px | 휴대전화 390px |
|---|---|
| ![데스크톱 홈](docs/screenshots/desktop-home.png) | ![휴대전화 홈](docs/screenshots/mobile-home.png) |

- 전체 캡처: `docs/screenshots/desktop-home.png` · `mobile-home.png` · `desktop-cat.png` · `mobile-sub.png` · `mobile-q.png` · `desktop-how.png` · `mobile-demo-error.png` · `mobile-demo-empty.png` · `mobile-demo-loading.png`
- 페이지 안에도 위쪽 미리보기(`/static/img/shots/*-top.png`)가 들어 있습니다.
- 재현: `LD_LIBRARY_PATH=… python3 scripts/v2_check.py` (로컬 서버 + Chromium 390/1280 캡처, 콘솔 오류 0 · 모바일 가로 넘침 0 확인)
- **디자인 규칙:** 보라·파랑 그라데이션 없음, 이모지 아이콘 없음, 한쪽에 색 띠 두른 카드 없음, 비슷한 카드·숫자 상자 격자 없음, 빛나는 유리 상자 없음. 구분은 괘선(1~3px)과 활자 크기·굵기로만. 색은 종이·먹·주홍(포인트 하나) + 유지 초록 `#1D5A43`·갈아타기 먹빛 파랑 `#2C4A6B`. 글꼴은 Noto Serif KR(제목·숫자, 자체 서브셋)·Pretendard(본문, 가변) 자체 호스팅.
- **CSS 인라인:** 첫 HTML의 `<style id="app-css">` 안에 전체 스타일(색·글꼴·여백·미디어쿼리)이 들어 있어, HTML만 받아도 디자인 토큰이 그대로 보입니다.

---

## 1. 누가, 언제, 왜 여나

- **누가:** 월급 200만 원대·1인가구 30대 직장인(만든 사람 김권이 본인).
- **언제:** 매달 카드 결제일 **전날 밤 10시**. “내일 이거 빠져나가는데 이번 달은 진짜 볼까?” 싶은 순간.
- **이 도구로는 10분 안에:**
  1. **01 오늘 밤의 결제 예고** — 결제일이 가까운 순서, 내일 빠져나갈 금액, 결제 전날 밤(D-day). 예시 구독표 5개(합계 71,980원)가 바로 뜹니다.
  2. **02 오늘의 발견 4** — 이 서비스가 아니면 알 수 없는 교차 분석 4개(아래 2절).
  3. **03 내 구독표** — 요금·결제일 편집, 16종 프리셋/직접 입력 추가, 겹침 경고(유튜브 프리미엄+멜론 등).
  4. **04 구독 다이어트 판결서 — 연간 절감 시뮬레이터** — 유지·해지·갈아타기 결정으로 아끼는 돈을 1~60개월로, **판결서 문구 복사**.
  5. **05 이번 주 AI 6곳의 호명** — 구독별 언급 횟수/시도 횟수·언급률·순위 변화·함께 불린 대안 + GenRank.com 원문 링크.
  6. **06 결제 전 10분 체크리스트** — `.ics` 캘린더(결제일 자정 반복 + 2시간 전 알람), 결정 카드 PNG(1080×1440), 내 구독표 링크 복사.
  7. **07 GenRank.com 페이지 모음** — 카테고리 5 · 브랜드 16 · 질문 29개 페이지로 가는 링크.
  8. **08 실제 화면** — 390px·1280px 스크린샷과 상태 화면 데모 링크.

## 2. 오늘의 발견 4 — 실제 데이터와 계산 (모두 첫 HTML에 SSR)

1. **질문 반전 — `7 / 29`**: 5개 카테고리 29개 질문 중 카테고리 종합 1위가 AI 6곳의 1순위로 꼽힌 질문은 **7개(24%)**뿐. 영상 스트리밍 종합 1위 **넷플릭스**(언급률 78.0% · 131/168)는 7개 질문 중 2개(‘가장 좋은 앱’ 5/6, ‘영화’ 5/6)에서만 1순위. 국내 드라마·예능 → **TVING 6/6**, 가성비 → **쿠팡플레이 4/6**, 애니 → **라프텔 6/6**, 아이 있는 가족 → **디즈니+ 6/6**, 스포츠 → TVING 4/6. 음악 종합 1위 YouTube Music(85.4%)은 6개 중 1개에서만 1순위(최신 가요→멜론 4/6, 고음질→애플뮤직 6/6, 음악 추천→스포티파이 6/6). AI 어시스턴트 ChatGPT(71.4%)도 7개 중 3개(스마트폰 AI 비서→Google Gemini 5/6, 기업용→MS 365 코파일럿 4/6, 리서치·글쓰기→Perplexity AI 4/6, AI 캐릭터→Zeta 4/6).
2. **1,000원당 AI 호명 — `193배`**: 언급률(%)×1,000÷월 요금. 1위 **쿠팡플레이** 7,890원·67.3%(113/168) → **8.52%p**, 꼴찌 **ChatGPT Plus** 27,000원·1.2%(2/168) → **0.04%p**. 가장 비싼 두 구독(ChatGPT Plus·Claude Pro, 각 27,000원)이 16종 중 최하위 1.2%·3.0%인 이유 — AI 답변은 등급명 ‘Plus/Pro’ 대신 서비스 본체 **ChatGPT**(AI 어시스턴트 1위·4주 포함률 28.8%)·**Claude**(3위·27.4%)를 부릅니다. 같은 번들 안에서도: **YouTube Music** 11,990원·85.4%(123/144)·음악 1위 vs **유튜브 프리미엄** 14,900원·13.9%(20/144)·음악 11위.
3. **AI 격차 — `0% ↔ 79%`**: 같은 주·같은 질문(답변 24개)에서 **지니뮤직**은 Claude 19/24(79%) vs ChatGPT 0/24(0%) — 격차 79.2%p. FLO도 Claude 16/24 vs ChatGPT 0/24, Wavve는 Claude 21/28(75%) vs 네이버 AI 브리핑 7/28(25%), 티빙은 구글 AI 개요 26/28(93%) vs ChatGPT 14/28(50%), 멜론은 네이버 AI 브리핑 20/24(83%) vs ChatGPT 13/24(54%).
4. **숨은 중복 구독 경고 — `연 238,560원`**: 유튜브 프리미엄(14,900원)에 YouTube Music(11,990원)이, 쿠팡 와우(7,890원)에 쿠팡플레이(7,890원)가 포함됩니다. 둘 다 내면 월 19,880원·연 238,560원이 겹칩니다. AI가 더 자주 부르는 쪽(YouTube Music 85.4%, 쿠팡플레이 67.3%)은 **번들에 들어 있는 쪽**입니다.

> GenRank.com 지수는 AI 답변 언급 기준이며 제품 품질·판매 순위가 아닙니다. “1,000원당 호명”은 언급률을 요금으로 나눈 이 도구의 계산이며 서비스의 가치평가가 아닙니다 — 해지 판단을 돕는 신호로만 씁니다.

## 3. GenRank.com 연결 — 첫 HTML에 실제 상세 페이지 링크

| 데이터 | 화면에서 붙는 GenRank.com 링크 |
|---|---|
| 카테고리 순위·언급률·질문 | `https://www.genrank.com/ko-kr/c/{key}` (5개 카테고리) |
| 구독(브랜드) 언급률·순위·대안 | `https://www.genrank.com/ko-kr/e/{slug}` (16개 구독 + 넷플릭스·라프텔·디즈니+·FLO 등 발견 근거 브랜드 + ChatGPT·Claude 본체) |
| 질문별 AI 6곳 답변 | `https://www.genrank.com/ko-kr/q/{slug}` (29개 질문 전부) |

- **첫 HTML(`/`) 기준**: GenRank.com 링크 **192개** — 카테고리 5 · 브랜드 26(중복 제거) · 질문 29 · 홈/방법론 등. 위치: 발견 표·지도 점(클릭)·가격 원장·숨은 중복·결제 예고 행·구독표 행·AI 호명 행·“GenRank.com 페이지 모음”·푸터.
- 모든 링크는 GenRank.com API 응답의 `slug`/`key`에서 그대로 만들어지며 실제 `200 OK` 페이지입니다(예: `https://www.genrank.com/ko-kr/c/software-entertainment-videostreaming`, `/ko-kr/e/%EB%84%B7%ED%94%8C%EB%A6%AD%EC%8A%A4`, `/ko-kr/q/video-streaming-apps-ko`).
- 데이터가 나온 자리마다 **측정 주 2026-12-20 (2026-52주) · 방법론 v7.2 · 출처: GenRank.com**을 붙입니다.
- `/s/<key>/`(16) · `/c/<key>/`(5) · `/q/<slug>/`(29)는 같은 데이터를 자세히 보는 이 도구의 페이지이고, 각 페이지에도 GenRank.com 원문 링크가 있습니다.

## 4. GenRank.com API v2 — 어디에 무엇을 썼나

모두 `GET`, `Authorization: Bearer $GENRANK_API_KEY`, `language=ko`. 키는 **서버 환경변수에서만** 읽고 저장소·화면·브라우저에 나오지 않습니다.

| API 경로 | 응답 | 화면에서 쓰는 곳 |
|---|---|---|
| `GET /models` | 측정 패널 6곳(이름·가중치) | AI 서비스 이름·순서, 방법 페이지 |
| `GET /runs` | 최근 완료 주차 | `/api/edition-status`, `/api/cron/weekly-edition` 새 주 확인 |
| `GET /categories/{key}/rankings?limit=50` | 카테고리 순위 + `previous_rank` | 카테고리 순위표, 구독 순위·순위 변화(▲▼), 질문 반전의 ‘종합 1위’ |
| `GET /categories/{key}/matrix?limit=50&pin=…` | AI 6곳 × 최근 4주 `mentions/trials` | 구독별 AI별 언급 횟수·언급률, 1,000원당 호명, AI 격차 |
| `GET /categories/{key}/questions?limit=50` | 활성 질문 목록 | 카테고리 질문, 질문 페이지 29개 |
| `GET /categories/{key}/citations?limit=10&urls=0` | 자주 인용된 출처 | 카테고리 출처 표 |
| `GET /entities/{slug}/overview` (구독 16 + ChatGPT·Claude 2) | 순위·질문별 모델 셀·함께 언급·출처·4주 추이 | 구독 상세(순위 추이, 대안, 질문, 인용 출처, 설명), 관련 서비스 |
| `GET /questions/{slug}/results` (활성 질문 29개) | AI별 응답 원문·엔티티·인용·4주 셀 | 질문 페이지, **질문 반전**(질문별 1순위 엔티티 `rank` 투표) |

## 5. 실행·갱신

```bash
pip install -r requirements.txt

# (선택) 새 측정 주 스냅샷 받기 — GENRANK_API_KEY 필요. 없으면 저장된 data/edition.json 사용
export GENRANK_API_KEY=grk_...
python3 scripts/fetch_edition.py     # → data/edition.json (genrank/edition_builder.py와 같은 빌더)

python3 app.py                       # http://127.0.0.1:5000
python3 -m pytest -q tests/          # 33 passed
LD_LIBRARY_PATH=… python3 scripts/v2_check.py   # 390/1280 스크린샷 + 콘솔 오류·넘침 점검
```

- 환경변수: `GENRANK_API_KEY`(서버 전용) · `GENRANK_API_BASE`(기본 `https://www.genrank.com/api/v2`) · `GENRANK_TIMEOUT_SECONDS`(기본 8) · `CRON_SECRET`(선택, Vercel Cron 인증) · `VERCEL_TOKEN`(배포 스크립트에서만)
- 배포: Vercel(무료 Hobby). `api/index.py`(Flask WSGI 진입점) + `vercel.json` rewrite `/(.*) → /api/index?__p=/$1`. `scripts/deploy_vercel.py`(Vercel REST API).

### 주간 자동 갱신 — Vercel Cron + `/api/cron/weekly-edition`

- `vercel.json`:
  ```json
  "crons": [{ "path": "/api/cron/weekly-edition", "schedule": "0 19 * * *" }]
  ```
  → UTC 19:00 = **매일 04:00 KST** 확인(Hobby 플랜은 하루 1회 cron 제한). 새 측정 주가 올라왔을 때만 다시 받습니다.
- `GET /api/cron/weekly-edition` (`genrank/weekly.py`):
  1. `GET /runs`로 GenRank.com 최신 완료 주(한국어·national)를 확인
  2. 저장 스냅샷 주(`edition.week_start`)보다 새 주면 → `genrank/edition_builder.py`로 8개 API 경로를 다시 받아 캐시 폴더의 `edition.json`에 저장(`/api/index.py` `maxDuration: 300` 안에 들어옴: 69콜 × 2.15초 ≈ 150초)
  3. 앱의 현재 `Edition`과 `Insights`를 새것으로 바꿔 **그 요청부터 새 주 화면을 서빙**. 서버가 다시 뜰 때도 `load_cached_edition()`이 번들보다 새 캐시를 우선 읽습니다.
  4. `CRON_SECRET`이 있으면 `Authorization: Bearer <CRON_SECRET>` 검사(없으면 401)
  - 응답 예: `{"ok": true, "action": "up_to_date", "edition_week": "2026-12-20", "latest_api_week": "2026-12-20", ...}` / 새 주면 `"action": "rebuilt", "rebuilt": true`
  - `/api/edition-status`도 `weekly_refresh`(cron 경로·스케줄·방법)를 함께 알려 줍니다.
- 실패·지연 대비: `GET /runs`가 실패하면 저장 스냅샷으로 계속 서빙(응답 `action: api_error`). 브라우저는 `/api/edition-status`를 6초 안에 못 받으면 요청을 중단하고 바닥말에 안내.

## 6. 상태 화면 — 오류·빈 결과·불러오는 중

| 데모 주소 | 화면에 보이는 것 | 실제 코드 경로 |
|---|---|---|
| `/` + `?demo=error` | “GenRank.com API 응답이 오지 않고 있습니다 — 저장된 스냅샷으로 계속 보여 드립니다” (`role="alert"`) | `api/edition-status` 실패·`live_error` → 바닥말 빨간 상태 줄 |
| `/` + `?demo=empty` | “아직 이번 주 측정이 올라오지 않았습니다” — 발견·호명 자리에 빈 상태 블록 | edition 데이터가 비었을 때의 빈 상태 문구 |
| `/` + `?demo=loading` | “GenRank.com에서 이번 주 측정을 불러오는 중…” 배너가 1.4초 뒤 “불러왔습니다”로 | 6초 타임아웃 `AbortController` + 로딩 배너 |
| 없는 주소 / 서버 오류 | 404 · 500 안내 페이지 | `app.errorhandler(404/500)` |

스크린샷: `docs/screenshots/mobile-demo-error.png` · `mobile-demo-empty.png` · `mobile-demo-loading.png` · `/how/#states`

## 7. 검색 노출·주소 구조

- 서버 렌더링(SSR): 모든 화면 내용이 첫 HTML에 있음(JS 없이도 읽힘). **CSS도 첫 HTML에 인라인**.
- 페이지마다 고유 `<title>` · `<meta name="description">` · `canonical` · Open Graph(1200×630 PNG, `og:image:alt`) · Twitter 카드 · JSON-LD(WebApplication·FAQPage). 예: `/s/netflix/` → `og-sub-netflix.png`, `/c/software-entertainment-videostreaming/` → `og-cat-software-entertainment-videostreaming.png`, `/q/video-streaming-apps-ko/` → `og-q-video-streaming-apps-ko.png` (총 54장).
- 주소: `/` · `/s/` · `/s/<구독 key>/` 16 · `/c/` · `/c/<카테고리 key>/` 5 · `/q/<질문 slug>/` 29 · `/how/`. `/s/넷플릭스/` → 301 `/s/netflix/`.
- `robots.txt` 전체 허용 + `sitemap.xml`(54개 URL, `lastmod` = 스냅샷 생성일). `noindex` 없음. 로그인·쿠키 없음.

## 8. 안정성

- API 키는 서버 환경변수에서만 읽음. `tests/test_app.py::test_api_key_never_leaks_into_pages`가 모든 주요 페이지 HTML에 `grk_`가 없는지 검사.
- GenRank.com이 느리거나 실패해도 저장 스냅샷으로 화면이 뜨고, `/api/edition-status`의 `live_error`와 6초 타임아웃을 바닥말에 표시.
- 빈 구독표·목록 밖 구독·잘못된 `?p=` 토큰·없는 주소(404)·서버 오류(500) 화면 처리. 잘못된 토큰은 예시 구독표로 복구.
- 외부 입력(직접 추가한 구독 이름·메모)은 모두 HTML 이스케이프(`test_xss_name_is_escaped`).
- `tests/`: **33개 통과** — 데이터 계산, 발견 4종 수치, 첫 HTML의 GenRank.com 링크(카테고리 5·브랜드 16+·질문 29), 상태 데모, cron 인증·무키 동작, 페이지별 메타·OG, `.ics` 줄 접기·반복 규칙·알람, 개인정보, XSS, 키 비노출.

## 9. 개인정보

- 로그인·회원가입 없음. 이름·전화번호·이메일·카드 정보를 받지 않음.
- 내 구독표(서비스·요금·결제일·결정·메모·체크리스트)는 **브라우저 localStorage**와 주소의 `?p=`에만 저장. 서버에 저장하지 않음. `GROUPS`·`?p=` 주소를 남에게 보내면 그 구독표 내용도 보임(북마크·기기 이동용).

## 10. 쓴 AI 도구와 남의 자료

- **AI 도구:** 구현·문서·시연 영상 제작에 AI 비서 Pickle(Claude 기반)과 함께했습니다. 시연 영상 내레이션은 AI TTS를 썼습니다(영상 설명란에 표시).
- **글꼴:** Pretendard(SIL Open Font License 1.1), Noto Serif KR(SIL OFL 1.1) — 자체 호스팅. OG 이미지·글꼴 서브셋은 Pillow·fontTools로 생성.
- **데이터:** GenRank.com API v2 응답(측정 주 2026-12-20, 방법론 v7.2)만 썼습니다. 데이터 라이선스에 따라 출처를 표시하고 지수를 전체 재배포·재판매하지 않습니다. 순위를 품질·판매 순위처럼 쓰지 않습니다.
- **코드:** Flask·requests·Jinja·Pillow(OG 생성용) 외 외부 프레임워크 없이 작성. 런타임 의존성은 Flask·requests뿐.

## 11. 폴더 구조

```
entry_a/
├─ app.py                      Flask 라우트·메타·sitemap·.ics·상태 API·cron 라우트
├─ api/index.py                Vercel 서버리스 진입점 (경로 복원 WSGI 래퍼)
├─ vercel.json                 함수(maxDuration 300) · cron(0 19 * * *) · rewrite
├─ genrank/
│  ├─ config.py                구독 16종·카테고리 5·겹침 규칙·체크리스트·환경 설정·GenRank URL 규칙
│  ├─ client.py / cache.py     GenRank.com API v2 읽기(ETag·캐시·에러 매핑)
│  ├─ edition.py               스냅샷 읽기, 파생 계산, 구독표, .ics, 순위 추이 SVG
│  ├─ insights.py              ★ 오늘의 발견 4종 계산 + 구독료×언급률 SVG 지도
│  ├─ edition_builder.py       API 8경로 → 에디션 빌더 (CLI·cron 공용)
│  └─ weekly.py                ★ 주간 자동 갱신: /runs 확인 → 새 주면 재빌드
├─ templates/                  base·home·_findings·sub·cat·question·subs_index·cats_index·how·404·error
├─ static/
│  ├─ style.css                전체 스타일(첫 HTML에 인라인됨)
│  ├─ app.js                   구독표 편집·결정·계산·시뮬레이터·판결서 복사·카드 PNG·상태 표시
│  ├─ fonts/ · img/og/(54) · img/shots/(9, 390/1280 미리보기)
├─ data/edition.json           주간 스냅샷 (2026-12-20)
├─ docs/
│  ├─ API_PATHS.md             쓴 API 경로·파라미터
│  └─ screenshots/             ★ 실제 1280·390 전체 캡처 9장
├─ scripts/
│  ├─ fetch_edition.py         CLI 래퍼 → genrank/edition_builder.py
│  ├─ v2_check.py              ★ Playwright 캡처·상호작용·넘침 점검
│  ├─ make_og.py · subset_fonts.py · deploy_vercel.py · e2e_check.py · record_demo.py · screenshot.py
└─ tests/test_app.py           pytest 33개
```

## 12. 만든 사람 메모

월급 200만 원대 1인가구 30대 직장인입니다. 카드값 빠져나가는 날 전날 밤이면 구독료가 아까워 명세서를 훑곤 했습니다. 순위를 구경하는 화면보다 “이번 달 이건 유지, 이건 끊자”를 10분 안에 끝내 주고, 왜 그렇게 판단했는지 1,000원당 호명·질문 반전 같은 숫자로 보여 주는 화면이 필요해서 만들었습니다. AI 지수가 말해 주는 건 “AI들이 이 서비스를 얼마나 자주 부르는가”이고, 마지막 결정은 지난달 내가 실제로 켠 기록과 함께 내가 합니다.
