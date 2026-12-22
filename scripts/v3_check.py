#!/usr/bin/env python3
"""v3 화면·상호작용 실측 — 로컬 앱을 띄워 Playwright(Chromium)로 390/1280 캡처와 디자인 실측값을 기록한다.

  LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/v3_check.py

결과:
  screenshots/{desktop,mobile}-<page>.png  (전체 페이지 캡처)
  docs/screenshots/*.png                   (문서·저장소용)
  static/img/shots/*.png                   (첫 HTML에 넣는 위쪽 미리보기)
  screenshots/v3_report.json               (넘침·콘솔오류·터치타깃·폰트·상호작용 실측)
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
OUT.mkdir(exist_ok=True)
SHOTS.mkdir(parents=True, exist_ok=True)
DOCS_SHOTS.mkdir(parents=True, exist_ok=True)

PAGES = [
    ("home", "/"),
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
          const boxes = (sel) => Array.from(document.querySelectorAll(sel)).slice(0, 60).map(el => {
            const r = el.getBoundingClientRect();
            return {w: Math.round(r.width), h: Math.round(r.height)};
          });
          const h1 = q('#verdict-title') || q('h1');
          const body = cs(document.body);
          const pad = q('.verdict-paper');
          return {
            scrollWidth: document.documentElement.scrollWidth,
            innerWidth: window.innerWidth,
            overflow: document.documentElement.scrollWidth - window.innerWidth,
            bodyFontSize: body.fontSize, bodyLineHeight: body.lineHeight,
            h1FontSize: h1 ? cs(h1).fontSize : null, h1LineHeight: h1 ? cs(h1).lineHeight : null,
            h2FontSize: q('#plan-title') ? cs(q('#plan-title')).fontSize : null,
            paperPadding: pad ? cs(pad).padding : null,
            paperWidth: pad ? Math.round(pad.getBoundingClientRect().width) : null,
            stampButtons: boxes('.seg-stamp button'),
            btns: boxes('.btn'),
            inputs: boxes('.plan-field input, .plan-field select'),
            minStampH: Math.min(...boxes('.seg-stamp button').map(b => b.h)),
            minBtnH: Math.min(...boxes('.btn').map(b => b.h)),
            docHeight: document.documentElement.scrollHeight,
            verdictNo: (q('#verdict-no') || {}).textContent,
            svgCount: document.querySelectorAll('#verdict-card svg').length,
          };
        }"""
    )


def main() -> None:
    settings = Settings(api_key="", api_base="https://www.genrank.com/api/v2", cache_dir=Path("/tmp/nae-gudok-v3-check"))
    flask_app = create_app(settings=settings)
    srv = make_server("127.0.0.1", 5067, flask_app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:5067"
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
                    page.wait_for_timeout(500)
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
            it["verdict_no_initial"] = page.locator("#verdict-no").inner_text()
            it["js_case_matches_server"] = page.evaluate(
                "() => { const el = document.getElementById('verdict-no'); return el && el.textContent; }")
            it["verdict_5y_initial"] = page.locator("#verdict-5y").inner_text()
            it["equiv_initial"] = page.locator("#verdict-equiv").inner_text()
            it["svg_initial_len"] = page.evaluate("() => { const s = document.querySelector('#verdict-card svg'); return s ? s.outerHTML.length : 0; }")

            page.locator('#due-list .due-row[data-id="netflix"] button[data-v="cancel"]').click()
            page.wait_for_timeout(300)
            it["verdict_no_after_cancel"] = page.locator("#verdict-no").inner_text()
            it["verdict_5y_after_cancel"] = page.locator("#verdict-5y").inner_text()
            it["equiv_after_cancel"] = page.locator("#verdict-equiv").inner_text()
            it["ledger_saved"] = page.locator("#ledger-saved").inner_text()
            it["sim_result_12"] = page.locator("#sim-result").inner_text()
            it["sim_equiv_12"] = page.locator("#sim-equiv").inner_text()
            it["svg_after_cancel_len"] = page.evaluate("() => { const s = document.querySelector('#verdict-card svg'); return s ? s.outerHTML.length : 0; }")
            it["svg_has_cancel_stamp"] = page.evaluate("() => document.querySelector('#verdict-card svg').textContent.includes('해지 도장')")

            page.locator('#due-list .due-row[data-id="youtube-premium"] button[data-v="swap"]').click()
            page.wait_for_timeout(200)
            page.locator("#sim-months").fill("60")
            page.wait_for_timeout(150)
            it["sim_result_60"] = page.locator("#sim-result").inner_text()
            it["sim_out_60"] = page.locator("#sim-months-out").inner_text()
            page.locator('.sim-presets button[data-months="36"]').click()
            page.wait_for_timeout(100)
            it["sim_after_36_btn"] = page.locator("#sim-result").inner_text()
            it["ics_href_has_p"] = "p=" in page.locator("#ics-link").get_attribute("href")
            it["genrank_links_total"] = page.locator('a[href^="https://www.genrank.com"]').count()
            it["scatter_points"] = page.locator(".scatter-svg a.sc-point").count()
            try:
                page.locator("#verdict-copy").click()
                page.wait_for_timeout(300)
                it["copy_status"] = page.locator("#sim-status").inner_text()
            except Exception as exc:  # noqa: BLE001
                it["copy_status"] = f"ERR {exc}"
            try:
                with page.expect_download(timeout=5000) as dl:
                    page.locator("#svg-btn").click()
                d = dl.value
                it["svg_download_name"] = d.suggested_filename
                it["svg_status"] = page.locator("#sim-status").inner_text()
            except Exception as exc:  # noqa: BLE001
                it["svg_download_err"] = f"ERR {exc}"
            # v4: GenRank 근거로 도장 초안 찍기 + 판결 참고 수치
            it["ve_quiet_initial"] = page.locator("#ve-quiet").inner_text()
            it["ve_loud_initial"] = page.locator("#ve-loud").inner_text()
            it["ve_overlap_initial"] = page.locator("#ve-overlap").inner_text()
            it["ve_band_initial"] = page.locator("#ve-band").inner_text()
            it["verdict_return_initial"] = page.locator("#verdict-return").inner_text()
            page.locator("#draft-btn").click()
            page.wait_for_timeout(400)
            it["draft_status"] = page.locator("#sim-status").inner_text()
            it["draft_ledger_saved"] = page.locator("#ledger-saved").inner_text()
            it["draft_5y"] = page.locator("#verdict-5y").inner_text()
            it["draft_verdict_no"] = page.locator("#verdict-no").inner_text()
            it["draft_pressed"] = page.evaluate(
                "() => Array.from(document.querySelectorAll('#due-list button[aria-pressed=\"true\"]'))"
                ".map(b => b.dataset.id + ':' + b.dataset.v)")
            report["interactions"] = it
            page.screenshot(path=str(OUT / "mobile-home-after-stamps.png"), full_page=False)
            page.screenshot(path=str(OUT / "mobile-home-after-draft.png"), full_page=True)
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    report["shots"] = compress_shots()
    (OUT / "v3_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("console_errors", "mobile_overflow", "interactions", "measured")},
                     ensure_ascii=False, indent=1))
    print(json.dumps(report["shots"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
