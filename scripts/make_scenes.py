#!/usr/bin/env python3
"""「보이는 만큼만」 화질 시험지 5종 — 3840×2160(4K) 장면을 수학·그리기 규칙으로만 만든다.

외부 사진·폰트 라이선스 문제 없음(0원, 저작권 0): 모든 픽셀은 고정 시드 PRNG와
사인·삼각함수·도형·설치된 오픈 글꼴(Noto Sans CJK KR, SIL OFL)로만 만든다.
브라우저는 이 4K 원본을 받아 1080p로 리샘플링하고, 이 화면 화소(크기 × devicePixelRatio)에
1:1로 캔버스에 그린다 — 해상도만 다른 같은 장면이 된다.

  python3 scripts/make_scenes.py
→ static/scenes/scene-1.webp … scene-5.webp (3840×2160)
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "scenes"
W, H = 3840, 2160
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
SERIF_CANDIDATES = ["/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf",
                    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
                    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"]


def _save(arr: np.ndarray, name: str, quality: int = 82) -> None:
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    img.save(p, "WEBP", quality=quality, method=4)
    print(f"  {name}: {p.stat().st_size / 1024 / 1024:.2f} MB")


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    for c in [path] + SERIF_CANDIDATES:
        if Path(c).is_file():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# 1. 직물 짜임 — 씨실·날실 2/2 능직(twill) + 실별 색 차이 + 섬유 잡음
# ---------------------------------------------------------------------------
def scene_fabric() -> np.ndarray:
    rng = np.random.default_rng(20261223)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    p = 12.0  # 실 굵기 픽셀
    xi = (xx // p).astype(np.int32)
    yi = (yy // p).astype(np.int32)
    fx = (xx % p) / p
    fy = (yy % p) / p
    over = ((xi + yi) % 4) < 2          # 2/2 능직
    warp = 0.50 + 0.50 * np.sin(fy * math.pi) ** 0.8   # 세로 날실의 원통 음영
    weft = 0.50 + 0.50 * np.sin(fx * math.pi) ** 0.8   # 가로 씨실
    shade = np.where(over, warp, weft)
    # 실별 굵기·명도 차이 (같은 실은 줄 전체에서 같은 값)
    wn = rng.normal(0.0, 0.055, xi.max() + 1).astype(np.float32)
    fn = rng.normal(0.0, 0.055, yi.max() + 1).astype(np.float32)
    shade = shade * (1.0 + np.where(over, wn[xi], fn[yi]))
    # 색 띠(능직 줄무늬): 인디고 / 금사 / 크림
    band = ((xi // 6 + yi // 6) % 9)
    warp_col = np.zeros((H, W, 3), np.float32)
    weft_col = np.zeros((H, W, 3), np.float32)
    warp_col[...] = (40, 62, 104)
    weft_col[...] = (232, 218, 190)
    gold = band == 4
    warp_col[gold] = (168, 126, 44)
    weft_col[gold] = (236, 214, 140)
    col = np.where(over[..., None], warp_col, weft_col)
    # 섬유 잡음 + 미세 실밥
    fiber = rng.normal(0.0, 7.5, (H, W)).astype(np.float32)
    fiber += (np.sin(xx * 0.9 + yy * 0.13) + np.sin(yy * 0.8 - xx * 0.11)) * 3.0
    img = col * shade[..., None] + fiber[..., None]
    # 큰 조명 그라데이션(왼쪽 위 밝음)
    light = 1.0 + 0.10 * (1 - xx / W) + 0.06 * (1 - yy / H)
    return img * light[..., None]


# ---------------------------------------------------------------------------
# 2. 나뭇잎 숲 — 겹겹 잎(잎맥·잎맥 사이 결) + 이슬
# ---------------------------------------------------------------------------
def scene_leaves() -> np.ndarray:
    rng = np.random.default_rng(20261224)
    base = np.zeros((H, W, 3), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base[..., 0] = 12 + 10 * (xx / W) + 6 * np.sin(yy * 0.004)
    base[..., 1] = 26 + 16 * (yy / H) + 10 * (xx / W)
    base[..., 2] = 14 + 8 * (1 - xx / W)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")

    def leaf_points(cx, cy, length, width, ang, bend=0.35, n=42):
        pts = []
        ca, sa = math.cos(ang), math.sin(ang)
        for i in range(n + 1):
            t = i / n
            w = width * math.sin(math.pi * t) ** 0.85 * (1.0 - 0.25 * t)
            y = (t - 0.5) * length
            x = bend * width * math.sin(math.pi * t)
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        for i in range(n, -1, -1):
            t = i / n
            w = width * math.sin(math.pi * t) ** 0.85 * (1.0 - 0.25 * t)
            y = (t - 0.5) * length
            x = -w + bend * width * math.sin(math.pi * t)
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        return pts

    # 뒤쪽 흐린 잎 층
    for layer, (count, blur, size_lo, size_hi) in enumerate([(180, 5, 200, 520), (260, 2, 140, 380)]):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for _ in range(count):
            cx, cy = rng.uniform(0, W), rng.uniform(0, H)
            ln = rng.uniform(size_lo, size_hi)
            wd = ln * rng.uniform(0.22, 0.40)
            ang = rng.uniform(0, math.tau)
            g = rng.uniform(0.25, 0.55)
            col = (int(20 + 30 * g), int(70 + 80 * g), int(24 + 26 * g), 220)
            d.polygon(leaf_points(cx, cy, ln, wd, ang, bend=rng.uniform(-0.4, 0.4)), fill=col)
        lay = lay.filter(ImageFilter.GaussianBlur(blur))
        img.paste(lay, (0, 0), lay)

    # 앞쪽 잎: 잎맥까지 그린다
    d = ImageDraw.Draw(img)
    for _ in range(240):
        cx, cy = rng.uniform(-100, W + 100), rng.uniform(-100, H + 100)
        ln = rng.uniform(150, 330)
        wd = ln * rng.uniform(0.26, 0.42)
        ang = rng.uniform(0, math.tau)
        bend = rng.uniform(-0.35, 0.35)
        g = rng.uniform(0.45, 1.0)
        fill = (int(24 + 46 * g), int(84 + 92 * g), int(30 + 30 * g))
        pts = leaf_points(cx, cy, ln, wd, ang, bend=bend)
        d.polygon(pts, fill=fill, outline=(18, 52, 22))
        ca, sa = math.cos(ang), math.sin(ang)
        # 잎맥: 가운데 잎맥 + 좌우 8쌍
        x0, y0 = cx - 0.5 * ln * sa, cy + 0.5 * ln * ca
        x1, y1 = cx + 0.5 * ln * sa, cy - 0.5 * ln * ca
        d.line([(x0, y0), (x1, y1)], fill=(int(60 + 60 * g), int(120 + 80 * g), 40), width=3)
        for k in range(1, 10):
            t = k / 10.0
            bx = x0 + (x1 - x0) * t
            by = y0 + (y1 - y0) * t
            wv = wd * math.sin(math.pi * t) ** 0.85 * 0.82
            for sgn in (-1, 1):
                ex = bx + sgn * wv * (math.cos(ang) * 0.8 - math.sin(ang) * 0.25)
                ey = by + sgn * wv * (math.sin(ang) * 0.8 + math.cos(ang) * 0.25)
                d.line([(bx, by), (ex, ey)], fill=(int(46 + 60 * g), int(104 + 70 * g), 36), width=2)
        # 이슬 1~2방울
        for _k in range(rng.integers(0, 3)):
            rx = cx + rng.uniform(-wd, wd) * 0.5
            ry = cy + rng.uniform(-ln, ln) * 0.3
            r = rng.uniform(4, 10)
            d.ellipse([rx - r, ry - r, rx + r, ry + r], fill=(200, 232, 210))
            d.ellipse([rx - r * 0.5, ry - r * 0.6, rx - r * 0.1, ry - r * 0.2], fill=(250, 255, 250))

    arr = np.asarray(img, np.float32)
    arr += rng.normal(0.0, 5.0, (H, W, 1)).astype(np.float32)
    return arr


# ---------------------------------------------------------------------------
# 3. 작은 글자 인쇄면 — 4K에서 18~34px 글자와 1px 괘선
# ---------------------------------------------------------------------------
def scene_text() -> np.ndarray:
    rng = np.random.default_rng(20261225)
    paper = np.full((H, W, 3), (244, 240, 231), np.float32)
    paper += rng.normal(0.0, 3.2, (H, W, 1)).astype(np.float32)
    img = Image.fromarray(np.clip(paper, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img)
    title = _font(SANS, 54)
    head = _font(SANS, 30)
    body = _font(SANS, 21)
    small = _font(SANS, 15)
    ink = (30, 27, 24)
    ink2 = (88, 80, 72)
    line = (176, 164, 144)

    d.text((120, 84), "보이는 만큼만 — 화질 시험지 인쇄면", font=title, fill=ink)
    d.line([120, 162, W - 120, 162], fill=ink, width=3)
    d.text((120, 176), "4K 3840×2160 원본을 1080p로 줄인 같은 면 · 글자 크기 15px(작은 주석)·21px(본문)·30px(소제목)", font=small, fill=ink2)

    words = ["시청", "화질", "요금제", "프리미엄", "스탠다드", "해상도", "화소", "화면", "스트리밍",
             "다시보기", "자막", "오디오", "스피커", "모니터", "스마트폰", "태블릿", "노트북", "거실",
             "프레임", "압축", "비트레이트", "장면", "잎맥", "직물", "문양", "창살", "인쇄", "활자",
             "선명도", "밝기", "명암비", "색", "디테일", "주말", "저녁", "한 장면", "질문", "응답", "측정"]
    cols = 4
    col_w = (W - 240 - (cols - 1) * 48) // cols
    x0 = 120
    y_top = 236
    for c in range(cols):
        x = x0 + c * (col_w + 48)
        d.text((x, y_top), f"{c + 1}. 인쇄면 메모", font=head, fill=ink)
        d.line([x, y_top + 42, x + col_w, y_top + 42], fill=line, width=2)
        y = y_top + 60
        li = 0
        while y < H - 120:
            li += 1
            n = int(rng.integers(8, 15))
            txt = " ".join(words[int(rng.integers(0, len(words)))] for _ in range(n))
            txt = f"({c * 40 + li:02d}) " + txt + "."
            # 줄바꿈
            cur = ""
            for ch in txt:
                if d.textlength(cur + ch, font=body) > col_w and cur:
                    d.text((x, y), cur, font=body, fill=ink)
                    y += 31
                    cur = ch
                else:
                    cur += ch
            if cur:
                d.text((x, y), cur, font=body, fill=ink)
                y += 31
            y += 3
        # 열 사이 세로 괘선
        if c < cols - 1:
            d.line([x + col_w + 24, y_top, x + col_w + 24, H - 110], fill=line, width=2)

    # 아래 표 + 1px 잔글씨
    ty = H - 208
    d.line([120, ty - 22, W - 120, ty - 22], fill=ink, width=3)
    for i in range(5):
        d.line([120, ty + i * 30, W - 120, ty + i * 30], fill=line, width=1)
    cells = ["구분", "4K 원본", "1080p", "차이", "이 화면", "화소 829만", "207만", "622만", "화면 크기"]
    for i, cell in enumerate(cells):
        d.text((128 + (i % 3) * col_w, ty + (i // 3) * 30 + 4), cell, font=small, fill=ink2)
    d.text((120, H - 86), "인쇄면의 모든 글자·괘선·점은 scripts/make_scenes.py 가 수학 규칙으로 그렸습니다. 외부 사진 없음.", font=small, fill=ink2)
    arr = np.asarray(img, np.float32)
    arr += rng.normal(0.0, 1.6, (H, W, 1)).astype(np.float32)
    return arr


# ---------------------------------------------------------------------------
# 4. 건축 창살 — 벽돌·창틀·창살·난간·처마 홈
# ---------------------------------------------------------------------------
def scene_architecture() -> np.ndarray:
    rng = np.random.default_rng(20261226)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # 하늘(위 1/6) → 건물
    img = np.zeros((H, W, 3), np.float32)
    horizon = int(H * 0.16)
    sky = np.zeros((H, W, 3), np.float32)
    sky[..., 0] = 150 + 70 * (1 - yy / horizon)
    sky[..., 1] = 178 + 50 * (1 - yy / horizon)
    sky[..., 2] = 208 + 30 * (1 - yy / horizon)
    stone = np.zeros((H, W, 3), np.float32)
    # 돌벽 기본 톤 + 벽돌 결
    bw, bh = 96, 40
    row = (yy // bh).astype(np.int32)
    off = (row % 2) * (bw // 2)
    bx = ((xx + off) // bw).astype(np.int32)
    mortar_y = (yy % bh) < 3
    mortar_x = ((xx + off) % bw) < 3
    v = 0.78 + 0.22 * rng.random((row.max() + 1, bx.max() + 1)).astype(np.float32)[row, bx]
    stone[..., 0] = 176 * v; stone[..., 1] = 158 * v; stone[..., 2] = 136 * v
    stone[mortar_y | mortar_x] = (120, 108, 94)
    img[:] = stone

    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # 하늘
    d.rectangle([0, 0, W, horizon], fill=(168, 196, 222))
    for i in range(14):  # 구름 가는 결
        cy = int(rng.integers(20, horizon - 20))
        d.line([0, cy, W, cy + int(rng.integers(-6, 6))], fill=(190 + i, 210 + i // 2, 230), width=2)

    # 처마(코니스) — 홈줄 + 치식(dentil)
    cy0 = horizon
    d.rectangle([0, cy0, W, cy0 + 46], fill=(122, 108, 92))
    d.rectangle([0, cy0 + 46, W, cy0 + 58], fill=(94, 82, 70))
    for x in range(0, W, 48):
        d.rectangle([x + 6, cy0 + 58, x + 30, cy0 + 92], fill=(148, 134, 116))
        d.rectangle([x + 6, cy0 + 58, x + 12, cy0 + 92], fill=(112, 100, 86))

    # 창 격자: 6층 × 8열 (원근 살짝)
    cols, floors = 8, 5
    top = cy0 + 130
    gap_y = 140
    win_w, win_h = 356, 300
    margin_x = 168
    gap_x = 44
    for fl in range(floors):
        wy = top + fl * (win_h + gap_y)
        for c in range(cols):
            wx = margin_x + c * (win_w + gap_x)
            # 창틀
            d.rectangle([wx - 14, wy - 14, wx + win_w + 14, wy + win_h + 14], fill=(70, 60, 52))
            d.rectangle([wx - 8, wy - 8, wx + win_w + 8, wy + win_h + 8], fill=(206, 194, 172))
            # 유리: 하늘 반사 그라데이션 + 실내 어둠
            for k in range(0, 40):
                yy0 = wy + int(k * win_h / 40)
                t = k / 39.0
                if t < 0.45:
                    col = (int(88 + 70 * t), int(110 + 78 * t), int(138 + 70 * t))
                else:
                    col = (int(28 + 14 * (1 - t)), int(32 + 14 * (1 - t)), int(42 + 14 * (1 - t)))
                d.line([wx + 10, yy0, wx + win_w - 10, yy0], fill=col)
            # 창살: 세로 2·가로 2 + 미세 창살 6
            d.rectangle([wx + win_w // 2 - 5, wy, wx + win_w // 2 + 5, wy + win_h], fill=(222, 212, 190))
            d.rectangle([wx, wy + win_h // 2 - 5, wx + win_w, wy + win_h // 2 + 5], fill=(222, 212, 190))
            for s in range(1, 6):
                sx = wx + int(win_w * s / 6)
                d.line([sx, wy, sx, wy + win_h], fill=(196, 186, 166), width=2)
            for s in range(1, 4):
                sy = wy + int(win_h * s / 4)
                d.line([wx, sy, wx + win_w, sy], fill=(196, 186, 166), width=2)
            # 창턱 + 처마 그늘
            d.rectangle([wx - 22, wy + win_h + 12, wx + win_w + 22, wy + win_h + 28], fill=(212, 200, 178))
            d.rectangle([wx - 22, wy + win_h + 28, wx + win_w + 22, wy + win_h + 34], fill=(96, 84, 72))
            # 난간(창 아래) — 가는 세로 살 18개
            ry = wy + win_h + 46
            d.rectangle([wx - 10, ry, wx + win_w + 10, ry + 6], fill=(64, 56, 48))
            for s in range(0, 19):
                sx = wx - 6 + int(s * (win_w + 12) / 18)
                d.line([sx, ry + 6, sx, ry + 46], fill=(64, 56, 48), width=2)
            d.rectangle([wx - 10, ry + 46, wx + win_w + 10, ry + 52], fill=(64, 56, 48))
            # 실내 불빛 한 점
            if (fl * 7 + c * 3) % 5 == 0:
                d.ellipse([wx + win_w * 0.62, wy + win_h * 0.42, wx + win_w * 0.72, wy + win_h * 0.54],
                          fill=(236, 206, 134))

    arr = np.asarray(im, np.float32)
    # 벽돌 결 위에 미세 잡음 + 세로 배수 얼룩
    arr += rng.normal(0.0, 6.5, (H, W, 1)).astype(np.float32)
    streak = (np.sin(xx * 0.021) * np.sin(xx * 0.087)) * 9.0
    arr += streak[..., None]
    # 왼쪽 아래 그늘(원근)
    shade = 1.0 - 0.16 * np.clip((yy / H - 0.3), 0, 1)
    return arr * shade[..., None]


# ---------------------------------------------------------------------------
# 5. 기요셰 문양 — 지폐식 정밀 곡선(사인 합성) 로제트 + 테두리 물결
# ---------------------------------------------------------------------------
def scene_guilloche() -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W * 0.5, H * 0.52
    dx, dy = xx - cx, yy - cy
    r = np.sqrt(dx * dx + dy * dy)
    th = np.arctan2(dy, dx)
    base = np.full((H, W, 3), (242, 236, 222), np.float32)

    def band(field, width=0.14):
        return np.abs(np.sin(field)) < width

    # 큰 로제트 (청록)
    f1 = r * 0.055 + 9.0 * np.sin(7 * th + r * 0.012) + 4.5 * np.sin(19 * th) + 2.0 * np.sin(43 * th)
    m1 = band(f1, 0.12) & (r < H * 0.48)
    base[m1] = (24, 72, 82)
    # 안쪽 두 번째 로제트 (붉은)
    f2 = r * 0.085 - 6.0 * np.sin(13 * th) + 3.0 * np.sin(29 * th + r * 0.02)
    m2 = band(f2, 0.10) & (r < H * 0.26)
    base[m2] = (152, 46, 30)
    # 아주 가는 세 번째 로제트 (금색)
    f3 = r * 0.19 + 5.0 * np.sin(23 * th) + 2.0 * np.sin(59 * th)
    m3 = band(f3, 0.09) & (r < H * 0.17)
    base[m3] = (150, 118, 40)
    # 중심 원 + 작은 별
    m0 = (r < 26)
    base[m0] = (24, 72, 82)
    # 테두리: 위·아래 물결 띠 (사인 합성)
    for k, amp in enumerate([26, 18, 12, 8]):
        yc = 120 + k * 26
        w = 0.030 - k * 0.004
        wave = 0.045 * np.sin(xx * 0.011 + k * 0.7) + 0.016 * np.sin(xx * 0.037 + k)
        m = (np.abs((yy - yc) - amp * wave) < 2.2)
        base[m] = (24, 72, 82) if k % 2 == 0 else (152, 46, 30)
        yc2 = H - 120 - k * 26
        m2b = (np.abs((yy - yc2) - amp * wave) < 2.2)
        base[m2b] = (24, 72, 82) if k % 2 == 0 else (152, 46, 30)
    for k in range(4):
        xc = 120 + k * 26
        wave = 0.045 * np.sin(yy * 0.011 + k * 0.7) + 0.016 * np.sin(yy * 0.037 + k)
        m = (np.abs((xx - xc) - 18 * wave) < 2.2)
        base[m] = (24, 72, 82) if k % 2 == 0 else (152, 46, 30)
        xc2 = W - 120 - k * 26
        m2b = (np.abs((xx - xc2) - 18 * wave) < 2.2)
        base[m2b] = (24, 72, 82) if k % 2 == 0 else (152, 46, 30)
    # 미세 격자 결(종이 섬유)
    rng = np.random.default_rng(20261227)
    base += rng.normal(0.0, 2.4, (H, W, 1)).astype(np.float32)
    return base


def main() -> None:
    print("화질 시험지 5종 (3840×2160) 생성 →", OUT)
    _save(scene_fabric(), "scene-1.webp")
    _save(scene_leaves(), "scene-2.webp")
    _save(scene_text(), "scene-3.webp")
    _save(scene_architecture(), "scene-4.webp")
    _save(scene_guilloche(), "scene-5.webp")


if __name__ == "__main__":
    main()
