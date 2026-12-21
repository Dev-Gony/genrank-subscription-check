"""GenRank.com API 응답 캐시 (메모리 + JSON 파일).

주간 지수라 한 측정 주 안에서는 응답이 바뀌지 않는다. 응답을 ETag와 함께 저장해
두고 TTL 동안 다시 쓰며, GenRank.com이 느리거나 응답하지 않으면 마지막으로 받은
응답을 그대로 보여 준다. 파일 캐시는 서버리스에서는 `/tmp`, 로컬에서는 `.cache/`다.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class CacheEntry:
    data: object
    stored_at: float
    expires_at: float
    etag: str | None = None

    @property
    def fresh(self) -> bool:
        return time.time() < self.expires_at


class CacheStore:
    def __init__(self, directory: Path | None = None, max_memory_items: int = 256):
        self.directory = directory
        self.max_memory_items = max_memory_items
        self._memory: dict[str, CacheEntry] = {}
        self._lock = threading.RLock()

    @staticmethod
    def make_key(parts: dict) -> str:
        raw = json.dumps(parts, sort_keys=True, ensure_ascii=False)
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def _file(self, key: str) -> Path | None:
        if self.directory is None:
            return None
        return self.directory / f"{key}.json"

    def _read_file(self, key: str) -> CacheEntry | None:
        path = self._file(key)
        if path is None or not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            return CacheEntry(payload["data"], payload["stored_at"], payload["expires_at"], payload.get("etag"))
        except (OSError, ValueError, KeyError):
            return None

    def _write_file(self, key: str, entry: CacheEntry) -> None:
        path = self._file(key)
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"data": entry.data, "stored_at": entry.stored_at,
                                       "expires_at": entry.expires_at, "etag": entry.etag},
                                      ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
        except OSError:
            pass

    def get(self, key: str, allow_stale: bool = False) -> CacheEntry | None:
        with self._lock:
            entry = self._memory.get(key)
            if entry is None:
                entry = self._read_file(key)
                if entry is not None:
                    self._memory[key] = entry
        if entry is None:
            return None
        if entry.fresh or allow_stale:
            return entry
        return None

    def set(self, key: str, data: object, ttl: int, etag: str | None = None) -> None:
        now = time.time()
        entry = CacheEntry(data, now, now + ttl, etag)
        with self._lock:
            if len(self._memory) >= self.max_memory_items:
                oldest = sorted(self._memory.items(), key=lambda kv: kv[1].stored_at)[: max(1, self.max_memory_items // 4)]
                for k, _ in oldest:
                    self._memory.pop(k, None)
            self._memory[key] = entry
        self._write_file(key, entry)

    def refresh(self, key: str, ttl: int) -> None:
        with self._lock:
            entry = self._memory.get(key)
        if entry is None:
            return
        entry.expires_at = time.time() + ttl
        self._write_file(key, entry)
