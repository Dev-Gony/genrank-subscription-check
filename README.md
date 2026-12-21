# 내 구독 점검 — 결제일 전날 밤 10분

> **내일 아침 카드에서 빠져나갈 구독료, 오늘 밤 10분 안에 유지·해지·갈아타기를 정하고 결제일 전날 밤을 캘린더에 박아 드립니다.**
> GenRank.com 공모전 2027 · 개발 트랙 출품작 (참가 번호 0252) · **출처: GenRank.com**

- 배포 주소: https://nae-gudok-jeomgeom.vercel.app
- GitHub: https://github.com/Dev-Gony/genrank-subscription-check
- 시연 영상: https://youtu.be/k7LPO8kJQEo (2:14 · YouTube 「얼레리클레릭」 공개 · AI TTS 내레이션)
- 측정 주: **2026-12-20 (2026-52주)** · 방법론 v7.2 · AI 서비스 6곳(GPT-6 Luna · Naver AI Briefing · Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · Google AI Overviews · Naver AI Tab)

---

## 1. 누가, 언제, 왜 여나

- **누가:** 월급 200만 원대·1인가구 30대 직장인(만든 사람 김권이 본인).
- **언제:** 매달 카드 결제일 **전날 밤 10시**. “내일 이거 빠져나가는데 이번 달은 진짜 볼까?” 싶은 순간.
- **지금까지는:** 카드 앱 명세서를 훑고, 해지할 서비스를 하나씩 검색해 각자 해지 페이지를 찾아 들어갔습니다. 겹치는 구독(유튜브 프리미엄 + 멜론 등)도 눈으로 견줘야 했습니다.
- **이 도구로는 10분 안에:**
  1. **결제 예고** — 결제일이 가까운 순서, 내일 빠져나갈 금액, 결제 전날 밤(D-day)을 먼저 봅니다.
  2. **AI 6곳의 호명** — 내가 넣은 구독마다 GenRank.com 이번 주 측정으로 *AI 6곳 중 몇 곳이 최근 4주 답변에 넣었는지(몇 번 중 몇 번)*, *지난주 대비 순위*, *함께 불린 대신 부를 서비스*, *답변에 인용된 출처*를 봅니다.
  3. **결정과 계산** — 유지·해지·갈아타기를 누르면 이번 달 아끼는 돈(월/연)이 바로 계산되고, 겹치는 구독·이미 가진 대안을 경고합니다.
  4. **캘린더에 박기** — 결제일 전날 밤 10시 알림이 담긴 `.ics` 파일을 캘린더 앱에 넣습니다.
  5. **결정 카드** — 이번 달 결정과 아끼는 돈, 측정 주가 담긴 PNG를 저장합니다.

빈말(“AI 기반”, “인사이트”) 없이 숫자와 날짜로만 말합니다. **GenRank.com 지수는 AI 답변에서 브랜드가 언급된 빈도·순위이며 품질·판매 순위가 아닙니다** — 화면 곳곳과 이 문서에 그렇게 적습니다.

---

## 2. 핵심 기능 (배포 화면에서 이 순서로 써 보세요)

1. **첫 화면(`/`)** — 예시 구독표(넷플릭스·유튜브 프리미엄·멜론·쿠팡 와우·ChatGPT Plus, 합계 71,980원)가 바로 뜹니다. 오늘(2026-12-21) 기준 넷플릭스 결제일이 내일(12/22)이라 “**내일 12월 22일 (화) 아침 13,500원이 빠져나갑니다 — 넷플릭스**”라고 알립니다.
2. **결정 버튼** — 각 행의 `유지 / 해지 / 갈아타기`를 누르면 원장이 즉시 바뀝니다. `해지`를 누르면 “해지로 아끼는 돈 월 13,500원 · 연 162,000원”, `갈아타기`는 AI가 함께 부른 대안(예: 유튜브 프리미엄 → YouTube Music 11,990원)을 고르고 차액을 계산합니다. 같은 버튼을 다시 누르면 `미정`으로 돌아갑니다.
3. **내 구독표 편집** — 요금·결제일을 내 카드 명세서에 맞게 고치면 D-day·결제 전날 밤·합계가 바로 바뀝니다. 16종 프리셋(영상 7·음악 4·생활 3·AI 2)을 체크해 더하거나, 목록에 없는 구독(예: 클래스101)을 직접 넣습니다. **모든 값은 내 브라우저(localStorage)와 주소 `?p=…`에만 있고 서버로 보내지 않습니다.** 주소를 복사하면 다른 기기에서도 같은 구독표가 열립니다.
4. **겹침 경고** — “유튜브 프리미엄에 YouTube Music이 포함됩니다”, “쿠팡 와우에 쿠팡플레이가 포함됩니다”, 같은 카테고리 구독 2개 이상 등.
5. **AI 6곳 호명** — 구독마다 6개 AI 서비스별 언급률 막대(몇 번 중 몇 번)와 언급률·순위·순위 변화·대안. 예: 넷플릭스 78%(131/168, 6곳 모두), 유튜브 프리미엄 14%(20/144, 지난주 8위→11위 ▼3), ChatGPT Plus 1%(2/168) ← AI 답변은 보통 ‘ChatGPT’(AI 어시스턴트 1위)를 부릅니다(상세 페이지에 별도 표기).
6. **체크리스트·내보내기** — 4개 체크리스트, `결제일 전날 밤 캘린더(.ics)`(결제일 자정 반복 일정 + 2시간 전 알림 = 전날 밤 10시), `이번 달 결정 카드 PNG 저장`(1080×1440, 미리보기 표시), `내 구독표 링크 복사`.
7. **구독 상세(`/s/<key>/`)** — AI 6곳별 언급 횟수 표, 최근 4주 순위 선그래프, 함께 불린 서비스(대신 부를 수 있는 것들)와 같은 카테고리 순위·언급률, AI가 실제로 받은 질문(질문 페이지로 이동), 답변에 인용된 출처, 다른 카테고리 순위, ‘내 결제일과 이번 달 결정’ 패널(기본 결제일·요금, 결정 버튼, 다음 달의 나에게 남길 메모, 이 서비스만 `.ics`).
8. **카테고리(`/c/<key>/`)** — 5개 카테고리의 전체 순위(상위 20 + GenRank 링크), AI 6곳별 언급 횟수 표, 질문 목록, 자주 인용된 출처.
9. **질문(`/q/<slug>/`)** — AI 6곳에 실제로 물은 29개 질문. 질문마다 AI 6곳의 추천 순서(엔티티 칩), 응답 원문 앞부분, 인용 출처, 그리고 **내 구독 16종이 이 질문에서 불린 횟수**(4주 셀)를 보여 줍니다.
10. **방법·출처(`/how/`)** — API 경로, 계산식, 갱신, 개인정보, 쓴 도구·자료, 만든 사람.

---

## 3. GenRank.com API v2 — 어디에 무엇을 썼나

모두 `GET`, `Authorization: Bearer $GENRANK_API_KEY`, `language=ko`. 키는 **서버 환경변수에서만** 읽고 저장소·화면·브라우저에 나오지 않습니다.

| API 경로 | 응답 | 화면에서 쓰는 곳 |
|---|---|---|
| `GET /models` | 측정 패널 6곳(이름·가중치) | AI 서비스 이름·순서, 방법 페이지 |
| `GET /runs` | 최근 완료 주차 | 스냅샷 최신성 확인 (`/api/edition-status`) |
| `GET /categories/{key}/rankings?limit=50` | 카테고리 순위 + `previous_rank` | 카테고리 순위표, 구독 순위·순위 변화(▲▼) |
| `GET /categories/{key}/matrix?limit=50&pin=…` | AI 6곳 × 최근 4주 `mentions/trials` | 구독별 AI별 언급 횟수·언급률, “AI 6곳 중 N곳” |
| `GET /categories/{key}/questions?limit=50` | 활성 질문 목록 | 카테고리 질문, 질문 페이지 29개 생성 |
| `GET /categories/{key}/citations?limit=10&urls=0` | 자주 인용된 출처 | 카테고리 출처 표 |
| `GET /entities/{slug}/overview` (구독 16 + ChatGPT·Claude 2) | 순위·질문별 모델 셀·함께 언급·출처·4주 추이 | 구독 상세(순위 추이, 대안, 질문, 인용 출처, 설명), 관련 서비스 |
| `GET /questions/{slug}/results` (활성 질문 29개) | AI별 응답 원문·엔티티·인용·4주 셀 | 질문 페이지(AI 6곳의 답·인용·구독별 언급 셀) |

- **같이 엮은 것(다른 데이터·기능):** 내 **결제일(일정) → `.ics` 캘린더 알림**, 내 **요금(가격) → 절감액 계산**, **결정 카드 PNG**, **localStorage/공유 URL** 상태. GenRank 데이터만 보여 주는 화면이 아니라, GenRank 데이터가 “오늘 밤의 결정”을 바꾸는 도구입니다.
- **읽은 축(둘 이상):** ①순위 변화(이번 주 vs 지난주, 4주 추이) ②AI 서비스별 차이(6곳 막대·표) ③인용 출처 ④함께 불린 서비스(대안). 지역 지수는 쓰지 않습니다(구독은 전국 단위 카테고리).
- **모든 데이터에 출처·측정 주 표기:** 화면 머리말·바닥말·카드 PNG·.ics 설명·OG 이미지에 `출처: GenRank.com`과 `측정 주 2026-12-20 (2026-52주) · 방법론 v7.2`. 데이터가 나온 GenRank.com 페이지로 가는 링크를 데이터 옆에 붙입니다: `/ko-kr/c/{key}`, `/ko-kr/e/{slug}`, `/ko-kr/q/{slug}`.

---

## 4. 실행 방법

```bash
# 1) 파이썬 3.12+ / 의존성
pip install -r requirements.txt

# 2) (선택) 새 측정 주 스냅샷 받기 — GENRANK_API_KEY 필요. 없으면 저장된 data/edition.json 사용
export GENRANK_API_KEY=grk_...        # .env 파일로도 가능 (.env.example 참고)
python3 scripts/fetch_edition.py      # → data/edition.json, 페이지별 OG → scripts/make_og.py
python3 scripts/make_og.py

# 3) 로컬 실행
python3 app.py                        # http://127.0.0.1:5000
# 또는
gunicorn 'app:get_app()' -b 127.0.0.1:5000

# 4) 테스트
python3 -m pytest -q tests/           # 25 passed
```

- `GENRANK_API_KEY`가 없어도 사이트는 **저장된 주간 스냅샷**으로 완전히 동작합니다. 키가 있으면 `/api/edition-status`가 GenRank.com `GET /runs`로 최신 완료 주차를 확인합니다(ETag·6시간 캐시, 실패 시 저장 응답 사용).
- 배포: Vercel(무료 Hobby). `api/index.py`(Flask WSGI 진입점) + `vercel.json`의 rewrite `/(.*) → /api/index?__p=/$1`. `scripts/deploy_vercel.py`로 Vercel REST API 배포 가능(환경변수 `VERCEL_TOKEN`, `GENRANK_API_KEY`).

### 환경변수
| 이름 | 설명 |
|---|---|
| `GENRANK_API_KEY` | GenRank.com API v2 키. 서버에서만 읽음. 없으면 스냅샷만 사용 |
| `GENRANK_API_BASE` | 기본 `https://www.genrank.com/api/v2` |
| `GENRANK_TIMEOUT_SECONDS` | 기본 8 |

---

## 5. 주간 갱신 (저장 → 새 측정 주에 다시 읽기)

1. **저장:** `scripts/fetch_edition.py`가 8개 API 경로의 응답을 받아 정제한 스냅샷 `data/edition.json`(약 884KB, 측정 주·방법론·생성 시각·원본 숫자)을 만듭니다. 서버는 이 스냅샷으로 첫 HTML을 렌더링(SSR)합니다.
2. **자동 갱신:** `.github/workflows/weekly-edition.yml` — 매주 **일요일 04:00 KST**(토요일 19:00 UTC) + 수동 실행. 새 스냅샷을 받아 바뀌면 커밋하고, `VERCEL_DEPLOY_HOOK`(또는 `VERCEL_TOKEN`)으로 재배포합니다. 측정 주가 바뀌지 않았으면 커밋하지 않습니다.
3. **화면에서 확인:** `/api/edition-status`가 `edition_week`와 GenRank.com 최신 완료 주(`GET /runs`)를 비교해 `stale`을 알려 주고, 바닥말 상태 줄이 “새 측정 주가 올라왔습니다 — 다음 주간 갱신에 반영”이라고 표시합니다.
4. **캐시:** 서버 API 클라이언트는 응답을 ETag와 함께 메모리·파일(`/tmp`)에 TTL 6시간으로 저장하고, 304면 재사용, 실패하면 마지막 응답을 씁니다.

---

## 6. 검색 노출·주소 구조

- 서버 렌더링(SSR): 모든 화면 내용이 첫 HTML에 있음(JS 없이도 읽힘).
- 페이지별 `<title>`, `<meta name="description">`, `canonical`, Open Graph(1200×630 PNG), Twitter 카드, JSON-LD(WebApplication·FAQPage). OG 이미지는 페이지마다 따로 생성(`scripts/make_og.py`, 54장).
- 주소: `/` · `/s/` · `/s/<구독 key>/` 16 · `/c/` · `/c/<카테고리 key>/` 5 · `/q/<질문 slug>/` 29 · `/how/`. GenRank.com 엔티티 slug로도 들어올 수 있음(`/s/넷플릭스/` → 301 `/s/netflix/`).
- `robots.txt` 전체 허용 + `sitemap.xml`(54개 URL, `lastmod` = 스냅샷 생성일). `noindex` 없음.
- 모든 페이지가 열린 주소 · 로그인 없음 · 쿠키 없음.

---

## 7. 안정성

- API 키는 서버 환경변수에서만 읽음. `tests/test_app.py::test_api_key_never_leaks_into_pages`가 모든 주요 페이지 HTML에 `grk_`가 없는지 검사.
- GenRank.com이 느리거나 실패해도 저장 스냅샷으로 화면이 뜨고, `/api/edition-status`의 `live_error`를 바닥말에 표시.
- 빈 구독표·목록 밖 구독·잘못된 `?p=` 토큰·없는 주소(404)·서버 오류(500) 화면을 각각 처리. 잘못된 토큰은 예시 구독표로 복구.
- 외부 입력(직접 추가한 구독 이름·메모)은 모두 HTML 이스케이프(`test_xss_name_is_escaped`).
- `tests/`: 25개 통과 — 데이터 계산, 페이지 SSR 내용, 메타·OG·sitemap, `.ics`(줄 접기·반복 규칙·알람), 개인정보, XSS, 키 비노출.

---

## 8. 디자인

- “종이 영수증/가계부” 활자 중심. 색: 종이 `#F3EEE4`, 먹 `#1A1714`, 내일 결제 강조 주홍 `#C63B1D`, 유지 초록 `#1D5A43`, 갈아타기 먹빛 파랑 `#2C4A6B`.
- 보라·파랑 그라데이션 없음, 이모지 아이콘 없음, 한쪽 색 띠 카드 없음, 비슷한 카드·숫자 상자 격자 없음, 빛나는 유리 상자 없음. 구분은 괘선(1~3px)과 활자 크기·굵기로만.
- 글꼴: Noto Serif KR(제목·숫자, 자체 서브셋 117KB), Pretendard(본문, 가변). 자체 호스팅.
- 모바일 375px: 가로 넘침 0(모든 페이지 `scrollWidth == innerWidth` 확인), 버튼 최소 44px, 결정 버튼은 한 줄 전체 너비.

---

## 9. 개인정보

- 로그인·회원가입 없음. 이름·전화번호·이메일·카드 정보를 받지 않음.
- 내 구독표(서비스·요금·결제일·결정·메모·체크리스트)는 **브라우저 localStorage**와 주소의 `?p=`에만 저장. 서버에 저장하지 않음.
- `?p=` 주소를 남에게 보내면 그 구독표 내용도 보임(북마크·기기 이동용).

---

## 10. 쓴 AI 도구와 남의 자료

- **AI 도구:** 구현·문서·시연 영상 제작에 AI 비서 Pickle(Claude 기반)과 함께했습니다. 시연 영상 내레이션은 AI TTS를 썼습니다(영상 설명란에 표시).
- **글꼴:** Pretendard(SIL Open Font License 1.1), Noto Serif KR / Noto Sans CJK KR(SIL OFL 1.1).
- **데이터:** GenRank.com API v2 응답(측정 주 2026-12-20, 방법론 v7.2). 데이터 라이선스에 따라 출처를 표시하고 지수를 전체 재배포·재판매하지 않습니다. 순위를 품질·판매 순위처럼 쓰지 않습니다.
- **코드:** Flask·requests·Jinja·Pillow(OG 생성용) 외 외부 프레임워크 없이 작성. 글꼴 서브셋·OG 생성은 개발 스크립트에서만 Pillow·fontTools 사용(런타임 의존성 아님).

---

## 11. 폴더 구조

```
entry_a/
├─ app.py                    Flask 라우트·메타·sitemap·.ics·상태 API
├─ api/index.py              Vercel 서버리스 진입점 (경로 복원 WSGI 래퍼)
├─ vercel.json               Vercel 함수·rewrite 설정
├─ genrank/
│  ├─ config.py              구독 16종·카테고리 5·겹침 규칙·체크리스트·환경 설정
│  ├─ client.py              GenRank.com API v2 읽기 클라이언트(ETag·에러 매핑)
│  ├─ cache.py               메모리+파일 캐시(만료·stale)
│  └─ edition.py             스냅샷 읽기, 파생 계산(언급률·순위·대안), 구독표, .ics, SVG
├─ templates/                base·home·sub·cat·question·subs_index·cats_index·how·404·error
├─ static/                   style.css · app.js · fonts/ · img/og/*.png(54) · favicon
├─ data/edition.json         주간 스냅샷 (GenRank.com API 응답 정제본)
├─ scripts/
│  ├─ fetch_edition.py       API → data/edition.json
│  ├─ make_og.py             페이지별 OG PNG
│  ├─ deploy_vercel.py       Vercel REST API 배포 (토큰은 환경변수)
│  ├─ subset_fonts.py        제목용 Noto Serif KR 서브셋 생성
│  ├─ record_demo.py         시연 영상 녹화(Playwright) + 내레이션(edge-tts) + 합성(ffmpeg)
│  ├─ screenshot.py          Playwright 스크린샷·콘솔 오류 점검
│  └─ e2e_check.py           Playwright 동작 점검(결정·계산·.ics·PNG·저장)
├─ tests/test_app.py         pytest 25개
├─ .github/workflows/weekly-edition.yml   주간 스냅샷 갱신 + 재배포
└─ docs/API_PATHS.md         쓴 API 경로·파라미터 메모
```

---

## 12. 만든 사람 메모

월급 200만 원대 1인가구 30대 직장인입니다. 카드값 빠져나가는 날 전날 밤이면 구독료가 아까워 명세서를 훑곤 했습니다. 순위를 구경하는 화면보다 “이번 달 이건 유지, 이건 끊자”를 10분 안에 끝내 주는 화면이 필요해서 만들었습니다. GenRank.com 지수가 말해 주는 건 “AI들이 이 서비스를 얼마나 자주 부르는가”이고, 마지막 결정은 지난달 내가 실제로 켠 기록과 함께 내가 합니다.
