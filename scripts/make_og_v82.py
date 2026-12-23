#!/usr/bin/env python3
"""v8.2 페이지별 OG 이미지(1200×630 PNG)를 만든다 — static/img/og/*.png

  python3 scripts/make_og_v82.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FONT_SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
FONT_SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
OUT = ROOT / "static" / "img" / "og"
W, H = 1200, 630
PAPER = (243, 238, 228)
INK = (26, 23, 20)
INK2 = (87, 80, 74)
RULE = (201, 190, 172)
ACCENT = (189, 52, 24)

_cache: dict = {}


def font(path: str, size: int):
    k = (path, size)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(path, size)
    return _cache[k]


def wrap(text: str, fnt, max_w: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if cur and fnt.getlength(cur + ch) > max_w:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines[:4]


def card(name: str, kicker: str, head: str, sub: str = "", foot: str = "측정 주 2026-12-20 · 출처: GenRank.com") -> None:
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle([64, 64, 78, 78], fill=ACCENT)
    d.text((92, 56), kicker, font=font(FONT_SANS, 26), fill=ACCENT)
    y = 130
    fh = font(FONT_SERIF, 62)
    for ln in wrap(head, fh, 1072):
        d.text((64, y), ln, font=fh, fill=INK)
        y += 78
    if sub:
        fs = font(FONT_SANS, 28)
        y += 12
        for ln in wrap(sub, fs, 1072):
            d.text((64, y), ln, font=fs, fill=INK2)
            y += 40
    d.line([64, 540, 1136, 540], fill=RULE, width=2)
    d.text((64, 556), "보이는 만큼만 — AI가 권한 4K 요금제, 이 화면에서 4K를 맞힐 수 있는지 다섯 판", font=font(FONT_SANS, 22), fill=INK)
    d.text((64, 590), foot, font=font(FONT_SANS, 20), fill=INK2)
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    im.save(p, "PNG", optimize=True)
    print("OG →", p.name, f"{p.stat().st_size / 1024:.0f} KB")


def main() -> None:
    facts = json.loads((ROOT / "data" / "facts.json").read_text(encoding="utf-8"))
    official = json.loads((ROOT / "data" / "official.json").read_text(encoding="utf-8"))
    fk = json.loads((ROOT / "data" / "fourk.json").read_text(encoding="utf-8"))
    # 예전 v8.1 이하 페이지용 OG 정리 — 이 제품(보이는 만큼만) 외 이미지는 지운다.
    for old in OUT.glob("*.png"):
        if old.name.startswith(("og-card", "og-cat", "og-q-", "og-subs", "og-sub-")):
            old.unlink()

    card("og-home.png", "GENRANK.COM 공모전 2027 · 개발 트랙 · 참가 번호 0252",
         "AI는 4K 요금제를 권했습니다.\n어느 쪽이 4K인지 맞혀 보세요.",
         f"462편 중 4K를 장점으로 든 답 {fk['totals']['feature']}편 · 어느 화면으로 보는지 묻거나 조건으로 단 답 {fk['totals']['device']}편")
    card("og-how.png", "방법 · 출처 · 화면 실측표",
         "이 도구는 이렇게 계산하고,\n이렇게 보입니다",
         "GenRank.com API v2 응답 원문 · 공식 고객센터 7곳 · scripts/phone_audit.py 실측표")
    card("og-weekly.png", f"주간 4K 기록 · 측정 주 {fk['weekly']['latest_week']}",
         "이번 주 AI가 새로 4K를 내세운 서비스",
         f"새로 {', '.join(fk['weekly']['new_services']) or '없음'} · 빠짐 {', '.join(fk['weekly']['dropped_services']) or '없음'} · 이번 주 4K 언급 {fk['weekly']['latest_counts']['hits']}편")
    card("og-facts.png", "숨은 사실 5개",
         "462편 원문 × 7곳 공식 고객센터 대조",
         " ".join(facts["facts"][n]["sentence"] for n in ("1", "3"))[:120])
    titles = {1: "시청 기기를 되물은 답", 2: "4K 웃돈 없음 3곳·있음 4곳",
              3: "고객센터는 휴대폰 4K 불가라 적었는데", 4: "9주 내내 남은 서비스", 5: "화질·동시 접속 수 공식 대조"}
    for n in ("1", "2", "3", "4", "5"):
        card(f"og-fact-{n}.png", f"숨은 사실 #{n} — {titles[int(n)]}",
             facts["facts"][n]["sentence"], foot=f"확인일 {facts['checked_date']} · 출처: GenRank.com")
    card("og-services.png", "서비스 7곳",
         "AI가 4K를 내세운 서비스 7곳 —\n4K 요금제와 공식 고객센터 대조",
         " 넷플릭스 · 디즈니+ · 쿠팡플레이 · 웨이브 · 애플 TV+ · 티빙 · 유튜브")
    fourk_by_name = {s["name"]: s for s in fk["services"]}
    for s in official["services"]:
        f4 = fourk_by_name.get(s["name"], {})
        card(f"og-service-{s['key']}.png", f"{s['name']} — 공식 안내 확인일 {official['checked_date']}",
             f"{s['name']} 4K 웃돈 월 {int(f4.get('diff') or 0):,}원",
             f"{s['mobile_4k_label']} · {f4.get('fourk_plan')} {int(f4.get('fourk_price') or 0):,}원 − {f4.get('base_plan')} {int(f4.get('base_price') or 0):,}원")


if __name__ == "__main__":
    main()
