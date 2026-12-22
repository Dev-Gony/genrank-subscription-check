#!/usr/bin/env python3
"""v5 화면·상호작용 실측 — 로컬 앱을 띄워 Playwright(Chromium)로 390/1280 캡처와 디자인 실측값을 기록한다.

  LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/v5_check.py

결과:
  screenshots/{desktop,mobile}-<page>.png
  docs/screenshots/*.png · static/img/shots/*.png
  screenshots/v5_report.json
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

OUT = ROOT / "screenshots"
SHOTS = ROOT / "static" / "img" / "shots"
DOCS_SHOTS = ROOT / "docs" / "screenshots"
for d in (OUT, SHOTS, DOCS_SHOTS):
    d.mkdir(exist_ok=True, parents=True)

PAGES = [
    ("home", "/"),
    ("home-ads", "/?go=1&need=netflix&need=youtube-premium&ads=1"),
    ("home-tving", "/?go=1&need=tving&need=wavve&need=disney-plus"),
    ("demo-error", "/?demo=error"),
    ("demo-empty", "/?demo=empty"),
    ("demo-loading", "/?demo=loading"),
    ("sub", "/s/netflix/"),
    ("sub-ai", "/s/chatgpt-plus/"),
    ("cat", "/c/software-entertainment-videostreaming/"),
    ("q", "/q/video-streaming-apps-ko/"),
    ("how", "/how/"),
    ("subs", "/s/"),
    ("cats", "/c/"),
]
SHOT_FULL = {
    ("desktop", "home"): "desktop-home.png",
    ("mobile", "home"): "mobile-home.png",
    ("desktop", "cat"): "desktop-cat.png",
    ("mobile", "sub"): "mobile-sub.png",
    ("mobile", "q"): "mobile-q.png",
    ("desktop", "how"): "desktop-how.png",
    ("mobile", "demo-error"): "mobile-demo-error.png",
    ("mobile", "demo-empty"): "mobile-demo-empty.png",
    ("mobile", "demo-loading"): "mobile-demo-loading.png",
}
SHOT_TOP = {
    ("desktop", "home"): ("home-desktop-top.png", 1500),
    ("mobile", "home"): ("home-mobile-top.png", 1500),
    ("desktop", "cat"): ("cat-desktop-top.png", 1200),
    ("mobile", "sub"): ("sub-mobile-top.png", 1200),
    ("mobile", "q"): ("q-mobile-top.png", 1200),
    ("desktop", "how"): ("how-desktop-top.png", 1200),
    ("mobile", "demo-error"): ("demo-error-mobile-top.png", 1200),
    ("mobile", "demo-empty"): ("demo-empty-mobile-top.png", 1200),
    ("mobile", "demo-loading"): ("demo-loading-mobile-top.png", 1200),
}


def _save_png(im: Image.Image, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, optimize=True)
    if dst.stat().st_size > 350_000:
        im.convert("P", palette=Image.ADAPTIVE, colors=128).save(dst, optimize=True)


def compress_shots() -> dict:
    out = {}
    for (vp, name), full_name in SHOT_FULL.items():
        src = OUT / f"{vp}-{name}.png"
        if not src.is_file():
            continue
        im = Image.open(src).convert("RGB")
        max_w = 1280 if vp == "desktop" else 390
        if im.width > max_w:
            im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
        if name == "home":
            dst = DOCS_SHOTS / full_name
            _save_png(im, dst)
            out[f"docs/{full_name}"] = {"size": dst.stat().st_size, "w": im.width, "h": im.height}
        if (vp, name) in SHOT_TOP:
            top_name, max_h = SHOT_TOP[(vp, name)]
            crop = im.crop((0, 0, im.width, min(im.height, max_h)))
            dst2 = SHOTS / top_name
            _save_png(crop, dst2)
            out[f"shots/{top_name}"] = {"size": dst2.stat().st_size, "w": crop.width, "h": crop.height}
    return out


def measure(page) -> dict:
    return page.evaluate(
        """() => {
          const q = (s) => document.querySelector(s);
          const cs = (el) => el ? getComputedStyle(el) : null;
          const boxes = (sel) => Array.from(document.querySelectorAll(sel)).slice(0, 80).map(el => {
            const r = el.getBoundingClientRect();
            return {w: Math.round(r.width), h: Math.round(r.height)};
          });
          const h1 = q('#verdict-title') || q('h1');
          const body = cs(document.body);
          const paper = q('.verdict-paper');
          const chips = boxes('.chip');
          const btns = boxes('.btn');
          return {
            scrollWidth: document.documentElement.scrollWidth,
            innerWidth: window.innerWidth,
            overflow: document.documentElement.scrollWidth - window.innerWidth,
            bodyFontSize: body.fontSize, bodyLineHeight: body.lineHeight,
            h1FontSize: h1 ? cs(h1).fontSize : null, h1LineHeight: h1 ? cs(h1).lineHeight : null,
            h2FontSize: q('#result-title') ? cs(q('#result-title')).fontSize : null,
            paperPadding: paper ? cs(paper).padding : null,
            paperWidth: paper ? Math.round(paper.getBoundingClientRect().width) : null,
            chipCount: chips.length,
            minChipH: chips.length ? Math.min(...chips.map(b => b.h)) : null,
            minBtnH: btns.length ? Math.min(...btns.map(b => b.h)) : null,
            docHeight: document.documentElement.scrollHeight,
            verdictNo: (q('#verdict-no') || {}).textContent,
            receiptSvg: document.querySelectorAll('#verdict-card svg').length,
            chosenRows: document.querySelectorAll('#chosen-list .chosen-row').length,
            orderRows: document.querySelectorAll('#cancel-order .order-row').length,
            genrankLinks: document.querySelectorAll('a[href^="https://www.genrank.com"]').length,
            demoLinksBeforeResult: !!(q('#demo-links') && q('#result') && (q('#demo-links').compareDocumentPosition(q('#result')) & Node.DOCUMENT_POSITION_FOLLOWING)),
          };
        }"""
    )


def main() -> None:
    settings = Settings(api_key="", api_base="https://www.genrank.com/api/v2", cache_dir=Path("/tmp/nae-gudok-v5-check"))
    flask_app = create_app(settings=settings)
    srv = make_server("127.0.0.1", 5077, flask_app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:5077"
    report: dict = {"pages": {}, "mobile_overflow": [], "console_errors": [], "interactions": {}, "measured": {}}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            for vp_name, vp, is_mobile in (("desktop", {"width": 1280, "height": 900}, False),
                                            ("mobile", {"width": 390, "height": 844}, True)):
                ctx = browser.new_context(viewport=vp, device_scale_factor=1 if not is_mobile else 2,
                                          is_mobile=is_mobile, has_touch=is_mobile, locale="ko-KR")
                page = ctx.new_page()
                errors: list[str] = []
                page.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
                for name, path in PAGES:
                    errors.clear()
                    page.goto(base + path, wait_until="networkidle")
                    page.wait_for_timeout(400)
                    overflow = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
                    if overflow["sw"] > overflow["iw"] + 1:
                        report["mobile_overflow"].append(f"{vp_name}:{path} {overflow}")
                    if name == "demo-loading":
                        page.wait_for_timeout(1600)
                    page.screenshot(path=str(OUT / f"{vp_name}-{name}.png"), full_page=True)
                    report["pages"][f"{vp_name}:{path}"] = {"errors": list(errors), "overflow": overflow}
                    if errors:
                        report["console_errors"].append({"page": f"{vp_name}:{path}", "errors": list(errors)})
                    if name == "home":
                        report["measured"][vp_name] = measure(page)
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
            it["initial_total"] = page.locator("#ledger-total").inner_text()
            it["initial_standalone"] = page.locator("#ledger-standalone").inner_text()
            it["initial_saved"] = page.locator("#ledger-saved").inner_text()
            it["initial_no"] = page.locator("#verdict-no").inner_text()
            it["chosen_names"] = page.locator("#chosen-list .chosen-name").all_inner_texts()
            it["order_kinds"] = page.evaluate("() => Array.from(document.querySelectorAll('#cancel-order .order-row')).map(r => r.dataset.kind)")
            it["order_first"] = page.locator("#cancel-order .order-row").first.inner_text()
            it["receipt_svg_len"] = page.evaluate("() => { const s = document.querySelector('#verdict-card svg'); return s ? s.outerHTML.length : 0; }")

            # 1) 광고형 허용 체크 → 폼 자동 제출 → 62,380원
            with page.expect_navigation(wait_until="networkidle"):
                page.locator('input[name="ads"]').check()
            page.wait_for_timeout(300)
            it["after_ads_total"] = page.locator("#ledger-total").inner_text()
            it["after_ads_url_has_ads"] = "ads=1" in page.url
            it["after_ads_chosen"] = page.locator("#chosen-list .chosen-name").all_inner_texts()

            # 2) 멜론 체크 해제 → 자동 제출 → 53,690원
            with page.expect_navigation(wait_until="networkidle"):
                page.locator('input[name="need"][value="melon"]').uncheck()
            page.wait_for_timeout(300)
            it["after_uncheck_melon_total"] = page.locator("#ledger-total").inner_text()
            it["after_uncheck_melon_no"] = page.locator("#verdict-no").inner_text()
            it["after_uncheck_url_go"] = "go=1" in page.url
            it["svg_link_has_need"] = "need=" in (page.locator("#svg-link").get_attribute("href") or "")
            it["ics_link_has_day"] = "day=" in (page.locator("#ics-link").get_attribute("href") or "")

            # 3) 결과 링크 복사
            page.locator("#copy-link").click()
            page.wait_for_timeout(300)
            it["copy_status"] = page.locator("#sim-status").inner_text()

            # 4) 번들 영수증 SVG 내려받기
            try:
                with page.expect_download(timeout=5000) as dl:
                    page.locator("#svg-link").click()
                it["svg_download_name"] = dl.value.suggested_filename
            except Exception as exc:  # noqa: BLE001
                it["svg_download_err"] = f"ERR {exc}"

            # 5) tving+wavve+disney 조합
            page.goto(base + "/?go=1&need=tving&need=wavve&need=disney-plus", wait_until="networkidle")
            page.wait_for_timeout(250)
            it["tving3_total"] = page.locator("#ledger-total").inner_text()
            it["tving3_chosen"] = page.locator("#chosen-list .chosen-name").all_inner_texts()

            # 6) 12개월 약정 제외
            with page.expect_navigation(wait_until="networkidle"):
                page.locator('input[name="nocon"]').check()
            page.wait_for_timeout(250)
            it["tving3_nocon_chosen"] = page.locator("#chosen-list .chosen-name").all_inner_texts()

            # 7) 내 선택 저장 → 주소 없이 "/"를 다시 열면 저장된 선택으로 이어짐 (다음에 다시 열 날)
            page.goto(base + "/?go=1&need=tving&need=wavve&need=disney-plus&day=12", wait_until="networkidle")
            page.wait_for_timeout(250)
            page.locator("#save-plan").click()
            page.wait_for_timeout(200)
            it["save_status"] = page.locator("#save-status").inner_text()
            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_timeout(900)
            it["reopened_url"] = page.url
            it["reopened_total"] = page.locator("#ledger-total").inner_text()
            it["next_return_text"] = page.locator("#next-return").inner_text()

            report["interactions"] = it
            page.goto(base + "/", wait_until="networkidle")
            page.screenshot(path=str(OUT / "mobile-home-after-interactions.png"), full_page=True)
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    report["shots"] = compress_shots()
    (OUT / "v5_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("console_errors", "mobile_overflow", "interactions", "measured")},
                     ensure_ascii=False, indent=1))
    print(json.dumps(report["shots"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
