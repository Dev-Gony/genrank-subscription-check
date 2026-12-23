#!/usr/bin/env python3
"""문제 사진 5장(static/scenes/scene-1..5.webp)을 직접 촬영한 실사 사진 3장에서 만든다.

원본: work/.../attachments/2026-12-23/ 의 직접 촬영 사진 3장(1536×2048 JPEG)
  - 63723…jpg  고양이 털 + 붉은 잎맥 + 회색 거친 벽   → scene-1(전체 구도), scene-4(털·잎맥 클로즈업)
  - 63818…jpg  철망 너머 기차 선로 + 송전선 + 자갈    → scene-2(선로·자갈), scene-5(철골·선로 디테일)
  - 63821…jpg  순천역 간판 + 철골 격자                 → scene-3(간판 상단 크롭 — 하단 차량·번호판 제외)

처리: 16:9 로 자르고 3840×2160 으로 리샘플링(Pillow LANCZOS) → 새 이미지로 저장(EXIF·메타데이터 없음).
사람 얼굴이 보이는 사진 2장은 쓰지 않는다.

  python3 scripts/build_scenes.py --src-dir ../../attachments/2026-12-23
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "static" / "scenes"
W, H = 3840, 2160

# (출력 파일, 원본 파일 이름, 크롭 상자(x0, y0, x1, y1) in 1536×2048)
SPECS = [
    ("scene-1.webp", "63723-e11379a3917f41c38577a210823aedd1.jpg", (0, 700, 1536, 1564)),      # 고양이+붉은 잎+회색 벽 전체
    ("scene-4.webp", "63723-e11379a3917f41c38577a210823aedd1.jpg", (250, 780, 1536, 1503)),    # 고양이 털·붉은 잎맥 클로즈업
    ("scene-2.webp", "63818-25c42a2c23cc4197808fac3f78cb0b00.jpg", (0, 900, 1536, 1764)),      # 선로·자갈·송전선·먼 산
    ("scene-5.webp", "63818-25c42a2c23cc4197808fac3f78cb0b00.jpg", (180, 1080, 1380, 1755)),  # 철골·선로 디테일 클로즈업
    ("scene-3.webp", "63821-693506e52aff483682da7f04086735fe.jpg", (0, 190, 1536, 1054)),      # 순천역 간판 상단 — 하단 차량·번호판 완전 제외
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-dir", default=str(ROOT.parents[2] / "attachments" / "2026-12-23"))
    args = ap.parse_args()
    src = Path(args.src_dir).resolve()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for out_name, src_name, box in SPECS:
        p = src / src_name
        if not p.is_file():
            raise SystemExit(f"원본 사진이 없습니다: {p}")
        im = Image.open(p).convert("RGB")
        sw, sh = im.size
        x0, y0, x1, y1 = box
        if not (0 <= x0 < x1 <= sw and 0 <= y0 < y1 <= sh):
            raise SystemExit(f"크롭 상자가 원본 밖입니다: {out_name} {box} (원본 {sw}×{sh})")
        cw, ch = x1 - x0, y1 - y0
        ratio = cw / ch
        if abs(ratio - 16 / 9) > 0.01:
            raise SystemExit(f"16:9 가 아닙니다: {out_name} {cw}×{ch} ({ratio:.3f})")
        crop = im.crop(box)
        # 새 이미지로 리샘플링 — EXIF·메타데이터를 옮기지 않는다.
        out = crop.resize((W, H), Image.Resampling.LANCZOS)
        dest = OUT_DIR / out_name
        out.save(dest, format="WEBP", quality=84, method=6)
        # 확인: 다시 열어 크기와 EXIF 0 을 점검
        chk = Image.open(dest)
        exif_len = len(chk.getexif() or {})
        print(f"{out_name}: {sw}×{sh} → crop {cw}×{ch} ({x0},{y0},{x1},{y1}) → {chk.size[0]}×{chk.size[1]} "
              f"{chk.format} · {dest.stat().st_size / 1024:.0f} KB · EXIF {exif_len}")
        if chk.size != (W, H):
            raise SystemExit(f"출력 크기가 다릅니다: {chk.size}")
        if exif_len != 0:
            raise SystemExit(f"EXIF 가 남아 있습니다: {out_name}")


if __name__ == "__main__":
    main()
