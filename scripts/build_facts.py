#!/usr/bin/env python3
"""숨은 사실 5개(data/facts.json)를 GenRank.com 원문 462편과 공식 고객센터 대조(data/official.json)로 만든다.

  python3 scripts/build_facts.py --raw-dir ../../2026-12-23-genrank-v8/raw/video
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from genrank import facts as FACTS  # noqa: E402

KST = timezone(timedelta(hours=9))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default=str(ROOT.parent / ".." / "2026-12-23-genrank-v8" / "raw" / "video"))
    ap.add_argument("--fourk", default=str(ROOT / "data" / "fourk.json"))
    ap.add_argument("--official", default=str(ROOT / "data" / "official.json"))
    ap.add_argument("--out", default=str(ROOT / "data" / "facts.json"))
    args = ap.parse_args()

    fourk = json.loads(Path(args.fourk).read_text(encoding="utf-8"))
    official = json.loads(Path(args.official).read_text(encoding="utf-8"))
    data = FACTS.build_facts_from_raw(Path(args.raw_dir).resolve(), fourk, official,
                                      generated_at=datetime.now(KST).isoformat(timespec="seconds"))
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"facts.json → {out} ({out.stat().st_size / 1024:.0f} KB)")
    for n in ("1", "2", "3", "4", "5"):
        f = data["facts"][n]
        print(f"  #{n} {f['sentence']}")
    f3 = data["facts"]["3"]
    print(f"     #3 안의 대조: recommended {f3['recommended_responses']} · mentioned_limit {f3['mentioned_limit']} "
          f"· claimed_mobile_4k {f3['claimed_mobile_4k']}")


if __name__ == "__main__":
    main()
