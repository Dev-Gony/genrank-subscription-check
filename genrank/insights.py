"""숨은 발견 — GenRank.com 주간 스냅샷을 교차 분석해 첫 화면 「오늘의 발견 3」을 만든다.

세 가지 발견 모두 이 앱(구독 점검)이 아니면 보기 어려운 '교차 계산' 결과이며,
화면에는 실제 숫자·근거(몇 번 중 몇 번)와 함께 데이터가 나온 GenRank.com 페이지 링크를 붙인다.

  1) 질문 반전      질문을 바꾸면 1위가 바뀐다 — 카테고리 종합 1위가 1순위인 질문은 몇 개뿐
  2) 호명 지도      1,000원당 AI 호명 — 가장 비싼 구독이 가장 조용하다 (ChatGPT Plus·Claude Pro)
  3) AI 격차        같은 질문, 다른 답 — Claude는 지니뮤직 79%, ChatGPT는 0%
  4) 숨은 중복      유튜브 프리미엄↔YouTube Music, 쿠팡 와우↔쿠팡플레이: 1년에 238,560원
"""
from __future__ import annotations

from urllib.parse import quote

from .config import CATEGORIES, CATEGORY_BY_KEY, PRESET_BY_KEY, PRESETS
from .edition import Edition, pct, won


def _winner_of_question(edition: Edition, slug: str) -> dict | None:
    """질문 하나에서 AI 6곳이 1순위로 꼽은 서비스(가장 많이 1순위로 나온 엔티티)."""
    qv = edition.question_view(slug)
    if not qv:
        return None
    votes: dict[str, dict] = {}
    models_ok = 0
    for m in qv["models"]:
        if not m.get("entities"):
            continue
        top = sorted(m["entities"], key=lambda e: (e.get("rank") or 99))[0]
        eid = top.get("id") or top.get("slug") or top.get("name")
        if not eid:
            continue
        models_ok += 1
        rec = votes.setdefault(eid, {
            "id": top.get("id"), "slug": top.get("slug") or "", "name": top.get("name") or eid,
            "votes": 0, "models": [],
        })
        rec["votes"] += 1
        rec["models"].append(m.get("short") or m.get("name"))
    if not votes:
        return None
    ranked = sorted(votes.values(), key=lambda r: (-r["votes"], r["name"]))
    win = dict(ranked[0])
    win["models_total"] = models_ok
    win["tied"] = len(ranked) > 1 and ranked[1]["votes"] == win["votes"]
    pk = edition.preset_key_for_entity(entity_id=win.get("id"), entity_slug=win.get("slug"), entity_name=win.get("name"))
    preset_key = pk if pk and not str(pk).startswith("related:") else None
    win["preset_key"] = preset_key
    win["page_url"] = f"/s/{preset_key}/" if preset_key else None
    win["genrank_url"] = edition.entity_url(win["slug"])
    win["rate"] = win["votes"] / models_ok if models_ok else None
    return win


def build_question_flip(edition: Edition) -> dict:
    cats = []
    total_q = 0
    total_leader_wins = 0
    for cfg in CATEGORIES:
        key = cfg["key"]
        c = edition.categories.get(key)
        if not c or not c.get("rankings"):
            continue
        leader = c["rankings"][0]
        ins = edition.insight(next((p["key"] for p in PRESETS if p["category"] == key), "")) if any(
            p["category"] == key for p in PRESETS) else None
        # 종합 1위의 언급률은 matrix 행에서 (핀 프리셋이 없으면 None)
        lead_rate = None
        lead_mentions = lead_trials = None
        for row in c.get("matrix", {}).get("rows", []):
            if row.get("id") == leader.get("id"):
                tot = row.get("total") or {}
                lead_mentions, lead_trials = tot.get("mentions"), tot.get("trials")
                if lead_trials:
                    lead_rate = lead_mentions / lead_trials
                break
        qs = []
        for q in c.get("questions", []):
            w = _winner_of_question(edition, q["slug"])
            if not w:
                continue
            qs.append({
                "slug": q["slug"], "text": q["text"],
                "genrank_url": edition.question_url(q["slug"]),
                "page_url": f"/q/{q['slug']}/",
                "winner": w,
                "is_leader": bool(w.get("id") == leader.get("id")),
            })
        leader_wins = sum(1 for q in qs if q["is_leader"])
        total_q += len(qs)
        total_leader_wins += leader_wins
        cats.append({
            "key": key,
            "name": cfg["name"], "short": cfg.get("short") or cfg["name"],
            "cat_url": edition.category_url(key),
            "cat_page": f"/c/{key}/",
            "question_count": len(qs),
            "leader": {
                "id": leader.get("id"), "name": leader.get("name"), "slug": leader.get("slug"),
                "rank": leader.get("rank"), "score": leader.get("score"),
                "rate": lead_rate, "mentions": lead_mentions, "trials": lead_trials,
                "genrank_url": edition.entity_url(leader.get("slug") or ""),
            },
            "leader_wins": leader_wins,
            "questions": qs,
        })
    return {
        "categories": cats,
        "by_key": {c["key"]: c for c in cats},
        "total_questions": total_q,
        "total_leader_wins": total_leader_wins,
    }


def build_price_map(edition: Edition) -> dict:
    items = []
    for p in PRESETS:
        ins = edition.insight(p["key"])
        rate = ins["matrix"]["rate"]
        price = p["price"]
        per_1000 = (rate * 100 * 1000 / price) if price else None
        items.append({
            "key": p["key"], "name": p["name"], "price": price,
            "price_label": p.get("price_label"),
            "rate": rate, "mentions": ins["matrix"]["total_mentions"], "trials": ins["matrix"]["total_trials"],
            "mentioned_by": ins["matrix"]["mentioned_by"],
            "rank": ins["primary"]["rank"], "total": ins["primary"]["total"],
            "per_1000": per_1000,
            "genrank_url": ins["genrank_url"],
            "page_url": f"/s/{p['key']}/",
            "category_name": ins["primary"]["name"],
            "category_url": ins["primary"]["genrank_url"],
            "category_page": ins["primary"]["page_url"],
        })
    items.sort(key=lambda x: (-(x["per_1000"] or 0), x["name"]))
    for i, it in enumerate(items, 1):
        it["n"] = i
    top = items[0]
    bottom = items[-1]
    ratio = (top["per_1000"] / bottom["per_1000"]) if (bottom["per_1000"] or 0) > 0 else None

    # 가장 비싼 두 구독 + 그 서비스 본체(ChatGPT·Claude)의 지위
    expensive = []
    for key in ("chatgpt-plus", "claude-pro"):
        it = next(x for x in items if x["key"] == key)
        ins = edition.insight(key)
        rel = ins.get("related")
        expensive.append({
            **it, "related": rel,
        })

    # 같은 회사·같은 번들인데 AI가 부르는 이름은 하나뿐
    def by_key(k):
        return next(x for x in items if x["key"] == k)
    bundle = {
        "youtube_premium": by_key("youtube-premium"), "youtube_music": by_key("youtube-music"),
        "coupang_play": by_key("coupang-play"), "coupang_wow": by_key("coupang-wow"),
    }
    return {
        "items": items, "top": top, "bottom": bottom, "ratio": ratio,
        "expensive": expensive, "bundle": bundle,
        "max_price": max(x["price"] for x in items),
        "max_rate": max(x["rate"] for x in items),
    }


def build_model_skew(edition: Edition) -> dict:
    rows = []
    for p in PRESETS:
        ins = edition.insight(p["key"])
        cells = [c for c in ins["matrix"]["models"] if (c.get("trials") or 0) > 0]
        if len(cells) < 2:
            continue
        mx = max(cells, key=lambda c: c["pct"])
        mn = min(cells, key=lambda c: c["pct"])
        spread = mx["pct"] - mn["pct"]
        rows.append({
            "key": p["key"], "name": ins["name"], "genrank_url": ins["genrank_url"],
            "category_name": ins["primary"]["name"], "category_url": ins["primary"]["genrank_url"],
            "page_url": f"/s/{p['key']}/",
            "models": [{"model_id": c["model_id"], "short": c["short"], "mentions": c["mentions"],
                        "trials": c["trials"], "pct": c["pct"]} for c in cells],
            "max": {"short": mx["short"], "pct": mx["pct"], "mentions": mx["mentions"], "trials": mx["trials"]},
            "min": {"short": mn["short"], "pct": mn["pct"], "mentions": mn["mentions"], "trials": mn["trials"]},
            "spread": spread, "spread_pct": spread * 100,
        })
    rows.sort(key=lambda r: -r["spread"])

    # 같은 카테고리에서 프리셋이 아닌 브랜드 중 가장 큰 격차 (예: FLO)
    extras = []
    preset_ids = {edition.insight(p["key"])["entity"]["id"] for p in PRESETS}
    for key, c in edition.categories.items():
        surfaces = {s["model_id"]: s.get("short") or s.get("name") for s in c.get("matrix", {}).get("surfaces", [])}
        if len(surfaces) < 2:
            continue
        for row in c.get("matrix", {}).get("rows", []):
            if row.get("id") in preset_ids:
                continue
            cells = []
            for cell in row.get("cells", []):
                tr = cell.get("trials") or 0
                if tr and cell.get("model_id") in surfaces:
                    cells.append({"short": surfaces[cell["model_id"]], "mentions": cell.get("mentions") or 0,
                                  "trials": tr, "pct": (cell.get("mentions") or 0) / tr})
            if len(cells) < 2:
                continue
            mx = max(cells, key=lambda x: x["pct"])
            mn = min(cells, key=lambda x: x["pct"])
            extras.append({
                "name": row.get("name"), "slug": row.get("slug"), "category_name": c.get("name"),
                "genrank_url": edition.entity_url(row.get("slug") or ""),
                "max": mx, "min": mn, "spread": mx["pct"] - mn["pct"], "spread_pct": (mx["pct"] - mn["pct"]) * 100,
            })
    extras.sort(key=lambda r: -r["spread"])
    return {"items": rows[:4], "extras": extras[:2]}


def build_overlaps(edition: Edition) -> dict:
    pairs = [
        ("youtube-premium", "youtube-music", "유튜브 프리미엄(14,900원)에 YouTube Music Premium(11,990원)이 포함됩니다."),
        ("coupang-wow", "coupang-play", "쿠팡 와우(7,890원)에 쿠팡플레이(7,890원)가 포함됩니다."),
    ]
    out = []
    for keep_key, drop_key, reason in pairs:
        keep = edition.insight(keep_key)
        drop = edition.insight(drop_key)
        waste = PRESET_BY_KEY[drop_key]["price"]
        out.append({
            "keep_key": keep_key, "keep_name": keep["name"], "keep_price": PRESET_BY_KEY[keep_key]["price"],
            "keep_rate": keep["matrix"]["rate"], "keep_url": keep["genrank_url"],
            "drop_key": drop_key, "drop_name": drop["name"], "drop_price": waste,
            "drop_rate": drop["matrix"]["rate"], "drop_url": drop["genrank_url"],
            "reason": reason,
            "waste_monthly": waste, "waste_yearly": waste * 12,
        })
    total_monthly = sum(x["waste_monthly"] for x in out)
    return {"items": out, "total_monthly": total_monthly, "total_yearly": total_monthly * 12}


def price_scatter_svg(pm: dict, width: int = 760, height: int = 430) -> str:
    """구독료(가로) × AI 언급률(세로) 지도. 16개 구독을 번호 점으로 찍고, 번호는 아래 표와 연결된다.
    점마다 GenRank.com 브랜드 페이지로 가는 <a> 링크를 단다."""
    pad_l, pad_r, pad_t, pad_b = 54, 20, 30, 42
    inner_w = width - pad_l - pad_r
    inner_h = height - pad_t - pad_b
    xmax = 30000
    ymax = 0.90
    xsplit = 12000
    ysplit = 0.40

    def X(price):
        return pad_l + inner_w * max(0, min(price, xmax)) / xmax

    def Y(rate):
        return pad_t + inner_h * (1 - max(0, min(rate, ymax)) / ymax)

    parts = [
        f'<svg class="scatter-svg" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="구독료와 AI 6곳 언급률 지도: 16개 구독을 월 요금(가로축)과 언급률(세로축)에 찍었다">',
        f'<rect class="sc-bg" x="{pad_l}" y="{pad_t}" width="{inner_w}" height="{inner_h}"/>',
    ]
    # 격자
    for tick in range(0, xmax + 1, 5000):
        x = X(tick)
        parts.append(f'<line class="sc-grid" x1="{x:.1f}" y1="{pad_t}" x2="{x:.1f}" y2="{pad_t + inner_h}"/>')
        parts.append(f'<text class="sc-tick" x="{x:.1f}" y="{height - 22}" text-anchor="middle">{tick // 1000 if tick else 0}{"만" if tick >= 10000 else ""}{"원" if tick == 0 else ""}</text>')
    for tick in (0.0, 0.2, 0.4, 0.6, 0.8):
        y = Y(tick)
        parts.append(f'<line class="sc-grid" x1="{pad_l}" y1="{y:.1f}" x2="{pad_l + inner_w}" y2="{y:.1f}"/>')
        parts.append(f'<text class="sc-tick" x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end">{int(tick * 100)}%</text>')
    # 사분면 경계선
    xs, ys = X(xsplit), Y(ysplit)
    parts.append(f'<line class="sc-divide" x1="{xs:.1f}" y1="{pad_t}" x2="{xs:.1f}" y2="{pad_t + inner_h}"/>')
    parts.append(f'<line class="sc-divide" x1="{pad_l}" y1="{ys:.1f}" x2="{pad_l + inner_w}" y2="{ys:.1f}"/>')
    # 사분면 이름
    parts.append(f'<text class="sc-quad" x="{pad_l + 8}" y="{pad_t + 18}">싸고 자주 불림 · 가성비</text>')
    parts.append(f'<text class="sc-quad" x="{pad_l + inner_w - 8}" y="{pad_t + 18}" text-anchor="end">비싸도 자주 불림 · 주력</text>')
    parts.append(f'<text class="sc-quad" x="{pad_l + 8}" y="{pad_t + inner_h - 10}">싸지만 조용함</text>')
    parts.append(f'<text class="sc-quad" x="{pad_l + inner_w - 8}" y="{pad_t + inner_h - 10}" text-anchor="end">비싼데 조용함 · 먼저 점검</text>')
    # 점 (가까운 점끼리 번호가 겹치지 않게 세로로 살짝 비켜 놓는다)
    placed: list[tuple[float, float]] = []
    for it in pm["items"]:
        x, y0 = X(it["price"]), Y(it["rate"])
        y = y0
        for attempt in range(1, 10):
            if not any(abs(x - px) < 23 and abs(y - py) < 20 for px, py in placed):
                break
            off = ((attempt + 1) // 2) * 19 * (1 if attempt % 2 else -1)
            y = max(pad_t + 14, min(pad_t + inner_h - 14, y0 + off))
        placed.append((x, y))
        label = f'{it["name"]} · 월 {it["price"]:,}원 · 언급률 {pct(it["rate"], 1)} ({it["mentions"]}/{it["trials"]}) · 1,000원당 {it["per_1000"]:.2f}%p'
        lead = f'<line class="sc-lead" x1="{x:.1f}" y1="{y0:.1f}" x2="{x:.1f}" y2="{y:.1f}"/>' if abs(y - y0) > 1 else ""
        parts.append(
            f'<a href="{it["genrank_url"]}" target="_blank" rel="noopener" class="sc-point" aria-label="{label}">'
            f'<title>{label}</title>{lead}'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13"/>'
            f'<text x="{x:.1f}" y="{y + 4.5:.1f}" text-anchor="middle">{it["n"]}</text></a>'
        )
    # 축 이름
    parts.append(f'<text class="sc-axis" x="{pad_l + inner_w}" y="{height - 4}" text-anchor="end">월 구독료 (원) →</text>')
    parts.append(f'<text class="sc-axis" x="14" y="{pad_t - 10}">AI 6곳 언급률 ↑</text>')
    parts.append("</svg>")
    return "".join(parts)


class Insights:
    """에디션 하나에서 발견 3종·중복 경고·차트를 한 번만 계산해 둔다."""

    def __init__(self, edition: Edition):
        self.edition = edition
        self._data: dict | None = None

    def data(self) -> dict:
        if self._data is None:
            qf = build_question_flip(self.edition)
            pm = build_price_map(self.edition)
            sk = build_model_skew(self.edition)
            ov = build_overlaps(self.edition)
            self._data = {
                "question_flip": qf,
                "price_map": pm,
                "model_skew": sk,
                "overlaps": ov,
                "scatter_svg": price_scatter_svg(pm),
                "lead": qf["categories"][0] if qf["categories"] else None,
                "music": next((c for c in qf["categories"] if c["key"] == "software-entertainment-musicstreaming"), None),
                "ai": next((c for c in qf["categories"] if c["key"] == "software-ai-assistants"), None),
            }
        return self._data
