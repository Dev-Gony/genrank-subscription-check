#!/usr/bin/env python3
"""제목용 Noto Serif KR 서브셋(woff2)을 앱에서 쓰는 글자만 모아 만든다.

  python3 scripts/subset_fonts.py
→ static/fonts/NotoSerifKR-subset.woff2 (약 110~130KB)

원본: /usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf (Noto Serif CJK KR, SIL OFL 1.1)
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_CANDIDATES = [
    os.environ.get("OG_SERIF_FONT", ""),
    "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
]


def main() -> None:
    src = next((p for p in SRC_CANDIDATES if p and Path(p).is_file()), None)
    if not src:
        raise SystemExit("Noto Serif CJK 원본 글꼴을 찾지 못했습니다.")
    chars: set[str] = set()
    for f in glob.glob(str(ROOT / "templates" / "*.html")) + [str(ROOT / "static" / "app.js")] + glob.glob(str(ROOT / "genrank" / "*.py")):
        chars.update(Path(f).read_text(encoding="utf-8"))
    ed = json.loads((ROOT / "data" / "edition.json").read_text(encoding="utf-8"))
    vals: list[str] = []
    for e in ed["entities"].values():
        vals += [e["entity"].get("name"), e["entity"].get("description")]
        vals += [c.get("name_ko") for c in e.get("categories", [])]
    for c in ed["categories"].values():
        vals += [c.get("name"), c.get("short"), c.get("note")]
    for q in ed["questions"].values():
        vals.append(q.get("text"))
    for m in ed["models"]:
        vals += [m.get("short"), m.get("name"), m.get("provider")]
    vals.append("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz .,·—–-…“”‘’()[]{}<>/\\|+*=→←▲▼%₩$:;!?~_#@&'\"")
    for v in vals:
        if isinstance(v, str):
            chars.update(v)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        tmp.write("".join(sorted(chars)))
        char_file = tmp.name
    out = ROOT / "static" / "fonts" / "NotoSerifKR-subset.woff2"
    cmd = [sys.executable, "-m", "fontTools.subset", src, f"--text-file={char_file}", "--flavor=woff2",
           f"--output-file={out}", "--layout-features=*", "--no-hinting", "--desubroutinize"]
    subprocess.run(cmd, check=True)
    os.unlink(char_file)
    print(f"서브셋 완성: {out} ({out.stat().st_size / 1024:.0f} KB, 글자 {len(chars)}개)")


if __name__ == "__main__":
    main()
