# 보이는 만큼만

**AI가 권한 4K 요금제, 이 화면에서 4K가 실제로 보이는지 다섯 판으로 맞혀 보고 4K 웃돈을 낼지 정하는 도구.**

GenRank.com 영상 스트리밍 질문 7개 × 최근 9주 AI 답변 462편에서 AI가 4K를 이유로 든 서비스 7곳과 공식 요금표의 4K 웃돈(월 최대 15,000원 · 한 해 180,000원)을 뽑고, 직접 촬영한 사진 5장으로 만든 화질 시험지를 이 화면의 화소에서 맞혀 보게 합니다. 결과 화면은 서버가 그린 HTML 그대로 — 스탠다드로 낮추는 공식 3단계 경로, 결제 전날 밤 10시 `.ics`, 가족에게 보내기(`sms:`), 결과 그림 SVG, TV에서 이어 풀기 QR, 내가 내는 4K 요금제 재계산이 모두 실제 `<a>`·`<form>` 입니다.

| 모바일 홈 (390×844) | 모바일 결과 (390×844) | 데스크톱 결과 (1280×800) |
|---|---|---|
| ![모바일 홈](docs/screenshots/v82-mobile-home.png) | ![모바일 결과](docs/screenshots/v82-mobile-result.png) | ![데스크톱 결과](docs/screenshots/v82-desktop-result.png) |

## 써 보는 주소

- 첫 화면(다섯 판): <https://nae-gudok-jeomgeom.vercel.app/>
- 결과 예시(폰 1179×2556 · 5판 중 2판): <https://nae-gudok-jeomgeom.vercel.app/r/2-1179x2556>
- 숨은 사실 #3(고객센터는 휴대폰 4K 불가라 적었는데): <https://nae-gudok-jeomgeom.vercel.app/facts/3>

그 밖에: `/r/4-3840x2160`(TV 결과) · `/facts/1`~`/facts/5` · `/s/`·`/s/netflix/` … 서비스 7곳 · `/how/` 방법·출처·화면 실측표 · `/weekly/` 주간 4K 기록 · `/ics/netflix?day=25` · `/r/2-1179x2556/card.svg` · `/api/fourk` · `/api/edition-status` · `/healthz`

## 1. 실행 기능 — 결과 화면의 여섯 가지

| 화면 문구 | 주소 | 코드 위치(파일:함수) | 테스트 |
|---|---|---|---|
| “스탠다드로 낮추기” — 웃돈 붙는 4곳의 공식 멤버십 변경 URL + 3단계 경로(①②③) | `/r/<score>-<w>x<h>` 서비스 카드 | `templates/result_v8.html` · `data/official.json`(`change_url`·`change_steps`) · `genrank/facts.py:service_official_rows` | `tests/test_result_routes.py::test_feature1_lower_to_standard_official_urls_and_3_steps` |
| “결제 전날 밤 .ics” — 결제일 전날 22:00 KST 월간 반복 알림(`text/calendar`) | `GET /ics/<service>?day=25` (키·한글 이름 둘 다) | `genrank/official.py:build_service_ics` · `app.py:ics_service` | `tests/test_result_routes.py::test_feature2_ics_link_and_calendar_response` · `::test_ics_service_by_korean_name_and_unknown` |
| “가족에게 보내기” — `sms:?&body=…`로 5판 성적·화면 화소·같은 문제 링크를 문자에 담아 | `/r/<score>-<w>x<h>` | `app.py:result`(`sms_href`) · `templates/result_v8.html` | `tests/test_result_routes.py::test_feature3_sms_link` |
| “결과 그림 저장 (SVG)” — 서버가 그린 1200×630 결과 그림 | `GET /r/<score>-<w>x<h>/card.svg` (`image/svg+xml`) | `app.py:result_card` · `app.py:result_card_svg` | `tests/test_result_routes.py::test_feature4_card_svg` |
| “TV에서 이어 풀기” — 같은 시드(`?k=…`)를 담은 로컬 QR과 주소 글자 | `GET /qr.svg?data=…` (최대 106바이트, 외부 호출 없음) | `genrank/qr.py:qr_svg` · `app.py:qr_svg_route` · `static/fourk.js` | `tests/test_result_routes.py::test_feature5_tv_qr` · `tests/test_v8.py::test_qr_accepts_data_and_d` |
| “내가 내는 4K 요금제” — 체크박스 GET 폼 → `?mine=`으로 서버가 4K 웃돈 합계·한 해·절약액을 다시 계산 | `GET /r/<score>-<w>x<h>?mine=netflix,disney` | `app.py:_parse_mine` · `app.py:result` · `templates/result_v8.html` | `tests/test_result_routes.py::test_feature6_mine_form_and_server_recalculation` |

첫 화면은 문제 사진을 `<img width="1280" height="720" alt="…">`로 먼저 서버 렌더하고, 스크립트가 로드되면 캔버스(`CSS 크기 × devicePixelRatio` 1:1 가운데 크롭)로 향상합니다(`templates/home_v8.html` · `static/fourk.js` · 테스트 `tests/test_v8.py::test_home_first_screen_ssr_img_and_controls` · `tests/test_design_rules.py::test_home_template_ssr_img_and_canvas`).

## 2. 찾은 사실 — 462편 원문 × 7곳 공식 고객센터 대조

| 화면 문구 | 주소 | 코드 위치(파일:함수) | 테스트 |
|---|---|---|---|
| “462편 가운데 '무엇으로 보시나요?'라고 되물은 답은 **11편**입니다.” | `/facts/1` | `genrank/facts.py:asks_viewing_device` · `scripts/build_facts.py` · `data/facts.json` | `tests/test_app.py::test_facts_measured_values` · `::test_fact1_and_fact5_evidence_lists` |
| “AI가 4K로 꼽은 7곳 중 **3곳**은 4K에 웃돈이 없습니다. 웃돈이 붙는 **4곳**을 다 따르면 화질 값만 한 해 **180,000원**입니다.” | `/facts/2` | `genrank/fourk.py:FOURK_PRICES` · `genrank/facts.py:build_facts_from_raw` | `tests/test_app.py::test_facts_measured_values` · `::test_fact4_and_fact2` |
| “7곳의 고객센터를 다 읽었습니다. **3곳**은 휴대폰에서 4K가 나오지 않는다고 적어 두었고, 그 서비스를 4K로 권한 답 **34편** 중 이를 말한 답은 **0편**입니다.” | `/facts/3` (홈에 한 줄) | `genrank/facts.py:mentions_phone_4k_limit` · `data/official.json` · `app.py:fact_detail` | `tests/test_app.py::test_fact3_shows_official_quotes_and_contradiction` |
| “12월 20일 주에 넷플릭스 · 쿠팡플레이가 4K 문장에서 빠졌습니다. 9주 내내 남은 서비스는 **0곳**입니다.” | `/facts/4` | `genrank/fourk.py:analyze_week`·`_aggregate` · `data/fourk.json:week_stats` | `tests/test_v8.py::test_fourk_weekly` · `tests/test_app.py::test_fact4_and_fact2` |
| “AI가 적은 화질·동시 접속 수가 공식 요금표와 다른 건 **6건**입니다.” | `/facts/5` | `data/official.json:mismatches` · `genrank/facts.py:build_facts_from_raw` | `tests/test_app.py::test_fact1_and_fact5_evidence_lists` |

모든 사실 문장의 `<li>`에는 `https://www.genrank.com/ko-kr/q/{슬러그}` 질문 원문 링크가 들어가고(`tests/test_app.py::test_facts_pages_render_with_evidence_and_links`), 서비스 카드도 7곳 모두 같은 링크를 가집니다(`tests/test_result_routes.py::test_service_cards_each_have_genrank_link`). 7곳 공식 페이지의 URL·인용문·확인일(2026-12-23)은 `data/official.json`과 `/facts/3`·`/how/`에 그대로 있습니다.

## 3. 오류 · 빈 · 느린 상태

| 화면 문구 | 주소 | 코드 위치(파일:함수) | 테스트 |
|---|---|---|---|
| “GenRank.com API 응답이 오지 않고 있습니다 — 저장된 스냅샷으로 계속” (주황 테두리 배너) | `/?demo=error` | `app.py:home`(`demo`) · `templates/home_v8.html` | `tests/test_v8.py::test_home_demo_states` |
| “아직 이번 주 측정이 올라오지 않았습니다” | `/?demo=empty` | `app.py:home` · `templates/home_v8.html` | `tests/test_v8.py::test_home_demo_states` |
| “불러오는 중… 6초가 넘으면 저장된 스냅샷으로 계속 보여 드립니다” | `/?demo=loading` · 첫 화면 `#live-status` | `app.py:home` · `static/fourk.js`(6초 AbortController) | `tests/test_v8.py::test_home_demo_states` |
| “지금 4K 측정값을 읽지 못했습니다” (스냅샷 자체가 빈 경우) | `/` | `app.py:home` · `app.py:load_fourk` | `tests/test_v8.py::test_home_fatal_error_state` |
| “아직 이 화면의 측정 결과를 만들 수 없습니다” | `/r/<score>-<w>x<h>` (서비스 0곳) | `app.py:result` · `templates/result_v8.html` | `tests/test_result_routes.py::test_result_empty_state` |
| “404 — 페이지를 찾지 못했습니다 / 주소가 조금 다릅니다” | 없는 주소 전부 | `app.py:not_found` · `templates/404.html` | `tests/test_v8.py::test_404_page` · `::test_legacy_routes_removed` |
| “500 — 화면을 만드는 중 문제가 생겼습니다” | 서버 오류 | `app.py:server_error` · `templates/error.html` | `tests/test_v8.py::test_404_page` |

## 4. 주간 갱신 — 되는 것과 안 되는 것

| 화면 문구 | 주소 | 코드 위치(파일:함수) | 테스트 |
|---|---|---|---|
| “이번 주 AI가 새로 4K를 내세운 서비스” — 측정 주 2026-12-20, 새로 **애플 TV+ · 웨이브 · 티빙**, 빠짐 **넷플릭스 · 쿠팡플레이** | `/weekly/` · `/r/*` 아래 표 | `app.py:weekly` · `app.py:_parse_week_rows` · `genrank/fourk.py:build_fourk` | `tests/test_app.py::test_weekly_page` · `tests/test_result_routes.py::test_result_themes_and_weekly_block` |
| “9주 기록 — 영상 스트리밍 질문 7개 × AI 6곳” 표 + 서비스별 4K 문장 남은 주 수 | `/weekly/` · `/api/fourk` | `genrank/fourk.py:analyze_week`·`_aggregate` · `app.py:api_fourk` | `tests/test_v8.py::test_fourk_totals` · `::test_fourk_services_order_and_diff` · `::test_api_fourk` |
| “갱신 상태 — 정직하게 적습니다” — Vercel Cron `0 19 * * *`(UTC)=04:00 KST, 마지막 확인 시각, 실시간 최신 주 | `/weekly/` · `/how/` · `/api/edition-status` | `app.py:weekly` · `app.py:edition_status` · `genrank/weekly.py:refresh_if_newer` | `tests/test_v8.py::test_edition_status` |
| Cron 진입점 — 새 주면 인스턴스 메모리·`/tmp` 캐시만 갱신하고 한계를 응답에 명시 | `GET /api/cron/weekly-edition` | `app.py:cron_weekly_edition` · `genrank/fourk.py:append_latest_week` · `vercel.json`(`crons`) | `tests/test_v8.py::test_cron_endpoint_explains_limits_without_key` |
| 영구 반영 경로 — GitHub Actions 예시(매일 04:00 KST)가 `build_fourk.py`·`build_facts.py` 실행 후 `data/*.json` 커밋 | `docs/weekly.yml.example` (`.github/workflows/`에는 아직 없음) | `scripts/build_fourk.py` · `scripts/build_facts.py` | `tests/test_app.py::test_how_page_has_questions_table_and_honest_limits` |

**솔직한 한계 세 가지.** (1) Vercel 함수 파일시스템은 `/tmp`만 쓸 수 있고 인스턴스·배포 사이에 남지 않으므로, Vercel Cron(`0 19 * * *`)은 그 인스턴스의 메모리·`/tmp` 캐시만 갱신합니다 — `data/fourk.json`을 영구히 바꾸지 못합니다. (2) 이 저장소를 push하는 GitHub App 토큰에 `workflows` 권한이 없어 `.github/workflows/weekly.yml`을 `main`에 올릴 수 없었고, 대신 `docs/weekly.yml.example`로 남겼습니다. 그 워크플로는 원문 7질문 × 9주 JSON 폴더(`--raw-dir`)를 아티팩트·캐시로 공급받아야 돌며, 그 공급 없이 그대로 돌면 실패합니다. (3) `data/official.json`의 공식 고객센터 인용은 자동 수집하지 않습니다 — 사람이 직접 읽고 확인일(2026-12-23)과 함께 갱신합니다.

## 실행 · 테스트 방법 (Quick Start)

```bash
pip install -r requirements.txt && python3 -m pytest -q          # 57 passed
LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/phone_audit.py   # 화면 실측표 → docs/phone-audit.md
python3 app.py                                                   # http://127.0.0.1:5000 (또는 python3 scripts/deploy_vercel.py 로 프로덕션 배포)
```

- 테스트: `tests/test_v8.py`(집계·5판·첫 화면 SSR·상태·API) · `tests/test_result_routes.py`(결과 6기능·`/ics`·SVG·`?mine=`) · `tests/test_design_rules.py`(CSS `gradient(` 0 · `box-shadow` 0 · 템플릿 이모지 0 · `aspect-ratio: 16 / 9` · `min-height: 56px` · `@media` 360·720·1024 · `orientation: landscape`) · `tests/test_app.py`(숨은 사실·서비스·질문·메타 고유성·키 비노출)
- 화면 실측: `docs/phone-audit.md` — 화면 5개(홈·결과 폰·결과 TV·주간·빈 결과) × 폭 360·390·430·1280 = 20행, 가로 넘침 0px · 최소 글자 12px · 최소 버튼 56px(주간은 버튼 없음) · 콘솔·네트워크 오류 0건
- 다시 만들기: `python3 scripts/build_fourk.py --raw-dir …` · `python3 scripts/build_facts.py --raw-dir …` · `python3 scripts/build_scenes.py`(사진 5장) · `python3 scripts/make_og_v82.py`(OG 이미지)

## 출처와 한계

- **해상도만 시험합니다.** 같은 장면을 3840×2160(4K)과 1920×1080(1080p)으로 만들어 이 화면의 화소(`CSS 크기 × devicePixelRatio`)에서 1:1로 맞혀 보는 것입니다. **HDR·비트레이트(압축)·오디오·동시 접속 수·화면 크기·시청 거리는 이 시험에 넣지 않았습니다** — 요금제의 별도 가치입니다. 4K 요금제가 낭비라고 말하지 않습니다. 큰 화면(TV·모니터)에서는 4K가 구별될 수 있고, 4K TV(3840×2160)는 “4K 화소를 받을 수 있음”으로 판정합니다.
- **사진 원본 해상도 한계.** 문제 사진 5장은 만든 사람이 직접 찍은 휴대폰 사진 3장(1536×2048 JPEG)을 16:9로 잘라 3840×2160으로 리샘플링한 것입니다(`scripts/build_scenes.py`). 원본이 1536×2048이므로 4K 장면의 실제 디테일은 원본 사진 수준입니다. EXIF·메타데이터는 지웠고(`getexif()` 0 확인), 사람 얼굴이 보이는 사진 2장은 쓰지 않았으며, 순천역 간판 장면은 하단 주차 차량·번호판 영역을 잘라내고 상단만 썼습니다. 자세한 크롭은 `CREDITS.md`.
- **숫자의 성격.** 462편·60편(4K 언급)·52편(장점 서술)·10편(기기 조건)은 GenRank.com API v2 `/questions/{slug}/results`의 `response_text` 원문에서 규칙으로 센 값입니다(추출 규칙은 `genrank/fourk.py`). 4K 웃돈은 공식 요금표의 가장 낮은 4K 요금제 − 그 아래 요금제(2026-12-22 확인, `genrank/fourk.py:FOURK_PRICES`)입니다. AI 추천 지수는 AI 답변 언급 기준이며 제품 품질·판매 순위가 아닙니다.
- **공식 인용.** 7곳 공식 고객센터·요금 페이지의 인용문·URL·확인일(2026-12-23)은 `data/official.json`에 있고 `/facts/3`·`/how/`에서 그대로 보입니다. 해지·변경 경로는 공식 안내 기준이며 실제 화면은 바뀔 수 있습니다. 숨은 사실 #5의 “다른 값 6건”은 서비스·요금제 이름을 붙여 최대 화질·동시 접속 수를 적은 AI 문장만 골라 공식 표와 대조한 결과입니다(인용 출처 `[1]` 문구와 일반 표현은 제외).
- **개인정보.** 로그인·입력 없음. “내가 내는 4K 요금제”는 주소의 `?mine=` 파라미터로만 다루고 서버에 저장하지 않습니다. QR은 이 서버에서 로컬 생성합니다. API 키는 서버 환경변수(`GENRANK_API_KEY`)에서만 읽고 화면에 내보내지 않습니다(`tests/test_app.py::test_api_key_never_appears_in_pages`).

## 쓴 도구

- **GenRank.com API v2** — `/questions/{slug}/results`, `/runs`, `/models`, `/categories/*`, `/entities/*/overview` (경로 표는 `docs/API_PATHS.md`)
- **Python 3.12 · Flask 3.1 · requests** — 서버 렌더링 HTML (`app.py`, `genrank/`)
- **Playwright (Chromium)** — `scripts/phone_audit.py` 화면 실측 20회 · 스크린샷 · `docs/phone-audit.md`
- **Pillow** — 문제 사진 크롭·리샘플링(`scripts/build_scenes.py`) · OG 이미지(`scripts/make_og_v82.py`)
- **바닐라 JS** — `static/fourk.js` (캔버스 향상 · 다섯 판 · 상태 확인)
- **순수 파이썬 QR** — `genrank/qr.py` (ISO/IEC 18004 바이트 모드 · EC L)
- **Vercel** — 프로덕션 배포(`scripts/deploy_vercel.py`) · Cron `0 19 * * *`
- **HTML·CSS(인라인)** — `static/css/app.css` (종이 `#F3EEE4` · 먹 `#1A1714` 15.44:1 · 주홍 `#BD3418` 4.95:1 · 그라데이션·그림자·이모지 없음)
