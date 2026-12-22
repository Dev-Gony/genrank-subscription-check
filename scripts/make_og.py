#!/usr/bin/env python3
"""페이지별 OG 이미지(1200×630 PNG)를 data/edition.json 으로 만든다.

  python3 scripts/make_og.py
→ static/img/og/*.png
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from genrank.config import ATTRIBUTION, CATEGORY_BY_KEY, PRESETS, RANK_DISCLAIMER  # noqa: E402
from genrank.edition import Edition, pct

import os


def _pick_font(env_name: str, candidates: list[str]) -> str:
    """한글 글꼴 경로 — 환경변수 → 로컬/러너에서 흔한 위치 순."""
    val = os.environ.get(env_name)
    if val and Path(val).is_file():
        return val
    for c in candidates + glob.glob("/usr/share/fonts/**/*CJK*", recursive=True) + glob.glob("/usr/share/fonts/**/*Nanum*.ttf", recursive=True):
        if Path(c).is_file():
            return c
    raise SystemExit(f"한글 글꼴을 찾지 못했습니다: {env_name}")


SANS = _pick_font("OG_SANS_FONT", ["/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
                                     "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"])
SERIF = _pick_font("OG_SERIF_FONT", ["/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf",
                                       "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"])
W, H = 1200, 630
PAPER = (243, 238, 228)
INK = (26, 23, 20)
INK2 = (87, 80, 74)
RULE = (201, 190, 172)
ACCENT = (198, 59, 29)

_fonts: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(path, size)
    return _fonts[key]


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if draw.textlength(cur + ch, font=fnt) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def base(kicker: str, title: str, subtitle: str, footer_right: str = "") -> Image.Image:
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle([30, 30, W - 30, H - 30], outline=INK, width=3)
    # 머리말
    d.text((70, 66), "내 구독 점검", font=font(SERIF, 34), fill=INK)
    d.text((270, 76), "결제일 전날 밤 10분", font=font(SANS, 22), fill=ACCENT)
    d.line([70, 124, W - 70, 124], fill=INK, width=3)

    d.text((70, 156), kicker, font=font(SANS, 26), fill=ACCENT)
    title_font = font(SERIF, 66 if len(title) <= 22 else 54)
    y = 204
    for line in wrap(d, title, title_font, W - 140)[:3]:
        d.text((70, y), line, font=title_font, fill=INK)
        y += int(title_font.size * 1.24)

    if subtitle:
        sub_font = font(SANS, 30)
        y = max(y + 10, 430)
        for line in wrap(d, subtitle, sub_font, W - 140)[:2]:
            d.text((70, y), line, font=sub_font, fill=INK2)
            y += 42

    # 바닥
    d.line([70, H - 104, W - 70, H - 104], fill=RULE, width=2)
    d.text((70, H - 86), ATTRIBUTION, font=font(SANS, 24), fill=INK)
    if footer_right:
        f = font(SANS, 21)
        tw = d.textlength(footer_right, font=f)
        d.text((W - 70 - tw, H - 82), footer_right, font=f, fill=INK2)
    return img


def main() -> None:
    ed = Edition(json.loads((ROOT / "data" / "edition.json").read_text(encoding="utf-8")))
    out = ROOT / "static" / "img" / "og"
    out.mkdir(parents=True, exist_ok=True)
    stamp = f"측정 주 {ed.week_start} ({ed.week_label}) · 방법론 v{ed.methodology_version}"

    # 홈
    base("결제 전날 밤 · 구독 번들 재조합",
         "내일 빠져나갈 구독료,\n공식 번들로 다시 짜면 월 4,000원.",
         "공식 번들 요금표 21종 × GenRank.com AI 6곳 · 최저가 조합 · 해지 순서(클릭 수) · .ics · 영수증 SVG",
         stamp).save(out / "og-home.png")

    base("구독 16종", "구독 16종을 AI 6곳은 어떻게 부르나",
         "넷플릭스 · 유튜브 프리미엄 · 티빙 · 멜론 · 쿠팡 와우 · ChatGPT Plus …",
         stamp).save(out / "og-subs-index.png")
    base("구독 카테고리 5곳", "구독을 고를 때 AI가 많이 부르는 곳",
         "영상 스트리밍 · 음악 스트리밍 · 멤버십 · 전자책 · AI 어시스턴트",
         stamp).save(out / "og-cats-index.png")
    base("방법·출처·API", "GenRank.com API v2 주간 측정을 이렇게 씁니다",
         "쓰는 API 경로 · 계산 방식 · 주간 갱신 · 개인정보 처리",
         stamp).save(out / "og-how.png")

    for p in PRESETS:
        ins = ed.insight(p["key"])
        m = ins["matrix"]
        alts = " · ".join(a["name"] for a in ins["alt_presets"][:3])
        sub = f"AI 6곳 중 {m['mentioned_by']}곳이 최근 4주 답변에 넣음 · 언급률 {pct(m['rate'])}"
        if alts:
            sub += f"\n함께 불린 대안: {alts}"
        base(f"{ins['primary']['name']} {ins['primary']['rank']}위 · 구독 상세", ins["name"], sub,
             stamp).save(out / f"og-sub-{p['key']}.png")

    for key in list(ed.categories):
        cv = ed.category_view(key)
        top = cv["rankings_top"][:3]
        top_txt = " · ".join(f"{t['rank']}위 {t['name']}" for t in top)
        base("구독 카테고리 순위", cv["name"],
             f"{top_txt}\n질문 {cv['question_count']}개 · 브랜드 {cv['total_brands']}개",
             stamp).save(out / f"og-cat-{key}.png")

    for slug in list(ed.questions):
        qv = ed.question_view(slug)
        firsts = []
        for m in qv["models"]:
            if m["entities"]:
                nm = m["entities"][0]["name"]
                if nm not in firsts:
                    firsts.append(nm)
        sub = "AI 6곳이 1순위로 부른 서비스: " + " · ".join(firsts[:4]) if firsts else "AI 6곳의 답변과 인용 출처"
        base("AI 6곳에 실제로 물은 질문", f"“{qv['text']}”", sub, stamp).save(out / f"og-q-{slug}.png")

    files = list(out.glob("*.png"))
    print(f"OG images: {len(files)} files, {sum(f.stat().st_size for f in files) / 1024:.0f} KB → {out}")


if __name__ == "__main__":
    main()
