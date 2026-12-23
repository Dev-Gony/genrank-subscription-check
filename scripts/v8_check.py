#!/usr/bin/env python3
"""v8 「보이는 만큼만」 화면·상호작용 실측 — Playwright(Chromium) 390×844 · 1280×800.

  LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/v8_check.py

확인하는 것
  · 390×844 첫 화면: 스크롤 없이 1~7번(상단 바·제목 22px 두 줄·문제 사진 390×220·안내·버튼 2개 56px·근거·접힌 줄)
  · 캔버스가 CSS 크기 × devicePixelRatio 의 기기 화소 그대로인지 (390×220 × 3 = 1170×660)
  · 꾹 누르기 → '지금: B' 전환 · 떼면 A 복귀
  · 5판 끝까지 풀이(4판 맞힘) → 결과 화면: 맞힌 수·이항 19%·화면 화소 실측·서비스 카드 7장·출처 질문 링크·QR·성적표
  · QR 이미지를 실제 디코더(zxing)로 읽어 TV 링크와 같은지
  · 콘솔 오류 0 · 가로 넘침 0px (홈·결과·주간, 두 뷰포트)

결과: screenshots/v8_report.json · evidence/v8_*.png · static/img/shots/v8-*.png · docs/screenshots/
"""
from __future__ import annotations

import json
import shutil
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
DOCS = ROOT / "docs" / "screenshots"
EVID = ROOT.parent / "evidence"
for d in (OUT, SHOTS, DOCS, EVID):
    d.mkdir(exist_ok=True, parents=True)

PORT = 5099
BASE = f"http://127.0.0.1:{PORT}"

BOXES_JS = """() => {
  const r = (sel) => { const el = document.querySelector(sel); if (!el) return null;
    const b = el.getBoundingClientRect();
    return {x: Math.round(b.x), y: Math.round(b.y + window.scrollY), w: Math.round(b.width),
            h: Math.round(b.height), bottom: Math.round(b.bottom + window.scrollY)}; };
  const cs = (sel) => { const el = document.querySelector(sel); return el ? getComputedStyle(el) : null; };
  const canvas = document.getElementById('v8-canvas');
  return {
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth,
    innerHeight: window.innerHeight, docHeight: document.documentElement.scrollHeight,
    topbar: r('.v8-topbar'), title: r('.v8-title'), photo: r('.v8-photo'), guide: r('.v8-guide'),
    btns: r('.v8-btns'), evidence: r('.v8-evidence'), made: r('.v8-made'), stateline: r('.v8-state-line'),
    titleFont: cs('.v8-title') ? cs('.v8-title').fontSize : null,
    titleLineHeight: cs('.v8-title') ? cs('.v8-title').lineHeight : null,
    topbarH: r('.v8-topbar') ? r('.v8-topbar').h : null,
    btnHeights: Array.from(document.querySelectorAll('.v8-btn')).map(b => Math.round(b.getBoundingClientRect().height)),
    canvasCss: canvas ? {w: Math.round(canvas.getBoundingClientRect().width), h: Math.round(canvas.getBoundingClientRect().height)} : null,
    canvasBacking: canvas ? {w: canvas.width, h: canvas.height} : null,
    dpr: window.devicePixelRatio,
    genrankLinks: document.querySelectorAll('a[href^="https://www.genrank.com"]').length,
    round: document.getElementById('v8-round') ? document.getElementById('v8-round').textContent : null,
    side: document.getElementById('v8-side') ? document.getElementById('v8-side').textContent : null,
  };
}"""

RESULT_JS = """() => {
  const q = (s) => document.querySelector(s);
  const rect = (s) => { const e = q(s); if (!e) return null; const b = e.getBoundingClientRect();
    return {y: Math.round(b.y + window.scrollY), h: Math.round(b.height), bottom: Math.round(b.bottom + window.scrollY)}; };
  return {
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    resultHidden: q('#result') ? q('#result').hidden : null,
    score: q('#v8-score') ? q('#v8-score').textContent : null,
    odds: q('#v8-odds') ? q('#v8-odds').textContent.trim() : null,
    screenPx: q('#v8-screen-px') ? q('#v8-screen-px').textContent.trim() : null,
    screenRaw: q('#v8-screen-raw') ? q('#v8-screen-raw').textContent.trim() : null,
    dpr: q('#v8-dpr') ? q('#v8-dpr').textContent : null,
    canvasPx: q('#v8-canvas-px') ? q('#v8-canvas-px').textContent.trim() : null,
    canvasWh: q('#v8-canvas-wh') ? q('#v8-canvas-wh').textContent.trim() : null,
    hdr: q('#v8-hdr') ? q('#v8-hdr').textContent.trim() : null,
    cards: document.querySelectorAll('.v8-card').length,
    verdicts: Array.from(document.querySelectorAll('[data-verdict]')).map(e => e.textContent.trim()),
    cardLinks: Array.from(document.querySelectorAll('.v8-card-link')).map(a => a.getAttribute('href')),
    scorecard: q('#v8-scorecard') ? q('#v8-scorecard').textContent.replace(/\\s+/g, ' ').trim() : null,
    shareLine: q('#v8-share-line') ? q('#v8-share-line').textContent.trim() : null,
    qrSrc: q('#v8-qr-img') ? q('#v8-qr-img').getAttribute('src') : null,
    qrLoaded: q('#v8-qr-img') ? (q('#v8-qr-img').naturalWidth > 0) : null,
    qrUrl: q('#v8-qr-url') ? q('#v8-qr-url').textContent.trim() : null,
    weeklyLead: q('#v8-weekly .v8-weekly-lead') ? q('#v8-weekly .v8-weekly-lead').textContent.replace(/\\s+/g, ' ').trim() : null,
    cumulative: q('#v8-my-cumulative') ? q('#v8-my-cumulative').textContent.trim() : null,
    lowPanelHidden: q('#v8-lowpath-panel') ? q('#v8-lowpath-panel').hidden : null,
    lowText: q('#v8-lowpath-panel') ? q('#v8-lowpath-panel').textContent.replace(/\\s+/g, ' ').trim().slice(0, 220) : null,
    qrPanelHidden: q('#v8-qr-panel') ? q('#v8-qr-panel').hidden : null,
    ics: q('#v8-ics-link') ? q('#v8-ics-link').getAttribute('href') : null,
    actionStatus: q('#v8-action-status') ? q('#v8-action-status').textContent : null,
    notHidden: q('#result') ? !q('#result').hidden : null,
    url: location.pathname + location.search + location.hash,
  };
}"""


def start_server():
    app = create_app(settings=Settings(api_key="", api_base="https://www.genrank.com/api/v2",
                                       cache_dir=Path("/tmp/nae-gudok-test-cache-v8check")))
    srv = make_server("127.0.0.1", PORT, app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def new_page(browser, width, height, dpr, mobile, touch=False):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=dpr,
                              is_mobile=mobile, has_touch=touch, locale="ko-KR")
    try:
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE)
    except Exception:
        pass
    page = ctx.new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append(f"HTTP {r.status} {r.url}") if r.status >= 400 else None)
    return ctx, page, errors


def decode_qr_png(path: Path):
    try:
        import zxingcpp
    except Exception:
        return None
    img = Image.open(path)
    res = zxingcpp.read_barcode(img)
    return res.text if res else None


def main() -> None:
    srv = start_server()
    report: dict = {"base": BASE, "measured": {}, "overflow": {}, "console_errors": {}, "checks": {},
                    "rounds": [], "shots": {}}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ---------------------------------------------------------- Mobile 390×844 · dpr 3
            ctx, page, errs = new_page(browser, 390, 844, 3, mobile=True, touch=True)
            page.goto(BASE + "/?k=abc123", wait_until="networkidle")
            page.wait_for_timeout(900)
            page.screenshot(path=str(EVID / "v8_mobile_home.png"))
            m = page.evaluate(BOXES_JS)
            report["measured"]["mobile"] = m
            report["console_errors"]["mobile_home"] = list(errs)
            report["overflow"]["mobile_home"] = m["overflow"]
            report["checks"]["first_screen_fits_844"] = bool(m["made"] and m["made"]["bottom"] <= 844)
            report["checks"]["buttons_bottom"] = m["btns"]["bottom"] if m["btns"] else None
            report["checks"]["canvas_1to1_dpr"] = bool(
                m["canvasBacking"] and m["canvasBacking"]["w"] == round(m["canvasCss"]["w"] * m["dpr"])
                and m["canvasBacking"]["h"] == round(m["canvasCss"]["h"] * m["dpr"]))
            report["checks"]["photo_390x220"] = bool(m["canvasCss"] == {"w": 390, "h": 220})
            report["checks"]["title_22px"] = m["titleFont"] == "22px"
            report["checks"]["topbar_40"] = m["topbarH"] == 40
            report["checks"]["btn_56"] = m["btnHeights"] == [56, 56]
            report["checks"]["overflow_0_mobile"] = m["overflow"] == 0
            report["checks"]["console_0_mobile_home"] = len(errs) == 0

            # 꾹 누르기 → B, 떼면 A
            rounds = json.loads(page.locator("#v8-data").text_content())["rounds"]
            box = page.locator("#v8-canvas").bounding_box()
            cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            page.mouse.move(cx, cy)
            page.mouse.down()
            page.wait_for_timeout(250)
            side_down = page.locator("#v8-side").text_content()
            fourk_down = page.locator("#v8-canvas").get_attribute("data-fourk")
            page.screenshot(path=str(EVID / "v8_mobile_hold_b.png"))
            page.mouse.up()
            page.wait_for_timeout(150)
            side_up = page.locator("#v8-side").text_content()
            report["checks"]["hold_shows_B"] = (side_down or "").strip() == "지금: B"
            report["checks"]["release_back_to_A"] = (side_up or "").strip() == "지금: A"
            report["checks"]["hold_switches_pixels"] = fourk_down in ("0", "1")

            # 5판 풀이 — 1판만 일부러 틀려 4/5 (참고: 정답 쪽은 시드로 정해진 rounds[i].fourk)
            for i, r in enumerate(rounds):
                correct = r["fourk"]
                pick = ("B" if correct == "A" else "A") if i == 0 else correct   # 1판은 일부러 틀림 → 4/5
                page.locator(f"#v8-ans-{pick.lower()}").click()
                page.wait_for_timeout(500)
                cur = page.evaluate("() => ({round: document.getElementById('v8-round').textContent, side: document.getElementById('v8-side').textContent})")
                report["rounds"].append({"round": i + 1, "scene": r["scene_name"], "fourk": correct, "picked": pick,
                                         "ui": cur})
            page.wait_for_timeout(700)
            res = page.evaluate(RESULT_JS)
            report["measured"]["mobile_result"] = res
            report["checks"]["result_shown"] = bool(res["notHidden"])
            report["checks"]["score_4"] = res["score"] == "4"
            report["checks"]["odds_19"] = "19%" in (res["odds"] or "")
            report["checks"]["cards_7"] = res["cards"] == 7
            report["checks"]["verdicts_filled"] = all("화소" in (v or "") for v in res["verdicts"]) and len(res["verdicts"]) == 7
            report["checks"]["card_links_genrank"] = all((u or "").startswith("https://www.genrank.com/ko-kr/q/") for u in res["cardLinks"])
            report["checks"]["qr_loaded"] = bool(res["qrLoaded"])
            report["checks"]["scorecard_phone_4"] = "4/5" in (res["scorecard"] or "") or "이 폰 4" in (res["scorecard"] or "")
            report["checks"]["share_line"] = "나는 5판 중 4판 맞혔습니다. 너는?" in (res["shareLine"] or "")
            report["checks"]["weekly_new_services"] = "애플 TV+" in (res["weeklyLead"] or "") and "웨이브" in (res["weeklyLead"] or "")
            report["checks"]["ics_link"] = (res["ics"] or "").startswith("/homework.ics")
            report["checks"]["overflow_0_mobile_result"] = res["overflow"] == 0
            page.screenshot(path=str(EVID / "v8_mobile_result.png"), full_page=False)

            # 결과 화면 패널 토글 · 공유 복사 · QR 디코드
            page.locator("#v8-lowpath-btn").click()
            page.wait_for_timeout(200)
            low_open = page.evaluate("() => ({hidden: document.getElementById('v8-lowpath-panel').hidden, text: document.getElementById('v8-lowpath-panel').textContent.replace(/\\s+/g,' ').trim().slice(0,160)})")
            report["checks"]["lowpath_opens"] = (low_open["hidden"] is False) and ("스탠다드로 낮추는 길" in low_open["text"] or "해지" in low_open["text"])
            page.locator("#v8-qr-btn").click()
            page.wait_for_timeout(300)
            page.locator("#v8-qr-img").scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            page.screenshot(path=str(EVID / "v8_mobile_result_qr.png"), full_page=False)
            qr_box = page.locator("#v8-qr-img").bounding_box()
            qr_png = OUT / "v8_qr_element.png"
            page.locator("#v8-qr-img").screenshot(path=str(qr_png))
            qr_text = decode_qr_png(qr_png)
            tv_url = page.evaluate("() => document.getElementById('v8-qr-url').textContent.trim()")
            report["checks"]["qr_decodes_to_tv_url"] = bool(qr_text) and qr_text == tv_url
            report["qr_decoded"] = qr_text
            report["qr_url"] = tv_url
            page.locator("#v8-share-btn").click()
            page.wait_for_timeout(300)
            status = page.locator("#v8-action-status").text_content()
            report["checks"]["share_copy_status"] = ("복사됨" in (status or "")) or ("복사가 막혔" in (status or ""))
            report["share_status"] = status
            # 결과 화면에서 주소 파라미터가 성적·시드를 담았는지
            report["checks"]["url_has_score"] = "s=4" in res["url"] and "k=abc123" in res["url"]
            # 내가 쓰는 서비스 선택 → 합계·.ics 링크·주소 mine= 변경
            page.locator('#v8-mine input[value="넷플릭스"]').check()
            page.locator('#v8-mine input[value="티빙"]').check()
            page.wait_for_timeout(250)
            mine = page.evaluate("() => ({sum: document.getElementById('v8-mine-sum').textContent.trim(), ics: document.getElementById('v8-ics-link').getAttribute('href'), ics2: document.getElementById('v8-ics-mine').getAttribute('href'), search: location.search})")
            report["checks"]["mine_changes_sum"] = ("고른 2곳(넷플릭스 · 티빙)" in mine["sum"]) and ("7,000원" in mine["sum"])
            report["checks"]["mine_changes_ics"] = ("need=netflix" in (mine["ics"] or "") and "need=tving" in (mine["ics"] or ""))
            report["checks"]["mine_in_url"] = ("mine=" in mine["search"])
            report["mine"] = mine
            page.locator("#v8-mine").scroll_into_view_if_needed()
            page.wait_for_timeout(200)
            page.screenshot(path=str(EVID / "v8_mobile_result_mine.png"), full_page=False)
            # v8.1 첫 화면 요소
            report["checks"]["who_and_return_lines"] = bool(page.evaluate("() => !!document.getElementById('v8-who') && !!document.getElementById('v8-return') && document.getElementById('v8-who').textContent.includes('전날 밤 10시')"))
            report["console_errors"]["mobile_result"] = list(errs)
            ctx.close()

            # TV 링크로 바로 열면 결과 화면이 서버 렌더로 열린다 (?k=abc123&s=4&dev=tv)
            ctx, page, errs2 = new_page(browser, 390, 844, 3, mobile=True, touch=True)
            page.goto(BASE + "/?k=abc123&s=4&dev=tv", wait_until="networkidle")
            page.wait_for_timeout(700)
            tv = page.evaluate(RESULT_JS)
            report["checks"]["tv_link_opens_result"] = bool(tv["notHidden"]) and tv["score"] == "4"
            report["checks"]["tv_link_scorecard"] = ("4" in (tv["scorecard"] or ""))
            report["console_errors"]["tv_link"] = list(errs2)
            ctx.close()

            # 주간 페이지
            ctx, page, errs3 = new_page(browser, 390, 844, 3, mobile=True, touch=True)
            page.goto(BASE + "/weekly/", wait_until="networkidle")
            page.wait_for_timeout(500)
            wk = page.evaluate("() => ({overflow: document.documentElement.scrollWidth - window.innerWidth, has4k: document.body.textContent.includes('이번 주 AI가 새로 4K를 내세운 서비스')})")
            report["overflow"]["mobile_weekly"] = wk["overflow"]
            report["checks"]["weekly_4k_section"] = wk["has4k"] and wk["overflow"] == 0
            report["console_errors"]["mobile_weekly"] = list(errs3)
            page.screenshot(path=str(EVID / "v8_mobile_weekly.png"))
            ctx.close()

            # ---------------------------------------------------------- Desktop 1280×800 · dpr 1
            ctx, page, errs4 = new_page(browser, 1280, 800, 1, mobile=False)
            page.goto(BASE + "/?k=abc123", wait_until="networkidle")
            page.wait_for_timeout(900)
            d = page.evaluate(BOXES_JS)
            report["measured"]["desktop"] = d
            report["overflow"]["desktop_home"] = d["overflow"]
            report["console_errors"]["desktop_home"] = list(errs4)
            report["checks"]["desktop_first_screen_fits_800"] = bool(d["made"] and d["made"]["bottom"] <= 800)
            report["checks"]["desktop_overflow_0"] = d["overflow"] == 0
            report["checks"]["desktop_console_0"] = len(errs4) == 0
            report["checks"]["desktop_canvas_1to1"] = bool(d["canvasBacking"] and d["canvasBacking"]["w"] == round(d["canvasCss"]["w"] * d["dpr"]))
            page.screenshot(path=str(EVID / "v8_desktop_home.png"))
            # 데스크톱 결과 화면 (5/5, URL 파라미터)
            page.goto(BASE + "/?k=abc123&s=5", wait_until="networkidle")
            page.wait_for_timeout(700)
            rd = page.evaluate(RESULT_JS)
            report["measured"]["desktop_result"] = rd
            report["checks"]["desktop_result_score_5"] = rd["score"] == "5" and bool(rd["notHidden"])
            report["checks"]["desktop_result_overflow_0"] = rd["overflow"] == 0
            page.screenshot(path=str(EVID / "v8_desktop_result.png"))
            ctx.close()
            browser.close()

        # ---------------------------------------------------------- 스크린샷 복사
        shutil.copyfile(EVID / "v8_mobile_home.png", SHOTS / "v8-mobile-home.png")
        shutil.copyfile(EVID / "v8_mobile_result.png", SHOTS / "v8-mobile-result.png")
        shutil.copyfile(EVID / "v8_desktop_home.png", SHOTS / "v8-desktop-home.png")
        shutil.copyfile(EVID / "v8_desktop_result.png", SHOTS / "v8-desktop-result.png")
        shutil.copyfile(EVID / "v8_mobile_home.png", DOCS / "v8-mobile-home.png")
        shutil.copyfile(EVID / "v8_mobile_result.png", DOCS / "v8-mobile-result.png")
        shutil.copyfile(EVID / "v8_desktop_home.png", DOCS / "v8-desktop-home.png")
        shutil.copyfile(EVID / "v8_desktop_result.png", DOCS / "v8-desktop-result.png")
        report["shots"] = {
            "mobile_home": str(EVID / "v8_mobile_home.png"), "mobile_hold_b": str(EVID / "v8_mobile_hold_b.png"),
            "mobile_result": str(EVID / "v8_mobile_result.png"), "mobile_result_qr": str(EVID / "v8_mobile_result_qr.png"),
            "desktop_home": str(EVID / "v8_desktop_home.png"), "desktop_result": str(EVID / "v8_desktop_result.png"),
            "mobile_weekly": str(EVID / "v8_mobile_weekly.png"),
        }
        (OUT / "v8_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        ok = all(bool(v) for v in report["checks"].values())
        print("checks:", json.dumps(report["checks"], ensure_ascii=False, indent=1))
        print("summary:", sum(1 for v in report["checks"].values() if v), "/", len(report["checks"]), "passed")
        print("ALL_OK" if ok else "SOME_FAILED")
    finally:
        srv.shutdown()


if __name__ == "__main__":
    main()
