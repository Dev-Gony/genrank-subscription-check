"""주간 자동 갱신 — 새 측정 주가 나오면 저장 스냅샷을 다시 읽어 갱신한다.

흐름 (`GET /api/cron/weekly-edition`, Vercel Cron 매일 04:00 KST + 수동 호출):
  1) GET /runs 로 GenRank.com 최신 완료 주(한국어·national)를 확인
  2) 저장 스냅샷 주보다 새로우면 → 같은 API 경로로 에디션을 다시 받아 캐시 폴더에 edition.json 저장
  3) 앱의 현재 Edition을 새것으로 바꿔 그 요청부터 새 주 화면을 서빙 (서버는 캐시의 edition.json을 우선 읽는다)
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .client import AuthError, CacheStore, GenRankError, LiveGenRankClient
from .config import Settings
from .edition import KST, Edition
from .edition_builder import build_edition, write_edition


def cache_edition_path(settings: Settings) -> Path:
    return Path(settings.cache_dir) / "edition.json"


def latest_completed_week(settings: Settings) -> str | None:
    client = LiveGenRankClient(settings.api_key, settings.api_base, CacheStore(settings.cache_dir),
                               timeout=settings.timeout)
    runs = client.runs().data
    completed = [r for r in runs.get("runs", [])
                 if r.get("scope") == "national" and r.get("language") in ("ko", None)
                 and r.get("status") == "completed" and r.get("week_start")]
    completed.sort(key=lambda r: r["week_start"], reverse=True)
    return completed[0]["week_start"] if completed else None


def load_cached_edition(cache_dir: str | Path, bundled: Edition) -> Edition:
    """캐시 폴더에 번들보다 새 주의 edition.json이 있으면 그것을 읽는다."""
    try:
        p = Path(cache_dir) / "edition.json"
        if p.is_file():
            cached = Edition(json.loads(p.read_text(encoding="utf-8")))
            if cached.week_start and cached.week_start >= bundled.week_start:
                return cached
    except Exception:
        pass
    return bundled


def cache_fourk_path(settings: Settings) -> Path:
    return Path(settings.cache_dir) / "fourk.json"


def load_cached_fourk(cache_dir: str | Path, bundled: dict) -> dict:
    """캐시 폴더에 번들보다 새 주의 fourk.json(4K 집계)이 있으면 그것을 읽는다."""
    try:
        p = Path(cache_dir) / "fourk.json"
        if p.is_file():
            cached = json.loads(p.read_text(encoding="utf-8"))
            latest = (cached.get("weekly") or {}).get("latest_week") or ""
            b_latest = (bundled.get("weekly") or {}).get("latest_week") or ""
            if latest and latest >= b_latest and cached.get("totals") is not None:
                return cached
    except Exception:
        pass
    return bundled


def write_cached_fourk(data: dict, path: str | Path) -> int:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False)
    p.write_text(text, encoding="utf-8")
    return len(text)


def refresh_if_newer(settings: Settings, current: Edition, log=print) -> tuple[Edition, dict]:
    """최신 주를 확인하고, 새 주면 재빌드. (Edition, status dict) 반환."""
    out = {
        "checked_at": datetime.now(KST).isoformat(timespec="seconds"),
        "edition_week": current.week_start,
        "latest_api_week": None,
        "action": "no_api_key",
        "rebuilt": False,
    }
    if not settings.has_key:
        return current, out
    try:
        latest = latest_completed_week(settings)
        out["latest_api_week"] = latest
        if not latest:
            out["action"] = "no_runs"
            return current, out
        if latest <= current.week_start:
            out["action"] = "up_to_date"
            return current, out
        log(f"새 측정 주 감지: {current.week_start} → {latest} · GenRank.com API에서 다시 받습니다")
        data = build_edition(api_key=settings.api_key, raw_dir=None, force=True, api_base=settings.api_base, log=log)
        new_ed = Edition(data)
        size, nq = write_edition(data, cache_edition_path(settings))
        out.update({
            "action": "rebuilt", "rebuilt": True, "edition_week": new_ed.week_start,
            "previous_edition_week": current.week_start, "bytes": size, "questions": nq,
        })
        return new_ed, out
    except AuthError:
        out["action"] = "auth_error"
        out["error"] = "GenRank.com API 키가 없거나 만료됐어요."
        return current, out
    except GenRankError as exc:
        out["action"] = "api_error"
        out["error"] = exc.message
        return current, out
    except Exception as exc:  # noqa: BLE001
        out["action"] = "error"
        out["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        return current, out
