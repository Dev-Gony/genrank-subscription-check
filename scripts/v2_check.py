#!/usr/bin/env python3
"""v2 화면 점검 — 로컬 앱을 스레드로 띄워 Playwright로 스크린샷·콘솔오류·모바일 넘침·상호작용을 확인한다.

  LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/v2_check.py

결과:
  screenshots/{desktop,mobile}-<page>.png  (전체 페이지 캡처)
  static/img/shots/*.png                   (첫 HTML에 넣는 대표 스크린샷, 축소·압축)
  screenshots/v2_report.json               (점검 결과)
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
OUT.mkdir(exist_ok=True)
SHOTS.mkdir(parents=True, exist_ok=True)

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

# 전체 스크린샷(문서·저장소 docs/screenshots) — 이 배포본에서 실제 캡처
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
# 첫 HTML에 넣는 위쪽 미리보기 크롭 (재귀 스크린샷 방지: 페이지 맨 위만)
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
DOCS_SHOTS = ROOT / "docs" / "screenshots"


def _save_png(im, dst: Path) -> None:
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


def main() -> None:
    settings = Settings(api_key="", api_base="https://www.genrank.com/api/v2", cache_dir=Path("/tmp/nae-gudok-v2-check"))
    flask_app = create_app(settings=settings)
    srv = make_server("127.0.0.1", 5066, flask_app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:5066"
    report: dict = {"pages": {}, "mobile_overflow": [], "console_errors": [], "interactions": {}}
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
                        report["mobile_overflow"].append(f"{vp}:{path} {overflow}")
                    if name == "demo-loading":
                        page.wait_for_timeout(1600)
                    page.screenshot(path=str(OUT / f"{vp_name}-{name}.png"), full_page=True)
                    report["pages"][f"{vp}:{path}"] = {"errors": list(errors), "overflow": overflow}
                    if errors:
                        report["console_errors"].append({"page": f"{vp}:{path}", "errors": list(errors)})
                ctx.close()

            # 상호작용 (모바일)
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="ko-KR")
            try:
                ctx.grant_permissions(["clipboard-read", "clipboard-write"])
            except Exception:
                pass
            page = ctx.new_page()
            page.goto(base + "/", wait_until="networkidle")
            page.locator('#due-list .due-row[data-id="netflix"] button[data-v="cancel"]').click()
            page.wait_for_timeout(200)
            page.locator('#due-list .due-row[data-id="youtube-premium"] button[data-v="swap"]').click()
            page.wait_for_timeout(200)
            it = {}
            it["ledger_saved"] = page.locator("#ledger-saved").inner_text()
            it["sim_month"] = page.locator("#sim-saved-month").inner_text()
            it["sim_result_12"] = page.locator("#sim-result").inner_text()
            it["sim_equiv_12"] = page.locator("#sim-equiv").inner_text()
            page.locator("#sim-months").fill("60")
            page.wait_for_timeout(150)
            it["sim_result_60"] = page.locator("#sim-result").inner_text()
            it["sim_out"] = page.locator("#sim-months-out").inner_text()
            page.locator('.sim-presets button[data-months="36"]').click()
            page.wait_for_timeout(100)
            it["sim_after_36_btn"] = page.locator("#sim-result").inner_text()
            it["due_genrank_link"] = page.locator('#due-list .due-row[data-id="netflix"] a.ext-link').count()
            it["thermo_genrank_link"] = page.locator('#ai-thermo .thermo-genrank a').count()
            it["genrank_links_total"] = page.locator('a[href^="https://www.genrank.com"]').count()
            it["scatter_points"] = page.locator(".scatter-svg a.sc-point").count()
            it["verdict_copy_clicked"] = False
            try:
                page.locator("#verdict-copy").click()
                page.wait_for_timeout(300)
                it["sim_status"] = page.locator("#sim-status").inner_text()
                it["verdict_copy_clicked"] = True
            except Exception as exc:  # noqa: BLE001
                it["sim_status"] = f"ERR {exc}"
            report["interactions"] = it
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    report["shots"] = compress_shots()
    (OUT / "v2_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"console_errors": report["console_errors"], "mobile_overflow": report["mobile_overflow"],
                      "interactions": report["interactions"], "shots": report["shots"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
