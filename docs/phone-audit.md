# 화면 실측표 (phone audit)

- 실행: `python3 scripts/phone_audit.py` (Playwright Chromium · 2026-12-23 15:57 KST)
- 화면 5개(홈, 결과 폰, 결과 TV, 주간, 빈 결과) × 폭 360·390·430·1280
- 통과 기준: 가로 넘침 0px · 최소 글자 11px 이상 · 최소 버튼 높이 44px 이상 · 콘솔·네트워크 오류 0건
- 결과: **통과** (20개 측정)

| 화면 | 폭 | 가로 넘침 px | 최소 글자 px | 최소 버튼 높이 px | 첫 버튼 바닥 y | 스크린샷 경로 |
|---|---|---|---|---|---|---|
| 홈 | 360 | 0 | 12 | 56 | 529.8 | `docs/screenshots/phone-audit/home-360.png` |
| 홈 | 390 | 0 | 12 | 56 | 527.8 | `docs/screenshots/phone-audit/home-390.png` |
| 홈 | 430 | 0 | 12 | 56 | 550.3 | `docs/screenshots/phone-audit/home-430.png` |
| 홈 | 1280 | 0 | 12 | 56 | 753.2 | `docs/screenshots/phone-audit/home-1280.png` |
| 결과 폰 | 360 | 0 | 12 | 56 | 1049.2 | `docs/screenshots/phone-audit/result-phone-360.png` |
| 결과 폰 | 390 | 0 | 12 | 56 | 1061 | `docs/screenshots/phone-audit/result-phone-390.png` |
| 결과 폰 | 430 | 0 | 12 | 56 | 982.6 | `docs/screenshots/phone-audit/result-phone-430.png` |
| 결과 폰 | 1280 | 0 | 12 | 56 | 785.1 | `docs/screenshots/phone-audit/result-phone-1280.png` |
| 결과 TV | 360 | 0 | 12 | 56 | 1072.4 | `docs/screenshots/phone-audit/result-tv-360.png` |
| 결과 TV | 390 | 0 | 12 | 56 | 1084.3 | `docs/screenshots/phone-audit/result-tv-390.png` |
| 결과 TV | 430 | 0 | 12 | 56 | 1005.8 | `docs/screenshots/phone-audit/result-tv-430.png` |
| 결과 TV | 1280 | 0 | 12 | 56 | 808.4 | `docs/screenshots/phone-audit/result-tv-1280.png` |
| 주간 | 360 | 0 | 12 | — | — | `docs/screenshots/phone-audit/weekly-360.png` |
| 주간 | 390 | 0 | 12 | — | — | `docs/screenshots/phone-audit/weekly-390.png` |
| 주간 | 430 | 0 | 12 | — | — | `docs/screenshots/phone-audit/weekly-430.png` |
| 주간 | 1280 | 0 | 12 | — | — | `docs/screenshots/phone-audit/weekly-1280.png` |
| 빈 결과 | 360 | 0 | 12 | 56 | 702 | `docs/screenshots/phone-audit/empty-360.png` |
| 빈 결과 | 390 | 0 | 12 | 56 | 700 | `docs/screenshots/phone-audit/empty-390.png` |
| 빈 결과 | 430 | 0 | 12 | 56 | 700.9 | `docs/screenshots/phone-audit/empty-430.png` |
| 빈 결과 | 1280 | 0 | 12 | 56 | 881.1 | `docs/screenshots/phone-audit/empty-1280.png` |

## 메모

- 최소 글자: 12px(`b`), 12px(`p.footer-fine`), 12px(`p.state-kicker`) — 12px 이상입니다.
- 최소 버튼: 56px(`act:스탠다드로 낮추기 ↗`), 56px(`v8-ans-a:A가 4K`) — 답 버튼·실행 버튼 모두 56px 규칙 (주간은 버튼이 없어 —).
- 첫 버튼 바닥 y: 홈 390×844 기준 527.8px — 첫 화면 안에 들어옵니다.
- 콘솔·네트워크 오류: 0건

README용 대표 스크린샷 3장: `docs/screenshots/v82-mobile-home.png` · `docs/screenshots/v82-mobile-result.png` · `docs/screenshots/v82-desktop-result.png`
