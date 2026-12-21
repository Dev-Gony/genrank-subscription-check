#!/usr/bin/env python3
"""로컬에 띄운 앱을 Playwright로 열어 스크린샷과 콘솔 오류를 확인한다.

  python3 scripts/screenshot.py http://127.0.0.1:5055 out_dir
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5055"
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "screenshots")
    out.mkdir(parents=True, exist_ok=True)
    pages = [
        ("home", "/"),
        ("sub", "/s/netflix/"),
        ("sub_ai", "/s/chatgpt-plus/"),
        ("cat", "/c/software-entertainment-videostreaming/"),
        ("q", "/q/video-streaming-apps-ko/"),
        ("how", "/how/"),
        ("subs", "/s/"),
        ("cats", "/c/"),
    ]
    report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for viewport_name, vp, is_mobile in (("desktop", {"width": 1280, "height": 900}, False),
                                             ("mobile", {"width": 375, "height": 812}, True)):
            ctx = browser.new_context(viewport=vp, device_scale_factor=1 if not is_mobile else 2,
                                      is_mobile=is_mobile, has_touch=is_mobile, locale="ko-KR")
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type in ("error",) else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            for name, path in pages:
                errors.clear()
                page.goto(base + path, wait_until="networkidle")
                page.wait_for_timeout(400)
                fname = out / f"{viewport_name}-{name}.png"
                page.screenshot(path=str(fname), full_page=True)
                report[f"{viewport_name}:{path}"] = {"errors": list(errors), "file": str(fname)}
            ctx.close()
        browser.close()
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
