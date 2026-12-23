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


def base(kicker: str, title: str, subtitle: str, footer_right: str = "", brand: str = "다녀왔습니다",
         tagline: str = "AI가 '확인하세요'라고 한 것, 대신 확인하고 왔습니다") -> Image.Image:
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle([30, 30, W - 30, H - 30], outline=INK, width=3)
    # 머리말
    d.text((70, 66), brand, font=font(SERIF, 34), fill=INK)
    d.text((300, 76), tagline, font=font(SANS, 22), fill=ACCENT)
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

    # 홈 (v8 「보이는 만큼만」) — 4K 실측 집계
    from genrank import homework as HW
    from genrank import fourk as F
    hw = HW.build_homework(ed)
    fk = F.build_from_raw(ROOT.parent / ".." / "2026-12-23-genrank-v8" / "raw" / "video", ed.data) if False else None
    try:
        fk_path = ROOT / "data" / "fourk.json"
        fk = json.loads(fk_path.read_text(encoding="utf-8")) if fk_path.is_file() else None
    except Exception:
        fk = None
    brand8 = "보이는 만큼만"
    tag8 = "AI가 권한 4K 요금제, 이 화면에서 4K를 맞힐 수 있는지 다섯 판"
    if fk:
        wt = fk["totals"]
        base(f"{brand8} · GenRank.com {ed.week_start} 주차",
             "AI는 4K 요금제를 권했습니다.\n어느 쪽이 4K인지 맞혀 보세요.",
             f"영상 스트리밍 질문 7개 × 최근 {fk['range']['weeks']}주 AI 답 {wt['responses']}편 중 4K 언급 {wt['hits']}편(장점 {wt['feature']}편) · "
             f"기기 조건 {wt['device']}편 · AI가 4K를 내세운 서비스 {len(fk['services'])}곳",
             stamp, brand=brand8, tagline=tag8).save(out / "og-home.png")
        w = fk["weekly"]
        base("주간 기록 · 4K 집계",
             "이번 주 AI가 새로 4K를 내세운 서비스\n" + " · ".join(w["new_services"]) if w["new_services"] else "이번 주 4K 집계",
             f"측정 주 {w['latest_week']} · 지난주 {w['previous_week']} 대비 · 이번 주 4K 언급 {w['latest_counts']['hits']}편 · "
             f"누적 {fk['range']['weeks']}주 {wt['hits']}편",
             stamp, brand=brand8, tagline=tag8).save(out / "og-weekly.png")
    else:
        base(f"{brand8} · GenRank.com {ed.week_start} 주차",
             "AI는 4K 요금제를 권했습니다.\n어느 쪽이 4K인지 맞혀 보세요.",
             "영상 스트리밍 질문 7개 × AI 6곳 응답 원문에서 4K 집계", stamp, brand=brand8, tagline=tag8).save(out / "og-home.png")
    base("숙제 카드", f"AI가 남긴 숙제 {len(hw['cards'])}장 —\n빨간 도장 찍어 두었습니다",
         f"다름 {hw['prices']['diff']} · 확인 요청 {hw['request']['sentences']}문장 · 맞음 {len(hw['ok_cards'])}묶음 · 공식 요금표 {hw['week_start']} 기준",
         stamp).save(out / "og-cards.png")
    base("숙제 카드 · 상세", "AI 원문과 공식 요금표를 맞대어\n도장을 찍었습니다",
         "AI가 남긴 말 · 판정 도장 · 공식 출처와 확인일 · GenRank.com 원문 링크", stamp).save(out / "og-card.png")
    for c in hw["diff_cards"]:
        base(f"다른 가격 · {c['service_name']} · {c['model_short']}",
             f"AI {c['said_label']} →\n실제 {c['actual_text']} ({c['diff_label']})",
             (c['quote'] or '')[:70], stamp).save(out / f"og-card-{c['id']}.png")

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
