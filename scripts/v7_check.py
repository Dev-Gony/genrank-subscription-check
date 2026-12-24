#!/usr/bin/env python3
"""v7 「다녀왔습니다」 화면·상호작용 실측 — Playwright(Chromium) 390×844 · 1280×800.

  LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/v7_check.py

결과:
  screenshots/v7_report.json
  evidence/v7_*.png  (work/2026-12-21-genrank/evidence)
  static/img/shots/v7-mobile-home.png · v7-desktop-home.png
"""
from __future__ import annotations

import json
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from app import create_app  # noqa: E402
from genrank.config import Settings  # noqa: E402
from genrank import homework as HW  # noqa: E402

OUT = ROOT / "screenshots"
SHOTS = ROOT / "static" / "img" / "shots"
EVID = ROOT.parent / "evidence"
OUT.mkdir(exist_ok=True)
EVID.mkdir(exist_ok=True, parents=True)
SHOTS.mkdir(exist_ok=True, parents=True)

PAGES = [
    ("home", "/"),
    ("home-mine", "/?go=1&need=coupang-wow&need=naver-membership&need=netflix&day=25"),
    ("cards", "/cards/"),
    ("cards-diff", "/cards/?kind=diff"),
    ("weekly", "/weekly/"),
    ("demo-error", "/?demo=error"),
    ("demo-empty", "/?demo=empty"),
    ("demo-loading", "/?demo=loading"),
]


def measure(page) -> dict:
    return page.evaluate(
        """() => {
          const q = (s) => document.querySelector(s);
          const rect = (sel) => { const el = q(sel); if (!el) return null; const r = el.getBoundingClientRect();
            return {x: Math.round(r.x), y: Math.round(r.y + window.scrollY), w: Math.round(r.width), h: Math.round(r.height),
                    bottom: Math.round(r.bottom + window.scrollY)}; };
          const cs = (el) => el ? getComputedStyle(el) : null;
          const h1 = q('h1');
          const body = cs(document.body);
          const chips = Array.from(document.querySelectorAll('.chip')).map(el => Math.round(el.getBoundingClientRect().height));
          const btns = Array.from(document.querySelectorAll('.btn')).map(el => Math.round(el.getBoundingClientRect().height));
          const heroBtns = ['#next-card', '#save-needs'].map(s => { const el = q(s); return el ? Math.round(el.getBoundingClientRect().height) : null; });
          return {
            scrollWidth: document.documentElement.scrollWidth,
            innerWidth: window.innerWidth,
            innerHeight: window.innerHeight,
            overflow: document.documentElement.scrollWidth - window.innerWidth,
            docHeight: document.documentElement.scrollHeight,
            bodyFontSize: body.fontSize, bodyLineHeight: body.lineHeight,
            h1FontSize: h1 ? cs(h1).fontSize : null, h1LineHeight: h1 ? cs(h1).lineHeight : null,
            h1Text: h1 ? h1.textContent.trim() : null,
            statsCount: document.querySelectorAll('.v7-stats > div').length,
            quoteFont: q('#deck-quote') ? cs(q('#deck-quote')).fontSize : null,
            stampFont: q('#deck-stamp .v7-stamp-head') ? cs(q('#deck-stamp .v7-stamp-head')).fontSize : null,
            stampRotate: q('#deck-stamp') ? cs(q('#deck-stamp')).transform : null,
            minChipH: chips.length ? Math.min(...chips) : null,
            minBtnH: btns.length ? Math.min(...btns) : null,
            heroBtnH: heroBtns,
            heroQuote: q('#deck-quote') ? q('#deck-quote').textContent.trim().slice(0, 80) : null,
            heroStamp: q('#deck-stamp') ? q('#deck-stamp').textContent.trim() : null,
            genrankLinks: document.querySelectorAll('a[href^="https://www.genrank.com"]').length,
            boxes: {
              masthead: rect('.masthead'), h1: rect('#v7-title'), stats: rect('.v7-stats'),
              deck: rect('#deck'), next: rect('#next-card'), save: rect('#save-needs'),
              mine: rect('#mine'),
            },
            deckInFirstScreen: (() => { const d = q('#deck'); const n = q('#next-card'); const s = q('#save-needs');
              if (!d || !n || !s) return null; const r = d.getBoundingClientRect(); const rb = Math.max(n.getBoundingClientRect().bottom, s.getBoundingClientRect().bottom);
              return {deckTop: Math.round(r.top), buttonsBottom: Math.round(rb), viewport: window.innerHeight, fits: rb <= window.innerHeight}; })(),
            hasTextarea: document.querySelectorAll('textarea').length,
            cardCount: document.querySelectorAll('.v7-mini, .v7-req-card').length,
          };
        }"""
    )


def main() -> None:
    settings = Settings(api_key="", api_base="https://www.genrank.com/api/v2", cache_dir=Path("/tmp/nae-gudok-v7-check"))
    flask_app = create_app(settings=settings)
    srv = make_server("127.0.0.1", 5079, flask_app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:5079"
    report: dict = {"pages": {}, "overflow": [], "console_errors": [], "measured": {}, "interactions": {}}
    hw = HW.build_homework(flask_app.config["EDITION_STORE"]["current"])
    hero = hw["hero"]
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            for vp_name, vp, is_mobile in (("desktop", {"width": 1280, "height": 800}, False),
                                            ("mobile", {"width": 390, "height": 844}, True)):
                ctx = browser.new_context(viewport=vp, device_scale_factor=2 if is_mobile else 1,
                                          is_mobile=is_mobile, has_touch=is_mobile, locale="ko-KR")
                page = ctx.new_page()
                errors: list[str] = []
                page.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
                for name, path in PAGES:
                    errors.clear()
                    page.goto(base + path, wait_until="networkidle")
                    page.wait_for_timeout(350)
                    ov = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
                    if ov["sw"] > ov["iw"] + 1:
                        report["overflow"].append(f"{vp_name}:{path} {ov}")
                    if name == "demo-loading":
                        page.wait_for_timeout(1200)
                    page.screenshot(path=str(OUT / f"v7-{vp_name}-{name}.png"), full_page=True)
                    report["pages"][f"{vp_name}:{path}"] = {"errors": list(errors), "overflow": ov}
                    if errors:
                        report["console_errors"].append({"page": f"{vp_name}:{path}", "errors": list(errors)})
                    if name == "home":
                        report["measured"][vp_name] = measure(page)
                        page.screenshot(path=str(EVID / f"v7_{vp_name}_home.png"))
                        page.screenshot(path=str(OUT / f"v7-{vp_name}-home-top.png"))
                        if vp_name == "mobile":
                            im = Image.open(OUT / "v7-mobile-home-top.png").convert("RGB")
                            im.save(SHOTS / "v7-mobile-home.png", optimize=True)
                        else:
                            im = Image.open(OUT / "v7-desktop-home-top.png").convert("RGB")
                            im.save(SHOTS / "v7-desktop-home.png", optimize=True)
                    if name == "home-mine":
                        page.locator("#mine").scroll_into_view_if_needed()
                        page.wait_for_timeout(200)
                        page.screenshot(path=str(EVID / f"v7_{vp_name}_mine.png"))
                    if name == "cards-diff" and vp_name == "mobile":
                        page.screenshot(path=str(EVID / "v7_mobile_cards_diff.png"))
                    if name == "weekly" and vp_name == "mobile":
                        page.screenshot(path=str(EVID / "v7_mobile_weekly.png"))
                ctx.close()

            # 카드 상세 캡처
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="ko-KR")
            page = ctx.new_page()
            page.goto(base + hero["card_url"], wait_until="networkidle")
            page.wait_for_timeout(300)
            page.screenshot(path=str(EVID / "v7_mobile_card.png"))
            report["measured"]["card"] = measure(page)
            ctx.close()

            # 상호작용 (모바일 390)
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR")
            try:
                ctx.grant_permissions(["clipboard-read", "clipboard-write"])
            except Exception:
                pass
            page = ctx.new_page()
            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_timeout(300)
            it: dict = {}
            it["initial_quote"] = page.locator("#deck-quote").inner_text()
            it["initial_stamp"] = page.locator("#deck-stamp").inner_text()
            it["initial_no"] = page.locator("#deck-no").inner_text()
            page.locator("#next-card").click()
            page.wait_for_timeout(200)
            it["after_next_quote"] = page.locator("#deck-quote").inner_text()
            it["after_next_stamp"] = page.locator("#deck-stamp").inner_text()
            it["after_next_no"] = page.locator("#deck-no").inner_text()
            it["quote_changed"] = it["initial_quote"] != it["after_next_quote"]

            # 내 구독 저장 → localStorage + 배지
            page.locator("#save-needs").click()
            page.wait_for_timeout(200)
            it["save_status"] = page.locator("#save-status").inner_text()
            it["localstorage"] = page.evaluate("() => localStorage.getItem('danyeowassseumnida-v7')")

            # 구독 고르기 → 제출 → 요약 + 공유 문장
            page.goto(base + "/?go=1&need=coupang-wow&need=naver-membership&day=25", wait_until="networkidle")
            page.wait_for_timeout(250)
            it["mine_summary"] = page.locator("#mine-result .v7-summary-big").inner_text() if page.locator("#mine-result").count() else None
            it["share_line"] = page.locator("#share-line").inner_text()
            it["ics_href"] = page.locator("#ics-link").get_attribute("href")
            page.locator("#copy-share").click()
            page.wait_for_timeout(250)
            it["copy_status"] = page.locator("#copy-status").inner_text()
            try:
                it["clipboard"] = page.evaluate("() => navigator.clipboard.readText()")
            except Exception as exc:
                it["clipboard"] = f"unread: {type(exc).__name__}"

            # 저장 후 주소 없는 재방문 → 자동 복원
            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_timeout(500)
            it["restored_url"] = page.url
            it["restored_summary"] = page.locator("#mine-result .v7-summary-big").inner_text() if page.locator("#mine-result").count() else None
            it["footer_status"] = page.locator("#edition-status").inner_text()
            report["interactions"] = it
            ctx.close()

            # v7.3 다녀오기 시계 — 「직접 다녀와 보기 →」 누름 → 숨김(visibilitychange) 2초 → 복귀 → '2초' 표시
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       is_mobile=True, has_touch=True, locale="ko-KR")
            try:
                ctx2.grant_permissions(["clipboard-read", "clipboard-write"])
            except Exception:
                pass
            page2 = ctx2.new_page()

            def _block_outside(route):
                if route.request.url.startswith(base):
                    route.continue_()
                else:
                    route.abort()

            ctx2.route("**/*", _block_outside)
            page2.goto(base + "/", wait_until="networkidle")
            page2.wait_for_timeout(300)
            t: dict = {}
            t["before_click_line"] = page2.locator("#trip-return-line").inner_text()
            t["count_before"] = page2.locator("#trip-count").inner_text()
            t["ai_sentence_value"] = page2.locator("#ai-sentence").input_value()
            # 1) 「직접 다녀와 보기 →」 누름 (새 탭으로 공식 페이지를 연다 — 바깥 요청은 막아 둔다)
            with ctx2.expect_page(timeout=8000) as newp:
                page2.locator("#deck-trip-go").click()
            out_page = newp.value
            try:
                out_page.wait_for_timeout(300)
            except Exception:
                pass
            t["trip_started"] = page2.evaluate("() => sessionStorage.getItem('danyeowassseumnida-v7-trip')")
            # 2) 숨김(visibilitychange) → 2초
            page2.evaluate("""() => { Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'hidden'}); document.dispatchEvent(new Event('visibilitychange')); }""")
            page2.wait_for_timeout(2000)
            # 3) 복귀(visibilitychange, visible)
            page2.evaluate("""() => { Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'visible'}); document.dispatchEvent(new Event('visibilitychange')); }""")
            page2.wait_for_timeout(200)
            t["after_return_line"] = page2.locator("#trip-return-line").inner_text()
            t["shows_2sec"] = "2초 만에 다녀오셨습니다" in t["after_return_line"]
            t["elapsed_attr"] = page2.locator("#trip-return").get_attribute("data-elapsed-seconds")
            try:
                out_page.close()
            except Exception:
                pass
            # 4) 판정 버튼 → localStorage 누적 + 카드 아래 줄 갱신
            page2.locator("#trip-same").click()
            page2.wait_for_timeout(200)
            t["verdict_status"] = page2.locator("#trip-verdict-status").inner_text()
            t["count_after"] = page2.locator("#trip-count").inner_text()
            t["trip_store"] = page2.evaluate("() => localStorage.getItem('danyeowassseumnida-v7-trips')")
            # 5) AI에게 돌려줄 문장 복사
            page2.locator("#copy-ai-sentence").click()
            page2.wait_for_timeout(250)
            t["ai_copy_status"] = page2.locator("#ai-copy-status").inner_text()
            try:
                t["ai_clipboard"] = page2.evaluate("() => navigator.clipboard.readText()")
            except Exception as exc:
                t["ai_clipboard"] = f"unread: {type(exc).__name__}"
            report["trip_clock"] = t
            page2.screenshot(path=str(EVID / "v73_trip_returned.png"), full_page=False)
            ctx2.unroute("**/*")
            ctx2.close()

            # 빈 결과 데모 스크린샷 (모바일)
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, locale="ko-KR")
            page = ctx.new_page()
            page.goto(base + "/?demo=error", wait_until="networkidle")
            page.wait_for_timeout(250)
            page.screenshot(path=str(EVID / "v7_mobile_demo_error.png"))
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    (OUT / "v7_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"overflow": report["overflow"], "console_errors": report["console_errors"],
                      "measured": report["measured"], "interactions": report["interactions"]},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
