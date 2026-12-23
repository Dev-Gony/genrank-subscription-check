#!/usr/bin/env python3
"""Vercel REST API로 이 앱을 배포한다 (무료 Hobby · Node CLI 불필요).

환경변수:
  VERCEL_TOKEN       (필수) Vercel 토큰 — vault 값이 셸 환경변수로 들어온다
  GENRANK_API_KEY    (선택) 프로젝트 환경변수로 등록 (값은 출력하지 않는다)
  VERCEL_PROJECT     (선택) 프로젝트 이름, 기본 nae-gudok-jeomgeom

동작: 프로젝트 확인·생성 → 환경변수 등록 → 파일 업로드(POST /v2/files, sha1) →
      프로덕션 배포 생성(POST /v13/deployments) → READY까지 확인 → 별칭 출력
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.vercel.com"
PROJECT = os.environ.get("VERCEL_PROJECT") or "nae-gudok-jeomgeom"

INCLUDE_FILES = ["vercel.json", "requirements.txt", "app.py", "README.md", "CREDITS.md", "docs/phone-audit.md"]
INCLUDE_DIRS = ["api", "genrank", "templates", "static", "data"]
EXCLUDE_NAMES = {".DS_Store", "__pycache__", ".env", "raw"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".tmp", ".log"}


def collect_files() -> list[Path]:
    out: list[Path] = []
    for name in INCLUDE_FILES:
        p = ROOT / name
        if p.is_file():
            out.append(p)
    for d in INCLUDE_DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if any(part in EXCLUDE_NAMES for part in p.relative_to(ROOT).parts):
                continue
            if p.suffix in EXCLUDE_SUFFIXES:
                continue
            out.append(p)
    return out


def call(method: str, path: str, body=None, raw: bytes | None = None, headers: dict | None = None):
    token = os.environ.get("VERCEL_TOKEN", "").strip()
    if not token:
        raise SystemExit("VERCEL_TOKEN 환경변수가 필요합니다.")
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if headers:
        h.update(headers)
    data = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
    req = urllib.request.Request(API + path, method=method, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            txt = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(txt) if txt.strip().startswith(("{", "[")) else txt)
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(txt)
        except ValueError:
            return e.code, txt


def ensure_project() -> None:
    st, res = call("GET", f"/v9/projects/{PROJECT}")
    if st == 200:
        print(f"프로젝트 기존 확인: {res.get('name')} ({res.get('id')})")
        return
    st, res = call("POST", "/v11/projects", {"name": PROJECT, "framework": None})
    if st not in (200, 201):
        raise SystemExit(f"프로젝트 생성 실패 {st}: {res}")
    print(f"프로젝트 생성: {res.get('name')} ({res.get('id')})")


def ensure_env() -> None:
    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not key:
        print("GENRANK_API_KEY 없음 — 환경변수 등록은 건너뜁니다 (스냅샷만 동작).")
        return
    st, res = call("GET", f"/v9/projects/{PROJECT}/env")
    envs = res.get("envs", []) if isinstance(res, dict) else []
    existing = next((e for e in envs if e.get("key") == "GENRANK_API_KEY"), None)
    if existing:
        st, res = call("PATCH", f"/v9/projects/{PROJECT}/env/{existing['id']}", {"value": key})
        print("환경변수 GENRANK_API_KEY 갱신:", st)
    else:
        st, res = call("POST", f"/v10/projects/{PROJECT}/env",
                       {"key": "GENRANK_API_KEY", "value": key, "type": "encrypted",
                        "target": ["production", "preview", "development"]})
        print("환경변수 GENRANK_API_KEY 등록:", st)
    if st not in (200, 201):
        raise SystemExit(f"환경변수 등록 실패 {st}: {res}")


def upload_file(p: Path) -> dict:
    raw = p.read_bytes()
    sha = hashlib.sha1(raw).hexdigest()
    rel = p.relative_to(ROOT).as_posix()
    st, res = call("POST", "/v2/files", raw=raw,
                   headers={"Content-Type": "application/octet-stream", "x-vercel-digest": sha,
                            "Content-Length": str(len(raw))})
    if st not in (200, 201):
        raise SystemExit(f"업로드 실패 {st} {rel}: {str(res)[:300]}")
    return {"file": rel, "sha": sha, "size": len(raw)}


def main() -> None:
    files = collect_files()
    total = sum(f.stat().st_size for f in files)
    print(f"배포 파일 {len(files)}개 · {total / 1024:.0f} KB · 프로젝트 {PROJECT}")
    ensure_project()
    ensure_env()

    uploaded = []
    for p in files:
        uploaded.append(upload_file(p))
    print(f"업로드 완료: {len(uploaded)}개")

    body = {
        "name": PROJECT,
        "target": "production",
        "projectSettings": {"framework": None},
        "files": uploaded,
    }
    st, res = call("POST", "/v13/deployments?skipAutoDetectionConfirmation=1", body)
    if st not in (200, 201):
        raise SystemExit(f"배포 생성 실패 {st}: {str(res)[:600]}")
    did = res["id"]
    print(f"배포 생성: {did} · {res.get('url')}")
    for i in range(90):
        time.sleep(4)
        st, d = call("GET", f"/v13/deployments/{did}")
        state = d.get("readyState") or d.get("status")
        if state in ("READY", "ERROR", "CANCELED"):
            break
        if i % 5 == 0:
            print(f"  … {state}")
    print("상태:", state, "| 별칭:", d.get("alias") or d.get("aliases"))
    if state != "READY":
        print("오류:", json.dumps(d.get("error") or d, ensure_ascii=False)[:800])
        raise SystemExit(1)
    print("배포 완료:", "https://" + PROJECT + ".vercel.app")


if __name__ == "__main__":
    main()
