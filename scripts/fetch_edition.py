#!/usr/bin/env python3
"""GenRank.com API v2에서 이번 주 「내 구독 점검」 에디션을 받아 data/edition.json 으로 저장한다.

실제 구현은 `genrank/edition_builder.py` 에 있다 (같은 코드를 `/api/cron/weekly-edition` 주간
자동 갱신도 쓴다). 이 파일은 개발용 CLI 래퍼다.

실행:
  GENRANK_API_KEY=... python3 scripts/fetch_edition.py            # 새로 받기
  python3 scripts/fetch_edition.py --raw-dir ../tmp/api_raw       # 받아 둔 원본으로 재가공
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from genrank.edition_builder import build_edition, write_edition  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default=str(ROOT.parent / "tmp" / "api_raw"))
    ap.add_argument("--force", action="store_true", help="원본 캐시를 무시하고 새로 받는다")
    ap.add_argument("--out", default=str(ROOT / "data" / "edition.json"))
    ap.add_argument("--no-raw", action="store_true")
    args = ap.parse_args()
    raw_dir = None if args.no_raw else Path(args.raw_dir)

    edition = build_edition(raw_dir=raw_dir, force=args.force)
    out = Path(args.out)
    size, nq = write_edition(edition, out)
    print(f"저장: {out} ({size / 1024:.0f} KB) · 주차 {edition.get('week_start')} · "
          f"카테고리 {len(edition.get('categories', {}))} · 구독 {len(edition.get('entities', {}))} · 질문 {nq}")


if __name__ == "__main__":
    main()
