"""Vercel 서버리스 진입점 — Flask WSGI 앱.

Vercel이 `/(.*) → /api/index?__p=/$1` 로 모든 요청을 이 함수로 보내면, 원래 경로가
`__p` 쿼리로 들어온다. 아래 WSGI 래퍼가 그 값을 PATH_INFO로 되돌려 Flask 라우트가
그대로 동작하게 한다. (정적 파일도 Flask의 /static 라우트로 서빙한다.)
"""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import get_app  # noqa: E402

flask_app = get_app()


class _RestorePath:
    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        qs = environ.get("QUERY_STRING", "")
        params = parse_qs(qs, keep_blank_values=True)
        if "__p" in params:
            original = params.pop("__p")[0]
            environ["PATH_INFO"] = original or "/"
            # need=netflix&need=melon 처럼 같은 이름이 여러 번 온 쿼리도 그대로 살린다
            # (v5까지는 v[0]만 남겨 첫 구독만 체크되는 버그가 있었다)
            environ["QUERY_STRING"] = urlencode([(k, v) for k, values in params.items() for v in values])
        return self.wsgi_app(environ, start_response)


flask_app.wsgi_app = _RestorePath(flask_app.wsgi_app)
app = flask_app
