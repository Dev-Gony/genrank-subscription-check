"""v7.3 「다녀오기 시계」 — 값이 달랐던 12건의 공식 페이지 실측 기록.

`data/trips.json` 은 2026-12-24 에 값이 달랐던 숙제 카드(diff_cards) 12장의
`official_url` 을 실제로 열어 가며 잰 값이다 (Playwright Chromium 모바일 390×844
또는 국내 접속 브라우저). **추정값은 없다 — 이 파일에 적힌 숫자만 화면에 쓴다.**

레코드 필드
  card_id        숙제 카드 id (`build_homework()` 의 diff_cards[*].id 와 같은 값)
  official_url   그 카드의 공식 페이지 주소 (카드의 source.url)
  measured_on    잰 날짜 (YYYY-MM-DD)
  seconds        공식 페이지에 들어가 가격/요금제를 눈으로 확인(또는 못 찾음 확정)할 때까지 걸린 실측 정수 초
  taps           가격/요금제 확인까지 실제로 누른 횟수 (첫 화면에 바로 보이면 0)
  login_required 가격을 보려면 로그인이 필요했는지
  found          카드의 공식가를 그 페이지에서 눈으로 확인했는지
  note           그 방문에서 본 것 한 줄

이 모듈은 불러오기와 합계, 화면에 쓸 문구(기록 줄·견본 줄·AI에게 돌려줄 문장)만 만든다.
"""
from __future__ import annotations

import json
from pathlib import Path

from .edition import josa

TRIPS_PATH = Path(__file__).resolve().parent.parent / "data" / "trips.json"


def load(path: str | Path | None = None) -> list[dict]:
    """실측 기록을 불러온다. 파일이 없으면 빈 목록(화면은 그대로 동작)."""
    p = Path(path) if path else TRIPS_PATH
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []
    if isinstance(data, dict):  # {"trips": [...]} 형식도 받아 준다
        data = data.get("trips") or []
    out: list[dict] = []
    for row in data if isinstance(data, list) else []:
        if not isinstance(row, dict) or not row.get("card_id"):
            continue
        out.append({
            "card_id": str(row.get("card_id")),
            "official_url": str(row.get("official_url") or ""),
            "measured_on": str(row.get("measured_on") or ""),
            "seconds": int(row.get("seconds") or 0),
            "taps": int(row.get("taps") or 0),
            "login_required": bool(row.get("login_required")),
            "found": bool(row.get("found")),
            "note": str(row.get("note") or ""),
        })
    return out


def by_card(trips: list[dict]) -> dict[str, dict]:
    return {t["card_id"]: t for t in trips}


def minutes_seconds(seconds: int) -> tuple[int, int]:
    s = max(0, int(seconds or 0))
    return s // 60, s % 60


def duration_label(seconds: int) -> str:
    """'0분 4초' · '1분 19초'."""
    m, s = minutes_seconds(seconds)
    return f"{m}분 {s}초"


def totals(trips: list[dict]) -> dict:
    """실측 합계 — 홈 사실 줄과 테스트가 함께 쓰는 한 곳."""
    return {
        "count": len(trips),
        "total_seconds": sum(t["seconds"] for t in trips),
        "total_taps": sum(t["taps"] for t in trips),
        "login_wall_count": sum(1 for t in trips if t["login_required"]),
        "found_count": sum(1 for t in trips if t["found"]),
        "measured_on": max((t["measured_on"] for t in trips), default=""),
    }


def trip_line(rec: dict | None) -> str:
    """도장 아래 한 줄 — '다녀오는 데 0분 4초 · 0번 누름 · 값은 못 찾음'."""
    if not rec:
        return ""
    if rec.get("login_required"):
        tail = "로그인 필요"
    elif rec.get("found"):
        tail = "로그인 없이 보임"
    else:
        tail = "값은 못 찾음"
    return f"다녀오는 데 {duration_label(rec['seconds'])} · {rec['taps']}번 누름 · {tail}"


def sample_line(rec: dict | None) -> str:
    """돌아옴 블록의 견본 줄 — '견본: 0분 4초 만에 다녀옴'."""
    if not rec:
        return "견본: 0분 0초 만에 다녀옴"
    return f"견본: {duration_label(rec['seconds'])} 만에 다녀옴"


def return_line(user_seconds: int, measured_seconds: int) -> str:
    """돌아온 순간 블록에 찍히는 문구 (trip.js 와 같은 문장)."""
    return (f"{duration_label(user_seconds)} 만에 다녀오셨습니다. "
            f"우리는 {duration_label(measured_seconds)}가 걸렸고, AI는 이 일을 한 문장으로 넘겼습니다.")


def _subject(card: dict) -> str:
    svc = (card.get("service_name") or "").strip()
    label = (card.get("actual_label") or "").strip()
    if not label:
        return svc
    if label.startswith(svc) or svc in label:
        return label
    if svc == "쿠팡 와우" and label.startswith("와우"):
        return f"쿠팡 {label}"
    return f"{svc} {label}".strip()


def ai_sentence(card: dict) -> str:
    """'AI에게 돌려줄 문장' — 카드의 실제 서비스명·확인일·공식값으로 만든다.

    예) '쿠팡 와우 멤버십은 2026-12-22 공식 기준 월 7,890원이야. 이 값으로 다시 추천해 줘.'
    """
    if not card:
        return ""
    text = (card.get("actual_text") or "").strip()       # '7,890원'
    label = (card.get("actual_label") or "").strip()
    checked = card.get("checked") or ""
    svc = (card.get("service_name") or "이 구독").strip()
    if "포함" in label and text:
        return (f"{josa(svc, 'eun')} {checked} 공식 기준 {label}(월 {text})이야. "
                f"이 값으로 다시 추천해 줘.")
    subject = _subject(card) or svc
    if text:
        return f"{josa(subject, 'eun')} {checked} 공식 기준 월 {text}이야. 이 값으로 다시 추천해 줘."
    return f"{josa(subject, 'eun')} {checked} 공식 기준으로 다시 확인한 값이야. 이 값으로 다시 추천해 줘."
