"""HTTP responses shared by every route."""
from __future__ import annotations

from fastapi.responses import JSONResponse as _JSONResponse


class JSONResponse(_JSONResponse):
    """JSON with <, > and & written as \\u escapes: the same JSON to every client, but text a user saved (a chat
    message, a query subject) never appears in a response as raw HTML, even if something renders it as a page."""

    def render(self, content) -> bytes:
        """Render JSON with <, > and & escaped, so a response can never be read as HTML or script."""
        return super().render(content).replace(b"<", b"\\u003c").replace(b">", b"\\u003e").replace(b"&", b"\\u0026")
