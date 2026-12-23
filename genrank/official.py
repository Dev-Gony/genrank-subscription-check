"""공식 고객센터·요금 페이지 대조표(data/official.json)와 서비스 결제 전날 .ics."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from .config import BASE_DIR
from .edition import _ics_escape, _ics_fold, date_ko, next_billing_date

OFFICIAL_PATH = BASE_DIR / "data" / "official.json"
KST = timezone(timedelta(hours=9))


def load_official(path: str | Path | None = None) -> dict:
    p = Path(path) if path else OFFICIAL_PATH
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if data.get("services") is not None:
            return data
    except Exception:  # noqa: BLE001
        pass
    return {"checked_date": None, "services": [], "mismatches": []}


def service_by_key(official: dict, key: str) -> dict | None:
    for s in official.get("services") or []:
        if s.get("key") == key:
            return s
    return None


def service_by_name(official: dict, name: str) -> dict | None:
    for s in official.get("services") or []:
        if s.get("name") == name:
            return s
    return None


def resolve_service(official: dict, token: str, name_to_key: dict[str, str] | None = None) -> dict | None:
    """`/ics/<service>`의 service — 키(netflix)·이름(넷플릭스) 둘 다 받는다."""
    tok = (token or "").strip()
    s = service_by_key(official, tok)
    if s:
        return s
    s = service_by_name(official, tok)
    if s:
        return s
    name_to_key = name_to_key or {}
    if tok in name_to_key:
        return service_by_key(official, name_to_key[tok])
    # URL 인코딩된 한글 이름이 그대로 들어온 경우
    try:
        from urllib.parse import unquote
        dec = unquote(tok)
        s = service_by_name(official, dec) or service_by_key(official, dec)
        if s:
            return s
    except Exception:  # noqa: BLE001
        pass
    for s in official.get("services") or []:
        if s.get("key") and (s["key"] in tok):
            return s
    return None


def build_service_ics(svc: dict, day: int, today: date, site_url: str, fourk: dict | None = None,
                      checked_date: str | None = None) -> str:
    """서비스 하나의 결제 전날 밤 10시 알림 .ics (스탠다드로 낮추기)."""
    day = max(1, min(31, int(day)))
    charge = next_billing_date(today, day)
    night = charge - timedelta(days=1)
    if night < today:
        nxt = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
        charge = next_billing_date(nxt, day)
        night = charge - timedelta(days=1)
    start = datetime(night.year, night.month, night.day, 22, 0, tzinfo=KST)
    now_utc = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = svc.get("name") or svc.get("key") or "구독"
    diff = int((fourk or {}).get("diff") or 0)
    base_plan = (fourk or {}).get("base_plan") or ""
    base_price = int((fourk or {}).get("base_price") or 0)
    change_url = svc.get("change_url") or ""
    steps = " → ".join(svc.get("change_steps") or [])
    checked = checked_date or svc.get("checked_date") or ""
    if diff > 0 and base_plan:
        desc = (f"{name}: 오늘 밤 10시 결제 전에 {base_plan}({base_price:,}원)으로 낮추면 월 {diff:,}원 아낍니다. "
                f"변경 경로: {steps}. " + (f"공식 안내 확인일 {checked}. " if checked else "") + "출처: GenRank.com")
    else:
        desc = (f"{name}: 결제 전날 밤입니다. 4K 웃돈이 없는 서비스입니다. 변경 경로: {steps}. "
                + (f"공식 안내 확인일 {checked}. " if checked else "") + "출처: GenRank.com")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Boineun Mankeumman//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        _ics_fold(f"X-WR-CALNAME:{_ics_escape(name + ' 결제 전날 밤 — 스탠다드로 낮추기')}"),
        _ics_fold("X-WR-CALDESC:결제 전날 밤 10시에 4K 요금제를 스탠다드로 낮출지 알려 줍니다. 출처: GenRank.com"),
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
        "BEGIN:VEVENT",
        f"UID:ics-{quote(str(svc.get('key') or name), safe='')}-{charge.isoformat()}@boineun-mankeumman",
        f"DTSTAMP:{now_utc}",
        f"DTSTART;TZID=Asia/Seoul:{start.strftime('%Y%m%dT%H%M%S')}",
        f"DTEND;TZID=Asia/Seoul:{(start + timedelta(hours=1)).strftime('%Y%m%dT%H%M%S')}",
        f"RRULE:FREQ=MONTHLY;BYMONTHDAY={charge.day}",
        _ics_fold(f"SUMMARY:{_ics_escape(name + ' 결제 전날 밤 — 4K 요금제 정리 (' + date_ko(charge) + ' 결제)')}"),
        _ics_fold(f"DESCRIPTION:{_ics_escape(desc)}"),        _ics_fold(f"URL:{change_url or site_url}"),
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        _ics_fold(f"DESCRIPTION:{_ics_escape('내일 ' + name + ' 결제 — 스탠다드로 낮출지 정하기')}"),
        "TRIGGER:-PT2H",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"
