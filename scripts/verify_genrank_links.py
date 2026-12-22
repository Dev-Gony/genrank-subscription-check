#!/usr/bin/env python3
"""GenRank.com 공개 페이지 링크 실측 검증 (2026-12-22).

curl 같은 비브라우저 요청은 GenRank.com의 Vercel Security Checkpoint에 막혀 403/429가 나온다.
그래서 실제 Chromium(Playwright)으로 GenRank.com 홈을 먼저 연 뒤(체크포인트 통과),
이 앱 첫 HTML에 들어 있는 대표 상세 링크(카테고리 5 · 브랜드 6 · 질문 6)를 하나씩 열어
HTTP 상태와 <title>을 기록한다.

  LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/verify_genrank_links.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from genrank.edition import Edition  # noqa: E402

OUT = ROOT / "screenshots" / "genrank_links_check.json"


def sample_urls() -> list[tuple[str, str]]:
    ed = Edition(json.loads((ROOT / "data" / "edition.json").read_text(encoding="utf-8")))
    urls: list[tuple[str, str]] = [("home", "https://www.genrank.com/ko-kr")]
    for key in ["software-entertainment-videostreaming", "software-entertainment-musicstreaming",
                "services-subscription", "content-online", "software-ai-assistants"]:
        urls.append(("category", ed.category_url(key)))
    for key in ["netflix", "youtube-premium", "coupang-play", "melon", "chatgpt-plus", "claude-pro"]:
        urls.append(("entity", ed.insight(key)["genrank_url"]))
    for slug in ["video-streaming-apps-ko", "video-streaming-apps-families-kids-ko",
                 "music-streaming-apps-ko", "subscription-best-general",
                 "online-best-general-3", "ai-assistants-best-general"]:
        urls.append(("question", ed.question_url(slug)))
    return urls


def main() -> None:
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        ctx = browser.new_context(locale="ko-KR",
                                  user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"))
        page = ctx.new_page()
        for kind, url in sample_urls():
            t0 = time.time()
            rec = {"kind": kind, "url": url}
            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
                rec["status"] = resp.status if resp else None
                rec["title"] = (page.title() or "")[:90]
                # Vercel Security Checkpoint(429)는 JS 챌린지를 스스로 통과하므로 잠시 기다린다
                waited = 0.0
                while ("Vercel Security Checkpoint" in rec["title"] or "Forbidden" in rec["title"]) and waited < 25:
                    time.sleep(1.0)
                    waited += 1.0
                    try:
                        page.wait_for_load_state("domcontentloaded", timeout=5000)
                    except Exception:  # noqa: BLE001
                        pass
                    rec["title"] = (page.title() or "")[:90]
                if waited:
                    rec["challenge_wait_s"] = waited
                    if "Vercel Security Checkpoint" not in rec["title"] and "Forbidden" not in rec["title"]:
                        rec["status"] = 200
                rec["final_url"] = page.url
                body = page.locator("body").inner_text(timeout=8000)[:200].replace("\n", " ")
                rec["checkpoint"] = ("Vercel Security Checkpoint" in rec["title"]) or ("Forbidden" in rec["title"])
                rec["body_head"] = body
            except Exception as exc:  # noqa: BLE001
                rec["error"] = str(exc)[:200]
            rec["seconds"] = round(time.time() - t0, 1)
            results.append(rec)
            print(json.dumps(rec, ensure_ascii=False), flush=True)
            time.sleep(1.5)
        ctx.close()
        browser.close()
    OUT.write_text(json.dumps({"checked_at": time.strftime("%Y-%m-%d %H:%M:%S KST"), "results": results},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for r in results if r.get("status") == 200 and not r.get("checkpoint"))
    print(f"\n200 OK: {ok}/{len(results)} → {OUT}")


if __name__ == "__main__":
    main()
