"""GenRank.com API v2 → 주간 에디션 스냅샷(data/edition.json) 빌더.

`scripts/fetch_edition.py`(CLI)와 주간 자동 갱신(`/api/cron/weekly-edition`)이 같은 코드를 쓴다.
쓰는 API 경로 (모두 GET, language=ko, Authorization: Bearer $GENRANK_API_KEY):
  /models, /runs
  /entities/{slug}/overview                      (구독 16종 + ChatGPT·Claude)
  /categories/{key}/rankings?limit=50
  /categories/{key}/matrix?limit=50&pin=...      (50위 밖 구독도 pin으로 포함)
  /categories/{key}/questions?limit=50
  /categories/{key}/citations?limit=10&urls=0
  /questions/{slug}/results                      (활성 질문 전부 · 응답 원문 response_text 포함 — v7 「다녀왔습니다」가 '확인하세요' 문장과 가격 숫자를 원문에서 직접 추출)
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

try:  # Vercel 함수에서는 requests, 로컬 CLI에서도 requests
    import requests
except Exception:  # pragma: no cover
    requests = None

from .config import CATEGORIES, MODEL_SHORT, PRESETS, RELATED_ENTITIES

KST = timezone(timedelta(hours=9))
DEFAULT_API_BASE = "https://www.genrank.com/api/v2"
MIN_INTERVAL = 2.15  # 분당 30건 한도 아래로 머문다

_last_call = 0.0


def _pace(min_interval: float) -> None:
    global _last_call
    wait = min_interval - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()


def api_get(path: str, params, raw_dir: Path | None, force: bool, name: str,
            api_key: str | None = None, api_base: str | None = None,
            pacing: float = MIN_INTERVAL, log=print):
    """GET 한 번. raw_dir가 있으면 원본 응답을 파일로 캐시해 두고 재사용한다."""
    if raw_dir is not None:
        raw_file = Path(raw_dir) / f"{name}.json"
        if raw_file.is_file() and not force:
            return json.loads(raw_file.read_text(encoding="utf-8"))
    key = (api_key or os.environ.get("GENRANK_API_KEY", "")).strip()
    if not key:
        raise RuntimeError("GENRANK_API_KEY 환경변수(또는 --raw-dir)가 필요합니다.")
    base = (api_base or os.environ.get("GENRANK_API_BASE") or DEFAULT_API_BASE).rstrip("/")
    if isinstance(params, list):
        pairs = [("language", "ko"), *params]
    else:
        pairs = [("language", "ko"), *(params or {}).items()]
    url = f"{base}{path}"
    if requests is None:
        raise RuntimeError("requests 패키지가 필요합니다.")
    for attempt in range(5):
        _pace(pacing)
        resp = requests.get(url, params=pairs,
                            headers={"Authorization": f"Bearer {key}", "Accept": "application/json",
                                     "User-Agent": "NaeGudokJeomgeom-edition-builder/1.1"},
                            timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            if raw_dir is not None:
                raw_dir = Path(raw_dir)
                raw_dir.mkdir(parents=True, exist_ok=True)
                (raw_dir / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return data
        if resp.status_code == 429:
            wait = float(resp.headers.get("Retry-After") or 20)
            log(f"  429 {path} — {wait:.0f}s 대기 후 재시도 ({attempt + 1}/5)")
            time.sleep(max(wait, 5))
            continue
        raise RuntimeError(f"GenRank API 오류 {resp.status_code} {path}: {resp.text[:300]}")
    raise RuntimeError(f"GenRank API 재시도 초과: {path}")


def clean_excerpt(text: str | None, limit: int = 420) -> str:
    if not text:
        return ""
    t = text.replace("\r", "\n")
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"[#>*_`|]+", " ", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > limit:
        cut = t[: limit - 1]
        idx = max(cut.rfind(" "), cut.rfind("."), cut.rfind(","))
        if idx > limit * 0.6:
            cut = cut[: idx + 1]
        t = cut.rstrip() + "…"
    return t


def build_edition(api_key: str | None = None, raw_dir: Path | None = None, force: bool = True,
                  api_base: str | None = None, pacing: float = MIN_INTERVAL, log=print) -> dict:
    """GenRank.com API v2 응답으로 이번 주 에디션 dict를 만든다."""
    def get(path, params, name):
        return api_get(path, params, raw_dir, force, name, api_key=api_key, api_base=api_base,
                       pacing=pacing, log=log)

    log(f"GenRank.com API → edition ({api_base or DEFAULT_API_BASE})")
    models = get("/models", {}, "models")
    runs = get("/runs", {}, "runs")

    surfaces = [{
        "model_id": m["model_id"], "name": m["name"], "provider": m.get("provider"),
        "weight": m.get("weight"), "collection": m.get("collection"),
        "short": MODEL_SHORT.get(m["model_id"], m["name"]),
    } for m in models.get("models", []) if m.get("weight")]
    surface_ids = {s["model_id"] for s in surfaces}

    completed = [r for r in runs.get("runs", []) if r.get("scope") == "national" and r.get("language") in ("ko", None)
                 and r.get("status") == "completed"]
    completed.sort(key=lambda r: r.get("week_start") or "", reverse=True)
    latest_run = completed[0] if completed else {}
    week_start = latest_run.get("week_start")

    # ------------------------------------------------------------------ 엔티티
    entities = {}
    for p in PRESETS:
        log(f" · 구독 {p['key']} ({p['entity']})")
        ov = get(f"/entities/{quote(p['entity'])}/overview", {}, f"overview_{p['key']}")
        e = ov.get("entity", {})
        cats = [{
            "key": c["key"], "name_ko": c.get("name_ko"), "rank": c.get("rank"), "total": c.get("total"),
            "score": c.get("score"), "mentions_4w": c.get("mentions_4w"), "questions": c.get("questions"),
        } for c in ov.get("categories", [])
            if c.get("key") in {c2["key"] for c2 in CATEGORIES} or (c.get("rank") or 999) <= 5]
        ov_questions = []
        for q in ov.get("questions", [])[:10]:
            ov_questions.append({
                "slug": q.get("slug"), "text": q.get("text"), "status": q.get("status"),
                "inclusion_rate_4w": q.get("inclusion_rate_4w"), "mean_rank": q.get("mean_rank"),
                "models": [{"model_id": m.get("model_id"), "trials": m.get("trials"), "mentions": m.get("mentions"),
                            "mean_rank": m.get("mean_rank")} for m in q.get("models", []) if m.get("model_id") in surface_ids],
            })
        entities[p["key"]] = {
            "key": p["key"],
            "entity": {
                "id": e.get("id"), "slug": e.get("slug"), "name": e.get("name"), "type": e.get("type"),
                "aliases": e.get("aliases") or [], "website": e.get("website"), "description": e.get("description"),
                "score_summary": e.get("score_summary") or {},
            },
            "categories": cats,
            "questions": ov_questions,
            "co_mentions": [{
                "id": c.get("id"), "slug": c.get("slug"), "name": c.get("name"), "answers": c.get("answers"),
                "questions": c.get("questions"), "surfaces": c.get("surfaces"),
            } for c in ov.get("co_mentions", [])[:16]],
            "sources": [{
                "domain": s.get("domain"), "type": s.get("type"), "answers": s.get("answers"),
                "questions": s.get("questions"), "surfaces": s.get("surfaces"),
            } for s in ov.get("sources", [])[:10]],
            "trend": [{
                "category": {"key": t["category"]["key"], "name_ko": t["category"].get("name_ko")},
                "points": [{"week_start": pt.get("week_start"), "rank": pt.get("rank"), "total": pt.get("total")}
                           for pt in t.get("points", [])],
            } for t in ov.get("trend", [])[:3]],
            "primary_category": p["category"],
        }

    # ------------------------------------------------------------------ 관련 서비스 본체
    related = {}
    for r in RELATED_ENTITIES:
        log(f" · 관련 서비스 {r['key']} ({r['entity']})")
        ov = get(f"/entities/{quote(r['entity'])}/overview", {}, f"overview_{r['key']}")
        e = ov.get("entity", {})
        related[r["key"]] = {
            "key": r["key"], "for": r["for"], "note": r["note"], "preset": r.get("preset"),
            "entity": {"id": e.get("id"), "slug": e.get("slug"), "name": e.get("name"), "description": e.get("description"),
                       "website": e.get("website"), "score_summary": e.get("score_summary") or {}},
            "categories": [{"key": c["key"], "name_ko": c.get("name_ko"), "rank": c.get("rank"), "total": c.get("total"),
                            "mentions_4w": c.get("mentions_4w"), "questions": c.get("questions")}
                           for c in ov.get("categories", []) if c.get("key") in {c2["key"] for c2 in CATEGORIES}],
        }

    # ------------------------------------------------------------------ 카테고리
    categories = {}
    questions_index = {}
    for cat in CATEGORIES:
        key = cat["key"]
        log(f" · 카테고리 {key}")
        rankings = get(f"/categories/{quote(key)}/rankings", {"limit": 50}, f"rankings_{key}")
        pins = [e["entity"]["id"] for e in entities.values() if e["primary_category"] == key and e["entity"].get("id")]
        matrix_params: list[tuple[str, str]] = [("limit", "50")] + [("pin", pid) for pid in pins[:5]]
        matrix = get(f"/categories/{quote(key)}/matrix", matrix_params, f"matrix_{key}")
        cq = get(f"/categories/{quote(key)}/questions", {"limit": 50}, f"questions_{key}")
        citations = get(f"/categories/{quote(key)}/citations", {"limit": 10, "urls": 0}, f"citations_{key}")

        active_questions = []
        for q in cq.get("questions", []):
            if q.get("status") != "active":
                continue
            active_questions.append({
                "slug": q["slug"], "text": q["text"], "intent": q.get("intent"),
                "weeks_measured": q.get("weeks_measured"), "status": q.get("status"),
            })
            questions_index[q["slug"]] = {"slug": q["slug"], "text": q["text"], "categories": [key]}

        categories[key] = {
            "key": key,
            "name": cat["name"],
            "short": cat["short"],
            "note": cat["note"],
            "week_start": rankings.get("week_start"),
            "previous_week": rankings.get("previous_week"),
            "methodology_version": rankings.get("methodology_version"),
            "total_brands": rankings.get("total"),
            "question_count": len(active_questions),
            "rankings": [{
                "id": r["id"], "slug": r["slug"], "name": r["name"], "rank": r["rank"],
                "score": r.get("score"), "previous_rank": r.get("previous_rank"),
            } for r in rankings.get("rankings", [])],
            "matrix": {
                "window": matrix.get("window"),
                "surfaces": [{
                    "model_id": s["model_id"], "name": s.get("name"), "weight": s.get("weight"),
                    "short": MODEL_SHORT.get(s["model_id"], s.get("name")),
                } for s in matrix.get("surfaces", [])],
                "rows": [{
                    "id": r["id"], "slug": r["slug"], "name": r["name"], "rank": r.get("rank"),
                    "pinned": r.get("pinned", False),
                    "cells": [{"model_id": c["model_id"], "trials": c["trials"], "mentions": c["mentions"]}
                              for c in r.get("cells", [])],
                    "total": r.get("total"),
                } for r in matrix.get("rows", [])],
            },
            "questions": active_questions,
            "citations": {
                "week_start": citations.get("week_start"),
                "domains": [{
                    "domain": d["domain"], "type": d.get("type"), "responses": d.get("responses"),
                    "questions": d.get("questions"), "models": d.get("models"),
                } for d in citations.get("domains", [])[:10]],
            },
        }

    # ------------------------------------------------------------------ 질문
    questions = {}
    preset_entity_ids = {e["entity"]["id"]: k for k, e in entities.items() if e["entity"].get("id")}
    for slug, meta in questions_index.items():
        log(f" · 질문 {slug}")
        qr = get(f"/questions/{quote(slug)}/results", {}, f"q_{slug}")
        qmeta = qr.get("question", {})
        responses = []
        for r in qr.get("responses", []):
            responses.append({
                "model_id": r.get("model_id"), "status": r.get("status"),
                "measured_at": r.get("measured_at"), "week_start": r.get("week_start"),
                "entities": [{"id": x.get("id"), "slug": x.get("slug"), "name": x.get("name"), "rank": x.get("rank")}
                             for x in (r.get("entities") or [])[:12]],
                "citations": [{"url": c.get("url"), "domain": c.get("domain"), "title": c.get("title"),
                               "type": c.get("type")} for c in (r.get("citations") or [])[:8]],
                "excerpt": clean_excerpt(r.get("response_text")),
                "response_text": r.get("response_text") or "",
            })
        cells = (qr.get("cells_4w") or {}).get("cells") or []
        preset_cells: dict[str, list] = {}
        for c in cells:
            k = preset_entity_ids.get(c.get("entity_id"))
            if k:
                preset_cells.setdefault(k, []).append({
                    "model_id": c.get("model_id"), "trials": c.get("trials"),
                    "mentions": c.get("mentions"), "mean_rank": c.get("mean_rank"),
                })
        questions[slug] = {
            "slug": slug,
            "text": qmeta.get("text") or meta["text"],
            "categories": qmeta.get("categories") or meta["categories"],
            "status": qmeta.get("status"),
            "week_start": qr.get("week_start"),
            "methodology_version": qr.get("methodology_version"),
            "models": [{"model_id": m["model_id"], "name": m.get("name"), "provider": m.get("provider")}
                       for m in qr.get("models", [])],
            "responses": responses,
            "entities": [{"id": x.get("id"), "slug": x.get("slug"), "name": x.get("name")}
                         for x in (qr.get("entities") or [])[:16]],
            "preset_cells": preset_cells,
        }

    edition = {
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "week_start": week_start,
        "previous_week": categories[CATEGORIES[0]["key"]]["previous_week"],
        "methodology_version": categories[CATEGORIES[0]["key"]]["methodology_version"],
        "attribution": "출처: GenRank.com",
        "models": surfaces,
        "runs": [{"week_start": r.get("week_start"), "status": r.get("status"), "questions_total": r.get("questions_total"),
                  "completed_at": r.get("completed_at")} for r in completed[:3]],
        "categories": categories,
        "entities": entities,
        "related": related,
        "questions": questions,
    }
    return edition


def write_edition(edition: dict, out: Path) -> tuple[int, int]:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(edition, ensure_ascii=False, separators=(",", ":"))
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(out)
    return len(text.encode("utf-8")), len(edition.get("questions", {}))
