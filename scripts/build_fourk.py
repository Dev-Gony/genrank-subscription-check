#!/usr/bin/env python3
"""「보이는 만큼만」 4K 실측 집계(data/fourk.json)를 GenRank.com API 응답 원문으로 만든다.

받아 둔 원본 폴더(기본: work/2026-12-23-genrank-v8/raw/video)의
`/questions/{slug}/results` 응답 JSON 9주 × 7질문을 읽어 집계한다.

  python3 scripts/build_fourk.py --raw-dir ../../2026-12-23-genrank-v8/raw/video
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from genrank import fourk as F  # noqa: E402

KST = timezone(timedelta(hours=9))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default=str(ROOT.parent / ".." / "2026-12-23-genrank-v8" / "raw" / "video"))
    ap.add_argument("--edition", default=str(ROOT / "data" / "edition.json"))
    ap.add_argument("--out", default=str(ROOT / "data" / "fourk.json"))
    args = ap.parse_args()

    edition = json.loads(Path(args.edition).read_text(encoding="utf-8"))
    raw = Path(args.raw_dir).resolve()
    data = F.build_from_raw(raw, edition, generated_at=datetime.now(KST).isoformat(timespec="seconds"))
    out = Path(args.out)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    t = data["totals"]
    print(f"fourk.json → {out} ({out.stat().st_size / 1024:.0f} KB)")
    print(f"  기간 {data['range']['from']} ~ {data['range']['to']} ({data['range']['weeks']}주)")
    print(f"  답변 {t['responses']} · 4K 언급 {t['hits']} · 서비스 연결 {t['mapped']} · 장점 서술 {t['feature']} · 기기 조건 {t['device']}")
    for s in data["services"]:
        print(f"  · {s['name']:8s} AI {s['of_models']}곳 중 {s['models']}곳 · 답변 {s['responses']} · 4K 웃돈 {s['diff']:,}원 · 질문 {s['slug']}")
    w = data["weekly"]
    print(f"  주간: {w['latest_week']} 새로 4K {w['new_services']} · 빠짐 {w['dropped_services']}")


if __name__ == "__main__":
    main()
