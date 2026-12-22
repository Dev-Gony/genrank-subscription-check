"""에디션(주간 GenRank.com 스냅샷) 읽기와 파생 계산.

data/edition.json 은 `scripts/fetch_edition.py` 가 GenRank.com API v2 응답으로 만든
측정 주 스냅샷이다. 이 모듈은 원본 응답에서 화면에 필요한 값(언급률, AI별 차이,
순위 변화, 함께 불린 대안, 인용 출처)을 계산하고, 개인 구독표(plan)와 날짜를 엮는다.
"""
from __future__ import annotations

import base64
import calendar
import json
import zlib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from .config import (CATEGORIES, CATEGORY_BY_KEY, GENRANK_CATEGORY_URL, GENRANK_ENTITY_URL,
                     GENRANK_QUESTION_URL, OVERLAP_RULES, PRESET_BY_ENTITY, PRESET_BY_KEY, PRESETS,
                     SEED_PLAN)

KST = timezone(timedelta(hours=9))
WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]


# ---------------------------------------------------------------------------
# 작은 서식 도우미
# ---------------------------------------------------------------------------
def won(n: int | float | None) -> str:
    if n is None:
        return "—"
    return f"{int(round(n)):,}원"


def pct(x: float | None, digits: int = 0) -> str:
    if x is None:
        return "—"
    v = x * 100
    if digits == 0:
        return f"{v:.0f}%"
    return f"{v:.{digits}f}%"


def has_batchim(word: str) -> bool:
    """마지막 글자에 받침이 있는지 (한글·숫자·라틴 문자 근사)."""
    if not word:
        return False
    ch = str(word).strip()[-1]
    o = ord(ch)
    if 0xAC00 <= o <= 0xD7A3:
        return (o - 0xAC00) % 28 != 0
    if ch.isdigit():
        return ch in "013678"
    if ch.isalpha():
        if str(word).strip().upper().endswith(("GPT", "PLUS")):
            return False  # '챗지피티', '플러스'로 읽어 받침이 없다
        return ch.lower() not in "aeiouy"
    return False


def josa(word: str, kind: str) -> str:
    """조사를 알맞은 모양으로 붙인다: eul(을/를), eun(은/는), i(이/가), gwa(과/와), ro(으로/로)."""
    pairs = {"eul": ("을", "를"), "eun": ("은", "는"), "i": ("이", "가"), "gwa": ("과", "와"), "ro": ("으로", "로")}
    a, b = pairs[kind]
    return f"{word}{a if has_batchim(word) else b}"


def date_ko(d: date) -> str:
    return f"{d.month}월 {d.day}일 ({WEEKDAYS[d.weekday()]})"


def date_full_ko(d: date) -> str:
    return f"{d.year}년 {d.month}월 {d.day}일 {WEEKDAYS[d.weekday()]}요일"


def week_range_ko(week_start: str | None) -> str:
    if not week_start:
        return ""
    try:
        start = date.fromisoformat(week_start)
    except ValueError:
        return week_start
    end = start + timedelta(days=6)
    return f"{start.month}월 {start.day}일~{end.month}월 {end.day}일"


def iso_week_label(week_start: str | None) -> str:
    if not week_start:
        return ""
    try:
        d = date.fromisoformat(week_start) + timedelta(days=1)  # 일요일 시작 주 → 그 주 월요일의 ISO 주
    except ValueError:
        return week_start
    y, w, _ = d.isocalendar()
    return f"{y}-{w:02d}주"


# ---------------------------------------------------------------------------
# 에디션
# ---------------------------------------------------------------------------
class Edition:
    def __init__(self, data: dict, path: Path | None = None):
        self.data = data
        self.path = path
        self._insights: dict[str, dict] = {}
        self.presets = PRESETS
        self.preset_by_key = PRESET_BY_KEY
        self.preset_by_entity = PRESET_BY_ENTITY
        # 엔티티 id → 프리셋 key / 관련 서비스 key
        self._by_entity_id: dict[str, str] = {}
        for k, e in data.get("entities", {}).items():
            eid = e.get("entity", {}).get("id")
            if eid:
                self._by_entity_id[eid] = k
        for k, r in (data.get("related") or {}).items():
            eid = r.get("entity", {}).get("id")
            if eid:
                self._by_entity_id.setdefault(eid, f"related:{k}")

    # -- 기본 정보 -----------------------------------------------------------
    @property
    def week_start(self) -> str:
        return self.data.get("week_start") or ""

    @property
    def previous_week(self) -> str:
        return self.data.get("previous_week") or ""

    @property
    def week_label(self) -> str:
        return iso_week_label(self.week_start)

    @property
    def week_range(self) -> str:
        return week_range_ko(self.week_start)

    @property
    def methodology_version(self) -> str:
        return self.data.get("methodology_version") or ""

    @property
    def generated_at(self) -> str:
        return self.data.get("generated_at") or ""

    @property
    def generated_date(self) -> date:
        try:
            return datetime.fromisoformat(self.generated_at).date()
        except ValueError:
            return date.today()

    @property
    def models(self) -> list[dict]:
        return self.data.get("models") or []

    @property
    def categories(self) -> dict:
        return self.data.get("categories") or {}

    @property
    def entities(self) -> dict:
        return self.data.get("entities") or {}

    @property
    def related(self) -> dict:
        return self.data.get("related") or {}

    @property
    def questions(self) -> dict:
        return self.data.get("questions") or {}

    @property
    def runs(self) -> list[dict]:
        return self.data.get("runs") or []

    def model_name(self, model_id: str) -> str:
        for m in self.models:
            if m["model_id"] == model_id:
                return m.get("short") or m.get("name")
        for m in self.questions.values():
            for mm in m.get("models", []):
                if mm["model_id"] == model_id:
                    return mm.get("name") or model_id
        return model_id

    def model_full_name(self, model_id: str) -> str:
        for m in self.models:
            if m["model_id"] == model_id:
                return m.get("name") or model_id
        return model_id

    def category_name(self, key: str) -> str:
        c = self.categories.get(key)
        if c:
            return c.get("name") or CATEGORY_BY_KEY.get(key, {}).get("name", key)
        return CATEGORY_BY_KEY.get(key, {}).get("name", key)

    def category_url(self, key: str) -> str:
        return GENRANK_CATEGORY_URL.format(key=quote(str(key), safe=""))

    def entity_url(self, slug: str) -> str:
        return GENRANK_ENTITY_URL.format(slug=quote(str(slug), safe=""))

    def question_url(self, slug: str) -> str:
        return GENRANK_QUESTION_URL.format(slug=quote(str(slug), safe=""))

    def preset_key_for_entity(self, entity_id: str | None = None, entity_slug: str | None = None,
                              entity_name: str | None = None) -> str | None:
        if entity_id and entity_id in self._by_entity_id:
            k = self._by_entity_id[entity_id]
            return k if not k.startswith("related:") else k
        for p in PRESETS:
            if entity_slug and p["entity"] == entity_slug:
                return p["key"]
            if entity_name and p["name"] == entity_name:
                return p["key"]
        return None

    # -- 카테고리 ------------------------------------------------------------
    def category_view(self, key: str) -> dict | None:
        c = self.categories.get(key)
        if not c:
            return None
        cfg = CATEGORY_BY_KEY.get(key, {})
        rows_by_id = {r["id"]: r for r in c["matrix"]["rows"]}
        surfaces = c["matrix"]["surfaces"]
        rankings = []
        for r in c["rankings"]:
            prev = r.get("previous_rank")
            delta = (prev - r["rank"]) if prev else None
            row = rows_by_id.get(r["id"])
            total = (row or {}).get("total") or {}
            trials = total.get("trials") or 0
            mentions = total.get("mentions") or 0
            pk = self.preset_key_for_entity(entity_id=r["id"])
            rankings.append({
                **r,
                "delta": delta,
                "rate": (mentions / trials) if trials else None,
                "entities_named": mentions,
                "questions_named": None,
                "preset_key": pk if pk and not pk.startswith("related:") else None,
                "genrank_url": self.entity_url(r["slug"]),
            })
        preset_cards = []
        for p in PRESETS:
            if p["category"] != key:
                continue
            ins = self.insight(p["key"])
            preset_cards.append({
                "key": p["key"], "name": p["name"], "price": p["price"],
                "rank": ins["primary"]["rank"], "total": ins["primary"]["total"],
                "delta": ins["primary"]["delta"], "rate": ins["matrix"]["rate"],
                "mentioned_by": ins["matrix"]["mentioned_by"],
            })
        preset_cards.sort(key=lambda x: (x["rank"] or 999))
        return {
            "key": key,
            "name": c["name"],
            "short": c.get("short") or cfg.get("short"),
            "note": c.get("note") or cfg.get("note"),
            "week_start": c.get("week_start") or self.week_start,
            "previous_week": c.get("previous_week"),
            "methodology_version": c.get("methodology_version") or self.methodology_version,
            "total_brands": c.get("total_brands"),
            "question_count": c.get("question_count"),
            "rankings": rankings,
            "rankings_top": rankings[:10],
            "surfaces": surfaces,
            "matrix_rows": [{
                "rank": r.get("rank"), "name": r["name"], "slug": r["slug"], "id": r["id"],
                "cells": r["cells"], "total": r["total"], "preset_key": (
                    (self.preset_key_for_entity(entity_id=r["id"]) or "").replace("related:", "") or None),
            } for r in c["matrix"]["rows"] if r.get("rank")],
            "questions": [{
                **q,
                "has_page": q["slug"] in self.questions,
                "genrank_url": self.question_url(q["slug"]),
            } for q in c.get("questions", [])],
            "citations": c.get("citations", {}).get("domains", []),
            "citations_week": c.get("citations", {}).get("week_start"),
            "genrank_url": self.category_url(key),
            "preset_cards": preset_cards,
        }

    # -- 질문 ----------------------------------------------------------------
    def question_view(self, slug: str) -> dict | None:
        q = self.questions.get(slug)
        if not q:
            return None
        surfaces = self.models
        by_model = {}
        for r in q.get("responses", []):
            by_model[r["model_id"]] = r
        models = []
        for s in surfaces:
            r = by_model.get(s["model_id"]) or {}
            ents = []
            for e in (r.get("entities") or []):
                pk = self.preset_key_for_entity(entity_id=e.get("id"), entity_slug=e.get("slug"), entity_name=e.get("name"))
                if pk and not pk.startswith("related:"):
                    href, external = f"/s/{pk}/", False
                elif pk and pk.startswith("related:"):
                    rel = self.related.get(pk.split(":", 1)[1], {})
                    href = self.entity_url((rel.get("entity") or {}).get("slug") or e.get("slug") or "")
                    external = True
                else:
                    href, external = self.entity_url(e.get("slug") or ""), True
                ents.append({**e, "href": href, "external": external, "preset_key": pk})
            models.append({
                "model_id": s["model_id"], "short": s.get("short") or s.get("name"),
                "name": s.get("name"), "provider": s.get("provider"),
                "status": r.get("status"), "measured_at": r.get("measured_at"),
                "entities": ents,
                "citations": r.get("citations") or [],
                "excerpt": r.get("excerpt") or "",
            })
        # 이 질문에서 내 구독(프리셋)의 언급 — 4주 셀
        preset_rows = []
        for pk, cells in (q.get("preset_cells") or {}).items():
            p = PRESET_BY_KEY.get(pk)
            if not p:
                continue
            trials = sum(c.get("trials") or 0 for c in cells)
            mentions = sum(c.get("mentions") or 0 for c in cells)
            ranks = [c["mean_rank"] for c in cells if c.get("mean_rank")]
            named_by = sum(1 for c in cells if (c.get("mentions") or 0) > 0)
            preset_rows.append({
                "key": pk, "name": p["name"], "price": p["price"],
                "trials": trials, "mentions": mentions,
                "rate": (mentions / trials) if trials else None,
                "named_by": named_by,
                "mean_rank": (sum(ranks) / len(ranks)) if ranks else None,
            })
        preset_rows.sort(key=lambda x: (-(x["rate"] or 0), x["name"]))
        cats = q.get("categories") or []
        return {
            "slug": slug, "text": q.get("text"), "categories": cats,
            "category_views": [{"key": k, "name": self.category_name(k), "url": f"/c/{k}/"} for k in cats if k in self.categories],
            "week_start": q.get("week_start") or self.week_start,
            "methodology_version": q.get("methodology_version") or self.methodology_version,
            "models": models,
            "preset_rows": preset_rows,
            "genrank_url": self.question_url(slug),
            "has_page": True,
        }

    # -- 구독 인사이트 -------------------------------------------------------
    def insight(self, key: str) -> dict:
        if key in self._insights:
            return self._insights[key]
        p = PRESET_BY_KEY[key]
        e = self.entities[key]
        ent = e["entity"]
        cat_key = e["primary_category"]
        cat = self.categories.get(cat_key) or {}
        cfg = CATEGORY_BY_KEY.get(cat_key, {})

        # 카테고리 순위 (overview categories → 50위 밖도 순위를 준다)
        cat_rank = next((c for c in e.get("categories", []) if c["key"] == cat_key), None)
        ranking = next((r for r in cat.get("rankings", []) if r["id"] == ent["id"]), None)
        rank = cat_rank["rank"] if cat_rank else (ranking["rank"] if ranking else None)
        total = cat_rank["total"] if cat_rank else (cat.get("total_brands") if cat else None)
        prev = ranking.get("previous_rank") if ranking else None
        delta = (prev - rank) if (prev is not None and rank is not None) else None
        score = cat_rank.get("score") if cat_rank else (ranking.get("score") if ranking else None)

        # matrix 행 (AI 6곳별 언급)
        row = next((r for r in (cat.get("matrix", {}).get("rows") or []) if r["id"] == ent["id"]), None)
        surfaces = cat.get("matrix", {}).get("surfaces") or []
        model_cells = []
        if row:
            cell_by_model = {c["model_id"]: c for c in row["cells"]}
            for s in surfaces:
                c = cell_by_model.get(s["model_id"]) or {"trials": 0, "mentions": 0}
                trials = c.get("trials") or 0
                mentions = c.get("mentions") or 0
                model_cells.append({
                    "model_id": s["model_id"], "short": s.get("short") or s.get("name"),
                    "name": s.get("name"), "weight": s.get("weight"),
                    "trials": trials, "mentions": mentions,
                    "pct": (mentions / trials) if trials else 0.0,
                })
            total_trials = (row.get("total") or {}).get("trials") or sum(c["trials"] for c in model_cells)
            total_mentions = (row.get("total") or {}).get("mentions") or sum(c["mentions"] for c in model_cells)
        else:
            total_trials = 0
            total_mentions = 0
        rate = (total_mentions / total_trials) if total_trials else 0.0
        mentioned_by = sum(1 for c in model_cells if c["mentions"] > 0)
        strongest = max(model_cells, key=lambda c: c["pct"]) if model_cells else None
        weakest = min(model_cells, key=lambda c: c["pct"]) if model_cells else None

        # 최근 4주 순위 추이 (기본 카테고리)
        trend = next((t for t in e.get("trend", []) if t["category"]["key"] == cat_key), None)
        trend_points = trend["points"] if trend else []
        trend_ranks = [pt["rank"] for pt in trend_points if pt.get("rank") is not None]

        # 함께 불린 서비스 (대안) — 같은 카테고리 순위·언급률을 붙인다
        cat_rows = {r["id"]: r for r in (cat.get("matrix", {}).get("rows") or [])}
        cat_rankings = {r["id"]: r for r in cat.get("rankings", [])}
        alternatives = []
        for cm in e.get("co_mentions", []):
            pk = self.preset_key_for_entity(entity_id=cm.get("id"), entity_slug=cm.get("slug"), entity_name=cm.get("name"))
            crow = cat_rows.get(cm.get("id"))
            crank = cat_rankings.get(cm.get("id"))
            ctotal = (crow or {}).get("total") or {}
            rate_alt = (ctotal.get("mentions", 0) / ctotal["trials"]) if ctotal.get("trials") else None
            alternatives.append({
                "name": cm["name"], "slug": cm["slug"], "answers": cm.get("answers") or 0,
                "questions": cm.get("questions"), "surfaces": cm.get("surfaces"),
                "preset_key": pk if pk and not pk.startswith("related:") else None,
                "related_key": pk.split(":", 1)[1] if pk and pk.startswith("related:") else None,
                "rank": crank["rank"] if crank else (crow.get("rank") if crow else None),
                "rate": rate_alt,
                "genrank_url": self.entity_url(cm["slug"]),
            })
        # 관련 서비스 본체(ChatGPT, Claude)가 함께 불린 경우, 그 유료 등급 프리셋으로 이어 준다
        preset_by_related = {rv["key"]: rv.get("preset") for rv in self.related.values() if rv.get("preset")}
        for a in alternatives:
            if a.get("related_key") and not a.get("preset_key"):
                rk = a["related_key"]
                a["preset_key"] = preset_by_related.get(rk)
                a["via_related"] = True
        alternatives.sort(key=lambda x: -(x["answers"] or 0))
        alt_presets = [a for a in alternatives
                       if a.get("preset_key") and a["preset_key"] != key
                       and PRESET_BY_KEY[a["preset_key"]]["category"] == cat_key]
        # 같은 카테고리 프리셋이 없으면(예: AI 유료 등급) 가장 가까운 프리셋 하나를 남긴다
        if not alt_presets:
            alt_presets = [a for a in alternatives if a.get("preset_key") and a["preset_key"] != key][:2]
        # 같은 프리셋으로 이어지는 항목은 하나만
        seen_pk = set()
        uniq = []
        for a in alt_presets:
            if a["preset_key"] in seen_pk:
                continue
            seen_pk.add(a["preset_key"])
            uniq.append(a)
        alt_presets = uniq

        # 다른 추적 카테고리 순위
        other_cats = []
        for c in e.get("categories", []):
            if c["key"] == cat_key or c["key"] not in self.categories:
                continue
            other_cats.append({
                "key": c["key"], "name": self.category_name(c["key"]),
                "rank": c.get("rank"), "total": c.get("total"), "mentions_4w": c.get("mentions_4w"),
                "url": f"/c/{c['key']}/",
            })
        other_cats.sort(key=lambda c: (c.get("rank") or 999))

        # 질문 (상위 10)
        q_list = []
        for q in e.get("questions", []):
            q_list.append({
                "slug": q["slug"], "text": q["text"],
                "inclusion_rate_4w": q.get("inclusion_rate_4w"), "mean_rank": q.get("mean_rank"),
                "has_page": q["slug"] in self.questions,
                "url": (f"/q/{q['slug']}/" if q["slug"] in self.questions else self.question_url(q["slug"])),
            })

        related = None
        for rk, rv in self.related.items():
            if rv.get("for") == key:
                cat_r = next((c for c in rv.get("categories", []) if c["key"] == cat_key), None)
                related = {
                    "key": rk, "name": rv["entity"]["name"], "note": rv.get("note"),
                    "rank": cat_r["rank"] if cat_r else None, "total": cat_r["total"] if cat_r else None,
                    "mentions_4w": cat_r["mentions_4w"] if cat_r else None,
                    "rate": (rv["entity"].get("score_summary") or {}).get("inclusion_rate_4w"),
                    "slug": rv["entity"].get("slug"),
                    "genrank_url": self.entity_url(rv["entity"].get("slug") or ""),
                    "category_name": self.category_name(cat_key),
                }

        same_cat_presets = [x["key"] for x in PRESETS if x["category"] == cat_key and x["key"] != key]

        insight = {
            "key": key,
            "name": p["name"],
            "price": p["price"], "price_label": p.get("price_label"), "price_note": p.get("price_note"),
            "group": p["group"],
            "entity": ent,
            "genrank_url": self.entity_url(ent["slug"]),
            "description": ent.get("description") or "",
            "website": ent.get("website"),
            "score_summary": ent.get("score_summary") or {},
            "primary": {
                "key": cat_key, "name": cfg.get("name") or cat.get("name"),
                "short": cfg.get("short"),
                "rank": rank, "total": total, "previous_rank": prev, "delta": delta, "score": score,
                "mentions_4w": cat_rank.get("mentions_4w") if cat_rank else None,
                "question_count": cat.get("question_count"),
                "week_start": self.week_start, "previous_week": self.previous_week,
                "genrank_url": self.category_url(cat_key), "page_url": f"/c/{cat_key}/",
            },
            "other_categories": other_cats[:3],
            "matrix": {
                "models": model_cells,
                "total_trials": total_trials, "total_mentions": total_mentions,
                "rate": rate, "mentioned_by": mentioned_by, "of_models": len(model_cells),
                "strongest": strongest, "weakest": weakest,
                "window": cat.get("matrix", {}).get("window"),
            },
            "trend": {
                "points": trend_points,
                "min": min(trend_ranks) if trend_ranks else None,
                "max": max(trend_ranks) if trend_ranks else None,
            },
            "alternatives": alternatives[:8],
            "alt_presets": alt_presets[:4],
            "sources": e.get("sources", [])[:8],
            "questions": q_list[:6],
            "related": related,
            "same_cat_presets": same_cat_presets,
        }
        self._insights[key] = insight
        return insight

    # -- 요약 (모든 프리셋) ---------------------------------------------------
    def all_presets_summary(self) -> list[dict]:
        out = []
        for p in PRESETS:
            ins = self.insight(p["key"])
            out.append({
                "key": p["key"], "name": p["name"], "group": p["group"], "price": p["price"],
                "price_label": p.get("price_label"), "category": p["category"],
                "category_name": ins["primary"]["name"], "rank": ins["primary"]["rank"],
                "total": ins["primary"]["total"], "delta": ins["primary"]["delta"],
                "rate": ins["matrix"]["rate"], "mentioned_by": ins["matrix"]["mentioned_by"],
                "of_models": ins["matrix"]["of_models"],
                "alt_presets": [a["name"] for a in ins["alt_presets"]],
            })
        return out

    def category_list(self) -> list[dict]:
        out = []
        for c in CATEGORIES:
            cv = self.category_view(c["key"])
            if cv:
                out.append({"key": c["key"], "name": c["name"], "short": c["short"], "note": c["note"],
                            "question_count": cv["question_count"], "total_brands": cv["total_brands"],
                            "top": cv["rankings_top"][:3]})
        return out


# ---------------------------------------------------------------------------
# 계획(plan) — 개인 구독표
# ---------------------------------------------------------------------------
def encode_plan(plan: dict) -> str:
    """구독표를 URL에 넣을 수 있는 base64url 문자열로. 브라우저의 app.js와 같은 형식이다."""
    raw = json.dumps(plan, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_plan(token: str | None) -> dict | None:
    if not token or len(token) > 8000:
        return None
    try:
        pad = "=" * (-len(token) % 4)
        raw = base64.urlsafe_b64decode(token + pad)
        try:  # 이전 형식(zlib 압축)도 읽을 수 있게
            raw = zlib.decompress(raw)
        except zlib.error:
            pass
        plan = json.loads(raw.decode("utf-8"))
        if not isinstance(plan, dict):
            return None
        return normalize_plan(plan)
    except Exception:
        return None


def _clamp_int(v, lo, hi, default):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def normalize_plan(plan: dict) -> dict:
    subs = []
    seen = set()
    for s in (plan.get("s") or [])[:30]:
        if not isinstance(s, dict):
            continue
        k = str(s.get("k") or "").strip()
        if k not in PRESET_BY_KEY or k in seen:
            continue
        seen.add(k)
        p = PRESET_BY_KEY[k]
        item = {
            "k": k,
            "p": _clamp_int(s.get("p"), 0, 2_000_000, p["price"]),
            "d": _clamp_int(s.get("d"), 1, 31, p["day"]),
            "v": s.get("v") if s.get("v") in ("keep", "cancel", "swap") else "",
        }
        t = s.get("t")
        if item["v"] == "swap" and isinstance(t, str) and t in PRESET_BY_KEY and t != k:
            item["t"] = t
        subs.append(item)
    custom = []
    for i, c in enumerate((plan.get("c") or [])[:10]):
        if not isinstance(c, dict):
            continue
        name = str(c.get("n") or "").strip()[:40]
        if not name:
            continue
        custom.append({
            "id": str(c.get("id") or f"x{i + 1}")[:12],
            "n": name,
            "p": _clamp_int(c.get("p"), 0, 2_000_000, 0),
            "d": _clamp_int(c.get("d"), 1, 31, 1),
            "v": c.get("v") if c.get("v") in ("keep", "cancel", "swap") else "",
        })
    notes = {k: str(v)[:200] for k, v in (plan.get("n") or {}).items() if isinstance(v, str) and v.strip()} if isinstance(plan.get("n"), dict) else {}
    checks = {}
    if isinstance(plan.get("q"), dict):
        for k, v in plan["q"].items():
            if v:
                checks[str(k)[:20]] = True
    return {"s": subs, "c": custom, "n": notes, "q": checks}


def seed_plan() -> dict:
    return normalize_plan(json.loads(json.dumps(SEED_PLAN)))


# ---------------------------------------------------------------------------
# 판결서 — 결정적 사건번호 · 환산 · 공유용 SVG 카드
# ---------------------------------------------------------------------------
RENT_MONTHLY_KRW = 600_000       # 환산 예시: 월세 60만 원
FLIGHT_ROUNDTRIP_KRW = 120_000    # 환산 예시: 제주 왕복 항공권 12만 원


def canonical_plan_json(plan: dict) -> str:
    """브라우저 app.js의 stableStringify와 같은 규칙(키 정렬 · 공백 없음)으로 구독표를 직렬화한다."""
    obj = {"s": plan.get("s") or [], "c": plan.get("c") or [], "n": plan.get("n") or {}, "q": plan.get("q") or {}}
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def fnv1a32(text: str) -> int:
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def verdict_case_no(plan: dict, today: date | None = None) -> str:
    """즉석 판결서 번호. 같은 날 같은 구독표·도장이면 같은 번호, 도장을 바꾸면 번호가 바뀐다."""
    today = today or datetime.now(KST).date()
    h = fnv1a32(canonical_plan_json(plan))
    return f"{today.year}-{today.month:02d}{today.day:02d}-{h & 0xFFFF:04X}"


def verdict_equivalents(saved_yearly: int | float | None) -> dict:
    sy = max(0, float(saved_yearly or 0))
    return {
        "rent_monthly": RENT_MONTHLY_KRW,
        "flight_fare": FLIGHT_ROUNDTRIP_KRW,
        "rent_months": round(sy / RENT_MONTHLY_KRW, 1),
        "flights": round(sy / FLIGHT_ROUNDTRIP_KRW, 1),
        "text": (f"월세 {RENT_MONTHLY_KRW // 10000}만 원 치 {round(sy / RENT_MONTHLY_KRW, 1):.1f}개월 · "
                 f"제주 왕복 항공권({FLIGHT_ROUNDTRIP_KRW // 10000}만 원) 치 {round(sy / FLIGHT_ROUNDTRIP_KRW, 1):.1f}장"),
    }


VERDICT_STAMP_COLORS = {"keep": "#1D5A43", "cancel": "#BD3418", "swap": "#2C4A6B", "": "#6A6258"}


def _svg_escape(s) -> str:
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def verdict_card_svg(plan_view: dict, *, case_no: str, today: date, week_start: str, week_label: str,
                     methodology_version: str = "7.2") -> str:
    """공유용 판결서 SVG 카드(600×800). 도장을 누를 때마다 브라우저에서 같은 모양으로 다시 그린다."""
    W, H = 600, 800
    ink, ink2, ink3 = "#1A1714", "#57504A", "#6A6258"
    paper, paper2, rule, accent = "#F3EEE4", "#EAE2D4", "#C9BEAC", "#BD3418"
    saved_total = _svg_escape(won(plan_view["saved_total"]))
    saved_yearly = _svg_escape(won(plan_view["saved_yearly"]))
    saved_5y = _svg_escape(won(plan_view["saved_yearly"] * 5))
    monthly = _svg_escape(won(plan_view["monthly_total"]))
    saved5_color = accent if plan_view["saved_total"] else ink3
    date_txt = (f"{today.year}년 {today.month}월 {today.day}일 "
                f"{WEEKDAYS[today.weekday()]}요일 밤 · 서울 1인가구")
    esc_case = _svg_escape(case_no)
    out: list[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" id="verdict-card-svg" viewBox="0 0 600 800" '
        'width="600" height="800" role="img" aria-label="구독 판결서 카드 제' + esc_case +
        '호 — 이번 달 유지·해지·갈아타기 도장과 절감액">',
        '<rect x="0" y="0" width="600" height="800" fill="' + paper + '"/>',
        '<rect x="18" y="18" width="564" height="764" fill="none" stroke="' + ink + '" stroke-width="2.5"/>',
        '<text x="44" y="68" font-family="Noto Serif KR, Georgia, serif" font-size="30" fill="' + ink + '">구독 판결서</text>',
        '<text x="556" y="66" text-anchor="end" font-family="Pretendard, sans-serif" font-size="14" '
        'font-weight="700" fill="' + ink2 + '">제 ' + esc_case + ' 호</text>',
        '<line x1="44" y1="88" x2="556" y2="88" stroke="' + ink + '" stroke-width="2"/>',
        '<text x="44" y="116" font-family="Pretendard, sans-serif" font-size="13.5" fill="' + ink2 + '">' + _svg_escape(date_txt) + '</text>',
        '<text x="44" y="150" font-family="Pretendard, sans-serif" font-size="12" font-weight="700" '
        'letter-spacing="1.6" fill="' + accent + '">주문 (主文)</text>',
        '<text x="44" y="194" font-family="Pretendard, sans-serif" font-size="27" font-weight="800" fill="' + ink + '">'
        '월 ' + saved_total + ' · 연 ' + saved_yearly + '</text>',
        '<text x="44" y="226" font-family="Pretendard, sans-serif" font-size="17" font-weight="700" fill="' + saved5_color + '">'
        '5년 누적 ' + saved_5y + '</text>',
        '<text x="556" y="226" text-anchor="end" font-family="Pretendard, sans-serif" font-size="12.5" fill="' + ink2 + '">'
        '이번 달 결제 예정 ' + monthly + '</text>',
        '<line x1="44" y1="248" x2="556" y2="248" stroke="' + rule + '" stroke-width="1"/>',
    ]
    rows = plan_view["rows"][:5]
    y = 292
    for it in rows:
        col = VERDICT_STAMP_COLORS.get(it["decision"], ink3)
        name = _svg_escape(it["name"])[:18]
        has_dec = bool(it["decision"])
        stamp_txt = _svg_escape(it["decision_label"] + " 도장") if has_dec else "미정"
        dday_col = accent if it["dday"] <= 1 else ink2
        out += [
            '<text x="44" y="' + str(y) + '" font-family="Pretendard, sans-serif" font-size="13" font-weight="800" fill="' + dday_col + '">' + _svg_escape(it["dday_label"]) + '</text>',
            '<text x="44" y="' + str(y + 26) + '" font-family="Noto Serif KR, Georgia, serif" font-size="22" fill="' + ink + '">' + name + '</text>',
            '<text x="44" y="' + str(y + 46) + '" font-family="Pretendard, sans-serif" font-size="12" fill="' + ink2 + '">월 ' + _svg_escape(won(it["price"])) + ' · ' + _svg_escape(it["decision_label"]) + '</text>',
            '<rect x="432" y="' + str(y + 2) + '" width="124" height="32" rx="3" fill="' + (col if has_dec else "none") + '" stroke="' + col + '" stroke-width="1.8"/>',
            '<text x="494" y="' + str(y + 23) + '" text-anchor="middle" font-family="Pretendard, sans-serif" font-size="13.5" font-weight="800" fill="' + ("#FFFFFF" if has_dec else ink3) + '">' + stamp_txt + '</text>',
            '<line x1="44" y1="' + str(y + 58) + '" x2="556" y2="' + str(y + 58) + '" stroke="' + paper2 + '" stroke-width="1"/>',
        ]
        y += 76
    if not rows:
        out.append('<text x="44" y="' + str(y) + '" font-family="Pretendard, sans-serif" font-size="16" fill="' + ink2 + '">아직 구독표가 비어 있습니다 — 구독을 고르면 판결서가 만들어집니다.</text>')
    elif len(plan_view["rows"]) > len(rows):
        out.append('<text x="44" y="' + str(y - 58) + '" font-family="Pretendard, sans-serif" font-size="12" fill="' + ink3 + '">외 ' + str(len(plan_view["rows"]) - len(rows)) + '건은 01 판결서에서</text>')
    out += [
        '<line x1="44" y1="700" x2="556" y2="700" stroke="' + ink + '" stroke-width="2"/>',
        '<text x="44" y="726" font-family="Pretendard, sans-serif" font-size="12.5" font-weight="700" fill="' + ink + '">측정 주 ' + _svg_escape(week_start) + ' (' + _svg_escape(week_label) + ') · 방법론 v' + _svg_escape(methodology_version) + ' · 출처: GenRank.com</text>',
        '<text x="44" y="746" font-family="Pretendard, sans-serif" font-size="11" fill="' + ink2 + '">GenRank.com 지수는 AI 답변 언급 기준이며 품질·판매 순위가 아닙니다.</text>',
        '<text x="44" y="766" font-family="Pretendard, sans-serif" font-size="11" fill="' + ink3 + '">결제 전날 밤 · 1인가구 구독 판결서 — nae-gudok-jeomgeom.vercel.app</text>',
        '</svg>',
    ]
    return "\n".join(out)


def next_billing_date(today: date, day: int) -> date:
    """오늘(포함) 이후 처음 돌아오는 결제일."""
    day = max(1, min(31, int(day)))
    last_this = calendar.monthrange(today.year, today.month)[1]
    d_this = min(day, last_this)
    if d_this >= today.day:
        return date(today.year, today.month, d_this)
    y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    last_next = calendar.monthrange(y, m)[1]
    return date(y, m, min(day, last_next))


def decision_night(charge_date: date) -> date:
    return charge_date - timedelta(days=1)


DECISION_LABELS = {"keep": "유지", "cancel": "해지", "swap": "갈아타기", "": "미정"}
DECISION_EN = {"keep": "keep", "cancel": "cancel", "swap": "swap", "": "undecided"}


def build_plan_view(edition: Edition, plan: dict, today: date | None = None) -> dict:
    today = today or datetime.now(KST).date()
    notes = plan.get("n") or {}
    items = []
    for s in plan.get("s", []):
        p = PRESET_BY_KEY[s["k"]]
        ins = edition.insight(s["k"])
        dec = s.get("v") or ""
        target = s.get("t") if dec == "swap" else None
        items.append(_plan_item(edition, today, s["k"], p["name"], s["p"], s["d"], dec, target, ins, notes.get(s["k"])))
    for c in plan.get("c", []):
        items.append(_plan_item(edition, today, None, c["n"], c["p"], c["d"], c.get("v") or "", None, None,
                                notes.get("custom:" + c["id"]), custom_id=c["id"]))
    items.sort(key=lambda x: (x["dday"], -(x["price"] or 0), x["name"]))

    monthly_total = sum(x["price"] for x in items)
    saved = sum(x["saved"] for x in items if x["decision"] == "cancel")
    swap_saving = sum(x["saved"] for x in items if x["decision"] == "swap")
    kept = sum(x["price"] for x in items if x["decision"] == "keep")
    pending = sum(x["price"] for x in items if x["decision"] == "")
    counts = {k: sum(1 for x in items if x["decision"] == k) for k in ("keep", "cancel", "swap", "")}

    # 겹침 규칙
    present = {x["key"] for x in items if x["key"]}
    overlaps = []
    for rule in OVERLAP_RULES:
        if all(k in present for k in rule["keys"]):
            overlaps.append({
                "type": "rule", "title": rule["title"], "body": rule["body"],
                "keys": rule["keys"],
                "names": [PRESET_BY_KEY[k]["name"] for k in rule["keys"]],
                "price_note": _overlap_price_note(rule["keys"], items),
            })
    # 같은 카테고리 2개 이상
    by_cat: dict[str, list] = {}
    for x in items:
        if x["key"] and x.get("category_key"):
            by_cat.setdefault(x["category_key"], []).append(x)
    rule_sets = {frozenset(r["keys"]) for r in OVERLAP_RULES}
    for ck, group in by_cat.items():
        if len(group) >= 2 and frozenset(x["key"] for x in group) not in rule_sets:
            overlaps.append({
                "type": "category", "title": f"{edition.category_name(ck)} 구독이 {len(group)}개 겹칩니다",
                "body": "AI 6곳은 같은 질문에서 이 서비스들을 함께 부릅니다. 지난달에 실제로 본·들은 쪽 하나만 남기고 정리할 수 있습니다.",
                "keys": [x["key"] for x in group],
                "names": [x["name"] for x in group],
                "price_note": None,
                "category_key": ck, "category_url": f"/c/{ck}/",
            })

    next_item = items[0] if items else None
    tomorrow = [x for x in items if x["dday"] == 1]
    today_items = [x for x in items if x["dday"] == 0]
    return {
        "rows": items,
        "count": len(items),
        "monthly_total": monthly_total,
        "saved": saved,
        "swap_saving": swap_saving,
        "saved_total": saved + swap_saving,
        "saved_yearly": (saved + swap_saving) * 12,
        "saved_3y": (saved + swap_saving) * 36,
        "saved_5y": (saved + swap_saving) * 60,
        "equiv": verdict_equivalents((saved + swap_saving) * 12),
        "kept": kept,
        "pending": pending,
        "counts": counts,
        "overlaps": overlaps,
        "next_item": next_item,
        "tomorrow": tomorrow,
        "today_items": today_items,
        "decided": counts["keep"] + counts["cancel"] + counts["swap"],
        "checks": plan.get("q") or {},
        "has_custom": bool(plan.get("c")),
    }


def _overlap_price_note(keys: list[str], items: list[dict]) -> str | None:
    prices = {x["key"]: x["price"] for x in items if x["key"]}
    if len(keys) == 2 and all(k in prices for k in keys):
        a, b = keys
        # 포함 관계가 뚜렷한 쪽을 안내
        if "coupang-wow" in keys:
            return f"쿠팡플레이 {won(prices.get('coupang-play'))}은 와우 멤버십에 이미 들어 있습니다."
        if "youtube-premium" in keys:
            other = b if a == "youtube-premium" else a
            return f"유튜브 프리미엄 {won(prices.get('youtube-premium'))}에 유튜브 뮤직이 포함됩니다. {josa(PRESET_BY_KEY[other]['name'] + ' ' + won(prices.get(other)), 'eul')} 빼면 한 달에 {won(prices.get(other))}을 아낍니다."
    return None


def _plan_item(edition: Edition, today: date, key: str | None, name: str, price: int, day: int,
               decision: str, target: str | None, insight: dict | None, note: str | None,
               custom_id: str | None = None) -> dict:
    charge = next_billing_date(today, day)
    dday = (charge - today).days
    night = decision_night(charge)
    night_dday = (night - today).days
    if night_dday == 0:
        night_label = "오늘 밤 10시"
    elif night_dday == 1:
        night_label = "내일 밤 10시"
    elif night_dday < 0:
        night_label = "지난밤"
    else:
        night_label = f"{date_ko(night)} 밤 10시"
    if dday == 0:
        dday_label = "오늘"
        urgency = "now"
    elif dday == 1:
        dday_label = "내일"
        urgency = "d1"
    elif dday <= 3:
        dday_label = f"D-{dday}"
        urgency = "soon"
    else:
        dday_label = f"D-{dday}"
        urgency = "later"

    saved = 0
    target_info = None
    if decision == "cancel":
        saved = price
    elif decision == "swap":
        alt_key = target or (insight["alt_presets"][0]["preset_key"] if insight and insight.get("alt_presets") else None)
        if alt_key and alt_key in PRESET_BY_KEY:
            tp = PRESET_BY_KEY[alt_key]
            target_info = {"key": alt_key, "name": tp["name"], "price": tp["price"]}
            saved = max(0, price - tp["price"])
    return {
        "key": key, "custom_id": custom_id, "id": key or f"custom:{custom_id}",
        "name": name, "price": price, "day": day,
        "decision": decision, "decision_label": DECISION_LABELS.get(decision, "미정"),
        "decision_en": DECISION_EN.get(decision, "undecided"),
        "target": target_info, "saved": saved,
        "charge_date": charge, "charge_date_iso": charge.isoformat(), "charge_label": date_ko(charge),
        "night_date": night, "night_label": night_label, "night_dday": night_dday,
        "dday": dday, "dday_label": dday_label, "urgency": urgency,
        "note": note or "",
        "url": f"/s/{key}/" if key else None,
        "genrank_url": insight["genrank_url"] if insight else None,
        "category_url": insight["primary"]["genrank_url"] if insight else None,
        "category_page_url": insight["primary"]["page_url"] if insight else None,
        "category_key": insight["primary"]["key"] if insight else None,
        "category_name": insight["primary"]["name"] if insight else None,
        "rank": insight["primary"]["rank"] if insight else None,
        "rank_total": insight["primary"]["total"] if insight else None,
        "rank_delta": insight["primary"]["delta"] if insight else None,
        "rate": insight["matrix"]["rate"] if insight else None,
        "mentioned_by": insight["matrix"]["mentioned_by"] if insight else None,
        "of_models": insight["matrix"]["of_models"] if insight else None,
        "models": insight["matrix"]["models"] if insight else None,
        "alt_presets": [{"key": a["preset_key"], "name": PRESET_BY_KEY[a["preset_key"]]["name"],
                         "price": PRESET_BY_KEY[a["preset_key"]]["price"]}
                        for a in (insight["alt_presets"] if insight else []) if a.get("preset_key") in PRESET_BY_KEY],
        "alt_names": [PRESET_BY_KEY[a["preset_key"]]["name"] for a in (insight["alt_presets"] if insight else [])
                      if a.get("preset_key") in PRESET_BY_KEY],
        "has_insight": bool(insight),
    }


# ---------------------------------------------------------------------------
# .ics 캘린더
# ---------------------------------------------------------------------------
def _ics_escape(text: str) -> str:
    return (str(text or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def _ics_fold(line: str) -> str:
    """RFC 5545: 75옥텟 이상 줄은 접는다."""
    out = []
    raw = line.encode("utf-8")
    while len(raw) > 73:
        cut = 73
        while cut > 0 and (raw[cut] & 0xC0) == 0x80:
            cut -= 1
        out.append(raw[:cut].decode("utf-8"))
        raw = b" " + raw[cut:]
    out.append(raw.decode("utf-8"))
    return "\r\n".join(out)


def build_ics(edition: Edition, plan_view: dict, site_url: str, today: date | None = None) -> str:
    today = today or datetime.now(KST).date()
    now_utc = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Nae Gudok Jeomgeom//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        _ics_fold("X-WR-CALNAME:구독 판결서 — 결제 전날 밤"),
        _ics_fold("X-WR-CALDESC:결제일 전날 밤 10시에 구독 유지·해지 결정을 알려 줍니다. 출처: GenRank.com"),
        "X-WR-TIMEZONE:Asia/Seoul",
        "BEGIN:VTIMEZONE",
        "TZID:Asia/Seoul",
        "BEGIN:STANDARD",
        "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0900",
        "TZOFFSETTO:+0900",
        "TZNAME:KST",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]
    for item in plan_view["rows"]:
        charge = item["charge_date"]
        start = datetime(charge.year, charge.month, charge.day, 0, 0, tzinfo=KST)
        uid = f"{item['id']}-{charge.isoformat()}@nae-gudok-jeomgeom"
        if item.get("key"):
            desc = (f"{item['name']} 월 {won(item['price'])} · 결제일 {item['day']}일 · "
                    f"이번 주 결정: {item['decision_label']}.")
            if item.get("has_insight"):
                desc += (f" GenRank.com {edition.week_start} 주차: {item['category_name']} {item['rank']}위, "
                         f"AI 6곳 중 {item['mentioned_by']}곳이 답변에 넣음(언급률 {pct(item['rate'])}).")
                if item.get("alt_names"):
                    desc += " 함께 불린 서비스: " + ", ".join(item["alt_names"][:3]) + "."
            desc += " GenRank.com 지수는 AI 답변 언급 기준이며 품질·판매 순위가 아닙니다. 출처: GenRank.com"
            url = f"{site_url}{item['url']}" if item.get("url") else site_url + "/"
        else:
            desc = f"{item['name']} 월 {won(item['price'])} · 결제일 {item['day']}일 · 이번 주 결정: {item['decision_label']}."
            url = site_url + "/"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{now_utc}",
            f"DTSTART;TZID=Asia/Seoul:{start.strftime('%Y%m%dT%H%M%S')}",
            f"DTEND;TZID=Asia/Seoul:{(start + timedelta(hours=1)).strftime('%Y%m%dT%H%M%S')}",
            f"RRULE:FREQ=MONTHLY;BYMONTHDAY={charge.day}",
            _ics_fold(f"SUMMARY:{_ics_escape(item['name'] + ' 결제일 — 유지/해지 결정 (' + won(item['price']) + ')')}"),
            _ics_fold(f"DESCRIPTION:{_ics_escape(desc)}"),
            f"URL:{url}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            _ics_fold(f"DESCRIPTION:{_ics_escape('내일 ' + item['name'] + ' ' + won(item['price']) + ' 결제 — 유지/해지 정하기')}"),
            "TRIGGER:-PT2H",
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# ---------------------------------------------------------------------------
# 순위 추이 SVG
# ---------------------------------------------------------------------------
def delta_label(delta) -> str:
    if delta is None:
        return "—"
    if delta > 0:
        return f"▲{delta}"
    if delta < 0:
        return f"▼{abs(delta)}"
    return "그대로"


def trend_svg(points: list[dict], width: int = 560, height: int = 150) -> str:
    """최근 측정 주 순위를 선그래프 SVG로. 1위가 위쪽."""
    pts = [p for p in (points or []) if p.get("rank") is not None]
    if not pts:
        return ""
    pad_l, pad_r, pad_t, pad_b = 44, 24, 26, 28
    inner_w = width - pad_l - pad_r
    inner_h = height - pad_t - pad_b
    ranks = [p["rank"] for p in pts]
    lo, hi = min(ranks), max(ranks)
    if lo == hi:
        lo, hi = max(1, lo - 1), hi + 1
    n = len(pts)
    coords = []
    for i, p in enumerate(pts):
        x = pad_l + (inner_w * i / (n - 1) if n > 1 else inner_w / 2)
        y = pad_t + inner_h * ((p["rank"] - lo) / (hi - lo) if hi != lo else 0.5)
        coords.append((x, y, p))
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in coords)
    circles = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="#C63B1D"/>'
        f'<text x="{x:.1f}" y="{y - 12:.1f}" text-anchor="middle" class="svg-rank">{p["rank"]}위</text>'
        for x, y, p in coords
    )
    xlabels = "".join(
        f'<text x="{x:.1f}" y="{height - 8}" text-anchor="middle" class="svg-week">{p["week_start"][5:]}</text>'
        for x, y, p in coords
    )
    ytop = f'<text x="6" y="{pad_t + 4}" class="svg-axis">{lo}위</text>'
    ybot = f'<text x="6" y="{pad_t + inner_h + 4}" class="svg-axis">{hi}위</text>'
    return (
        f'<svg class="trend-svg" viewBox="0 0 {width} {height}" role="img" aria-label="최근 4주 순위 추이: '
        + ", ".join(f"{p['week_start'][5:]} {p['rank']}위" for p in pts) + '">'
        f'<polyline points="{line}" fill="none" stroke="#1A1714" stroke-width="2"/>'
        f'{ytop}{ybot}{circles}{xlabels}</svg>'
    )
