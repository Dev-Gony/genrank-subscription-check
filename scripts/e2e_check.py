#!/usr/bin/env python3
"""브라우저에서 실제 동작(결정·계산·캘린더·결정 카드·저장)을 확인하는 E2E 점검.

  LD_LIBRARY_PATH=/workspace/.libs/root/usr/lib/x86_64-linux-gnu python3 scripts/e2e_check.py http://127.0.0.1:5055
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5055"
OUT = Path("screenshots")
OUT.mkdir(exist_ok=True)


def main() -> None:
    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                  locale="ko-KR", accept_downloads=True, device_scale_factor=2)
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        page.goto(BASE + "/", wait_until="networkidle")
        results["rows"] = page.locator("#due-list .due-row").count()
        results["ledger_total_0"] = page.locator("#ledger-total").inner_text()
        results["callout_0"] = page.locator("#tonight-callout").inner_text()[:120]

        # 1) 첫 구독 해지
        page.locator('#due-list .due-row[data-id="netflix"] button[data-v="cancel"]').click()
        page.wait_for_timeout(150)
        results["ledger_saved_after_cancel"] = page.locator("#ledger-saved").inner_text()
        results["netflix_pressed"] = page.locator('#due-list .due-row[data-id="netflix"] button[data-v="cancel"]').get_attribute("aria-pressed")
        results["url_has_p"] = "p=" in page.url

        # 2) 유튜브 프리미엄 갈아타기 → 대상 선택
        page.locator('#due-list .due-row[data-id="youtube-premium"] button[data-v="swap"]').click()
        page.wait_for_timeout(150)
        results["swap_select_count"] = page.locator('#due-list .due-row[data-id="youtube-premium"] select[data-act="target"] option').count()
        results["ledger_saved_after_swap"] = page.locator("#ledger-saved").inner_text()

        # 3) 결제일 변경 → D-day
        page.locator('#plan-editor select[data-id="chatgpt-plus"]').select_option("21")
        page.wait_for_timeout(150)
        results["chatgpt_dday"] = page.locator('#due-list .due-row[data-id="chatgpt-plus"] .dday').inner_text()

        # 4) 요금 변경 → 합계
        price = page.locator('#plan-editor input[data-id="melon"]')
        price.fill("10000")
        page.wait_for_timeout(150)
        results["ledger_total_after_price"] = page.locator("#ledger-total").inner_text()
        results["melon_due_amount"] = page.locator('#due-list .due-row[data-id="melon"] .due-amount').inner_text()

        # 5) 프리셋 추가(스포티파이) → 새로 그려짐
        page.locator("#picker summary").click()
        with page.expect_navigation(wait_until="networkidle"):
            page.locator('#picker input[data-key="spotify"]').check()
        page.wait_for_timeout(200)
        results["rows_after_add"] = page.locator("#due-list .due-row").count()
        results["overlap_titles"] = page.locator("#overlaps .overlap-title").all_inner_texts()

        # 6) 직접 입력 구독 추가
        page.wait_for_timeout(300)
        if not page.locator("#custom-form").is_visible():
            page.locator("#picker summary").click()
        page.wait_for_timeout(200)
        page.locator('#custom-form input[name="name"]').scroll_into_view_if_needed()
        page.locator('#custom-form input[name="name"]').fill("클래스101")
        page.locator('#custom-form input[name="price"]').fill("9900")
        page.locator('#custom-form select[name="day"]').select_option("24")
        with page.expect_navigation(wait_until="networkidle"):
            page.locator('#custom-form button[type="submit"]').click()
        page.wait_for_timeout(200)
        results["rows_after_custom"] = page.locator("#due-list .due-row").count()
        results["custom_present"] = "클래스101" in page.locator("#due-list").inner_text()

        # 7) 체크리스트
        page.locator('#checklist-list input[data-key="statement"]').check()
        results["check_progress"] = page.locator("#check-progress").inner_text()

        # 8) .ics 내려받기
        ics_href = page.locator("#ics-link").get_attribute("href")
        resp = page.request.get(BASE + ics_href)
        body = resp.text()
        results["ics_status"] = resp.status
        results["ics_events"] = body.count("BEGIN:VEVENT")
        results["ics_has_netflix"] = "넷플릭스" in body
        results["ics_alarm_2h"] = "TRIGGER:-PT2H" in body

        # 9) 결정 카드 PNG
        page.locator("#card-btn").click()
        page.wait_for_selector("#card-preview:not([hidden])", timeout=8000)
        page.wait_for_timeout(500)
        results["card_status"] = page.locator("#action-status").inner_text()
        img_src = page.locator("#card-preview img").get_attribute("src")
        results["card_preview_src"] = (img_src or "")[:30]
        page.locator("#checklist").scroll_into_view_if_needed()
        page.screenshot(path=str(OUT / "e2e-card-state.png"), full_page=False)

        # 10) 저장 유지: 새로고침 후에도 같은 상태
        print("URL before reload:", page.url[:160])
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(400)
        print("URL after reload:", page.url[:160], "| title:", page.title())
        results["rows_after_reload"] = page.locator("#due-list .due-row").count()
        results["ledger_after_reload"] = page.locator("#ledger-total").inner_text()
        results["netflix_still_cancel"] = page.locator('#due-list .due-row[data-id="netflix"] button[data-v="cancel"]').get_attribute("aria-pressed")

        # 11) 구독 상세로 이동 (구독표 유지)
        page.locator('#due-list .due-row[data-id="netflix"] a.due-name').click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(200)
        results["sub_url"] = page.url.split("?")[0]
        results["sub_line"] = page.locator("#mysub-panel").inner_text()[:150].replace("\n", " | ")
        with page.expect_navigation(wait_until="networkidle"):
            page.locator('#mysub button[data-v="keep"]').click()
        page.wait_for_timeout(200)
        results["sub_after_keep_pressed"] = page.locator('#mysub button[data-v="keep"]').get_attribute("aria-pressed")
        page.locator('#mysub textarea[data-act="note"]').fill("1월에 볼 게 없으면 해지")
        page.wait_for_timeout(150)
        page.locator("#mysub h2").click()
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(200)
        results["note_persisted"] = page.locator('#mysub textarea[data-act="note"]').input_value()

        # 12) 가로 넘침 검사 (모바일)
        overflow = {}
        for path in ["/", "/s/netflix/", "/s/chatgpt-plus/", "/c/software-entertainment-videostreaming/", "/q/video-streaming-apps-ko/", "/how/", "/s/", "/c/"]:
            page.goto(BASE + path, wait_until="networkidle")
            overflow[path] = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
        results["overflow"] = overflow
        results["console_errors"] = errors
        ctx.close()
        browser.close()
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
