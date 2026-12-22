# 쓴 GenRank.com API v2 경로 메모

Base: `https://www.genrank.com/api/v2` · 모두 `GET` · 헤더 `Authorization: Bearer $GENRANK_API_KEY` · 쿼리 `language=ko`
문서: https://www.genrank.com/api/v2/docs.md · https://www.genrank.com/data/api

| 경로 | 파라미터 | 이 앱에서 쓰는 곳 |
|---|---|---|
| `/models` | — | AI 서비스 6곳 이름·가중치 (`edition.models`) |
| `/runs` | — | 최신 완료 주차 확인 (`/api/edition-status`) |
| `/entities/{slug}/overview` | slug: `넷플릭스`, `유튜브-프리미엄`, `tving`, `쿠팡플레이`, `디즈니`, `wavve`, `왓챠`, `melon`, `지니뮤직`, `spotify-2`, `youtube-music-2`, `쿠팡-와우`, `네이버-플러스`, `밀리의-서재`, `chatgpt-plus-2`, `claude-pro-2` + 본체 `chatgpt-2`, `claude-2` | 구독 상세: 카테고리 순위, 질문별 모델 셀, 함께 언급, 인용 출처, 4주 추이, 설명 |
| `/categories/{key}/rankings` | `limit=50` | 순위·이전 주 순위(`previous_rank`) → ▲▼ |
| `/categories/{key}/matrix` | `limit=50`, `pin=<entity id>` (최대 5, 50위 밖 구독 포함) | AI별 `mentions/trials`(4주) → 언급률·“AI 6곳 중 N곳” |
| `/categories/{key}/questions` | `limit=50` | 활성 질문 목록(질문 페이지 29개) |
| `/categories/{key}/citations` | `limit=10`, `urls=0` | 카테고리 자주 인용된 출처 |
| `/questions/{slug}/results` | 29개 활성 질문 | AI 6곳 응답 원문 앞부분·추천 순서·인용·구독별 4주 셀 |

카테고리 key (5): `software-entertainment-videostreaming`, `software-entertainment-musicstreaming`,
`services-subscription`, `content-online`, `software-ai-assistants`.

공개 페이지 주소 (화면에서 링크):
- 카테고리 `https://www.genrank.com/ko-kr/c/{key}`
- 브랜드 `https://www.genrank.com/ko-kr/e/{slug}` (slug는 URL 인코딩)
- 질문 `https://www.genrank.com/ko-kr/q/{slug}`

호출 한도: 대회 기간 분당 30 / 하루 1,000 / 한 달 10,000 (일요일 분당 10·하루 100).
`genrank/edition_builder.py`(CLI `scripts/fetch_edition.py`·`/api/cron/weekly-edition` 공용)는 호출 사이 2.15초를 쉬어
분당 한도 아래로 머물며, 429를 만나면 `Retry-After`만큼 기다립니다.
한 번 받은 응답은 `work/2026-12-21-genrank/tmp/api_raw/`(개발 작업 폴더, 저장소 밖)에 원본으로 캐시해 재가공합니다.

## 주간 자동 갱신
- `vercel.json` `crons`: `GET /api/cron/weekly-edition`를 `0 19 * * *`(UTC) = 매일 04:00 KST에 호출.
- 먼저 `GET /runs`로 최신 완료 주를 보고, 저장 스냅샷보다 새 주면 위 8경로를 다시 받아
  캐시 폴더의 `edition.json`에 저장하고 그 요청부터 새 주로 서빙한다(`genrank/weekly.py`).
- `CRON_SECRET`이 있으면 `Authorization: Bearer <CRON_SECRET>` 필수.

## v5 앱 라우트 (추가)
| 경로 | 설명 |
|---|---|
| `GET /` (`?go=1&need=…&ads=1&nocon=1&vip=1&day=25`) | 번들 재조합 홈. need 반복(또는 쉼표), `ads`=광고형 허용, `nocon`=12개월 약정 제외, `vip`=LG U+ VIP, `day`=결제일 |
| `GET /bundle.svg` (같은 쿼리) | 번들 영수증 SVG(600×860) 내려받기 |
| `GET /bundle.ics` (같은 쿼리) | 해지 D-day 캘린더(.ics): 번들 가입 2일 전 밤 10시 · 해지 실행 결제 전날 밤 10시 |
| `GET /api/edition-status` | `last_checked`(실시간 확인 시각) · `cron_last_checked` · `latest_api_week` · `stale` |
| `GET /api/cron/weekly-edition` | Vercel Cron 주간 확인 · 캐시 폴더 `cron_status.json`에 마지막 확인 기록 |

## v5 외부 요금 데이터 (`genrank/bundles.py`)
- `SERVICES` 20종 · `OPTIONS` 47개(단품 26 + 공식 번들 21) · `FRICTION` 26종 · `SOURCES` 15곳(2026-12-22 확인).
- `solve(needs, ads_allowed, allow_contract, uplus_vip)` — 정확 set-cover(메모이제이션 DP · 배타 그룹 `naver-digital`).
- `ai_first(edition, needs)` — GenRank 카테고리 1위 브랜드 매핑 + API 스냅샷 순위·언급률.
- `cross_findings(edition)` — `questions.responses[].entities`에서 번들·통신사 엔티티를 세어 공식 요금표와 대조.
