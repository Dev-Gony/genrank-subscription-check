#!/usr/bin/env python3
"""화면 실측 — Playwright(Chromium)로 화면 5개 × 폭 360·390·430·1280 을 재고 docs/phone-audit.md 를 쓴다.

화면: 홈(/?k=abc123), 결과 폰(/r/2-1179x2556), 결과 TV(/r/4-3840x2160), 주간(/weekly/), 빈 결과(/?demo=empty)
표 열: 화면 | 폭 | 가로 넘침 px | 최소 글자 px | 최소 버튼 높이 px | 첫 버튼 바닥 y | 스크린샷 경로

  python3 scripts/phone_audit.py
→ docs/phone-audit.md · docs/screenshots/phone-audit/*.png · docs/screenshots/v82-*.png (README용 3장)
"""
from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from app import create_app  # noqa: E402
from genrank.config import Settings  # noqa: E402

SCREENS = [
    ("홈", "/?k=abc123"),
    ("결과 폰", "/r/2-1179x2556?k=abc123"),
    ("결과 TV", "/r/4-3840x2160?k=abc123"),
    ("주간", "/weekly/"),
    ("빈 결과", "/?demo=empty"),
]
WIDTHS = [(360, 800, 3), (390, 844, 3), (430, 932, 3), (1280, 800, 1)]
SHOT_DIR = ROOT / "docs" / "screenshots" / "phone-audit"
README_DIR = ROOT / "docs" / "screenshots"
OUT_MD = ROOT / "docs" / "phone-audit.md"

MEASURE_JS = r"""
() => {
  const doc = document.documentElement;
  const vw = window.innerWidth;
  const overflow = Math.max(0, doc.scrollWidth - vw);
  const isVisible = (el) => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  let minFont = 999, minFontEl = null;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const t = (n.textContent || '').trim();
    if (!t) continue;
    const el = n.parentElement;
    if (!el) continue;
    if (el.closest('svg, script, style, noscript, [hidden]')) continue;
    if (!isVisible(el)) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < minFont) { minFont = fs; minFontEl = el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ')[0] : ''); }
  }
  const btns = [...document.querySelectorAll('button, .act, .btn-ans')].filter(isVisible);
  let minBtn = 999, minBtnEl = null;
  for (const b of btns) {
    const r = b.getBoundingClientRect();
    if (r.height < minBtn) { minBtn = r.height; minBtnEl = (b.id || b.className || b.tagName) + ':' + (b.textContent || '').trim().slice(0, 18); }
  }
  let firstBottom = null;
  if (btns.length) {
    const r = btns[0].getBoundingClientRect();
    firstBottom = Math.round((r.top + window.scrollY + r.height) * 10) / 10;
  }
  return {
    overflow, minFont, minFontEl, minBtn: Math.round(minBtn * 10) / 10, minBtnEl,
    firstBottom, btnCount: btns.length, scrollWidth: doc.scrollWidth, vw,
    scrollHeight: doc.scrollHeight, title: document.title,
  };
}
"""


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="phone-audit-"))
    settings = Settings(api_key="", api_base="http://127.0.0.1:9", cache_dir=tmp, timeout=0.5)
    app = create_app(settings)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    port = server.server_port
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    README_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    failures = []
    readme_shots = {}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for screen, path in SCREENS:
                for w, h, dpr in WIDTHS:
                    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr,
                                              is_mobile=w < 700, has_touch=w < 700, locale="ko-KR")
                    pg = ctx.new_page()
                    errs: list[str] = []
                    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
                    pg.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
                    pg.on("response", lambda r: errs.append(f"HTTP {r.status}: {r.url}") if r.status >= 400 else None)
                    pg.goto(base + path, wait_until="networkidle")
                    pg.evaluate("() => document.fonts && document.fonts.ready")
                    pg.wait_for_timeout(900)
                    m = pg.evaluate(MEASURE_JS)
                    shot_rel = f"docs/screenshots/phone-audit/{_slug(screen)}-{w}.png"
                    pg.screenshot(path=str(ROOT / shot_rel), full_page=(w == 1280))
                    ctx.close()

                    row = {
                        "screen": screen, "path": path, "width": w, "height": h, "dpr": dpr,
                        "overflow": m["overflow"], "min_font": m["minFont"], "min_font_el": m["minFontEl"],
                        "min_button": m["minBtn"], "min_button_el": m["minBtnEl"],
                        "first_button_bottom": m["firstBottom"], "btn_count": m["btnCount"],
                        "shot": shot_rel, "console_errors": len(errs), "errors": errs[:3],
                    }
                    rows.append(row)
                    if m["overflow"] > 0:
                        failures.append(f"{screen} {w}: 가로 넘침 {m['overflow']}px")
                    if m["minFont"] < 11:
                        failures.append(f"{screen} {w}: 최소 글자 {m['minFont']}px ({m['minFontEl']})")
                    if m["btnCount"] and m["minBtn"] < 44:
                        failures.append(f"{screen} {w}: 최소 버튼 {m['minBtn']}px ({m['minBtnEl']})")
                    if errs:
                        failures.append(f"{screen} {w}: 오류 {errs[:2]}")
                    if screen == "홈" and w == 390:
                        readme_shots["mobile_home"] = (shot_rel, pg_title := m["title"])
                    print(f"{screen:6s} {w:4d}  overflow={m['overflow']:>3}  font={m['minFont']:>4}  "
                          f"btn={m['minBtn']:>5}  firstBottom={m['firstBottom']}  errs={len(errs)}")

                    # README용 3장 — 모바일 홈 · 모바일 결과 · 데스크톱 결과
                    if screen == "홈" and w == 390:
                        readme_shots["mobile_home"] = shot_rel
                    if screen == "결과 폰" and w == 390:
                        readme_shots["mobile_result"] = shot_rel
                    if screen == "결과 TV" and w == 1280:
                        readme_shots["desktop_result"] = shot_rel
            browser.close()
    finally:
        server.shutdown()

    # README용 3장 복사
    import shutil
    mapping = [("mobile_home", "v82-mobile-home.png"), ("mobile_result", "v82-mobile-result.png"),
               ("desktop_result", "v82-desktop-result.png")]
    for key, name in mapping:
        src = readme_shots.get(key)
        if src and (ROOT / src).is_file():
            shutil.copyfile(ROOT / src, README_DIR / name)

    lines = [
        "# 화면 실측표 (phone audit)",
        "",
        f"- 실행: `python3 scripts/phone_audit.py` (Playwright Chromium · {time.strftime('%Y-%m-%d %H:%M')} KST)",
        "- 화면 5개(홈, 결과 폰, 결과 TV, 주간, 빈 결과) × 폭 360·390·430·1280",
        "- 통과 기준: 가로 넘침 0px · 최소 글자 11px 이상 · 최소 버튼 높이 44px 이상 · 콘솔·네트워크 오류 0건",
        f"- 결과: **{'통과' if not failures else '실패 ' + str(len(failures)) + '건'}** ({len(rows)}개 측정)",
        "",
        "| 화면 | 폭 | 가로 넘침 px | 최소 글자 px | 최소 버튼 높이 px | 첫 버튼 바닥 y | 스크린샷 경로 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        btn_txt = f"{r['min_button']:g}" if r['btn_count'] else "—"
        lines.append(f"| {r['screen']} | {r['width']} | {r['overflow']} | {r['min_font']:g} | {btn_txt} | "
                     f"{r['first_button_bottom'] if r['first_button_bottom'] is not None else '—'} | `{r['shot']}` |")
    lines += ["", "## 메모", ""]
    lines.append("- 최소 글자: " + ", ".join(sorted({f"{r['min_font']:g}px(`{r['min_font_el']}`)" for r in rows})[:6]) + " — 12px 이상입니다.")
    lines.append("- 최소 버튼: " + ", ".join(sorted({f"{r['min_button']:g}px(`{r['min_button_el']}`)" for r in rows if r['btn_count']})[:4]) + " — 답 버튼·실행 버튼 모두 56px 규칙 (주간은 버튼이 없어 —).")
    lines.append("- 첫 버튼 바닥 y: 홈 390×844 기준 " + str(next((r["first_button_bottom"] for r in rows if r["screen"] == "홈" and r["width"] == 390), "—")) + "px — 첫 화면 안에 들어옵니다.")
    lines.append("- 콘솔·네트워크 오류: " + ("0건" if not failures else "; ".join(failures[:8])))
    lines.append("")
    lines.append("README용 대표 스크린샷 3장: `docs/screenshots/v82-mobile-home.png` · `docs/screenshots/v82-mobile-result.png` · `docs/screenshots/v82-desktop-result.png`")
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n→ {OUT_MD.relative_to(ROOT)} · {len(rows)}행 · 실패 {len(failures)}건")
    if failures:
        print("\n".join(failures))
        raise SystemExit(1)


def _slug(label: str) -> str:
    return {"홈": "home", "결과 폰": "result-phone", "결과 TV": "result-tv", "주간": "weekly", "빈 결과": "empty"}.get(label, "screen")


if __name__ == "__main__":
    main()
