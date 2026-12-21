"""GenRank.com API v2 읽기 클라이언트 (서버 전용).

- 키는 서버 환경변수에서만 읽고 화면·저장소에 쓰지 않는다.
- 모든 경로는 GET이며 `Authorization: Bearer <key>` 와 `language=ko` 를 붙인다.
- 응답은 CacheStore에 ETag와 함께 저장하고, 실패하면 마지막 응답으로 대체한다.

쓰는 API 경로:
  GET /models
  GET /runs
  GET /entities/{id}/overview
  GET /categories/{key}/rankings
  GET /categories/{key}/matrix
  GET /categories/{key}/questions
  GET /categories/{key}/citations
  GET /questions/{slug}/results
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import requests

from .cache import CacheStore

LANGUAGE = "ko"
USER_AGENT = "NaeGudokJeomgeom/1.0 (GenRank.com contest entry; server-side)"


class GenRankError(Exception):
    def __init__(self, message: str, code: str = "ERROR", status: int | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


class AuthError(GenRankError):
    def __init__(self, message: str = "GenRank.com API 키가 서버에 설정되지 않았거나 만료됐어요."):
        super().__init__(message, "UNAUTHORIZED", 401)


class RateLimitError(GenRankError):
    def __init__(self, message: str = "GenRank.com API 요청이 잠깐 몰렸어요. 잠시 뒤 다시 시도해 주세요.",
                 code: str = "RATE_LIMITED", retry_after: float | None = None):
        super().__init__(message, code, 429)
        self.retry_after = retry_after


class ServiceUnavailable(GenRankError):
    def __init__(self, message: str = "GenRank.com API가 잠시 응답하지 않아요. 저장해 둔 이번 주 측정값을 보여 드립니다."):
        super().__init__(message, "UNAVAILABLE", 503)


class NotFoundError(GenRankError):
    def __init__(self, message: str = "GenRank.com 지수에서 이 항목을 찾지 못했어요."):
        super().__init__(message, "NOT_FOUND", 404)


@dataclass
class ApiResult:
    data: Any
    cached: bool = False
    stale: bool = False


class LiveGenRankClient:
    def __init__(self, api_key: str, api_base: str, cache: CacheStore, timeout: float = 8.0,
                 session: requests.Session | None = None):
        if not api_key:
            raise AuthError()
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")
        self.cache = cache
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        })

    def _http_get(self, path: str, params: dict, extra_headers: dict | None = None):
        url = f"{self.api_base}{path}"
        try:
            resp = self.session.get(url, params=params, headers=extra_headers or {}, timeout=self.timeout)
        except requests.RequestException as exc:
            raise ServiceUnavailable() from exc
        if resp.status_code == 304:
            return 304, None, dict(resp.headers)
        try:
            payload = resp.json()
        except ValueError:
            payload = None
        if resp.status_code == 200:
            return 200, payload, dict(resp.headers)
        code = (payload or {}).get("code") if isinstance(payload, dict) else None
        if resp.status_code == 404:
            raise NotFoundError()
        if resp.status_code in (401, 403):
            raise AuthError()
        if resp.status_code == 429:
            retry_after = _float_or_none(resp.headers.get("Retry-After"))
            if code == "QUOTA_EXCEEDED":
                raise RateLimitError("오늘의 GenRank.com API 사용 한도를 다 썼어요. 자정(한국시간) 이후에 다시 채워집니다.",
                                     "QUOTA_EXCEEDED", retry_after)
            raise RateLimitError(retry_after=retry_after)
        if resp.status_code == 400:
            raise GenRankError("요청 형식이 올바르지 않아요.", code or "VALIDATION_ERROR", 400)
        raise ServiceUnavailable()

    def _cached(self, path: str, params: dict, ttl: int) -> ApiResult:
        key = CacheStore.make_key({"path": path, "params": params})
        entry = self.cache.get(key, allow_stale=True)
        if entry is not None and entry.fresh:
            return ApiResult(entry.data, cached=True)

        headers = {"If-None-Match": entry.etag} if entry is not None and entry.etag else {}
        attempt = 0
        while True:
            attempt += 1
            try:
                status, data, resp_headers = self._http_get(path, params, headers)
                break
            except RateLimitError as exc:
                if exc.code == "RATE_LIMITED" and attempt == 1 and (exc.retry_after or 1) <= 4:
                    time.sleep(max(0.5, exc.retry_after or 1))
                    continue
                if entry is not None:
                    return ApiResult(entry.data, cached=True, stale=True)
                raise
            except GenRankError:
                if entry is not None:
                    return ApiResult(entry.data, cached=True, stale=True)
                raise

        if status == 304 and entry is not None:
            self.cache.refresh(key, ttl)
            return ApiResult(entry.data, cached=True)

        etag = resp_headers.get("ETag") or resp_headers.get("etag")
        self.cache.set(key, data, ttl, etag=etag)
        return ApiResult(data)

    # -- endpoints ----------------------------------------------------------
    def models(self, ttl: int = 86400) -> ApiResult:
        return self._cached("/models", {"language": LANGUAGE}, ttl)

    def runs(self, ttl: int = 3 * 3600) -> ApiResult:
        return self._cached("/runs", {"language": LANGUAGE}, ttl)

    def entity_overview(self, entity: str, ttl: int = 6 * 3600) -> ApiResult:
        return self._cached(f"/entities/{quote(str(entity), safe='')}/overview", {"language": LANGUAGE}, ttl)

    def category_rankings(self, key: str, limit: int = 50, ttl: int = 6 * 3600) -> ApiResult:
        return self._cached(f"/categories/{quote(str(key), safe='')}/rankings",
                            {"language": LANGUAGE, "limit": limit}, ttl)

    def category_matrix(self, key: str, limit: int = 50, ttl: int = 6 * 3600) -> ApiResult:
        return self._cached(f"/categories/{quote(str(key), safe='')}/matrix",
                            {"language": LANGUAGE, "limit": limit}, ttl)

    def category_questions(self, key: str, limit: int = 50, ttl: int = 6 * 3600) -> ApiResult:
        return self._cached(f"/categories/{quote(str(key), safe='')}/questions",
                            {"language": LANGUAGE, "limit": limit}, ttl)

    def category_citations(self, key: str, limit: int = 10, ttl: int = 6 * 3600) -> ApiResult:
        return self._cached(f"/categories/{quote(str(key), safe='')}/citations",
                            {"language": LANGUAGE, "limit": limit, "urls": 0}, ttl)

    def question_results(self, slug: str, ttl: int = 6 * 3600) -> ApiResult:
        return self._cached(f"/questions/{quote(str(slug), safe='')}/results", {"language": LANGUAGE}, ttl)


def _float_or_none(value: str | None) -> float | None:
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None
