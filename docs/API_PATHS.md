# 쓴 GenRank.com API v2 경로 메모 (v8.2 「보이는 만큼만」)

Base: `https://www.genrank.com/api/v2` · 모두 `GET` · 헤더 `Authorization: Bearer $GENRANK_API_KEY` · 쿼리 `language=ko`
문서: https://www.genrank.com/api/v2/docs.md · https://www.genrank.com/data/api

| 경로 | 파라미터 | 이 앱에서 쓰는 곳 |
|---|---|---|
| `/questions/{slug}/results` | 영상 스트리밍 질문 7개 × 9주(`week=2026-10-25` … `2026-12-20`) | `response_text` 원문 462편 → 4K 문장 추출·서비스 귀속·기기 조건 → `data/fourk.json` · `data/facts.json` · `/facts/<n>` · `/r/*` 서비스 카드 · `/weekly/` |
| `/runs` | — | 최신 완료 측정 주 확인 → `/api/edition-status`, `/api/cron/weekly-edition`, `/?` 상태 줄 |
| `/models` | — | AI 6곳 이름·짧은 이름 (`edition.models`, 서비스 카드 "AI 6곳 중 N곳") |
| `/categories/{key}/questions` | `limit=50` | 질문 목록(현재 주차) — `/how/` 질문 7개는 4K 집계의 `questions`를 씀 |
| `/entities/{slug}/overview` | slug | 현재 주차 스냅샷 빌드(`genrank/edition_builder.py`, `scripts/fetch_edition.py`) |
| `/categories/{key}/rankings` · `/matrix` · `/citations` | — | 현재 주차 스냅샷 빌드·주간 갱신(에디션 JSON 안에 저장) |

영상 스트리밍 질문 7개 slug (4K 집계 대상, `genrank/fourk.py` `VIDEO_SLUGS`):
`video-streaming-apps-ko`, `video-streaming-apps-best-general`, `video-streaming-apps-best-general-2`,
`video-streaming-apps-best-general-4`, `video-streaming-apps-families-kids-ko`,
`video-streaming-apps-offer-value-subscription-price-ko`, `entertainment-videostreaming-best-general`.

공개 페이지 주소 (화면에서 링크):
- 질문 `https://www.genrank.com/ko-kr/q/{slug}` — 서비스 카드·사실 문장·질문 목록의 모든 `<li>`에 배치
- 홈 `https://www.genrank.com/ko-kr`, 대회 `https://www.genrank.com/ko-kr/contest`

## 주간 자동 갱신 — 실제 구조

- `vercel.json` `crons`: `GET /api/cron/weekly-edition`를 `0 19 * * *`(UTC) = 매일 04:00 KST에 호출.
- 이 함수는 `GET /runs`로 최신 완료 주를 보고, 새 주면 `genrank/weekly.py` `refresh_if_newer()`와
  `genrank/fourk.py` `append_latest_week()`로 **그 서버 인스턴스의 메모리와 `/tmp` 캐시만** 갱신한다.
  Vercel 함수 파일시스템은 `/tmp`만 쓰고 인스턴스·배포 사이에 남지 않으므로, Cron 호출만으로는
  `data/fourk.json`·`data/facts.json`이 영구히 바뀌지 않는다.
- 영구 반영 경로는 `docs/weekly.yml.example`(GitHub Actions): 매일 04:00 KST에 `scripts/build_fourk.py`와
  `scripts/build_facts.py`를 돌려 `data/fourk.json`·`data/facts.json`을 커밋한다.
  (이 저장소를 push하는 토큰에 `workflows` 권한이 없어 `.github/workflows/`에는 넣지 못하고 예시 파일로 둠.)
- `CRON_SECRET`이 있으면 `Authorization: Bearer <CRON_SECRET>` 필수.

## v8.2 앱 라우트

| 경로 | 설명 |
|---|---|
| `GET /` | 다섯 판 — 문제 사진 SSR `<img width=1280 height=720 alt=…>` + 캔버스 향상, 버튼 2개, 숨은 사실 한 줄, 폰/TV 결과 예시 링크, 근거 출처 링크. `?k=` 시드, `?demo=error|empty|loading` 상태 |
| `GET /r/<score>-<w>x<h>` | 서버 렌더 결과 — 화소·4K 비율·확률 19%, 실행 기능 6가지(스탠다드로 낮추기·`/ics`·`sms:`·`card.svg`·TV QR·`?mine=` GET 폼) |
| `GET /r/<score>-<w>x<h>/card.svg` | 결과 그림 SVG (1200×630, `image/svg+xml`) |
| `GET /ics/<service>?day=25` | 서비스 결제 전날 밤 22:00 KST `.ics` (`text/calendar`) — service는 키(`netflix`) 또는 이름(`넷플릭스`) |
| `GET /facts/<n>` (1~5) | 숨은 사실 근거 — 공식 고객센터 URL·인용·확인일, 답변 원문 인용, GenRank 질문 링크 |
| `GET /facts/` | 숨은 사실 5개 목록 |
| `GET /s/`, `GET /s/<key>/` | 서비스 7곳 — 4K 요금제·웃돈·공식 고객센터의 휴대폰 4K 안내·변경 3단계 |
| `GET /how/` | 방법·출처·질문 7개·서비스 표·`docs/phone-audit.md` 화면 실측표·한계·갱신 |
| `GET /weekly/` | 주간 4K 기록 (9주 표, 신규/빠짐) |
| `GET /qr.svg?data=…` (또는 `?d=…`) | 로컬 QR SVG (최대 106바이트) |
| `GET /api/fourk` | 4K 집계 JSON (원문 미포함) |
| `GET /api/edition-status` | 스냅샷 주차·실시간 확인·4K 요약·숨은 사실·갱신 정책 |
| `GET /api/cron/weekly-edition` | Vercel Cron 진입점 |
| `GET /healthz` | 버전 8.2.0 · 주차 · 4K totals · facts |
| `GET /sitemap.xml`, `/robots.txt` | 검색엔진 |

호출 한도: 대회 기간 분당 30 / 하루 1,000 / 한 달 10,000.
`genrank/edition_builder.py`(CLI `scripts/fetch_edition.py`·`/api/cron/weekly-edition` 공용)는 호출 사이 2.15초를 쉬어
분당 한도 아래로 머물며, 429를 만나면 `Retry-After`만큼 기다립니다.
