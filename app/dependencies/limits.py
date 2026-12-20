from collections import OrderedDict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse

_windows = OrderedDict()
_lock = Lock()


def check_limit(key, maximum, seconds=60):
    with _lock:
        now = monotonic()
        hits = _windows.pop(key, deque())
        _windows[key] = hits
        if len(_windows) > 10000:
            _windows.popitem(last=False)
        while hits and hits[0] <= now - seconds:
            hits.popleft()
        if len(hits) >= maximum:
            raise HTTPException(429, "Too many requests. Try again later.")
        hits.append(now)


class RequestLimits:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        path = request.url.path.rstrip("/")
        if request.method == "POST":
            auth = path in ("/login", "/register", "/account/code", "/account/password")
            try:
                check_limit((path if auth else "post", request.client.host if request.client else "-"),
                            5 if auth else 60)
            except HTTPException as exc:
                return await JSONResponse({"detail": exc.detail}, 429)(scope, receive, send)
        mib = {"/resume/upload": 6, "/voice/transcribe": 11,
               "/interview/adaptive-voice-answer": 11,
               "/interview/adaptive-video-answer": 51}.get(path, 1)
        remaining = mib * 1024 * 1024

        async def bounded_receive():
            nonlocal remaining
            message = await receive()
            remaining -= len(message.get("body", b""))
            if remaining < 0:
                raise HTTPException(413, "Request too large")
            return message

        await self.app(scope, bounded_receive, send)
