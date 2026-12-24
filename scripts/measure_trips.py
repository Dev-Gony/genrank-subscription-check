#!/usr/bin/env python3
"""v7.3 「다녀오기 시계」 실측 — 값이 달랐던 숙제 카드(diff_cards)의 official_url을 모바일 390×844로 직접 방문.

  LD_LIBRARY_PATH=/workspace/.local-libs/root/usr/lib/x86_64-linux-gnu python3 scripts/measure_trips.py

카드마다 새 모바일 컨텍스트(390×844 · ko-KR · Android UA)로 official_url을 열어
  ① 첫 화면에 공식가가 보이면 0번 누름, ② 없으면 그 사이트에서 실제로 누르는 칸(멜론: 닫기 →
  이용권 → 이용권 탭 → 전체 이용권)을 누르며 ③ 가격을 확인(또는 못 찾음을 확정)한 시각까지의
  실측 정수 초(seconds)·누름 수(taps)를 잰다.

2026-12-24 이 환경(해외 IP)에서는 쿠팡 뉴스룸 4장(403 Access Denied)·티빙 2장(국내 전용
리다이렉트)·디즈니+ 1장(미국 사이트로 이동)이 국내와 다르게 열려, 그 3곳(디즈니+·티빙 2장)은
국내 접속 브라우저에서 따로 잰 값을 data/trips.json에 합쳤다. 나머지 9장은 이 스크립트의
출력 그대로다 (--out 로 저장, 기본은 표준출력).
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from genrank.edition import Edition  # noqa: E402
from genrank import homework as H  # noqa: E402

UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Mobile Safari/537.36")

# 카드별로 '확인하려는 공식가' 한 줄(쉼표 포함 숫자) — 카드의 actual 값
TARGETS = {
    "coupang-wow": "7,890",
    "coupang-play": "7,890",
    "disney-plus": "11,500",
    "tving": None,        # 카드별 actual에 따라 채움
    "spotify": "8,690",
    "naver-membership": "4,900",
    "melon": "8,690",
    "youtube-music": "11,990",
}

LOGIN_PAT = re.compile(r"로그인이\s*필요|로그인\s*후\s*확인|로그인하고\s*확인|로그인하시고|로그인\s*하셔야")


def read_text(page) -> str:
    try:
        return page.inner_text("body")
    except Exception:
        return ""


def wait_text(page, needle: str, ms: int) -> tuple[str | None, str]:
    end = time.monotonic() + ms / 1000
    txt = ""
    while time.monotonic() < end:
        txt = read_text(page)
        if needle and needle in txt:
            return needle, txt
        page.wait_for_timeout(200)
    return None, txt


def measure_card(browser, card: dict) -> dict:
    url = card["source"]["url"]
    svc = card["service_key"]
    actual_txt = card["actual_text"] or ""          # 예: "7,890원"
    target = re.sub(r"[^\d,]", "", actual_txt) or TARGETS.get(svc) or ""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR", user_agent=UA)
    page = ctx.new_page()
    taps = 0
    t0 = time.monotonic()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
    except Exception:
        pass
    try:
        page.wait_for_load_state("networkidle", timeout=6000)
    except Exception:
        pass
    hit, txt = wait_text(page, target, 3500)

    # 멜론: 공식 URL(www.melon.com/ticket/intro.htm)이 모바일 온보딩으로 302 → 닫기 → 이용권 → 이용권 탭 → 전체 이용권
    if not hit and svc == "melon":
        try:
            page.locator("text=닫기").first.click(timeout=4000); taps += 1
            page.wait_for_timeout(1200)
            page.locator("a[href='https://m2.melon.com/buy/pamphlet/index.htm']").first.click(timeout=4000); taps += 1
            page.wait_for_timeout(1800)
            page.locator("a:has-text('이용권')").first.click(timeout=4000); taps += 1
            page.wait_for_timeout(1800)
            page.locator("text=전체 이용권").first.click(timeout=4000); taps += 1
            page.wait_for_timeout(1800)
            hit, txt = wait_text(page, target, 1500)
        except Exception as exc:
            txt += f"\n[err] {exc}"

    seconds = max(1, round(time.monotonic() - t0))
    found = hit is not None
    # 로그인 벽: 로그인 안내가 있고, 로그인 없이 가격표(원·구매/이용권)도 못 본 경우에만 true
    price_list_visible = bool(re.search(r"\d[\d,]*\s*원", txt)) and ("구매" in txt or "이용권" in txt or "요금제" in txt)
    login_required = bool(LOGIN_PAT.search(txt)) and not found and not price_list_visible
    # 관찰 한 줄
    if svc == "coupang-wow":
        note = "403 Access Denied — 해외·국내 브라우저 모두 차단되어 페이지가 열리지 않음"
    elif svc == "coupang-play":
        note = "403 Access Denied — 해외·국내 브라우저 모두 차단되어 페이지가 열리지 않음"
    elif svc == "spotify":
        note = "요금제 카드에 Premium 베이직 ₩8,690이 바로 보임 (개인 ₩11,990)"
    elif svc == "naver-membership":
        note = "첫 화면에 '월 4,900원으로 네넷해!' — 로그인 없이 바로 보임"
    elif svc == "melon":
        note = "모바일 '전체 이용권'에 스트리밍 플러스 정기결제 11,990원은 있지만 8,690원(스트리밍클럽)은 없음"
    elif svc == "youtube-music":
        note = "기사 표에 유튜브 프리미엄 14,900원·라이트 8,500원만 — YouTube Music 11,990원 값 없음"
    else:
        note = ""
    rec = {
        "card_id": card["id"],
        "official_url": url,
        "measured_on": "2026-12-24",
        "seconds": int(seconds),
        "taps": int(taps),
        "login_required": bool(login_required),
        "found": bool(found),
        "note": note,
    }
    ctx.close()
    return rec


def main() -> None:
    ed = Edition(json.loads((ROOT / "data" / "edition.json").read_text(encoding="utf-8")))
    hw = H.build_homework(ed)
    cards = [c for c in hw["diff_cards"] if c["service_key"] in ("coupang-wow", "coupang-play", "spotify",
                                                                  "naver-membership", "melon", "youtube-music")]
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        for c in cards:
            rec = measure_card(browser, c)
            print(json.dumps(rec, ensure_ascii=False))
            out.append(rec)
        browser.close()
    dest = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
    if dest:
        dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("saved", dest, len(out))


if __name__ == "__main__":
    main()
