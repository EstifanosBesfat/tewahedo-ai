"""The whole app at one address: the page at /, the server under /api.

Online there is one small server, so this does what a web server in front of
the app would do: security headers, caching, and refusing huge requests. HTTPS
comes from the host.

    uvicorn --factory app.site:create_site
"""

from __future__ import annotations

from pathlib import Path

from starlette.applications import Starlette
from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware import Middleware
from starlette.responses import PlainTextResponse
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.main import app as api

PAGE_DIR = Path(__file__).resolve().parents[1] / "page"
# A question has at most 500 letters. The server has too little memory to read more.
MAX_REQUEST_BYTES = 16 * 1024
_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; frame-ancestors 'none'"
    ),
}


class _Guard:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(_HEADERS)
                headers.setdefault("Cache-Control", _cache(scope["path"], message["status"]))
            await send(message)

        refusal = _refusal(Headers(scope=scope))
        if refusal is not None:
            await PlainTextResponse("", status_code=refusal)(scope, receive, send_with_headers)
            return
        await self._app(scope, receive, send_with_headers)


def _refusal(headers: Headers) -> int | None:
    if "transfer-encoding" in headers:
        return 411
    length = headers.get("content-length", "0")
    return None if length.isdigit() and int(length) <= MAX_REQUEST_BYTES else 413


def _cache(path: str, status: int) -> str:
    # The build puts a new name on every changed file in /assets.
    if status == 200 and path.startswith("/assets/"):
        return "public, max-age=31536000, immutable"
    return "no-cache"


def build_site(page: Path) -> Starlette:
    return Starlette(
        routes=[Mount("/api", api), Mount("/", StaticFiles(directory=page, html=True))],
        middleware=[Middleware(_Guard)],
        # Starlette does not start a mounted app by itself.
        lifespan=lambda _site: api.router.lifespan_context(api),
    )


def create_site() -> Starlette:
    return build_site(PAGE_DIR)
